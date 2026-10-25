"""Synthetic route tests; stub inference, use temp DB, never open a face image.

Known missing guards are strict xfails, not passes. They become review signals
if implementation changes. These tests establish logic, not biometric accuracy.
"""
import numpy as np
import pytest
from fastapi.testclient import TestClient
from server import app as api
from server import database_utils as db
from scripts.utils import compute_centroid


@pytest.fixture
def synthetic_api(tmp_path, monkeypatch):
    monkeypatch.setattr(db, 'DB_PATH', str(tmp_path / 'synthetic.db'))
    db.init_db()
    image = np.zeros((112, 112, 3), dtype=np.uint8)
    embedding = np.zeros(128, dtype=np.float32)
    embedding[0] = 1
    monkeypatch.setattr(api, 'read_image', lambda file: image)
    monkeypatch.setattr(api, 'assess_image_quality', lambda *args: (
        {'status': 'PASS', 'quality_score': 90}, image))
    monkeypatch.setattr(api, 'detect_face_with_landmarks', lambda *args: (image, None, 1.))
    monkeypatch.setattr(api, 'align_face', lambda *args: image)
    monkeypatch.setattr(api, 'get_embedding', lambda *args: embedding.copy())
    monkeypatch.setattr(api, 'log_enrollment_attempt', lambda **kwargs: None)
    monkeypatch.setattr(api, 'log_verification_attempt', lambda **kwargs: None)
    # No context-manager startup: every image/inference operation above is stubbed.
    with TestClient(api.app) as client:
        yield client, embedding


def enroll(client, name='P001', count=3):
    return client.post('/enroll', data={'user_id': name}, files=[
        ('images', (f'synthetic-{i}.dat', b'stub', 'application/octet-stream'))
        for i in range(count)])


def test_valid_centroid_then_duplicate_id_rejected(synthetic_api):
    client, embedding = synthetic_api
    assert enroll(client).status_code == 200
    assert enroll(client).status_code == 409
    users = db.get_all_users()
    assert len(users) == 1
    np.testing.assert_allclose(users[0]['embedding'], embedding)
    assert users[0]['template_status'] == 'ACTIVE'


def test_low_quality_causes_no_partial_insert(synthetic_api, monkeypatch):
    client, _ = synthetic_api
    monkeypatch.setattr(api, 'assess_image_quality', lambda *args: (
        {'status': 'FAIL', 'reason': 'synthetic low quality'}, None))
    response = enroll(client)
    assert response.status_code == 400
    assert not db.get_all_users()


def test_insufficient_valid_images_causes_no_partial_insert(synthetic_api, monkeypatch):
    client, embedding = synthetic_api
    values = iter([embedding, embedding, np.zeros(128, dtype=np.float32)])
    monkeypatch.setattr(api, 'get_embedding', lambda *args: next(values))
    assert enroll(client).status_code == 400
    assert not db.get_all_users()


def test_rejects_too_few_images_without_insert(synthetic_api):
    client, _ = synthetic_api
    assert enroll(client, count=2).status_code == 400
    assert not db.get_all_users()


def test_centroid_is_normalized_mean_of_normalized_inference_outputs():
    vectors = [np.eye(128, dtype=np.float32)[i] for i in (0, 1, 1)]
    actual = compute_centroid(vectors)
    expected = (vectors[0] + vectors[1] + vectors[2]) / 3
    expected /= np.linalg.norm(expected)
    np.testing.assert_allclose(actual, expected, atol=1e-7)
    assert float(np.linalg.norm(actual)) == pytest.approx(1.)


def test_legacy_is_excluded_and_labeled_by_api(synthetic_api):
    client, embedding = synthetic_api
    db.add_user('P002', np.ones(512, dtype=np.float32))
    response = client.post('/verify', files={'image': ('stub.dat', b'stub')})
    assert response.status_code == 200
    assert response.json()['active_template_count'] == 0
    assert response.json()['legacy_or_incompatible_template_count'] == 1
    assert client.get('/users').json()['templates'][0]['template_status'] == 'REQUIRES_REENROLLMENT'


@pytest.mark.xfail(strict=True, reason='G1 gap: enrollment has no inter-image identity-consistency guard')
def test_mixed_identity_enrollment_must_be_rejected(synthetic_api, monkeypatch):
    client, _ = synthetic_api
    values = iter(np.eye(128, dtype=np.float32)[:3])
    monkeypatch.setattr(api, 'get_embedding', lambda *args: next(values))
    response = enroll(client)
    assert response.status_code == 400
    assert not db.get_all_users()


@pytest.mark.xfail(strict=True, reason='G1 gap: enrollment gives no cross-ID duplicate warning')
def test_existing_template_under_second_id_must_warn(synthetic_api):
    client, _ = synthetic_api
    assert enroll(client).status_code == 200
    response = enroll(client, name='P002')
    assert response.status_code == 409 or 'warning' in response.json()
