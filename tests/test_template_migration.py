"""Only synthetic SQLite fixtures. No participant/image/model access."""
from contextlib import closing
import json
import sqlite3

import pytest

from scripts import template_migration as migration
from scripts.template_integrity import sha256


@pytest.fixture
def fixture_db(tmp_path):
    source = tmp_path / 'source' / 'fixture.db'
    source.parent.mkdir()
    with closing(sqlite3.connect(source)) as connection:
        connection.execute('CREATE TABLE users(user_id TEXT PRIMARY KEY, embedding TEXT, template_status TEXT)')
        connection.execute('INSERT INTO users VALUES(?,?,?)',
                           ('P001', json.dumps([1.] + [0.] * 127), 'ACTIVE'))
        connection.execute('INSERT INTO users VALUES(?,?,?)', ('P002', 'malformed', 'REQUIRES_REENROLLMENT'))
        connection.execute('CREATE TABLE opaque_data(payload BLOB)')
        connection.execute('INSERT INTO opaque_data VALUES(?)', (b'\x00\xff',))
        connection.commit()
    repo = tmp_path / 'repo'
    (repo / 'server').mkdir(parents=True)
    (repo / 'server/config.py').write_text('# synthetic repository marker\n')
    return repo, source


def test_trial_preserves_source_and_restores_schema_and_data(fixture_db, tmp_path):
    repo, source = fixture_db
    before = sha256(source)
    report = migration.run_trial(repo, source, tmp_path / 'trial')
    assert report['source_unchanged'] and sha256(source) == before
    assert report['old_schema_columns_and_all_table_contents_preserved']
    assert report['new_historical_metadata_remains_null']
    assert report['added_nullable_columns'] == list(migration.ADDITIONS)
    assert report['second_migration_added_columns'] == []
    assert report['restore_schema_equal'] and report['restore_all_table_contents_equal']
    assert report['migrated_integrity_check'] == report['restored_integrity_check'] == ['ok']
    assert report['backup_sha256_before'] == report['backup_sha256_after']


def test_ddl_failure_rolls_back_all_added_columns(fixture_db, monkeypatch):
    _, source = fixture_db
    original_add = migration._add_column
    calls = []
    def fail_after_first(connection, name, kind):
        calls.append(name)
        if len(calls) == 2:
            raise sqlite3.OperationalError('synthetic fault injection')
        original_add(connection, name, kind)
    monkeypatch.setattr(migration, '_add_column', fail_after_first)
    with closing(sqlite3.connect(source)) as connection:
        before_schema = migration._schema(connection)
        before_content = migration._content_hashes(connection, migration._columns(connection))
        with pytest.raises(sqlite3.OperationalError):
            migration._apply_schema(connection)
        assert len(calls) == 2
        assert migration._schema(connection) == before_schema
        assert migration._content_hashes(connection, migration._columns(connection)) == before_content


def test_existing_metadata_is_not_overwritten(fixture_db):
    _, source = fixture_db
    with closing(sqlite3.connect(source)) as connection:
        migration._apply_schema(connection)
        connection.execute('UPDATE users SET model_sha256=?, n_enroll_images=?, quality_summary=? WHERE user_id=?',
                           ('synthetic_hash', 3, '{"synthetic":true}', 'P001'))
        connection.commit()
        before = migration._content_hashes(connection, migration._columns(connection))
        assert migration._apply_schema(connection) == []
        assert migration._content_hashes(connection, migration._columns(connection)) == before


def test_wrong_existing_column_type_is_rejected_atomically(fixture_db):
    _, source = fixture_db
    with closing(sqlite3.connect(source)) as connection:
        connection.execute('ALTER TABLE users ADD COLUMN quality_summary INTEGER')
        connection.commit()
        before = migration._schema(connection)
        with pytest.raises(ValueError):
            migration._apply_schema(connection)
        assert migration._schema(connection) == before


def test_missing_users_table_rejected():
    with closing(sqlite3.connect(':memory:')) as connection:
        with pytest.raises(ValueError):
            migration._apply_schema(connection)
        assert not connection.in_transaction


def test_refuses_existing_destination_and_source_folder(fixture_db, tmp_path):
    repo, source = fixture_db
    before = sha256(source)
    existing = tmp_path / 'existing'
    existing.mkdir()
    with pytest.raises(FileExistsError):
        migration.run_trial(repo, source, existing)
    with pytest.raises(ValueError):
        migration.run_trial(repo, source, source.parent / 'nested')
    assert sha256(source) == before


def test_snapshot_copy_does_not_overwrite_destination(fixture_db, tmp_path):
    _, source = fixture_db
    destination = tmp_path / 'existing.db'
    destination.write_bytes(b'preserved marker')
    with pytest.raises(FileExistsError):
        migration._copy_readonly(source, destination)
    assert destination.read_bytes() == b'preserved marker'


def test_missing_source_never_created(fixture_db, tmp_path):
    repo, _ = fixture_db
    missing = tmp_path / 'missing.db'
    with pytest.raises(ValueError):
        migration.run_trial(repo, missing, tmp_path / 'trial')
    assert not missing.exists()
