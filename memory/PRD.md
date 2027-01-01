# PRD: Argov Studio (Argov Technologies)

## Original problem statement
Complete the existing commercial multi-tenant AI Agent Builder SaaS (repo gnreddymailcpa-hub/argov-studio, v1.9.1) and deploy a staging environment. Preserve branding, UI and business logic. Work on `emergent-staging` and never touch `main`. Payments stay disabled. Work in incremental, approved stages.

## Decisions
- Emergent staging on FastAPI + MongoDB. The original Node source is preserved.
- Clerk (Emergent-managed) sign-in, plus our own TOTP MFA for the Super Admin. SUPER_ADMIN_EMAIL=admin@argov.ai
- AI: Emergent key, gpt-4.1-mini, server-side $5 staging cap. Staging access restricted by STAGING_ALLOWED_EMAILS.
- Budget: 22A max 700 credits. Hosting up to 50 credits/month, publish only after approval of the test results.

## Done
- Stage 21 (Dec 2026): assessment in /app/memory/STAGE21_ASSESSMENT.md
- Stage 22A (Dec 2026):
  - Branch emergent-staging created (c02db03), then commit 66b93e3.
  - Original UI served unchanged at /api/studio inside the React shell.
  - Ported workspace, organizations, run, status and costs routes, with Node contract parity tests.
  - 16 validated Mongo collections.
  - Backup, restore, integrity check and SQLite import scripts.
  - MFA with recovery codes and lockout. Audit log.
  - Real AI run with token and cost metering. Tenant isolation. Restart persistence verified.

- Governance foundations (Dec 2026, commit 3f9c3ad):
  - agent_registry, model_registry, governance_policies, approval_requests and execution_audit collections.
  - Decision engine (ALLOW, DENY, REQUIRE_APPROVAL, MONITOR) runs before model and tool execution.
  - Approvals are single-use grants that only an owner who isn't the requester can approve.
  - Governance API.
  - PRODUCT_VISION.md (BUILD, CONNECT, OPERATE, GOVERN) in the branch.

## Product vision
Every feature maps to BUILD, CONNECT, OPERATE, GOVERN or a shared service. See PRODUCT_VISION.md. No UI regrouping until approved (UX-1).

- Milestone 1 (e4affc3):
  - Super Admin role withdrawal.
  - Revocable server-side MFA sessions.
  - TOTP replay protection.
- Preview frame fix (ff66e40).
- Milestone 2 (9c55d19):
  - Centralized authorization (core/authz.py).
  - R1 assets registry with agents and immutable IDs end to end.
  - Bound, single-use approvals with no self-approval, plus the staging fallback approver.
  - Server-side tool permissions, with external tools denied.
  - Builder and Team runs are no longer exempt from checks.
  - Publishing gate with the registry as the single lifecycle source.
  - /governance UI (inventory, suspend/resume, approvals).
  - migrate_r1.py and extended integrity checks.

## Backlog
- P0: publish to staging (needs approval). Then verify persistence after redeploy.
- P0: open review findings:
  - Admin role revocation when SUPER_ADMIN_EMAIL changes
  - Server-side revocation of MFA elevation
  - Clerk session revocation check
  - Cost accounting for failed provider calls
  - Atomic restore
  - Full SQLite importer (meter and branding)
- P1 Stage 22B: port the remaining routes (billing sandbox, market, providers, admin, support, legal, security), admin role management UI, provider-independent model registry.
- Milestone 3 (2b10d5a, 2026-12-15):
  - Published runs use server-built instructions from the approved snapshot hash. The draft test mode is separate and monitored.
  - Atomic single use for TOTP codes, recovery codes and approvals, tested under concurrency.
  - Ledger: the hold is released on reserve failure, usage events are idempotent, and 12 simultaneous runs reconcile.
  - Restore: stale governance data cleared, sessions revoked, approvals invalidated, membership and invite re-add guard, live MFA state kept.
  - Owner invites. Repair of migrated published hashes and tool permissions.
  - 14 pytest tests pass. The independent review (iteration_3) found 41 items; 4 fixed, the rest open (see staging/evidence/m3_independent_review.json).
- Milestone 3B (dba1752, 2026-12-15): code fixes for all 36 outstanding findings from review iteration_3; 18 pytest tests pass.
  - Traceability matrix: staging/M3B_RECONCILIATION.md.
  - Milestone 3C independent verification is not started; it waits for the user's usage review.
  - Approved budget: 210 extra credits (150 remediation + 60 verification).
  - Environment note: the preview mongod open-files soft limit is 1024. It was raised with prlimit, which does not persist.
- Milestone 3C (2026-12-15): verdict FAIL (iteration_4 found 23 issues: 14 high, 9 medium). Report: staging/M3C_REPORT.md. NEW-01: the emergent-dec-15 branch contains backups/. No fixes made yet; waiting for user approval.
- Milestone 3D (ff40dc6, 2026-12-15): implementation complete for all 23 iteration_4 findings. INC-01: emergent-dec-15 history rewritten (cf6296d). 21 pytest tests pass. Browser acceptance testing (4 personas) and the retest round are still pending. sa-verify+clerk_test@example.com is NOT currently a Super Admin; add it to SUPER_ADMIN_EMAIL only while browser testing runs.
- Milestone 3D final (0dde8cf, 2026-12-15): verdict FAIL. Browser journeys PASS for Owner, Editor, Viewer, Super Admin MFA, sign-out and privacy. 21/21 pytest pass. iteration_5: 24 findings, 4 fixed (070, 128, 129, 124), 10 material highs open. Report: staging/M3D_REPORT.md. Temporary Super Admin removed. The mongod open-files limit is not persistent (needs the platform).

## 2026-12-15 — M3D Release Closure (Option B, 131-credit cap)
- Implemented the 17 corrections through shared components: core/safe.py (lease), core/gate.py (recovery gate), the usage journal in meter.py, and instructions.run_prompt.
- Added PUT /api/conversations (private chat history saved without the workspace version).
- Viewers can now read the governance inventory.
- Tests: 26/26 passing.
- Independent review iteration_6: FAIL, with remaining high findings (lease renewal/fencing, crash windows, operator identity, MFA during restore). See staging/M3D_CLOSURE_REPORT.md.
- Next: get approval to close the iteration_6 high findings. emergent-staging on GitHub needs the workspace source (Save to GitHub) once INC-01 is cleared.

## 2026-12-15 — M3D source sync + engineering assessment (no paid implementation)
- Clean commits made in the /app/argov-studio checkout on top of emergent-staging 0dde8cf: 98c9227 (closure source) and fc4c3e2 (assessment). NOT pushed: no GitHub credential in the environment.
- Sanitized ZIP and bundle are in frontend/public (argov-m3d-623ebbf74c8b2b1cc6caffca.*).
- The assessment is in staging/M3D_ENGINEERING_ASSESSMENT.md: 14 high and 7 medium findings open; proposed remaining scope of 85 credits maximum, awaiting approval.

## 2026-12-15 — Handover
- GitHub sync was completed independently by Codex; emergent-staging is at 7ab74b0 (authoritative).
- Temporary download links removed.
- Paid development paused; Argov is continuing the corrections via Codex. The workspace is kept for later integration, testing and staging deployment.

## 2026-12-16 — Stage 22 candidate integrated
- Pulled emergent-staging 261c2ec through the GitHub connector (read-only, nothing pushed).
- Copied emergent/ into the workspace; auth, database, .env and data unchanged.
- Backend and frontend rebuilt. Tests: 30 passed, 1 skipped. Production build OK.
- Verified: Dashboard "Explore Argov Studio" opens /welcome onboarding with exactly 1 visible STAGING banner (evidence staging/evidence/s22_*.jpeg).

## 2026-12-16 — Stage 22B (826f5fa) imported
- Imported via the GitHub connector; tests 33 passed, 1 skipped.
- Fixed R-BUG-128, 151 and 147.
- Verdict FAIL: browser acceptance for teams/schedules/admin/integrations not done; 7 HIGH review findings open. Report: staging/STAGE22B_ACCEPTANCE.md.
- Preview mongod needs prlimit 65536, which resets when mongod restarts.

## 2026-12-16 — Candidate 4c18413 (Stages 22B-25) imported
- Workspace matches 4c18413; deps pypdf/python-docx/openpyxl installed.
- Tests: 39 passed + 1 skipped, plus 1 passed for document formats (run separately).
- Hosted acceptance BLOCKED: the iteration 8 run was review-only. Report: staging/STAGE25_ACCEPTANCE_4c18413.md.
- Stopped near the 25-credit ceiling.

## 2026-12-16 — Candidate 15fe960 hosted acceptance
- Imported.
- Tests: 48 passed.
- Hosted real-session checks: 24/24 (staging/acceptance/r25_hosted.py).
- Browser screens captured.
- Matrix: 15 PASS, 1 PARTIAL, 3 BLOCKED (live team run, knowledge upload, admin MFA, DB limit).
- Report: staging/STAGE25_RETEST_ACCEPTANCE_15fe960.md

## 2026-12-16 — Candidate 9c980f1 (Stages 26-27) hosted acceptance
- Imported.
- Tests: 50 passed.
- Hosted checks: r25 regression 24/24, r27 23/23.
- Matrix: 14 PASS, 2 BLOCKED (OAuth providers, admin MFA), 1 not run hosted.
- Report: staging/STAGE27_ACCEPTANCE_9c980f1.md

## 2026-12-16 — Candidate 7448d77 (Stages 28-32) hosted acceptance
- Imported.
- Tests: 54 passed + rerun pass; stage29 transfer test fails because of the /app layout (portable.py parents[3]).
- Hosted API checks 26/26; browser checks for Owner (desktop and 390) and Viewer.
- Matrix: 17 PASS, 1 PARTIAL, 2 BLOCKED, 2 FAIL.
- Report: staging/STAGE32_ACCEPTANCE_7448d77.md

## 2026-12-17 — Candidate 832117f (Stages 32-36) hosted acceptance + pilot
- Imported; 0 source mismatches against 5f50311; probes 5/5.
- Tests: 64 passed; security tests 11 passed.
- Recovery drill ok on a separate mongod.
- Pilot 24/24.
- Failures: Mongo limit 1024 (platform); React shell lacks security headers / no HSTS.
- Report: staging/STAGE36_ACCEPTANCE_832117f.md

## 2026-12-17 — Stage 36 final remediation
- Security headers added to craco devServer (all frontend routes) and HSTS on /api.
- Real AI retrieval: 30 days, cites returns.csv v1, 335/22 tokens, $0.000169.
- Suspended Owner is denied approval.
- Tests: 64 passed.
- Patch for Codex: staging/sync/stage36_headers.patch.
- MongoDB support request: staging/SUPPORT_REQUEST_MONGODB_NOFILE.md

## 2026-12-17 — Candidate c081e3f (Stages 36-38) acceptance
- Imported; my server.py HSTS patch was superseded (HSTS now assigned to the edge).
- Tests: 67 + 14 commercial passed.
- Pilot 24/24; suspended Owner PASS; AI citation PASS.
- verify.py deep-route failure is a false negative (no Accept header).
- Commercial hosted drill BLOCKED pending Super Admin MFA.
- Report: staging/STAGE38_ACCEPTANCE_c081e3f.md

## 2026-12-17 — e589c71 spreadsheet import fix imported
- 6 files updated; test_stage37.py kept with the local noqa.
- Document format tests 2/2.
- Browser: Knowledge Base Import document with a 402-row xlsx -> "Imported returns_test.xlsx - 402 passages" (private version). Evidence: staging/evidence/kb_xlsx_*.jpeg

## 2026-12-17 — a5adeed (Stages 39-41) dataset acceptance
- Imported 17 files. Tests: 76 passed.
- Hosted dataset journey 21/21 PASS (org Datasets 41 Trial e3d606de).
- noqa F811 markers added to test_stage39/40/41.
- Report: staging/STAGE41_ACCEPTANCE_a5adeed.md

## 2026-12-17 — 31d1a2e STAGE41_HANDOFF hosted acceptance
- 22 PASS, 1 NOT RUN (physical device). Synthetic result 11/20 (55%), 13 events.
- Report: staging/STAGE41_HOSTED_ACCEPTANCE_31d1a2e.md. Test assets in /root/argov-test-assets.

## 2026-12-17 — 9264c25 Stage 42 acceptance
- 37 PASS, 1 minor FAIL (Editor empty-selection export creates approval), 1 observation (target agent resets on reload).
- Tests: 80 passed.
- Report: staging/STAGE42_ACCEPTANCE_9264c25.md. Files in /root/s42

## 2026-12-17 — 8f670eb published agent chat verification
- 13 PASS, 1 UI FAIL (message box shows "undefined" after reload).
- One unplanned $0.00011 AI call (test request without dataset field).
- Flaky test_stage39 "001"; Mongo restarted at 1024 again.
- Report: staging/STAGE42_PUBLISHED_CHAT_8f670eb.md

## 2026-12-17 — f2394af Stages 42-43
- psycopg 3.2.13 installed. Tests: 84 passed.
- PostgreSQL drill and browser harnesses PASS (PG15, user pgdrill).
- Hosted Excel routes 13/13.
- Hosted PostgreSQL BLOCKED (not provisioned).
- Report: staging/STAGE43_ACCEPTANCE_f2394af.md

## 2026-12-17 Stage 44 (8b91577)
- Imported recovery rehearsal. 87/87 tests, local drills pass, hosted 18/18 API + browser resume pass. Dataset repeat not run; PostgreSQL blocked (no profile). Report: staging/STAGE44_ACCEPTANCE_8b91577.md

## 2026-12-17 Stage 45 (6bd7758)
- Imported shadow review. 121/121 tests, local Chromium drills pass, hosted API 27/27 + browser desktop/390px pass. check.py exit 1 (local noqa test markers). Physical phone not run; PostgreSQL blocked. Observation: "undefined" in published chat message box. Report: staging/STAGE45_ACCEPTANCE_6bd7758.md

## 2026-12-17 Stages 46-47 (fd72cb7)
- Imported private review memory. 127/127 tests, local drills pass, hosted API 32/32, browser desktop/390px pass. FAIL: Forget-all button missing for non-admin (limited) Security page. check.py exit 1 (noqa markers). "undefined" in chat box persists. Report: staging/STAGE47_ACCEPTANCE_fd72cb7.md
- Drill setup: user pgdrill, /opt/s47drill (git archive + npm playwright), python wrapper to /root/.venv, chmod 711 /root during runs.

## 2026-12-17 Stage 48 (0e6b843)
- Imported private connector restrictions (private mode OFF). 163/163 tests, stage48 36/36, node card check, preflight exit 2 disabled, drills pass, hosted standard library 12/12, S47 regression 32/32, browser roles desktop/390px pass. Private mode/rotation/network BLOCKED (needs isolated env). Report: staging/STAGE48_ACCEPTANCE_0e6b843.md

## 2026-12-18 Stage 51D (7c1558a)
- Imported; both carried defects fixed and verified in browser. Hosted: Excel 13/13, roles 12/12, releases 6/6, recovery 18/18, memory 32/32, 173/173 tests. Headers PARTIAL (no HSTS on preview), Super Admin MFA PARTIAL. Report staging/STAGE51D_ACCEPTANCE_7c1558a.md

## 2026-12-18 Stage 51E (9d1cd21)
- Synced 12 tests + pilot manifest/README. check.py 207/207 (exit 2 by design). Remaining lint: F821 test_stage45.py:153 (unmarked upstream). Closure: staging/STAGE51_CLOSURE.md

## 2026-12-18 Stage 52 (9f66856)
- Guided builder imported. Manifest 208/209 (test_stage45 marker). Local designer52 pass; hosted Editor390/Owner1440/Viewer390 pass; API 11/11; zero AI. Report staging/STAGE52_ACCEPTANCE_9f66856.md

## 2026-12-18 Stages 52-54 (9564158)
- SOP + discovery imported. 212/213 manifest (stage45 marker), 176/176 disposable DB, local node pass, hosted API 18/18 + persistence 9/9, browser Editor390/Owner1440/Owner390 pass. PG source BLOCKED. Report staging/STAGE54_ACCEPTANCE_9564158.md

## 2026-12-18 Stages 52-57 (4ae4582)
- 218/219 (stage45 marker), 181/181 disposable, 4 local node pass, hosted API 48/48 + S54 18/18, browser Editor390/Owner1440/Viewer390. AI-confirmed planning and team runs BLOCKED (no isolated simulated model). Stage 57 review SEEDED via core.team_reviews.submit. Report staging/STAGE57_ACCEPTANCE_4ae4582.md

## 2026-12-18 Stage 58 (3c743cc) STOPPED
- Harness accepted Plan-with-AI dialog: 1 paid call (USD ~0.0001028, event f03bb12a). Rows 1,3-8,11 pass; S58-01 low defect (conflict). Screenshots live in /root/.emergent/automation_output - copy to staging/evidence. ALWAYS use dialog dismiss for paid confirmations. Report staging/STAGE58_ACCEPTANCE_3c743cc.md
- 2026-12-18 Stage 58 continuation: rows 2,9,10,12-19 done, zero added usage (24). Defects S58-01 low, S58-04 medium (Run team no confirm), S58-02/03 observations. Block AI endpoints via page.context.route for future runs.
- 2026-12-18 Stage 58 corrections e4e066e: 219/219, S58-01..04 PASS, usage 24 unchanged. Report staging/STAGE58_CORRECTIONS_e4e066e.md

## 2026-12-24 Stage 59 (e4e066e + Stage59.patch applied once to /app, not committed)
- validate59 isolated PASS (FakeChat, needs EMERGENT_LLM_KEY fake + PYTHONPATH /opt/s59py playwright, chromium now /pw-browsers/chromium_headless_shell-1259). Hosted API 18/18, browser handoff/dismiss/inbox pass, usage 24. H59-01: production HTML has no security headers; HSTS only in Caddyfile. Report staging/STAGE59_ACCEPTANCE.md

## 2026-12-25 — f7c2543 TrialLens + Stage 59 hosted acceptance
- Synced 7 changed emergent/ files onto Stage 59 preview (backup /root/backup_pre_f7c2543). Manifest 223/223.
- Hosted API 16/16, Stage 59 regression 18/18, browser Editor390/Owner1440/768/Viewer390 pass, unseen workbook 4 of 12, Owner download, Trust Centre, suspension revocation. Zero AI (usage 24). Lint F821 fixed by 4e555a2 (2-file import, 223/223, download retest pass). Report staging/TRIALLENS_RESULTS.md

## 2026-12-31 — Stage 82-D2 (66f3450) status
- Universal Key: one approved call made (gpt-5.4-mini, id chatcmpl-F12uYNGyTvxgoTVmIG6L7g0ovbiQb, 23/4 tokens, $0.00003525, upstream api.openai.com via Emergent proxy). Evidence staging/evidence/s82d_universal_key_receipt.json. Do NOT call again.
- Atlas provisioning BLOCKED: user skipped secure card (ATLAS_ORG_ID, ATLAS_SERVICE_ACCOUNT_CLIENT_ID/SECRET, STUDIO82_ATLAS_DB_PASSWORD). Plan: M0 free on GCP CENTRAL_US, project "ARGOV Championship", cluster argov-championship, user argov_stage82_runtime readWrite@argov_stage82_champ scoped to cluster, IP access 34.16.56.64/32 only.
- 66f3450 not imported into /app; preflight to run from scratch copy. STUDIO82_ENABLED / STUDIO82D_RELEASE_APPROVED unset.
- 2026-12-31 Atlas provisioned: project ARGOV Championship 6b35f21bd89881696d2e1756 (org 69ac1c8c7f876f98744a9ff1; saved ATLAS_ORG_ID value is malformed), M0 GCP CENTRAL_US cluster argov-championship (host argov-championship.malk54w.mongodb.net), access list 34.16.56.64/32 only, user argov_stage82_runtime readWrite@argov_stage82_champ scoped to cluster. Provision script /tmp/atlas/provision.py (idempotent).
- atlas_scope.py preflight HOLD ATLAS_DENIAL_NOT_VERIFIED: M0 denies cross-DB with code 8000 AtlasError, not 13. Needs Codex change (accept 8000 + exact errmsg) or paid M10. STUDIO82_MONGO_URL/HOST/EXPECTED_DB_NAME card skipped by user.
- 2026-12-31: User chose password-only route. Atlas user password synced (Admin API PATCH) to secret STUDIO82_ATLAS_DB_PASSWORD; roles/scope/access list unchanged. In-memory composed URI → preflight reaches only HOLD ATLAS_DENIAL_NOT_VERIFIED (code 8000). STUDIO82_MONGO_URL secret currently holds placeholder `<db_password>` (invalid; to be retired by Codex change). Codex brief: staging/STAGE82D2_CODEX_BRIEF.md.
- 2026-12-31 ed423fc (237/237): STUDIO82_ATLAS_DB_PASSWORD rotated by user (33 chars) and synced to Atlas. Real atlas_scope preflight PASS (password mode). Exact 8000 errmsg confirmed. Plan: staging/STAGE82D2_PLAN.md (migration via temporary migrator user; registration blocked on Codex scoped management route; ensure_schema seeds default gpt-4.1-mini approved — needs decision).
- 2026-12-31 f46c9b5 (241/241) Stage 82-D3 source verification PASS; runtime preflight PASS; no migration executed. Report staging/STAGE82D3_VERIFICATION.md. Remaining: dedicated recovery (Codex), migrator user + STUDIO82D_MIGRATION_APPROVED (Owner approval), STUDIO82_MONGO_AUTH_MODE env on import.
- 2026-12-31 Migration attempt 1 (Owner-approved): migrator created 201 (readWrite+dbAdmin@champ, cluster scope, deleteAfter 2h), migrate_championship → generic HOLD (non-IsolationError exception), champ DB still 0 collections; migrator deleted (204, GET 404); runtime preflight PASS; shared 59 orgs same hash. Evidence staging/evidence/s82d4_migration_attempt1.json. Scripts in /root/s82. Awaiting approval for one diagnostic rerun.
- 2026-12-31 Migration attempt 2: KeyError MONGO_URL (agent harness). Attempt 3 (MONGO_URL passed for module load): ensure_schema created 37 collections (36 + restore_journal), 0 docs, model_registry 0; then TypeError at migrate_championship.py:39 (`async for` over un-awaited Motor list_collections) → no verification, no stage82d:schema marker. Read-only runtime check: validators 0 mismatches, 69 indexes 0 mismatches. Migrator deleted (404). Rerun now blocked by TARGET_NOT_EMPTY guard → needs Codex fix (await list_collections + verified-resume path for exact empty-schema). Evidence s82d4_migration_attempt3.json, s82d4_schema_readonly_check.txt.
- 2026-12-31 D5 5fd1ffa (247/247): Owner-approved single verify-existing run PASS. Marker stage82d:schema (verified, stage82d3, 36) is the only document in argov_stage82_champ (37 collections). Migrator deleted (404). Runtime preflight PASS. Shared unchanged (59 orgs c7d71e330b544daa, usage 24). Evidence staging/evidence/s82d5_verify_existing.json. Next: user deletes STUDIO82D_MIGRATOR_PASSWORD secret; recovery fault test in separate Atlas project "ARGOV Recovery Test" (awaiting creation + approval). /root/s82/d5_verify.done guards rerun.
- 2026-12-31 Stage 82-E: Atlas project ARGOV Recovery Test 6b360c56d89881696d6a1721 (SA roles cluster creator, db access admin, network access manager, read only), free M0 argov-recoverytest (argov-recoverytest.nctaqxc.mongodb.net), access 34.16.56.64/32. Attempt 1 (db d4): harness KeyError MFA_ENCRYPTION_KEY (agent env) → d4 retained contaminated. Attempt 2 (db d4b, full backend .env loaded): preflight PASS, migration PASS, migrator revoked, tests/stage82d4_recovery_atlas.py PASS (3 PASS lines). All test users deleted. Champ unchanged (marker only), shared unchanged (59 orgs c7d71e330b544daa, usage 24, audit 2381 before=after). Evidence staging/evidence/s82e_*.
- 2026-12-31 Stage 82-E2: imported 39 files from 5fd1ffa into /app (backup /root/backup_pre_d5, list in IMPORTED_FILES.txt); /app manifest 247/247. backend/.env +STUDIO82_MONGO_AUTH_MODE=password, +STUDIO82D_RECOVERY_ENABLED=preview. Recovery ready at startup (generation rotates on restart). Route security 25/25 (staging/acceptance/s82e2_routes.py), Stage 59 18/18, TrialLens 16/16, usage 24; original 59 orgs hash unchanged (+3 synthetic regression orgs). Owner accepted deferral of real provider-charge interruption + full restore tests. Approval sequence in staging/STAGE82E2_RESULTS.md. Management/live/release/recovery-verified OFF.
- 2026-12-31 Stage 82-F prep: allowlist +gnreddymail@gmail.com, +triallens-service@argov.ai; pins OWNER user_3NVIuuBuP1DHamEYrsEfoHRqHwq, REVIEWER user_3NVJ81HKZJRgbVH5wgEXrClJ84V, ORG b2fbd189-5778-4004-9af9-291fa7818312, AGENT c3105912-01b1-45a4-8113-aa0559564d17, BUDGET 1. Management OFF until service identity registered (Namecheap alias needed). Blockers B1–B4 in staging/STAGE82F_SETUP.md (B2: keyEnv ARGOV_KEY_* vs EMERGENT_LLM_KEY needs Codex).
- 2026-12-31 Stage 82-F e30076c (250/250): imported models.py, managed_model.py, test, STAGE82F.md, source.json (backup /root/backup_pre_f). .env: STUDIO82_MODEL_PROFILE=triallens82-gpt54mini, STUDIO82_MODEL_ID=gpt-5.4-mini, STUDIO82_MANAGED_MODEL_URL=https://integrations.emergentagent.com/llm/chat/completions, ARGOV_MODELS single championship entry (rates 0.75/0.75/4.5 USD per M from D2 receipt headers; releaseVersion gpt-5.4-mini; region unspecified). Catalog accepts only for org-b2fbd189…; inference refused until live gates. Routes regression 25/25.
- 2026-12-31 Stage 82-F: service identity verified (user_3OEUQ0XmY6cGtUcAYO6z4mNgoDH, triallens-service@argov.ai, email_code verified, platform_role user, distinct from cloud.admin) and pinned (STUDIO82D_SERVICE_USER_ID = STUDIO82_SERVICE_USER_ID). Owner attested reviewer independence. STUDIO82D_MANAGEMENT_ENABLED=preview set; live/release/recovery-verified OFF. Management-on denial tests 65/65 (staging/acceptance/s82f_management_on.py; evidence s82f_management_on_denials.json). Champ DB still empty of orgs/users/policies. Console: /api/championship82/console. Onboarding: staging/STAGE82F_ONBOARDING.md. Release step needs real evaluation evidence.
- 2026-12-31 Console auth fix: new React route /championship82 (frontend/src/pages/Championship82.jsx) using Clerk getToken({skipCache:true}) Bearer per request; App.js route added (manifest mismatch App.js only — Codex to mirror). Legacy /api/championship82/console is cookie-only (expires ~60s) — do not use. STUDIO82_MODEL_LIMIT=10 added (join/billing need it). Testing report iteration_9: open backend findings R-BUG-180 (no MFA elevation check on management), R-BUG-181 (state readable by pinned non-Owner), 185/186/188 (non-atomic join/draft/publish retry) — for Codex.
- 2026-12-31 Draft 404: request never reached backend (no log entry; non-JSON 404 from network path). Atlas: org/3 memberships/workspace present, 0 agents (no partial save). Fix: draft retry idempotent when exact fixed draft already saved; console flags non-Studio responses; refresh/submit status ordering. Manifest refreshed to 251 (incl. Championship82.jsx). Codex patch: staging/codex/stage82f_console_draft.patch (applies clean on e30076c → 251/251).
- 2026-12-31 20:30 Stage 82F consolidated verification: HOLD. Pod egress IP changed to 35.193.209.116 (on Emergent list) → Atlas allowlist (34.16.56.64 only) blocks championship DB; recovery HOLD. CPVIA workbooks not supplied. Offline: all PASS. Report staging/STAGE82F_REPORT.md, evidence staging/evidence/stage82f_evidence.zip, rollback /root/rollback/stage82f_20261231T202757Z.

## Stage 83B readiness assessment (2027-01-01)
- Read-only. Decision: STAGE 83B — PARTIAL READINESS, IMPLEMENTATION REQUIRED.
- Stage 83 Studio source 1b43899 verified (253/253, 5/5); not yet in runtime (safety83.py, tests/stage83.py, STAGE83.md missing; stage82_service.py at e30076c).
- Blockers: Atlas unreachable (egress now 34.170.12.145), championship records/policies/release missing, STUDIO82 keys/TRIAL_ORG/PROMPT_SHA256/gates missing, management mode ON (mutually exclusive with service).
- Gaps for Codex: S-1 server-side HOLD suppression, S-2 audit model/cost label, S-3 persisted human review.
- Package: /root/stage83b and /app/staging/evidence/ARGOV-Studio-Stage83B-Readiness-Assessment.zip
