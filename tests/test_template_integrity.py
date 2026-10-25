"""Synthetic fixtures for the read-only G1 template-integrity checker."""

import json
import sqlite3

import numpy as np

from scripts.template_integrity import inspect_database
from server.config import config


def _unit_vector(size: int, index: int = 0) -> np.ndarray:
    vector = np.zeros(size, dtype=np.float32)
    vector[index] = 1.0
    return vector


def _insert(conn, embedding, dimension, model, pipeline, status):
    conn.execute(
        """INSERT INTO users
           (user_id, embedding, embedding_dimension, model_name, pipeline_version, template_status)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (f"synthetic_{conn.total_changes}", embedding, dimension, model, pipeline, status),
    )


def test_integrity_checker_classifies_synthetic_templates_read_only(tmp_path):
    db_path = tmp_path / "integrity.db"
    conn = sqlite3.connect(db_path)
    conn.execute(
        """CREATE TABLE users (
            user_id TEXT PRIMARY KEY,
            embedding TEXT,
            embedding_dimension INTEGER,
            model_name TEXT,
            pipeline_version TEXT,
            template_status TEXT
        )"""
    )
    compatible = _unit_vector(128)
    _insert(conn, json.dumps(compatible.tolist()), 128, config.EMBEDDING_MODEL_NAME,
            config.EMBEDDING_PIPELINE_VERSION, "ACTIVE")
    _insert(conn, json.dumps(compatible.tolist()), 128, config.EMBEDDING_MODEL_NAME,
            config.EMBEDDING_PIPELINE_VERSION, "ACTIVE")
    _insert(conn, json.dumps(_unit_vector(512, 1).tolist()), 512, "legacy_unversioned",
            "legacy_unversioned", "REQUIRES_REENROLLMENT")
    _insert(conn, "not-json", 128, config.EMBEDDING_MODEL_NAME,
            config.EMBEDDING_PIPELINE_VERSION, "ACTIVE")
    _insert(conn, json.dumps(_unit_vector(128, 1).tolist()), 128, "other_model",
            config.EMBEDDING_PIPELINE_VERSION, "ACTIVE")
    _insert(conn, json.dumps((compatible * 2).tolist()), 128, config.EMBEDDING_MODEL_NAME,
            config.EMBEDDING_PIPELINE_VERSION, "ACTIVE")
    _insert(conn, json.dumps(_unit_vector(128, 2).tolist()), 128, None, None, "ACTIVE")
    conn.commit()
    conn.close()

    before = db_path.read_bytes()
    report = inspect_database(db_path)
    after = db_path.read_bytes()

    assert before == after
    assert report["read_only"] is True
    assert report["template_rows"] == 7
    assert report["compatibility_counts"] == {
        "DECLARED_COMPATIBLE": 2,
        "INCOMPATIBLE_DECLARED_PIPELINE": 1,
        "INCOMPATIBLE_UNNORMALIZED": 1,
        "INVALID": 1,
        "LEGACY_OR_INACTIVE": 1,
        "UNKNOWN_MISSING_MODEL_METADATA": 1,
    }
    assert report["parse_error_counts"] == {"MALFORMED_ENCODING": 1}
    assert report["duplicate_counts"]["exact_duplicate_groups"] == 1
    assert report["duplicate_counts"]["exact_duplicate_pairs"] == 1
    assert report["provenance"]["status"] == "UNKNOWN"
    assert "model_sha256" in report["provenance"]["missing_schema_fields"]
