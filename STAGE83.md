# TrialLens 83 • Governed safety workspace

Preview candidate only, synthetic XLSX up to 2,000,000 bytes. Paired branches of gnreddymailcpa-hub/argov-studio:

* triallens-stage83 (TrialLens), parent cadea4fad5c2d55c9c344e93f0eaa2b477be5ac1
* triallens-stage83-studio (ARGOV Studio), parent e30076c1fa8acce70d0efcfe7bca9d4d1d6ea1d1

Use the approved isolated Stage 82F pairing. Preserve sign-in, MFA, accounts, backend security, per-tenant controls, database isolation, server-only Universal Key, kill switches, lifetime limits and publication review. Never import one branch over the other. No local fallback. No user data, credentials or model weights belong in Git. Check control requirements in STAGE82.md and STAGE82F.md before any live run.

## Changed runtime files

Studio: backend/routes/stage82_service.py, backend/triallens82/safety83.py. Refresh staging/pilot/source.json for source inventory only. Stage 83 scopes the existing server capabilities to approved safety views. It adds no capability grant. The existing application still owns authorisation, metering, nonce reservation, publication and release checks.

TrialLens: backend/stage82_remote.py, frontend/judges.html, frontend/advanced83.html, frontend/build.js, frontend/server.js. /judges is the new workspace. /advanced retains the previous batch tool. /workspace and authentication are unchanged. No database migration. Use the browser origin assigned to TrialLens, never an embedded Studio secret.

## Interaction contract

* The analyst selects a synthetic workbook. Questions resolve locally to bounded tasks. Unrecognised language must be clarified. Investigate one file per run. No automatic paid calls.
* The Builder shows published version and route, and restricts the session. Focused requires only the selected task. Guided offers population as optional context. Quality review requires quality plus the selected task, with optional population. Switching off a prerequisite stops the client before submission. These local restrictions are not authorisation. Only Studio grants tools. Publishing agents and changing policies stay with authorised Studio operators.
* Only static instructions and task IDs reach the planner. The model selects the bounded plan and order, not clinical definitions, numbers or approvals. The authenticated Studio service receives the synthetic workbook, event term and structured request. The workflow is an inspection of a returned trace, not a streaming forecast. No successful dispatch may be inferred from a configured status.
* The denominator is a unique SAFFL=Y roster. Only TRTEMFL=Y records count. Exact event matching ignores case. Serious requires AESER=Y. Severe requires AESEV=SEVERE. Repeat requires two or more matching reports. Exact-event and serious views here are treatment-emergent subsets. Advanced retains the broader Stage 82 definitions. Unique study/subject links, valid flags and unambiguous mappings are required. Supports narrow aliases Patient ID, Safety and TEAE. Groups below five suppress counts and row links. Use synthetic workbooks only.
* The aggregate must agree with a second pass. ALLOW means a descriptive draft with a verified plan and tool evidence. HOLD suppresses the draft. The local review checklist is unsent. The denial challenge invokes the protected-action policy, never a model or an approval callback. Trace metadata contains internal IDs. Redact before sharing. No self-approval or release.

## Reproduce in isolated temporary checkouts

From Studio root with the normal dependencies:
    python tests/stage83.py "$ORIGINAL" "$REVISED" "$NEWSTUDY"
    python tests/stage82_cpvia_investigations.py "$ORIGINAL"
    python tests/stage82_cpvia_investigations.py "$REVISED"
    python tests/stage82_db_binding.py
    python tests/stage82d_scoping.py
    python tests/stage82f_managed_model.py

From TrialLens root with Playwright, Chromium, openpyxl, FastAPI, pymongo and httpx available:
    node frontend/build.js
    python tests/ui83.py "$STUDIO_ROOT" "$TRIAL_ROOT" "$ORIGINAL" "$REVISED" "$NEWSTUDY"

The isolated browser test uses local HTTP doubles, temporary signing keys and fixture authorisation/receipts. No account, real policy or provider verification takes place. For the optional local inference lab only, use an isolated copy of tests/local83.mjs with node-llama-cpp 3.14.0 installed beside it, CPU support and the Stage 78 approved Qwen2.5-1.5B Instruct Q4_K_M GGUF. Append the script path and GGUF path to ui83.py to use real grammar-constrained CPU planning in the test. This is not a hosted fallback. Do not install this lab in either preview service.

## Acceptance

Independently check both CPVIA workbooks and another schema. Confirm original and revised safety 42/57 with 90 reports and 48 additional reports. Serious 21 participants. Repeat 26. NewStudy headache 3/12 with 4 reports. Inspect policy and usage evidence per run, model response ID, exact model, metering, correlations and recorded protected denial. No production or real clinical use. Roll back both overlays together if the contract or security checks fail.
