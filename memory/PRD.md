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

## Production readiness (2026-12-29)
- Patch /app/patches/triallens-stage72-production-readiness.patch (applies to b4ce1e0; 5 files; contains no credentials) and triallens-stage72-files.tar.gz
- Emergent's first deploy COPIES the preview DB into Atlas (no skip toggle found). Fresh-database options need support confirmation
- HSTS, CSP and frame-ancestors on the static frontend: not confirmed by the platform. Cache-Control is platform-managed (HTML no-cache)

## Production MFA enrolment (2026-12-29), LOCAL CHANGE (not yet in GitHub)
- server.py: POST /api/admin/mfa/start, /verify and /clear (admin only). The 32-character Base32 key is Fernet-encrypted in platform_settings key=mfa_enrolment, expires after 15 min, allows 5 tries, and is returned only after a correct code (no-store). The QR is an inline SVG. Audit events "login MFA enrolment …"
- index.html: a "Production MFA" admin tab (QR → code → masked key with Show/Copy, auto-clear after 2 min)
- requirements.txt: qrcode>=8,<9
- Stage 72A: added POST /api/admin/mfa/key (admin password re-check, counts towards the 5-try limit, audited, no-store). The UI has Start → Scan QR code / Manual setup (password → masked key with Show/Hide/Copy) → six-digit Verify → green success message; the key clears after 5 min. Each new start makes the earlier key invalid

## Deployment build fix (2026-12-29), LOCAL CHANGE (not yet in GitHub)
- Added frontend/build.js and changed the package.json build to "node --check server.js && node build.js". It writes a static build/ (/, /trust, /admin, /workspace, /welcome, /demo redirect, 404) with a meta CSP and no-referrer. The preview (server.js) is unchanged
- Still open for production: HSTS and frame-ancestors need edge headers. TL67_PUBLIC_ORIGIN (live) must be the production URL. Production then requires admin MFA plus a valid 32-character TL67_TOTP_SECRET (the current one is invalid, so the backend won't start)

## Stage 71D (2026-12-29): commit c17f4588fdea7d107811fc754e43980ef5b80aec
- Imported server.py, index.html and verify.py (all match GitHub). Lowercase, autocapitalize=none, duplicate messages, masked credential with Show/Hide/Copy, 60 s clearing, first login, password-only admin, welcome screen and 3 widths PASS. One disposable account was revoked. Offline verify PASS
- Minor: a bad username shows the browser's generic "Please match the requested format."; validation messages use the same purple as normal text. FIXED in b4ce1e00dff4c31e2550e4187f189e282dc38dee (specific message, red with ⚠, field highlighted, cleared on correction). Stage 71D CLOSED

## Stage 71C (2026-12-29): commit 5099c64f1e72c57c1d48c9acd4e484d274b1dc1f
- Imported index.html, welcome.html, server.js and welcome.py (all match GitHub; 16 files). The welcome wording is the exact clinical-study message with no Excel-only claim. Welcome, login, admin, trust, embedding protection and 3 widths PASS with a simulated app.emergent.sh parent. The real Emergent panel origin is unverified

## CPVIA welcome (2026-12-29): commit 0123d89a61cb5b9c295a002c4b85047d7f34f18d
- Imported server.js, welcome.html and welcome.py. All 16 files match GitHub. TL_CPVIA_WELCOME=on is in frontend/.env and in the supervisor frontend environment (preview hosting config)
- Only / with Sec-Fetch-Dest iframe and /welcome get frame-ancestors https://app.emergent.sh. /workspace, /admin and /trust keep 'none'. Offline welcome.py PASS. The simulated app.emergent.sh parent shows the welcome, and Open TrialLens opens sign-in in a new tab

## Admin console (2026-12-29): commit 0421c9dab9a1cbbd26277b370333b8cafc477563
- Imported server.py, index.html and verify.py. All 14 files match GitHub. Offline verify PASS. Hosted: admin signs in with password only; directory, organisation filter, search, add, revoke, history, AI refusal and 390 px layout PASS
- D71-1: Stage 67 accounts activated under older code keep `until`, so /api/members shows them as Pending (the status should check `invite`). FIXED in cce9cb8c76f2385d76747d83722c45f9e9b34798 and verified on the preview (Active, Pending, Expired and Revoked all correct)
- Note: cpvia.owner01@argov.ai is in org "cpvia-ai", not "cpvia-eat"

## Stage 71B final sync (2026-12-29): commit c7364e7131cd9b555d44513746388c282b9c52a6
- All 14 files match GitHub. The local change is superseded by the official TL71_SHARED_CPVIA_EAT setting, and the local flag TL71_SHARED_ADMIN_PASSWORD_ONLY is removed from .env
- Env: TL_ENVIRONMENT=shared, TL71_SHARED_CPVIA_EAT=on, TL71_TEMP_PASSWORD_LOGIN=on, TL_ADMIN_MFA_REQUIRED=false, TL71_SYNTHETIC_ONLY=yes, TL71_EAT_ORIGIN=the preview origin, TL67_KILL_SWITCH=on
- Offline access71 PASS (3 suites, including production MFA). hosted_71b 54/55 (the fail is the platform proxy rewriting the cookie to SameSite=None)

## Stage 71B (2026-12-29): commit 12c38c113cbc97a224fd44cdea6cb3e2e9c6e0b8 + LOCAL CHANGE (not yet in GitHub)
- The 502 was resolved: startup failed because the saved TOTP secret was invalid (29 characters)
- The owner approved removing admin MFA for EAT. Local change in security.py (shared_eat_password_only) and server.py (TOTP length checked only when MFA is on)
- Env: TL_ENVIRONMENT=shared, TL_ADMIN_MFA_REQUIRED=false, TL71_SHARED_ADMIN_PASSWORD_ONLY=on, TL71_TEMP_PASSWORD_LOGIN=on, TL67_KILL_SWITCH=on, TL67_ADMIN_EMAIL=traillens.admin@argov.ai
- Production, unset environment, MFA true, flag off or kill switch off all mean MFA is required (checked offline)
- tests/hosted_71b.py 54/55 (the 1 fail is the platform proxy rewriting the cookie to SameSite=None). UI admin creation and tester first login at 390 px PASS. Offline access71, landing and verify PASS
- All tmp.* accounts revoked. Audit kept

## Stage 70 workspace (2026-12-28): commit da63f503bf565f404e57d158b1c913386139467d (health still 68)
- Imported triallens/. All 13 GitHub blobs match. Offline landing.py and verify.py PASS (including the Stage 70 checks)
- Hosted: NewStudy shows 3/12 (North 2/6, South 1/6). The unseen Stage70_Unseen.xlsx shows 12/22 with arms and colours correct. Drill-down, Rate/People toggle, trace, activity ("Local analysis · no cloud inference"), queries, duplicate-ID hold, the revised workbook, approval, exact export and isolation all PASS. No overflow at 390/768/1440
- Minor: S70-1 the "How the count was built" heading appeared twice in the trace modal. Fixed in cf7e14a050b13689f8ecdb0db74d77adce975b08 and verified on preview (13/13 blobs match)

## Landing redesign (2026-12-28): commit 7f1dcbd66499d8aa0250bbe6d4358e9a7966643d
- Imported frontend/index.html and tests/landing.py. All 13 GitHub blobs match. Security headers unchanged
- Offline landing.py and verify.py PASS. Hosted: landing at 390/768/1440, standard sign-in, invitation acceptance (temporary account removed), admin MFA with a wrong code refused, the example card, the guide and the Trust Centre all PASS
- Note: the "How it works" link is hidden in the 390 px header (the guide is still reachable at larger widths)

## Stage 68 corrective (2026-12-28): commit 0f759e27512487a4c6e2c885cfc9e9e239e3f1cc
- Imported triallens66.py, index.html and verify.py. All 12 GitHub blobs match. Lint passes. Health returns 68. Kill switch on
- S68-1 PASS: the admin page shows "Cloud planning is blocked by the kill switch. Local analysis remains available."
- S68-2 PASS (offline): requests ask for usage; only an explicit numeric zero cost is accepted. Missing, null, false, string, underflow, positive and negative values are refused
- Direct access PASS. Embedding blocked by frame-ancestors 'none' PASS. Security policy unchanged
- Zero planning attempts and no provider keys. Live inference still BLOCKED

## Stage 68 (2026-12-28): commit 48c3072c7e4b6fa102ec1d295f9c65bd894f52b3 (rollback bc0f6fa)
- All 12 files match the GitHub blobs. Health returns 68. Kill switch on. Offline verify.py PASS, including both intercepted Qwen adapters and the two-pass plan
- hosted_acceptance.py 81/81. Hosted UI: NewStudy (headache 4 events in 3 of 12) and the ADAE/ADSL case (6 events in 5 of 16)
- Executive and scientific report sections PASS. Exact export PASS. Tenant isolation PASS. Trust Centre PASS. Admin refuses to enable cloud planning PASS. Layouts at 390/768/1440 PASS
- Provider readiness: OpenRouter has no Qwen :free model (14 free IDs, none Qwen) → BLOCKED. Cloudflare Workers Free lists @cf/qwen/qwen3.8-27b, but it needs the user's own dedicated free account → BLOCKED
- New: S68-1 the admin refusal shows a generic "Conflict" message. S68-2 the OpenRouter cost guard allows the request when usage.cost is missing

## Stage 67 final D9–D10 acceptance (2026-12-28): commit bc0f6fa9aa57e21b4da3c6c4e86b77fc4592129f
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
