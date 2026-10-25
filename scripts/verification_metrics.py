"""Offline 1:1 score metrics, not 1:N identification or proof of model accuracy.

CSV fields: probe_subject_id,reference_subject_id,partition,similarity.
Each row is a comparison; positive means equal subject IDs. Every identity
must occur in just one partition (development or test). Threshold selection
uses development scores only. Output is exclusively created, never overwritten.
Score/image provenance must be verified separately by the experiment protocol.
"""
import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path


def operating_point(genuine, impostor, threshold):
    if not genuine or not impostor:
        raise ValueError('Need genuine and impostor comparisons')
    if not math.isfinite(threshold):
        raise ValueError('Threshold must be finite')
    for score in genuine + impostor:
        if not math.isfinite(score) or not -1 <= score <= 1:
            raise ValueError('Cosine scores must be finite and between -1 and 1')
    false_accepts = sum(score >= threshold for score in impostor)
    false_rejects = sum(score < threshold for score in genuine)
    return {'threshold': threshold, 'false_accepts': false_accepts,
            'false_rejects': false_rejects, 'n_genuine': len(genuine), 'n_impostor': len(impostor),
            'far': false_accepts / len(impostor), 'frr': false_rejects / len(genuine),
            'tar': 1 - false_rejects / len(genuine)}


def score_curve(genuine, impostor):
    if not genuine or not impostor:
        raise ValueError('Need both classes')
    first = operating_point(genuine, impostor, math.nextafter(max(genuine + impostor), math.inf))
    positives, negatives = Counter(genuine), Counter(impostor)
    false_accepts, false_rejects = 0, len(genuine)
    curve = [first]
    for threshold in sorted(positives.keys() | negatives.keys(), reverse=True):
        false_accepts += negatives[threshold]
        false_rejects -= positives[threshold]
        curve.append({'threshold': threshold, 'false_accepts': false_accepts,
                      'false_rejects': false_rejects, 'n_genuine': len(genuine),
                      'n_impostor': len(impostor), 'far': false_accepts / len(impostor),
                      'frr': false_rejects / len(genuine), 'tar': 1 - false_rejects / len(genuine)})
    return curve


def interpolated_eer(curve):
    for left, right in zip(curve, curve[1:]):
        a, b = left['far'] - left['frr'], right['far'] - right['frr']
        if a <= 0 <= b:
            weight = -a / (b - a) if b != a else 0
            return left['far'] + weight * (right['far'] - left['far'])
    raise ValueError('Curve does not span an EER crossing')


def evaluate(genuine_dev, impostor_dev, genuine_test, impostor_test):
    development = score_curve(genuine_dev, impostor_dev)
    # Deterministic tie-break: prefer smaller FAR, then larger threshold.
    chosen = min(development, key=lambda p: (abs(p['far'] - p['frr']), p['far'], -p['threshold']))
    test = score_curve(genuine_test, impostor_test)
    return {'task': '1:1 verification; pair-level denominators, not FPIR/FNIR',
            'threshold_rule': 'Development grid point minimizing abs(FAR-FRR); ties prefer smaller FAR',
            'frozen_threshold': chosen['threshold'], 'development_operating_point': chosen,
            'test_operating_point': operating_point(genuine_test, impostor_test, chosen['threshold']),
            'development_eer_linear_interpolation': interpolated_eer(development),
            'test_eer_descriptive_linear_interpolation': interpolated_eer(test),
            'smallest_test_far_step': 1 / len(impostor_test),
            'development_roc_det_points': development, 'test_roc_det_points': test,
            'limitations': ['No confidence intervals or independent-pair assumption',
                            'No 1:N/open-set metrics; no inference or dataset-provenance validation',
                            'Interpolated EER need not be an achievable discrete operating point']}


def evaluate_csv(source, destination):
    source, destination = Path(source), Path(destination)
    raw = source.read_bytes()
    with source.open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream)
        required = {'probe_subject_id', 'reference_subject_id', 'partition', 'similarity'}
        if len(reader.fieldnames or []) != len(set(reader.fieldnames or [])):
            raise ValueError('Duplicate score CSV columns')
        if not required <= set(reader.fieldnames or []):
            raise ValueError('Missing score CSV columns')
        scores = {part: {'genuine': [], 'impostor': []} for part in ('development', 'test')}
        memberships = {}
        for row in reader:
            if None in row or any(not (row.get(f) or '').strip() for f in required):
                raise ValueError('Incomplete score row')
            part = row['partition']
            if part not in scores or not row['probe_subject_id'] or not row['reference_subject_id']:
                raise ValueError('Invalid partition/identity')
            for identity in (row['probe_subject_id'], row['reference_subject_id']):
                if identity in memberships and memberships[identity] != part:
                    raise ValueError('Subject leakage between development and test')
                memberships[identity] = part
            label = 'genuine' if row['probe_subject_id'] == row['reference_subject_id'] else 'impostor'
            scores[part][label].append(float(row['similarity']))
    result = evaluate(scores['development']['genuine'], scores['development']['impostor'],
                      scores['test']['genuine'], scores['test']['impostor'])
    if source.read_bytes() != raw:
        raise ValueError('Score CSV changed during evaluation')
    result['score_csv_sha256'] = hashlib.sha256(raw).hexdigest()
    with destination.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False) + '\n')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scores', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    result = evaluate_csv(args.scores, args.out)
    print(json.dumps({'task': result['task'], 'output': str(args.out),
                      'score_csv_sha256': result['score_csv_sha256']}, indent=2))


if __name__ == '__main__':
    main()
