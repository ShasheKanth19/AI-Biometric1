"""Pure enrollment-integrity checks with no database or image access."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from itertools import combinations
from typing import Iterable

import numpy as np


@dataclass(frozen=True)
class EnrollmentPolicy:
    """Thresholds that are intentionally independent of authentication."""

    within_enrollment_min_cosine: float | None = None
    cross_id_near_duplicate_min_cosine: float | None = None

    def __post_init__(self) -> None:
        for name, value in (
            ("within_enrollment_min_cosine", self.within_enrollment_min_cosine),
            ("cross_id_near_duplicate_min_cosine", self.cross_id_near_duplicate_min_cosine),
        ):
            if value is not None and not (-1.0 <= value <= 1.0):
                raise ValueError(f"{name} must be within [-1, 1]")


class EnrollmentIntegrityError(ValueError):
    """A supplied embedding cannot participate in enrollment safely."""


def normalize_template(vector: object, expected_dim: int) -> np.ndarray:
    """Validate and L2-normalize one vector using float32 canonical form."""
    try:
        array = np.asarray(vector, dtype=np.float32)
    except (TypeError, ValueError) as exc:
        raise EnrollmentIntegrityError("MALFORMED_EMBEDDING") from exc
    if array.ndim != 1 or array.size != expected_dim:
        raise EnrollmentIntegrityError("INCOMPATIBLE_EMBEDDING_DIMENSION")
    if not np.all(np.isfinite(array)):
        raise EnrollmentIntegrityError("NONFINITE_EMBEDDING")
    norm = float(np.linalg.norm(array))
    if not np.isfinite(norm) or norm == 0.0:
        raise EnrollmentIntegrityError("ZERO_NORM_EMBEDDING")
    normalized = array / norm
    if not np.all(np.isfinite(normalized)):
        raise EnrollmentIntegrityError("NONFINITE_NORMALIZED_EMBEDDING")
    return normalized.astype(np.float32)


def normalize_enrollment_embeddings(
    embeddings: Iterable[object], expected_dim: int
) -> list[np.ndarray]:
    return [normalize_template(vector, expected_dim) for vector in embeddings]


def assess_within_enrollment(
    embeddings: Iterable[object], expected_dim: int, policy: EnrollmentPolicy
) -> dict[str, float | int | str | None]:
    """Return aggregate-only pairwise diagnostics and a policy decision."""
    normalized = normalize_enrollment_embeddings(embeddings, expected_dim)
    if not normalized:
        raise EnrollmentIntegrityError("NO_ENROLLMENT_EMBEDDINGS")

    similarities = [
        float(np.dot(left, right)) for left, right in combinations(normalized, 2)
    ]
    minimum = min(similarities) if similarities else 1.0
    maximum = max(similarities) if similarities else 1.0
    threshold = policy.within_enrollment_min_cosine
    if threshold is None:
        status = "NOT_CONFIGURED"
        reason = "WITHIN_ENROLLMENT_POLICY_NOT_CONFIGURED"
    elif minimum < threshold:
        status = "REJECT"
        reason = "INCONSISTENT_ENROLLMENT_IMAGES"
    else:
        status = "PASS"
        reason = "WITHIN_ENROLLMENT_POLICY_PASSED"

    return {
        "status": status,
        "reason": reason,
        "embedding_count": len(normalized),
        "pair_count": len(similarities),
        "minimum_pairwise_cosine": round(minimum, 8),
        "maximum_pairwise_cosine": round(maximum, 8),
        "threshold": threshold,
    }


def template_fingerprint(vector: object, expected_dim: int) -> str:
    """Hash canonical normalized float32 bytes; never expose vector values."""
    normalized = normalize_template(vector, expected_dim)
    return hashlib.sha256(normalized.astype("<f4", copy=False).tobytes()).hexdigest()


def compare_templates(
    candidate: object,
    existing: object,
    expected_dim: int,
    near_duplicate_min_cosine: float | None,
) -> tuple[str, float]:
    """Classify an exact/near/non-duplicate pair using an explicit policy."""
    left = normalize_template(candidate, expected_dim)
    right = normalize_template(existing, expected_dim)
    similarity = float(np.dot(left, right))
    if left.astype("<f4", copy=False).tobytes() == right.astype("<f4", copy=False).tobytes():
        return "EXACT_DUPLICATE", similarity
    if near_duplicate_min_cosine is None:
        return "NOT_EXACT_NEAR_POLICY_NOT_CONFIGURED", similarity
    if similarity >= near_duplicate_min_cosine:
        return "NEAR_DUPLICATE", similarity
    return "DISTINCT", similarity
