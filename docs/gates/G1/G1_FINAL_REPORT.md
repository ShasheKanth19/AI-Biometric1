# G1 final report — template integrity and enrollment correctness

Date: 2026-10-25 (Asia/Calcutta)

Branch: `gate-G0-doc-corrections`

HEAD at start: `729819f7e810c30deaf86273715f52eea7616306`

## Outcome

**G1 engineering work is complete, but gate acceptance remains BLOCKED by
explicit research dependencies. G2 has not started.**

The remaining dependencies are: validated enrollment-consistency and cross-ID
near-duplicate thresholds using authorized development data; review of the one
historical exact-duplicate pair; and resolution of historical database
provenance/consent. The original database still lacks the new metadata schema,
and no production migration is authorized.

No commit, push, merge, model/threshold/dependency change, production database
write, identity merge/deletion, or unresolved-image processing was performed.
Reports contain no identity labels, vectors, credentials, or face images.

## Active template contract

| Property | Verified contract |
| --- | --- |
| Recognition model | `opencv_sface_2021dec` |
| Recognition SHA-256 | `0BA9FBFA01B5270C96627C4EF784DA859931E02F04419C829E83484087C34E79` |
| Landmark model | YuNet `face_detection_yunet_2023mar.onnx` |
| Landmark SHA-256 | `8F2383E4DD3CFBB4553EA8718107FC0423210DC964F9F4280604804ED2552FA4` |
| Pipeline | YuNet five-point landmarks; 112×112 similarity alignment; raw BGR SFace input; per-vector L2 normalization; normalized-mean centroid; final L2 normalization |
| Pipeline identifier | `sface_5pt_aligned_raw_bgr_v1` |
| Expected template | finite, nonzero, normalized 128-D float vector plus matching model, pipeline, model hash, enrollment count, quality summary, and active status |

Dimension alone is never treated as compatibility or provenance evidence.

## Enrollment correctness implemented

- Each per-image vector is validated and normalized before aggregation. The
  centroid rejects malformed, non-finite, dimensionally inconsistent,
  zero-norm, and degenerate inputs.
- Pairwise within-enrollment cosine diagnostics are aggregate-only. An explicit
  synthetic policy rejects mixed-identity sets with
  `INCONSISTENT_ENROLLMENT_IMAGES`.
- Production `WITHIN_ENROLLMENT_MIN_COSINE` remains `NOT_CONFIGURED`; the
  authentication threshold is not reused or presented as enrollment policy.
- Canonically identical cross-ID templates are rejected atomically with
  `EXACT_DUPLICATE_TEMPLATE_REVIEW_REQUIRED`. No identity is merged or deleted.
- Near-duplicate review works when an explicit enrollment threshold is passed.
  Production `CROSS_ID_NEAR_DUPLICATE_MIN_COSINE` remains `NOT_CONFIGURED`.
- New templates store the recognition-model SHA-256, number of accepted
  enrollment images, and aggregate minimum/average/maximum quality. No image
  names or biometric material are stored in that metadata.
- Persistence uses `BEGIN IMMEDIATE`; it rechecks the target identity and
  cross-ID duplicates inside the transaction. Compatible active identities are
  never silently overwritten. A legacy row can be replaced only through the
  named re-enrollment branch. Injected post-write failure rolled back fully.
- Enrollment fails closed with `ENROLLMENT_SCHEMA_MIGRATION_REQUIRED` when the
  required metadata columns have not been explicitly migrated.

The detailed contract is in `G1_IMPLEMENTATION_CHECKLIST.md`.

## Isolated database and hashes

The API was not listening when the baseline copy was made. A SQLite online
backup opened the source with `mode=ro`, producing a transactionally consistent
copy. SQLite backup can change physical page layout, so both full-file hashes
and a logical ordered-row digest were recorded.

| Artifact | SHA-256 | Logical users digest | Result |
| --- | --- | --- | --- |
| Original `outputs/embeddings.db`, before | `0992E4555EE027F847C180C9A76B59DE9D17FBC9A96971EAE3D1946A894E0C66` | `F6C2756D602B3FF0A30049C946D353F2E1BF7B8568D1504F6F47519DDD858EC4` | Read-only source |
| Consistent baseline backup | `7A6759FE3FD39791EE3E9D89EDE4241801842AAAB4C96173DE8310B9740D2720` | same logical digest | Integrity `ok` |
| Migration trial, after | `BA91AC0B10D634EDA9C7D8E1FDCAE2CDB762C49AAD444F644807D450FF40677F` | changed only because three NULL columns were added | Integrity `ok` |
| Injected-failure trial, after rollback | `7A6759FE3FD39791EE3E9D89EDE4241801842AAAB4C96173DE8310B9740D2720` | original logical digest | Byte-identical rollback |
| Restored disposable copy | `7A6759FE3FD39791EE3E9D89EDE4241801842AAAB4C96173DE8310B9740D2720` | original logical digest | Restore to new path succeeded |
| Original, after G1 | `0992E4555EE027F847C180C9A76B59DE9D17FBC9A96971EAE3D1946A894E0C66` | original logical digest | Unchanged |

The current original hash was already different from the older G1 report's
`E0E426…` value when this task began. This run makes no unsupported claim about
who or what changed it; `0992E4…` is the recorded pre-G1 baseline for this task.

## Copy-only migration and classification

The disposable migration added nullable `model_sha256`, `n_enroll_images`, and
`quality_summary` columns in one transaction. Row count remained 12; all 36 new
historical field values remained NULL. A second migration was a no-op. An
injected failure after two `ALTER TABLE` statements restored the exact baseline
hash. Restore created a new file and refused overwrite in synthetic validation.

| Classification | Count |
| --- | ---: |
| Rows | 12 |
| Finite, nonzero, normalized vectors | 12 |
| Declared-compatible active | 9 |
| Legacy/inactive | 3 |
| Invalid | 0 |
| Exact duplicate groups / pairs | 1 / 1 |
| Non-identical near pairs above historical audit cutoff 0.999 | 0 |
| Historical rows with complete new metadata | 0 |
| Historical provenance status | 12 `UNKNOWN` |

The exact-duplicate cause is not known. It was documented for review and was
not remediated, attributed, merged, or published.

## Test evidence

Focused synthetic G1 and relevant regression tests: **64 passed, 2 warnings**.

Final safe suite:

```text
106 passed, 3 deselected, 2 warnings in 14.90s
```

The three unresolved-provenance scenarios are marker-deselected and explicitly
BLOCKED. They were not run, passed, skipped, or xfailed. The suite uses
synthetic fixtures and isolated temporary databases; it did not open the
original database or `samples/face1.png`.

A preceding repository-root collection attempt ran no tests because pytest
encountered two inaccessible historical temporary directories under `outputs`.
Scoping discovery to `tests` produced the successful result above. Raw output
is retained in `pytest_g1_final_output.txt`.

## Changed files for this G1 task

New:

- `server/enrollment_integrity.py`
- `scripts/template_metadata_migration.py`
- `tests/test_enrollment_integrity_g1.py`
- `tests/test_enrollment_persistence_g1.py`
- `tests/test_template_metadata_migration_g1.py`
- `tests/test_unresolved_provenance_blocked.py`
- `pytest.ini`
- `docs/gates/G1/G1_IMPLEMENTATION_CHECKLIST.md`
- `docs/gates/G1/G1_FINAL_EVIDENCE.json`
- `docs/gates/G1/pytest_g1_final_output.txt`
- this report

Modified for G1:

- `server/app.py`
- `server/config.py`
- `server/database_utils.py`
- `scripts/utils.py`
- `scripts/template_integrity.py`
- `tests/test_database_utils.py`
- `RESEARCH_EXECUTION_STATE.md`

Several of those modified files already had uncommitted work when G1 began.
This task preserved that work. All other status entries are inherited and are
not claimed as G1 changes.

## Acceptance checklist

| Criterion | Status |
| --- | --- |
| Active model, binary hash, preprocessing, dimension, normalization documented | VERIFIED |
| Consistent isolated backup and full hashes recorded | VERIFIED |
| Numeric, dimension, normalization, compatibility, duplicate inspection | VERIFIED |
| Historical provenance remains UNKNOWN rather than inferred | VERIFIED |
| Per-image normalization and correct centroid construction | VERIFIED |
| Mixed-identity policy mechanism and synthetic rejection tests | VERIFIED; production threshold BLOCKED pending authorized calibration |
| Exact cross-ID duplicate rejection without automatic merge/delete | VERIFIED |
| Near-duplicate policy mechanism and synthetic tests | VERIFIED; production threshold BLOCKED pending authorized calibration |
| Complete trustworthy metadata required for new active templates | VERIFIED |
| Atomic insert / explicit legacy replacement / rollback | VERIFIED |
| Copy-only migration, idempotence, failure rollback, restore | VERIFIED |
| Historical duplicate explained and approved | BLOCKED — cause/provenance unknown |
| Original database unchanged | VERIFIED |
| Original records and unresolved sample excluded | VERIFIED |
| G2 started | NO |

## Stop point

Stop after G1 review. Do not migrate the original database, configure similarity
thresholds, adjudicate the duplicate, use unresolved biometric material, or
start G2 without separate approval and the named evidence dependencies.
