# Agent Progress

## Checkpoint — 2026-10-23

- Confirmed current pipeline: YuNet five-point detection/alignment + SFace 128-D, pipeline `sface_5pt_aligned_raw_bgr_v1`; thresholds unchanged.
- Added four reference-guided synthetic verification candidates to `examples/five_person_demo/`, bringing the set to 25 images (five per identity). Two pass current quality gates (P02, P05); two are retained with blur failures (P01, P03). P04's original `ver1.png` failure remains unchanged.
- Validated actual Uvicorn HTTP enrollment for all five identities on a temporary isolated SQLite database. Inspected stored templates: ACTIVE, finite, 128-D, unit norm, correct model and pipeline metadata.
- Validated `/verify` over HTTP: seven quality-passed genuine probes matched expected identities; three held-out probes were correctly rejected at quality preflight. Four valid separate-cohort unenrolled probes returned `NO_MATCH`.
- Diagnosed the earlier test issue: API tests used `TestClient` without a context manager, skipping lifespan initialization. Changed test fixtures to manage lifespan and added corrupt-image/no-face/multiple-face regression coverage.
- Full suite: 72 collected, 72 passed, 0 failed, 0 skipped; one assertion-rewrite warning.
- No production pipeline, thresholds, configured database, real templates, or auth log changed.

## Next action

Phase 2 remains partial. Obtain quality-passing, independently captured or independently generated held-out views for P01, P03, and P04; then rerun the isolated HTTP genuine/impostor evaluation. Expand identity/session counts and keep development threshold calibration separate from final evaluation before making accuracy claims.
