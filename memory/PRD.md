# Argov TrialLens: Stage 67 hosted acceptance (PRD / handoff)

## Original problem statement
STAGE 67 — ARGOV TRIALLENS ENTERPRISE SAAS HOSTED ACCEPTANCE. Create a NEW standalone Emergent application named Argov TrialLens from https://github.com/gnreddymailcpa-hub/argov-studio, branch triallens-stage67, commit 31aab20383ae5fb15343e12e689581b92bbf82a0. Import ONLY triallens/. Stages 67A–67J: setup, authentication with admin MFA, two isolated tenants (Championship, Partner-Test) with Owner/Analyst/Reviewer, managed AI policy with TL67_KILL_SWITCH=on and no provider credentials, Excel investigation (NewStudy.xlsx plus an unseen workbook), evidence and approval, Trust Centre, UX routes at 390/768/1440, security, final acceptance. Max 30 credits, zero paid AI, no deployment, no invitations. Do not silently modify app code; report corrections first.

User choices: report source corrections before applying them; use the built-in TrialLens auth and MFA; workbook at tests/NewStudy.xlsx.

## Architecture (as imported, unmodified)
- frontend/: Node http server (server.js) on 3000 serving index.html and workspace.html with CSP/HSTS headers
- backend/: FastAPI (server.py, security.py, triallens66.py) on 8001, MongoDB via MONGO_URL/DB_NAME
- Hosting config only: supervisor uvicorn gets `--env-file /app/backend/.env` because the source does not load .env

## Implemented (2026-12-28)
- 12/12 source files match the pinned commit (SHA-256)
- Generated secrets in backend/.env (never printed): admin password, TOTP, Fernet key; kill switch on
- Provisioned 6 synthetic accounts plus the admin. Passwords are in /app/memory/synthetic_accounts.json (chmod 600)
- tests/hosted_acceptance.py: 76/76 PASS against the hosted origin
- tests/make_unseen.py writes UnseenStudy.xlsx, UnseenStudy_malformed.xlsx and unseen_expected.json
- Browser flows and screenshots are saved in tests/screenshots/

## Corrective acceptance (2026-12-28) — commit e0591f6488c6f06908a0c8c0ebf9ee3a11790c14
- Imported server.py, workspace.html and verify.py byte-identical. All 12 files match the new commit
- Removed the temporary backend/ruff.toml. The wildcard-import lint errors are gone
- hosted_acceptance.py 81/81 PASS (adds the D1 view/approve/export checks and an index check). Offline verify.py PASS (D1, D2, D3, D4)
- Hosted browser checks: D2, D3 and D4 PASS (all 7 widths), retry after a failed submission PASS, independent approval and export SHA match PASS, partner-test isolation PASS
- New: D9 "What is the average age by arm?" returns the overall age without saying the by-arm split is unsupported
- New: D10 security.py has an unused `secrets` import (F401). Style-only ruff warnings remain (B008, C408, I001, UP)

## Final D9–D10 acceptance (2026-12-28): commit bc0f6fa9aa57e21b4da3c6c4e86b77fc4592129f
- Imported security.py, workspace.html and verify.py. All 12 files match the commit. Lint passes (pyflakes) with no suppression file
- D9 PASS: NewStudy age by arm gives North 32.5 and South 38.5. Missing ages are counted and excluded, a missing arm withholds the result, no arm field gives "unavailable", groups under 5 are withheld
- D10 PASS: unused import removed
- Offline verify.py PASS. Headache still 4 events in 3 of 12. Zero planning calls and no usage records
- Stage 67 closed. D1–D10 resolved. Real cloud AI remains BLOCKED

## Defect register (history; D1–D10 resolved in GitHub)
D1 Corrupted ciphertext returns HTTP 500 (server.py view: Fernet InvalidToken not handled)
D2 The "Review queries" button does not open the Data queries panel (duplicate id=queue)
D3 A question about an event that is absent (for example "migraine") returns age statistics instead of 0 or a refusal (workspace.html orchestrate/topics65)
D4 At 761–930 px there is no visible sign-out in the workspace (#reset is hidden)
D5 decide() approves on the stored digest without decrypting. Export still refuses an altered body
D6 Event-term detection accepts only aedecod/aeterm/eventterm, and only one event sheet is used
D7 Failed evidence submission leaves the Submit button disabled
D8 No indexes on reports(org,created), audit(org,at) or sessions.email

## Backlog
P0: Codex fixes D1–D4 in GitHub, then re-import and re-run hosted_acceptance.py
P1: production secrets in the platform secret store, a least-privilege DB user, TTL/backup verification
P2: live Qwen stays BLOCKED until separately authorised

## Next tasks
Wait for Codex source corrections. Do not deploy without approval.
