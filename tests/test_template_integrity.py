"""Synthetic structural fixtures only; no application startup or real images."""
import json
from pathlib import Path
import sqlite3

import pytest

from scripts.template_integrity import audit, decode_vector, inspect_database, read_contract, sha256


CONTRACT = {'EMBEDDING_DIMENSION': 128, 'EMBEDDING_MODEL_NAME': 'test_model',
            'EMBEDDING_PIPELINE_VERSION': 'test_pipeline'}


def create_db(path, rows, metadata=True):
    with sqlite3.connect(path) as connection:
        connection.execute('CREATE TABLE users (user_id TEXT PRIMARY KEY, embedding TEXT' +
                           (', embedding_dimension INTEGER, model_name TEXT, pipeline_version TEXT, template_status TEXT' if metadata else '') + ')')
        connection.executemany('INSERT INTO users VALUES (' + ','.join('?' * len(rows[0])) + ')', rows)


def row(name, vector, dim=128, model='test_model', pipeline='test_pipeline', status='ACTIVE'):
    return (name, json.dumps(vector), dim, model, pipeline, status)


@pytest.mark.parametrize('raw', ['null', '{}', '[]', '[true]', '[[1]]', '["1"]',
                                      '[NaN]', '[Infinity]', '[0,0]', 'garbage'])
def test_rejects_malformed_vectors(raw):
    vector, reason = decode_vector(raw)
    assert vector is None and reason


def test_classification_and_duplicate_audit_does_not_mutate(tmp_path):
    path = tmp_path / 'fixture.db'
    vector = [1.] + [0.] * 127
    rows = [row('secret-person-a', vector), row('secret-person-b', vector),
            row('legacy', [1.] + [0.] * 511, dim=512),
            row('zero', [0.] * 128), row('scaled', [2.] + [0.] * 127),
            row('unknown', vector, model=None), row('wrong', vector, pipeline='other'),
            row('declared-wrong-dimension', vector, dim=512),
            row('inactive', vector, status='REQUIRES_REENROLLMENT')]
    create_db(path, rows)
    before = sha256(path)
    result = inspect_database(path, CONTRACT)
    assert result['sqlite_integrity_check'] == ['ok']
    assert result['classification_counts'] == {
        'COMPATIBLE_DECLARED': 2, 'LEGACY_DIMENSION': 1, 'INVALID': 1,
        'NOT_UNIT_NORMALIZED': 1, 'METADATA_UNKNOWN': 1,
        'METADATA_MISMATCH_OR_INACTIVE': 3}
    assert len(result['exact_duplicate_pairs']) == 15  # six identical numeric vectors
    assert result['model_hash_linkage_unknown_count'] == len(rows)
    assert sha256(path) == before
    assert 'secret-person' not in json.dumps(result)
    assert 'embedding":' not in json.dumps(result)


def test_missing_schema_metadata_stays_unknown(tmp_path):
    path = tmp_path / 'old.db'
    create_db(path, [('private-id', json.dumps([1.] + [0.] * 127))], metadata=False)
    result = inspect_database(path, CONTRACT)
    assert result['classification_counts'] == {'METADATA_UNKNOWN': 1}
    assert result['templates'][0]['model_hash_linkage'] == 'UNKNOWN'
    assert not result['templates'][0]['declared_contract_matches']


def test_true_near_duplicate_and_orthogonal_vectors(tmp_path):
    path = tmp_path / 'pairs.db'
    create_db(path, [row('a', [1.] + [0.] * 127),
                     row('b', [0.9999995, 0.001] + [0.] * 126),
                     row('c', [0., 1.] + [0.] * 126)])
    result = inspect_database(path, CONTRACT)
    assert not result['exact_duplicate_pairs']
    assert len(result['near_duplicate_pairs_gt_0_999_including_exact']) == 1


def test_consistent_backup_and_refuse_overwrite_or_source_directory(tmp_path):
    repo = tmp_path / 'repo'
    (repo / 'server').mkdir(parents=True)
    (repo / 'server/config.py').write_text('class Config:\n' + ''.join(
        f'    {key} = {value!r}\n' for key, value in CONTRACT.items()))
    source = tmp_path / 'original' / 'original.db'
    source.parent.mkdir()
    create_db(source, [row('private-id', [1.] + [0.] * 127)])
    before = sha256(source)
    output = tmp_path / 'isolated'
    result = audit(repo, source, output)
    assert result['source_unchanged'] and result['copy_unchanged']
    assert sha256(source) == before
    assert inspect_database(output / 'private_snapshot.db', CONTRACT)['row_count'] == 1
    assert read_contract(repo) == CONTRACT
    with pytest.raises(FileExistsError):
        audit(repo, source, output)
    with pytest.raises(ValueError):
        audit(repo, source, source.parent / 'child')
    assert sha256(source) == before


def test_missing_source_does_not_create_database(tmp_path):
    with pytest.raises(ValueError):
        audit(tmp_path, tmp_path / 'missing.db', tmp_path / 'out')
    assert not (tmp_path / 'missing.db').exists()
