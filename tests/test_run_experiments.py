"""Entire development/test lifecycle on explicit nonimage synthetic fixtures."""
import copy
import csv
import json
from pathlib import Path

import numpy as np
import pytest

from scripts.dataset_protocol import FIELDS, freeze_split, sha256, validate_dataset
from scripts.run_experiments import (OpenCVPipeline, check_review, check_vector, digest,
                                    load_export, read_protocol, run, validate_bundle, verify_export)


class FixturePipeline:
    is_fixture = True
    def __init__(self, fail_probe=False, duplicate=False, invalid=False):
        self.calls = []
        self.fail_probe, self.duplicate, self.invalid = fail_probe, duplicate, invalid

    @staticmethod
    def fingerprint():
        return {'dimension': 16, 'source': 'SYNTHETIC_FIXTURE_NOT_A_MODEL'}

    def extract(self, path, aligned, quality):
        subject, index = map(int, Path(path).read_text().split(','))
        self.calls.append((subject, index, aligned, quality))
        vector = np.eye(16)[1 if self.duplicate else subject]
        if self.invalid:
            vector = np.full(16, float('nan'))
        return {'embedding': None if self.fail_probe and index == 5 else vector,
                'reason': 'FIXTURE_REJECTION' if self.fail_probe and index == 5 else 'FIXTURE_OK',
                'quality_score': 100, 'metrics': {'face_count': 1}}


@pytest.fixture
def study(tmp_path):
    root = tmp_path / 'private'
    root.mkdir()
    rows = []
    # Four enrolled and four unknown subjects: two of each in both partitions.
    for subject in range(1, 9):
        roles = ['enroll'] * 5 + ['probe_genuine'] * 5 if subject <= 4 else ['nonenrolled'] * 5
        for index, role in enumerate(roles):
            path = root / f'{subject}-{index}.dat'
            path.write_text(f'{subject},{index}')
            rows.append(dict(zip(FIELDS, [f'I{subject:03d}_{index:02d}', f'P{subject:03d}', role,
                'S1' if role == 'enroll' else 'S2', path.name, sha256(path), 'fixture',
                '2026-10-25', 'controlled', 'frontal', 'none'])))
    manifest = root / 'manifest.csv'
    with manifest.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    authorization = root / 'authorization.json'
    authorization.write_text('{"data_kind":"synthetic_fixture"}')
    split = root / 'split.json'
    freeze_split(validate_dataset(root, manifest, authorization), split, seed=0)
    protocol = root / 'protocol.json'
    protocol.write_text(json.dumps({'schema_version': 1, 'systems': ['B0','B1','B2','B3'],
        'enrollment_sizes': [3,5], 'seed': 0, 'bootstrap_resamples': 5,
        'quality_policy': 'current_pipeline_provisional', 'decision_policy': {
        'margin_threshold': .1, 'confidence_low': .5, 'confidence_high': .75,
        'margin_cap': .3, 'weight_similarity': .5, 'weight_margin': .3, 'weight_quality': .2}}))
    return root, manifest, authorization, split, protocol, rows


def execute(study, output, **kwargs):
    return run(*study[:5], output, pipeline=kwargs.pop('pipeline', FixturePipeline()), **kwargs)


def test_development_test_freeze_no_leakage_and_repeat_guard(study, tmp_path):
    dev = tmp_path / 'development'
    pipeline = FixturePipeline()
    result = execute(study, dev, pipeline=pipeline)
    assert len(result['variants']) == 7 and result['study_status'] == 'SYNTHETIC_SOFTWARE_VALIDATION_ONLY'
    split = json.loads(study[3].read_text())
    dev_subjects = set(split['partitions']['development']['enrolled'] + split['partitions']['development']['nonenrolled'])
    assert all(f'P{s:03d}' in dev_subjects for s, *_ in pipeline.calls)
    heldout = tmp_path / 'test'
    test_pipeline = FixturePipeline()
    execute(study, heldout, stage='test', development_run=dev, pipeline=test_pipeline)
    assert verify_export(*study[:5], heldout, development_run=dev, pipeline=test_pipeline,
                         analysis_out=tmp_path / 'regenerated.json')['valid']
    assert json.loads((tmp_path / 'regenerated.json').read_text()) == json.loads((heldout / 'analysis.json').read_text())
    assert all(f'P{s:03d}' not in dev_subjects for s, *_ in test_pipeline.calls)
    assert (dev / 'heldout_receipt.json').exists()
    repeated = FixturePipeline()
    with pytest.raises(FileExistsError):
        execute(study, tmp_path / 'test_again', stage='test', development_run=dev, pipeline=repeated)
    assert not repeated.calls


def test_failed_probes_retained_and_fte_recorded(study, tmp_path):
    output = tmp_path / 'failures'
    execute(study, output, pipeline=FixturePipeline(fail_probe=True))
    bundle = json.loads((output / 'bundle.json').read_text())
    for data in bundle['variants'].values():
        assert len(data['records']) == 20
        assert any(r['acquisition_failed'] for r in data['records'])
    duplicate = tmp_path / 'duplicates'
    execute(study, duplicate, pipeline=FixturePipeline(duplicate=True))
    data = json.loads((duplicate / 'bundle.json').read_text())
    assert all(t['reason'] == 'EXACT_DUPLICATE_TEMPLATE_REVIEW'
               for variant in data['variants'].values() for t in variant['templates'])
    with pytest.raises(ValueError, match='calibration incomplete'):
        execute(study, tmp_path / 'blocked_test', stage='test', development_run=duplicate)


@pytest.mark.parametrize('mutation', ['duplicate', 'binding', 'probe_hash', 'reference', 'missing'])
def test_bundle_rejects_provenance_or_comparison_corruption(study, tmp_path, mutation):
    output = tmp_path / 'development'
    execute(study, output)
    bundle = json.loads((output / 'bundle.json').read_text())
    bindings = json.loads((output / 'run_metadata.json').read_text())['bindings']
    record = bundle['variants']['B1_n1']['records'][0]
    if mutation == 'duplicate':
        record['scores'].append(copy.deepcopy(record['scores'][0]))
    elif mutation == 'binding':
        record['scores'][0]['pipeline_fingerprint'] = 'changed'
    elif mutation == 'probe_hash':
        record['probe_image_sha256'] = 'changed'
    elif mutation == 'reference':
        record['scores'][0]['reference_subject_id'] = 'P999'
    else:
        record['scores'].pop()
    with pytest.raises(ValueError):
        validate_bundle(bundle, study[5], json.loads(study[3].read_text()), bindings)


def test_modified_export_and_protocol_prevent_test_execution(study, tmp_path):
    dev = tmp_path / 'development'
    execute(study, dev)
    (dev / 'operating_points.json').write_text('{}')
    with pytest.raises(ValueError, match='artifact hash'):
        execute(study, tmp_path / 'test', stage='test', development_run=dev)


def test_mismatched_protocol_prevents_test_execution(study, tmp_path):
    dev = tmp_path / 'development'
    execute(study, dev)
    protocol = json.loads(study[4].read_text())
    protocol['seed'] = 100
    study[4].write_text(json.dumps(protocol))
    pipeline = FixturePipeline()
    with pytest.raises(ValueError, match='mismatch'):
        execute(study, tmp_path / 'test', stage='test', development_run=dev, pipeline=pipeline)
    assert not pipeline.calls


def test_all_invalid_embeddings_become_failures_not_scores(study, tmp_path):
    output = tmp_path / 'invalid'
    execute(study, output, pipeline=FixturePipeline(invalid=True))
    analysis = json.loads((output / 'analysis.json').read_text())
    assert all(v['fte']['failed'] == v['fte']['attempted'] for v in analysis['variants'].values())
    assert check_vector([float('nan')], 1) is None


def test_human_review_blocked_before_extraction():
    with pytest.raises(ValueError, match='human review'):
        check_review({'data_kind': 'human_participants'}, {'manifest_sha256':'a',
            'split_sha256':'b','protocol_sha256':'c'}, None, 'development', {'bootstrap_resamples':1000})


def test_real_pipeline_rejects_empty_and_corrupt_files_without_decoding_error(tmp_path):
    # Exercise real OpenCV decoder with no model loading or face image access.
    pipeline = object.__new__(OpenCVPipeline)
    for name, data in [('empty.dat', b''), ('corrupt.dat', b'not an image')]:
        path = tmp_path / name
        path.write_bytes(data)
        assert pipeline.extract(path, True, True)['reason'] == 'DECODE_FAILED'


def test_human_split_freeze_requires_specific_approval(study, tmp_path):
    validated = validate_dataset(*study[:3])
    validated['data_kind'] = 'human_participants'  # synthetic parser check only
    with pytest.raises(ValueError, match='freeze approval'):
        freeze_split(validated, tmp_path / 'unapproved.json')


def test_wrong_dimension_and_zero_norm_rejected():
    assert check_vector([1, 0], 16) is None
    assert check_vector(np.zeros(16), 16) is None
    assert check_vector(np.eye(16)[0], 16) is not None


def test_bundle_rejects_omitted_variants(study, tmp_path):
    output = tmp_path / 'development'
    execute(study, output)
    bundle = json.loads((output / 'bundle.json').read_text())
    bindings = json.loads((output / 'run_metadata.json').read_text())['bindings']
    expected = set(bundle['variants'])
    del bundle['variants']['B1_n1']
    with pytest.raises(ValueError, match='variants'):
        validate_bundle(bundle, study[5], json.loads(study[3].read_text()), bindings, expected)
