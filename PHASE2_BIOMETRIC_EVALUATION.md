# Phase 2 — Automated Biometric Evaluation

**Evidence label: HISTORICAL RESULTS REPORTED; not reproduced by Windows G0.** This earlier report contains synthetic quality/API scores and a claimed 72/72 test run, but the run's raw output/metadata and reproducible manifest were not retained for G0. Do not cite these values as verified research accuracy. The 72/72 test claim is **REPORTED**, not VERIFIED. Current G0 test evidence is separate: **72 collected, 69 passed, 0 failed, 0 skipped, 3 deselected/not run (BLOCKED)** because those tests use `samples/face1.png` with unresolved provenance/consent. The three deselected tests are not ordinary skips. Do not run them or use the original records/sample image in experiments. The historical HTTP evaluation used a temporary SQLite database and synthetic images; it did not modify the real database or thresholds.

## 1. Dataset inspection

Initially the repository had 20 intended files (three `enroll_*.png` plus one `verify.png` in each of five labeled folders) and P04's extra `ver1.png`, for 21 files. Four additional reference-guided synthetic candidates were added as `verify2.png` for P01, P02, P03, and P05, bringing the folder to **25 files and exactly five per label**. The P04 `ver1.png` was retained unchanged; it fails the current blur gate. P01/P03 generated `verify2.png` candidates also fail blur, while P02/P05 pass. Thus the requested file count is complete but only P02 and P05 currently have two usable held-out probes. P01, P03, and P04 have one usable held-out probe apiece. The separate `validation_dataset/phase2_synthetic/` cohort was evaluated only as an unenrolled cohort, not merged into these five identities.

All 25 files decode; no SHA-256 duplicates were found. Original images are approximately 280 × 280 (some are 280/281 due to source dimensions); generated additions are 1254–1268 × 1241–1254. Visual inspection found consistent fictional faces in each label, including the reference-guided additions. Resolution varies and is accepted by the pipeline. This does not rule out near-duplicate/session leakage: the original images share portrait framing, and generated additions were conditioned on enrollment reference portraits. There is no independent capture-session provenance. The README cautions that AI-generated results do not establish real-world accuracy, liveness, or impersonation resistance.

## 2. Pipeline and unchanged settings

The evaluated implementation is the current YuNet five-point landmark detector → similarity-transform alignment to a 112 × 112 canonical face → SFace ONNX embedding → L2 normalization → cosine similarity and current decision engine. Pipeline version: `sface_5pt_aligned_raw_bgr_v1`; embedding dimension: 128. Current thresholds were not changed: match similarity 0.60, margin 0.10, minimum blur 100, brightness 40–220, minimum face area 5%, SSD confidence 0.50, and YuNet landmark confidence 0.60.

Quality metrics below are from the existing `scripts/quality_assessment.py` gate, using its SSD confidence and face crop. Landmark confidence is included where the quality gate passed and YuNet was run. For the blurry P04 extra, landmark processing was correctly not reached after the quality failure.

| Identity / file | Size | Blur | Brightness | Faces | Face area % | SSD conf. | YuNet conf. | Quality | Result / reason |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| P01 `enroll_1.png` | 280×280 | 220.85 | 110.38 | 1 | 33.08 | 1.0000 | 0.9467 | 86 | PASS |
| P01 `enroll_2.png` | 280×280 | 225.74 | 109.15 | 1 | 31.92 | 1.0000 | 0.9459 | 87 | PASS |
| P01 `enroll_3.png` | 280×280 | 279.37 | 105.89 | 1 | 33.68 | 0.9999 | 0.9359 | 96 | PASS |
| P01 `verify.png` | 280×280 | 256.29 | 107.24 | 1 | 31.86 | 1.0000 | 0.9454 | 92 | PASS |
| P02 `enroll_1.png` | 280×280 | 359.32 | 103.82 | 1 | 38.68 | 0.9999 | 0.9440 | 100 | PASS |
| P02 `enroll_2.png` | 280×280 | 333.27 | 102.62 | 1 | 37.34 | 0.9999 | 0.9434 | 100 | PASS |
| P02 `enroll_3.png` | 280×280 | 346.27 | 104.19 | 1 | 39.13 | 0.9999 | 0.9391 | 100 | PASS |
| P02 `verify.png` | 280×280 | 355.12 | 102.17 | 1 | 37.23 | 0.9999 | 0.9434 | 100 | PASS |
| P03 `enroll_1.png` | 280×280 | 266.93 | 108.92 | 1 | 29.64 | 1.0000 | 0.9575 | 94 | PASS |
| P03 `enroll_2.png` | 280×280 | 259.53 | 109.25 | 1 | 28.79 | 1.0000 | 0.9569 | 93 | PASS |
| P03 `enroll_3.png` | 280×280 | 232.39 | 109.27 | 1 | 31.49 | 1.0000 | 0.9471 | 88 | PASS |
| P03 `verify.png` | 280×280 | 273.01 | 108.53 | 1 | 28.90 | 1.0000 | 0.9554 | 95 | PASS |
| P04 `enroll_1.png` | 280×280 | 236.64 | 136.26 | 1 | 31.16 | 1.0000 | 0.9495 | 89 | PASS |
| P04 `enroll_2.png` | 280×280 | 250.93 | 137.11 | 1 | 30.70 | 1.0000 | 0.9491 | 91 | PASS |
| P04 `enroll_3.png` | 280×280 | 240.23 | 138.20 | 1 | 31.38 | 0.9999 | 0.9397 | 90 | PASS |
| P04 `verify.png` | 280×280 | 242.46 | 136.06 | 1 | 30.30 | 1.0000 | 0.9510 | 90 | PASS |
| P04 `ver1.png` | 280×280 | **9.87** | 113.66 | 1 | 30.25 | 1.0000 | — | 0 | **FAIL — Image too blurry (score 9.9)** |
| P05 `enroll_1.png` | 280×280 | 259.72 | 88.72 | 1 | 27.44 | 0.9998 | 0.9516 | 93 | PASS |
| P05 `enroll_2.png` | 280×280 | 263.68 | 87.45 | 1 | 26.63 | 0.9997 | 0.9478 | 93 | PASS |
| P05 `enroll_3.png` | 280×280 | 244.92 | 88.54 | 1 | 27.59 | 1.0000 | 0.9474 | 90 | PASS |
| P05 `verify.png` | 280×280 | 274.24 | 87.40 | 1 | 27.32 | 0.9996 | 0.9479 | 95 | PASS |
| P01 `verify2.png` | 1268×1241 | **88.08** | 136.29 | 1 | 24.59 | 1.0000 | — | 0 | **FAIL — Image too blurry (score 88.1)** |
| P02 `verify2.png` | 1254×1254 | 252.77 | 100.02 | 1 | 30.43 | 0.9974 | 0.8078 | 92 | PASS |
| P03 `verify2.png` | 1261×1247 | **45.73** | 143.00 | 1 | 23.32 | 1.0000 | — | 0 | **FAIL — Image too blurry (score 45.7)** |
| P05 `verify2.png` | 1254×1254 | 125.77 | 87.20 | 1 | 24.67 | 0.9994 | 0.8436 | 70 | PASS |

**Quality outcome:** 22/25 files pass. The rejected files are P01 `verify2.png` (88.08), P03 `verify2.png` (45.73), and P04 `ver1.png` (9.87), each below the unchanged 100 blur threshold. All 15 enrollment images passed individually. All five enrollment calls returned HTTP 200 and created one template each from three passing images.

## 3. Historical verification measurements (REPORTED; not reproduced by G0)

Each original and generated usable verification image was submitted to the actual Uvicorn HTTP `/verify` endpoint after all five identities were enrolled over HTTP into a temporary isolated SQLite database. The API returned its normal response schema and current decision outputs. The temporary database was separately inspected: all five rows were ACTIVE, 128-D, finite, unit-normalized (norm 0.99999998–1.00000005), and tagged `opencv_sface_2021dec` / `sface_5pt_aligned_raw_bgr_v1`.

| Expected | Top-1 | Top-1 sim. | Top-2 | Top-2 sim. | Margin | Confidence | Quality | Decision / reason | Correct |
|---|---|---:|---|---:|---:|---:|---:|---|---|
| P01 | P01 | 0.8510 | P05 | 0.4056 | 0.4454 | 0.9095 | 92 | MATCH / MATCH_HIGH_CONFIDENCE | Yes |
| P02 | P02 | 0.8914 | P05 | 0.3920 | 0.4994 | 0.9457 | 100 | MATCH / MATCH_HIGH_CONFIDENCE | Yes |
| P03 | P03 | 0.8971 | P05 | 0.3144 | 0.5827 | 0.9385 | 95 | MATCH / MATCH_HIGH_CONFIDENCE | Yes |
| P04 | P04 | 0.8535 | P05 | 0.4641 | 0.3894 | 0.9067 | 90 | MATCH / MATCH_HIGH_CONFIDENCE | Yes |
| P05 | P05 | 0.8657 | P04 | 0.3985 | 0.4672 | 0.9229 | 95 | MATCH / MATCH_HIGH_CONFIDENCE | Yes |
| P02 `verify2.png` | P02 | 0.7112 | P05 | 0.3191 | 0.3921 | 0.8396 | 92 | MATCH / MATCH_HIGH_CONFIDENCE | Yes |
| P05 `verify2.png` | P05 | 0.7943 | P04 | 0.4268 | 0.3675 | 0.8372 | 70 | MATCH / MATCH_HIGH_CONFIDENCE | Yes |

Across seven valid held-out probes, API verification acceptance and correct identification are both 7/7 (100%). Three additional held-out files are preflight-rejected for blur (P01 `verify2.png`, P03 `verify2.png`, P04 `ver1.png`) and do not receive similarity decisions. Across ten held-out attempts total, 7 are scored and correctly identified, 3 are quality-rejected; none is counted as a score-based false rejection.

### Similarity distributions and threshold observations

- Genuine: seven held-out-to-expected-centroid similarities: **0.8510, 0.8914, 0.8971, 0.8535, 0.8657, 0.7112, 0.7943** (range 0.7112–0.8971; mean 0.8377).
- Impostor: 28 comparisons for the seven quality-passed probes against four nonmatching templates each. No impostor comparison reached the unchanged 0.60 match threshold. The recorded original five-query range was **0.1360–0.4641**; the two added probes had Top-2 scores 0.3191 and 0.4268 (lower-ranked impostor scores were not separately retained, so a full 28-score range/mean is not claimed).
- Pairwise template-centroid impostor similarities (10 distinct identity pairs): **0.2923, 0.2799, 0.3479, 0.4356, 0.2144, 0.3709, 0.3981, 0.1261, 0.3373, 0.5183**. These are descriptive only; a centroid-to-centroid score is not an independent probe trial.
- At the current 0.60 threshold, observed probe/template FAR is **0/28 = 0%** and observed score-based FRR is **0/7 = 0%**. These tiny synthetic-sample rates are not reliable estimates of operational FAR/FRR. Three image-gate rejections are reported separately and are not included as similarity-score errors.
- Unenrolled cohort: four of five `person_[A-E]_base.png` probes passed quality; all four returned NO_MATCH against the five demo templates. Their top-1 scores were A 0.4233, B 0.5353, C 0.1757, and E 0.3364. D was preflight-rejected for blur 92.8 (<100) and was not scored. There are no known enrolled identities mislabeled as unknown in this cohort; it is a separate synthetic cohort.
- EER/ROC are **not reported**. Seven genuine probes and 28 dependent synthetic impostor comparisons are far too small and correlated to support a meaningful curve or operating-point estimate.

### Historical latency observations (REPORTED; not reproduced by G0)

Actual API-reported `/verify` latency for seven valid genuine probes was **min 52.66 ms, median 70.68 ms, max 657.02 ms**. The two generated 1254 × 1254 passing probes took 582.13 and 657.02 ms, while the five original ~280 × 280 probes took 52.66–71.84 ms. This is consistent with larger input resolution increasing processing cost, but seven probes are not a performance benchmark. Four valid unenrolled probes took 200.06–378.09 ms; the fifth was quality-rejected before inference.

## 4. Automated tests and application validation

**REPORTED (historical, not reproduced in G0):** a prior full-suite run was recorded as 72 collected, 72 passed, 0 failed, 0 skipped (one `PytestAssertRewriteWarning`; 4.21 seconds). Its raw output and run metadata are not retained here. The Windows G0 run is a different result: 72 collected, 69 passed, and 3 deselected/not run due to unresolved sample provenance. Those blocked tests are not counted as skips or passes. Earlier explanations of TestClient startup/socketpair behavior also remain historical reports unless separately supported by preserved output; they are not needed to interpret the G0 result.

The real-user database was not used. Actual Uvicorn was started on a temporary localhost port with SQLite redirected to an isolated temp file and a `NullHandler` preventing auth.log writes. All five `/enroll` requests returned HTTP 200 with `images_received=3`, `images_used=3`, `template_generated=true`, model `opencv_sface_2021dec`, dimension 128 and pipeline `sface_5pt_aligned_raw_bgr_v1`. The five saved template rows were separately checked for dimension, finite values, unit norm, and ACTIVE compatibility metadata. `/verify` returned HTTP 200 with full response-contract fields for every passing probe; all seven scored genuine probes matched the expected identity. The three blurry probes returned HTTP 400 with `quality_status=FAIL` and a blur reason. Four valid separate-cohort unenrolled images returned HTTP 200 / `NO_MATCH_BELOW_SIMILARITY_THRESHOLD`; one blurry unknown image returned HTTP 400 before embedding. Test coverage also verified invalid image counts, duplicate enrollment, corrupt upload, no detected face, multiple detected faces, empty DB, Top-2/margin edge behavior, and legacy-template database handling.

`run_project.bat` was inspected but not launched because it installs/upgrades dependencies, downloads models, creates test images, and points the server at the configured active database. The separate isolated Uvicorn process provided live HTTP validation without those side effects.

## 5. Outcome and remaining Phase 2 requirements

**Historical results REPORTED:** the prior report recorded 25 readable synthetic images, five isolated HTTP enrollments, seven quality-passing synthetic probes matching, four separate-cohort synthetic probes rejected as unknown, and latency observations. These were not reproduced in G0 and are not real-subject results. **Current G0 test result VERIFIED separately:** 69 passed; three tests deselected/not run and BLOCKED pending consent/provenance; zero failed and zero skipped.

**Not verified / remaining:**

1. Obtain high-quality, independent held-out views for P01, P03, and P04; the added P01/P03 views and existing P04 `ver1.png` fail the blur gate. Keep thresholds unchanged.
2. Treat the generated additions as synthetic reference-conditioned probes, not independent capture sessions. For credible biometric evaluation, replace/augment with independently captured (or carefully designed, non-reference-conditioned) synthetic identities and session-separated probes.
3. Expand the study with many more identities/probes and a separate development cohort for threshold calibration. Only then consider statistically meaningful FAR/FRR, ROC/EER, and robustness claims.

**Conclusion:** historical notes report a 25-file synthetic set and isolated HTTP enrollment/verification, but G0 did not reproduce those measurements. G0 independently verified the current pipeline on a synthetic input and ran 69 authorized tests successfully; three tests remain deselected/not run (BLOCKED) because they would open a sample with unresolved provenance/consent. The earlier 72/72 claim remains REPORTED. No production, scientific, or publication-level accuracy is established.
