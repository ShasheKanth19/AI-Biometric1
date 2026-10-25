# G0 evidence for review

This directory preserves the G0 audit of source commit
`394a5a4d1b1c9f5c01764353026901c5283cfcdf`. The raw evidence artifacts remain
unchanged. A later, approved documentation-only follow-up on
`gate-G0-doc-corrections` updated `PROJECT_STATUS.md` and related status
documents from the Windows G0 evidence; this documentation review did not
change application code, production data, thresholds, tests, models, or
dependencies. Four synthetic `verify2.png` files are existing tracked
additions in inherited commit `729819f`; they were not altered by the review.

Start with:

- [G0_EVIDENCE.md](G0_EVIDENCE.md)
- [pytest_full_output.txt](pytest_full_output.txt)
- [PROJECT_STATUS_PROPOSAL.md](PROJECT_STATUS_PROPOSAL.md)
- [DOCUMENTATION_CONTRADICTIONS.csv](DOCUMENTATION_CONTRADICTIONS.csv)

The proposal was applied only as evidence-backed documentation corrections on
`gate-G0-doc-corrections`; see
`PROPOSED_DOCUMENTATION_CORRECTIONS.md`. G1–G6 remain unstarted. That approval
does not authorize database changes, threshold changes, research use of the
local records or sample image, or later gates.

The captured reports refer to the original cloud evidence directory and its
isolated checkout. Claims that Git status was clean and no repository files
changed describe the audit itself, before this evidence-only commit. The source
hashes refer to the audited commit, not this added directory.

The audit scripts are archived as executed, with machine-specific paths. Follow
the report's isolation instructions and adapt those paths in an external
evidence directory before reproducing; do not execute them in place here.
`build_report.py` also references the original uploaded plan location; its
preserved content is available as `MASTER_EXECUTION_PLAN_G0_G6.md`.

Only pseudonymous scalar reports, hashes, source/test metadata and audit scripts
are included. No images, raw embeddings, credentials, database files, model
weights, application auth logs or isolated checkout are included. Findings apply
to the cloud instance; the user's Windows database was not inspected.
