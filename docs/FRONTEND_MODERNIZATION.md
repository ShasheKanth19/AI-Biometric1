# Frontend modernization hand-back

Date: 2026-10-25 (Asia/Calcutta)

Status: implementation complete and uncommitted; manual hardware-camera check
remains. This is an engineering hand-back, not a research result and not a G2
artifact.

## Before and after

Before, `frontend/index.html` contained the UI, behavior, and third-party CDN
dependencies in one React/Babel/Tailwind prototype. Login controlled only
browser state; sensitive API routes did not enforce an administrator session.
Enrollment had limited capture guidance and the launcher exercised an
unresolved-provenance sample.

After, the frontend is split into semantic HTML, local CSS, and local
JavaScript with no CDN or build step. The interface has a responsive operations
shell, clear status/result states, an exact 3/4/5 enrollment workflow, one-image
verification, registry and activity views, camera capture, and actionable
quality guidance. Authentication is enforced at the backend boundary.

## Gate record

| Gate | Result | Evidence |
|---|---|---|
| A — audit | Complete | Current UI, API fields, recognition contract, auth gaps, startup flow, and data boundaries were inspected before changes. |
| B — direction | Complete | Dark, high-contrast local operations console; responsive sidebar; existing visual assets were insufficient, so no generated imagery was required. |
| C — architecture | Complete | Build-free `index.html` + `styles.css` + `app.js`, same-origin API wrapper, shared camera modal and shared quality feedback. |
| D — foundation | Complete | Design tokens, typography, buttons, fields, badges, surfaces, tables, focus styles, loading states, and reduced-motion support. |
| E — shell | Complete | Login/bootstrap, overview, enrollment, verification, registry, activity, and mobile navigation. |
| F — biometric UI | Complete in code | File and camera inputs converge on the same `File`/`FormData` path; enrollment uses `user_id` plus repeated `images`; verification uses `image`. |
| G — security/recovery | Complete within local scope | HttpOnly sessions, protected routes, bootstrap-only registration, PBKDF2, legacy upgrade, login throttle, generic login failure, and host-only reset CLI. |
| H — backend integration | Complete | Existing image-quality, YuNet, SFace, template, and decision contracts are reused without model, threshold, or preprocessing changes. |
| I — validation | Automated complete; live partial | 87 tests passed. Desktop login/dashboard/navigation and upload preview were inspected live. Hardware camera and a browser-level live quality round trip remain manual checks. |

## API integration contract

- `POST /register_admin`: first administrator only; JSON `username`, `password`.
- `POST /login`: issues the HttpOnly session cookie.
- `GET /auth/status`: returns session and bootstrap state without exposing a
  credential or token.
- `POST /logout`: deletes the current session.
- `POST /check-image`: authenticated multipart field `image`; advisory quality
  and alignment feedback.
- `POST /enroll`: authenticated `user_id` plus 3–5 repeated `images` parts.
- `POST /verify`: authenticated multipart field `image`; backend decision is
  authoritative.
- `GET /users`, `DELETE /users/{user_id}`, `GET /system-info`, and
  `GET /activity`: authenticated administration views/actions.
- `GET /recovery-info`: describes the local host recovery method only.

The frontend shows an identity only when `authentication_decision == "MATCH"`.
`NO_MATCH` and `UNKNOWN` do not reveal a candidate identity. Similarity,
margin, quality, and evidence confidence are labeled separately; confidence is
not described as probability.

## Camera and privacy behavior

Camera permission is requested only after an explicit click. The chosen input
is previewed locally and converted to a JPEG `File` after capture. One frame is
sent to `/check-image` for quality feedback; the enrollment or verification
request is sent only after explicit submission. Tracks are stopped on close,
navigation, logout, visibility loss, and unload. Switching between front and
rear cameras restarts the stream cleanly where multiple video inputs exist.

Camera capture is not liveness or spoof detection. No such claim is made.

## Security notes

- PBKDF2-HMAC-SHA256: 600,000 iterations and a random per-password salt.
- Legacy salted-SHA256 hashes upgrade only after a correct password.
- Session records and login-failure counters are in process memory; restart
  clears both.
- The raw session token is not stored server-side or in JavaScript-accessible
  browser storage.
- CORS is limited to the two local application origins and the launcher binds
  to `127.0.0.1`.
- The reset utility accepts only an existing username and prompts for the
  password with `getpass`.

Remaining limitations include unencrypted templates, no liveness/PAD, no TLS
termination, and no distributed session or rate-limit store.

## Validation evidence

Automated command:

```bat
.venv\Scripts\python.exe -m pytest tests\ -v -p no:cacheprovider --basetemp C:\AI-Biometric\frontend-modernization-full-final
```

Result: **87 passed, 0 failed, 0 skipped, 0 deselected, 2 warnings** in 44.82
seconds. The two warnings are FastAPI `on_event` deprecations; they are not test
failures.

One preceding invocation used a nested `--basetemp` after its parent directory
had been removed and reported 32 fixture setup errors (`FileNotFoundError`). No
affected test body ran in that invocation. Repeating the unchanged suite with
the valid direct path above produced the authoritative passing result.

Additional checks:

- `node --check frontend/app.js`: passed.
- Python compile check for changed Python modules: passed.
- Desktop live render: passed for login, recovery dialog, authenticated
  dashboard, navigation, and enrollment file selection/preview.
- Browser console: no application error was observed during successful login
  and dashboard loading.
- Browser-level quality round trip: not established because the temporary
  preview command expired during the automation wait. The UI displayed its
  local-server-unavailable recovery message as designed.
- Isolated real-model API smoke: authenticated `/check-image` returned HTTP
  200/PASS for a repository synthetic fixture, with quality score 92, one face,
  landmark score 0.9454, and 112 x 112 aligned output. This is pipeline
  execution evidence, not accuracy evidence.
- Hardware camera capture: not exercised in the automation environment; device
  permission denial/unavailability paths and cleanup are covered by code and
  static contract tests, but a real-device pass remains required.

The production database SHA-256 was recorded before and after the automated
suite as
`E0E42640ECEF931D055F0A9BB54A46F9A26BC0CD0BA446F763BC3DE2A5630841`.
Tests used temporary databases and synthetic fixtures. The original database
and `samples/face1.png` were not used.

## Remaining manual checks

1. On the intended Windows browser/device, allow and deny camera permission and
   confirm the guidance text.
2. Capture one enrollment frame, switch cameras if available, close the modal,
   and confirm the camera indicator turns off after every exit path.
3. With an authorized development image only, confirm the live quality response
   and final enrollment/verification result presentation.
4. Run a keyboard-only and screen-reader smoke check in the target browser.

No commit, push, merge, research evaluation, model change, threshold change,
or production database write was performed.
