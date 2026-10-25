# Research execution state

Updated: 2026-10-25 (Asia/Calcutta)

## Current gate and authorization

- G0 reconciliation: **CLOSED** for source-of-truth and documentation scope.
- G0 documentation corrections: approved and applied on this branch.
- Current gate: **G1 — engineering complete; acceptance BLOCKED pending review**.
- Enrollment integrity, atomic persistence, trustworthy new-template metadata,
  and copy-only migration/rollback are implemented and synthetically verified.
  G2–G6 have not started.
- No approval to process the original records or `samples/face1.png`; provenance and consent remain unresolved.
- No push, merge, production database migration, threshold value, model, or
  dependency change was performed. A schema migration was exercised only on a
  disposable isolated copy. The bounded `/verify` request-validation fix was
  separately authorized and completed before G1.

## Repository state

- Audited commit: `eda74b3d950de4930734ebb58208340c0e3277c8`.
- Branch: `gate-G0-doc-corrections` (already existed and was checked out when this task began).
- No existing local work was discarded. The four synthetic `verify2.png` files
  are tracked additions in inherited commit `729819f`; their binary content was
  not changed during this documentation-only review.
- Documentation and bounded `/verify` development changes in this task are unstaged and uncommitted; no existing local work was discarded.

## Verified evidence and test results

- Windows original database and pre-audit backup hashes match; the database was not opened for writing. The read-only inventory reports 12 template rows: 9 compatible active 128-D SFace rows, 3 legacy 512-D rows, and one exact duplicate pair. This is not a verified count of distinct people. Provenance and consent are unresolved.
- Current pipeline was run twice on an allowed tracked synthetic image in an isolated source copy; output was deterministic 128-D normalized SFace. No original records or `samples/face1.png` were used.
- Windows G0 isolated runner: **72 collected, 69 selected and passed, 0 failed, 0 skipped, 3 deselected/not run**. The runner deselected the three tests because they open `samples/face1.png`; origin/consent is unresolved. They are blocked, not passed and not reported as ordinary skips.
- Separate cloud G0 run: **67 collected, 64 passed, 0 failed, 3 skipped** for a different commit/checkout. Do not combine this with the Windows count.
- A prior 72/72 report in `AGENT_PROGRESS.md` and `PHASE2_BIOMETRIC_EVALUATION.md` is now labeled **REPORTED**; G0 did not reproduce it because raw runner output and metadata were not retained.
- **G0 observation:** zero-byte `/verify` HTTP 500 was reproduced in an isolated copy; the separate post-G0 fix is recorded below.
- **Post-G0 development verification:** a synthetic zero-byte `/verify` upload reproduced HTTP 500. The bounded request-boundary fix now returns HTTP 400 with `Empty image upload`; malformed non-empty uploads retain the HTTP 400 `Invalid image` response. Focused synthetic tests: 3 passed. Broader isolated safe suite after adding the regression: **70 passed, 3 deselected, 2 warnings**. The three deselections remain BLOCKED because they open `samples/face1.png`; the additional pass is the new regression test and must not be folded into the preserved G0 69-pass result.
- **G1 final result:** the current original database remained unchanged at
  SHA-256 `0992E4555EE027F847C180C9A76B59DE9D17FBC9A96971EAE3D1946A894E0C66`.
  Its consistent SQLite backup has the same logical 12-row digest. A disposable
  copy migration added three nullable metadata columns, preserved 12 rows and
  all historical NULL/UNKNOWN values, was idempotent, rolled back an injected
  failure byte-for-byte, and restored to a new path. Classification remains 9
  declared-compatible active, 3 legacy/inactive, 0 invalid, and one unexplained
  exact duplicate pair; all 12 historical rows remain provenance UNKNOWN.
- **G1 tests:** focused synthetic/relevant regression suite: **64 passed, 2
  warnings**. Final safe suite: **106 passed, 3 deselected, 2 warnings**. The
  three unresolved-provenance scenarios were BLOCKED/deselected, not run,
  passed, skipped, or xfailed. A prior root-discovery attempt ran no tests and
  had two collection errors from inaccessible historical temp directories.
- **G1 policy status:** exact cross-ID duplicates are rejected atomically.
  Within-enrollment and cross-ID near-duplicate policy mechanisms are tested,
  but production thresholds remain explicitly `NOT_CONFIGURED`; authentication
  thresholds were not reused. See `docs/gates/G1/G1_FINAL_REPORT.md`.

## Documentation-only corrections applied

- Replaced the stale current-state summary in `PROJECT_STATUS.md` with evidence-labeled Windows G0 facts; removed the historical user-name list and unsupported completion percentages.
- Updated `RESEARCH_EXECUTION_STATE.md`, `AGENT_PROGRESS.md`, the Phase 2 evaluation, the demo README, and G0 correction/reconciliation notes so the 69 passed / 3 blocked Windows result is distinct from both the separate cloud run and un-reproduced 72/72 claim.
- Marked ArcFace/512-D/letterbox narratives and old scores/test counts as historical, REPORTED or UNVERIFIED where appropriate.
- Left `frontend/index.html` untouched because it is application code. No source, tests, database, images, models, thresholds or dependencies were modified.

## Remaining blockers / stop point

- Origin and documented consent for the 12 Windows database rows and local sample image are unresolved. Do not use those records or image in experiments or publish personal identifiers.
- Current historical Phase 2 score tables lack a retained run manifest/raw output and independent-session provenance; they are not reproducible real-subject research evidence.
- G1 engineering work is complete, but acceptance is BLOCKED by the unexplained
  historical duplicate, unresolved historical provenance/consent, and the lack
  of validated enrollment-consistency and near-duplicate thresholds. The
  original still lacks the new metadata columns, so enrollment fails closed
  until a production migration is separately approved. Do not start G2, push,
  merge, migrate the original, or alter original records without explicit
  approval. See `docs/gates/G1/G1_FINAL_REPORT.md`.
