# G0 reconciliation report — Windows checkout

Audit date: 2026-10-23 (Asia/Calcutta)

Audited commit: `eda74b3d950de4930734ebb58208340c0e3277c8`

Branch: `gate-G0-local-reconciliation`

**Gate result: G0 reconciliation closed for source-of-truth and documentation
scope. Provenance/consent remain unresolved; G1–G6 have not started.**

**Documentation-only follow-up:** after the audit, the user approved the
evidence-backed documentation corrections. They were applied on the existing
`gate-G0-doc-corrections` branch. The raw `G0_EVIDENCE.md` was preserved
unchanged. No application code, tests, frontend, database, images, models,
thresholds or dependencies were modified by this follow-up; no push or merge
was performed.

## Objective and boundaries

This report reconciles cloud audit commit `394a5a4` with the Windows checkout.
No application code, model, configured database, threshold, schema, participant image,
or credential was changed during the audit. Four synthetic `verify2.png` files
were present as local work at audit time; they are tracked additions in the
inherited documentation-correction commit `729819f`, but were not altered by
this documentation review.

## Verified findings

| Area | Finding |
| --- | --- |
| Source | `eda74b3` is ahead of `394a5a4`; its diff changes tests, docs, `.gitignore`, and progress/evaluation records, not application-pipeline source. |
| Pipeline | SSD quality gate, YuNet five-point alignment, and raw-BGR SFace inference are current. A tracked synthetic image produced a 112×112 crop and 128-D normalized embedding. |
| Determinism | Two whole-pipeline runs were exactly equal; maximum absolute difference 0.0, norm 0.99999994, self-similarity 0.99999988. |
| Models | SFace SHA-256: `0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79`; YuNet SHA-256: `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4`. |
| Database | Original and backup SHA-256: `e0e42640ecef931d055f0a9bb54a46f9a26bc0cd0ba446f763bc3de2a5630841`; unchanged through validation. |
| Windows DB | 12 template rows: 9 compatible active 128-D SFace templates, 3 legacy 512-D templates, and one exact duplicate pair. This is not a distinct-person count. |
| Tests | 69 selected tests passed in an isolated source copy, exit 0, with two warnings; the production hash was unchanged. |
| Upload handling at G0 | A zero-byte `/verify` upload returned HTTP 500 in isolation. A separate post-G0 request-boundary fix is recorded in `RESEARCH_EXECUTION_STATE.md`. |

## Cloud versus Windows evidence

The cloud report is **VERIFIED for its own checkout/database only**: it audited
`394a5a4` and five compatible templates. It cannot establish the state of this
Windows database. The Windows audit is **VERIFIED** for this checkout and shows
12 rows, including legacy records and an exact duplicate. The duplicate cause is
**UNVERIFIED**. No identities were exported.

The Windows audit JSON's `scope` wording is stale cloud-helper metadata; its
actual schema and counts are the Windows inspection. `AGENT_PROGRESS.md` and
`PHASE2_BIOMETRIC_EVALUATION.md` report a prior 72/72 run, but its raw output
and run metadata are not retained in the repository. That result is REPORTED.

## Isolated test evidence

A fresh tracked-source copy was created in `%TEMP%`; current model binaries
were copied into it. Before startup, `server.database_utils.DB_PATH` resolved
to that copy's `outputs\embeddings.db`, not the original checkout.

```text
collected 72 items / 3 deselected / 69 selected
69 passed, 3 deselected, 2 warnings in 9.65s
PYTEST_EXIT_CODE=0
```

The three deselected tests each open
`C:\AI-Biometric\biometric_auth\samples\face1.png`. The image exists locally,
but its origin and consent status are unresolved. Processing it is not
authorized at G0. A full 72/72 current reproduction is therefore **BLOCKED**,
not failed. An initial temporary-copy setup error nested model files too deeply
and caused 14 fixture setup errors; the fresh corrected copy yielded 69/69.

## Current implementation and limitations

- **IMPLEMENTED / VERIFIED:** alignment, raw-BGR SFace inference, normalized
  centroid enrollment, compatibility filtering, Top-K ranking, margin and
  UNKNOWN decisions in the isolated synthetic path.
- **BROKEN / VERIFIED:** zero-byte verify upload returns 500.
- **NOT IMPLEMENTED / VERIFIED by source:** backend authorization, slow
  password KDF, rate limiting, liveness/PAD, and template protection.
- **UNVERIFIED:** real-person accuracy, calibration, EER/ROC/FAR/FRR,
  open-set performance, PAD, paper novelty, and data provenance/consent.

The Phase 2 markdown table lacks retained raw scalar scores, a manifest,
frozen split, run metadata, and independent session provenance. It is limited
synthetic functional evidence, not reproducible biometric evaluation evidence.

## Documentation contradictions found at audit time

At audit time, `PROJECT_STATUS.md` described ArcFace, 512-D vectors and letterbox
preprocessing as current; claims 66/66 tests and six active users; calls salted
single SHA-256 secure; and gives unsupported completion percentages. Related
claims remain in `docs/WALKTHROUGH.md`, `docs/PHASE1_README.txt`,
`implementation_plan.md`, `AUDIT_REPORT.md`, and the frontend footer.

The approved follow-up corrected the documentation files within scope and
removed the named-user list. `frontend/index.html` was deliberately left
unchanged because it is application code and the approval was documentation-only.
Historical claims in older material are labeled REPORTED or UNVERIFIED rather
than silently presented as current facts. See
`PROPOSED_DOCUMENTATION_CORRECTIONS.md` for the applied-scope record.

## G0 acceptance checklist

| Item | Status |
| --- | --- |
| Current commit and Windows DB reconciled with cloud evidence | VERIFIED |
| Production database unchanged during validation | VERIFIED |
| Current pipeline executed on synthetic input | VERIFIED |
| Authorized isolated suite executed | VERIFIED (69/69) |
| Full 72-test result reproduced | BLOCKED |
| Documentation corrections applied without unsupported percentages or personal identifiers | VERIFIED |
| Real-person provenance and consent established | BLOCKED |

## Required approval and next action

Documentation-only corrections have been approved and applied. Provide the
origin and documented-consent status of the 12 Windows template rows and
`samples/face1.png` before any research use; keep them out of experiments and
paper materials until then. G0 reconciliation is closed, but do not begin G1
without separate approval.
