# Five-person synthetic enrollment demo

These 25 AI-generated portraits depict five fictional adults. Each person has
three enrollment portraits and two held-out verification attempts. Four added
`verify2.png` portraits are reference-guided synthetic variants; P01 and P03's
added portraits, and P04's existing `ver1.png`, fail the unchanged blur gate.
Only P02 and P05 currently have two usable verification portraits. The existing
pretrained SFace model creates enrollment templates; this example does not train
a new model. Synthetic results do not establish real-world biometric accuracy,
liveness, or protection against impersonation.

## Run

Use Python 3.12 and install the backend dependencies in a virtual environment:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install onnxruntime==1.31.0 opencv-python-headless==4.11.0.86 numpy==2.5.4 fastapi==0.160.0 uvicorn==0.54.0 requests==2.34.2 python-multipart==0.0.32
.venv/bin/python scripts/download_models.py
.venv/bin/python -m uvicorn server.app:app --host 127.0.0.1 --port 8000
```

Run these commands from the repository root. Model downloads require access to
GitHub, raw.githubusercontent.com, and media.githubusercontent.com. OpenCV 4.11
provides the Haar cascade fallback API required by the backend.

In a second terminal, run:

```sh
.venv/bin/python examples/five_person_demo/run_demo.py
```

The script checks each enrollment image and each `verify.png` with `/check-image`,
enrolls the five identities, then verifies each `verify.png` after all five
enrollments. It does not exercise the supplemental `verify2.png` attempts or
quality-rejection cases. It exits unsuccessfully if a checked image fails
preflight, enrollment fails, or a verification does not return MATCH for the
expected identity. Full responses go to ignored
`outputs/five_person_demo/results.json`. Use `--base-url` and `--output` to override
the server URL and report path.

This writes five public demo templates into the application's active SQLite
database. Use a development instance. Existing users are preserved; the script
retains a demo template on a 409 response instead of overwriting it. Additional
enrolled identities can change candidate rankings and margins.

For manual verification, upload one person's `verify.png` in the app's Verify
flow. The expected identity is the enclosing folder name. Upload individual
portraits, not the multi-person contact sheet. Do not use public demo identities
to protect real accounts.

## Historical synthetic run (REPORTED; not reproduced by G0)

The scores below are retained from an earlier report and are not verified by
the Windows G0 run. Raw run output, a complete score manifest, and independent
session provenance were not retained. Treat the table as REPORTED historical
synthetic observations, not a biometric accuracy benchmark or consented
research dataset.

The original 20 intended images passed the then-current quality, landmark and
alignment gates (the directory also contained P04's extra `ver1.png`). The
expanded 25-image evaluation cohort has three quality failures (P01 and P03
`verify2.png`, and P04 `ver1.png`); see the Phase 2 evaluation report for
per-image measurements. All five enrollments returned HTTP 200. With these
five demo identities enrolled, the original five held-out portraits returned
MATCH_HIGH_CONFIDENCE for the expected identity:

| Person | Top-1 similarity | Candidate margin | Confidence |
| --- | --- | --- | --- |
| 01 | 0.8510 | 0.4454 | 0.9095 |
| 02 | 0.8914 | 0.4994 | 0.9457 |
| 03 | 0.8971 | 0.5827 | 0.9385 |
| 04 | 0.8535 | 0.3894 | 0.9067 |
| 05 | 0.8657 | 0.4673 | 0.9229 |

No acceptance thresholds or application code were changed for this example.

## Supplemental isolated HTTP evaluation (2026-10-23; REPORTED, not reproduced by G0)

An earlier Phase 2 report says the run used actual Uvicorn HTTP endpoints with a temporary isolated
SQLite database; it did not use the configured real-user database. All five
three-image enrollments returned HTTP 200. The five original `verify.png`
probes and the added P02/P05 `verify2.png` probes returned MATCH for the expected
identity. Their added-probe measurements were:

| Person | Quality | Top-1 | Top-2 | Margin | Confidence | Decision |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 02 (`verify2.png`) | 92 PASS | 0.7112 | 0.3191 | 0.3921 | 0.8396 | MATCH_HIGH_CONFIDENCE |
| 05 (`verify2.png`) | 70 PASS | 0.7943 | 0.4268 | 0.3675 | 0.8372 | MATCH_HIGH_CONFIDENCE |

P01 and P03's generated `verify2.png` files failed preflight at blur scores 88.1
and 45.7, respectively. P04 `ver1.png` remains rejected at blur 9.9. No quality
or decision thresholds were changed. The full evaluation, including limitations,
is in `PHASE2_BIOMETRIC_EVALUATION.md`.
