"""
API contract tests. NOT executed in the Claude sandbox — no fastapi,
no model binaries, no network access there. Run in your real environment:

    pytest tests/test_api.py -v

These test response SHAPE and status codes for existing (regression) and
new (Phase 1) endpoints. They intentionally do not assert exact MATCH/
NO_MATCH outcomes for real faces, since expected similarity behavior is
an open, tracked limitation (see AUDIT_REPORT.md / PROJECT_STATUS.md
Known Limitation #1: embedding discriminability without landmark
alignment). Do not hardcode expected similarity ranges here until that
is resolved and independently measured.
"""
import pytest
from fastapi.testclient import TestClient
from server.app import app

client = TestClient(app)


# ---------- regression: admin auth (unchanged in Phase 1) ----------
def test_register_admin_short_password_rejected():
    resp = client.post("/register_admin", json={"username": "u1", "password": "short"})
    assert resp.status_code == 400


def test_login_wrong_credentials_rejected():
    resp = client.post("/login", json={"username": "nonexistent", "password": "wrongpass1"})
    assert resp.status_code == 401


# ---------- regression: users listing/deletion (unchanged) ----------
def test_users_list_returns_list_shape():
    resp = client.get("/users")
    assert resp.status_code == 200
    assert "users" in resp.json()
    assert isinstance(resp.json()["users"], list)


def test_delete_nonexistent_user_404():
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

def test_verify_empty_db_returns_no_enrolled_users(empty_db):
    """
    Given an empty DB, the /verify endpoint should return NO_ENROLLED_USERS.
    """
    import os
    sample_path = "C:\\AI-Biometric\\biometric_auth\\samples\\face1.png"
    if not os.path.exists(sample_path):
        pytest.skip("samples/face1.png not present in this environment")
    
    with TestClient(app) as client:
        with open(sample_path, "rb") as f:
            resp = client.post("/verify", files={"image": ("face1.png", f, "image/png")})
        assert resp.status_code == 200
        body = resp.json()
        assert body["authentication_decision"] == "NO_MATCH"
        assert body["authentication_reason"] == "NO_ENROLLED_USERS"
def test_verify_response_has_required_phase1_fields():
    """
    Structural check: given ANY valid face image and a non-empty DB,
    the /verify response must contain every Phase 1 contract field.
    Requires a real sample face image at samples/sample1.jpg.
    """
    import os
    sample_path = "C:\\AI-Biometric\\biometric_auth\\samples\\face1.png"
    if not os.path.exists(sample_path):
        pytest.skip("samples/face1.png not present in this environment")
    with TestClient(app) as client:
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
