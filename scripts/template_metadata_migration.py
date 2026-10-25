"""Copy-only G1 metadata migration and rollback helpers.

The CLI refuses to overwrite destinations. Historical metadata remains NULL;
the migration never infers provenance from vector shape or content.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any


METADATA_COLUMNS = {
    "model_sha256": "TEXT",
    "n_enroll_images": "INTEGER",
    "quality_summary": "TEXT",
}


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_only_uri(path: Path) -> str:
    return f"{path.resolve().as_uri()}?mode=ro"


def database_summary(path: str | Path) -> dict[str, Any]:
    """Return aggregate schema/content evidence without identifiers or vectors."""
    db_path = Path(path)
    conn = sqlite3.connect(_read_only_uri(db_path), uri=True)
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        columns = [
            {"name": row[1], "type": row[2].upper()}
            for row in conn.execute("PRAGMA table_info(users)")
        ]
        row_count = int(conn.execute("SELECT COUNT(*) FROM users").fetchone()[0])
        metadata_non_null = {}
        column_names = {column["name"] for column in columns}
        for name in METADATA_COLUMNS:
            metadata_non_null[name] = (
                int(conn.execute(f"SELECT COUNT(*) FROM users WHERE {name} IS NOT NULL").fetchone()[0])
                if name in column_names else None
            )

        logical = hashlib.sha256()
        for row in conn.execute("SELECT * FROM users ORDER BY user_id"):
            for value in row:
                if isinstance(value, bytes):
                    payload = value
                elif value is None:
                    payload = b"<NULL>"
                else:
                    payload = str(value).encode("utf-8")
                logical.update(len(payload).to_bytes(8, "big"))
                logical.update(payload)
        return {
            "file_sha256": file_sha256(db_path),
            "integrity_check": integrity,
            "row_count": row_count,
            "columns": columns,
            "metadata_non_null_counts": metadata_non_null,
            "logical_users_sha256": logical.hexdigest(),
        }
    finally:
        conn.close()


def sqlite_backup_read_only(source: str | Path, destination: str | Path) -> dict[str, Any]:
    source_path = Path(source)
    destination_path = Path(destination)
    if not source_path.is_file():
        raise FileNotFoundError(source_path)
    if destination_path.exists():
        raise FileExistsError(destination_path)
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    source_conn = sqlite3.connect(_read_only_uri(source_path), uri=True)
    destination_conn = sqlite3.connect(destination_path)
    try:
        source_conn.backup(destination_conn)
        destination_conn.commit()
    except Exception:
        destination_conn.close()
        source_conn.close()
        if destination_path.exists():
            destination_path.unlink()
        raise
    else:
        destination_conn.close()
        source_conn.close()
    return database_summary(destination_path)


def migrate_database(
    database: str | Path, *, inject_failure_after: int | None = None
) -> dict[str, Any]:
    """Add nullable provenance fields atomically to a disposable database."""
    path = Path(database)
    if not path.is_file():
        raise FileNotFoundError(path)
    before = database_summary(path)
    conn = sqlite3.connect(path)
    added: list[str] = []
    try:
        conn.execute("BEGIN IMMEDIATE")
        table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='users'"
        ).fetchone()
        if table is None:
            raise ValueError("users table is missing")
        columns = {
            row[1]: row[2].upper() for row in conn.execute("PRAGMA table_info(users)")
        }
        for name, expected_type in METADATA_COLUMNS.items():
            if name in columns:
                if columns[name] != expected_type:
                    raise ValueError(
                        f"existing {name} type is {columns[name]}, expected {expected_type}"
                    )
                continue
            conn.execute(f"ALTER TABLE users ADD COLUMN {name} {expected_type}")
            added.append(name)
            if inject_failure_after is not None and len(added) >= inject_failure_after:
                raise RuntimeError("INJECTED_MIGRATION_FAILURE")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    after = database_summary(path)
    return {
        "operation": "COPY_ONLY_METADATA_MIGRATION",
        "added_columns": added,
        "idempotent_noop": not added,
        "before": before,
        "after": after,
    }


def restore_backup_to_new(backup: str | Path, destination: str | Path) -> dict[str, Any]:
    """Restore into a new path; never replace an existing database."""
    result = sqlite_backup_read_only(backup, destination)
    return {"operation": "RESTORE_TO_NEW_PATH", "restored": result}


def main() -> int:
    parser = argparse.ArgumentParser(description="G1 copy-only metadata migration")
    subparsers = parser.add_subparsers(dest="command", required=True)

    backup = subparsers.add_parser("backup")
    backup.add_argument("--source", required=True)
    backup.add_argument("--destination", required=True)

    migrate = subparsers.add_parser("migrate")
    migrate.add_argument("--database", required=True)

    restore = subparsers.add_parser("restore")
    restore.add_argument("--backup", required=True)
    restore.add_argument("--destination", required=True)

    args = parser.parse_args()
    if args.command == "backup":
        result = sqlite_backup_read_only(args.source, args.destination)
    elif args.command == "migrate":
        result = migrate_database(args.database)
    else:
        result = restore_backup_to_new(args.backup, args.destination)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
