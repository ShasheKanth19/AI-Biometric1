# Five-person synthetic enrollment demo

These 20 AI-generated portraits depict five fictional adults. Each person has
three enrollment portraits and a separate verification portrait. The existing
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

The script checks every image with `/check-image`, enrolls the five identities,
then verifies each `verify.png` after all five enrollments. It exits unsuccessfully
if an image fails preflight, enrollment fails, or a verification does not return
MATCH for the expected identity. Full responses go to ignored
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

## Observed run

All 20 images passed the unchanged quality, landmark and alignment gates. All
five enrollments returned HTTP 200. On the database containing these five demo
identities, all five held-out portraits returned MATCH_HIGH_CONFIDENCE for the
expected identity:

| Person | Top-1 similarity | Candidate margin | Confidence |
| --- | --- | --- | --- |
| 01 | 0.8510 | 0.4454 | 0.9095 |
| 02 | 0.8914 | 0.4994 | 0.9457 |
| 03 | 0.8971 | 0.5827 | 0.9385 |
| 04 | 0.8535 | 0.3894 | 0.9067 |
| 05 | 0.8657 | 0.4673 | 0.9229 |

No acceptance thresholds or application code were changed for this example.
