"""Probe-subject clustered study analysis, conditional on each fixed gallery.

Each record is one attempted probe, including failures, and contains its score
comparisons. Scores provide conditional 1:1 metrics; open-set denominators retain
all attempts. Gallery/enrollment uncertainty is NOT estimated by this bootstrap.
"""
from collections import Counter, defaultdict
import math
import random

import numpy as np

from scripts.verification_metrics import interpolated_eer, operating_point, score_curve

METRICS = ('far', 'frr', 'eer', 'fpir', 'fnir', 'rank1_all_enrolled', 'fta')


def rates(records, threshold):
    enrolled = [r for r in records if r['role'] == 'probe_genuine']
    unknown = [r for r in records if r['role'] == 'nonenrolled']
    scores = [s for r in records for s in r.get('scores', [])]
    genuine = [s['similarity'] for s in scores if s['probe_subject_id'] == s['reference_subject_id']]
    impostor = [s['similarity'] for s in scores if s['probe_subject_id'] != s['reference_subject_id']]
    ratio = lambda n, d: n / d if d else None
    result = {'far': None, 'frr': None, 'eer': None,
              'n_genuine_pairs': len(genuine), 'n_impostor_pairs': len(impostor),
              'n_enrolled_attempts': len(enrolled), 'n_nonenrolled_attempts': len(unknown),
              'fpir': ratio(sum(r['accepted'] for r in unknown), len(unknown)),
              'fnir': ratio(sum(not (r['accepted'] and r['best_subject_id'] == r['probe_subject_id'])
                                for r in enrolled), len(enrolled)),
              'rank1_all_enrolled': ratio(sum(r['best_subject_id'] == r['probe_subject_id']
                                              for r in enrolled), len(enrolled)),
              'fta': ratio(sum(r['acquisition_failed'] for r in records), len(records)),
              'rejection_reasons': dict(Counter(r['reason'] for r in records if not r['accepted']))}
    if threshold is None:
        result['fpir'] = result['fnir'] = None
    if genuine and impostor:
        result['eer'] = interpolated_eer(score_curve(genuine, impostor))
        if threshold is not None:
            point = operating_point(genuine, impostor, threshold)
            result.update({k: point[k] for k in ('far', 'frr', 'false_accepts', 'false_rejects')})
    return result


def verification_curves(records, threshold):
    scores = [s for r in records for s in r.get('scores', [])]
    genuine = [s['similarity'] for s in scores if s['probe_subject_id'] == s['reference_subject_id']]
    impostor = [s['similarity'] for s in scores if s['probe_subject_id'] != s['reference_subject_id']]
    if not genuine or not impostor:
        return {'status': 'UNDEFINED_MISSING_COMPARISON_CLASS', 'points': []}
    curve = score_curve(genuine, impostor)
    return {'status': 'DEFINED', 'points': curve,
            'smallest_far_step': 1 / len(impostor),
            'tar_at_far': {str(target): max(p['tar'] for p in curve if p['far'] <= target)
                           if len(impostor) >= math.ceil(1 / target) else None
                           for target in (.1, .01)},
            'operating_point': operating_point(genuine, impostor, threshold) if threshold is not None else None}


def choose_threshold(records):
    curve = verification_curves(records, None)
    if not curve['points']:
        return None
    return min(curve['points'], key=lambda p: (abs(p['far'] - p['frr']), p['far'], -p['threshold']))['threshold']


def subject_bootstrap(records, threshold, resamples=1000, seed=0, paired=None, paired_threshold=None):
    """Stratified by enrolled/unknown role; all a subject's probes stay together.

    Both systems use the same subject draws. Pair rows are never sampled
    independently. The fixed gallery is not resampled or re-enrolled.
    """
    if resamples < 1:
        raise ValueError('resamples must be positive')
    groups = defaultdict(list)
    for record in records:
        groups[record['probe_subject_id']].append(record)
    if any(len({r['role'] for r in rows}) != 1 for rows in groups.values()):
        raise ValueError('Subject has mixed enrolled/nonenrolled roles')
    other = defaultdict(list)
    if paired is not None:
        for record in paired:
            other[record['probe_subject_id']].append(record)
        if set(groups) != set(other):
            raise ValueError('Paired systems must contain the same subjects')
        for subject in groups:
            left = {(r['probe_image_id'], r['role']) for r in groups[subject]}
            right = {(r['probe_image_id'], r['role']) for r in other[subject]}
            if left != right:
                raise ValueError('Paired systems must contain the same attempted probes')
    strata = [[subject for subject in sorted(groups) if groups[subject][0]['role'] == role]
              for role in ('probe_genuine', 'nonenrolled')]
    rng = random.Random(seed)
    samples = {name: [] for name in METRICS}
    for _ in range(resamples):
        selected = [rng.choice(stratum) for stratum in strata for _ in stratum]
        left = rates([r for subject in selected for r in groups[subject]], threshold)
        right = rates([r for subject in selected for r in other[subject]], paired_threshold) if paired is not None else None
        for name in METRICS:
            if left[name] is not None and (right is None or right[name] is not None):
                samples[name].append(left[name] if right is None else left[name] - right[name])
    intervals = {name: {'valid_resamples': len(values),
                        'ci95': [float(x) for x in np.quantile(values, [.025, .975])] if values else None}
                 for name, values in samples.items()}
    return {'method': 'Stratified probe-subject percentile bootstrap, fixed gallery',
            'difference_direction': 'first minus second' if paired is not None else None,
            'seed': seed, 'requested_resamples': resamples, 'intervals': intervals,
            'subjects_per_stratum': list(map(len, strata)),
            'limitations': ['Conditional on this fixed gallery; no gallery/enrollment uncertainty',
                            'Small or singleton subject strata can yield degenerate intervals']}
