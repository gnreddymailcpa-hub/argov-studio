# Stage 70 workspace release

Import triallens/ only. Preserve existing secrets, database and accounts. Keep TL67_KILL_SWITCH=on and provider credentials unset. The API health version remains 68. Use synthetic studies only. Run tests/landing.py and tests/verify.py in a disposable offline test environment with Chromium. Verify the sample, source trace, rate and participant views, activity, holds, query review and independent approval on preview. Do not enable cloud planning during acceptance. Earlier provider instructions below are for reference only.

# Argov TrialLens | Stage 68

Upgrade the existing standalone TrialLens preview only. Import triallens/ from the pinned triallens-stage68 commit. Preserve all existing secrets, data and identities. Roll back using the Stage 67 tree at bc0f6fa9aa57e21b4da3c6c4e86b77fc4592129f with the kill switch on. Do not overwrite Argov Studio, reuse its database, send invitations, incur charges or deploy publicly during acceptance. Import backend and frontend at the project root. Keep tests outside the web root.

## Runtime

- Python 3.12. Install backend/requirements.txt. Run from backend with uvicorn server:app --host 0.0.0.0 --port 8001. Use a dedicated managed MongoDB database and a least privilege database user.
- Node 20 or newer. Run npm start from frontend on port 3000. Preserve this Node service, including its security headers. No SPA rewrite to index.html. Proxy /api/* unchanged to FastAPI and all other paths to Node on ONE HTTPS origin. Open directly in a browser because embedding is disabled.
- Configure backend secrets privately. MONGO_URL, DB_NAME, TL67_PUBLIC_ORIGIN (exact HTTPS origin without trailing slash), TL67_ADMIN_EMAIL, TL67_ADMIN_PASSWORD (random 20–100 characters), TL67_TOTP_SECRET (random base32 using pyotp.random_base32(), provision privately in the administrator authenticator), TL67_EVIDENCE_KEY (Fernet.generate_key().decode() using cryptography.fernet.Fernet). Keep the evidence key stable and backed up separately. Do not put secrets in prompts, logs or frontend variables. Optional TL67_SESSION_SECONDS defaults to 3600 and TL67_REPORT_DAYS to 7. Use positive integers. Metadata and audit entries have separate retention and need an operator retention policy.
- Verify /api/health returns version 68. Check TLS, HSTS, CSP, cookie attributes and origin rejection at the actual public edge. Confirm no HTTP access to backend or database. Apply gateway request limits, disable sensitive body logging and verify backup and restore.

## Provisioning and model

Sign in at / with administrator email, password and current authenticator code. /admin issues single-use invitation codes tied to one email, one role and a normalized organization slug. Codes expire in 24 hours. Use distinct synthetic addresses for each role. Set up championship and a separate partner-test organization. The first invitation creates membership. Issue Owner, Analyst and independent Reviewer accounts in each. Distribute codes privately only with authorization. Revocation disables an account. Expired invitations, recovery and reactivation currently require operator support.

Both organizations use /workspace. /demo redirects there. Signed-out visitors sign in first. /trust explains data flow. There is one deployment-wide model policy and shared quotas. No customer data or study-specific mappings are bundled.

## Stage 68 hosted verification

1. Keep TL67_KILL_SWITCH=on through regression testing. No external inference credentials are needed for tests/verify.py. Use a disposable test directory and keep the previously accepted database intact. Never install an intercepted transport on the hosted service.
2. Run the offline suite. It tests the provider adapters at the HTTP boundary, two planning passes, invalid responses, policy changes, quota, both workbooks and reviewed export. These are simulated model responses. Verify the same two Excel cases locally on the hosted UI with cloud disabled. The generated ADAE/ADSL case in tests/verify.py has 6 qualifying rows for 5 of 16 eligible participants. Record hosted results separately.
3. Before live testing, verify an exact available Qwen model in a dedicated no-billing account with no paid plan, credits, payment method, automatic top-up or paid fallback. Confirm data processing terms and region. No such account is provisioned by this repository. If unavailable, record BLOCKED. Never substitute a billable model.
4. Preferred route for a free-only test is OpenRouter. Check the live catalog for an active qwen/qwen…:free ID and a compatible provider with data collection disabled. The included qwen/qwen3-32b:free is a candidate only. Set TL68_OPENROUTER_KEY privately. Requests require zero prompt, completion and request prices and disable provider fallback. Alternatively use a verified Workers Free account with a compatible @cf/qwen/ model, TL67_CF_ACCOUNT_ID, TL67_CF_API_TOKEN and TL67_FREE_ACCOUNT_CONFIRMED=yes. Never use Workers Paid or prepaid gateway credits. Cloudflare quotas are account-wide and some models are restricted.
5. Set TL67_QWEN_MODELS to the comma-separated approved IDs including the selected ID. Pin TL68_VERIFIED_FREE_MODEL to the exact independently verified free ID. These operator attestations cannot independently enforce remote billing. Enable TL67_KILL_SWITCH=off only after the zero-cost prerequisite is documented. Restart. In /admin sign in with MFA, select that model, enable planning, enable review plan, turn off cloud default for opt-in, set 4 daily attempts, 4 per minute, timeout 20, tokens 256 and at most 3 tools. Save. Every pass consumes a quota slot including failed requests. All tenants share the policy.
6. On a fresh session opt into planning. Use only synthetic workbooks. Ask “Investigate this study, compare safety and explain what needs review.” Check the proposed and reviewed tool order, reconciled counts, local queries and executive and scientific sections of the evidence package. Submit, approve independently and verify exact export. Repeat with a different study and supported question. Require real successful provider records, matching model ID, two attempts per successful reviewed plan, zero billed cost and a local privacy trace. Do not infer success from a local answer. Keep credentials out of evidence.
7. Re-enable the kill switch and restart after testing. Confirm local fallback and no further provider traffic. Report the release SHA, hosted URL, screenshots, pass/fail/blocked matrix and actual usage. No public promotion or external invitations.

## Operational boundaries

Question interpretation extracts a fixed vocabulary locally. Qwen receives generic topics and tool descriptions, then critiques its first tool order if enabled. No raw prompts, workbook, findings or group labels are sent to Qwen. The browser executes approved tools, reconciles safety counts separately, adds local review checks for flagged data and drafts reports. A focused age split can bypass the planner. Unsupported questions may require clarification. Tool selection is bounded, not arbitrary code execution. The two passes use the same model and are not independent clinical validation. Planning attempts and completions log identity, model policy and step metadata. Submission intentionally transfers the displayed report for review. Keep synthetic data only.

Provider references
- https://developers.cloudflare.com/workers-ai/platform/pricing/
- https://openrouter.ai/docs/guides/routing/provider-selection
- https://openrouter.ai/models

## Hosted acceptance

1. Record the imported checksum, deployed revision, database isolation and a baseline usage reading. Block provider egress during no-cost tests. Verify /, /trust, /demo, /workspace and /admin on desktop and phone.
2. Sign in with each role. Open tests/NewStudy.xlsx and ask “How common was headache?” Verify four treatment-emergent rows. Repeat with an unseen synthetic workbook. Check mapping, duplicate ID hold, a missing field, evidence references and the local fallback label. Unsupported datasets must not produce fabricated counts.
3. Submit the exact displayed synthetic draft. Verify another organization cannot list, view, decide or export it. Reject self-approval, an altered digest, repeat decisions and premature export. Have an independent reviewer approve. Download as requester and compare SHA-256 to the submitted digest. Repeat for rejection, expiration and revocation. Check the Owner audit history.
4. Check network traces for absence of workbook uploads and raw questions in model calls. Evidence submission intentionally transfers the previewed text, which can contain source references, labels and study metadata. Verify no paid usage. Never include secrets, workbook rows or invitation codes in evidence.
5. Report PASS, FAIL, BLOCKED and NOT RUN separately with screenshots, actual usage, host URL and revision. Live Qwen remains unverified until a genuine provider run returns allowed tools on the hosted origin. No production promotion or external access before sign-off.

## Local verification and limits

Install backend requirements plus mongomock-motor, openpyxl and playwright. Use Chromium at /usr/bin/chromium or update that path. From the package root run PYTHONPATH=backend python tests/verify.py. The offline run passed using intercepted same-origin requests, in-memory MongoDB and intercepted HTTP model responses. Browser coverage was at 390 px with injected authenticated API client context. Login, provisioning and independent approval were exercised by API. Real cookie delivery, live provider inference, hosting, TLS, database TTL execution and physical devices still need verification.

The model selects from predefined tools using standardized topics. Local routines perform the clinical calculations. This is bounded orchestration. It does not support arbitrary statistical programming. Only submitted reports persist in the evidence queue. Review validates the submitted text and decision history, without attesting to source accuracy. Synthetic evaluation only. No regulatory certification or clinical deployment approval.
