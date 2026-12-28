# Argov TrialLens | Stage 67

Create a NEW independent Emergent project. Do not overwrite Argov Studio, reuse its database, send invitations, incur charges or deploy publicly during acceptance. Import backend and frontend at the project root. Keep tests outside the web root.

## Runtime

- Python 3.12. Install backend/requirements.txt. Run from backend with uvicorn server:app --host 0.0.0.0 --port 8001. Use a dedicated managed MongoDB database and a least privilege database user.
- Node 20 or newer. Run npm start from frontend on port 3000. Preserve this Node service, including its security headers. No SPA rewrite to index.html. Proxy /api/* unchanged to FastAPI and all other paths to Node on ONE HTTPS origin. Open directly in a browser because embedding is disabled.
- Configure backend secrets privately. MONGO_URL, DB_NAME, TL67_PUBLIC_ORIGIN (exact HTTPS origin without trailing slash), TL67_ADMIN_EMAIL, TL67_ADMIN_PASSWORD (random 20–100 characters), TL67_TOTP_SECRET (random base32 using pyotp.random_base32(), provision privately in the administrator authenticator), TL67_EVIDENCE_KEY (Fernet.generate_key().decode() using cryptography.fernet.Fernet). Keep the evidence key stable and backed up separately. Do not put secrets in prompts, logs or frontend variables. Optional TL67_SESSION_SECONDS defaults to 3600 and TL67_REPORT_DAYS to 7. Use positive integers. Metadata and audit entries have separate retention and need an operator retention policy.
- Verify /api/health returns version 67. Check TLS, HSTS, CSP, cookie attributes and origin rejection at the actual public edge. Confirm no HTTP access to backend or database. Apply gateway request limits, disable sensitive body logging and verify backup and restore.

## Provisioning and model

Sign in at / with administrator email, password and current authenticator code. /admin issues single-use invitation codes tied to one email, one role and a normalized organization slug. Codes expire in 24 hours. Use distinct synthetic addresses for each role. Set up championship and a separate partner-test organization. The first invitation creates membership. Issue Owner, Analyst and independent Reviewer accounts in each. Distribute codes privately only with authorization. Revocation disables an account. Expired invitations, recovery and reactivation currently require operator support.

Both organizations use /workspace. /demo redirects there. Signed-out visitors sign in first. /trust explains data flow. There is one deployment-wide model policy and shared quotas. No customer data or study-specific mappings are bundled.

Start with TL67_KILL_SWITCH=on. Leave provider credentials unset for no-cost acceptance. Run tests/verify.py with the local mock only. Never add a mock responder to shared hosting. For a separately authorized live test, verify provider eligibility, region, model availability, pricing and enforce a free-only account with no paid spillover first. Configure TL67_CF_ACCOUNT_ID, TL67_CF_API_TOKEN and TL67_QWEN_MODELS (comma-separated verified Cloudflare @cf/qwen/ model IDs). The bundled model is an unverified candidate. Set TL67_FREE_ACCOUNT_CONFIRMED=yes only after verification, then set TL67_KILL_SWITCH=off and restart. Enable planning in /admin and set quotas, timeout, model, priority and examples. The attestation and request caps cannot guarantee provider pricing. If no verified free option exists leave cloud disabled and report BLOCKED. Check provider response format against backend/triallens66.py. No judge-side setup is required.

## Hosted acceptance

1. Record the imported checksum, deployed revision, database isolation and a baseline usage reading. Block provider egress during no-cost tests. Verify /, /trust, /demo, /workspace and /admin on desktop and phone.
2. Sign in with each role. Open tests/NewStudy.xlsx and ask “How common was headache?” Verify four treatment-emergent rows. Repeat with an unseen synthetic workbook. Check mapping, duplicate ID hold, a missing field, evidence references and the local fallback label. Unsupported datasets must not produce fabricated counts.
3. Submit the exact displayed synthetic draft. Verify another organization cannot list, view, decide or export it. Reject self-approval, an altered digest, repeat decisions and premature export. Have an independent reviewer approve. Download as requester and compare SHA-256 to the submitted digest. Repeat for rejection, expiration and revocation. Check the Owner audit history.
4. Check network traces for absence of workbook uploads and raw questions in model calls. Evidence submission intentionally transfers the previewed text, which can contain source references, labels and study metadata. Verify no paid usage. Never include secrets, workbook rows or invitation codes in evidence.
5. Report PASS, FAIL, BLOCKED and NOT RUN separately with screenshots, actual usage, host URL and revision. Live Qwen remains unverified until a genuine provider run returns allowed tools on the hosted origin. No production promotion or external access before sign-off.

## Local verification and limits

Install backend requirements plus mongomock-motor and playwright. Use Chromium at /usr/bin/chromium or update that path. From the package root run PYTHONPATH=backend python tests/verify.py. The offline run passed using intercepted same-origin requests, in-memory MongoDB and a fixed model response. Browser coverage was at 390 px with injected authenticated API client context. Login, provisioning and independent approval were exercised by API. Real cookie delivery, live provider inference, hosting, TLS, database TTL execution and physical devices still need verification.

The model selects from predefined tools using standardized topics. Local routines perform the clinical calculations. This is bounded orchestration. It does not support arbitrary statistical programming. Only submitted reports persist in the evidence queue. Review validates the submitted text and decision history, without attesting to source accuracy. Synthetic evaluation only. No regulatory certification or clinical deployment approval.
