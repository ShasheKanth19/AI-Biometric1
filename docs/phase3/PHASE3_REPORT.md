# Main Phase 3 implementation hand-back

**Outcome A: tooling implemented and tested, awaiting study prerequisites.**
Phase 3 is not complete. No actual participant study or approved study split
exists here. Whole-study sanity controls, plots and statistical review remain
explicit requirements before scientific acceptance.

## State and preservation

Branch `phase-3-evaluation-preparation`; base commit
`2c71aa00ea493b2eab1f17d95b02f33ed34f1deb`. This is the older cloud checkout,
not the newer Windows checkout. Existing G1 work was preserved. No commit,
push, merge, PR or Phase 4 work occurred.

Read the original eight-phase roadmap, master G0–G6 plan, G1/Phase 3 reports
and current code/configuration/tests. No AGENTS.md was found; the execution-state
file was absent here and was created with explicit cloud scope. Original phase
numbers remain 0–7. Phase 2 live acceptance remains unresolved; the two G1
enrollment defects are still strict xfails, not fixes implemented by this runner.

## IMPLEMENTED AND TESTED

- Extended `scripts/dataset_protocol.py`: pseudonymous image IDs and human split
  freeze approval bound to manifest/authorization hashes, seed and fraction.
- Extended `scripts/verification_metrics.py`: grouped empirical ROC/DET
  computation replaces quadratic repeated counting, preserving tested behavior.
- Added `scripts/run_experiments.py`: model-backed OpenCV/YuNet/SFace extraction,
  separate development/test galleries, B0–B3 variants, 3/5 input-size comparisons,
  capture/quality reasons, numeric/centroid checks and in-memory templates.
  No application startup or original SQLite connection is performed.
- Every comparison binds to manifest, split, protocol and model/source hashes,
  its probe hash and selected enrollment set. Duplicate/incomplete matrices,
  partition leaks and altered/incompatible exports fail validation.
- Thresholds are selected using development scores only. Frozen exports and
  parameters are checked before test inference. A receipt prevents accidental
  repeated held-out runs from one development export, but is not tamper-proof
  against manual file copying/editing.
- Raw export verification checks policy/decisions and can regenerate analysis
  without inference. No raw embeddings or faces are exported.
- Added `scripts/study_metrics.py`: conditional 1:1 FAR/FRR/TAR/EER and curve
  points; separately defined all-attempt rank-1/FPIR/FNIR, FTA and FTE counts;
  condition summaries; paired differences and subject-level bootstrap intervals.
- Fixed-seed percentile bootstrap resamples enrolled/unknown probe subjects
  within strata, carrying all their probes/comparisons together. Paired systems
  use the same draws. These estimates are conditional on a fixed gallery, not
  estimates of gallery/enrollment/population uncertainty. Undefined metrics
  and valid-resample counts remain explicit.
- Added synthetic tests, protocol/configuration, dataset-card template and usage
  instructions. No dependency, production threshold, image, model, source DB
  schema or existing application code changed.

Baseline details requiring study review: the abbreviated B0 definition did not
specify enrollment; this protocol explicitly uses centroid enrollment at matching
B2 counts. B3 retains the current minimum-valid-image rule, so record both
requested and actual valid image counts. Quality/margin/confidence rules remain
explicitly provisional. See EXPERIMENT_PROTOCOL.md for precise denominators.

## Commands, tests and evidence

```bash
.venv/bin/python /workspace/phase3-study-20261025/run_validation.py
.venv/bin/python /workspace/phase3-study-20261025/final_validation/run_validation.py
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /workspace/phase3-study-20261025/integration_checks.py
git diff --check
```

| Check | Observed result |
|---|---|
| First focused run | 44 passed; later additions included in final suite |
| Final isolated safe regression | 139 passed, 3 deselected, 2 xfailed, 3 warnings |
| Synthetic lifecycle | Seven variants; development/test stages; 1000 bootstrap draws |
| Raw-export regeneration | Analysis exactly reproduced |
| Real-model smoke | One documented fictional portrait, three acquisition modes, finite repeat-exact 128-D outputs |
| Blank smoke | Rejected: FACE_COUNT_NOT_ONE |
| Original-access/write guard | Zero blocked attempts |
| Original output/model files | Hashes unchanged around every validation phase |

Raw logs, commands, versions, source/model hashes and integration checks are in
`study_evidence/`. The 3 deselected tests remain BLOCKED because they open
`samples/face1.png`; the 2 strict xfails are mixed-identity rejection and
cross-ID duplicate warning. They are not passes. Test warnings are existing
Starlette/httpx and FastAPI startup deprecations. The model smoke additionally
emitted ONNX initializer optimization warnings; weights were not rewritten.

Original cloud database full SHA-256 before and after:

`d98534fec1adc3b3655927e55f0fb6232686b76fef596c5f9cd367da268d8260`

The fictional input portrait was also hash-verified unchanged. No unresolved
historical record or samples/face1.png image was evaluated.

## EXPERIMENT EXECUTED / REPORTED

**No participant experiment.** The lifecycle uses NONIMAGE fixtures and stub
vectors to check software. A separate real-model smoke uses an explicitly
AI-generated fictional demo portrait, not study participants. No FAR/EER,
recognition accuracy or security claim follows. Synthetic lifecycle metric
values are excluded from the shareable hand-back.

**REPORTED:** newer Windows G0 reconciliation and /verify fix were described
in chat but are not present/independently verified here. Cloud results do not
replace the Windows 12-row audit or its prior test results.

## BLOCKED / remaining acceptance

| Requirement | Status |
|---|---|
| Dataset/split/provenance safeguards and staged runner | IMPLEMENTED AND TESTED with synthetic fixtures |
| Model-backed normal acquisition and blank rejection | IMPLEMENTED AND TESTED on documented fictional input |
| Conditional metrics/failure accounting/paired bootstrap | IMPLEMENTED AND TESTED; fixed-gallery limits |
| Current Windows/Phase 2 live acceptance | BLOCKED: unavailable here; G1 defects still present |
| Ethics/consent, captures and completed dataset card | BLOCKED: not supplied |
| Actual split/protocol approval and dev calibration | BLOCKED: prerequisites absent |
| Participant B0–B3/test experiments | NOT EXECUTED |
| Complete-study shuffled-label/sanity controls | NOT EXECUTED; required before scientific sign-off |
| Publication figures | NOT IMPLEMENTED; curve points exported, plotting library absent |
| Variable-gallery/population uncertainty | NOT IMPLEMENTED; conditional fixed-gallery estimates only |
| Independent reproduction/scientific claims | BLOCKED until actual experiments and review |

No human approval or consent was fabricated. Human-image inference and actual
split freeze require bound review records supplied by the researcher.

## Remaining decisions and next action

Reconcile these files with the current Windows checkout and close Phase 2/G1
gaps. Human: establish ethics/consent, collect the pilot and unknown group, fill
the private manifest/card, and review the baseline choices and fixed-gallery
statistical method. Then run the structural validator, review/freeze the actual
split, run development, review its parameters, and approve one held-out run.
Add complete-study controls and figures before final acceptance. README.md has
the commands. There is no authorized real dataset for a participant run now.
Do not mark Phase 3 complete or begin Phase 4.
