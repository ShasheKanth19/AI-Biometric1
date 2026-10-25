# Main Phase 3 preparation report

Status: **PARTIAL — tooling implemented; scientific evaluation not performed.**
Main Phase 2 controlled live-test acceptance remains unresolved. G1 safeguards
remain incomplete. Phase 3 preparation does not certify either prerequisite.

Branch: `phase-3-evaluation-preparation`. Base commit:
`2c71aa00ea493b2eab1f17d95b02f33ed34f1deb` (older cloud checkout). No Windows
checkout, participant dataset or consent records were available in this task.
All pre-existing G1 work and application source were preserved.

## Added work — VERIFIED

- `scripts/dataset_protocol.py`: structural manifest validation, duplicate-file
  and session checks, human-attestation field checks, exclusive seeded split
  creation, and frozen-split verification. No image semantics are validated.
- `scripts/verification_metrics.py`: isolated mathematical 1:1 score evaluation,
  development-only operating-threshold selection, empirical ROC/DET points,
  EER interpolation, explicit counts and rejection of cross-partition subjects.
- `tests/test_dataset_protocol.py`, `tests/test_verification_metrics.py`:
  synthetic nonimage files and invented scores only.
- `docs/phase3/README.md`, `manifest_header.csv`, this report and raw evidence.

No production application API, database, model, image or threshold changed.
The tools are standalone and add no dependencies. No real manifest, study split
or score result was created. Human attestation is checked as input, not proven
by software. Synthetic score outputs are software checks, not study findings.

## Validation — VERIFIED

```bash
.venv/bin/python /workspace/phase3-preparation-20261025/run_validation.py
git diff --check
```

The runner uses a disposable source copy and fresh DBs, excludes unresolved
sample-image tests, guards original SQLite access/file writes, and hashes the
original output/model files before and after each phase. The exact commands,
pytest arguments, package versions and source hashes accompany the raw logs.

| Run | Result |
|---|---|
| Focused new tests | 24 passed |
| Safe full regression | 117 passed, 3 deselected, 2 xfailed, 3 warnings |
| Synthetic-only CLI checks | Freeze, verify split and evaluate scores: all exit 0 |
| Original-write guard | Zero blocked attempts |
| Existing files/source outputs/models | Hashes unchanged |

The two strict xfails are existing missing G1 enrollment safeguards, not passes.
The three deselected sample-image tests remain BLOCKED. The warnings are
existing Starlette/httpx and FastAPI startup-event deprecations.

Original cloud DB SHA-256, identical before/after:

`d98534fec1adc3b3655927e55f0fb6232686b76fef596c5f9cd367da268d8260`

No startup or test opened this DB for writes. Test artifacts live outside the
repository under `/workspace/phase3-preparation-20261025`. Dataset fixtures
contain explicit nonimage bytes. No face images, credentials or real vectors
are in the Phase 3 hand-back.

## Readiness and limits

Implemented: tested dataset/split structural tools and 1:1 metric mathematics.
Not performed: participant collection, image-semantic/identity validation,
model-backed score generation, authorized dev calibration, final split review,
B0–B3 experiment execution, confidence intervals, open-set evaluation, plotting,
latency profiling or publication claims. No reported synthetic metric may be
used as measured system accuracy.

The score utility must be integrated with and checked against the frozen study
manifest/split before it can support an actual experiment. It does not yet
verify pair IDs, repeated comparisons or score/image provenance. It does not
enforce a single held-out test run across manually chosen output filenames.

Next: close Phase 2 live-validation gaps on the current Windows checkout and
obtain the authorized dataset/protocol. Then add the model-backed score runner,
pair/split binding, open-set metrics and subject-level uncertainty estimates.
Complete human review before freezing the actual study split. No automatic
commit, push, merge, deployment or gate acceptance occurred.
