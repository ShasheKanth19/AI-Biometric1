"""Assemble the G0 hand-back from captured evidence, without changing the repo."""
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED

OUT = Path(__file__).resolve().parent
ROOT = Path('/workspace/AI-Biometric1')
meta = json.loads((OUT/'metadata.json').read_text())
db = json.loads((OUT/'database_readonly.json').read_text())
runtime = json.loads((OUT/'runtime_results.json').read_text())
before = json.loads((OUT/'production_db_before.json').read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert before == json.loads((OUT/'production_db_after.json').read_text())
assert json.loads((OUT/'source_hashes_before.json').read_text()) == json.loads((OUT/'source_hashes_after.json').read_text())
assert all(json.loads((OUT/'copy_verification.json').read_text()).values())
assert not subprocess.check_output(['git','-C',str(ROOT),'status','--porcelain'],text=True).strip()
contradictions = [
('PROJECT_STATUS.md','9,15,18-19,26,44,111-112','ArcFace/512-D described as current','VERIFIED','Runtime is SFace 128-D; current cloud DB has five compatible 128-D templates.'),
('PROJECT_STATUS.md','17,24,37,54,104-105,117,123,136','Letterbox preprocessing and missing landmark alignment','VERIFIED','Five-point YuNet similarity alignment is implemented and exercised; no letterbox path is in the API.'),
('PROJECT_STATUS.md','20','Decision ordering omits insufficient-active-template branch','VERIFIED','Insufficient-template handling follows similarity threshold and precedes margin; see decision_engine.py:56-77.'),
('PROJECT_STATUS.md','28','Unqualified duplicate-user rejection','VERIFIED','409 applies to compatible active same-ID templates; incompatible same-ID enrollment can upsert/replace.'),
('PROJECT_STATUS.md','34,99-102','Quality configuration described as centralized','VERIFIED','Quality thresholds are repeated as literals in quality_assessment.py, not read from config.'),
('PROJECT_STATUS.md','35','Audit logging implies complete coverage','VERIFIED','Early verify rejections and admin authentication are not passed to structured audit logging.'),
('PROJECT_STATUS.md','43,48,53,58,63,68,73,157-163','Completion percentages','UNVERIFIED','No derivation, denominator or reproducible acceptance basis supplied; remove from proposed current status.'),
('PROJECT_STATUS.md','49,69,78-84,129,131','66/66 passed, zero skipped and claimed lifespan fix','VERIFIED','Current suite collects 67: 64 pass, three skip; default API clients do not enter lifespan. Historical run cannot be independently confirmed.'),
('PROJECT_STATUS.md','54','Five quality unit tests','VERIFIED','Current quality suite contains six tests, all pass.'),
('PROJECT_STATUS.md','59,90-91,94,104,117,152','Historical real-person score claims and proposed causal explanation','REPORTED','Original images/commands/model outputs are unavailable; do not relabel historical ArcFace numbers as current SFace findings.'),
('PROJECT_STATUS.md','88-89','Enrollment centroid and real-photo verify said to be covered by current test suite','VERIFIED','Three relevant photo tests skip; separate G0 synthetic API observations are reported independently.'),
('PROJECT_STATUS.md','74','README.md maintained','VERIFIED','No root README.md exists at audited commit.'),
('PROJECT_STATUS.md','109-113,129,138','Six current database users, legacy classification and reenrollment assertions','VERIFIED','Cloud DB has five synthetic active 128-D templates and no 512-D records. Windows database remains uninspected; no identities reproduced.'),
('PROJECT_STATUS.md','124','Calibration deferred until alignment implementation','VERIFIED','Alignment exists; consented development-data calibration is still unverified.'),
('AUDIT_REPORT.md','12-16,18-23','Live scores, duplicate diagnosis and 66 passed','REPORTED','Active pipeline description is supported; original live numerical records and duplicate provenance are not supplied.'),
('AUDIT_REPORT.md','25-37','No binaries/no API execution environment description','REPORTED','Historical environment description is not evidence for this cloud instance; all required binary models now load.'),
('AUDIT_REPORT.md','41,45-50','60/60 title and suite counts/results','VERIFIED','Listed counts sum to 65, not 60. Current suite counts are 3/6/10/11/4/6/27 across seven modules, with three skips.'),
('AUDIT_REPORT.md','61-64','Unqualified HTTP-test PASS assertions','VERIFIED','Current photo-dependent tests skip. G0 separately verifies synthetic API behavior; real-subject performance remains unverified.'),
('AUDIT_REPORT.md','68-86','Current alignment still missing and unaligned ArcFace interpretation','VERIFIED','Contradicts current code and its own SFace update. Old numerical results remain historical, unverified in G0.'),
('AUDIT_REPORT.md','101','Embedding dimension 512 as active config','VERIFIED','Config and runtime use 128.'),
('docs/WALKTHROUGH.md','4,14,28,30-34','Accuracy improvement, high precision, 100% geometry and score ranges','UNVERIFIED','No frozen dataset, raw scores or calibrated operating-point evidence supports these claims.'),
('docs/WALKTHROUGH.md','11-12,24-27,46','Letterbox/ArcFace/512-D pipeline','VERIFIED','Current runtime uses five-point alignment and SFace 128-D.'),
('docs/WALKTHROUGH.md','32','Threshold located in app.py','VERIFIED','MATCH_THRESHOLD is defined in server/config.py:42.'),
('docs/WALKTHROUGH.md','42','Salted SHA-256 described as secure password storage','VERIFIED','Salted single SHA-256 is present, but no slow password KDF; security claim unsupported.'),
('docs/WALKTHROUGH.md','43','Unauthenticated sensitive requests rejected with 401','VERIFIED','Unauthenticated users listing, enrollment, verification and deletion succeed on isolated data.'),
('docs/WALKTHROUGH.md','47,62,64,66','Binary-only verdict, single-photo enroll and guaranteed same/different decisions','VERIFIED','Three-to-five images required; UNKNOWN and quality rejection exist; no universal decision guarantee.'),
('docs/WALKTHROUGH.md','85-86','Facial-alignment limitation still open','VERIFIED','Alignment implementation verified; statistical accuracy still unverified for other reasons.'),
('docs/PHASE1_README.txt','9,11,14,48,64-65','Secure ArcFace/512-D pipeline and frontend still planned','VERIFIED','SFace/YuNet API and existing React frontend observed; security claim unsupported.'),
('docs/PHASE1_README.txt','39','Installation dependency list sufficient','VERIFIED','python-multipart is required for import of upload routes but omitted; pytest/httpx are also absent for test workflow.'),
('docs/PHASE1_README.txt','55','samples/README.txt supplied','VERIFIED','No such tracked file; synthetic examples are available in examples/five_person_demo.'),
('docs/PHASE1_README.txt','76-77','Literal multipart field images[]','VERIFIED','Actual API/UI field name is images, repeated once per upload; not images[].'),
('docs/PHASE1_README.txt','83-86,93-94','54/54 pure logic, no end-to-end run and future backend/frontend','REPORTED','Historical text not current status; G0 separately captures 64/3 and synthetic TestClient startup/API evidence.'),
('ARCHITECTURE.md','8-10','All cases with fewer than two compatible candidates are insufficient-template UNKNOWN','VERIFIED','Zero candidates => NO_ENROLLED_USERS; low similarity takes precedence even with one candidate.'),
('ARCHITECTURE.md','17-23,49','Pipeline diagrams omit landmark detection/alignment and compatibility filtering','VERIFIED','These stages are reachable in app.py:215-231,304-325.'),
('ARCHITECTURE.md','41','Multipart field images[]','VERIFIED','Literal field is images.'),
('ARCHITECTURE.md','46-47,55,109-116','Every existing ID rejected; old DB helpers unchanged','VERIFIED','Compatibility-aware check and provenance upsert modify earlier behavior; legacy same-ID can be replaced.'),
('ARCHITECTURE.md','68-73','Decision diagram misses insufficient-active-template branch','VERIFIED','Current decision_engine.py includes this branch after similarity.'),
('implementation_plan.md','3,6-10,17-18,39-55','Future backend/frontend plan, ArcFace and working legacy CLI','VERIFIED','Backend/frontend exist; SFace active; legacy CLI targets missing arcface_fixed.onnx; no root README or Vite project present. Future proposals are not implemented findings.'),
('frontend/index.html','486','ArcFace-powered footer','VERIFIED','Runtime model is SFace.'),
('scripts/utils.py','5,89,115,136,200-206,234-245,277-282','ArcFace comments/default 512-D and missing-top2 margin description','VERIFIED','Defaults remain 512 for helpers; API explicitly passes 128. API exposes missing margin as null, not an observed SMALL margin.'),
('tests/test_api.py','2-12','Cannot run API and alignment absent','REPORTED','Historical test docstring is stale for this environment; current photo-dependent tests still skip.'),
('tests/test_enrollment.py','7-14','Model-startup coverage asserted by tests','VERIFIED','Default TestClient lacks context manager; photo-only context-manager test skips.'),
('project_structure.txt','32914-32934','Tree lists local ArcFace binaries and sample assets','REPORTED','Historical Windows filesystem listing is not a manifest of this checkout; active binaries inventoried in metadata.json.'),
('examples/five_person_demo/README.md','41-62','Synthetic five-person observed results','VERIFIED','Repeated on fresh isolated DB: all five correct MATCH_HIGH_CONFIDENCE; illustrative smoke test only, not biometric accuracy evaluation.'),
]
with (OUT/'DOCUMENTATION_CONTRADICTIONS.csv').open('w',newline='') as stream:
    writer=csv.writer(stream); writer.writerow(['file','lines','claim','evidence_label','finding']); writer.writerows(contradictions)
with (OUT/'quality_observations.csv').open('w',newline='') as stream:
    rows=runtime['quality_observations']; writer=csv.DictWriter(stream,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
quality_rows='\n'.join(f"| {r['subject']} | {r['blur_score']:.4f} | {r['brightness_score']:.4f} | {r['face_size_score']:.4f} | {r['status']} |" for r in runtime['quality_observations'] if r['role']=='probe')
models='\n'.join(f'| `{name}` | `{value}` |' for name,value in meta['model_sha256'].items())
templates='\n'.join(f"| {t['subject']} | {t['actual_dimension']} | {t['norm']:.9f} | {t['finite']} | {t['status']} |" for t in db['templates'])
report=f'''# G0_EVIDENCE — read-only audit

Audit date: 2026-10-23 (Asia/Calcutta). Audited cloud checkout: `/workspace/AI-Biometric1`.
Commit: `{meta['commit']}`; branch: `work`; initial and final tracked/untracked Git status: clean.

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

- **VERIFIED:** HEAD `{meta['commit']}`; only three commits exist, so `log -15` returns three. No stash, no initial local changes. Origin identity is `github.com/ShasheKanth19/AI-Biometric1` (sanitized). No AGENTS.md was found.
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
7. Repeat whole pipeline on the same synthetic sample twice: exact equality True, maximum absolute difference 0.0, stated tolerance 1e-7; output norm {runtime['determinism']['norm']}; self-similarity {runtime['determinism']['self_similarity']}. This verifies this input/device/run, not cross-platform determinism.
8. **VERIFIED stale/reachable paths:** separate CLI `scripts/demo_phase1_onnx.py:20,54-69` targets absent `arcface_fixed.onnx`, does no five-point alignment and defaults to current raw-BGR preprocessing. It is not called by FastAPI; Windows launcher calls it at `run_project.bat:56`. `fix_model.py:1-15` is an offline ArcFace patcher with missing model/dependency, not a startup path. The RGB/ArcFace preprocessing option and helper defaults of 512 remain, but the API selects raw BGR and explicitly validates 128. Letterbox preprocessing is absent from current helper implementation.

Model SHA-256 inventory (VERIFIED):

| File | SHA-256 |
| --- | --- |
{models}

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
{templates}

All five match stored dimension 128, model `opencv_sface_2021dec`, pipeline `sface_5pt_aligned_raw_bgr_v1` and ACTIVE status. Zero 512-D records in this cloud DB. Ten comparable unordered template pairs, zero exact duplicates, zero near-duplicates at cosine >0.999. Fingerprints (SHA-256 of little-endian float32 bytes), schema and per-row scalar integrity observations are in `database_readonly.json`; no raw vectors or original identifiers are exported. This says nothing about the user's Windows DB or historical participants.

**VERIFIED schema/provenance gaps:** current schema stores dimension, model name, pipeline version, status and timestamps; no model SHA-256, enrollment-image count or quality-summary column. The application independently computes DB_PATH in `database_utils.py:5-9`, rather than reading `config.DB_PATH`.

**VERIFIED source behavior:** `/verify` excludes incompatible/legacy/malformed templates (`server/app.py:315-325`); `/enroll` rejects compatible active same-ID templates at 409 (`:189-195`). `user_exists` with provenance can return False for a legacy same-ID record (`server/database_utils.py:127-154`); `add_user` then upserts and replaces that row's template/provenance (`:88-99`). Same-face/different-ID deduplication and inter-image identity consistency are not implemented in enrollment. These observations authorize no deletion or migration. Legacy persistence/model-specific existence have unit-test coverage; full API legacy replacement is not trialed in G0.

**VERIFIED unchanged database SHA-256 before/after both runs:** `{before['embeddings.db']}`. Sidecar inventory is also checked by both integrity JSON files. All tracked-source hashes match and final Git status is clean.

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
{quality_rows}

**BLOCKED:** consented sample observations, FTA/FTE, development calibration and real-lighting robustness require a consented dataset and protocol. Synthetic samples establish execution only. Prior edited-photo comparisons are historical chat observations, not part of this G0 run; no new edits or tone tuning were made.

## 8. Documentation and previous-claim regrading

`DOCUMENTATION_CONTRADICTIONS.csv` lists file:line groups for every identified mismatch/suspicious claim in the inspected status, audit, walkthrough, phase README, architecture, implementation plan, source docstrings, frontend footer and tree. The rows distinguish directly disproven current descriptions from historical measurements that merely cannot be reproduced. It contains {len(contradictions)} grouped entries, not {len(contradictions)} independent software defects.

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
'''
(OUT/'G0_EVIDENCE.md').write_text(report)
proposal=f'''# PROJECT STATUS — proposal for approval (not applied)

Audit date: 2026-10-23. Source commit: `{meta['commit']}`.
Evidence: G0_EVIDENCE.md, runtime_results.json, database_readonly.json and pytest_full_output.txt.

## Current implemented system

VERIFIED in a filesystem-isolated cloud copy: FastAPI, SQLite, OpenCV SSD quality detection, YuNet five-point landmarks, 112×112 similarity alignment, raw-BGR float32 NCHW input to SFace, 128-D L2-normalized embeddings, dot-product similarity, multi-image normalized centroid enrollment, Top-K matching and deterministic MATCH/NO_MATCH/UNKNOWN decisions. The graph internally subtracts 127.5 and multiplies by 1/128. The frontend is static HTML/React; browser behavior was not run in G0.

## Verification evidence and limits

- VERIFIED: 67 tests collected; 64 passed, 0 failed, 3 skipped, 0 xfailed/xpassed. Skips depend on a missing hardcoded Windows photo path. Original API tests do not all isolate DB state or run lifespan; the audit instead used unchanged code in an isolated copy with a fresh DB and safety guards.
- VERIFIED synthetic smoke evidence: five fictional identities, three enrollment photos each and one held-out portrait each. All 20 quality checks passed; five enrollments succeeded; all five probes ranked their expected identity first and returned MATCH_HIGH_CONFIDENCE. These observations are not a real-subject accuracy estimate.
- VERIFIED repeat-input observation: exact same embedding twice on one CPU synthetic input; maximum absolute difference 0.0 at tolerance 1e-7.
- VERIFIED cloud DB read-only inventory: five compatible ACTIVE 128-D synthetic templates; finite/nonzero norms; no exact or cosine >0.999 duplicate pair among ten unordered comparisons. Original database SHA-256 unchanged throughout. The user's Windows database was not audited.

## Known limitations and defects

- PARTIAL quality gate: sharpness uses native-size face ROI, brightness uses whole frame, thresholds are uncalibrated literals duplicated in config. Brightness/blur robustness is not scientifically established.
- BROKEN zero-byte verification upload: HTTP 500; nonempty corrupt image and blank image return 400.
- NOT IMPLEMENTED backend authentication/authorization on sensitive routes, slow password KDF, app rate limiting, liveness/PAD or template protection. Current password storage uses per-user random salt plus single SHA-256; login does not issue a session/token.
- PARTIAL logging: early verification failures and admin authentication are not included in structured attempt logs; user IDs are logged without pseudonymization.
- PARTIAL template integrity: dimension/model/pipeline filtering exists; model SHA-256, enrollment-image count and quality provenance are absent; mixed-identity enrollment and same-face/different-ID prevention are absent. A legacy same-ID record can be overwritten during reenrollment; no such original-data operation was performed.
- PARTIAL UI contract: UNKNOWN is rendered, but error payloads may lose their backend rejection reason; ACTIVE compatibility labeling is incomplete. Browser testing remains UNVERIFIED.
- Legacy CLI still references a missing ArcFace model and is not the API pipeline. Old ArcFace/512-D/letterbox documentation and historical numerical claims must be archived or corrected with their evidence labels.

## Evaluation and next approved work

BLOCKED/UNVERIFIED: consented research dataset, frozen subject-disjoint split, quality calibration, B0–B3 ablation, ROC/DET/EER/FAR/FRR, subject-bootstrap intervals, open-set evaluation and physical presentation-attack study. Historical accuracy and completion percentages are not current verified findings. No calibrated-probability interpretation of confidence is supported.

G0 only: review the evidence and approve doc-only corrections. Handoff section 2.4 is needed before reconciling B0–B3 definitions. Human consent/capture prerequisites remain mandatory for the research dataset. G1–G6 have not started; each requires separate approval under MASTER_EXECUTION_PLAN_G0_G6.md.
'''
(OUT/'PROJECT_STATUS_PROPOSAL.md').write_text(proposal)
shutil.copyfile('/workspace/attachments/e75b6b8c-43dc-47cf-8dad-666a92906ea7/Pasted text.txt',OUT/'MASTER_EXECUTION_PLAN_G0_G6.md')
public = sorted(p for p in OUT.iterdir() if p.is_file() and p.name != 'ARTIFACT_SHA256.json' and p.suffix in ('.md','.json','.csv','.py','.txt'))
# Only top-level scalar reports and scripts; no source snapshot, DB, images or app logs.
manifest={p.name:sha(p) for p in public}
(OUT/'ARTIFACT_SHA256.json').write_text(json.dumps(manifest,indent=2)+'\n')
with ZipFile(OUT/'G0_HAND_BACK.zip','w',ZIP_DEFLATED) as archive:
    for p in public+[OUT/'ARTIFACT_SHA256.json']:
        archive.write(p,p.name)
print('G0 evidence, proposal, contradiction table and safe hand-back archive assembled.')

if __name__ == '__main__':
    pass
