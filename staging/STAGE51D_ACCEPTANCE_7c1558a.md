# Stage 51D hosted acceptance · commit 7c1558ae2ff4813366b5d153e7e69b7610c43680

Imported only `emergent/`: 23 changed files from 0e6b843 through 7c1558a. The platform root `.gitignore` was kept, with `backups/` and `*.json.gz` appended. Data, agents, Clerk sign-in, credentials, branding, settings and earlier evidence were preserved. No app code was changed. Nothing was published or bought, and nothing was pushed. Usage events were unchanged.

Items 7 (PostgreSQL), 8 (drift and rollback) and 10 (database restart limit) are excluded by instruction.

| # | Area | Result | Evidence |
|---|---|---|---|
| 1 | ARG-S47-01 fixed: "Forget all" shows for Owner, Editor and Viewer on desktop, 768 px and 390 px. Confirm dialog, then "Private review references cleared." | PASS | s51_*_privacy_*.jpg, s51_browser_editor_viewer.json, s51_browser_owner.json |
| 2 | ARG-S45-01 fixed: message box empty (no "undefined") in published chat after picking a source, after shadow compare, and after reload; also in draft chat | PASS | s51_browser_owner*.json, s51_browser_editor_viewer.json |
| 3 | Published agent answers from Excel: 11/20 (55.00%), 13 rows, Pilot 6/10, Reference 5/10, source v2. Same after reload. Unapproved question refused, no AI fallback | PASS | s51_pub_answer_after_reload.jpg, s51_s43_excel.txt (13/13) |
| 4 | Owner, Editor, Viewer and outsider permissions on connections, catalog and release panel. Viewer sees limited navigation | PASS | s51_roles.json (12/12), s51_releases.json (6/6) |
| 5 | Workflow recovery and approvals: held run, no self-approval, same run ID on resume, stale tab and replay refused, cancel, suspended, removed and changed cases | PASS | s51_s44.txt (18/18) |
| 6 | Private memory and erasure: opt-in, isolation, duplicate events, change block, expiry, limit, forget, forget-all | PASS | s51_s47.txt (32/32) |
| 7 | Governance and model release screen: Owner sees "Model releases · Standard model policy" with no profiles. Others get 403. Personal workspace refused | PASS (screen only; drift and rollback excluded) | s51_owner_release_panel.jpg |
| 8 | Layouts: My Agents, Security & Privacy and Reviews at 1440, 768 and 390 px; no sideways scrolling | PASS (emulated, no physical device) | s51_owner_*_{desktop,tablet,mobile}.jpg |
| 9 | Security headers: HTML has CSP (frame-ancestors limited), nosniff, no-referrer, Permissions-Policy; API has nosniff and no-referrer. **No HSTS on the preview response** | PARTIAL | s51_headers.txt |
| 10 | Sign-in journeys: signed-out landing, ticket sign-in for 3 roles, sign-out and switching user | PARTIAL: Super Admin two-factor sign-in, elevated access and account recovery need the owner | s51_browser_*.json |
| 11 | Backend suite | PASS 173/173 | s51_pytest.txt |
| 12 | Source check against the 207-file list | FAIL (exit 1): only the 12 marked test files below; 195 match | s51_pilot_check.txt |
| 13 | PostgreSQL, drift and rollback, database restart limit | BLOCKED (excluded) | – |

No privacy, permission or data-integrity failure was found.

## Comment-only test markers (local, not application code)
`# noqa: F811` on pytest fixture parameters, required by the platform lint gate:
- test_stage37, 39, 40, 41, 42, 43, 44, 45, 46, 47 and 48 (added in earlier stages)
- test_stage49.py line 13 (added this stage)

## Harness notes
- The Stage 43 script reused fixed request IDs in the same organization and was refused as a replay (correct behaviour).
- After Stage 44, approved runs continue through resume. I updated the script to use unique IDs and resume; it then passed 13/13.
- The Editor release POST returned 422 because the body failed validation before the role check. A role denial is still covered by GET 403.

Test organizations: 9a204ff4 (roles and releases), d1bd29d9 (recovery), e93fb308 (private memory), 474cfe40 (published Excel chat).
