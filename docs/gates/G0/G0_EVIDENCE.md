# G0_EVIDENCE — read-only audit

Audit date: 2026-10-23 (Asia/Calcutta). Audited cloud checkout: `/workspace/AI-Biometric1`.
Commit: `394a5a4d1b1c9f5c01764353026901c5283cfcdf`; branch: `work`; initial and final tracked/untracked Git status: clean.

**Gate outcome: G0 evidence captured; approval pending. G1–G6 NOT STARTED.**
This is a cloud-instance audit, not an inspection of the user's Windows machine.

## Objective and boundaries

Establish the implemented system, test coverage, template integrity, security gaps and document discrepancies without modifying repository source, configuration, thresholds or the original database. All runtime writes occurred in an external isolated copy with a fresh DB and only synthetic sample images.

Evidence labels: VERIFIED = reproduced observation or directly inspected implementation (basis specified); REPORTED = historical claim only; UNVERIFIED = insufficient measurements; BLOCKED = unavailable prerequisite. Implementation labels do not imply scientific validation. A broad feature remains PARTIAL when only normal or selected failure paths are covered.

## Per-gate implementation/change record

| Item | G0 result |
| --- | --- |
| Implementation performed | External audit harness, filesystem-copy isolation, read-only DB analysis, unchanged full test suite, synthetic integrated API observations and report assembly |
| Files modified in repository | None; hashes of all tracked files match before/after |
| Files added | Evidence and audit scripts only under `/workspace/g0-audit-20261023/`; uploaded plan retained there |
| Functions added/modified | None in application/tests; standalone audit helpers are explicitly new, not the missing supplied harness |
| Database changes | Original DB: none. Fresh test and runtime DBs created only in external copy |
| API/config changes | None |
| Dependencies installed | None |
| Performance impact | No application changes; latency/memory benchmarks not run in G0 |
| Security impact | No fixes applied; unauthenticated routes and malformed-upload behavior documented below |
| Git actions | Read-only inspection only; no commit/push/branch mutation. A `gate-G0-…` branch is reserved for approved doc edits, not created for read-only audit |

## Reproduction commands and raw outputs

From `/workspace/AI-Biometric1`:

```sh
.venv/bin/python /workspace/g0-audit-20261023/g0_audit.py --skip-tests
.venv/bin/python /workspace/g0-audit-20261023/g0_audit.py
```

The original plan's `g0_audit.py` was absent (BLOCKED for that exact procedure); these commands run the disclosed replacement harness. The preflight was read before full execution. Original-source DB isolation is PARTIAL; replacement indicators are in `preflight.json`. The harness copies every tracked file plus already-installed model binaries, verifies all copied tracked-file hashes, initializes a **fresh** isolated DB, and invokes:

```sh
# CWD: /workspace/g0-audit-20261023/isolated_checkout
/workspace/AI-Biometric1/.venv/bin/python -c 'from server.database_utils import init_db,DB_PATH; from pathlib import Path; assert Path(DB_PATH).resolve().is_relative_to(Path.cwd()); init_db(); print("Fresh isolated test DB initialized")'
/workspace/AI-Biometric1/.venv/bin/python /workspace/g0-audit-20261023/isolated_runner.py pytest
/workspace/AI-Biometric1/.venv/bin/python /workspace/g0-audit-20261023/isolated_runner.py runtime
```

The child environment sets `PYTHONDONTWRITEBYTECODE=1` and `PYTHONPATH` to the isolated copy. Audit hooks deny original-checkout SQLite connections and original-file writes; no blocked attempts were observed. `pytest.main` runs the unmodified suite with `tests -vv -ra -p no:cacheprovider --basetemp /workspace/g0-audit-20261023/pytest_tmp`. No tests are excluded or assertions patched. Initialization of a fresh test DB is harness preparation, not evidence that native test isolation is complete.

Verbatim inspection commands used include `git status --short --branch`, `git rev-parse HEAD`, `git log -15 --oneline`, `git stash list`, `git ls-files`, `find /workspace -name AGENTS.md -print`, `git check-ignore --no-index outputs/check.db .venv/check datasets/check.png data/check.png samples/check.png models/check.onnx models/check.caffemodel .env check.jpg check.png`, and numbered source/document reads. All inspected application paths refer to this commit. All executable audit procedures are retained in `g0_audit.py`, `isolated_runner.py`, and `build_report.py`.

For a repeat, place the three scripts in a new external evidence directory and run that directory's harness; it intentionally refuses to replace an existing isolated checkout. Do not run the tests directly against the original checkout DB. The helper's ROOT must point to the checkout being audited. There is no random statistical experiment; numerical smoke observations use seed 0. Full package/model metadata and source hashes are attached.

## 1. Repository inventory

- **VERIFIED:** HEAD `394a5a4d1b1c9f5c01764353026901c5283cfcdf`; only three commits exist, so `log -15` returns three. No stash, no initial local changes. Origin identity is `github.com/ShasheKanth19/AI-Biometric1` (sanitized). No AGENTS.md was found.
- **VERIFIED:** 20 tracked PNG portraits exist under the explicitly labeled synthetic demo. No tracked database, model-weight binary, `.env`, private key or real-participant sample file was found in the selected extensions/name scan. This is an inventory, not an exhaustive secret-history scan. Do not include the images in paper evidence.
- **VERIFIED:** `.gitignore` covers outputs, virtual environments, data/datasets/samples, model binaries, images and environment files; all probe paths above were ignored. Existing tracked synthetic PNGs remain tracked despite ignore patterns.
- **VERIFIED:** no root README.md, dependency manifest/lockfile, supplied g0_audit.py, handoff section 2.4 or consented research dataset is present in the inspected checkout. Documentation includes a large historical filesystem tree; it is not runtime inventory.
- **BLOCKED:** B0–B3 reconciliation requires the missing handoff section 2.4. No baseline experiment is run or definition frozen in G0.

## 2. Recognition pipeline of record

**VERIFIED (source + real startup/inference):**

1. Quality gate: OpenCV SSD loaded from Caffe (`scripts/utils.py:25-30`, `server/app.py:97-110`; quality detection `scripts/quality_assessment.py:29-46`). Haar fallback exists if SSD is absent; unit tests exercise it. SSD remains reachable and active for quality checks; it is not the identity embedding model.
2. Landmark detector: YuNet five points (`scripts/utils.py:33-42,93-112`); API enrollment `server/app.py:215-231`, verification `server/app.py:304-312`. Config score 0.60, NMS 0.30.
3. Alignment: `cv2.estimateAffinePartial2D(..., method=cv2.LMEDS)` then `warpAffine`, 112×112, linear interpolation, neutral border (`scripts/utils.py:84-135`). The template retains an ArcFace name but is used in the active SFace path. An aligned synthetic crop was saved privately outside Git and visually checked: centered face and visible eyes/nose/mouth. It is excluded from the hand-back archive.
4. Input: raw BGR float32 NCHW `[1,3,112,112]`; API explicitly selects `normalization="raw_bgr"` (`scripts/utils.py:138-156`). Model input `data`, dtype `tensor(float)`; output `fc1`, `[1,128]`, same dtype. CPUExecutionProvider was used.
5. **VERIFIED internal normalization:** graph begins `Sub(data, scalar_op1)` with 127.5, then `Mul(..., scalar_op2)` with 0.0078125 = 1/128. Graph metadata was read without installing ONNX. External raw input plus these graph operations shows no double normalization in the API. External BGR is established by code; upstream training/channel specification was not independently revalidated.
6. Embedding flattened and L2-normalized (`scripts/utils.py:162-166`). Similarity is dot product (`scripts/utils.py:171-173`), equivalent to cosine for unit vectors; it does not normalize arbitrary stored vectors. Centroid is mean of normalized per-image vectors, re-L2-normalized (`scripts/utils.py:217-230`).
7. Repeat whole pipeline on the same synthetic sample twice: exact equality True, maximum absolute difference 0.0, stated tolerance 1e-7; output norm 0.9999999403953552; self-similarity 0.9999998807907104. This verifies this input/device/run, not cross-platform determinism.
8. **VERIFIED stale/reachable paths:** separate CLI `scripts/demo_phase1_onnx.py:20,54-69` targets absent `arcface_fixed.onnx`, does no five-point alignment and defaults to current raw-BGR preprocessing. It is not called by FastAPI; Windows launcher calls it at `run_project.bat:56`. `fix_model.py:1-15` is an offline ArcFace patcher with missing model/dependency, not a startup path. The RGB/ArcFace preprocessing option and helper defaults of 512 remain, but the API selects raw BGR and explicitly validates 128. Letterbox preprocessing is absent from current helper implementation.

Model SHA-256 inventory (VERIFIED):

| File | SHA-256 |
| --- | --- |
| `deploy.prototxt` | `dcd661dc48fc9de0a341db1f666a2164ea63a67265c7f779bc12d6b3f2fa67e9` |
| `face_detection_yunet_2023mar.onnx` | `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4` |
| `face_recognition_sface_2021dec.onnx` | `0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79` |
| `res10_300x300_ssd_iter_140000.caffemodel` | `2a56a11a57a4a295956b0660b4a3d76bbdca2206c4961cea8efe7d95c7cb2f2d` |

## 3. Tests and integrated runtime evidence

**VERIFIED:** full unchanged suite collected **67**, passed **64**, failed **0**, skipped **3**, xfailed **0**, xpassed **0**, errors **0**. Three deprecation warnings. Pytest-reported elapsed 0.82 s is a runner duration, not an application latency benchmark. Exit code 0. See `pytest_full_output.txt` and `pytest_integrity.json`.

| Suite | Collected | Passed | Skipped |
| --- | ---: | ---: | ---: |
| Alignment | 3 | 3 | 0 |
| API | 6 | 4 | 2 |
| Database | 10 | 10 | 0 |
| Decision engine | 11 | 11 | 0 |
| Enrollment | 4 | 3 | 1 |
| Quality | 6 | 6 | 0 |
| Utilities | 27 | 27 | 0 |

The three skips use a hardcoded Windows sample path: `tests/test_api.py:60-62,78-80`; `tests/test_enrollment.py:47-49`. No real-photo verification/duplicate-enrollment assertions ran in those tests. `TestClient(app)` outside a context manager does not run startup (`tests/test_api.py:19`, `tests/test_enrollment.py:20`); DB fixtures isolate some tests, not all API clients. Native production-DB safety is therefore PARTIAL, not VERIFIED.

**REPORTED:** 66/66, zero skips in PROJECT_STATUS.md; not reproduced. This commit has 67 tests and different suite counts. A historical version/run cannot be reconstructed from supplied evidence, so the precise old numerical claim remains UNVERIFIED. The current discrepancy is accounted for; it is not silently rewritten as 66 passes.

**VERIFIED separate smoke observations:** TestClient lifespan runs unmodified API startup using only a new isolated database. Five fictional identities, 15 enrollment photos, 5 distinct held-out portraits; all 20 quality checks pass, five enrollments return 200, five held-out queries produce correct Top-1 and MATCH_HIGH_CONFIDENCE. API exercises 25 template comparisons internally (5 probes × 5 templates); this is not an exported genuine/impostor score experiment and supports no FAR/EER/accuracy claim. Blank image returns 400, corrupt nonempty image returns 400, one-photo enrollment returns 400, compatible duplicate ID returns 409. Routes, scalar scores and request schemas are retained in `runtime_results.json`. No real-subject capture session or evaluation split exists.

**VERIFIED defect:** zero-byte `/verify` upload returns HTTP 500 (`runtime_results.json:zero_byte_upload`), unlike nonempty corrupt data which return 400. `cv2.imdecode` receives an empty buffer at `server/app.py:115-117`; the application does not catch this OpenCV error. No fix applied. The suite still passes because it does not cover this case. Overall malformed-upload handling is PARTIAL/BROKEN for the zero-byte case.

## 4. Original database, read-only

**VERIFIED:** SQLite opened with `mode=ro` and `PRAGMA query_only=ON`; no application `init_db()` was run on the original. No credential values were selected. Five user templates, zero admin rows; pseudonyms assigned only for evidence, no database relabeling.

| Subject | Actual dimension | Float32 norm | All finite | Stored status |
| --- | ---: | ---: | --- | --- |
| P001 | 128 | 1.000000000 | True | ACTIVE |
| P002 | 128 | 1.000000000 | True | ACTIVE |
| P003 | 128 | 1.000000000 | True | ACTIVE |
| P004 | 128 | 1.000000000 | True | ACTIVE |
| P005 | 128 | 0.999999940 | True | ACTIVE |

All five match stored dimension 128, model `opencv_sface_2021dec`, pipeline `sface_5pt_aligned_raw_bgr_v1` and ACTIVE status. Zero 512-D records in this cloud DB. Ten comparable unordered template pairs, zero exact duplicates, zero near-duplicates at cosine >0.999. Fingerprints (SHA-256 of little-endian float32 bytes), schema and per-row scalar integrity observations are in `database_readonly.json`; no raw vectors or original identifiers are exported. This says nothing about the user's Windows DB or historical participants.

**VERIFIED schema/provenance gaps:** current schema stores dimension, model name, pipeline version, status and timestamps; no model SHA-256, enrollment-image count or quality-summary column. The application independently computes DB_PATH in `database_utils.py:5-9`, rather than reading `config.DB_PATH`.

**VERIFIED source behavior:** `/verify` excludes incompatible/legacy/malformed templates (`server/app.py:315-325`); `/enroll` rejects compatible active same-ID templates at 409 (`:189-195`). `user_exists` with provenance can return False for a legacy same-ID record (`server/database_utils.py:127-154`); `add_user` then upserts and replaces that row's template/provenance (`:88-99`). Same-face/different-ID deduplication and inter-image identity consistency are not implemented in enrollment. These observations authorize no deletion or migration. Legacy persistence/model-specific existence have unit-test coverage; full API legacy replacement is not trialed in G0.

**VERIFIED unchanged database SHA-256 before/after both runs:** `d98534fec1adc3b3655927e55f0fb6232686b76fef596c5f9cd367da268d8260`. Sidecar inventory is also checked by both integrity JSON files. All tracked-source hashes match and final Git status is clean.

## 5. Security reading and limited observations

| Finding | Status/evidence | References |
| --- | --- | --- |
| No backend authentication/authorization gate on enrollment, verification, user listing or deletion | VERIFIED source and unauthenticated requests on isolated data: enroll/verify/users 200; actual isolated deletion 200. Authorization NOT IMPLEMENTED | app.py:151-160,280-281,398-419 |
| Login does not issue a token/session; UI uses in-memory state | VERIFIED source; UI login is not backend access control | app.py:434-439; frontend/index.html:157-160,176-188 |
| Admin registration is public | VERIFIED source, minimum password rejection 400 observed; strong-password registration not exercised by API harness | app.py:424-432 |
| Password storage is single SHA-256 of password plus salt | VERIFIED source; 16 random salt bytes hex-encoded; one SHA-256, no iterated slow KDF; `==` comparison, not constant-time | database_utils.py:169-174,192-201; temp-DB create/login tests pass |
| CORS broadly allows origins/methods/headers and credentials | VERIFIED source; deployment/proxy behavior not assessed | app.py:55-61 |
| Rate limiting, lockout, liveness/PAD, template encryption | NOT IMPLEMENTED in inspected application path; external deployment controls UNVERIFIED | route definitions, DB JSON storage, ARCHITECTURE.md:125-129 |
| Upload controls incomplete | VERIFIED source: all bytes read, no explicit app byte/pixel ceiling or MIME allowlist; framework multipart defaults may impose limits and are not claimed absent | app.py:115-117,160,281 |
| Incomplete audit logging | VERIFIED source: enrollment logs scalars and raw user ID; successful pipeline verify logs raw best-user ID; early verify failures and login/register lack those logs | logger.py:36-84; app.py:283-313,365-376,424-439 |
| Error behavior | VERIFIED: nonempty corrupt 400, empty 500; default response did not expose a stack trace. Internal server logs can contain error traces; arbitrary decoder cases not exhausted | runtime_results.json; app.py:115-117 |

No brute-force, load, injection, physical presentation attack or external target testing was performed. Password hashing terminology is technically salted SHA-256, but describing it as secure password storage is unsupported. Current OWASP/ISO text was not consulted in G0, and no claim of standards compliance is made. Full security/PAD evaluation remains G5, approval-dependent.

## 6. Frontend/API contract

- **VERIFIED source + schema:** `/enroll`: Form `user_id`, repeated File field **`images`**, not literal `images[]`; 3–5 supplied, at least 3 valid. `/verify` and `/check-image`: File field `image`. Frontend uses matching names (`frontend/index.html:193-253,367-381,416`); OpenAPI stored in runtime evidence.
- **VERIFIED source:** UI renders MATCH, NO_MATCH and UNKNOWN distinctly and shows reason, confidence and margin (`frontend/index.html:436-472`). Missing margin displays N/A. Template list labels non-ACTIVE rows for reenrollment (`:344-345`). ACTIVE rows with wrong model/dimension could still be labeled Active because UI label checks stored status only; compatibility handling is therefore PARTIAL in UI.
- **VERIFIED source defect:** verify handler parses JSON without checking `res.ok` (`:242-249`); 400 quality payload lacks authentication_decision/authentication_reason, while results panel reads those fields. A quality rejection can display generic Access Denied without the precise backend reason. Browser behavior has not been executed; do not call visual UI validation VERIFIED.
- **UNVERIFIED:** actual browser rendering, cross-origin deployment, camera capture and user usability; no browser test was run.

## 7. Quality observations — no calibration

**VERIFIED:** brightness is mean grayscale over the **whole frame**, sharpness is variance of Laplacian on the detected **native-size face ROI**, face size is ROI/frame area. ROI is not resized to a standard size for quality. Limits are literals in `scripts/quality_assessment.py:18-23,83-110`: brightness 40–220 inclusive, blur >=100, face >=5%, exactly one face and within-frame box; SSD confidence default 0.5. Config duplicates these numbers but the function does not read them. No thresholds changed.

Twenty synthetic portraits were observed, not consented human participant photos. All raw scalar observations are in `quality_observations.csv`. Representative held-out portraits:

| Subject | Blur variance | Whole-frame brightness | Face size % | Outcome |
| --- | ---: | ---: | ---: | --- |
| P001 | 256.2894 | 107.2416 | 31.8559 | PASS |
| P002 | 355.1178 | 102.1669 | 37.2267 | PASS |
| P003 | 273.0072 | 108.5332 | 28.8980 | PASS |
| P004 | 242.4608 | 136.0642 | 30.3025 | PASS |
| P005 | 274.2405 | 87.3953 | 27.3214 | PASS |

**BLOCKED:** consented sample observations, FTA/FTE, development calibration and real-lighting robustness require a consented dataset and protocol. Synthetic samples establish execution only. Prior edited-photo comparisons are historical chat observations, not part of this G0 run; no new edits or tone tuning were made.

## 8. Documentation and previous-claim regrading

`DOCUMENTATION_CONTRADICTIONS.csv` lists file:line groups for every identified mismatch/suspicious claim in the inspected status, audit, walkthrough, phase README, architecture, implementation plan, source docstrings, frontend footer and tree. The rows distinguish directly disproven current descriptions from historical measurements that merely cannot be reproduced. It contains 44 grouped entries, not 44 independent software defects.

**VERIFIED:** current SFace/alignment pipeline contradicts ArcFace/512-D/letterbox descriptions. Sensitive unauthenticated requests contradict the walkthrough's 401 gate. Measured test outcomes differ from 66/66. Completion percentages lack derivation. **REPORTED/UNVERIFIED:** historical similarity ranges, six-person results, claimed accuracy gain, historical sandbox constraints and previous duplicate diagnosis. Salted SHA-256 itself is present; its security characterization is the unsupported part. No literal “no automated tests” claim was found in the scoped markdown/text scan (excluding the historical filesystem listing). No original historical raw-score artifact or restoration/handoff report was supplied.

## 9. Status summary and gate acceptance

| Capability | Implementation status | Evidence grade/limit |
| --- | --- | --- |
| Model loading/alignment/raw-BGR inference | IMPLEMENTED | VERIFIED for CPU synthetic normal path plus unit tests; not a general accuracy claim |
| Enrollment, matching and decision rules | PARTIAL | Normal synthetic path and selected failure paths VERIFIED; mixed identities, race behavior and all malformed uploads not covered |
| Template compatibility | PARTIAL | Filtering and helper tests VERIFIED; model-file hash not persisted, no cross-ID duplicate prevention |
| Quality gate | PARTIAL | Integrated and unit-tested; native-size ROI and hardcoded thresholds, no development calibration |
| Admin password check | PARTIAL | Functional helper tests pass; unsuitable fast hash and no access-control session |
| Backend authorization | NOT IMPLEMENTED | Sensitive anonymous requests reproduced |
| Zero-byte upload handling | BROKEN | HTTP 500 reproduced |
| Real-subject biometric accuracy, PAD and paper novelty | NOT IMPLEMENTED evaluation | BLOCKED/UNVERIFIED; no measured G3–G5 study |

| G0 acceptance item | Outcome |
| --- | --- |
| Findings regraded with evidence labels and limitations | VERIFIED for inspected corpus; prior claims without artifacts remain explicitly REPORTED/UNVERIFIED |
| Current tests reproduced and 66-count discrepancy explained | VERIFIED: 67 collected, 64 pass, 3 skip; historical 66 outcome not claimed reproduced |
| Original DB unchanged and tests isolated | VERIFIED for this run; original test design isolation PARTIAL |
| Doc contradictions listed with file:line | VERIFIED scoped scan, attached CSV; corrections not applied |
| Status rewrite proposal contains no unmeasured percentages | VERIFIED: PROJECT_STATUS_PROPOSAL.md, not a replacement of tracked file |
| Exact supplied audit harness / handoff reconciliation | FAILED/BLOCKED: files not supplied; transparent replacement used, no B0–B3 decision made |
| Consented quality-sample observations | FAILED/BLOCKED: only synthetic demo data available |

## 10. Stop point and remaining work

G0 hand-back is ready for review with the above limitations. No implementation, production data or doc corrections have been made. Do not describe all G0 prerequisites as met: missing original harness/handoff and consented samples remain recorded blockers.

**STOP — approval required by the supplied plan's G0 stop point and standing rules for contradictory claims.** Review G0_EVIDENCE.md, pytest_full_output.txt and PROJECT_STATUS_PROPOSAL.md. Approve doc-only corrections separately; only then create a `gate-G0-doc-corrections` branch and apply approved edits. G1 needs its own approval; no database/schema changes, threshold tuning, new dependencies or participant-data operations are authorized by G0. No push or merge was performed.
