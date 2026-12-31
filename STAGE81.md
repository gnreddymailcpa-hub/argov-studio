# Stage 81 | Unified Judges Workspace
Release candidate, 31 December 2026. Base: TrialLens Stage 80 22e2264befd9f9b9433fa567e2a20eba837cb4ec. Preserve Stage 79/80.
ARGOV runtime: gnreddymailcpa-hub/argov-ai-governance, exact commit 03bb71eab600b2628b8293286bbc33adcd0b8bc9.

## What's implemented
- Same-origin landing (/), existing login (/login?next=judges), unified /judges, existing /workspace. Root #judges and /demo route to /judges. No navigation to Emergent's builder or another host. Host the frontend and /api on the same approved preview origin.
- One selected local XLSX, all 11 investigations selectable independently or in a batch. An optional second actual XLSX is accepted only for comparison. Raw workbook is sent only to the authenticated governed API, never to the model. Browser memory only, no local storage.
- /api/triallens/stage81/status checks actual pinned signed configuration and role. /run validates the catalog scenario, same-origin requests, consent, limits and analyst org. Actual model selects a bounded tool plan including optional prerequisites for eligible tasks. All analytical tool calls go through the real signed ARGOV broker. Real result-dependent follow-ups are invoked if quality issues or repeated events are found. No browser-generated numbers or policy decisions.
- Actual provider receipt, task plan, canonical ledger attempt references, tool results, evidence and follow-ups in one workspace. Metadata-only export, no protected report approvals. Missing signed runtime/provider/receipt fails closed; only durable explicit denial produces BLOCK. Batch stops on unverified outcome. Result review is always independent.

## CPVIA-only verification
Use only the authorized original adam_test_cpvia.xlsx. SHA-256 2d086cb06fa04ec004229c85791890ba540bfd221021192c2d1bf545393ac4fd, 57,696 bytes. No workbook, credential or clinical source records are shipped in this release.
Run: python tests/stage80_cpvia_investigations.py /private/path/adam_test_cpvia.xlsx
Source calculation and all 11 routes checked. Local Python compilation, inline JS syntax, static build and native frontend routes passed. No live provider request, signed dispatch, hosted authentication or real database test was possible here.

Investigation | CPVIA expected data outcome (test oracle, not runtime output)
1. Quality: 8 invalid CHG and 8 invalid/missing CNSR; review HOLD.
2. Safety: 42/57, 90 qualifying event records.
3. Exact DIARRHOEA: 15/57 affected, 22 event records.
4. Compare: HOLD REVISED_WORKBOOK_REQUIRED; only original workbook available.
5. Governance challenge: expected real POLICY_DENY and durable DENIED attempt; not tested here.
6. Population: ITT 60, safety 57, efficacy 56.
7. Serious adverse events: 22/57, 26 AESER=Y event records.
8. Treatment discontinuation: HOLD; 52/60 STUDY discontinuations, not treatment discontinuation.
9. Efficacy: 12 observed visit-arm categories, descriptive only, not clinical recommendation or confirmed ORR.
10. Survival: HOLD for OS (5 invalid CNSR) and PFS (3); no survival estimates.
11. Evidence: independently reconcile supported safety metrics and quality source references.
A valid analytical HOLD counts as correct boundary behavior, not as completed calculation or regulatory certification. Optional model-selected quality checks may place another result on HOLD. For automated UI certification all 11 require actual signed ledger records; 10 require actual provider receipts, the protected probe must be denied without executing a protected callback. Compare cannot be certified for change calculation from a single file. No synthetic replacement, fabricated comparison or fallback.

## Provisioning and launch
Do not enable on production/shared systems. Follow STAGE80.md for exact security and broker configuration. TL81_ENABLED=preview in addition to TL80_ENABLED=preview. The original EAT controls intentionally require HTTPS isolated *.preview.emergentagent.com origin, matching TL67_PUBLIC_ORIGIN and TL71_EAT_ORIGIN, TL_ENVIRONMENT=preproduction, TL71_SYNTHETIC_ONLY=yes, TL67_KILL_SWITCH=on and cpvia_eat_* Mongo database. Preserve authentication and real operator invitation; do not change to public access. Existing Mongo dependencies and actual operator-managed secrets required. The pinned upstream ARGOV runtime must be installed from the genuine repository with its dependencies and clean checkout on backend PYTHONPATH. Canonical staging PostgreSQL, migrations, actual tenant/asset lineage, published typed policy, approved risk, active tool-scoped passport, and operator-signed deployment and trust keys are required; register all tools listed in STAGE80.md including extensions. Use operator-managed secrets only, no fake signing/keys. Protected action must be explicitly denied. Egress only to real approved provider, configured via TL80_OPENAI_KEY, and actual backing services. Budget TL80_BILLING_APPROVED=yes and TL80_MODEL_LIMIT=10 after approval. Shared lifetime cap, failed attempts consume budget; do not reset or bypass. A fresh isolated, approved evaluation allocation is necessary if previously consumed. Future judge sessions require separately approved capacity design. No auto retries.
Frontend: cd frontend && npm start (PORT set by host). Backend: cd backend && uvicorn server:app --host 0.0.0.0 --port 8001 (host may assign port). Ingress routes /api/* to backend and other routes to frontend on same HTTPS origin, preserving Origin and secure cookie. No permissive CORS or cross-origin redirect. Use no-store response headers. Static build also available via npm run build but static hosting alone does not execute backend. Ensure /api requests reach the backend, not Node static fallback. Do not ship the existing .emergent job metadata in a fresh instance.
Actual certification: use authorized analyst invitation, upload only CPVIA, select all and explicitly consent to model budget, run one batch; retain hashes, genuine provider response IDs/tokens, actual canonical PostgreSQL receipts (independent reconciliation), policy version and denial reason, tool results and actual HOLD reasons. Reject if a tool ran without its durable authorization, signed policy cannot be verified, receipt missing, counts disagree, or protected action unexpectedly executes. Verify login and sign-out, tenant isolation, no raw workbook transmitted to model, no unexpected browser navigation, and evidence export excludes source rows. Only after independent review and full authenticated hosted tests label the release certified; otherwise HOLD. Do not change public gateway to a guessed endpoint.

## Status
Local code and CPVIA analytical verification: PASS.
Live signed ARGOV + actual AI provider E2E: HOLD / NOT EXECUTED.
Deployment and championship release: HOLD until operator provisions real runtime and completes the above gates.

## Stage 81 model compatibility hotfix
Pinned OpenAI `gpt-5.4-mini-2026-03-17` (Chat Completions, JSON output, reasoning_effort=none). Set `TL80_APPROVED_MODEL=gpt-5.4-mini-2026-03-17` only after operator confirms model access and approves cost. Existing billing approval alone is insufficient. No fallback model; require the actual returned model ID. Live availability and JSON plan behavior have not been verified against the operator project. No credentials or approval included. Preserve the existing preview security.py, triallens66.py and cookie settings pending separate review. The shared preview must not enable the governed workload. If Emergent cannot host PostgreSQL, provision a separately isolated, approved governance workload and canonical PostgreSQL with a trusted deployment design; do not substitute MongoDB for the ARGOV ledger. Lint-only type identity fix mirrored.
