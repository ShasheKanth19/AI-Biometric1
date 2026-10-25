# G1 template integrity and compatibility report

> **SUPERSEDED INTERIM REPORT.** This file records the 2026-10-23 read-only
> checkpoint. The current G1 outcome and current database baseline are in
> `G1_FINAL_REPORT.md` and `G1_FINAL_EVIDENCE.json`. Do not treat the hashes,
> no-migration statement, or acceptance state below as current.

Audit date: 2026-10-23 (Asia/Calcutta)
Working branch: `gate-G0-doc-corrections`
Base HEAD: `729819f7e810c30deaf86273715f52eea7616306`

**Gate outcome: copy-only execution complete; acceptance is PARTIAL and awaits
review. G2 has not started.** No production database, template, threshold,
model, image, or identity record was changed.

## Scope and safety decision

The G1 plan requests a copy-tested schema migration, but the standing rules
require approval before any schema change. The authorized default was read-only
inspection. Therefore this G1 run implements and tests an integrity checker,
creates a migration/rollback *plan*, and makes no schema or template change,
even on the copy.

Database and sample-image provenance remain **UNKNOWN/BLOCKED**. This report
contains aggregate counts only; it does not export identifiers, embeddings,
credentials, or images.

## Active embedding contract

| Item | Finding | Evidence |
| --- | --- | --- |
| Recognition model | `opencv_sface_2021dec` | VERIFIED from `server/config.py` and ONNX inspection |
| Model SHA-256 | `0BA9FBFA01B5270C96627C4EF784DA859931E02F04419C829E83484087C34E79` | VERIFIED |
| Landmark model | YuNet `face_detection_yunet_2023mar.onnx` | VERIFIED |
| Landmark SHA-256 | `8F2383E4DD3CFBB4553EA8718107FC0423210DC964F9F4280604804ED2552FA4` | VERIFIED |
| Pipeline | SSD quality gate, YuNet five-point landmarks, 112 x 112 similarity alignment, raw-BGR SFace input, L2-normalized output | VERIFIED from current source |
| Pipeline identifier | `sface_5pt_aligned_raw_bgr_v1` | VERIFIED |
| ONNX input/output | `data`: float `[1,3,112,112]`; `fc1`: float `[1,128]` | VERIFIED by ONNX inspection |
| Expected template | finite, nonzero, 128-D, L2-normalized; declared model, pipeline and `ACTIVE` status must all match | VERIFIED from current source |

Dimension alone is not compatibility evidence. The application also checks
model name, pipeline version, active status, numeric validity, and dimension
before matching.

## Isolated copy and hashes

The API port was not listening before the copy. The copy method was:

```powershell
Copy-Item -LiteralPath outputs\embeddings.db `
  -Destination outputs\g1_template_integrity_20261023\embeddings.g1-copy.db
```

| Artifact | Path | SHA-256 before/after inspection |
| --- | --- | --- |
| Original database | `outputs/embeddings.db` | `E0E42640ECEF931D055F0A9BB54A46F9A26BC0CD0BA446F763BC3DE2A5630841` |
| Isolated copy | `outputs/g1_template_integrity_20261023/embeddings.g1-copy.db` | `E0E42640ECEF931D055F0A9BB54A46F9A26BC0CD0BA446F763BC3DE2A5630841` |

The checker opened the copy with SQLite `mode=ro`. Its before/after copy hash
was identical. The original database was not opened for writing.

## Copy-only inspection results

Command:

```powershell
.venv\Scripts\python.exe scripts\template_integrity.py `
  --db outputs\g1_template_integrity_20261023\embeddings.g1-copy.db `
  --output outputs\g1_template_integrity_20261023\template_integrity.json
```

| Classification / check | Count | Evidence label |
| --- | ---: | --- |
| Template rows | 12 | VERIFIED |
| Finite, nonzero vectors | 12 | VERIFIED |
| L2-normalized within absolute tolerance `1e-4` | 12 | VERIFIED |
| Declared dimension equals stored vector length | 12 | VERIFIED |
| Declared-compatible active current-pipeline templates | 9 | VERIFIED for declared metadata only |
| Legacy or inactive templates | 3 | VERIFIED |
| Invalid / malformed templates | 0 | VERIFIED |
| Exact duplicate groups / pairs | 1 / 1 | VERIFIED |
| Near-duplicate non-identical pairs above cosine 0.999 | 0 | VERIFIED |
| Template provenance | UNKNOWN for all 12 | VERIFIED schema gap |

The schema lacks `model_sha256`, `n_enroll_images`, and `quality_summary`.
Thus the nine declared-compatible templates are **not** established as
provenance-verified templates; their capture/model-binary provenance remains
UNKNOWN. The duplicate pair is not attributed to any cause and no identities
were merged, deleted, relabeled, or published.

## Current handling and remediation result

Current `/verify` source excludes a template unless its active status,
dimension, model name, pipeline version, and numeric embedding validation all
match the current contract. This makes legacy/incompatible matching behavior
deterministic. API responses expose an aggregate incompatible-template count;
individual provenance classification and a reviewed UI label are **PARTIAL**.

**Copy-only remediation performed:** none. The isolated copy hash is unchanged
before/after inspection. This was intentional: an automatic status update,
identity merge, deletion, or schema migration requires a written decision.

### Proposed copy-only migration and rollback plan (not executed)

1. Stop the API and make a new, hash-verified copy.
2. On the copy only, add nullable `model_sha256`, `n_enroll_images`, and
   `quality_summary` fields in one transaction.
3. Do not infer missing values from embedding dimension. Preserve rows and mark
   unavailable provenance as `UNKNOWN`; keep legacy rows excluded from matching.
4. Re-run `scripts/template_integrity.py`, compare aggregate results, and run
   synthetic migration/rollback tests before considering any production change.
5. Roll back by discarding the trial copy and restoring the pre-migration copy
   only after verifying its SHA-256. No production replacement is authorized.

## Synthetic validation

```powershell
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider `
  --basetemp C:\AI-Biometric\g1-integrity-test-20261023\pytest-tmp `
  tests\test_template_integrity.py
```

Result: **1 passed**. The fixture covers declared-compatible, legacy,
incompatible-model, unnormalized, malformed, missing-metadata, and exact-
duplicate templates. It also asserts that the inspected synthetic database bytes
are unchanged.

## G1 acceptance checklist

| Acceptance item | Status |
| --- | --- |
| Active model/pipeline contract documented | VERIFIED |
| Original database copied and hash-verified | VERIFIED |
| Original database unchanged during G1 | VERIFIED |
| Read-only integrity check implemented and exercised on the copy | VERIFIED |
| Synthetic compatibility, malformed, legacy, and duplicate cases tested | VERIFIED |
| Legacy templates excluded deterministically from matching | VERIFIED by source and prior isolated API evidence |
| Duplicate cause explained and approved | BLOCKED — one exact pair; provenance unknown |
| Active templates provenance-verified | BLOCKED — schema metadata is incomplete |
| Copy-only migration and rollback plan exists | VERIFIED — plan only; not executed due schema-change approval requirement |
| Production change authorized | NOT AUTHORIZED |

## Stop point

G1 stops here for review. Do not alter the original database, merge/delete the
duplicate, run a schema migration, begin G2, or use unresolved records or
`samples/face1.png` in research until separately authorized.
