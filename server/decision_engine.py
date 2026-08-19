"""
Deterministic authentication decision engine.

Implements implementation_plan.md Section 13 (Phase 5) and Section 14
(Phase 6 - UNKNOWN rejection). Pure function, no I/O, no randomness:
same inputs always produce the same (decision, reason).

NOTE ON SCOPE: this module assumes the image-quality gate has ALREADY
been enforced upstream (server/app.py rejects FAIL-quality images with
HTTP 400 before an embedding is even generated, per the existing
baseline). This engine therefore does not re-implement a quality
branch; quality_score is only an input to compute_confidence, not a
decision-engine branch, because by the time this engine runs, quality
has already passed.
"""

from typing import Optional


# Machine-readable reason codes (implementation_plan.md Section 13)
NO_ENROLLED_USERS = "NO_ENROLLED_USERS"
NO_MATCH_BELOW_SIMILARITY_THRESHOLD = "NO_MATCH_BELOW_SIMILARITY_THRESHOLD"
UNKNOWN_LOW_MARGIN = "UNKNOWN_LOW_MARGIN"
UNKNOWN_INSUFFICIENT_ACTIVE_TEMPLATES = "UNKNOWN_INSUFFICIENT_ACTIVE_TEMPLATES"
UNKNOWN_LOW_CONFIDENCE = "UNKNOWN_LOW_CONFIDENCE"
MATCH_HIGH_CONFIDENCE = "MATCH_HIGH_CONFIDENCE"
MATCH_ACCEPTED = "MATCH_ACCEPTED"

MATCH = "MATCH"
NO_MATCH = "NO_MATCH"
UNKNOWN = "UNKNOWN"


def decide_authentication(
    num_enrolled_users: int,
    top1_similarity: Optional[float],
    margin_score: float,
    confidence_score: float,
    match_threshold: float,
    margin_threshold: float,
    confidence_low_threshold: float,
    confidence_high_threshold: float,
):
    """
    Deterministic ordered decision per implementation_plan.md Section 33:

      1. no enrolled users            -> NO_MATCH / NO_ENROLLED_USERS
      2. top1 < match_threshold        -> NO_MATCH / NO_MATCH_BELOW_SIMILARITY_THRESHOLD
      3. fewer than two active templates -> UNKNOWN / UNKNOWN_INSUFFICIENT_ACTIVE_TEMPLATES
      4. margin < margin_threshold     -> UNKNOWN  / UNKNOWN_LOW_MARGIN
      5. confidence < low_threshold    -> UNKNOWN  / UNKNOWN_LOW_CONFIDENCE
      6. otherwise                     -> MATCH    / MATCH_HIGH_CONFIDENCE or MATCH_ACCEPTED

    Returns (decision: str, reason: str).
    """
    if num_enrolled_users == 0:
        return NO_MATCH, NO_ENROLLED_USERS

    if top1_similarity is None or top1_similarity < match_threshold:
        return NO_MATCH, NO_MATCH_BELOW_SIMILARITY_THRESHOLD

    # A missing Top-2 is not a 0.0 similarity and must not be represented as
    # a low margin.  There is simply no distinct compatible template against
    # which ranking ambiguity can be measured.
    if num_enrolled_users < 2:
        return UNKNOWN, UNKNOWN_INSUFFICIENT_ACTIVE_TEMPLATES

    if margin_score < margin_threshold:
        return UNKNOWN, UNKNOWN_LOW_MARGIN

    if confidence_score < confidence_low_threshold:
        return UNKNOWN, UNKNOWN_LOW_CONFIDENCE

    if confidence_score >= confidence_high_threshold:
        return MATCH, MATCH_HIGH_CONFIDENCE
    return MATCH, MATCH_ACCEPTED
