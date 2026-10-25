"""Staged Phase 3 runner. No server startup or biometric DB connection.

Run development first; review its policy file before the test stage. Human data
requires explicit review records bound to the manifest/split/protocol hashes.
Only in-memory templates are used. Output folders cannot be overwritten.
"""
import argparse
from collections import defaultdict
import csv
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import platform
import subprocess
import time

import numpy as np

from scripts.dataset_protocol import validate_dataset, verify_split, sha256
from scripts.study_metrics import choose_threshold, rates, subject_bootstrap, verification_curves
from scripts.template_integrity import database_hashes

ROOT = Path(__file__).resolve().parents[1]
SYSTEMS = {'B0', 'B1', 'B2', 'B3'}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def write_json(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n')


def read_protocol(path):
    protocol = json.loads(Path(path).read_text())
    if protocol.get('schema_version') != 1:
        raise ValueError('Unsupported protocol version')
    systems, sizes = protocol.get('systems', []), protocol.get('enrollment_sizes', [])
    if not systems or len(systems) != len(set(systems)) or not set(systems) <= SYSTEMS:
        raise ValueError('Invalid baseline systems')
    if not sizes or len(sizes) != len(set(sizes)) or not set(sizes) <= {3, 5}:
        raise ValueError('Enrollment sizes must be unique values in 3,5')
    if protocol.get('quality_policy') != 'current_pipeline_provisional':
        raise ValueError('Only the unchanged, explicitly provisional pipeline quality policy is supported')
    if type(protocol.get('seed')) is not int or type(protocol.get('bootstrap_resamples')) is not int or protocol['bootstrap_resamples'] < 1:
        raise ValueError('Invalid bootstrap configuration')
    policy = protocol.get('decision_policy', {})
    required = ('margin_threshold', 'confidence_low', 'confidence_high', 'margin_cap',
                'weight_similarity', 'weight_margin', 'weight_quality')
    if any(type(policy.get(k)) not in (int, float) or not math.isfinite(policy[k]) for k in required):
        raise ValueError('Decision policy must explicitly declare finite numeric parameters')
    if (not 0 <= policy['margin_threshold'] <= 2 or policy['margin_cap'] <= 0 or
            not 0 <= policy['confidence_low'] <= policy['confidence_high'] <= 1 or
            any(policy[k] < 0 for k in required if k.startswith('weight_')) or
            abs(sum(policy[k] for k in required if k.startswith('weight_')) - 1) > 1e-8):
        raise ValueError('Invalid decision-policy bounds/weights')
    return protocol


def variants(protocol):
    return [(system, n, f'{system}_n{n}') for system in protocol['systems']
            for n in ([1] if system == 'B1' else protocol['enrollment_sizes'])]


class OpenCVPipeline:
    is_fixture = False

    @staticmethod
    def fingerprint():
        from server.config import config
        models = [config.ONNX_MODEL_PATH, config.LANDMARK_MODEL_PATH,
                  config.DETECTOR_PROTO_PATH, config.DETECTOR_MODEL_PATH]
        code = ['server/config.py', 'server/decision_engine.py', 'scripts/utils.py',
                'scripts/quality_assessment.py', 'scripts/run_experiments.py',
                'scripts/study_metrics.py', 'scripts/verification_metrics.py', 'scripts/dataset_protocol.py']
        return {'models': {Path(p).name: sha256(p) for p in models},
                'code': {p: sha256(ROOT / p) for p in code},
                'dimension': config.EMBEDDING_DIMENSION,
                'pipeline_version': config.EMBEDDING_PIPELINE_VERSION}

    def __init__(self):
        from scripts import utils
        from server.config import config
        self.config, self.utils = config, utils
        self.session, self.input_name = utils.load_onnx(config.ONNX_MODEL_PATH)
        self.detector = utils.load_dnn_detector(config.DETECTOR_PROTO_PATH, config.DETECTOR_MODEL_PATH)
        if self.detector is None:
            raise ValueError('SSD detector is required; no silent detector substitution')
        self.landmarks = utils.load_landmark_detector(config.LANDMARK_MODEL_PATH,
            config.LANDMARK_SCORE_THRESHOLD, config.LANDMARK_NMS_THRESHOLD)

    def extract(self, path, aligned, quality):
        import cv2
        from scripts.quality_assessment import assess_image_quality
        start = time.perf_counter()
        data = Path(path).read_bytes()
        try:
            image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR) if data else None
        except cv2.error:
            image = None
        if image is None:
            return {'embedding': None, 'reason': 'DECODE_FAILED', 'quality_score': 0, 'metrics': {}}
        metrics, _ = assess_image_quality(image, self.detector, conf_thresh=self.config.MIN_FACE_CONFIDENCE)
        result = {'embedding': None, 'reason': 'ACQUISITION_FAILED',
                  'quality_score': metrics.get('quality_score') or 0, 'metrics': metrics}
        if metrics.get('face_count') != 1:
            return dict(result, reason='FACE_COUNT_NOT_ONE')
        if quality and metrics.get('status') != 'PASS':
            return dict(result, reason='QUALITY_REJECTED')
        if aligned:
            self.landmarks.setInputSize((image.shape[1], image.shape[0]))
            _, faces = self.landmarks.detect(image)
            if faces is None or len(faces) != 1:
                return dict(result, reason='LANDMARK_FACE_COUNT_NOT_ONE')
            points = np.asarray(faces[0][4:14], dtype=np.float32).reshape(5, 2)
            crop = self.utils.align_face(image, points)
        else:
            crop = self.utils.detect_face(image, self.detector, conf_thresh=self.config.MIN_FACE_CONFIDENCE)
        if crop is None:
            return dict(result, reason='CROP_OR_ALIGNMENT_FAILED')
        embedding = self.utils.get_embedding(self.session, self.input_name,
            self.utils.preprocess_face(crop, normalization='raw_bgr'))
        return dict(result, embedding=embedding, reason='EXTRACTED',
                    latency_ms=(time.perf_counter() - start) * 1000)


def check_vector(value, dimension):
    if value is None:
        return None
    vector = np.asarray(value, dtype=np.float64)
    if vector.shape != (dimension,) or not np.isfinite(vector).all():
        return None
    norm = float(np.linalg.norm(vector))
    if not math.isfinite(norm) or abs(norm - 1) > 1e-3:
        return None
    return vector / norm


def decide_probe(record, system, threshold, policy):
    if record['acquisition_failed']:
        return
    ranked = sorted(record['scores'], key=lambda s: (-s['similarity'], s['reference_subject_id']))
    if not ranked:
        record['reason'] = 'NO_ENROLLED_USERS'
        return
    record['best_subject_id'] = ranked[0]['reference_subject_id']
    record['top1_similarity'] = ranked[0]['similarity']
    record['top2_similarity'] = ranked[1]['similarity'] if len(ranked) > 1 else None
    record['margin'] = ranked[0]['similarity'] - ranked[1]['similarity'] if len(ranked) > 1 else None
    if threshold is None:
        record['reason'] = 'CALIBRATION_UNDEFINED'
        return
    if system != 'B3':
        record['accepted'] = ranked[0]['similarity'] >= threshold
        record['reason'] = 'MATCH_THRESHOLD_ONLY' if record['accepted'] else 'BELOW_THRESHOLD'
        return
    from scripts.utils import compute_confidence
    from server.decision_engine import decide_authentication
    confidence = compute_confidence(ranked[0]['similarity'], record['margin'] or 0,
        record['quality_score'], policy['weight_similarity'], policy['weight_margin'],
        policy['weight_quality'], policy['margin_cap'])
    decision, reason = decide_authentication(len(ranked), ranked[0]['similarity'], record['margin'] or 0,
        confidence, threshold, policy['margin_threshold'], policy['confidence_low'], policy['confidence_high'])
    record.update(accepted=decision == 'MATCH', reason=reason, confidence_score=confidence,
                  confidence_is_probability=False)


def make_variant(rows, root, stage, system, count, variant, bindings, extract, dimension):
    enrollments = defaultdict(list)
    for row in rows:
        if row['role'] == 'enroll':
            enrollments[row['subject_id']].append(row)
    gallery, templates = {}, []
    for subject, captures in sorted(enrollments.items()):
        selected = sorted(captures, key=lambda r: r['image_id'])[:count]
        values = [extract(row, system != 'B0', system == 'B3') for row in selected]
        vectors = [v['embedding'] for v in values if v['embedding'] is not None]
        template = {'subject_id': subject, 'variant': variant,
                    'enrollment_images': [{'image_id': r['image_id'], 'sha256': r['sha256']} for r in selected],
                    'requested_count': count, 'valid_count': len(vectors), 'status': 'FAILED',
                    'reason': 'INSUFFICIENT_SELECTED_VALID_IMAGES'}
        template['template_id'] = digest([subject, variant, template['enrollment_images'], bindings])
        from server.config import config
        minimum = config.MIN_ENROLL_IMAGES if system == 'B3' else count
        if len(selected) == count and len(vectors) >= minimum:
            centroid = np.mean(vectors, axis=0)
            norm = float(np.linalg.norm(centroid))
            if math.isfinite(norm) and norm > 1e-12:
                gallery[subject] = (centroid / norm, template['template_id'])
                template.update(status='READY', reason='READY')
            else:
                template['reason'] = 'DEGENERATE_CENTROID'
        templates.append(template)
    duplicates = set()
    subjects = sorted(gallery)
    for i, subject in enumerate(subjects):
        for other in subjects[i + 1:]:
            if np.array_equal(gallery[subject][0], gallery[other][0]):
                duplicates.update((subject, other))
    for subject in duplicates:
        del gallery[subject]
    for template in templates:
        if template['subject_id'] in duplicates:
            template.update(status='FAILED', reason='EXACT_DUPLICATE_TEMPLATE_REVIEW')
    records = []
    for row in rows:
        if row['role'] == 'enroll':
            continue
        value = extract(row, system != 'B0', system == 'B3')
        vector = value['embedding']
        record = {'probe_subject_id': row['subject_id'], 'probe_image_id': row['image_id'],
                  'probe_image_sha256': row['sha256'], 'role': row['role'],
                  'partition': stage, 'variant': variant, 'system': system,
                  'conditions': {key: row[key] for key in ('condition_lighting', 'condition_pose', 'condition_other', 'device')},
                  'acquisition_failed': vector is None, 'reason': value['reason'],
                  'quality_score': value['quality_score'], 'accepted': False,
                  'best_subject_id': None, 'top1_similarity': None, 'top2_similarity': None,
                  'margin': None, 'scores': []}
        if vector is not None:
            for reference, (template, template_id) in sorted(gallery.items()):
                similarity = float(np.dot(vector, template))
                if not math.isfinite(similarity) or abs(similarity) > 1 + 1e-5:
                    raise ValueError('Invalid comparison score')
                record['scores'].append(dict(bindings, partition=stage, system=system, variant=variant,
                    enrollment_count=count, probe_subject_id=row['subject_id'], probe_image_id=row['image_id'],
                    probe_image_sha256=row['sha256'], reference_subject_id=reference, template_id=template_id,
                    comparison_id=digest([stage, variant, row['image_id'], template_id]),
                    similarity=max(-1., min(1., similarity))))
        records.append(record)
    return {'records': records, 'templates': templates}


def validate_bundle(bundle, rows, split, bindings, expected_variants=None):
    """Bind scores to authorized manifest, partition, gallery and configuration."""
    index = {r['image_id']: r for r in rows}
    stage = bundle['stage']
    partition = split['partitions'][stage]
    allowed = set(partition['enrolled'] + partition['nonenrolled'])
    expected_probes = {r['image_id'] for r in rows if r['subject_id'] in allowed and r['role'] != 'enroll'}
    comparisons = set()
    if expected_variants is not None and set(bundle['variants']) != set(expected_variants):
        raise ValueError('Missing/unexpected baseline variants')
    for variant, data in bundle['variants'].items():
        gallery = {}
        template_subjects = set()
        for template in data['templates']:
            subject = template['subject_id']
            if subject not in partition['enrolled'] or subject in template_subjects:
                raise ValueError('Template subject outside enrolled partition')
            template_subjects.add(subject)
            if template['status'] not in ('READY', 'FAILED'):
                raise ValueError('Invalid template status')
            count = template['requested_count']
            if type(count) is not int or count not in (1, 3, 5):
                raise ValueError('Invalid template enrollment size')
            selected = sorted([r for r in rows if r['role'] == 'enroll' and r['subject_id'] == subject], key=lambda r: r['image_id'])[:count]
            if template['enrollment_images'] != [{'image_id': r['image_id'], 'sha256': r['sha256']} for r in selected]:
                raise ValueError('Template enrollment selection mismatch')
            for member in template['enrollment_images']:
                capture = index.get(member['image_id'])
                if not capture or capture['role'] != 'enroll' or capture['subject_id'] != subject or capture['sha256'] != member['sha256']:
                    raise ValueError('Template enrollment provenance mismatch')
            expected_id = digest([subject, variant, template['enrollment_images'], bindings])
            if expected_id != template['template_id']:
                raise ValueError('Template identifier mismatch')
            if template['status'] == 'READY':
                gallery[template['template_id']] = subject
        if template_subjects != set(partition['enrolled']):
            raise ValueError('Missing enrolled subject outcome')
        observed = set()
        for record in data['records']:
            image_id = record['probe_image_id']
            row = index.get(image_id)
            if image_id in observed or image_id not in expected_probes or not row:
                raise ValueError('Duplicate or unauthorized probe')
            observed.add(image_id)
            if (record['probe_subject_id'] != row['subject_id'] or record['role'] != row['role'] or
                    record['probe_image_sha256'] != row['sha256'] or record['partition'] != stage or record['variant'] != variant):
                raise ValueError('Probe provenance/partition mismatch')
            seen_templates = set()
            for score in record['scores']:
                if any(score.get(k) != v for k, v in bindings.items()):
                    raise ValueError('Score model/config/dataset binding mismatch')
                if (score['partition'] != stage or score['variant'] != variant or
                        score['system'] != variant.split('_')[0] or score['enrollment_count'] != int(variant.split('_n')[1]) or
                        score['probe_image_id'] != image_id or score['probe_subject_id'] != row['subject_id'] or
                        score['probe_image_sha256'] != row['sha256'] or
                        gallery.get(score['template_id']) != score['reference_subject_id']):
                    raise ValueError('Invalid score membership')
                key = digest([stage, variant, image_id, score['template_id']])
                if key in comparisons or key != score['comparison_id']:
                    raise ValueError('Duplicate/invalid comparison identifier')
                if not math.isfinite(score['similarity']) or not -1 <= score['similarity'] <= 1:
                    raise ValueError('Invalid numeric score')
                comparisons.add(key)
                seen_templates.add(score['template_id'])
            expected = set() if record['acquisition_failed'] else set(gallery)
            if seen_templates != expected:
                raise ValueError('Incomplete probe/gallery comparisons')
        if observed != expected_probes:
            raise ValueError('Missing attempted probes')
    return True


def analyze(bundle, policies, protocol):
    report = {'variants': {}, 'paired_comparisons': {},
              'limitations': ['1:1 score metrics are conditional on successful acquisition/template generation',
                              '1:N FNIR/FPIR and FTA retain every attempted probe; FTE is separate',
                              'Quality and margin/confidence policies remain explicitly provisional',
                              'Bootstrap is conditional on fixed galleries, not a population security estimate']}
    for variant, data in bundle['variants'].items():
        threshold = policies[variant]['threshold']
        records = data['records']
        summary = {'threshold': threshold, 'rates': rates(records, threshold),
                   'verification': verification_curves(records, threshold),
                   'fte': {'failed': sum(t['status'] != 'READY' for t in data['templates']),
                           'attempted': len(data['templates'])},
                   'bootstrap': subject_bootstrap(records, threshold, protocol['bootstrap_resamples'], protocol['seed']),
                   'conditions': {}}
        for key in ('condition_lighting', 'condition_pose', 'condition_other', 'device'):
            summary['conditions'][key] = {condition: rates([r for r in records if r['conditions'][key] == condition], threshold)
                                          for condition in sorted({r['conditions'][key] for r in records})}
        report['variants'][variant] = summary
    names = sorted(bundle['variants'])
    for i, left in enumerate(names):
        for right in names[i + 1:]:
            report['paired_comparisons'][left + '_minus_' + right] = subject_bootstrap(
                bundle['variants'][left]['records'], policies[left]['threshold'],
                protocol['bootstrap_resamples'], protocol['seed'],
                paired=bundle['variants'][right]['records'], paired_threshold=policies[right]['threshold'])
    return report


def check_review(validated, bindings, review, stage, protocol):
    if validated['data_kind'] == 'synthetic_fixture':
        return
    if protocol['bootstrap_resamples'] < 1000:
        raise ValueError('Human study requires at least 1000 bootstrap resamples')
    if (not review or any(review.get(k) != bindings[k] for k in ('manifest_sha256', 'split_sha256', 'protocol_sha256')) or
            review.get('split_approved') is not True or review.get('phase2_acceptance_confirmed') is not True or
            not review.get('review_reference') or (stage == 'test' and review.get('heldout_evaluation_approved') is not True)):
        raise ValueError('Missing bound human review/Phase 2 acceptance; no participant images opened')


def load_export(directory, bindings):
    directory = Path(directory)
    metadata = json.loads((directory / 'run_metadata.json').read_text())
    if metadata['bindings'] != bindings:
        raise ValueError('Development export dataset/split/model/config mismatch')
    for filename, expected in metadata['artifact_sha256'].items():
        if Path(filename).name != filename or sha256(directory / filename) != expected:
            raise ValueError('Development export artifact hash mismatch')
    return metadata, json.loads((directory / 'bundle.json').read_text()), json.loads((directory / 'operating_points.json').read_text())


def verify_export(root, manifest, authorization, split_path, protocol_path, directory,
                  development_run=None, pipeline=None, analysis_out=None):
    """Verify and optionally regenerate analysis without decoding any images."""
    validated = validate_dataset(root, manifest, authorization)
    verify_split(validated, split_path)
    protocol = read_protocol(protocol_path)
    fingerprint = pipeline.fingerprint() if pipeline is not None else OpenCVPipeline.fingerprint()
    bindings = {'manifest_sha256': validated['manifest_sha256'], 'authorization_sha256': validated['authorization_sha256'],
                'split_sha256': sha256(split_path), 'protocol_sha256': sha256(protocol_path),
                'pipeline_fingerprint': digest(fingerprint)}
    metadata, bundle, policies = load_export(directory, bindings)
    with Path(manifest).open(newline='', encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    expected = {v for _, _, v in variants(protocol)}
    if metadata['stage'] != bundle['stage'] or bundle['stage'] not in ('development', 'test') or set(policies) != expected:
        raise ValueError('Invalid export stage/variant coverage')
    validate_bundle(bundle, rows, json.loads(Path(split_path).read_text()), bindings, expected)
    if bundle['stage'] == 'test':
        if development_run is None:
            raise ValueError('Test verification requires its development export')
        dev_metadata, dev_bundle, dev_policies = load_export(development_run, bindings)
        if (dev_bundle['stage'] != 'development' or policies != dev_policies or
                sha256(Path(development_run) / 'run_metadata.json') != metadata['development_run_metadata_sha256']):
            raise ValueError('Frozen development policy mismatch')
    for variant, policy in policies.items():
        threshold = policy['threshold']
        if (policy.get('selection_partition') != 'development' or policy.get('bindings') != bindings or
                policy.get('decision_policy') != protocol['decision_policy'] or
                (threshold is not None and (not isinstance(threshold, (int, float)) or not math.isfinite(threshold)))):
            raise ValueError('Invalid frozen policy')
        if bundle['stage'] == 'development' and threshold != choose_threshold(bundle['variants'][variant]['records']):
            raise ValueError('Policy was not selected by the declared development rule')
        for record in bundle['variants'][variant]['records']:
            expected_record = dict(record, accepted=False, best_subject_id=None,
                                   top1_similarity=None, top2_similarity=None, margin=None)
            decide_probe(expected_record, record['system'], threshold, protocol['decision_policy'])
            if any(record.get(k) != expected_record.get(k) for k in
                   ('accepted', 'best_subject_id', 'top1_similarity', 'top2_similarity', 'margin', 'reason', 'confidence_score')):
                raise ValueError('Decision is inconsistent with raw scores/frozen policy')
    if analysis_out:
        write_json(analysis_out, analyze(bundle, policies, protocol))
    return {'valid': True, 'stage': bundle['stage'], 'image_inference_performed': False}


def run(root, manifest, authorization, split_path, protocol_path, output, stage='development',
        review_path=None, development_run=None, pipeline=None):
    if stage not in ('development', 'test'):
        raise ValueError('Invalid stage')
    root, output = Path(root).resolve(), Path(output).resolve()
    validated = validate_dataset(root, manifest, authorization)
    verify_split(validated, split_path)
    split = json.loads(Path(split_path).read_text())
    protocol = read_protocol(protocol_path)
    protocol_hash, split_hash = sha256(protocol_path), sha256(split_path)
    bindings = {'manifest_sha256': validated['manifest_sha256'], 'authorization_sha256': validated['authorization_sha256'],
                'split_sha256': split_hash, 'protocol_sha256': protocol_hash}
    review = json.loads(Path(review_path).read_text()) if review_path else None
    check_review(validated, bindings, review, stage, protocol)
    source_before = database_hashes(ROOT / 'outputs/embeddings.db')
    pipeline = pipeline if pipeline is not None else OpenCVPipeline()
    if validated['data_kind'] == 'human_participants' and pipeline.is_fixture:
        raise ValueError('Fixture pipeline cannot evaluate human data')
    fingerprint = pipeline.fingerprint()
    bindings['pipeline_fingerprint'] = digest(fingerprint)
    dimension = fingerprint['dimension']
    with Path(manifest).open(newline='', encoding='utf-8-sig') as stream:
        all_rows = list(csv.DictReader(stream))
    expected_variants = {v for _, _, v in variants(protocol)}
    if stage == 'test':
        if development_run is None:
            raise ValueError('Test stage requires a completed development export')
        metadata, dev_bundle, policies = load_export(development_run, bindings)
        if dev_bundle['stage'] != 'development' or metadata['stage'] != 'development':
            raise ValueError('Expected development stage export')
        validate_bundle(dev_bundle, all_rows, split, bindings, expected_variants)
        if set(policies) != expected_variants or any(p['threshold'] is None for p in policies.values()):
            raise ValueError('Development calibration incomplete; held-out images not evaluated')
    else:
        policies = {}
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    if stage == 'test':
        # This prevents accidental repeated runs from the same dev export, not malicious copying.
        write_json(Path(development_run) / 'heldout_receipt.json', {'status': 'STARTED', 'bindings': bindings,
                   'output': str(output), 'review_sha256': sha256(review_path) if review_path else None})
    partition = split['partitions'][stage]
    members = set(partition['enrolled'] + partition['nonenrolled'])
    rows = [r for r in all_rows if r['subject_id'] in members]
    cache, semantic = {}, []

    def extract(row, aligned, quality):
        key = (row['image_id'], aligned, quality)
        if key not in cache:
            path = (root / row['relative_path']).resolve()
            if not path.is_relative_to(root) or sha256(path) != row['sha256']:
                raise ValueError('Image changed or escaped dataset root')
            value = pipeline.extract(path, aligned, quality)
            vector = check_vector(value.get('embedding'), dimension)
            if value.get('embedding') is not None and vector is None:
                value = dict(value, reason='INVALID_OR_INCOMPATIBLE_EMBEDDING')
            value = dict(value, embedding=vector)
            quality_score = value.get('quality_score', 0)
            if not isinstance(quality_score, (int, float)) or not math.isfinite(quality_score) or not 0 <= quality_score <= 100:
                raise ValueError('Invalid quality score')
            cache[key] = value
            semantic.append({'image_id': row['image_id'], 'subject_id': row['subject_id'],
                'role': row['role'], 'aligned': aligned, 'quality_gate': quality,
                'reason': value['reason'], 'eligible': vector is not None,
                'metrics': {k: v for k, v in value.get('metrics', {}).items()
                            if isinstance(v, (str, int, float, bool)) and (not isinstance(v, float) or math.isfinite(v))},
                'latency_ms': value.get('latency_ms')})
        return cache[key]

    bundle = {'stage': stage, 'data_kind': validated['data_kind'], 'variants': {}}
    for system, count, variant in variants(protocol):
        data = make_variant(rows, root, stage, system, count, variant, bindings, extract, dimension)
        if stage == 'development':
            policies[variant] = {'threshold': choose_threshold(data['records']),
                'selection_partition': 'development',
                'rule': 'min abs(FAR-FRR); ties smaller FAR then larger threshold',
                'decision_policy': protocol['decision_policy'], 'bindings': bindings}
        for record in data['records']:
            decide_probe(record, system, policies[variant]['threshold'], protocol['decision_policy'])
        bundle['variants'][variant] = data
    validate_bundle(bundle, all_rows, split, bindings, expected_variants)
    analysis = analyze(bundle, policies, protocol)
    validated_after = validate_dataset(root, manifest, authorization)
    if (validated_after != validated or sha256(split_path) != split_hash or sha256(protocol_path) != protocol_hash or
            pipeline.fingerprint() != fingerprint or database_hashes(ROOT / 'outputs/embeddings.db') != source_before):
        raise RuntimeError('Source/configuration changed during run; results invalid')
    write_json(output / 'bundle.json', bundle)
    write_json(output / 'operating_points.json', policies)
    write_json(output / 'analysis.json', analysis)
    write_json(output / 'semantic_checks.json', semantic)
    scores = [s for data in bundle['variants'].values() for r in data['records'] for s in r['scores']]
    with (output / 'scores.csv').open('x', newline='') as stream:
        fields = sorted(scores[0]) if scores else ['comparison_id', 'similarity']
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(scores)
    metadata = {'stage': stage, 'bindings': bindings, 'pipeline': fingerprint,
        'data_kind': validated['data_kind'], 'fixture_pipeline': pipeline.is_fixture,
        'review_sha256': sha256(review_path) if review_path else None,
        'source_db_before': source_before, 'source_db_after': database_hashes(ROOT / 'outputs/embeddings.db'),
        'platform': platform.platform(), 'python': platform.python_version(),
        'packages': {d.metadata['Name']: d.version for d in importlib.metadata.distributions()},
        'commit': subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()
                  if (ROOT / '.git').exists() else 'ISOLATED_SOURCE_COPY',
        'artifact_sha256': {p.name: sha256(p) for p in sorted(output.iterdir()) if p.is_file()},
        'study_status': 'SYNTHETIC_SOFTWARE_VALIDATION_ONLY' if validated['data_kind'] == 'synthetic_fixture'
                         else 'EXPERIMENT_EXECUTED; requires human results review'}
    if stage == 'test':
        metadata['development_run_metadata_sha256'] = sha256(Path(development_run) / 'run_metadata.json')
    write_json(output / 'run_metadata.json', metadata)
    return {'stage': stage, 'variants': sorted(bundle['variants']), 'output': str(output),
            'study_status': metadata['study_status']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('root', 'manifest', 'authorization', 'split', 'protocol', 'out'):
        parser.add_argument('--' + field, required=True, type=Path)
    parser.add_argument('--stage', choices=('development', 'test'), required=True)
    parser.add_argument('--review', type=Path)
    parser.add_argument('--development-run', type=Path)
    parser.add_argument('--verify-export', action='store_true')
    parser.add_argument('--regenerate-analysis', type=Path)
    args = parser.parse_args()
    if args.verify_export:
        print(json.dumps(verify_export(args.root, args.manifest, args.authorization, args.split, args.protocol,
                         args.out, args.development_run, analysis_out=args.regenerate_analysis), indent=2))
        return
    if args.regenerate_analysis:
        parser.error('regenerate-analysis requires verify-export')
    print(json.dumps(run(args.root, args.manifest, args.authorization, args.split, args.protocol, args.out,
                         args.stage, args.review, args.development_run), indent=2))


if __name__ == '__main__':
    main()
