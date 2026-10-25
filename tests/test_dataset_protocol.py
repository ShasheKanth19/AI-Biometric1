"""Synthetic byte fixtures only. These are not participant images or consent."""
import csv
import json
from pathlib import Path

import pytest

from scripts.dataset_protocol import FIELDS, freeze_split, sha256, validate_dataset, verify_split


def write_manifest(path, rows):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture
def dataset(tmp_path):
    root = tmp_path / 'private'
    root.mkdir()
    rows = []
    for index in range(1, 5):
        roles = ['enroll'] * 3 + ['probe_genuine'] * 5 if index < 3 else ['nonenrolled'] * 5
        for number, role in enumerate(roles):
            name = f'fixture-{index}-{number}.dat'
            path = root / name
            path.write_bytes(f'SYNTHETIC NONIMAGE {index} {number}'.encode())
            rows.append(dict(zip(FIELDS, [f'I{index}-{number}', f'P{index:03d}', role,
                                         'S1' if role == 'enroll' else 'S2', name, sha256(path),
                                         'synthetic device', '2026-10-25', 'controlled', 'frontal', 'none'])))
    manifest = root / 'manifest.csv'
    write_manifest(manifest, rows)
    authorization = root / 'authorization.json'
    authorization.write_text(json.dumps({'data_kind': 'synthetic_fixture'}))
    return root, manifest, authorization, rows


def validate(data):
    return validate_dataset(*data[:3])


def test_validate_freeze_verify_and_refuse_overwrite(dataset, tmp_path):
    report = validate(dataset)
    assert report['image_count'] == 26 and report['subject_count'] == 4
    assert not report['image_semantics_and_face_count_checked']
    assert not report['human_authorization_independently_verified']
    split = tmp_path / 'split.json'
    result = freeze_split(report, split, seed=42)
    assert len(result['partitions']['development']['enrolled']) == 1
    assert verify_split(report, split)['valid']
    before = split.read_bytes()
    with pytest.raises(FileExistsError):
        freeze_split(report, split)
    assert split.read_bytes() == before


def test_split_is_reproducible(dataset, tmp_path):
    report = validate(dataset)
    first = freeze_split(report, tmp_path / 'a.json', seed=7)
    second = freeze_split(report, tmp_path / 'b.json', seed=7)
    assert first == second


def test_file_mutation_invalidates_manifest(dataset):
    root, _, _, rows = dataset
    (root / rows[0]['relative_path']).write_bytes(b'changed')
    with pytest.raises(ValueError, match='hash mismatch'):
        validate(dataset)


def test_identical_content_rejected_even_with_different_paths(dataset):
    root, manifest, _, rows = dataset
    (root / rows[1]['relative_path']).write_bytes((root / rows[0]['relative_path']).read_bytes())
    rows[1]['sha256'] = rows[0]['sha256']
    write_manifest(manifest, rows)
    with pytest.raises(ValueError, match='Duplicate file content'):
        validate(dataset)


@pytest.mark.parametrize('change', ['session', 'role', 'missing', 'path', 'subject', 'count'])
def test_protocol_violations_rejected(dataset, change):
    _, manifest, _, rows = dataset
    if change == 'session':
        rows[3]['session'] = 'S1'
    elif change == 'role':
        rows[3]['role'] = 'nonenrolled'
    elif change == 'missing':
        rows[3]['device'] = ''
    elif change == 'path':
        rows[3]['relative_path'] = '../outside.dat'
    elif change == 'subject':
        rows[3]['subject_id'] = 'a real name'
    else:
        rows.pop(0)
    write_manifest(manifest, rows)
    with pytest.raises(ValueError):
        validate(dataset)


def test_human_data_requires_attestation_covering_all_subjects(dataset):
    _, _, authorization, _ = dataset
    authorization.write_text(json.dumps({'data_kind': 'human_participants'}))
    with pytest.raises(ValueError, match='attestation'):
        validate(dataset)
    # A test attestation checks parser behavior only; it is NOT real approval.
    authorization.write_text(json.dumps({'data_kind': 'human_participants',
        'human_review_confirmed': True, 'approved_for_research': True,
        'ethics_reference': 'SYNTHETIC TEST ONLY', 'consent_record_reference': 'SYNTHETIC TEST ONLY',
        'consented_subjects': ['P001', 'P002', 'P003', 'P004']}))
    assert not validate(dataset)['human_authorization_independently_verified']


def test_modified_manifest_does_not_match_frozen_split(dataset, tmp_path):
    _, manifest, _, rows = dataset
    split = tmp_path / 'split.json'
    freeze_split(validate(dataset), split)
    rows[0]['condition_lighting'] = 'different'
    write_manifest(manifest, rows)
    with pytest.raises(ValueError, match='does not match'):
        verify_split(validate(dataset), split)


def test_subject_leakage_in_split_is_rejected(dataset, tmp_path):
    report = validate(dataset)
    split = tmp_path / 'split.json'
    freeze_split(report, split)
    content = json.loads(split.read_text())
    content['partitions']['test']['enrolled'] = content['partitions']['development']['enrolled']
    split.write_text(json.dumps(content))
    with pytest.raises(ValueError, match='leakage'):
        verify_split(report, split)


def test_split_requires_unknown_subjects_in_both_partitions(dataset, tmp_path):
    report = validate(dataset)
    report['nonenrolled_subjects'] = ['P003']
    with pytest.raises(ValueError):
        freeze_split(report, tmp_path / 'split.json')
    assert not (tmp_path / 'split.json').exists()
