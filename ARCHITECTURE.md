# ARCHITECTURE — Phase 1 Release Candidate

## Verification pipeline (as implemented in `server/app.py::verify`)

**Current biometric contract:** YuNet detects five points, `align_face`
creates a 112×112 crop, and SFace receives raw BGR float32 NCHW pixels. Its
128-D output is L2-normalized. Only templates with matching model name,
dimension, pipeline version, and `ACTIVE` status are ranked. If fewer than
two candidates are compatible, Top-2 and margin are `null`/`UNAVAILABLE` and
the secure outcome is `UNKNOWN_INSUFFICIENT_ACTIVE_TEMPLATES`.

```
Image upload
    ↓
read_image()                                    [unchanged]
    ↓
assess_image_quality()                          [unchanged - scripts/quality_assessment.py]
    → FAIL → HTTP 400, quality_reason returned
    ↓ PASS
preprocess_face() + get_embedding()             [unchanged - scripts/utils.py baseline]
    ↓
search_top_k(query_emb, users, k=TOP_K)         [NEW]
    → skips malformed stored embeddings, logs which ones
    ↓
compute_margin(top_k) + margin_status()         [NEW]
    ↓
compute_confidence(similarity, margin, quality) [NEW]
    → three-term weighted formula (see AUDIT_REPORT.md Section 5)
    ↓
decide_authentication(...)                      [NEW - server/decision_engine.py]
    → MATCH / NO_MATCH / UNKNOWN + reason code
    ↓
log_verification_attempt()                      [NEW - server/logger.py, now wired in]
    ↓
JSON response (Section 17 contract)
```

## Enrollment pipeline (as implemented in `server/app.py::enroll`)

```
1-N image uploads (Form: user_id, Files: images[])
    ↓
count check: 3 <= N <= 5                        [NEW - config.MIN/MAX_ENROLL_IMAGES]
    → out of range → HTTP 400, no DB write
    ↓
user_exists(user_id) check                      [NEW - server/database_utils.py]
    → exists → HTTP 409, no DB write
    ↓
for each image: quality gate → detect → preprocess → embed → validate
    ↓
valid_embeddings >= MIN_ENROLL_IMAGES ?
    → no  → HTTP 400 INSUFFICIENT_VALID_IMAGES, no DB write
    → yes → compute_centroid(valid_embeddings)  [NEW - scripts/utils.py]
              ↓
             add_user(user_id, centroid)          [unchanged function, new caller]
              ↓
             log_enrollment_attempt()             [NEW]
              ↓
             JSON response (Section 17 contract)
```

## Decision engine ordering (`server/decision_engine.py`)

Deterministic, no randomness, same inputs → same outputs (verified by
`test_determinism_same_inputs_same_outputs`):

```
num_enrolled_users == 0        → NO_MATCH  / NO_ENROLLED_USERS
top1_similarity < MATCH_THRESHOLD → NO_MATCH / NO_MATCH_BELOW_SIMILARITY_THRESHOLD
margin_score < MARGIN_THRESHOLD   → UNKNOWN / UNKNOWN_LOW_MARGIN
confidence_score < CONF_LOW       → UNKNOWN / UNKNOWN_LOW_CONFIDENCE
confidence_score >= CONF_HIGH     → MATCH   / MATCH_HIGH_CONFIDENCE
else                              → MATCH   / MATCH_ACCEPTED
```

Note: the image-quality gate is enforced *before* this engine runs (in
`app.py`, unchanged from baseline) — the engine itself has no quality
branch because by the time it's called, quality has already passed.

## Confidence formula (as actually implemented — must match code, per Section 34)

```
S = clip(top1_similarity, 0, 1)
M = clip(margin_score / MARGIN_NORMALIZATION_CAP, 0, 1)
Q = clip(quality_score / 100, 0, 1)

confidence_score = CONFIDENCE_WEIGHT_SIMILARITY*S
                  + CONFIDENCE_WEIGHT_MARGIN*M
                  + CONFIDENCE_WEIGHT_QUALITY*Q
```

Detection confidence (a 4th term) is **not** included — the current
`quality_assessment.py` does not expose a consistent per-face detection
confidence value, so the three-term formula is used per the plan's
explicit fallback instruction (Section 34).

`confidence_score` is a bounded deterministic evidence score in [0,1]. It
is **not** a calibrated probability (Section 38) — no statistical
calibration has been performed.

## Files changed this pass

```
server/config.py         + CONFIDENCE_LOW/HIGH_THRESHOLD, MARGIN_NORMALIZATION_CAP,
                            EMBEDDING_DIMENSION, Config.validate()
scripts/utils.py         + l2_normalize, is_valid_embedding, compute_centroid,
                            search_top_k, compute_margin, margin_status,
                            compute_confidence, confidence_level
                          (6 baseline functions untouched)
server/decision_engine.py  NEW FILE — decide_authentication()
server/database_utils.py + user_exists()
                          (existing CRUD untouched)
server/logger.py         + log_verification_attempt, log_enrollment_attempt
                          (existing log_auth_attempt untouched)
server/app.py             /enroll rewritten: single-image -> multi-image (3-5) + centroid
                           /verify rewritten: best-score-only -> Top-K/margin/confidence/decision engine
                           startup: + config.validate()
                          (/users, /users/{id}, /register_admin, /login unchanged)
tests/                    NEW: test_utils_phase1.py, test_decision_engine.py,
                            test_database_utils.py, test_quality_assessment.py,
                            test_enrollment.py, test_api.py
```

## Out of scope (per implementation_plan.md, not implemented)

Dynamic thresholds, security profiles, JWT/session auth, rate limiting,
encryption at rest, liveness/anti-spoofing, ANN indexing, BLOB migration,
caching, async inference, CI/CD. See `implementation_plan.md` Section 44
for the full deferred backlog.
