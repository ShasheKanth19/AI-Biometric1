"""API contract and regression tests.

The TestClient fixture enters FastAPI's lifespan so startup initializes the
database and loads the local models. Real-image outcome expectations are
checked only in the isolated Phase 2 evaluation, not hardcoded here.
"""
import io
import pytest
import cv2
import numpy as np
from fastapi.testclient import TestClient
from server.app import app

@pytest.fixture(scope="module")
def client():
    """Use FastAPI's TestClient context manager so lifespan hooks run."""
    with TestClient(app) as test_client:
        yield test_client


# ---------- regression: admin auth (unchanged in Phase 1) ----------
def test_register_admin_short_password_rejected(client):
    resp = client.post("/register_admin", json={"username": "u1", "password": "short"})
    assert resp.status_code == 400


def test_login_wrong_credentials_rejected(client):
    resp = client.post("/login", json={"username": "nonexistent", "password": "wrongpass1"})
    assert resp.status_code == 401


# ---------- regression: users listing/deletion (unchanged) ----------
def test_users_list_returns_list_shape(client):
    resp = client.get("/users")
    assert resp.status_code == 200
    assert "users" in resp.json()
    assert isinstance(resp.json()["users"], list)


def test_delete_nonexistent_user_404(client):
    resp = client.delete("/users/definitely_not_a_real_user_id")
    assert resp.status_code == 404


# ---------- Phase 1: /verify response contract ----------
@pytest.fixture
def empty_db(tmp_path, monkeypatch):
    import server.database_utils as dbu
    db_file = tmp_path / "test_empty.db"
    monkeypatch.setattr(dbu, "DB_PATH", str(db_file))
    dbu.init_db()
    return dbu

def test_verify_empty_db_returns_no_enrolled_users(client, empty_db):
    """
    Given an empty DB, the /verify endpoint should return NO_ENROLLED_USERS.
    """
    import os
    sample_path = "C:\\AI-Biometric\\biometric_auth\\samples\\face1.png"
    if not os.path.exists(sample_path):
        pytest.skip("samples/face1.png not present in this environment")
    
    with open(sample_path, "rb") as f:
        resp = client.post("/verify", files={"image": ("face1.png", f, "image/png")})
    assert resp.status_code == 200
    body = resp.json()
    assert body["authentication_decision"] == "NO_MATCH"
    assert body["authentication_reason"] == "NO_ENROLLED_USERS"


def test_verify_response_has_required_phase1_fields(client):
    """
    Structural check: given ANY valid face image and a non-empty DB,
    the /verify response must contain every Phase 1 contract field.
    Requires a real sample face image at samples/sample1.jpg.
    """
    import os
    sample_path = "C:\\AI-Biometric\\biometric_auth\\samples\\face1.png"
    if not os.path.exists(sample_path):
        pytest.skip("samples/face1.png not present in this environment")
    with open(sample_path, "rb") as f:
        resp = client.post("/verify", files={"image": ("face1.png", f, "image/png")})
    assert resp.status_code == 200
    body = resp.json()
    required_fields = [
        "authentication_decision", "authentication_reason", "best_match",
        "top5_candidates", "top1_similarity", "top2_similarity",
        "margin_score", "margin_status", "confidence_score", "confidence_level",
        "margin_available", "margin_reason", "active_template_count",
        "legacy_or_incompatible_template_count", "legacy_or_incompatible_template_ids",
        "quality_score", "quality_status", "threshold", "request_id", "latency_ms",
    ]
    for field in required_fields:
        assert field in body, f"missing required field: {field}"
    assert body["authentication_decision"] in ("MATCH", "NO_MATCH", "UNKNOWN")


def test_verify_rejects_corrupt_image_upload(client):
    response = client.post(
        "/verify",
        files={"image": ("corrupt.png", io.BytesIO(b"not an image"), "image/png")},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid image"


def test_verify_rejects_image_with_no_face(client):
    blank = np.full((400, 400, 3), 127, dtype=np.uint8)
    ok, encoded = cv2.imencode(".png", blank)
    assert ok
    response = client.post(
        "/verify",
        files={"image": ("no-face.png", io.BytesIO(encoded.tobytes()), "image/png")},
    )
    assert response.status_code == 400
    body = response.json()
    assert body["quality_status"] == "FAIL"
    assert body["quality_reason"] == "No faces detected"


def test_verify_skips_legacy_512d_template(client, empty_db):
    from server.database_utils import add_user

    add_user("legacy_512d_user", np.ones(512, dtype=np.float32))
    sample_path = "examples/five_person_demo/synthetic_demo_person_01/verify.png"
    with open(sample_path, "rb") as f:
        response = client.post("/verify", files={"image": ("verify.png", f, "image/png")})

    assert response.status_code == 200
    body = response.json()
    assert body["authentication_decision"] == "NO_MATCH"
    assert body["authentication_reason"] == "NO_ENROLLED_USERS"
    assert body["active_template_count"] == 0
    assert body["legacy_or_incompatible_template_count"] == 1
    assert body["top5_candidates"] == []
    assert body["top1_similarity"] is None
    assert body["top2_similarity"] is None


def test_verify_single_active_candidate_reports_top2_unavailable(client, tmp_path, monkeypatch):
    import server.database_utils as dbu

    monkeypatch.setattr(dbu, "DB_PATH", str(tmp_path / "single_candidate.db"))
    dbu.init_db()
    folder = "examples/five_person_demo/synthetic_demo_person_01"
    enrollment_files = [
        ("images", (f"enroll_{i}.png", open(f"{folder}/enroll_{i}.png", "rb"), "image/png"))
        for i in range(1, 4)
    ]
    try:
        enroll = client.post("/enroll", data={"user_id": "only_user"}, files=enrollment_files)
    finally:
        for _, (_, handle, _) in enrollment_files:
            handle.close()
    assert enroll.status_code == 200

    with open(f"{folder}/verify.png", "rb") as f:
        response = client.post("/verify", files={"image": ("verify.png", f, "image/png")})
    assert response.status_code == 200
    body = response.json()
    assert body["authentication_decision"] == "UNKNOWN"
    assert body["authentication_reason"] == "UNKNOWN_INSUFFICIENT_ACTIVE_TEMPLATES"
    assert body["top1_similarity"] is not None
    assert body["top2_similarity"] is None
    assert body["margin_score"] is None
    assert body["margin_available"] is False
    assert body["margin_status"] == "UNAVAILABLE"
