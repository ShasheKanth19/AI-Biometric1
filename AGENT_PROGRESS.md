# Agent Progress

## G0 reconciliation checkpoint — 2026-10-23

- **VERIFIED:** Windows checkout pipeline uses YuNet five-point alignment and raw-BGR SFace 128-D embeddings (`sface_5pt_aligned_raw_bgr_v1`); synthetic isolated execution was deterministic. No threshold changes were made.
- **VERIFIED:** read-only Windows database inventory has 12 template rows (9 compatible active 128-D, 3 legacy 512-D), with an exact duplicate pair. This does not establish a unique-person count. Consent/provenance remain unresolved; no records were used in experiments.
- **VERIFIED:** Windows isolated runner reported 72 collected, 69 selected/passed, 0 failed, 0 skipped, and 3 deselected/not run because the relevant tests open `samples/face1.png`. The deselections are BLOCKED by unresolved provenance/consent, not passes or ordinary skips.
- **VERIFIED separately:** the cloud G0 report for a different checkout/commit reported 67 collected, 64 passed, 0 failed, 3 skipped. These counts are not combined with the Windows result.
- **REPORTED:** the older 72/72 result and synthetic HTTP score tables exist in historical project notes, but G0 lacks their raw runner output/metadata and independent-session provenance; they are not reproduced research results.
- Documentation-only corrections were applied on `gate-G0-doc-corrections`. The four pre-existing untracked synthetic `verify2.png` files and G0 evidence files were preserved. No app code, tests, database, images, models, thresholds or dependencies were modified in this correction task.

## Stop point

G0 documentation corrections only. Data provenance and consent remain unresolved; do not use original records or `samples/face1.png`. G1 requires separate approval. Do not push or merge.
