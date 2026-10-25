# Main Phase 3 — Scientific evaluation preparation

Status: **PARTIAL, preparation only.** Main Phase 2 live-test acceptance is
still open. No participants were collected, no consent was supplied, and no
biometric accuracy experiment was run. Main phases are numbered 0–7; G0–G6
are supporting execution gates and do not replace those phase numbers.

The expanded model-backed runner is now implemented and tested. See
[PHASE3_REPORT.md](PHASE3_REPORT.md) for current evidence and
[EXPERIMENT_PROTOCOL.md](EXPERIMENT_PROTOCOL.md) for baseline/metric definitions.
The standalone utility descriptions below remain useful; their limitations
do not imply the expanded runner lacks those implemented features.

## Staged runner

Human-data runs require genuine approval/consent records and bound review files
as described in the protocol. The provided protocol JSON records provisional
parameters and does not approve or freeze a participant experiment.

```bash
python -m scripts.run_experiments --stage development --root datasets/pilot --manifest datasets/pilot/manifest.csv --authorization datasets/pilot/authorization.json --split datasets/pilot/split.json --protocol docs/phase3/experiment_protocol.json --review datasets/pilot/review.json --out outputs/study/development
python -m scripts.run_experiments --stage test --root datasets/pilot --manifest datasets/pilot/manifest.csv --authorization datasets/pilot/authorization.json --split datasets/pilot/split.json --protocol docs/phase3/experiment_protocol.json --review datasets/pilot/review.json --development-run outputs/study/development --out outputs/study/test
python -m scripts.run_experiments --stage test --root datasets/pilot --manifest datasets/pilot/manifest.csv --authorization datasets/pilot/authorization.json --split datasets/pilot/split.json --protocol docs/phase3/experiment_protocol.json --development-run outputs/study/development --out outputs/study/test --verify-export --regenerate-analysis outputs/study/recomputed_analysis.json
```

These are documented commands, not actual participant runs. Export verification
and analysis regeneration do not rerun inference or consume a new held-out run.
Keep data and outputs private. Never remove the held-out receipt to tune against
the test set.

## Tools implemented

`scripts/dataset_protocol.py` validates a CSV manifest against files inside a
specified private dataset root. It checks required fields, pseudonymous subject
IDs, dates, file hashes, unique IDs/paths/content, enrollment image counts,
probe counts, enrolled versus nonenrolled subjects, and enrollment/probe
session separation. The default protocol is 3–5 enrollment images and at
least 5 probes per subject. It does not decode images or confirm face count,
image quality, identity labels or actual capture dates.

For human-participant data, it requires a separate human attestation covering
all included pseudonymous subjects. The tool checks fields and coverage; it
cannot authenticate ethics approval or signed consent. Those require human
review. Synthetic fixtures are explicitly labeled and do not establish
research readiness. Authorization material and the dataset stay outside Git.

Subject-disjoint splitting uses a recorded seed and separately partitions
enrolled and nonenrolled subjects into development and test groups. Each group
must appear in both partitions, requiring at least two subjects of each type.
That is a structural minimum, not an adequate scientific sample-size claim.
Enrollment templates/galleries must subsequently be built separately within
each partition. Hashes bind the split to the manifest and authorization file.
Existing split files cannot be overwritten by the CLI. Keep the split hash in
the experiment record; physical files are not immutable against manual edits.

`scripts/verification_metrics.py` is a standalone mathematical utility for
1:1 cosine-score comparisons. It rejects nonfinite/out-of-range scores and
subject leakage between development/test CSV partitions. It chooses a threshold
only from development scores, reports test results at that fixed threshold,
and exports empirical ROC/DET points and linearly interpolated descriptive EER.
Acceptance is score >= threshold; all FAR/FRR numerators and denominators are
included. EER interpolation does not imply that the same discrete operating
point exists. The smallest empirical FAR step is not a confidence interval.

The score utility is not a complete experiment runner: it does not bind score
rows to the frozen dataset split, verify pair uniqueness/image provenance, run
models, compute subject-bootstrap intervals, measure FTA/FTE or latency, plot
curves, or calculate 1:N rank-1/FPIR/FNIR. Use `run_experiments.py` for the
now-tested split/model/pair binding, failure accounting, open-set metrics and
conditional subject bootstrap. Publication plots remain outstanding.
No selected threshold is applied to application configuration.

## Private dataset schema

Use the header in `manifest_header.csv` and store populated manifests under
the ignored `datasets/` directory or an access-controlled external location.
Every path is relative to the dataset root; traversal and outside-root symlinks
are rejected. Identical files cannot appear twice, including across roles.
Hash equality cannot detect different files depicting the same capture.

Roles are `enroll`, `probe_genuine` and `nonenrolled`. IDs use P001-style
pseudonyms. Enrollment uses one session per person; genuine probes must use
different sessions. Real identity and consent mappings must be stored privately.
Session labels alone cannot prove independent physical capture.

For human data, the private authorization JSON must contain:

```json
{
  "data_kind": "human_participants",
  "human_review_confirmed": false,
  "approved_for_research": false,
  "ethics_reference": "",
  "consent_record_reference": "",
  "consented_subjects": []
}
```

This incomplete template deliberately fails validation. A human must supply
truthful references/coverage and confirm approval. For synthetic fixture-only
testing the record is `{"data_kind":"synthetic_fixture"}`; never label real
people as synthetic. References are not reproduced in tool summaries.

## Commands

From the repository root, with the project virtual environment activated:

```bash
python -m scripts.dataset_protocol --root datasets/pilot --manifest datasets/pilot/manifest.csv --authorization datasets/pilot/authorization.json
python -m scripts.dataset_protocol --root datasets/pilot --manifest datasets/pilot/manifest.csv --authorization datasets/pilot/authorization.json --freeze datasets/pilot/split.json --seed 0 --freeze-review datasets/pilot/freeze_review.json
python -m scripts.dataset_protocol --root datasets/pilot --manifest datasets/pilot/manifest.csv --authorization datasets/pilot/authorization.json --verify-split datasets/pilot/split.json
```

Do not freeze the actual study split until the collection protocol and human
prerequisites are reviewed. Do not change the split or optimize against test
results after freezing it.

Score CSV columns: `probe_subject_id,reference_subject_id,partition,similarity`.
Partitions are `development` or `test`. Genuine/impostor labels are derived
from equality of the supplied subject IDs, not independently established.
Use one file per system/protocol; do not mix systems or dataset versions.

```bash
python -m scripts.verification_metrics --scores outputs/study/scores_B1.csv --out outputs/study/metrics_B1.json
```

This command is documentation, not an executed study. The output is created
exclusively. Before publishing any result, verify score generation, frozen-split
membership, pair exclusions, identity labels and comparison denominators.

## Readiness checklist

- Implemented and synthetic-tested: structural manifest checks; duplicate-file
  rejection; session rules; seeded subject split; frozen-file verification;
  development-only threshold selection; empirical verification metrics.
- Pending: Phase 2 controlled multi-person validation on the current checkout.
- Pending: ethics/consent review, authorized capture, devices/conditions and
  collection logs, and a completed dataset card with achieved counts.
- Pending: image/face/quality semantic validation and identity-label review.
- Pending: review and freeze of actual study protocol/split.
- Implemented and synthetic-tested: model-backed runner, manifest/model/pair
  binding, B0–B3 variants, open-set metrics and fixed-gallery subject intervals.
- Pending: actual authorized experiments, full study sanity controls, final
  plotting, statistical review and performance benchmarking.

The current environment is the older cloud checkout based on 2c71aa0. It does
not certify the newer Windows checkout. Prior G1 artifacts are preserved, and
its two missing enrollment safeguards remain recorded as strict xfails.
