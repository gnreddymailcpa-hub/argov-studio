# Stage 44 acceptance · commit 8b91577 (emergent-staging)

Imported `emergent/` only. Env files, MongoDB data (29 agents, 7 users), Clerk auth, Super Admin `cloud.admin@argov.ai` and branding were kept. Payments, publishing, external deliveries and paid AI were off. All data was synthetic.

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Backend regression suite | PASS 87/87 | evidence/s44_pytest.txt |
| 2 | Local recovery drill (recovery44.py): worker killed, stale claim rejected, 1 of competing claims wins, backup intact, restored schedule paused, 0 external calls | PASS | evidence/s44_recovery_drill.txt |
| 3 | postgres43.cjs --review (delayed review, reload, same-run recovery, cancel, 390 px layout) | PASS | evidence/s44_pg43_review.txt |
| 4 | postgres43.cjs and dataset42.cjs regressions | PASS | evidence/s44_pg43.txt, s44_dataset42.txt |
| 5 | Hosted step 1: Editor saves, run held, no self-approval | PASS | evidence/s44_hosted.json |
| 6 | Hosted step 2: separate Owner approves, resume on same run ID, new attempt (claim 2), stale tab refused, replay refused | PASS | s44_hosted.json |
| 7 | Hosted step 3: cancel while waiting, removed user, suspended approver, changed workflow, paused policy all refused before release | PASS | s44_hosted.json |
| 8 | Hosted browser: Workflows → Server routing → expand run → Resume run → completed, attempt 2 timeline, button gone | PASS | evidence/s44_resume_before.jpg, s44_resume_after.jpg |
| 9 | Hosted step 4: repeat with approved synthetic Excel dataset | NOT RUN | Dataset routes covered by Stage 43 hosted run only |
| 10 | Hosted PostgreSQL journey | BLOCKED | No PostgreSQL profile configured |
| 11 | Zero AI usage in hosted run, no deliveries | PASS | usage_events unchanged |
| 12 | Source manifest check | FAIL (known) | Only test files differ: local verification markers in test_stage37–44 |

Hosted totals: API 18/18, browser 1/1. Test org: `95bdeb71-ca44-49bf-9c75-fa948ef09acf`.

Limitations: MongoDB open-file limit is 65536 at runtime only (support request pending). Deployment recovery, real provider receipts and physical devices are outside this evidence.
