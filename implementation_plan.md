# Implementation Plan - AI-Based Biometric Authentication MVP

> **HISTORICAL PLAN — NOT A CURRENT STATUS OR EXECUTION AUTHORIZATION.**
> Its ArcFace references, phase-completion assertions, and proposed tasks do
> not describe the current API pipeline. Current G0 evidence identifies YuNet
> alignment plus raw-BGR SFace 128-D inference. Historical scores and test
> counts are REPORTED/UNVERIFIED unless independently reproduced. G1 and later
> work require separate user approval; see `PROJECT_STATUS.md`.

This plan outlines the steps to complete the Minimum Viable Product (MVP) for the Biometric Authentication System. We have completed Phase 0 (Setup) and Phase 1 (Core Pipeline). We will now proceed with Phase 2 (Backend), Phase 3 (Frontend), and Final Packaging.

## Current Status
- **Phase 0 & 1 Completed**:
    - Project structure created.
    - Model download script prepared (`scripts/download_models.py`).
    - Core Util library (`scripts/utils.py`) with Face Detection (OpenCV DNN) and Embedding (ArcFace).
    - CLI Demo (`scripts/demo_phase1_onnx.py`) functioning.

## Remaining Phases

### Phase 2: Enhanced Backend API (FastAPI)
**Goal**: Create a robust REST API to serve the frontend.
**Enhancements**:
- **SQLite Database**: fully integrated for persistent user storage.
- **New Endpoints**:
    - `GET /users`: List all enrolled users (with base64 thumbnails).
    - `POST /delete`: Remove a user (useful for testing).
- **Error Handling**: proper HTTP status codes for "No face detected" or "Multiple faces found" (security feature).

**Tasks**:
1.  Create `server/database_utils.py`: Helper functions for SQLite (init db, insert user, get all users, delete user).
2.  Create `server/app.py`: FastAPI application using `uvicorn`.
    -   Startup event: Load models once.
    -   `POST /enroll`: Detect -> Embed -> Save to DB.
    -   `POST /verify`: Detect -> Embed -> Cosine Similarity Search -> Return Verdict.
    -   `GET /users`: Return specific user info.
    -   `DELETE /users/{user_id}`: Cleanup.

### Phase 3: Modern React Frontend
**Goal**: A professional-looking UI for interaction.
**Enhancements**:
- **Dashboard**: View enrolled users in a grid.
- **Real-time Feedback**: Show similarity scores with a progress bar/meter.
- **Design**: Clean, modern aesthetics (Dark mode preferred).

**Tasks**:
1.  Setup Vite React project (instructions provided for user to run).
2.  Create Components:
    -   `Navbar`: Navigation.
    -   `EnrollmentForm`: Webcams support (optional but better) or File Upload. *Sticking to File Upload for MVP reliability.*
    -   `VerificationPanel`: Upload image -> Show result card.
    -   `UserGallery`: Grid of enrolled faces.
3.  Integration: Connect to `http://localhost:8000`.

### Phase 4 & 5: Validation & Run Guide
**Goal**: Ensure the user can run it end-to-end.
**Tasks**:
1.  Create `run_project.bat` (Windows) or `run_project.sh` to launch Backend and Frontend easily.
2.  Update `README.md` with strict "How to Run" guide using `uv`.

## User Action Required
- Install `uv` if not installed: `powershell -c "irm https://astral.sh/uv/install.ps1 | iex"`
- Execute the upcoming code blocks to generate the server and frontend files.
