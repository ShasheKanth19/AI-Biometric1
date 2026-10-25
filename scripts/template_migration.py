"""G1 migration rehearsal: source is read-only; all writes go to NEW copies.

Run with ``python -m scripts.template_migration --repo ... --source ... --out ...``.
The private output contains credentials and embeddings. Never publish it.
Rollback creates a new restored copy; this tool cannot deploy or restore in place.
"""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3

from scripts.template_integrity import database_hashes, sha256


ADDITIONS = {'model_sha256': 'TEXT', 'n_enroll_images': 'INTEGER', 'quality_summary': 'TEXT'}


def quote(name):
    return '"' + name.replace('"', '""') + '"'


def _copy_readonly(source, destination):
    # Exclusive creation prevents overwrite, including a symlink/hardlink target.
    with destination.open('xb'):
        pass
    os.chmod(destination, 0o600)
    with closing(sqlite3.connect(source.resolve().as_uri() + '?mode=ro', uri=True)) as reader:
        reader.execute('PRAGMA query_only=ON')
        with closing(sqlite3.connect(destination)) as writer:
            reader.backup(writer)


def _json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      default=lambda x: {'blob_hex': x.hex()}).encode()


def _schema(connection):
    return connection.execute(
        "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
    ).fetchall()


def _columns(connection):
    names = [r[0] for r in connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    return {name: [r[1] for r in connection.execute('PRAGMA table_info(' + quote(name) + ')')]
            for name in names}


def _content_hashes(connection, columns):
    result = {}
    for table, fields in columns.items():
        rows = connection.execute('SELECT ' + ','.join(map(quote, fields)) +
                                  ' FROM ' + quote(table)).fetchall()
        # Sorting encoded rows handles NULL and binary values without exposing them.
        digest = hashlib.sha256()
        for row in sorted(_json_bytes(row) for row in rows):
            digest.update(len(row).to_bytes(8, 'big'))
            digest.update(row)
        result[table] = digest.hexdigest()
    return result


def _add_column(connection, name, kind):
    connection.execute('ALTER TABLE users ADD COLUMN ' + quote(name) + ' ' + kind)


def _apply_schema(connection):
    """Transactional DDL. Called only on the newly created rehearsal DB."""
    connection.execute('BEGIN IMMEDIATE')
    try:
        columns = {r[1]: r[2].upper() for r in connection.execute('PRAGMA table_info(users)')}
        if not {'user_id', 'embedding'} <= set(columns):
            raise ValueError('Missing users table or required columns')
        for name, kind in ADDITIONS.items():
            if name in columns and columns[name] != kind:
                raise ValueError('Existing metadata column has an incompatible declared type')
        added = []
        for name, kind in ADDITIONS.items():
            if name not in columns:
                _add_column(connection, name, kind)
                added.append(name)
        connection.commit()
        return added
    except BaseException:
        connection.rollback()
        raise


def run_trial(repo, source, output):
    repo, source, output = (Path(p).resolve() for p in (repo, source, output))
    if not source.is_file():
        raise ValueError('Source must be an existing SQLite database')
    if output == source.parent or output.is_relative_to(source.parent):
        raise ValueError('Output must be outside the source database directory')
    if not (repo / 'server/config.py').is_file():
        raise ValueError('Repository config not found')
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    backup, migrated, restored = [output / name for name in
                                  ('private_backup.db', 'private_migrated.db', 'private_restored.db')]
    before = database_hashes(source)
    (output / 'source_before.json').write_text(json.dumps(before, indent=2) + '\n')
    try:
        _copy_readonly(source, backup)
        backup_before = sha256(backup)
        with closing(sqlite3.connect(backup.as_uri() + '?mode=ro', uri=True)) as original:
            original_columns = _columns(original)
            original_schema = _schema(original)
            original_content = _content_hashes(original, original_columns)
        _copy_readonly(backup, migrated)
        migrated_before = sha256(migrated)
        with closing(sqlite3.connect(migrated)) as trial:
            added = _apply_schema(trial)
            preserved = _content_hashes(trial, original_columns) == original_content
            historical_null = all(trial.execute(
                'SELECT count(*) FROM users WHERE ' + quote(name) + ' IS NOT NULL'
            ).fetchone()[0] == 0 for name in added)
            integrity = [r[0] for r in trial.execute('PRAGMA integrity_check')]
            idempotent_added = _apply_schema(trial)
        migrated_after = sha256(migrated)
        _copy_readonly(backup, restored)
        with closing(sqlite3.connect(restored.as_uri() + '?mode=ro', uri=True)) as restore:
            restore_schema_equal = _schema(restore) == original_schema
            restore_content_equal = _content_hashes(restore, original_columns) == original_content
            restore_integrity = [r[0] for r in restore.execute('PRAGMA integrity_check')]
        report = {'scope': 'Copy-only rehearsal; original and runtime code unmodified',
                  'added_nullable_columns': added, 'second_migration_added_columns': idempotent_added,
                  'old_schema_columns_and_all_table_contents_preserved': preserved,
                  'new_historical_metadata_remains_null': historical_null,
                  'migrated_integrity_check': integrity,
                  'restore_schema_equal': restore_schema_equal,
                  'restore_all_table_contents_equal': restore_content_equal,
                  'restored_integrity_check': restore_integrity,
                  'backup_sha256_before': backup_before, 'backup_sha256_after': sha256(backup),
                  'migrated_copy_sha256_before': migrated_before,
                  'migrated_copy_sha256_after': migrated_after,
                  'restored_copy_sha256': sha256(restored),
                  'sqlite_version': sqlite3.sqlite_version,
                  'copy_paths': {'backup': str(backup), 'migrated': str(migrated), 'restored': str(restored)},
                  'no_status_or_template_updates': True,
                  'unknown_model_and_consent_provenance_not_backfilled': True}
    finally:
        after = database_hashes(source)
        (output / 'source_after.json').write_text(json.dumps(after, indent=2) + '\n')
    report.update({'source_hashes_before': before, 'source_hashes_after': after,
                   'source_unchanged': before == after})
    (output / 'migration_trial.json').write_text(json.dumps(report, indent=2) + '\n')
    if not all([before == after, report['backup_sha256_before'] == report['backup_sha256_after'],
                preserved, historical_null, not idempotent_added,
                integrity == ['ok'], restore_schema_equal, restore_content_equal,
                restore_integrity == ['ok']]):
        raise RuntimeError('Migration rehearsal acceptance failed; inspect private output')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    report = run_trial(args.repo, args.source, args.out)
    print(json.dumps({k: report[k] for k in ('added_nullable_columns', 'source_unchanged',
                                           'restore_schema_equal', 'restore_all_table_contents_equal')}, indent=2))


if __name__ == '__main__':
    main()
