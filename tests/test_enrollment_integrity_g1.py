"""Synthetic-only G1 enrollment-integrity tests."""

import numpy as np
import pytest

from scripts.utils import compute_centroid
from server.enrollment_integrity import (
    EnrollmentIntegrityError,
    EnrollmentPolicy,
    assess_within_enrollment,
    compare_templates,
)


def unit(index: int, size: int = 128) -> np.ndarray:
    vector = np.zeros(size, dtype=np.float32)
    vector[index] = 1.0
    return vector


def test_mixed_identity_enrollment_rejected_with_explicit_policy():
    result = assess_within_enrollment(
        [unit(0), unit(0) + 0.01 * unit(1), unit(7)],
        expected_dim=128,
        policy=EnrollmentPolicy(within_enrollment_min_cosine=0.8),
    )
    assert result["status"] == "REJECT"
    assert result["reason"] == "INCONSISTENT_ENROLLMENT_IMAGES"
    assert result["minimum_pairwise_cosine"] < 0.8


def test_unvalidated_policy_is_explicitly_not_configured():
    result = assess_within_enrollment(
        [unit(0), unit(1), unit(2)], 128, EnrollmentPolicy()
    )
    assert result["status"] == "NOT_CONFIGURED"
    assert result["threshold"] is None


def test_centroid_normalizes_each_input_before_aggregation():
    centroid = compute_centroid([unit(0) * 100.0, unit(1)])
    expected = (unit(0) + unit(1)) / np.sqrt(2.0)
    assert np.allclose(centroid, expected, atol=1e-6)
    assert np.linalg.norm(centroid) == pytest.approx(1.0, abs=1e-6)


@pytest.mark.parametrize(
    "invalid",
    [np.zeros(128), np.full(128, np.nan), np.ones(127), np.ones((16, 8))],
)
def test_invalid_enrollment_embeddings_are_rejected(invalid):
    with pytest.raises(EnrollmentIntegrityError):
        assess_within_enrollment([invalid], 128, EnrollmentPolicy())


def test_exact_and_near_duplicate_classification_are_distinct():
    exact, _ = compare_templates(unit(0), unit(0) * 3, 128, 0.99)
    near, similarity = compare_templates(
        unit(0), unit(0) + 0.05 * unit(1), 128, 0.99
    )
    unconfigured, _ = compare_templates(
        unit(0), unit(0) + 0.05 * unit(1), 128, None
    )
    assert exact == "EXACT_DUPLICATE"
    assert near == "NEAR_DUPLICATE"
    assert similarity >= 0.99
    assert unconfigured == "NOT_EXACT_NEAR_POLICY_NOT_CONFIGURED"

