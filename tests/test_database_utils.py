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
    assert db_module.create_admin("admin1", "password123") is True
    assert db_module.verify_admin("admin1", "password123") is True
    assert db_module.verify_admin("admin1", "wrongpass") is False


def test_duplicate_admin_rejected(db_module):
    db_module.create_admin("admin2", "password123")
    assert db_module.create_admin("admin2", "password456") is False


def test_add_user_insert_or_replace_overwrites(db_module):
    db_module.add_user("dave", np.ones(512, dtype=np.float32))
    db_module.add_user("dave", np.zeros(512, dtype=np.float32))
    users = {u["user_id"]: u for u in db_module.get_all_users()}
    assert len(users) == 1
    assert users["dave"]["embedding"][0] == 0.0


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
    db_module.add_user(
        "sface_user", embedding, embedding_dimension=128,
        model_name="opencv_sface_2021dec", pipeline_version="sface_v1",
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
