# Project Status — AI Biometric Authentication

Last reconciled: 2026-10-23 (Asia/Calcutta)
Evidence basis: Windows G0 reconciliation for commit `eda74b3d950de4930734ebb58208340c0e3277c8`; see [G0 reconciliation report](docs/gates/G0/G0_RECONCILIATION_REPORT.md) and [G0 evidence](docs/gates/G0/G0_EVIDENCE.md).

## Current verified state

- **Pipeline — VERIFIED for the inspected source and isolated synthetic run:** OpenCV SSD quality gate, YuNet five-point landmarks, 112×112 similarity alignment, raw-BGR SFace inference, and L2-normalized 128-D embeddings. The pipeline version is `sface_5pt_aligned_raw_bgr_v1`. This verifies implementation/execution, not real-person accuracy.
- **Enrollment and decisions — PARTIAL:** normalized-centroid enrollment, template compatibility filtering, Top-K ranking and deterministic MATCH/NO_MATCH/UNKNOWN logic are implemented. The synthetic isolated path ran; identity consistency, concurrency and exhaustive malformed-input handling are not established.
- **Test run — VERIFIED:** the Windows isolated runner collected 72 tests, selected 69, and reported **69 passed**. Three were **deselected and not run** because they open `samples/face1.png`, whose provenance and consent are unresolved. They are not passes or ordinary skips. The run used an isolated source copy; the production database hash was unchanged. See the exact output in `docs/gates/G0/G0_RECONCILIATION_REPORT.md`.
- **Separate cloud run — VERIFIED only for its cloud checkout/commit:** 67 collected, 64 passed, 3 skipped. This is a different run and commit; do not combine it with the Windows result.
- **Historical 72/72 claim — REPORTED, not reproduced:** prior progress/evaluation documents report 72 passed, but raw output and run metadata were not retained for G0 reconciliation.
- **Windows database — VERIFIED read-only inventory:** 12 template rows: 9 compatible active 128-D SFace rows and 3 legacy 512-D rows. One exact duplicate pair was observed. This is a template-row count, not a distinct-person count; no identities are published here. No migration or write was performed. Database and backup hashes matched before/after validation.
- **Upload handling — BROKEN for one tested input:** an empty `/verify` upload returned HTTP 500 in the isolated runtime; a non-empty corrupt image returned 400.
- **Data provenance/consent — BLOCKED:** origin and consent for local database records and `samples/face1.png` are unresolved. Neither was used in experiments. Do not inspect/process them for biometric experimentation or include them in research claims until authorization is established.

## Test-result distinctions

| Evidence run | Collected | Passed | Failed | Skipped | Deselected / blocked | Scope |
|---|---:|---:|---:|---:|---:|---|
| Windows G0 isolated run | 72 | 69 | 0 | 0 | 3 | Current Windows checkout; three tests not run due unresolved sample provenance |
| Cloud G0 run | 67 | 64 | 0 | 3 | 0 | Separate cloud checkout/commit only |
| Earlier 72/72 report | REPORTED | REPORTED | — | — | — | Raw runner output and metadata unavailable; not reproduced |

The Windows runner recorded the three blocked tests as *deselected*, not as skips. The reason for deselection was an explicit consent/provenance boundary. Do not run them against the original sample to achieve a nominal full-suite count.

## Historical claims and their status

- The old ArcFace/512-D/letterbox pipeline description is **OUTDATED** for the current API path. Legacy CLI/model artifacts may still contain ArcFace references; they are not the current recognition pipeline.
- The historical `66/66` test result is **REPORTED / UNVERIFIED** and was not reproduced by G0.
- The historical `0.9871` similarity result and claims attributing it to missing alignment are **REPORTED / UNVERIFIED**; they are not current measured performance evidence.
- The former six-user count and named-user list are **UNVERIFIED** for the current database and are intentionally omitted. G0 found 12 template rows; rows do not establish people, identity, consent or duplicate cause.
- Historical accuracy, FAR/FRR, ROC/EER, threshold calibration and project completion percentages are **UNVERIFIED** unless supported by a separately retained, reproducible experiment. No such claim is made here.
- Salted single SHA-256 password storage is present in the code, but describing it as secure is unsupported. Backend authorization, a slow password KDF, rate limiting, liveness/PAD and template protection are not implemented in the inspected application path.

## Gate status and next actions

**G0 documentation correction only. G0 approval remains pending; G1–G6 have not started.** This branch applies evidence-backed documentation corrections only. It does not resolve data provenance/consent, authorize experiments, fix application defects, change templates, tune thresholds, or authorize G1. No push or merge is authorized.

Before research involving records or sample images, obtain documented origin/consent and an approved protocol. Keep blocked tests blocked until the sample is cleared or test design is separately approved. G1 requires separate user approval under the master execution plan.
