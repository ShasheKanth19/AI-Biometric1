# Agent Progress

## G0 reconciliation checkpoint — 2026-10-23

- **VERIFIED:** Windows checkout pipeline uses YuNet five-point alignment and raw-BGR SFace 128-D embeddings (`sface_5pt_aligned_raw_bgr_v1`); synthetic isolated execution was deterministic. No threshold changes were made.
- **VERIFIED:** read-only Windows database inventory has 12 template rows (9 compatible active 128-D, 3 legacy 512-D), with an exact duplicate pair. This does not establish a unique-person count. Consent/provenance remain unresolved; no records were used in experiments.
- **VERIFIED:** Windows isolated runner reported 72 collected, 69 selected/passed, 0 failed, 0 skipped, and 3 deselected/not run because the relevant tests open `samples/face1.png`. The deselections are BLOCKED by unresolved provenance/consent, not passes or ordinary skips.
- **VERIFIED separately:** the cloud G0 report for a different checkout/commit reported 67 collected, 64 passed, 0 failed, 3 skipped. These counts are not combined with the Windows result.
- **REPORTED:** the older 72/72 result and synthetic HTTP score tables exist in historical project notes, but G0 lacks their raw runner output/metadata and independent-session provenance; they are not reproduced research results.
- **G0 reconciliation closed:** documentation-only corrections were applied on
  `gate-G0-doc-corrections`; provenance and consent remain unresolved.
  The four synthetic `verify2.png` files are inherited tracked additions in
  commit `729819f`; their binary content and the G0 evidence files were not
  altered during this documentation review. No app code, tests, database,
  models, thresholds or dependencies were modified in this correction task.

## Current bounded development work

The reproduced zero-byte `/verify` HTTP 500 was corrected at the request
boundary: empty uploads now receive HTTP 400 `Empty image upload`; malformed
non-empty uploads retain HTTP 400 `Invalid image`. Focused synthetic tests
passed 3/3. The isolated safe suite passed 70 tests with 3 deselected/not run
because they use `samples/face1.png`; this is a separate post-G0 development
run, not a replacement for G0's 69-pass evidence. Data provenance and consent
remain unresolved; do not use original records or `samples/face1.png`. G1
requires separate approval. Do not push or merge.

## G1 copy-only integrity review — 2026-10-23

- **VERIFIED:** a hash-identical isolated database copy has 12 rows: 9
  declared-compatible active 128-D templates, 3 legacy/inactive templates, no
  invalid vectors, and one exact duplicate pair. No identities or embeddings
  were exported.
- **UNKNOWN/BLOCKED:** the schema lacks model-binary hash, enrollment-image
  count, and quality-summary metadata. Dimension does not establish provenance;
  all template provenance remains unknown. The duplicate cause is not inferred.
- **VERIFIED:** `scripts/template_integrity.py` opens its target SQLite database
  read-only and produces aggregate-only reports. Its synthetic fixture covers
  compatible, incompatible, malformed, legacy, missing-metadata, and duplicate
  records; 1 test passed.
- No remediation, migration, merge, deletion, schema change, threshold change,
  or production-database write was performed. G1 is awaiting review; do not
  begin G2.

## Frontend modernization and local administrator boundary — 2026-10-25

- **IMPLEMENTED:** replaced the CDN React/Tailwind prototype with a build-free,
  responsive HTML/CSS/JavaScript operations UI. It covers administrator login,
  overview, exact 3/4/5-image enrollment, verification, registry, activity,
  inline quality feedback, and explicit camera cleanup.
- **IMPLEMENTED:** added process-local HttpOnly sessions, authorization on
  sensitive routes, bootstrap-only first-admin creation, a five-failure/
  five-minute process-local login throttle, PBKDF2-HMAC-SHA256 password hashes,
  legacy-hash upgrade, and host-only password-reset CLI.
- **UNCHANGED:** YuNet/SFace models, preprocessing, 128-D template contract,
  decision thresholds, and production biometric records. Camera capture is
  explicitly labeled as not liveness/PAD.
- **VERIFIED:** full isolated engineering suite reported 87 passed, 0 failed,
  0 skipped, and 0 deselected, with two FastAPI startup-event deprecation
  warnings. The original database SHA-256 remained
  `E0E42640ECEF931D055F0A9BB54A46F9A26BC0CD0BA446F763BC3DE2A5630841`.
- **LIVE CHECK:** isolated first-admin login, session restoration, dashboard,
  navigation, and enrollment file selection/preview rendered correctly. The
  temporary browser/server runner timed out before a reliable live quality
  round trip; authenticated API and frontend-contract behavior are covered by
  automated tests. A separate authenticated real-model `/check-image` smoke
  test returned HTTP 200/PASS for a repository synthetic fixture (quality 92,
  one face, landmark score 0.9454, aligned 112 x 112). Hardware camera capture
  remains a device/browser manual check.
- **BOUNDARY:** the original database and `samples/face1.png` were not used.
  This work does not establish biometric accuracy and does not begin G2. No
  commit, push, or merge was performed.
