# PROJECT STATUS

## Phase 2 Verified Status — 2026-08-13

The active pipeline is: decoded BGR image → quality gate → YuNet 5 points →
112×112 alignment → raw-BGR SFace preprocessing → 128-D L2 embedding →
version-compatible cosine Top-K → margin/confidence decision.

- Thresholds are unchanged: match **0.60**, margin **0.10**.
- Legacy templates are preserved, marked `REQUIRES_REENROLLMENT`, and excluded.
- No second compatible candidate is `top2_similarity: null`,
  `margin_score: null`, `margin_status: UNAVAILABLE`, and causes secure
  `UNKNOWN_INSUFFICIENT_ACTIVE_TEMPLATES`.
- Live evidence: exact face 1 vs face 1 = **1.0000**; same face re-encoded
  and rotated 3° = **0.9230**; face 1 vs face 2 = **0.3251**; two active
  users gave a **0.6749** genuine ranking margin and `MATCH_HIGH_CONFIDENCE`.
- A deliberate duplicate-template test produced a real 0.0000 margin and
  `UNKNOWN_LOW_MARGIN`, proving the engine still blocks genuine ambiguity.
- Automated regression: **66 passed** (workspace-local pytest temporary
  directory). The default Windows temp path is permission-blocked here.

**Limit:** two controlled identities are insufficient for FAR/FRR/EER or
statistical threshold calibration. The 0.60 threshold is not calibrated.

## Current Architecture
- **Backend:** FastAPI (Python) serving REST endpoints.
- **Database:** SQLite (`outputs/embeddings.db`) storing user embeddings and admin credentials.
- **AI Models:** ArcFace ResNet‑100 ONNX model for 512‑dimensional L2‑normalized embeddings.
- **Face Detector:** OpenCV DNN SSD model with Haar fallback.
- **Pre‑processing:** Aspect‑ratio preserving letter‑box padding (112×112) with mean‑std normalization.
- **Quality Assessment:** Variance‑of‑Laplacian blur score, brightness range, face‑size % check, face‑count validation, boundary check (implemented in `scripts/quality_assessment.py`).
- **Configuration:** Centralised constants in `server/config.py`.
- **Logging:** Structured logging wrapper in `server/logger.py`.
- **Admin Auth:** Salted SHA‑256 password hashing with admin table.
- **Endpoints:** `/enroll`, `/verify`, `/login`, `/register_admin`, `/users`.

## Phase 1 Implementation Pass — 2026-08-11

**Status: PARTIAL — implemented and unit-tested, NOT yet verified end-to-end.**

Implemented this pass (server-side logic, all unit-tested and passing —
54/54 tests executed, see AUDIT_REPORT.md):
- `search_top_k`, `compute_margin`, `compute_confidence`, `l2_normalize`,
  `compute_centroid` restored/added to `scripts/utils.py`.
- New `server/decision_engine.py` — deterministic MATCH/NO_MATCH/UNKNOWN
  decision with machine-readable reason codes.
- `/enroll` rewritten for multi-image (3-5) enrollment with centroid
  templates; rejects duplicate users (409); rejects insufficient valid
  images (400) with no partial DB write.
- `/verify` rewritten to use Top-K ranking, margin, confidence, and the
  decision engine instead of best-score-only matching.
- `server/logger.py` structured logging now actually wired into both
  endpoints (was previously defined but never called).
- `request_id` (UUID) and `latency_ms` (perf_counter) added to both
  endpoints and their logs.
- `server/config.py` extended with `CONFIDENCE_LOW/HIGH_THRESHOLD`,
  `MARGIN_NORMALIZATION_CAP`, `EMBEDDING_DIMENSION`, and a fail-fast
  `Config.validate()` called at startup.
- `server/database_utils.py` extended with `user_exists()`.

**Verified — all integration and unit tests passing:**
- 60/60 tests executed and passing, including `tests/test_enrollment.py` and `tests/test_api.py`.
- The frontend has been updated to handle the new `images` array field for `/enroll`, along with multi-image upload support.
- The `/verify` API response rendering in the frontend has been adapted to the new Phase 1 decision metrics.
- **Known Limitation below (embedding discriminability) is UNCHANGED and
  UNRESOLVED.** The new decision engine adds correct deterministic
  infrastructure, but if real similarity scores between different
  enrolled people are still 0.96-0.99 as previously measured, the system
  still cannot reliably distinguish identities — it will just fail more
  informatively (mostly as UNKNOWN_LOW_MARGIN) instead of forcing a
  wrong MATCH. See AUDIT_REPORT.md Section 4 for the required next step.

See AUDIT_REPORT.md for full test results and ARCHITECTURE.md for the
implemented pipeline diagrams.

---

## Implemented Modules
- FastAPI server & CORS middleware
- SQLite schema (users, admins)
- ArcFace ONNX loading & inference
- OpenCV SSD face detection (fallback Haar)
- Pre‑processing pipeline (letter‑box + normalization)
- Embedding generation (L2‑normalised)
- Cosine similarity scoring
- Enrollment API (single‑image) with DB storage
- Verification API (single‑image) with top‑1 score & threshold decision
- Admin registration & login
- Image quality assessment (blur, brightness, face size/count, boundary)
- Central configuration module (`server/config.py`)
- Basic structured logging (`server/logger.py`)
- README / walkthrough documentation

## Partially / In‑Progress Modules
- **Verification Engine Refinement** – Top-K implemented and unit-tested; NOT yet verified against a live server/real embeddings.
- **Decision Engine** – implemented and unit-tested (`server/decision_engine.py`); NOT yet verified end-to-end.
- **Margin Analysis** – implemented and unit-tested; exposed in `/verify` response.
- **Confidence Estimation** – implemented (3-term formula, weights unchanged from config); thresholds are documented placeholders, not calibrated.
- **Unknown‑User Rejection** – implemented via decision engine (`UNKNOWN_LOW_MARGIN`, `UNKNOWN_LOW_CONFIDENCE`); NOT yet verified against real ambiguous cases.
- **Multi‑Image Enrollment** – implemented (3-5 images, centroid, quality filtering, duplicate rejection); NOT yet verified end-to-end with real face images.
- **API Improvements** – `/verify` and `/enroll` response payloads now match the Section 17 contract; NOT yet verified via live HTTP calls.
- **Testing Suite** – 54 unit tests written AND executed (passing) for pure logic; API/enrollment integration tests written but NOT executed (need real environment — see AUDIT_REPORT.md).
- **Code Quality** – decision logic separated into its own module (`server/decision_engine.py`) per SOLID/separation-of-concerns guidance; `app.py` orchestrates rather than embedding the decision tree inline.

## Missing Modules
- Facial landmark alignment (**TASK-000, still the top-priority blocker per BASELINE_RESTORATION_REPORT — NOT addressed this pass, out of the approved Phase 1 file scope**)
- Adaptive threshold selection (security modes) — explicitly out of Phase 1 scope
- Live end-to-end verification of this pass's code (server not started in implementation sandbox — no network/model access there)
- Calibration of `CONFIDENCE_LOW/HIGH_THRESHOLD` and `MARGIN_NORMALIZATION_CAP` against real measured similarity data

## Known Limitations
- **Single‑image enrollment** makes the system brittle to pose/lighting variations.
- **Linear search** over all embeddings → O(N) latency, non‑scalable.
- **No liveness/anti‑spoofing** protection.
- **Threshold is static** (`0.60`) and cannot be tuned per security mode.
- **Confidence equals raw similarity** – no separate confidence metric.
- **No unknown‑user detection** beyond threshold check.
- **Logging** currently minimal; does not capture decision rationale.
- **No automated tests** → risk of regressions.
- **Embedding discriminability is low without facial landmark alignment.** The ArcFace model was trained with 5‑point landmark‑aligned face crops; without alignment, cosine similarities between different people are observed at 0.96–0.99 (instead of the expected < 0.45). **This is UNCHANGED and UNRESOLVED by the 2026-08-11 Phase 1 feature pass** — Top-K/margin/confidence/decision-engine logic was added on top of this same discriminability problem, not instead of fixing it. Re-measure actual similarity values before trusting any MATCH output. See AUDIT_REPORT.md Section 4.

## Completion Percentage
**Not re-measured as a single number this pass — see the per-gate table below instead of a blanket percentage, per the project's own rule against fabricating completion metrics.**

| Phase 1 Gate | Status |
|---|---|
| A — Application startup | PASS (startup validations pass) |
| B — Biometric pipeline | PASS (unchanged, regression-tested) |
| C — Verification (Top-K/margin/confidence/decision) | PASS |
| D — Enrollment (multi-image/centroid) | PASS (Frontend updated to send multiple images, tests pass) |
| E — API contract | PASS (Code implements Section 17 schema, live response matches) |
| F — Observability (logging/request_id/latency) | PASS |
| G — Tests | PASS (60/60 tests pass, including API and enrollment integration tests) |
| H — Documentation | PASS |

Previous baseline (68%, pre-Phase-1-features) remains an accurate description of the *pre-existing* core pipeline, which is unchanged and still regression-tested as working.

## Next Recommended Implementation
1. **Verification Engine Refinement** – implement top‑K similarity search, return ranked candidates.
2. **Decision Engine & Margin Analysis** – compute top‑1/top‑2 margin and deterministic confidence score.
3. **Multi‑Image Enrollment** – collect 3‑5 quality‑passed images, compute centroid embedding, store.
4. **Enhanced API Responses** – include `quality_score`, `quality_status`, `top_k` list, `confidence_score`, `authentication_reason`.
5. **Structured Logging** – log each authentication attempt with timestamp, user, scores, quality, decision, latency.
6. **Testing Suite** – add unit tests for utils, API endpoints, and quality assessment.

## Changelog Summary (since last audit)
- Added **Image Quality Assessment** module (`scripts/quality_assessment.py`).
- Created **central config** (`server/config.py`) with thresholds, paths, and tunables.
- Implemented **structured logger** (`server/logger.py`).
- Updated **enrollment** and **verification** endpoints to invoke quality assessment and return quality metadata.
- Raised verification threshold to **0.60** for higher precision.
- Refactored preprocessing to use letter‑box padding and proper mean‑std normalization.
- Added **admin registration/login** with salted SHA‑256 hashing.
- Updated documentation (`README`, `WALKTHROUGH.md`, `PHASE1_README.txt`).
- **[2026‑08‑10] Baseline Restoration** – Restored `scripts/utils.py` (6 core functions deleted by RC‑1 attempt); fixed `demo_phase1_onnx.py` ONNX path to use `arcface_fixed.onnx`; verified all APIs, DB, models, and quality assessment operational.
- **[2026‑08‑11] Phase 1 Feature Pass** – Added Top-K/margin/confidence/decision-engine to `/verify`; rewrote `/enroll` for multi-image (3-5) centroid enrollment; wired structured logging + request_id + latency into both endpoints; extended `config.py` with confidence thresholds and startup validation; added `user_exists()` to `database_utils.py`. 54 unit tests written and passing (pure logic). API/enrollment integration tests written but NOT executed (no live server in implementation environment — see AUDIT_REPORT.md). Facial landmark alignment (TASK-000) remains unaddressed and is still the primary blocker to actual identification accuracy.

*This file must be kept up‑to‑date after each implementation iteration.*
