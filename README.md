# Sentinel ID biometric authentication

Sentinel ID is a local FastAPI application for administrator-controlled face
enrollment and verification. The browser UI and API are served from the same
localhost origin. Biometric images are processed by the local backend; the
frontend does not upload them to a third-party service.

The active recognition contract is deliberately unchanged by the frontend
modernization:

- OpenCV SSD image-quality face count and area checks
- YuNet five-point landmark detection and 112 x 112 alignment
- SFace `opencv_sface_2021dec` embeddings
- 128-dimensional L2-normalized templates
- pipeline version `sface_5pt_aligned_raw_bgr_v1`

Camera capture is an input method, not liveness or presentation-attack
detection. The confidence field returned by verification is a deterministic
evidence score, not a calibrated probability.

## Start on Windows

From this directory, run:

```bat
run_project.bat
```

The launcher creates `.venv` if necessary, installs dependencies only when the
environment is incomplete, checks the model files, and serves the application
at `http://127.0.0.1:8000`. Set `BIOMETRIC_NO_BROWSER=1` to suppress automatic
browser launch or `BIOMETRIC_NO_PAUSE=1` for non-interactive use.

On the first run, the login screen creates the first local administrator. New
passwords require at least 12 characters with upper-case, lower-case, and
numeric characters. Later visits restore an unexpired process-local session
through an HttpOnly, SameSite=Strict cookie. Restarting the server invalidates
all sessions.

## Local administrator recovery

There is no email recovery service. An authorized operator with host access
must stop the server and run:

```bat
.venv\Scripts\python.exe scripts\reset_admin_password.py --username YOUR_ADMIN
```

The script prompts twice without placing the new password on the command line.
Restart the application after the reset.

## Enrollment, verification, and camera use

Enrollment accepts exactly the selected set of 3, 4, or 5 distinct JPG/PNG
images. Uploaded and camera-captured images use the same multipart fields and
backend quality, alignment, and embedding path. A verification request accepts
one image. Only a backend `MATCH` response reveals the accepted identity.

The browser requests camera permission only after the operator opens the camera
dialog and selects **Open camera**. A captured frame is sent once to
`/check-image` for quality feedback; enrollment or verification is sent only
after the operator submits that workflow. Tracks are stopped on dialog close,
page navigation, logout, tab hiding, and page unload. Frames are never streamed
continuously. Camera APIs require localhost or HTTPS in supported browsers.

## Security boundaries

- `/check-image`, `/enroll`, `/verify`, `/users`, `/system-info`, and
  `/activity` require an administrator session.
- The first-admin endpoint is disabled after one administrator exists.
- Passwords use PBKDF2-HMAC-SHA256 with a per-password salt and 600,000
  iterations; a successful legacy login upgrades the stored hash.
- Login throttling is process-local: five failures in five minutes per client
  and username. It is not a distributed lockout system.
- The server binds to loopback by default. TLS and reverse-proxy deployment are
  separate operational responsibilities.

Biometric templates remain unencrypted in SQLite. Liveness/PAD, encryption at
rest, distributed sessions, and distributed rate limiting are not implemented.

## Tests

```bat
.venv\Scripts\python.exe -m pytest tests\ -v -p no:cacheprovider
```

The current engineering suite uses isolated temporary databases and synthetic
fixtures. It does not establish biometric accuracy, FAR/FRR, ROC/EER, liveness,
or research validity.

## Data and research boundary

The provenance and consent status of the original Windows database and
`samples/face1.png` remain unresolved. Do not use those records or that sample
for development experiments or research claims. G0/G1 evidence and research
gate status are recorded under `docs/gates/` and in
`RESEARCH_EXECUTION_STATE.md`.

See `ARCHITECTURE.md` for component and request-flow details and
`docs/FRONTEND_MODERNIZATION.md` for the implementation hand-back.
