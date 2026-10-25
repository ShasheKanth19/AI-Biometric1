"""Multi-image `/enroll` endpoint tests.

These use FastAPI's TestClient and require the local ONNX/detector model files;
the client fixture enters the application lifespan so startup initializes the
database and loads those models.
"""
import io
import pytest
from pathlib import Path
from fastapi.testclient import TestClient
from server.app import app

@pytest.fixture(scope="module")
def client(tmp_path_factory):
    """Use a synthetic DB and authenticate without touching the project DB."""
    import server.database_utils as dbu
    import server.logger as log_module
    from server.auth import clear_auth_state

    original_path = dbu.DB_PATH
    original_log_path = log_module.LOG_FILE
    dbu.DB_PATH = str(tmp_path_factory.mktemp("enroll-db") / "embeddings.db")
    log_module.configure_log_file(tmp_path_factory.mktemp("enroll-log") / "auth.log")
    clear_auth_state()
    dbu.init_db()
    dbu.create_admin("test-admin", "StrongTestPassword123")
    try:
        with TestClient(app) as test_client:
            login = test_client.post(
                "/login", json={"username": "test-admin", "password": "StrongTestPassword123"}
            )
            assert login.status_code == 200
            yield test_client
    finally:
        clear_auth_state()
        dbu.DB_PATH = original_path
        log_module.configure_log_file(original_log_path)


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
    fixture_dir = Path("examples/five_person_demo/synthetic_demo_person_01")
    sample_paths = [fixture_dir / f"enroll_{index}.png" for index in range(1, 4)]
    if not all(path.exists() for path in sample_paths):
        pytest.skip("synthetic enrollment fixtures are unavailable")

    def files_for_request():
        return [
            ("images", (path.name, path.open("rb"), "image/png"))
            for path in sample_paths
        ]

    files = files_for_request()
    try:
        first = client.post("/enroll", data={"user_id": "duplicate_test_user"}, files=files)
    finally:
        for _, (_, handle, _) in files:
            handle.close()
    assert first.status_code == 200

    files = files_for_request()
    try:
        second = client.post("/enroll", data={"user_id": "duplicate_test_user"}, files=files)
    finally:
        for _, (_, handle, _) in files:
            handle.close()
    assert second.status_code == 409


def test_enroll_no_database_write_on_failure(client):
    from server.database_utils import user_exists
    files = [("images", ("a.jpg", make_image_bytes(), "image/jpeg"))]
    client.post("/enroll", data={"user_id": "should_not_exist_user"}, files=files)
    assert user_exists("should_not_exist_user") is False
