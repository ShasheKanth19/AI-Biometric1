# G0 documentation corrections — applied

User approval for documentation-only corrections was received. Corrections
based on Windows G0 evidence have been applied on branch
`gate-G0-doc-corrections`. This record describes the approved scope; the raw
`G0_EVIDENCE.md` remains unchanged. No biometric-performance claim is added.

## Replacement current-status summary

> The implemented pipeline uses SSD quality detection, YuNet five-point
> landmarks, 112×112 similarity alignment, raw-BGR SFace inference, 128-D
> L2-normalized embeddings, normalized-centroid enrollment, Top-K ranking, and
> deterministic MATCH/NO_MATCH/UNKNOWN rules. This confirms functional
> execution on isolated synthetic inputs only; it is not a real-subject
> accuracy or security evaluation.

## Replacement test and database summary

> On 2026-10-23, the Windows isolated runner collected 72 tests, selected 69,
> and reported 69 passed. Three tests were deselected/not run because they open
> a local face sample whose provenance and consent are unresolved. These are
> BLOCKED—not passes or ordinary skips. The production database hash was
> unchanged. A separately reported 72/72 run requires preserved raw output and
> metadata before it can be treated as reproduced evidence. The separate cloud
> run (67 collected, 64 passed, 3 skipped) applies only to that cloud checkout.

> The Windows database contains 12 template rows, not a verified count of
> people: 9 compatible active SFace templates, 3 legacy 512-D templates
> requiring reenrollment, and one exact duplicate pair. Do not infer identity,
> consent, or migration actions from this inventory.

## Required edits by document

| File | Proposed correction |
| --- | --- |
| `PROJECT_STATUS.md` | Applied: replaced stale current-state claims with Windows G0 evidence, explicit test distinctions, data caveats, and historical labels; removed personal names and unsupported completion percentages. |
| `docs/WALKTHROUGH.md` and `docs/PHASE1_README.txt` | Applied: marked ArcFace/letterbox/512-D content historical and linked current evidence; salted SHA-256 security wording is explicitly unsupported. |
| `implementation_plan.md` and `AUDIT_REPORT.md` | Applied: marked old pipeline, score, test-count, and completion assertions historical/REPORTED/UNVERIFIED. |
| `frontend/index.html` | Not changed: excluded because it is application code, outside the documentation-only approval. |
| `AGENT_PROGRESS.md` and `PHASE2_BIOMETRIC_EVALUATION.md` | Applied: prior 72/72 claim is REPORTED; current Windows 69-pass / 3-deselected BLOCKED result is kept separate. Historical synthetic measurements remain labeled and caveated. |
| `RESEARCH_EXECUTION_STATE.md`, `G0_RECONCILIATION_REPORT.md`, demo README | Applied: branch/worktree, gate status and evidence distinctions updated; prior local changes preserved. |

## Statements that must remain out of the paper

- Real-person accuracy, EER, ROC, calibrated FAR/FRR, liveness/PAD, or
  impersonation-resistance claims.
- A claim that the database contains six people or that the duplicate cause is
  known.
- Any claim that local records have documented consent until the collector and
  institution provide it.
- “Secure authentication” claims beyond limited implemented functionality.

No source, test, frontend, database, model, threshold or dependency was
changed by this documentation review. The inherited commit `729819f` already
tracks four synthetic `verify2.png` additions; their binary content was not
altered during the review. No personal identifiers were added to the corrected
status.
