AI-Based Biometric Image Processing for Secure Authentication
==============================================================

HISTORICAL DOCUMENT — NOT A CURRENT SYSTEM GUIDE
------------------------------------------------
This file describes an earlier ArcFace/512-D pipeline and planned workflow.
Those details are not current API behavior. The G0-inspected API uses YuNet
five-point alignment and raw-BGR SFace 128-D embeddings. Historical similarity,
test-count, and security claims are REPORTED or UNVERIFIED unless explicitly
reproduced in the G0 evidence. The word "secure" in the title is a project name,
not a security assessment. See PROJECT_STATUS.md and
docs/gates/G0/G0_RECONCILIATION_REPORT.md for current evidence and limits.

Phase 1: Core Pipeline & Environment Setup
-----------------------------------------

Overview
--------
This project implements a secure authentication system using:
- Face Detection: OpenCV DNN (SSD)
- Feature Extraction: ArcFace ResNet100 (ONNX)
- Similarity: Cosine Similarity
- Backend: FastAPI (Python)
- Frontend: React (Planned Phase 3)

Environment Setup (using UV)
---------------------------
We use `uv` for fast package management.

Prerequisites:
- Python 3.10+
- uv (https://github.com/astral-sh/uv)

1. Initialize Project & Install Dependencies:
   ```bash
   # Initialize uv project if not already done (optional, if starting fresh)
   uv init

   # Create virtual environment
   uv venv

   # Activate environment
   # Windows:
   .venv\Scripts\activate
   # Linux/Mac:
   source .venv/bin/activate

   # Install dependencies
   uv pip install onnxruntime opencv-python-headless scikit-learn python-pptx fastapi uvicorn requests
   ```

2. Download Models:
   We have provided a script to download the necessary models.
   ```bash
   python scripts/download_models.py
   ```
   This will place the following in `models/`:
   - arcfaceresnet100-8.onnx
   - deploy.prototxt
   - res10_300x300_ssd_iter_140000.caffemodel

Running the Demo (Phase 1)
-------------------------
1. Place sample images in `samples/` (e.g., sample1.jpg, sample2.jpg).
   We have provided a placeholder `samples/README.txt` but you should add real images.

2. Run the comparison demo:
   ```bash
   python scripts/demo_phase1_onnx.py --img1 samples/sample1.jpg --img2 samples/sample2.jpg
   ```

   Authentication Logic:
   - Detects highest confidence face.
   - Crops & Preprocesses (112x112, normalized).
   - Extracts 512-d Embedding.
   - Computes Cosine Similarity.
   - Saves crops to `outputs/`.

Outputs
-------
- `outputs/` folder containing cropped faces and `embeddings.csv` (later phases).
- Console output showing similarity score.

Phase 1 Feature Update (2026-08-11)
-----------------------------------
`/enroll` now requires 3-5 images (Form field `user_id`, File field
`images[]`) and stores a single L2-normalized centroid embedding instead
of one raw embedding. `/verify` now returns Top-5 candidates, margin,
confidence, and an `authentication_decision` of MATCH/NO_MATCH/UNKNOWN
with a machine-readable `authentication_reason`, instead of a single
best-score MATCH/NO_MATCH verdict. See ARCHITECTURE.md for the full
pipeline and AUDIT_REPORT.md for what has and has not been verified —
this update has NOT yet been run against a live server; the pure-logic
unit tests pass (54/54) but end-to-end verification is still required
before treating this as production-ready. The known facial-alignment
discriminability limitation (see PROJECT_STATUS.md) is unchanged.

Next Steps
----------
- Verify this Phase 1 update end-to-end: `run_project.bat`, then exercise
  `/enroll` (3-5 real face photos) and `/verify` manually or via
  `pytest tests/test_enrollment.py tests/test_api.py -v`.
- Phase 2: Run the FastAPI server (`server/app.py`).
- Phase 3: Connect React Frontend.
