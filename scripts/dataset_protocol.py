"""Read-only dataset validation and exclusive creation of a frozen subject split.

No image decoding, face detection, enrollment or database access occurs here.
Authorization input records a human attestation; software cannot verify consent.
Keep manifests, authorization records and images outside Git.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import random
import re

FIELDS = ('image_id', 'subject_id', 'role', 'session', 'relative_path', 'sha256',
          'device', 'capture_date', 'condition_lighting', 'condition_pose', 'condition_other')
ROLES = {'enroll', 'probe_genuine', 'nonenrolled'}


def sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def validate_dataset(root, manifest, authorization, min_enroll=3, max_enroll=5, min_probes=5):
    from datetime import date
    root, manifest, authorization = map(lambda x: Path(x).resolve(), (root, manifest, authorization))
    if not (1 <= min_enroll <= max_enroll) or min_probes < 1:
        raise ValueError('Invalid image-count protocol')
    manifest_hash, authorization_hash = sha256(manifest), sha256(authorization)
    attestation = json.loads(authorization.read_text())
    kind = attestation.get('data_kind')
    if kind not in ('synthetic_fixture', 'human_participants'):
        raise ValueError('Authorization must declare data_kind')
    with manifest.open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream)
        if len(reader.fieldnames or []) != len(set(reader.fieldnames or [])):
            raise ValueError('Duplicate manifest columns')
        if not set(FIELDS) <= set(reader.fieldnames or []):
            raise ValueError('Missing required manifest columns')
        rows = list(reader)
    if not rows:
        raise ValueError('Manifest is empty')
    ids, paths, hashes, groups = set(), set(), set(), defaultdict(list)
    for number, row in enumerate(rows, 2):
        if None in row or any(not (row.get(f) or '').strip() for f in FIELDS):
            raise ValueError(f'Incomplete manifest row {number}')
        if not re.fullmatch(r'P[0-9]{3,}', row['subject_id']):
            raise ValueError(f'Use pseudonymous subject IDs at row {number}')
        if not re.fullmatch(r'I[0-9]+(?:[_-][0-9]+)*', row['image_id']):
            raise ValueError(f'Use pseudonymous image IDs at row {number}')
        if row['role'] not in ROLES:
            raise ValueError(f'Unknown role at row {number}')
        date.fromisoformat(row['capture_date'])
        relative = Path(row['relative_path'])
        path = (root / relative).resolve()
        if relative.is_absolute() or not path.is_relative_to(root):
            raise ValueError(f'Path escapes dataset root at row {number}')
        if row['image_id'] in ids or path in paths:
            raise ValueError(f'Duplicate image ID or path at row {number}')
        if not re.fullmatch('[a-f0-9]{64}', row['sha256']) or sha256(path) != row['sha256']:
            raise ValueError(f'File hash mismatch at row {number}')
        if row['sha256'] in hashes:
            raise ValueError(f'Duplicate file content at row {number}; potential leakage')
        ids.add(row['image_id'])
        paths.add(path)
        hashes.add(row['sha256'])
        groups[row['subject_id']].append(row)
    enrolled, unknown = [], []
    for subject, records in sorted(groups.items()):
        counts = Counter(r['role'] for r in records)
        if counts['nonenrolled']:
            if set(counts) != {'nonenrolled'} or counts['nonenrolled'] < min_probes:
                raise ValueError('Unknown subjects must have only nonenrolled probes, with sufficient images')
            unknown.append(subject)
        else:
            if not (min_enroll <= counts['enroll'] <= max_enroll) or counts['probe_genuine'] < min_probes:
                raise ValueError('Enrolled subject has insufficient enrollment/probe images')
            enroll_sessions = {r['session'] for r in records if r['role'] == 'enroll'}
            probe_sessions = {r['session'] for r in records if r['role'] == 'probe_genuine'}
            if len(enroll_sessions) != 1 or enroll_sessions & probe_sessions:
                raise ValueError('Enrollment must use one session; probes must use separate sessions')
            enrolled.append(subject)
    if kind == 'human_participants':
        if (attestation.get('human_review_confirmed') is not True or
                attestation.get('approved_for_research') is not True or
                not attestation.get('ethics_reference') or not attestation.get('consent_record_reference') or
                not set(groups) <= set(attestation.get('consented_subjects', []))):
            raise ValueError('Missing human attestation of approval/consent covering all subjects')
    if sha256(manifest) != manifest_hash or sha256(authorization) != authorization_hash:
        raise ValueError('Manifest or authorization changed during validation')
    return {'manifest_sha256': manifest_hash, 'authorization_sha256': authorization_hash,
            'data_kind': kind, 'human_authorization_independently_verified': False,
            'image_semantics_and_face_count_checked': False,
            'image_count': len(rows), 'subject_count': len(groups),
            'role_counts': dict(Counter(r['role'] for r in rows)),
            'enrolled_subjects': enrolled, 'nonenrolled_subjects': unknown,
            'protocol': {'min_enroll': min_enroll, 'max_enroll': max_enroll, 'min_probes': min_probes}}


def freeze_split(validated, destination, seed=0, development_fraction=0.5, approval=None):
    if validated['data_kind'] == 'human_participants':
        if (not approval or approval.get('split_freeze_approved') is not True or
                not approval.get('review_reference') or
                approval.get('seed') != seed or approval.get('development_fraction') != development_fraction or
                any(approval.get(k) != validated[k] for k in ('manifest_sha256', 'authorization_sha256'))):
            raise ValueError('Human study split requires bound freeze approval')
    if not 0 < development_fraction < 1:
        raise ValueError('development_fraction must be between 0 and 1')
    rng = random.Random(seed)
    partitions = {'development': {'enrolled': [], 'nonenrolled': []},
                  'test': {'enrolled': [], 'nonenrolled': []}}
    for field, label in [('enrolled_subjects', 'enrolled'), ('nonenrolled_subjects', 'nonenrolled')]:
        subjects = sorted(validated[field])
        if len(subjects) < 2:
            raise ValueError('Need at least two enrolled and two nonenrolled subjects for this split protocol')
        rng.shuffle(subjects)
        count = min(len(subjects) - 1, max(1, int(len(subjects) * development_fraction)))
        partitions['development'][label] = sorted(subjects[:count])
        partitions['test'][label] = sorted(subjects[count:])
    result = dict(validated, partitions=partitions, seed=seed,
                  development_fraction=development_fraction,
                  status='STRUCTURAL_SPLIT_FROZEN; not evidence of Phase 3 completion')
    destination = Path(destination)
    with destination.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(result, indent=2, sort_keys=True) + '\n')
    return dict(result, split_sha256=sha256(destination))


def verify_split(validated, split_path):
    result = json.loads(Path(split_path).read_text())
    for field in ('manifest_sha256', 'authorization_sha256', 'data_kind', 'protocol'):
        if result.get(field) != validated[field]:
            raise ValueError('Frozen split does not match current dataset/authorization/protocol')
    observed = set()
    for partition in ('development', 'test'):
        for label, source in [('enrolled', 'enrolled_subjects'), ('nonenrolled', 'nonenrolled_subjects')]:
            subjects = result['partitions'][partition][label]
            if not subjects or len(subjects) != len(set(subjects)) or not set(subjects) <= set(validated[source]):
                raise ValueError('Invalid partition membership')
            if observed & set(subjects):
                raise ValueError('Subject leakage across split groups')
            observed.update(subjects)
    if observed != set(validated['enrolled_subjects'] + validated['nonenrolled_subjects']):
        raise ValueError('Split omits dataset subjects')
    return {'valid': True, 'split_sha256': sha256(split_path)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--authorization', required=True, type=Path)
    parser.add_argument('--freeze', type=Path)
    parser.add_argument('--verify-split', type=Path)
    parser.add_argument('--freeze-review', type=Path)
    parser.add_argument('--seed', type=int, default=0)
    args = parser.parse_args()
    if args.freeze and args.verify_split:
        parser.error('Choose freeze or verify-split')
    result = validate_dataset(args.root, args.manifest, args.authorization)
    if args.freeze:
        approval = json.loads(args.freeze_review.read_text()) if args.freeze_review else None
        result = freeze_split(result, args.freeze, seed=args.seed, approval=approval)
    if args.verify_split:
        result.update(verify_split(result, args.verify_split))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
