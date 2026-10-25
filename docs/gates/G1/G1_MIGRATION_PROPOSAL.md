# G1 proposal — not deployed

The schema described here has now been rehearsed on isolated copies; see
[G1_CONTINUATION.md](G1_CONTINUATION.md). It is not deployed or integrated into
runtime enrollment. The original database remains unchanged. Preserve the present uppercase template statuses and
the existing `embedding_dimension`, `model_name`, `pipeline_version`,
`created_at` and `updated_at` fields. Do not add a redundant dimension column.

Proposed nullable additions to `users`:

```sql
ALTER TABLE users ADD COLUMN model_sha256 TEXT;
ALTER TABLE users ADD COLUMN n_enroll_images INTEGER;
ALTER TABLE users ADD COLUMN quality_summary TEXT;
```

The implemented `scripts/template_migration.py` checks existing column types
before issuing each statement and uses a transaction. Its CLI only creates
and modifies new copies; it cannot deploy in place. Do not run this SQL directly
against the source DB.

Historical values remain NULL/UNKNOWN. Never attach the current model hash to
historical embeddings as if that proved which weights generated them. Fresh
authorized enrollment can record the loaded model hash and actual successful
image count. Avoid storing filenames, faces or raw embeddings in quality logs.
Consent/source evidence stays in an access-controlled provenance record, not
invented from dimensional compatibility or an enrollment timestamp.

Unknown or incompatible historical records require an approved policy before
any status is changed. Do not merge or delete exact/near duplicate identities.
Investigate source-image/log provenance only when access and consent permit it.

Before approval to deploy: test migration idempotency, constraint/error rollback,
preservation of every old vector/row, and restore on a disposable copy. Freeze
writes during a restore test. Rollback should restore a separately verified
pre-migration backup to a disposable destination and compare schema/content;
never assume dropping columns recreates the original bytes. Production restore
requires a later explicit approval. Synthetic tests and a cloud copy-only
rehearsal now cover these migration/rollback checks. Windows execution and
production deployment remain unperformed.

Enrollment continuation proposal: calculate within-enrollment pair consistency
before centroid creation, and issue a warning/review result for enrollment
matching an existing distinct ID. Decide thresholds and fail/warn semantics from
authorized development data and an approved API contract; do not silently reuse
the authentication threshold. Synthetic fixtures can prove control flow but
cannot calibrate these biometric policies. Existing thresholds were preserved.

G1 remains partial until these decisions, implementation and copy-only tests
are completed and reviewed. G2 has not begun.
