# G1 implementation checklist

Status: implementation contract approved by the user on 2026-10-25; G2 is out
of scope.

## Enrollment policy contract

- Every accepted per-image embedding must be a finite, nonzero vector with the
  configured dimension. Each vector is L2-normalized before aggregation.
- The enrollment centroid is the L2-normalized mean of those normalized
  vectors. A non-finite or zero-norm aggregate is rejected.
- `WITHIN_ENROLLMENT_MIN_COSINE` is a separate, named policy parameter. It is
  **NOT_CONFIGURED** until it is validated on authorized development data. It
  must not inherit or reuse the authentication match threshold.
- Exact cross-ID duplicates are detected by canonical float32 template bytes
  and are rejected for manual review without requiring a calibrated threshold.
- `CROSS_ID_NEAR_DUPLICATE_MIN_COSINE` is a separate, named policy parameter.
  It is **NOT_CONFIGURED** until validated. Synthetic tests may pass an explicit
  value to verify behavior; that test value is not a production default.
- No automatic identity merge, deletion, or relabeling is permitted.

## Persistence contract

- New active templates require `model_sha256`, `n_enroll_images`, and an
  aggregate-only JSON `quality_summary`, in addition to model name, pipeline
  version, dimension, and status.
- Enrollment persistence uses one `BEGIN IMMEDIATE` transaction. Inside that
  transaction it rechecks the target identity, checks cross-ID duplicates, and
  performs exactly one insert or an explicit legacy re-enrollment update.
- An existing compatible active identity is rejected. Legacy replacement is
  allowed only through the explicit re-enrollment branch; silent upsert is not
  allowed.
- If the required G1 schema is absent, persistence fails closed and directs the
  operator to the separately reviewed migration workflow.
- Failure at any point rolls back the transaction; no partial template or
  metadata row may remain.

## Migration and evidence contract

- Migration operates on a named isolated copy only and adds nullable metadata
  columns in one transaction. Historical values stay NULL/UNKNOWN.
- Re-running migration must be a no-op. Existing columns, types, row counts,
  embeddings, identifiers, and historical values must remain unchanged.
- Injected migration failure must roll back every schema change.
- Restore must create a new disposable database from a verified backup and must
  not overwrite an existing path.
- Reports contain aggregate counts and digests only; no identifiers, vectors,
  credentials, or unresolved-provenance images are published.

## Acceptance boundary

Engineering implementation can be verified with synthetic fixtures. Full G1
acceptance remains blocked if the historical exact-duplicate cause is unknown,
historical provenance is unknown, or production enrollment policy thresholds
have not been validated on authorized development data.
