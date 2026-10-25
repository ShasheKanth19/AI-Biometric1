"""Known synthetic attempts; no participant data or accuracy claims."""
import copy

import pytest

from scripts.study_metrics import rates, subject_bootstrap, verification_curves
from scripts.run_experiments import decide_probe


def record(subject, image, role, accepted, best, scores, failed=False):
    return {'probe_subject_id': subject, 'probe_image_id': image, 'role': role,
            'accepted': accepted, 'best_subject_id': best, 'reason': 'FIXTURE',
            'acquisition_failed': failed, 'scores': [dict(probe_subject_id=subject,
                reference_subject_id=reference, similarity=score) for reference, score in scores]}


def attempts():
    return [record('P001', 'I1', 'probe_genuine', True, 'P001', [('P001', .9), ('P002', .1)]),
            record('P001', 'I2', 'probe_genuine', False, None, [], failed=True),
            record('P002', 'I3', 'probe_genuine', False, 'P001', [('P002', .4), ('P001', .8)]),
            record('P003', 'I4', 'nonenrolled', True, 'P001', [('P001', .8), ('P002', .3)]),
            record('P004', 'I5', 'nonenrolled', False, None, [], failed=True)]


def test_denominators_retain_failed_attempts():
    result = rates(attempts(), .6)
    assert result['n_enrolled_attempts'] == 3 and result['n_nonenrolled_attempts'] == 2
    assert result['fta'] == .4 and result['fpir'] == .5
    assert result['fnir'] == pytest.approx(2 / 3)
    assert result['rank1_all_enrolled'] == pytest.approx(1 / 3)
    assert result['far'] == .5 and result['frr'] == .5


def test_missing_classes_are_undefined_not_zero():
    result = rates([attempts()[-1]], .6)
    assert result['far'] is None and result['eer'] is None and result['fnir'] is None
    assert verification_curves([attempts()[-1]], .6)['points'] == []
    assert rates(attempts(), None)['fpir'] is None


def test_bootstrap_is_reproducible_and_paired_identical_difference_zero():
    first = subject_bootstrap(attempts(), .6, 25, 42)
    assert first == subject_bootstrap(attempts(), .6, 25, 42)
    paired = subject_bootstrap(attempts(), .6, 25, 42, attempts(), .6)
    for metric in ('far', 'frr', 'eer', 'fpir', 'fnir', 'fta'):
        assert paired['intervals'][metric]['ci95'] == [0., 0.]
    assert first['subjects_per_stratum'] == [2, 2]


def test_paired_bootstrap_rejects_missing_subject_or_probe():
    with pytest.raises(ValueError):
        subject_bootstrap(attempts(), .6, paired=attempts()[:-1], paired_threshold=.6)
    with pytest.raises(ValueError):
        subject_bootstrap(attempts(), .6, paired=attempts()[1:], paired_threshold=.6)


def test_low_far_targets_not_claimed_with_few_pairs():
    curves = verification_curves(attempts(), .6)
    assert curves['tar_at_far']['0.01'] is None


def test_single_candidate_full_pipeline_margin_stays_unavailable():
    policy = {'margin_threshold': .1, 'confidence_low': .5, 'confidence_high': .75,
              'margin_cap': .3, 'weight_similarity': .5, 'weight_margin': .3, 'weight_quality': .2}
    probe = record('P001', 'I1', 'probe_genuine', False, None, [('P001', .99)])
    probe['quality_score'] = 100
    decide_probe(probe, 'B3', .6, policy)
    assert not probe['accepted']
    assert probe['reason'] == 'UNKNOWN_INSUFFICIENT_ACTIVE_TEMPLATES'
    assert probe['margin'] is None and probe['top2_similarity'] is None


def test_threshold_only_baseline_does_not_require_second_identity():
    probe = record('P001', 'I1', 'probe_genuine', False, None, [('P001', .9)])
    decide_probe(probe, 'B1', .6, {})
    assert probe['accepted'] and probe['margin'] is None
