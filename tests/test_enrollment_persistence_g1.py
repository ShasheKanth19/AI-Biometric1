"""Synthetic SQLite tests for G1 atomic enrollment persistence."""

import json
import sqlite3

import numpy as np
import pytest

import server.database_utils as dbu


MODEL = "opencv_sface_2021dec"
PIPELINE = "sface_5pt_aligned_raw_bgr_v1"
MODEL_HASH = "a" * 64
QUALITY = {
    "average_quality": 80.0,
    "minimum_quality": 70.0,
    "maximum_quality": 90.0,
}


def unit(index: int) -> np.ndarray:
    vector = np.zeros(128, dtype=np.float32)
    vector[index] = 1.0
    return vector


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    path = tmp_path / "enrollment.db"
    monkeypatch.setattr(dbu, "DB_PATH", str(path))
    dbu.init_db()
    return path


def persist(user_id, embedding, **overrides):
    values = {
        "embedding_dimension": 128,
        "model_name": MODEL,
        "pipeline_version": PIPELINE,
        "model_sha256": MODEL_HASH,
        "n_enroll_images": 3,
        "quality_summary": QUALITY,
        "near_duplicate_min_cosine": None,
    }
    values.update(overrides)
    return dbu.persist_enrollment_template(user_id, embedding, **values)


def test_new_template_persists_complete_metadata(isolated_db):
    result = persist("synthetic-a", unit(0))
    conn = sqlite3.connect(isolated_db)
    row = conn.execute(
        """SELECT template_status, model_sha256, n_enroll_images,
                  quality_summary FROM users"""
    ).fetchone()
    conn.close()
    assert result == {
        "action": "NEW_TEMPLATE_INSERTED",
        "near_duplicate_policy": "NOT_CONFIGURED",
    }
    assert row[:3] == ("ACTIVE", MODEL_HASH, 3)
    assert json.loads(row[3]) == QUALITY


def test_existing_active_identity_is_not_overwritten(isolated_db):
    persist("synthetic-a", unit(0))
    with pytest.raises(dbu.ExistingActiveUserError):
        persist("synthetic-a", unit(1))
    stored = dbu.get_all_users()[0]["embedding"]
    assert np.allclose(stored, unit(0))


def test_exact_cross_id_duplicate_requires_review(isolated_db):
    persist("synthetic-a", unit(0))
    with pytest.raises(dbu.ExactDuplicateTemplateError):
        persist("synthetic-b", unit(0) * 2)
    assert len(dbu.get_all_users()) == 1


def test_near_duplicate_requires_explicit_policy_and_is_atomic(isolated_db):
    persist("synthetic-a", unit(0))
    near = unit(0) + 0.05 * unit(1)
    with pytest.raises(dbu.NearDuplicateTemplateError):
        persist(
            "synthetic-b", near, near_duplicate_min_cosine=0.99
        )
    assert len(dbu.get_all_users()) == 1


def test_unconfigured_near_duplicate_policy_does_not_masquerade_as_enforced(isolated_db):
    persist("synthetic-a", unit(0))
    near = unit(0) + 0.05 * unit(1)
    result = persist("synthetic-b", near)
    assert result["near_duplicate_policy"] == "NOT_CONFIGURED"
    assert len(dbu.get_all_users()) == 2


def test_explicit_legacy_reenrollment_replaces_only_target(isolated_db):
    dbu.add_user("synthetic-legacy", np.ones(512, dtype=np.float32))
    result = persist("synthetic-legacy", unit(4))
    row = dbu.get_all_users()[0]
    assert result["action"] == "LEGACY_REENROLLMENT_REPLACED"
    assert row["template_status"] == "ACTIVE"
    assert row["embedding_dimension"] == 128
    assert row["model_sha256"] == MODEL_HASH


def test_injected_post_write_failure_rolls_back_all_fields(isolated_db):
    with pytest.raises(RuntimeError, match="INJECTED"):
        persist("synthetic-a", unit(0), _inject_failure_after_write=True)
    assert dbu.get_all_users() == []


def test_missing_metadata_schema_fails_closed(tmp_path, monkeypatch):
    path = tmp_path / "old-schema.db"
    conn = sqlite3.connect(path)
    conn.execute(
        """CREATE TABLE users (
            user_id TEXT PRIMARY KEY, embedding TEXT,
            embedding_dimension INTEGER, model_name TEXT,
            pipeline_version TEXT, template_status TEXT
        )"""
    )
    conn.commit()
    conn.close()
    monkeypatch.setattr(dbu, "DB_PATH", str(path))
    with pytest.raises(dbu.EnrollmentSchemaRequiredError):
        persist("synthetic-a", unit(0))
    assert sqlite3.connect(path).execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0

