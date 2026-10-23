# MASTER EXECUTION PLAN — G0 → G6
**Project:** AI-Enabled Biometric Image Processing for Secure Authentication
**Audience:** the engineering agent with direct access to the repository, environment, models and database.
**Purpose:** produce verified evidence, measured results and a complete data package from which a paper can be written without invented content.

---

## PART A — STANDING RULES (apply to every gate)

1. **One gate at a time.** Finish a gate, produce its report, then STOP and wait for human approval before the next gate.
2. **Inspect before modifying.** Read-only first. Any change to code, schema or data requires the stated approval point.
3. **Production data is untouchable.** Never delete, overwrite, migrate or recreate `outputs/embeddings.db`. All experiments run on copies or temp DBs. Hash the production DB before and after every test or experiment run.
4. **Evidence labels** on every finding: `VERIFIED` (you reproduced it, command + output shown), `REPORTED` (a document/previous audit says so), `UNVERIFIED`, `BLOCKED` (state what is missing).
5. **Status words:** `IMPLEMENTED`, `PARTIAL`, `NOT IMPLEMENTED`, `BROKEN`. A function existing is not completion. A feature is `VERIFIED` only if it is integrated in the real execution path, runs, is tested for normal and failure cases, and regression tests pass.
6. **No fabricated numbers.** No invented accuracy, FAR/FRR/EER, confidence, performance gain or completion percentage. Report only measured values, with counts (n subjects, n images, n pairs).
7. **No premature tuning.** Thresholds are chosen on development data only, frozen, then applied once to test data.
8. **Preserve the stack** (SFace/YuNet or whatever G0 confirms, ONNX Runtime/OpenCV, FastAPI, SQLite) unless a demonstrated technical reason is documented and approved.
9. **Regression rule.** If a change breaks something: stop feature work, restore, rerun full tests, continue only when stable.
10. **Privacy.** No face images, embeddings, credentials or real names in reports. Use pseudonymous IDs (P001…).
11. **Git.** Inspect status/history first. Incremental commits on a branch named `gate-Gx-…`. No `reset --hard`, no force-push, no history rewrites.
12. **Reproducibility.** Every result must be regenerable by a documented command, with fixed seeds, recorded package versions, model hashes and commit hash.

### Stop-and-ask conditions (always)
Schema change · deleting or relabeling any template · changing a threshold in production config · adding a dependency · anything touching participant data · any result that contradicts a previous documented claim · a test that modifies production data.

### Human-only tasks (the agent cannot do these)
Ethics/consent approval and signed consent forms · recruiting participants · physical capture sessions · physical presentation-attack artefacts · choosing the target conference and confirming its Scopus indexing · final authorship and integrity declarations.

### Per-gate report template (use for every gate)
```
Objective | Implementation performed | Files modified | Files added | Functions added/modified |
Database changes | API changes | Commands run (verbatim) | Tests performed | Results (raw) |
Performance impact | Security impact | Contradictions found | Known limitations | Remaining work |
Gate acceptance checklist (each item VERIFIED/FAILED) | Next recommended action
```

---

## GATE G0 — Evidence-based repository audit (READ-ONLY)

**Goal:** establish the true current state. Deliverables: `G0_EVIDENCE.md`, `pytest_full_output.txt`, `PROJECT_STATUS.md` rewrite proposal.

**Procedure**
1. Run `g0_audit.py` with the project venv Python from the repo root (use `--skip-tests` first, read the DB-isolation indicators, then run the full audit). Keep the evidence folder.
2. Git: branch, HEAD, last 15 commits, working-tree status, remote, stash; list tracked files that are sensitive (db, weights, images, env). Check `.gitignore` covers `outputs/`, `.venv`, datasets, weights, images, `.env`.
3. Confirm the **recognition pipeline of record** by reading code and running it:
   - Detector (file:line), model files and SHA-256, ONNX input/output tensor names/shapes/dtypes.
   - Alignment method (5-point similarity transform?) and output size; save one aligned crop for visual inspection (do not commit it).
   - Preprocessing: channel order, scaling/normalization, whether the model expects raw 0–255; confirm no double normalization.
   - Embedding dimension, L2 normalization, similarity function.
   - Determinism check: same image twice → identical embedding; document tolerance.
   - Identify any remaining ArcFace/letterbox/SSD code paths and whether they are reachable.
4. Run the full test suite on the real environment. Record the pass/fail/skip/xfail counts, and compare to the reported 66. Confirm production DB hash unchanged and tests use an isolated DB.
5. Database (read-only, `mode=ro`): schema, table counts, per-user embedding dimension, norm, finite check, pipeline-version/model-hash fields (if present), fingerprint, exact-duplicate and near-duplicate (cos > 0.999) detection, legacy (512-D) vs active (128-D) classification. Verify how `/verify` and `/enroll` treat legacy and duplicate records in code.
6. Security reading (no changes): password hashing algorithm, salt, iterations; authentication/authorization on every route (`/enroll`, `/verify`, `/users`, delete, admin routes); CORS; rate limiting; logging of auth attempts; file-upload limits; error leakage.
7. Frontend↔API contract: multipart field names, response schema, UNKNOWN handling in UI.
8. Documentation scan: list every statement in README/STATUS/WALKTHROUGH/PHASE1_README/docs that contradicts runtime facts. Known suspects: ArcFace/512-D described as current; WALKTHROUGH score ranges presented as results; "no automated tests"; "salted SHA-256"; percentage claims.
9. Quality-gate observation only: run quality assessment on a few consented sample images and record raw metric values (blur variance, brightness, face-size %) and whether the metric is computed on the whole frame or the face ROI. Do not change thresholds.

**Acceptance criteria:** every reported audit finding re-graded VERIFIED/UNVERIFIED/BLOCKED; test count reproduced or discrepancy explained; DB unchanged; all doc contradictions listed with file:line; `PROJECT_STATUS.md` proposal contains no unmeasured percentages.
**STOP** → human approves the PROJECT_STATUS rewrite and doc corrections. Then apply doc-only edits on a branch.

---

## GATE G1 — Template integrity and enrollment correctness

**Goal:** no duplicate, incompatible or untraceable active templates; enrollment reliable and tested.

**Procedure**
1. Work on a **copy** of the DB for all trials. Production DB changes only after written approval, with a verified backup (file hash + restore test).
2. Duplicate investigation: for each identical or near-identical pair, determine provenance (source images, enrollment logs, consent). Do not assume cause. Report; do not delete.
3. Legacy templates: confirm they are excluded from matching and are clearly labeled in API/UI. Propose (don't apply) a schema addition such as `pipeline_version`, `model_sha256`, `embedding_dim`, `n_enroll_images`, `quality_summary`, `created_at`, `status` (`active|legacy|quarantined`). Provide the migration script and rollback script, test on the copy.
4. Enrollment robustness tests (automated): reject <min images, reject mixed identities (inter-image similarity check within one enrollment), reject low quality, atomic insert (no partial records), duplicate-user-ID behavior, near-duplicate-of-existing-user warning (enrolling the same face under a second ID).
5. Centroid construction: define precisely (mean of L2-normalized embeddings, then re-normalized) and test.
6. Regression: full suite, then DB hash comparison.

**Acceptance:** no active duplicates unless explained and approved; legacy handled deterministically; new tests passing; migration tested on a copy with rollback; documentation updated.
**STOP** → approval before touching production data.

---

## GATE G2 — Quality calibration (development data only)

**Goal:** quality thresholds justified by measured data, not by defaults.

**Procedure**
1. Compute metrics on the **face ROI** (not full frame): sharpness (variance of Laplacian on a normalized-size ROI), brightness mean/contrast, face size %, pose proxy from landmarks (eye-line angle, nose offset), detector confidence, face count, boundary margin.
2. Using development subjects only: relate each metric to genuine-score degradation (scatter, binned medians). Choose thresholds by a stated rule (e.g., a value beyond which genuine scores fall below a development-set percentile), not by eyeballing alone.
3. Report **FTA/FTE** (failure-to-acquire/enroll): fraction of images rejected at each candidate threshold, per condition.
4. Make thresholds config-driven (`server/config.py`), with tests for boundaries.
5. Record the sensitivity: effect of threshold on rejection rate and on genuine score distribution.

**Acceptance:** thresholds documented with their derivation data; no test-set images used; ordinary good-quality portraits accepted; unusable images rejected; tests pass.
**STOP** → approval.

---

## GATE G3 — Consented evaluation dataset (human-led, agent supports tooling)

**Goal:** a frozen, documented dataset suitable for subject-disjoint evaluation.

**Human prerequisites:** institutional ethics/consent approval; signed consent covering collection, storage, retention, deletion and publication of aggregate results; pseudonymous IDs.

**Protocol (target 10–15 subjects, state achieved N honestly)**
- Enrollment: 3–5 images per subject, session 1, controlled conditions.
- Genuine probes: ≥5 per subject, in **a separate session** (different day if possible) and varied conditions (lighting, mild pose, distance, with/without glasses where relevant). Record conditions.
- Impostors: (a) cross-subject comparisons among enrolled subjects; (b) **non-enrolled subjects** (hold out ≥3 for open-set tests) with ≥5 images each.
- Devices: record camera model/resolution for each capture.
- Optional supplementary benchmark: a public face dataset (license verified, cited) for pipeline sanity only, clearly labeled supplementary and not mixed with the pilot results.

**Agent tooling tasks**
1. `datasets/manifest.csv` schema: `image_id, subject_id, role(enroll|probe_genuine|nonenrolled), session, condition_lighting, condition_pose, condition_other, device, capture_date, sha256, quality_metrics…`
2. Validation script: file hashes, no duplicate images across subjects, every image has ≥1 detected face, session/role consistency.
3. **Subject-disjoint split**: development subjects (calibration/threshold selection) vs test subjects (final numbers). Freeze split in `datasets/split.json` with its hash and random seed. Never alter after viewing test results.
4. Dataset stored outside Git, access-controlled; `.gitignore` verified. A `DATASET_CARD.md` (counts, conditions, devices, consent basis, limitations) without personal data.

**Acceptance:** manifest validates; split frozen; counts per role/session/condition reported; no leakage between dev and test subjects.
**STOP** → approval to freeze.

---

## GATE G4 — Controlled experiments and metrics

**Goal:** measured biometric performance, reproducible with one command.

**Systems to compare (ablation; reconcile naming with handoff if different)**
- **B0:** detection + crop, no landmark alignment, same recognizer.
- **B1:** aligned, single-image enrollment, threshold only.
- **B2:** aligned, multi-image centroid, threshold only.
- **B3:** full pipeline: quality gate + centroid + margin/unknown rejection.
Optionally an off-the-shelf reference (e.g., ArcFace ONNX *with correct alignment*) as an external baseline, only if G0 shows it can run correctly.

**Procedures**
1. **Verification (1:1) score generation:** all genuine pairs (probe vs own template) and impostor pairs (probe vs other subjects' templates). Exclude identical-file pairs, self-captures from the enrollment set, and duplicate templates. Save raw scores to `results/scores_<system>.csv`.
2. **Metrics:** ROC and DET curves; EER (state interpolation method); FAR and FRR at fixed thresholds including the operating threshold; TAR at FAR = 10⁻¹ and 10⁻² (state that lower FAR values are unresolvable: smallest resolvable FAR = 1/N_impostor_pairs).
3. **Open-set identification (1:N):** rank-1 identification rate for enrolled probes, FPIR (non-enrolled accepted as someone), FNIR (enrolled rejected/misidentified), at multiple thresholds/margins. Report effect of the margin rule and of UNKNOWN decisions.
4. **Operating-point selection:** choose thresholds on **development subjects only** (stated rule, e.g., EER threshold or FAR target). Freeze. Apply once to test subjects. Report both dev and test numbers.
5. **Uncertainty:** subject-level bootstrap (resample subjects, not images; ≥1000 resamples, seed fixed), 95% CIs for EER, FAR, FRR, FPIR, FNIR. Paired subject-level bootstrap for differences between systems.
6. **Analysis:** performance by condition (lighting, pose, session gap); score histograms genuine vs impostor; rejected-by-quality counts (FTA) per system; failure case review (which subjects/pairs, why) without publishing faces.
7. **Efficiency:** CPU model/spec, enrollment and verification latency (median, p95, n runs), memory, search time vs N (synthetic N up to e.g. 10³–10⁵ using random unit vectors, labeled as synthetic scaling only).
8. **Sanity guards (must pass or the run is invalid):** self-similarity ≈ 1; grey/blank image does not yield high similarity to real faces; shuffled-label control gives chance-level identification; determinism check.
9. **Reproducibility package:** `scripts/run_experiments.py` (one command), `results/` with raw scores, tables (CSV), figures, `results/run_metadata.json` (commit hash, package versions, model SHA-256, seeds, dataset manifest hash, hardware, date).

**Acceptance:** all metrics regenerate from raw scores; CIs reported; test-set used once; sanity guards pass; limitations written next to every table.
**STOP** → human review of results before any interpretation is written.

---

## GATE G5 — Security scope and presentation-attack evaluation

**Goal:** honest, measured security claims.

1. **Threat model** (`SECURITY_THREAT_MODEL.md`): assets, attackers, in-scope and out-of-scope attacks (presentation attacks, replay, template theft, brute force, injection, admin compromise).
2. **Authentication/authorization fixes** (approval required): password hashing with a standard slow KDF (PBKDF2-HMAC-SHA256 with a high iteration count per current OWASP guidance, or bcrypt/argon2 if a dependency is approved), per-user salt, constant-time comparison, migration path for existing admin hashes; authorization on every sensitive route; rate limiting/lockout on login and verify; upload size/type limits; no sensitive data in logs or errors.
3. **Template storage:** state plainly whether embeddings are stored unprotected. No claim of template protection unless implemented and evaluated.
4. **Presentation-attack evaluation** (human-assisted): with consenting participants, attacks = printed photo, screen replay on phone/tablet. Minimum n attempts per attack type stated. Measure **attack acceptance (APCER/IAPMR)** at the frozen operating threshold and **bona fide rejection (BPCER)**; use ISO/IEC 30107-3 terminology; confirm exact definitions from the standard text before using them in the paper.
5. If a liveness component is implemented (only with approval, CPU-compatible, minimal dependency), evaluate it against the same attack set and report both with and without it. If not implemented, record the baseline result and **limit security claims explicitly**.
6. Logging: each authentication attempt (timestamp, hashed user, decision, scores, quality, latency, reason) with tests.

**Acceptance:** threat model written; fixes tested; PAD numbers measured or scope explicitly limited; no "secure" wording unsupported by these results.
**STOP** → approval.

---

## GATE G6 — Paper data package (agent output → handed to the paper writer)

The agent does **not** write unsupported prose. It produces a package under `PAPER_PACKAGE/`:

1. `SYSTEM_DESCRIPTION.md` — exact pipeline as implemented (detector, alignment, preprocessing, model, dimension, normalization, similarity, centroid rule, margin rule, quality rules) with file:line references and equations; thresholds with their derivation.
2. `EXPERIMENTAL_SETUP.md` — dataset card, consent basis, N subjects/images, roles, sessions, devices, split rule and hash, baselines B0–B3 definitions, metric definitions, bootstrap procedure, software/hardware versions, seeds.
3. `RESULTS/` — final tables (CSV + LaTeX-ready), figures (ROC, DET, histograms, margin plots, latency) as vector files, raw scores, `run_metadata.json`.
4. `PAD_RESULTS.md` — attack protocol, counts, APCER/BPCER, limitations.
5. `LIMITATIONS.md` — sample size and demographic coverage, single-site capture, uncalibrated aspects, no template protection, PAD scope, anything unmeasured.
6. `CLAIMS_REGISTER.csv` — every candidate claim for the paper, the exact evidence file/table supporting it, and a status (`SUPPORTED` / `PARTIALLY SUPPORTED` / `NOT SUPPORTED`). Unsupported claims must not appear in the paper.
7. `REPRODUCIBILITY.md` — fresh-clone setup, one-command reproduction, expected outputs and hashes.
8. `RELATED_WORK_NOTES.md` — only if searched with real sources: citation, link, one-line relevance. Every entry marked "to be verified by authors".
9. `FINAL_STATUS.md` — updated `PROJECT_STATUS.md` with verified modules, tests and results; **no completion percentage unless its derivation is shown**.

**Acceptance:** an independent person can reproduce every table from the package; each statement in the claims register traces to a file.

---

## PART B — PAPER ARCHITECTURE (what the package must support)

| IEEE section | Supported by |
|---|---|
| Abstract, conclusion | Only `RESULTS/` and `CLAIMS_REGISTER` entries marked SUPPORTED |
| Introduction | Problem statement; contribution framed only as demonstrated by G4 ablation |
| Related work | `RELATED_WORK_NOTES.md`, verified citations |
| Method | `SYSTEM_DESCRIPTION.md` |
| Experimental setup | `EXPERIMENTAL_SETUP.md`, dataset card |
| Results | `RESULTS/` tables/figures with CIs |
| Security evaluation | `PAD_RESULTS.md`, threat model |
| Discussion, limitations | `LIMITATIONS.md`, failure analysis |
| Reproducibility statement | `REPRODUCIBILITY.md` |

**Contribution rule:** do not assert novelty in advance. Candidate contributions (quality-gated multi-sample enrollment, margin-based unknown rejection, aligned-vs-unaligned ablation on a consented pilot) are standard components; the defensible contribution is whatever the G4 ablation measurably shows, reported with its uncertainty.

---

## PART C — ORDER OF OPERATIONS (checklist)

- [ ] G0 audit run, evidence reviewed, docs corrected → approval
- [ ] G1 integrity fixes on a copy, then approved production change → approval
- [ ] G2 quality calibration on development data → approval
- [ ] Ethics/consent approved (human) → G3 data collected, validated, split frozen → approval
- [ ] G4 experiments run once on frozen split, results reviewed → approval
- [ ] G5 security fixes + PAD measured (or scope limited) → approval
- [ ] G6 paper package assembled and reproduced from a fresh clone
- [ ] Hand the full `PAPER_PACKAGE/` to the paper writer

## PART D — FINAL HAND-BACK (what to send to the paper writer)

`PAPER_PACKAGE/` (all files above) · final `PROJECT_STATUS.md` · `G0_EVIDENCE.md` · test output · dataset card · threat model · target-conference template and page limit. Do **not** send images, raw embeddings, credentials or the database.