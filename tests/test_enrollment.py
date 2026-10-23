"""Multi-image `/enroll` endpoint tests.

These use FastAPI's TestClient and require the local ONNX/detector model files;
the client fixture enters the application lifespan so startup initializes the
database and loads those models.
"""
import io
import pytest
from fastapi.testclient import TestClient
from server.app import app

@pytest.fixture(scope="module")
def client():
    """Use FastAPI's TestClient context manager so lifespan hooks run."""
    with TestClient(app) as test_client:
        yield test_client


def make_image_bytes():
    import numpy as np
    import cv2
    img = np.full((300, 300, 3), 200, dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    return io.BytesIO(buf.tobytes())


def test_enroll_rejects_fewer_than_3_images(client):
    files = [("images", ("a.jpg", make_image_bytes(), "image/jpeg"))]
    resp = client.post("/enroll", data={"user_id": "test_user_2img"}, files=files)
    assert resp.status_code == 400
    assert resp.json()["template_generated"] is False


def test_enroll_rejects_more_than_5_images(client):
    files = [("images", (f"{i}.jpg", make_image_bytes(), "image/jpeg")) for i in range(6)]
    resp = client.post("/enroll", data={"user_id": "test_user_6img"}, files=files)
    assert resp.status_code == 400


def test_enroll_rejects_duplicate_user(client):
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


def test_enroll_no_database_write_on_failure(client):
    from server.database_utils import user_exists
    files = [("images", ("a.jpg", make_image_bytes(), "image/jpeg"))]
    client.post("/enroll", data={"user_id": "should_not_exist_user"}, files=files)
    assert user_exists("should_not_exist_user") is False
