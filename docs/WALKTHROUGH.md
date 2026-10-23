# AI Biometric Authentication System - Project Walkthrough

> **HISTORICAL DOCUMENT — NOT A CURRENT SYSTEM GUIDE.** The pipeline,
> preprocessing, password-security, and test/accuracy statements below describe
> earlier project state and are not verified as current. G0 verified the
> current API pipeline as YuNet five-point alignment plus raw-BGR SFace 128-D
> embeddings. Earlier ArcFace/512-D/letterbox and score claims are REPORTED or
> UNVERIFIED, not current facts. The “secure” salted single-SHA-256 wording is
> unsupported. See `PROJECT_STATUS.md` and `docs/gates/G0/G0_RECONCILIATION_REPORT.md`.

## 📌 Executive Summary
This document provides a comprehensive walkthrough of the **AI-Based Biometric Authentication System**, detailing how the core facial pattern matching pipeline works, the reason for past similarity score variations, how accuracy and precision were upgraded, and step-by-step instructions to test and verify the application end-to-end.

---

## 🛠️ Architecture & Pipeline Overview

- **Face Detector:** OpenCV DNN (SSD)
- **Face Preprocessing:** Aspect-Ratio Preserving Letterbox Padding (112x112 canvas)
- **Feature Extraction:** ArcFace ResNet-100 ONNX Model (512-d L2-Normalized Embedding)
- **Similarity Metric:** Cosine Similarity ($S = \mathbf{e}_{query} \cdot \mathbf{e}_{db}$)
- **Threshold:** `0.60` (High Precision Match)
- **Database:** SQLite (`outputs/embeddings.db`)

---

## 🔬 Explanation: Why Scores Were High for Non-Enrolled Users & How We Fixed It

### 1. The Issue: Facial Geometry Distortion
When face crops were forcibly stretched via `cv2.resize(face, (112, 112))`, aspect ratio distortion altered facial proportions (eye distance, jaw shape, nose width). Unrelated faces appeared artificially similar in feature space.

### 2. The Solution: Aspect-Ratio Preserving Letterbox Padding
We updated `preprocess_face` in `scripts/utils.py`:
- Face images are scaled proportionally so the largest side fits 112 pixels.
- The resized face is centered on a 112x112 canvas filled with neutral gray `(127, 127, 127)`.
- Facial geometry ratios remain 100% accurate.

### 3. Precision Threshold Tuning
- **Old Threshold:** `0.50` (Permissive)
- **New Threshold:** `0.60` in `server/app.py`
- **Enrolled Same Person Score:** `0.70 - 0.95+`
- **Non-Enrolled / Different Person Score:** `< 0.45`

---

## 🔐 System Features & Workflow

### 1. Administrator Authentication Gate
- **Admin Registration:** Requires password length ≥ 8 characters.
- **Salted SHA-256 Hashing:** Passwords stored securely in SQLite `admins` table.
- **Authentication Check:** Unauthenticated requests are rejected with HTTP 401.

### 2. Biometric Enrollment & Verification
- **Enrollment:** Computes 512-d vector and stores in database.
- **Verification:** Computes similarity score against enrolled database and outputs `MATCH` (Access Granted) or `NO_MATCH` (Access Denied).

---

## 🧪 Step-by-Step Verification Guide

1. **Start the Application:**
   ```cmd
   cd c:\AI-Biometric\biometric_auth
   run_project.bat
   ```
2. **Register/Login Admin:**
   - Go to `http://127.0.0.1:8000`.
   - Register a new Admin (password ≥ 8 chars) and log in.
3. **Enroll User:**
   - Go to **Enroll** tab, enter User ID (e.g. `Person_A`), upload image, and enroll.
4. **Verify Same User (True Match):**
   - Upload another photo of `Person_A`. Score will be > `0.60` -> `MATCH` (Access Granted).
5. **Verify Non-Enrolled User (False Acceptance Test):**
   - Upload a photo of an unenrolled person. Score will be < `0.60` -> `NO_MATCH` (Access Denied).

---

## 🆕 Phase 1 Feature Update (2026-08-11)

Steps 3 and 4 above are now different in practice:

- **Enroll** now takes 3-5 photos per user (not 1) and stores a centroid
  embedding. Fewer than 3 usable photos -> enrollment fails, nothing is
  written to the database.
- **Verify** no longer returns a single `score`/`verdict`. It returns
  `authentication_decision` (`MATCH` / `NO_MATCH` / `UNKNOWN`) with
  `authentication_reason`, plus `top5_candidates`, `margin_score`,
  `confidence_score`, and `latency_ms`. `UNKNOWN` means the top match is
  plausible but not confidently distinguishable from the next-closest
  candidate — this is a new, intentionally cautious outcome, not a bug.

See `ARCHITECTURE.md` for the full pipeline diagram and exact formulas,
and `AUDIT_REPORT.md` for test results and the still-open facial-alignment
limitation that affects how meaningful these scores are in practice.
