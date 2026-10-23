# PROJECT STATUS — earlier cloud-only proposal (superseded)

Audit date: 2026-10-23. Source commit: `394a5a4d1b1c9f5c01764353026901c5283cfcdf`.
This proposal applies to the cloud checkout only and is superseded for the
Windows checkout by `PROJECT_STATUS.md` and `G0_RECONCILIATION_REPORT.md`.
Its cloud test count and database inventory must not be substituted for the
Windows G0 evidence.

## Current implemented system

VERIFIED in a filesystem-isolated cloud copy: FastAPI, SQLite, OpenCV SSD quality detection, YuNet five-point landmarks, 112×112 similarity alignment, raw-BGR float32 NCHW input to SFace, 128-D L2-normalized embeddings, dot-product similarity, multi-image normalized centroid enrollment, Top-K matching and deterministic MATCH/NO_MATCH/UNKNOWN decisions. The graph internally subtracts 127.5 and multiplies by 1/128. The frontend is static HTML/React; browser behavior was not run in G0.

## Verification evidence and limits

- VERIFIED: 67 tests collected; 64 passed, 0 failed, 3 skipped, 0 xfailed/xpassed. Skips depend on a missing hardcoded Windows photo path. Original API tests do not all isolate DB state or run lifespan; the audit instead used unchanged code in an isolated copy with a fresh DB and safety guards.
- VERIFIED synthetic smoke evidence: five fictional identities, three enrollment photos each and one held-out portrait each. All 20 quality checks passed; five enrollments succeeded; all five probes ranked their expected identity first and returned MATCH_HIGH_CONFIDENCE. These observations are not a real-subject accuracy estimate.
- VERIFIED repeat-input observation: exact same embedding twice on one CPU synthetic input; maximum absolute difference 0.0 at tolerance 1e-7.
- VERIFIED cloud DB read-only inventory: five compatible ACTIVE 128-D synthetic templates; finite/nonzero norms; no exact or cosine >0.999 duplicate pair among ten unordered comparisons. Original database SHA-256 unchanged throughout. The user's Windows database was not audited.

## Known limitations and defects

- PARTIAL quality gate: sharpness uses native-size face ROI, brightness uses whole frame, thresholds are uncalibrated literals duplicated in config. Brightness/blur robustness is not scientifically established.
- BROKEN zero-byte verification upload: HTTP 500; nonempty corrupt image and blank image return 400.
- NOT IMPLEMENTED backend authentication/authorization on sensitive routes, slow password KDF, app rate limiting, liveness/PAD or template protection. Current password storage uses per-user random salt plus single SHA-256; login does not issue a session/token.
- PARTIAL logging: early verification failures and admin authentication are not included in structured attempt logs; user IDs are logged without pseudonymization.
- PARTIAL template integrity: dimension/model/pipeline filtering exists; model SHA-256, enrollment-image count and quality provenance are absent; mixed-identity enrollment and same-face/different-ID prevention are absent. A legacy same-ID record can be overwritten during reenrollment; no such original-data operation was performed.
- PARTIAL UI contract: UNKNOWN is rendered, but error payloads may lose their backend rejection reason; ACTIVE compatibility labeling is incomplete. Browser testing remains UNVERIFIED.
- Legacy CLI still references a missing ArcFace model and is not the API pipeline. Old ArcFace/512-D/letterbox documentation and historical numerical claims must be archived or corrected with their evidence labels.

## Evaluation and next approved work

BLOCKED/UNVERIFIED: consented research dataset, frozen subject-disjoint split, quality calibration, B0–B3 ablation, ROC/DET/EER/FAR/FRR, subject-bootstrap intervals, open-set evaluation and physical presentation-attack study. Historical accuracy and completion percentages are not current verified findings. No calibrated-probability interpretation of confidence is supported.

G0 only: review the evidence and approve doc-only corrections. Handoff section 2.4 is needed before reconciling B0–B3 definitions. Human consent/capture prerequisites remain mandatory for the research dataset. G1–G6 have not started; each requires separate approval under MASTER_EXECUTION_PLAN_G0_G6.md.
