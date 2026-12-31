# Stage 82-E2: preview import and recovery-only hosted verification (2026-12-31)

## What changed in the preview
- 39 files from 5fd1ffa were imported into /app: 13 core files, server.py and source.json changed; 25 Stage 82 files are new. Originals are in /root/backup_pre_d5. The accepted TrialLens files were already identical.
- The `.emergent/`, `memory/` and `argov-studio` entries from the branch were not imported.
- backend/.env gained STUDIO82_MONGO_AUTH_MODE=password and STUDIO82D_RECOVERY_ENABLED=preview. MONGO_URL and DB_NAME are unchanged.
- Off: STUDIO82_ENABLED, STUDIO82D_RELEASE_APPROVED, STUDIO82D_MANAGEMENT_ENABLED, STUDIO82D_RECOVERY_VERIFIED, STUDIO82D_MIGRATION_APPROVED.
- Manifest on /app: 247/247.

## Hosted results (preview, synthetic accounts, no model calls)
| Check | Result |
|---|---|
| Startup championship recovery | PASS: "Championship recovery ready; no model called" |
| Durable recovery record | PASS: status ready, version stage82d4, nonce TTL index present |
| Recovery generation on restart | PASS: 6b37d6d8… replaced by 0c61c6a6… (the old generation no longer valid) |
| Championship DB writes from recovery | Only platform_settings: schema marker, empty maintenance, recovery record, ai_budget reserved 0. No leases, inflight, usage or nonces |
| Route security (25/25) | PASS. Readiness, management state/command/console and signed service status/run: signed out, Owner (alice), Editor (bob), Viewer (carol) |
| Shared /api/readyz | PASS 200 |
| Stage 59 regression | PASS 18/18 (synthetic org "Stage 59 …") |
| TrialLens regression | PASS 16/16, usage 24 (synthetic orgs "TrialLens …", "TL Outside …") |
| Sign-in page | Loads; Argov Studio branding unchanged |
| Shared DB | The original 59 orgs keep hash c7d71e330b544daa. +3 synthetic regression orgs. usage 24 unchanged, model_registry 1, policies 22 |

Route security detail:
- Signed out: readiness 401; service status 403.
- Readiness for unpinned users: 403 "Championship access refused" (no readiness value leaked).
- Management state, command and console: 503 "Championship setup disabled".
- A cross-origin text/plain command is refused (422).
- Signed service status and run with no signature and live off: 403.

## Not testable with management and live switches off (by design)
These paths sit behind the setup switch or the live switch, so the gates refuse them before they run:
- role separation (Owner, Reviewer, Service);
- the CSRF/same-origin check on an enabled write;
- 409 for a missing marker;
- 503 for maintenance or a generation mismatch;
- nonce replay;
- concurrent requests against `gate.request_slot` while recovery drains.

They need the genuine pins and STUDIO82D_MANAGEMENT_ENABLED=preview (setup), then the signed transport (live). They were exercised against real Atlas in Stage 82-E with the disposable database only.

## Accepted deferrals (Owner decision, 2026-12-31)
Deferred for championship-only authorised testing:
- an actual interrupted provider charge;
- a full snapshot restore.

Safeguards in place: a dispatched charge with no confirmation is held at its maximum estimate, readiness stays HOLD, and an applying restore journal blocks startup and requests. No production certification is claimed.

## Sequence for genuine approvals (nothing done yet)
1. **People.**
   - The Owner (you) and an independent reviewer each sign in to the preview with their own real, email-verified accounts. The reviewer must be a different person.
   - The service account is a dedicated real user that signs up normally and is a plain user, not Super Admin.
   - Add the reviewer and service emails to STAGING_ALLOWED_EMAILS.
2. **Pins (operator).** Set STUDIO82D_OWNER_USER_ID, STUDIO82D_REVIEWER_USER_ID, STUDIO82D_SERVICE_USER_ID = STUDIO82_SERVICE_USER_ID (three distinct Clerk user IDs), plus STUDIO82_ORG_ID and STUDIO82_AGENT_ID (new UUIDs) and STUDIO82D_BUDGET_USD (0 < x ≤ 10). Then set STUDIO82D_MANAGEMENT_ENABLED=preview only.
3. **Join.**
   - The Owner joins first, which creates the championship organisation in argov_stage82_champ with a quota of 1–10 runs.
   - The reviewer joins as a second Owner.
   - The service user joins as an Editor.
4. **Agent Builder.** Owner `draft` saves the TrialLens agent with the fixed bounded-planning instructions. Owner `publish` sends it through the normal publication, and the reviewer approves the release request (`approval_review`).
5. **Model.**
   - The model profile must be an exact, non-default pinned model with provider receipts, set in ARGOV_MODELS by the operator.
   - Owner `model` configures it.
   - You must decide the model key route first: your own OpenAI key, or the Universal Key with the receipt evidence from D2.
6. **Policies (15).**
   - The Owner `policy_propose`s each policy, which is created disabled at version 1:
     - 14 ALLOW/MONITOR policies (ingest, plan, quality, population, safety, event_count, compare, serious_events, discontinuation, efficacy, survival, evidence, quality_evidence, repeat_verification), role Editor;
     - an explicit DENY for triallens.protected_action.
   - The reviewer `policy_review`s each one, which enables it at version 2.
7. **Release and billing.** Owner `release` pins the release. Owner `billing` records cap_nanousd and the attempt limit. The operator sets STUDIO82_BILLING_APPROVED, STUDIO82_MODEL_PROFILE, STUDIO82_MODEL_ID, STUDIO82_MODEL_LIMIT and STUDIO82_PROMPT_SHA256 (of the published instructions).
8. **Hosted setup tests** (with management on and live off): role separation, CSRF, replay of a command, maintenance and generation-mismatch denials, and concurrent setup during recovery. Then the Owner accepts the results, and STUDIO82D_RECOVERY_VERIFIED=yes.
9. **Transport.**
   - STUDIO82_REQUEST_KEY and STUDIO82_RESPONSE_KEY are set through the secure card (different values, 32 bytes or more). TrialLens Stage67 is configured with the matching TL82_* settings.
   - Management is switched off, then STUDIO82_ENABLED=preview and STUDIO82D_RELEASE_APPROVED=yes, set last by the Owner.
10. **CPVIA.** One authorised batch from the TrialLens Judges Workspace, using the original workbook (SHA-256 2d086cb0…c4fd).

Evidence:
- staging/evidence/s82e2_routes.json
- s82e2_shared_before_after.json
- s82e2_regression_s59_api.json
- s82e2_regression_tl_api.json
- acceptance script staging/acceptance/s82e2_routes.py
