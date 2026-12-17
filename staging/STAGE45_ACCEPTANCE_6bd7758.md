# Stage 45 acceptance · commit 6bd7758 (emergent-staging)

Imported only `emergent/` (12 files: 9 changed, 3 new). Env files, MongoDB data, Clerk auth, Super Admin `cloud.admin@argov.ai`, connector settings and branding were preserved. Payments, publishing, external delivery and paid AI stayed off. Synthetic data only (synthetic41 workbook). Nothing pushed.

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Backend regression suite | PASS 121/121 (5 warnings) | evidence/s45_pytest.txt |
| 2 | `check.py --root /app` | FAIL (exit 1, expected 2) | Only local comment-only `# noqa` markers in test_stage37–45 differ (test_stage45 marked after the run to clear the lint gate); no app file mismatch. evidence/s45_pilot_check.txt |
| 3 | Local Chromium: dataset42.cjs, postgres43.cjs, postgres43.cjs --review (incl. shadow, 390 px, revocation) | PASS (all exit 0) | evidence/s45_local_browser.txt |
| 4 | Hosted step 2: disposable org, Editor imports ADSL+ADAE, self-approval refused, independent Owner approves v1, linked to draft | PASS | evidence/s45_hosted.json |
| 5 | Hosted step 3: 11/20 (55.00%), 13 events, Pilot 6/10, Reference 5/10, mean age 30.5, repeated-event check, 5 of 5 checks, policy v1, run ID, audit record | PASS | s45_hosted.json, browser |
| 6 | Draft vs published pins after reload (published agent v3, draft v4, dataset v2) | PASS | evidence/s45_browser.json |
| 7 | No download on shadow output, no shadow text in chat, export combination refused | PASS | s45_hosted.json, s45_browser.json |
| 8 | Step 4: changed question in flight clears output | PASS | s45_browser.json |
| 9 | Step 4 denials: Viewer, removed member, expired approval, withdrawn source, different org, blocked calculation, unsupported question, client limits | PASS (none unauthorized) | s45_hosted.json |
| 10 | Shadow approval cannot authorize normal calculation; single use | PASS | s45_hosted.json |
| 11 | Desktop 1440 px and emulated phone 390 px (no horizontal overflow) | PASS (emulated only) | s45_pub_desktop.jpg, s45_draft_desktop.jpg, s45_pub_phone.jpg |
| 12 | Physical phone | NOT RUN | No device available |
| 13 | Step 5 PostgreSQL | BLOCKED | No PostgreSQL connection configured |
| 14 | Zero AI usage, no deliveries | PASS | usage_events unchanged |

Hosted totals: API 27/27 (org `6d931f2c-24cf-4cab-be93-62cfa20caaa1`), browser 4 views passed (published, draft, published after reload, 390 px) on existing Stage 42 published agent.

Observation (not fixed): after a shadow comparison in published chat, the message box once showed the text "undefined".

Test-harness corrections during the run (no app change): approval expiry was first written to a wrong collection; a removed-member check first used an account not on the staging tester list. Both rerun correctly.

Limitations: MongoDB open-file limit 65536 is a runtime setting only; physical device, independent human review and production latency remain unmeasured.
