"""Synthetic scores only; these tests provide no biometric performance result."""
import csv

import pytest

from scripts.verification_metrics import evaluate, evaluate_csv, interpolated_eer, operating_point, score_curve


def test_known_denominators_and_inclusive_threshold():
    result = operating_point([.8, .6], [.7, .4, .2, .1], .7)
    assert result['false_accepts'] == 1 and result['far'] == .25
    assert result['false_rejects'] == 1 and result['frr'] == .5
    assert result['n_genuine'] == 2 and result['n_impostor'] == 4


def test_perfect_and_tied_distributions():
    assert interpolated_eer(score_curve([.9, .8], [.1, .2])) == 0
    assert interpolated_eer(score_curve([.5], [.5])) == .5


def test_test_scores_cannot_change_development_threshold():
    first = evaluate([.8, .9], [.1, .2], [.7], [.3])
    second = evaluate([.8, .9], [.1, .2], [-.7], [.95])
    assert first['frozen_threshold'] == second['frozen_threshold'] == .8
    assert second['test_operating_point']['far'] == 1
    assert second['test_operating_point']['frr'] == 1


@pytest.mark.parametrize('score', [float('nan'), float('inf'), 1.1, -1.1])
def test_invalid_scores_rejected(score):
    with pytest.raises(ValueError):
        score_curve([score], [.1])


def test_missing_class_rejected():
    with pytest.raises(ValueError):
        score_curve([.8], [])


def write_scores(path, leak=False):
    with path.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['probe_subject_id', 'reference_subject_id', 'partition', 'similarity'])
        writer.writerows([['P001', 'P001', 'development', .8], ['P001', 'P002', 'development', .1],
                         ['P003', 'P003', 'test', .7], ['P003', 'P001' if leak else 'P004', 'test', .2]])


def test_csv_refuses_cross_partition_identity_leakage(tmp_path):
    source = tmp_path / 'scores.csv'
    write_scores(source, leak=True)
    with pytest.raises(ValueError, match='leakage'):
        evaluate_csv(source, tmp_path / 'metrics.json')
    assert not (tmp_path / 'metrics.json').exists()


def test_csv_exclusive_output_and_input_preservation(tmp_path):
    source, output = tmp_path / 'scores.csv', tmp_path / 'metrics.json'
    write_scores(source)
    before = source.read_bytes()
    result = evaluate_csv(source, output)
    assert result['smallest_test_far_step'] == 1
    saved = output.read_bytes()
    with pytest.raises(FileExistsError):
        evaluate_csv(source, output)
    assert output.read_bytes() == saved and source.read_bytes() == before
