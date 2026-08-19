import pytest
from server.decision_engine import (
    decide_authentication, MATCH, NO_MATCH, UNKNOWN,
    NO_ENROLLED_USERS, NO_MATCH_BELOW_SIMILARITY_THRESHOLD,
    UNKNOWN_LOW_MARGIN, UNKNOWN_LOW_CONFIDENCE,
    UNKNOWN_INSUFFICIENT_ACTIVE_TEMPLATES,
    MATCH_HIGH_CONFIDENCE, MATCH_ACCEPTED,
)

DEFAULTS = dict(
    match_threshold=0.60, margin_threshold=0.10,
    confidence_low_threshold=0.50, confidence_high_threshold=0.75,
)


def test_no_enrolled_users():
    d, r = decide_authentication(num_enrolled_users=0, top1_similarity=None,
                                  margin_score=0.0, confidence_score=0.0, **DEFAULTS)
    assert d == NO_MATCH and r == NO_ENROLLED_USERS


def test_below_similarity_threshold_is_no_match():
    d, r = decide_authentication(num_enrolled_users=5, top1_similarity=0.55,
                                  margin_score=0.5, confidence_score=0.9, **DEFAULTS)
    assert d == NO_MATCH and r == NO_MATCH_BELOW_SIMILARITY_THRESHOLD


def test_high_similarity_small_margin_is_unknown():
    d, r = decide_authentication(num_enrolled_users=5, top1_similarity=0.85,
                                  margin_score=0.02, confidence_score=0.9, **DEFAULTS)
    assert d == UNKNOWN and r == UNKNOWN_LOW_MARGIN


def test_acceptable_similarity_low_confidence_is_unknown():
    d, r = decide_authentication(num_enrolled_users=5, top1_similarity=0.65,
                                  margin_score=0.5, confidence_score=0.2, **DEFAULTS)
    assert d == UNKNOWN and r == UNKNOWN_LOW_CONFIDENCE


def test_high_similarity_large_margin_high_confidence_is_match_high_confidence():
    d, r = decide_authentication(num_enrolled_users=5, top1_similarity=0.9,
                                  margin_score=0.5, confidence_score=0.9, **DEFAULTS)
    assert d == MATCH and r == MATCH_HIGH_CONFIDENCE


def test_match_accepted_when_confidence_between_low_and_high():
    d, r = decide_authentication(num_enrolled_users=5, top1_similarity=0.7,
                                  margin_score=0.5, confidence_score=0.6, **DEFAULTS)
    assert d == MATCH and r == MATCH_ACCEPTED


def test_no_candidates_top1_none_is_no_match():
    d, r = decide_authentication(num_enrolled_users=1, top1_similarity=None,
                                  margin_score=0.0, confidence_score=0.0, **DEFAULTS)
    assert d == NO_MATCH and r == NO_MATCH_BELOW_SIMILARITY_THRESHOLD


def test_single_compatible_template_is_not_a_fake_zero_margin():
    d, r = decide_authentication(num_enrolled_users=1, top1_similarity=0.88,
                                  margin_score=0.0, confidence_score=0.8, **DEFAULTS)
    assert d == UNKNOWN and r == UNKNOWN_INSUFFICIENT_ACTIVE_TEMPLATES


def test_determinism_same_inputs_same_outputs():
    kwargs = dict(num_enrolled_users=5, top1_similarity=0.72,
                  margin_score=0.15, confidence_score=0.65, **DEFAULTS)
    r1 = decide_authentication(**kwargs)
    r2 = decide_authentication(**kwargs)
    assert r1 == r2


def test_margin_boundary_inclusive_is_not_unknown():
    # margin_score exactly == margin_threshold should NOT trigger UNKNOWN_LOW_MARGIN
    d, r = decide_authentication(num_enrolled_users=5, top1_similarity=0.9,
                                  margin_score=0.10, confidence_score=0.9, **DEFAULTS)
    assert r != UNKNOWN_LOW_MARGIN


def test_similarity_exactly_at_threshold_is_not_no_match():
    d, r = decide_authentication(num_enrolled_users=5, top1_similarity=0.60,
                                  margin_score=0.5, confidence_score=0.9, **DEFAULTS)
    assert r != NO_MATCH_BELOW_SIMILARITY_THRESHOLD
