# G1 continuation — copy-only migration and rollback

**Status: PARTIAL.** Migration rehearsal is VERIFIED; G1 acceptance is still
not met. G2 remains unstarted. This work follows the user's instruction to
continue after the initial G1 report and concrete migration proposal.

## Objective and implementation

Add and test the proposed metadata migration entirely on new copies. The
source is the cloud checkout at commit
`2c71aa00ea493b2eab1f17d95b02f33ed34f1deb` on `gate-G1-template-integrity`.
It is not the later Windows checkout. All pre-existing work was preserved.

Added `scripts/template_migration.py`, a standalone rehearsal tool. It opens
the source read-only, creates a private backup and a separate working copy,
adds nullable `model_sha256 TEXT`, `n_enroll_images INTEGER` and
`quality_summary TEXT` transactionally, and restores the backup to another
new file. It has no in-place deployment or restore option. Existing output
folders are refused; output inside the source database directory is refused.

The implementation preserves legacy columns, every old row in every table,
all templates/statuses, and any existing metadata values. It does not infer or
backfill historical model hashes, image counts or quality summaries. Existing
columns with incompatible types cause rejection. A second migration is a no-op.

Added `tests/test_template_migration.py`: eight synthetic tests cover copy-only
migration and restore, partial-DDL failure rollback, idempotency/preservation,
incompatible schema, missing table/source, and overwrite protection.
Synthetic opaque BLOB data also exercises all-table content preservation.

Application functions/API modified: none. Original database/schema modified:
none. Dependencies added: none. Models/images/thresholds changed: none.
The private rehearsal changes only copies, outside the repository. It does not
connect the new columns to live enrollment; historical provenance stays UNKNOWN.

## Commands and results — VERIFIED

Commands from `/workspace/AI-Biometric1`:

```bash
.venv/bin/python /workspace/g1-template-integrity-20261025/migration_validation/run_validation.py
.venv/bin/python -m scripts.template_migration --repo . --source outputs/embeddings.db --out /workspace/g1-template-integrity-20261025/migration_trial
git diff --check
```

The validation runner makes a disposable checkout with fresh test databases,
omits sample images, blocks access to the original SQLite DB and writes to
the original checkout, and hashes all original output/model files around each
test phase. It captures exact pytest selections and child commands in the
attached logs/JSON. All phases exited zero, with zero blocked access attempts.

| Validation | Exact result |
|---|---|
| Focused migration tests | 8 passed |
| Isolated safe regression | 93 passed, 3 deselected, 2 xfailed, 3 warnings |
| Real cloud DB copy rehearsal | 3 nullable columns added on copy; second run adds none |
| Preservation | All old columns and all-table contents unchanged on migrated copy |
| Historical added fields | NULL; no invented provenance |
| Migration and restored-copy integrity | Both `PRAGMA integrity_check` returned `ok` |
| Restore | Original schema and all-table contents reproduced in a new copy |

The 2 strict xfails remain failed G1 requirements, not passed safeguards:
mixed-identity enrollment rejection and a cross-ID duplicate warning.
The 3 deselected tests remain BLOCKED due to unresolved `samples/face1.png`
provenance. Warnings are the same Starlette/httpx and startup-event deprecations.
These numbers are a new cloud run, distinct from earlier cloud/Windows runs.

Full before/after source and private-copy hashes are in
`continuation/migration_trial.json`. Source SHA-256 before and after is:

`d98534fec1adc3b3655927e55f0fb6232686b76fef596c5f9cd367da268d8260`

The backup is verified unchanged. Restored schema/content equality, rather
than SQLite file-byte equality, establishes restore correctness. Backup API
copies may have different file hashes. Private files are not included in the
hand-back archive. Reports contain no credentials, vectors or source identities.

## Files and effects

New functions implement read-only backup, schema/content comparison,
transactional metadata addition and the complete copy-only trial. New files:
`scripts/template_migration.py`, `tests/test_template_migration.py`, this report,
and raw evidence under `docs/gates/G1/continuation/`. The initial G1 report is
cross-linked and the migration proposal updated; original raw logs are preserved.

No runtime performance impact; audit/migration timing is not a biometric
performance result. No template protection, authentication or security claim
was added. Restore creates a new file and does not provide a live deployment
or concurrent-writer recovery procedure.

## Acceptance and remaining work

| G1 criterion | Current status |
|---|---|
| Consistent copies and original DB unchanged | VERIFIED |
| Migration idempotent; partial DDL rolls back on injected failure | VERIFIED, synthetic |
| Existing data/status/metadata preserved | VERIFIED, synthetic and cloud copy |
| Backup restore tested on a copy | VERIFIED |
| Vector/metadata checks and legacy exclusion | VERIFIED in initial G1 run |
| No untraceable active templates | FAILED: historical model linkage/source consent still UNKNOWN |
| Mixed-identity rejection | FAILED: strict xfail; production behavior unchanged |
| Cross-ID duplicate warning | FAILED: strict xfail for exact duplicate case |
| Windows state checked | BLOCKED: current Windows checkout/DB unavailable here |
| Production migration | NOT PERFORMED; no authorization to deploy |

Next G1 development needs an enrollment policy: within-enrollment consistency
and cross-ID warning semantics, backed by authorized development data. No
cutoff is chosen here, and no authentication threshold is silently reused.
The available synthetic fixtures establish logic defects, not calibrated
biometric policy. Windows validation must use its actual current checkout.

Stop here for review. No commit, push, merge, PR or G2 work was performed.
