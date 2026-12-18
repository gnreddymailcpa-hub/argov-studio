# Stage 51 · Phase A assessment (target 2f88d55)

Workspace is at 0e6b843 plus local lint markers. Nothing imported or changed.

## Source differences (target `emergent/`, 311 files)
- 9 new: core/releases.py, pages/Releases.jsx, tests/test_stage49.py, tests/release_controls.cjs, STAGE49_ACCEPTANCE.md, STAGE50_ASSESSMENT.md, launch/assessment50.py, journey50.py, test_assessment50.py
- 11 changed: core/db.py, governance.py, instructions.py, models.py, routes/governance_api.py, studio.py, studio_ui/costs.js, App.css, pages/Reviews.jsx, pilot/README.md, pilot/source.json
- 11 local-only: comment-only `# noqa` markers in test_stage37, 39–48
- .gitignore: platform root file differs; keep it, add target's backups/ and *.json.gz lines
- requirements.txt and package.json unchanged
- platform_settings unique `key` index already exists with no duplicates, so no migration risk
- ARGOV_MODELS is empty, so the release panel should show no eligible profiles

## Test-only dependencies (isolated drill dir, not app manifests)
esbuild (Node), Python Playwright, Chromium (present), PG15 binaries (present), separate drill user and venv

## Manifest check (Argov-next-steps.md, baseline 2197241, 207 files)
- Target handoff matches all 207 hashes.
- Current /app matches 183. Missing 4: releases.py, Releases.jsx, test_stage49.py, release_controls.cjs.
- Differ 20: 9 Stage 49 app files plus 11 tests with local noqa markers.
- No unlisted files in core, routes, studio_ui, scripts or frontend/src.
- Settings by name: ARGOV_MODELS absent; ARGOV_PRIVATE_* absent; STUDIO_FRAME_ANCESTORS, STAGING_ALLOWED_EMAILS, SUPER_ADMIN_EMAIL, MFA_ENCRYPTION_KEY, MFA_SESSION_SECRET, STAGING_AI_BUDGET_USD and CLERK_SECRET_KEY set.

## Carried defects (not fixed in target)
- Forget-all missing for non-admins
- "undefined" in chat message box
