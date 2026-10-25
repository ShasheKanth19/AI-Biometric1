# G1 — Template integrity and enrollment correctness

Status: **PARTIAL — acceptance not met; stopped for review.**

This is the initial G1 audit record. A subsequent copy-only migration and
rollback rehearsal is documented in [G1_CONTINUATION.md](G1_CONTINUATION.md).
That follow-up closes the migration-test gap; the two enrollment safeguards
and Windows/provenance gaps remain unresolved. Initial test counts and
statements about migration below describe the initial run, not the follow-up.

## Objective and scope

Inspect template integrity without changing the source database; establish
enrollment correctness with synthetic fixtures. No research evaluation was run.

**VERIFIED:** executed in the cloud checkout on `gate-G1-template-integrity`,
based on `2c71aa00ea493b2eab1f17d95b02f33ed34f1deb`. Initial working tree was clean.
All 75 previously tracked files remain byte-identical to HEAD. No existing work
was discarded. Only new tooling, tests and G1 evidence were added.

**REPORTED:** the Windows checkout has later G0 corrections and the empty-upload
fix. Its reported database has 12 rows, including legacy records and a duplicate.
**BLOCKED:** this environment cannot access that checkout or database. These
cloud results do not validate or replace Windows results. No fetch, reset,
merge or history rewrite was used to reconcile the difference.

## Pipeline and template contract

**VERIFIED (code):** `server/config.py:15`, `:16`, `:20`, `:61`, `:62` declare
SFace, YuNet, 128 dimensions and `sface_5pt_aligned_raw_bgr_v1`.
The API first uses SSD/Haar quality checks, then YuNet five-point landmarks,
similarity alignment to 112×112 (`scripts/utils.py:115`), raw BGR float32 NCHW
preprocessing (`:138`), SFace inference and L2 normalization (`:160`).

**VERIFIED (runtime):** model input `data`, float32 `[1,3,112,112]`; output `fc1`,
float32 `[1,128]`. A synthetic constant tensor, aligned with synthetic landmarks,
produced a finite unit-norm 128-D vector, identical on repeat inference. This is
a tensor/inference check; no face-detection accuracy or identity result is claimed.

Artifact hashes (current files, not proof of historical template provenance):

| Artifact | SHA-256 |
|---|---|
| SFace | `0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79` |
| YuNet | `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4` |

`server/app.py:310` requires ACTIVE status, matching model/pipeline/dimension
metadata and a numerically valid vector before matching. Dimension alone does
not qualify a template. The numerical validator does not enforce unit norm;
the new inspector separately reports normalization problems. Its norm tolerance
1e-3 and near-duplicate cutoff 0.999 are audit diagnostics, not changed production
thresholds. No calibration was performed.

The centroid is the arithmetic mean of inference-normalized vectors followed
by L2 normalization (`server/app.py:244`, `scripts/utils.py:212`). The centroid
helper itself assumes normalized inputs. The synthetic test verifies this rule
for normalized inference outputs, not arbitrary unnormalized inputs.

## Database findings — VERIFIED, cloud copy only

The tool opened the source with SQLite `mode=ro` and `query_only=ON`, created a
consistent snapshot with the SQLite backup API, and inspected that snapshot
read-only. Both copies made during the task passed `PRAGMA integrity_check`.
Private snapshots remain outside the repository under
`/workspace/g1-template-integrity-20261025/`; they must not be distributed.
SQLite backups may have a different file hash from the source despite preserving
the database contents. Source and snapshot are therefore compared separately.

| Classification | Count |
|---|---:|
| Total template rows | 5 |
| Declared ACTIVE, matching SFace metadata, finite normalized 128-D vectors | 5 |
| Legacy 512-D | 0 |
| Invalid numeric vectors or incompatible dimensions | 0 |
| Exact duplicate pairs | 0 |
| Near-duplicate pairs, cosine > 0.999 (including exact) | 0 |
| Missing per-template model-file SHA-256 | 5 |
| Missing enrollment image count / quality summary | 5 / 5 |

**UNKNOWN:** historical model artifact linkage, enrollment-image provenance and
consent. Declared compatibility is not verified provenance. No source identities,
images, vectors or admin credentials are included in this report. P001–P005 in
the JSON are row labels only. No duplicate investigation is possible for the
unavailable Windows pair; no cause or common identity is inferred.

Full hash verification, before/after inspection and all test/runtime phases:

| Database | Before SHA-256 | After SHA-256 |
|---|---|---|
| Original cloud `outputs/embeddings.db` | `d98534fec1adc3b3655927e55f0fb6232686b76fef596c5f9cd367da268d8260` | `d98534fec1adc3b3655927e55f0fb6232686b76fef596c5f9cd367da268d8260` |
| Isolated snapshot | `e003bff39153904dea60228f2a64243220340cb38087efccf262837721c4b6e1` | `e003bff39153904dea60228f2a64243220340cb38087efccf262837721c4b6e1` |

No data, schema, status, identifier, image, model or threshold was changed.
No remediation was approved or applied, including on the snapshots.

## Implementation and files

Added `scripts/template_integrity.py`: AST-based config inspection without app
startup; read-only SQLite inspection; consistent private snapshot; vector and
metadata validation; exact/near duplicate detection; pseudonymous JSON report;
source/copy/model hashes. CLI requires an existing source and a new isolated
output folder, and refuses an output within the source database directory.

Added `tests/test_template_integrity.py`: synthetic compatibility, malformed
vectors, missing metadata, duplicates, near duplicates, backup integrity and
overwrite protection. Added `tests/test_g1_enrollment.py`: synthetic API/DB
integration checks with stubbed image/inference operations and temporary DBs.
No real sample image or participant record is used for these tests.

Existing application functions modified: **none**. API changes: **none**.
Added evidence files are listed in `ARTIFACT_SHA256.json`. Migration proposal:
`G1_MIGRATION_PROPOSAL.md`; no migration or rollback script was applied/tested.

## Commands and raw results

From `/workspace/AI-Biometric1`:

```bash
git status --short --branch
git rev-parse HEAD
git switch -c gate-G1-template-integrity
.venv/bin/python scripts/template_integrity.py --repo . --source outputs/embeddings.db --out /workspace/g1-template-integrity-20261025/snapshot
.venv/bin/python /workspace/g1-template-integrity-20261025/run_validation.py
.venv/bin/python scripts/template_integrity.py --repo . --source outputs/embeddings.db --out /workspace/g1-template-integrity-20261025/final_snapshot
git diff --check
```

The validation runner creates a source-identical disposable checkout and fresh
test DB, copies model artifacts, omits images, blocks original-checkout SQLite
access and file writes, and hashes all original output/model files around each
phase. Exact child commands and pytest arguments are in the evidence. Zero
blocked access attempts; every original output/model hash stayed unchanged.

| Run | Passed | Deselected/BLOCKED | Xfailed (known unmet requirements) | Warnings |
|---|---:|---:|---:|---:|
| Focused synthetic G1 | 21 | 0 | 2 | 3 |
| Isolated regression suite | 85 | 3 | 2 | 3 |

Raw outputs: `focused_full_output.txt`, `pytest_full_output.txt`,
`runtime_full_output.txt`. Xfails are strict, and are not passes. The three
existing tests opening `samples/face1.png` were explicitly deselected; they
remain BLOCKED. The older Windows 70-pass result is a different checkout/run.
Warnings concern Starlette/httpx and FastAPI startup-event deprecations.

All three validation child processes exited 0. The runner initially failed in
post-run metadata packaging because the installed OpenCV distribution was not
named `opencv-python`; package enumeration was corrected and metadata recovered
without rerunning successful tests. No test failure was hidden. A later change
to the inspector only generalized its scope text; the final CLI run verifies it.

## Enrollment findings

- **VERIFIED:** insufficient image count, low quality and insufficient valid
  embeddings reject without inserting partial records. Successful synthetic
  enrollment stores a normalized centroid; the same active user ID returns 409.
- **VERIFIED:** a legacy synthetic template is excluded by `/verify`, counted
  as incompatible, and labeled REQUIRES_REENROLLMENT by `/users`. UI source
  `frontend/index.html:344` displays the legacy/incompatible label; browser UI
  execution was not performed.
- **VERIFIED defect:** orthogonal synthetic embeddings within one enrollment
  are accepted. There is no inter-image consistency guard. Strict xfail records
  the missing rejection requirement. This proves a logic gap, not biometric rates.
- **VERIFIED defect:** identical synthetic embeddings enrolled under another
  ID are accepted without warning. Strict xfail records that missing requirement.
- **UNVERIFIED:** database-failure rollback and concurrent-enrollment behavior;
  no fault-injection/concurrency experiment was run. Passing rejection tests do
  not establish atomicity for every storage failure.

## Acceptance checklist

| Requirement | Status / evidence |
|---|---|
| Isolated consistent copy; original DB unchanged | VERIFIED |
| Vector shape, finite values, nonzero norm, normalization, metadata checked | VERIFIED |
| No active duplicate in inspected cloud DB | VERIFIED (0 pairs); Windows BLOCKED |
| No untraceable active templates | FAILED: 5 lack model hash linkage/provenance |
| Legacy excluded deterministically | VERIFIED with synthetic route fixture |
| Legacy API/UI label | VERIFIED API/source; browser execution UNVERIFIED |
| Image-count/quality rejection and same-ID handling | VERIFIED, synthetic |
| Mean-and-renormalize centroid | VERIFIED, normalized synthetic inputs |
| Mixed-identity enrollment rejection | FAILED: strict xfail |
| Cross-ID near-duplicate warning | FAILED for exact-duplicate case: strict xfail |
| Full safe regression | VERIFIED executed; 85 passed, 3 blocked, 2 known xfails |
| Migration and rollback tested on copy | BLOCKED: proposal only; no schema change approval |
| Windows findings reconciled on current local commit | BLOCKED: checkout unavailable |

## Impact, limitations and next action

Runtime/API performance impact: none from this standalone tool; audit cost not
benchmarked. Pairwise auditing is quadratic and intended for small G1 databases.
Security: no runtime security fix; the private snapshot contains sensitive data
and must stay outside Git. No accuracy, security strength or publication-ready
claim follows from these checks.

This checkout differs from the later Windows checkout; the counts are scoped,
not a contradiction to the reported Windows 12-row audit. Existing stale status
documents were preserved. No G2, commit, push, merge or PR was performed.

Next: review this report and migration/enrollment proposals, run the portable
inspector on the current Windows checkout using a new private output folder,
then approve a bounded continuation of G1. Do not declare G1 accepted yet.
The master plan's standing stop conditions include **"Schema change"** and
**"deleting or relabeling any template"**; these actions were left for review.
