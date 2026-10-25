# Architecture

## Runtime shape

The project is one local FastAPI process with a static, build-free browser UI
and a SQLite store. `server/app.py` serves `frontend/index.html`,
`frontend/styles.css`, and `frontend/app.js` from the same origin as the API.
No frontend framework, CDN asset, or separate Node build is required.

```text
Browser UI
  |-- HttpOnly administrator session cookie
  |-- multipart image requests
  v
FastAPI request/authentication boundary
  |-- image-quality and biometric pipeline
  |-- deterministic decision engine
  |-- allowlisted activity reader
  v
SQLite templates/admins + local JSONL activity log
```

## Authentication and authorization

`server/auth.py` owns opaque, process-local administrator sessions. The browser
holds the raw session value only in an HttpOnly, SameSite=Strict cookie; the
server holds only its SHA-256 digest. Sessions expire after eight hours and are
lost on restart.

`/register_admin` is a bootstrap endpoint and rejects requests after the first
administrator exists. `/login` applies a process-local five-failure/five-minute
throttle per client and username. Passwords are stored as per-password salted
PBKDF2-HMAC-SHA256 hashes with 600,000 iterations. A valid legacy salted-SHA256
login is upgraded in place. Sensitive biometric and registry routes use the
`require_admin` dependency.

Host-authorized recovery is intentionally outside the browser:
`scripts/reset_admin_password.py` prompts locally and resets an existing
administrator only. It neither creates accounts nor sends secrets by email.

## Enrollment pipeline

```text
exactly 3, 4, or 5 images (multipart field: images)
  -> decode and image-quality assessment
  -> YuNet five-point face detection
  -> 112 x 112 similarity alignment
  -> raw-BGR float32 NCHW SFace inference
  -> 128-D L2 validation
  -> normalized centroid
  -> SQLite template tagged with model/dimension/pipeline metadata
```

The browser's `/check-image` call is advisory feedback. `/enroll` reruns the
authoritative gates and performs the only template write. Exact duplicate input
frames are rejected in the browser, but the backend remains authoritative.

## Verification pipeline

```text
one image (multipart field: image)
  -> the same quality, YuNet, alignment, and SFace path
  -> compatible ACTIVE-template filter
  -> Top-K similarity and margin
  -> deterministic evidence score
  -> MATCH / NO_MATCH / UNKNOWN
```

Compatibility requires matching model name, 128-D dimension, pipeline version,
and ACTIVE status. Dimension alone is insufficient. When fewer than two
compatible candidates are available, margin evidence is unavailable and the
secure result is `UNKNOWN_INSUFFICIENT_ACTIVE_TEMPLATES`.

Decision ordering in `server/decision_engine.py` remains:

```text
no enrolled users                  -> NO_MATCH / NO_ENROLLED_USERS
similarity below threshold         -> NO_MATCH / NO_MATCH_BELOW_SIMILARITY_THRESHOLD
margin below threshold             -> UNKNOWN  / UNKNOWN_LOW_MARGIN
evidence score below low boundary  -> UNKNOWN  / UNKNOWN_LOW_CONFIDENCE
evidence score at/above high       -> MATCH    / MATCH_HIGH_CONFIDENCE
otherwise                          -> MATCH    / MATCH_ACCEPTED
```

The evidence score combines bounded similarity, normalized margin, and image
quality. It is not a calibrated probability. Thresholds, preprocessing, model
files, and template semantics were not changed by the frontend modernization.

## Camera lifecycle

The browser calls `getUserMedia()` only after an explicit operator action.
Captured frames become in-memory JPEG `File` objects and enter the same
`FormData` path as uploaded files. A captured frame is sent once to
`/check-image` for quality feedback, and the final enrollment or verification
request is sent only after explicit submission. The app stops every media track
when the camera closes, when navigation occurs, on logout, when the document
becomes hidden, and before unload. Frames are never streamed continuously, and
camera capture must not be described as liveness detection.

## Operational data boundaries

`BIOMETRIC_DB_PATH` and `BIOMETRIC_LOG_PATH` can redirect the database and
activity log for isolated tests. Defaults remain the project's local output
paths. The application log reader returns an allowlisted summary rather than
arbitrary log content.

The original Windows database and `samples/face1.png` remain excluded from
experiments because provenance and consent are unresolved. Template encryption
at rest, liveness/PAD, distributed sessions, distributed rate limiting, and
TLS termination remain out of scope.
