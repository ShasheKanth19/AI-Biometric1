"""Synthetic copy/migration/rollback tests for the G1 schema change."""

import json
import sqlite3

import pytest

from scripts.template_metadata_migration import (
    database_summary,
    migrate_database,
    restore_backup_to_new,
    sqlite_backup_read_only,
)


OLD_COLUMNS = [
    "user_id", "embedding", "created_at", "embedding_dimension", "model_name",
    "pipeline_version", "template_status", "updated_at",
]


def make_old_database(path):
    conn = sqlite3.connect(path)
    conn.execute(
        """CREATE TABLE users (
            user_id TEXT PRIMARY KEY,
            embedding TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            embedding_dimension INTEGER,
            model_name TEXT,
            pipeline_version TEXT,
            template_status TEXT,
            updated_at TIMESTAMP
        )"""
    )
    vector = [1.0] + [0.0] * 127
    conn.execute(
        """INSERT INTO users
           (user_id, embedding, embedding_dimension, model_name,
            pipeline_version, template_status)
           VALUES (?, ?, ?, ?, ?, ?)""",
        ("synthetic", json.dumps(vector), 128, "declared", "declared", "ACTIVE"),
    )
    conn.commit()
    conn.close()


def old_row(path):
    conn = sqlite3.connect(path)
    row = conn.execute(
        f"SELECT {', '.join(OLD_COLUMNS)} FROM users"
    ).fetchone()
    conn.close()
    return row


def test_copy_only_migration_preserves_historical_content_and_is_idempotent(tmp_path):
    original = tmp_path / "original.db"
    copy = tmp_path / "copy.db"
    make_old_database(original)
    original_before = database_summary(original)
    sqlite_backup_read_only(original, copy)
    historical_before = old_row(copy)

    first = migrate_database(copy)
    second = migrate_database(copy)

    assert first["added_columns"] == [
        "model_sha256", "n_enroll_images", "quality_summary"
    ]
    assert second["idempotent_noop"] is True
    assert old_row(copy) == historical_before
    assert first["after"]["row_count"] == first["before"]["row_count"] == 1
    assert first["after"]["metadata_non_null_counts"] == {
        "model_sha256": 0,
        "n_enroll_images": 0,
        "quality_summary": 0,
    }
    assert database_summary(original) == original_before


def test_injected_migration_failure_rolls_back_schema_and_rows(tmp_path):
    path = tmp_path / "failure.db"
    make_old_database(path)
    before = database_summary(path)
    historical_before = old_row(path)
    with pytest.raises(RuntimeError, match="INJECTED"):
        migrate_database(path, inject_failure_after=2)
    after = database_summary(path)
    assert after["columns"] == before["columns"]
    assert after["row_count"] == before["row_count"]
    assert old_row(path) == historical_before


def test_restore_creates_new_database_and_refuses_overwrite(tmp_path):
    source = tmp_path / "source.db"
    backup = tmp_path / "backup.db"
    restored = tmp_path / "restored.db"
    make_old_database(source)
    sqlite_backup_read_only(source, backup)
    restore_backup_to_new(backup, restored)
    assert old_row(restored) == old_row(source)
    with pytest.raises(FileExistsError):
        restore_backup_to_new(backup, restored)

