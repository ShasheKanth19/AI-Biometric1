"""
Tests server/database_utils.py against a temp DB file (never touches the
real outputs/embeddings.db). Covers both the existing baseline CRUD
(regression protection, Section 24) and the new user_exists() (Section 36).
"""
import os
import sys
import importlib
import numpy as np
import pytest


@pytest.fixture
def db_module(tmp_path, monkeypatch):
    db_file = tmp_path / "test_embeddings.db"
    import server.database_utils as dbu
    monkeypatch.setattr(dbu, "DB_PATH", str(db_file))
    dbu.init_db()
    return dbu


def test_init_db_creates_tables(db_module):
    assert os.path.exists(db_module.DB_PATH)


def test_add_and_get_user(db_module):
    emb = np.ones(512, dtype=np.float32)
    db_module.add_user("alice", emb)
    users = db_module.get_all_users()
    assert len(users) == 1
    assert users[0]["user_id"] == "alice"
    assert len(users[0]["embedding"]) == 512


def test_user_exists_true_and_false(db_module):
    assert db_module.user_exists("bob") is False
    db_module.add_user("bob", np.ones(512, dtype=np.float32))
    assert db_module.user_exists("bob") is True


def test_delete_user_removes_and_returns_true(db_module):
    db_module.add_user("carol", np.ones(512, dtype=np.float32))
    assert db_module.delete_user("carol") is True
    assert db_module.user_exists("carol") is False


def test_delete_nonexistent_user_returns_false(db_module):
    assert db_module.delete_user("ghost") is False


def test_admin_create_and_verify(db_module):
    assert db_module.create_admin("admin1", "StrongPassword123") is True
    assert db_module.verify_admin("admin1", "StrongPassword123") is True
    assert db_module.verify_admin("admin1", "wrongpass") is False

    conn = __import__("sqlite3").connect(db_module.DB_PATH)
    stored_hash = conn.execute(
        "SELECT password_hash FROM admins WHERE username='admin1'"
    ).fetchone()[0]
    conn.close()
    assert stored_hash.startswith("pbkdf2_sha256$")


def test_duplicate_admin_rejected(db_module):
    db_module.create_admin("admin2", "StrongPassword123")
    assert db_module.create_admin("admin2", "DifferentPassword456") is False


def test_legacy_admin_hash_upgrades_after_successful_login(db_module):
    import hashlib
    import sqlite3

    salt = "0123456789abcdef0123456789abcdef"
    password = "LegacyPassword123"
    legacy_hash = hashlib.sha256((password + salt).encode()).hexdigest()
    conn = sqlite3.connect(db_module.DB_PATH)
    conn.execute(
        "INSERT INTO admins (username, password_hash, salt) VALUES (?, ?, ?)",
        ("legacy-admin", legacy_hash, salt),
    )
    conn.commit()
    conn.close()

    assert db_module.verify_admin("legacy-admin", password) is True
    conn = sqlite3.connect(db_module.DB_PATH)
    upgraded = conn.execute(
        "SELECT password_hash FROM admins WHERE username='legacy-admin'"
    ).fetchone()[0]
    conn.close()
    assert upgraded.startswith("pbkdf2_sha256$")


def test_local_admin_password_reset_requires_existing_account(db_module):
    db_module.create_admin("recovery-admin", "InitialPassword123")
    assert db_module.reset_admin_password("recovery-admin", "ReplacementPassword456") is True
    assert db_module.verify_admin("recovery-admin", "ReplacementPassword456") is True
    assert db_module.verify_admin("recovery-admin", "InitialPassword123") is False
    assert db_module.reset_admin_password("missing-admin", "ReplacementPassword456") is False


def test_admin_password_policy_is_enforced(db_module):
    with pytest.raises(ValueError, match="at least"):
        db_module.create_admin("weak-admin", "short")


def test_add_user_rejects_duplicate_instead_of_silent_overwrite(db_module):
    import sqlite3

    db_module.add_user("dave", np.ones(512, dtype=np.float32))
    with pytest.raises(sqlite3.IntegrityError):
        db_module.add_user("dave", np.zeros(512, dtype=np.float32))
    users = {u["user_id"]: u for u in db_module.get_all_users()}
    assert len(users) == 1
    assert users["dave"]["embedding"][0] == 1.0


def test_legacy_template_is_preserved_but_marked_for_reenrollment(db_module):
    """A pre-versioned vector must never become active by coincidence."""
    import sqlite3
    legacy = np.ones(512, dtype=np.float32)
    conn = sqlite3.connect(db_module.DB_PATH)
    conn.execute(
        "INSERT INTO users (user_id, embedding) VALUES (?, ?)",
        ("legacy", __import__("json").dumps(legacy.tolist())),
    )
    conn.commit()
    conn.close()
    db_module.init_db()
    user = db_module.get_all_users()[0]
    assert user["embedding_dimension"] == 512
    assert user["template_status"] == "REQUIRES_REENROLLMENT"
    assert user["embedding"] == legacy.tolist()


def test_versioned_template_is_active_and_model_specific(db_module):
    embedding = np.ones(128, dtype=np.float32)
    db_module.persist_enrollment_template(
        "sface_user", embedding, embedding_dimension=128,
        model_name="opencv_sface_2021dec", pipeline_version="sface_v1",
        model_sha256="a" * 64, n_enroll_images=3,
        quality_summary={
            "average_quality": 80,
            "minimum_quality": 75,
            "maximum_quality": 85,
        },
    )
    user = db_module.get_all_users()[0]
    assert user["template_status"] == "ACTIVE"
    assert db_module.user_exists(
        "sface_user", expected_dim=128, model_name="opencv_sface_2021dec",
        pipeline_version="sface_v1",
    )
    assert not db_module.user_exists(
        "sface_user", expected_dim=128, model_name="other_model",
        pipeline_version="sface_v1",
    )
