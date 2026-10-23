# Research execution state

Updated: 2026-10-23 (Asia/Calcutta)

## Current gate and authorization

- Current gate: **G0 — documentation-only corrections supported by the G0 evidence**.
- G0 documentation corrections: approved and applied on this branch.
- G0 overall approval: **PENDING**. G1–G6 have not started; do not begin G1 without separate approval.
- No approval to process the original records or `samples/face1.png`; provenance and consent remain unresolved.
- No push, merge, database migration, threshold change, application fix or dependency change was authorized or performed.

## Repository state

- Audited commit: `eda74b3d950de4930734ebb58208340c0e3277c8`.
- Branch: `gate-G0-doc-corrections` (already existed and was checked out when this task began).
- Existing local work preserved, including the four untracked synthetic `verify2.png` files and pre-existing untracked G0 reports/evidence.
- Documentation changes in this task are unstaged and uncommitted; no existing local work was discarded.

## Verified evidence and test results

- Windows original database and pre-audit backup hashes match; the database was not opened for writing. The read-only inventory reports 12 template rows: 9 compatible active 128-D SFace rows, 3 legacy 512-D rows, and one exact duplicate pair. This is not a verified count of distinct people. Provenance and consent are unresolved.
- Current pipeline was run twice on an allowed tracked synthetic image in an isolated source copy; output was deterministic 128-D normalized SFace. No original records or `samples/face1.png` were used.
- Windows G0 isolated runner: **72 collected, 69 selected and passed, 0 failed, 0 skipped, 3 deselected/not run**. The runner deselected the three tests because they open `samples/face1.png`; origin/consent is unresolved. They are blocked, not passed and not reported as ordinary skips.
- Separate cloud G0 run: **67 collected, 64 passed, 0 failed, 3 skipped** for a different commit/checkout. Do not combine this with the Windows count.
- A prior 72/72 report in `AGENT_PROGRESS.md` and `PHASE2_BIOMETRIC_EVALUATION.md` is now labeled **REPORTED**; G0 did not reproduce it because raw runner output and metadata were not retained.
- Zero-byte `/verify` HTTP 500 was reproduced in an isolated copy. No fix was made.

## Documentation-only corrections applied

- Replaced the stale current-state summary in `PROJECT_STATUS.md` with evidence-labeled Windows G0 facts; removed the historical user-name list and unsupported completion percentages.
- Updated `RESEARCH_EXECUTION_STATE.md`, `AGENT_PROGRESS.md`, the Phase 2 evaluation, the demo README, and G0 correction/reconciliation notes so the 69 passed / 3 blocked Windows result is distinct from both the separate cloud run and un-reproduced 72/72 claim.
- Marked ArcFace/512-D/letterbox narratives and old scores/test counts as historical, REPORTED or UNVERIFIED where appropriate.
- Left `frontend/index.html` untouched because it is application code. No source, tests, database, images, models, thresholds or dependencies were modified.

## Remaining blockers / stop point

- Origin and documented consent for the 12 Windows database rows and local sample image are unresolved. Do not use those records or image in experiments or publish personal identifiers.
- Current historical Phase 2 score tables lack a retained run manifest/raw output and independent-session provenance; they are not reproducible real-subject research evidence.
- The current G0 step is complete only as a documentation correction. Do not start G1, push, or merge without the user's explicit approval.
