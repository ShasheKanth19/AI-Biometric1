"""
Multi-image enrollment tests (implementation_plan.md Section 23/40).

NOTE: These exercise the /enroll endpoint via FastAPI's TestClient and
therefore require the real ONNX/detector model files under models/ to
be present (server startup loads them). They could NOT be executed in
the Claude sandbox (no fastapi, no model binaries, no network) — run
these in your actual project environment:

    pytest tests/test_enrollment.py -v

The pure centroid/validation math these endpoints rely on (compute_centroid,
is_valid_embedding) IS covered and passing in tests/test_utils_phase1.py,
which was executed and verified.
"""
import io
import pytest
from fastapi.testclient import TestClient
from server.app import app

client = TestClient(app)


def make_image_bytes():
    import numpy as np
    import cv2
    img = np.full((300, 300, 3), 200, dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    return io.BytesIO(buf.tobytes())


def test_enroll_rejects_fewer_than_3_images():
    files = [("images", ("a.jpg", make_image_bytes(), "image/jpeg"))]
    resp = client.post("/enroll", data={"user_id": "test_user_2img"}, files=files)
    assert resp.status_code == 400
    assert resp.json()["template_generated"] is False


def test_enroll_rejects_more_than_5_images():
    files = [("images", (f"{i}.jpg", make_image_bytes(), "image/jpeg")) for i in range(6)]
    resp = client.post("/enroll", data={"user_id": "test_user_6img"}, files=files)
    assert resp.status_code == 400


def test_enroll_rejects_duplicate_user():
    import os
    sample_path = "C:\\AI-Biometric\\biometric_auth\\samples\\face1.png"
    if not os.path.exists(sample_path):
        pytest.skip("samples/face1.png not present in this environment")
    
    with TestClient(app) as client:
        # We need 3 images to enroll
        files = []
        # Open the file multiple times to have separate file pointers
        f1 = open(sample_path, "rb")
        f2 = open(sample_path, "rb")
        f3 = open(sample_path, "rb")
        
        files = [
            ("images", ("face1_1.png", f1, "image/png")),
            ("images", ("face1_2.png", f2, "image/png")),
            ("images", ("face1_3.png", f3, "image/png"))
        ]
        
        # We might need to make sure the user doesn't already exist from a previous test run
        from server.database_utils import delete_user
        delete_user("duplicate_test_user")
        
        # First enroll
        resp1 = client.post("/enroll", data={"user_id": "duplicate_test_user"}, files=files)
        assert resp1.status_code == 200
        
        # Reset file pointers
        f1.seek(0)
        f2.seek(0)
        f3.seek(0)
        
        # Second enroll, should fail
        files = [
            ("images", ("face1_1.png", f1, "image/png")),
            ("images", ("face1_2.png", f2, "image/png")),
            ("images", ("face1_3.png", f3, "image/png"))
        ]
        resp2 = client.post("/enroll", data={"user_id": "duplicate_test_user"}, files=files)
        assert resp2.status_code == 409
        
        # Cleanup
        f1.close()
        f2.close()
        f3.close()
        delete_user("duplicate_test_user")


def test_enroll_no_database_write_on_failure():
    from server.database_utils import user_exists
    files = [("images", ("a.jpg", make_image_bytes(), "image/jpeg"))]
    client.post("/enroll", data={"user_id": "should_not_exist_user"}, files=files)
    assert user_exists("should_not_exist_user") is False
