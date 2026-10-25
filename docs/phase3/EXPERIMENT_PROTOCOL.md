# Phase 3 experiment protocol — proposed, not a frozen participant study

This defines the implemented tooling. Human dataset/protocol approval and
Phase 2 acceptance are not present in the cloud workspace. No actual study
split is frozen by this document.

## Systems and enrollment selection

The G4 master-plan definitions are retained:

| System | Acquisition and recognition | Enrollment | Identification decision |
|---|---|---|---|
| B0 | SSD face detection/crop, resize to 112×112, raw BGR SFace, no landmark alignment | Normalized multi-image centroid, selected n=3/5 | Similarity threshold only |
| B1 | Same SSD acquisition, YuNet five landmarks, similarity alignment, raw BGR SFace | First single enrollment image | Similarity threshold only |
| B2 | Aligned as B1 | Normalized multi-image centroid, selected n=3/5 | Similarity threshold only |
| B3 | Aligned as B1 plus existing quality gate | Existing minimum-valid-image rule, selected n=3/5 | Existing similarity, margin and confidence rules |

B0's enrollment count was unspecified in the master-plan abbreviation; here it
is explicitly multi-image, matching B2 counts to isolate alignment. This choice
must be part of study review. No external recognizer baseline is introduced.
All baselines require a decoded image with exactly one SSD-detected face.
Aligned variants additionally require exactly one YuNet detection. Thus face
acquisition is not identical between B0 and aligned variants; report this
alongside alignment comparisons. B3 alone enforces the complete quality result.

Select enrollment captures by sorted pseudonymous image ID, independently of
quality or similarity results. A requested five-image experiment fails enrollment
if five input captures are unavailable. B0/B1/B2 require every selected capture
to produce a valid vector. B3 retains the current configured minimum valid count
(three here), so a five-image input may yield a 3/4/5-image centroid. Always report
requested and actual valid counts; do not call every n5 template a five-vector
centroid. No identity-consistency safeguard is added by this study runner.

Vectors must be finite, correct-dimensional and unit-normalized within audit
tolerance. Normalize inputs then their arithmetic mean. A degenerate centroid
fails enrollment. Exact duplicate centroids cause both affected templates to be
excluded from this in-memory experiment and recorded for review; source data
and accounts are never relabeled/deleted. Near-duplicate historical-template
investigation remains separate G1 work.

## Dataset, split and review

Use a consented, labeled private manifest with pseudonymous P001/I001_01 IDs,
3–5 enrollment captures and at least 5 independent-session probes per enrolled
subject, and a separate nonenrolled group. Planned targets are not achieved
sample sizes. Use the original plan's pilot target and report actual coverage
honestly. Include enrolled and nonenrolled subjects in both partitions.

Freeze subject-disjoint development/test groups before any evaluation. Build a
separate gallery in each partition. Duplicate bytes across captures/roles are
rejected; nonidentical copies or mislabeled faces still require human review.

The private freeze-approval record must bind `manifest_sha256`,
`authorization_sha256`, `seed`, `development_fraction`, a `review_reference`
and `split_freeze_approved: true`. The actual researcher supplies this record;
the agent must not create it as a factual approval.

Before participant-image inference, the runner additionally requires a private
review JSON binding `manifest_sha256`, `split_sha256`, `protocol_sha256`, a
`review_reference`, `split_approved: true` and
`phase2_acceptance_confirmed: true`. The held-out stage also requires
`heldout_evaluation_approved: true`. These are human attestations, not digital
verification of ethics or signature validity.

## Operating policies

`experiment_protocol.json` explicitly records the current provisional quality,
margin and deterministic-confidence policies. They are not claimed calibrated
and do not modify production configuration. The quality function's existing
hardcoded rules are preserved; relevant source/model files are fingerprinted.
The selected 1:1 similarity operating point minimizes development |FAR−FRR|;
ties prefer lower FAR then larger threshold. Missing comparison classes leave
calibration undefined and block the test stage. No test score selects policy.

Development and test are separate commands. The held-out stage verifies the
complete development export and its frozen parameter file before decoding test
images. A receipt in the development export blocks accidental repeat held-out
runs to another output folder. This is a workflow guard, not tamper-proof
prevention of copied/edited files. Failed attempts retain the receipt; reruns
require human review rather than automatic deletion.

## Metrics and denominators

For every eligible probe, generate every valid gallery comparison. Bind each
unique comparison to manifest/split/protocol/model-code hashes, probe hash and
the template's selected enrollment set. Reject duplicate/incomplete matrices,
partition leaks, modified exports or provenance/configuration mismatches.

1:1 FAR/FRR are conditional on available scores: genuine = own-template pairs;
impostor = other-template pairs including nonenrolled comparisons. Publish the
pair counts alongside failure counts. Do not conceal FTA/FTE by reporting only
these conditional rates. ROC/DET points use score >= threshold. EER uses linear
interpolation between empirical error points and may not be an achievable
discrete operating point. TAR at FAR .1/.01 is undefined when the number of
impostor comparisons cannot resolve that step. Resolution is not precision.

1:N FPIR denominator is every nonenrolled probe attempt; FNIR denominator is
every enrolled probe attempt, including acquisition failure, missing templates,
wrong identity and rejection. Rank-1 over all enrolled attempts counts failed
acquisition/missing-gallery cases as failures. FTA is failed acquisitions over
all probes. FTE reports failed enrolled identities over attempted identities.
These error rates are not interchangeable with 1:1 rates.

B0/B1/B2 use threshold-only acceptance. B3 calls the existing decision engine.
Unavailable Top-2 yields null Top-2/margin; B3 may return UNKNOWN for an
insufficient gallery. Internal zero placeholders used by the existing pure
decision function are not exported as observed margins. Confidence is never
described as a calibrated probability.

Condition summaries retain failed attempts and state their own denominators.
Enrollment-size/baseline differences use paired probe-subject resampling.

## Uncertainty and reproducibility

Use >=1000 fixed-seed stratified subject bootstrap draws for a participant
study: enrolled probe subjects and unknown probe subjects are sampled within
their groups, carrying every probe and every comparison for that subject.
Paired systems share identical subject draws and attempted probe sets. Report
95% percentile intervals, valid-resample counts and undefined estimates.

These are conditional-on-fixed-gallery intervals. They do not capture gallery
selection, enrollment-session or population uncertainty; do not claim that they
do. Very small or singleton strata can yield degenerate intervals. Synthetic
tests with fewer draws test software only.

Outputs include score CSV, attempted-probe/template bundle, semantic checks,
frozen operating points, conditional curves, metrics and paired intervals,
package/model/source hashes and commit/platform metadata. Reanalysis uses the
verified raw export, not inference reruns. No raw embeddings or faces are
exported. Output paths are exclusive; invalid/incomplete runs are not silently
overwritten. Real data/output directories must remain outside Git.

## Still required before publication

Phase 2 acceptance; authentic ethics/consent and capture; reviewed actual
protocol/split; meaningful human sample size; actual-model participant runs;
blank/shuffled-label/determinism sanity controls for the complete study;
statistical review of the conditional-gallery bootstrap; plots and independent
reproduction. No plotting dependency is installed in this workspace; empirical
curve points are exported, but publication figures have not been generated.
