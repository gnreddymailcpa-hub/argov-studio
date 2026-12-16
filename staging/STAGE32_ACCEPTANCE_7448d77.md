# Stage 28–32 Hosted Acceptance: candidate `7448d77` (16 Dec 2026)

## Method
- **Source:** `emergent-staging` `7448d77d1d0c94985c31ff813ed0672487ff9595`, which includes Stages 28–32 and `bd4aad2`. `emergent/` imported (51 files). No new Python or JS dependencies.
- **Preserved:** Clerk authentication, database, `.env` (Super Admin `cloud.admin@argov.ai`) and branding.
- **Disabled:** payments, connectors and OAuth keys are unset. Nothing was published or pushed.
- **Hosted checks:**
  1. **Real Clerk sessions** against the preview:
     - Owner `alice+clerk_test@example.com`;
     - Editor, then Viewer, `bob+clerk_test@example.com`.

     Script: `staging/acceptance/r32_hosted.py`. Results: `evidence/r32_hosted_api.json`. Organisation: `53a817b1…` ("Stage 32 1797436058").
  2. **Chromium browser sessions** signed in through the Clerk form:
     - Owner: desktop at 1366 px and phone at 390 px.
     - Viewer: desktop.
- **No model calls.**

## Executed suite (`evidence/s32_pytest.txt`)
**54 passed, 2 failed** on the first full run.
1. `test_m3b_restore_legacy_approvals` failed only because mongod crashed mid-run and left a restore journal in the disposable test database. After that database was cleaned, it **passed** on rerun.
2. `test_stage29_keys_and_transfer` **fails in this workspace layout**. The `scripts/portable.py` guard uses `Path(__file__).parents[3]` as the repository root:
   - in the GitHub layout (`emergent/backend/scripts`) that is the repository;
   - in the Emergent runtime layout (`/app/backend/scripts`) it is `/`, so **every transfer path is refused**.

   This is a genuine deployment-layout defect for the portable MongoDB transfer. It was not fixed (no remediation was approved).

## Matrix
| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Four navigation pillars (Build, Connect, Operate, Govern) plus Workspace, desktop | PASS | `r32_owner_nav_1366.jpeg`; navigation text recorded |
| 2 | Phone menu at 390 px: toggle opens (`aria-expanded` false → true), no horizontal overflow | PASS (emulated) | `r32_owner_phone_menu_390.jpeg`. A physical Android device was not tested |
| 3 | Organisation continuity: Studio → Operations/Governance links carry `?org=`; Governance "Back to Studio" returns to the same organisation | PASS | cross-links recorded; Viewer returned to "Stage 32 · Viewer" (`r32_viewer_studio_1366.jpeg`) |
| 4 | Owner: create organisation, invite, save | PASS | API checks |
| 5 | Independent approval: requester cannot self-approve; another Owner approves; the route runs once | PASS | API checks |
| 6 | Attribution: approved by Owner, used by Editor | PASS | `decided_by` alice, `used_by` bob; card "Approved · used" (`r32_viewer_governance_1366.jpeg`) |
| 7 | Route explanation no longer says "Draft test run" | PASS | "Saved workflow runs on the server under workspace routing policy." |
| 8 | Paused route blocks runs | PASS | API checks |
| 9 | Saved skill and document | PASS (private by design) | Editor saves return 200; the Owner cannot see them until they are submitted. Organisation submission and review were not exercised |
| 10 | Customer limits: Owner sees Pilot plan, 10 seats and 500 requests; Editor gets 403 | PASS | `/api/subscription`; Organizations card |
| 11 | Operations dashboard, export, service targets (Owner); Editor and Viewer get 403 | PASS | `r32_owner_operations_1366.jpeg` |
| 12 | Reversible test incident: Editor cannot record it; an open incident blocks AI runs; resolve clears it; evidence export works | PASS | API checks |
| 13 | Governance Responsible AI and AI sovereignty panels (Owner) | PASS | `r32_owner_governance_1366.jpeg` |
| 14 | Viewer: read-only catalog, limited navigation (Dashboard, My Agents, Governance, Security & Privacy, Organizations, Quick guide, Support), no Suspend control | PASS | `r32_viewer_studio_1366.jpeg`, `r32_viewer_governance_1366.jpeg` |
| 15 | Viewer: Operations returns the owner-only message; library create 403; inventory readable | PASS | API checks and browser |
| 16 | Administrator tenant list without MFA elevation returns 403 | PASS | API checks |
| 17 | Editor browser journey | PARTIAL | Editor permissions were checked through real sessions via the API, not in a separate browser session |
| 18 | Administrator MFA journey and customer limit changes (Super Admin) | BLOCKED | needs `cloud.admin@argov.ai` |
| 19 | Deployed SHA, hosting region, backup recovery and capacity evidence | BLOCKED | not deployed; requires platform support |
| 20 | Portable MongoDB transfer | FAIL (workspace layout) | `test_stage29_keys_and_transfer` |
| 21 | Preview database stability | FAIL (preview) | mongod crashed during the suite; the open-file limit had reset to 1,024 after a restart. Raised again temporarily |

**Totals:** 17 PASS, 1 PARTIAL, 2 BLOCKED, 2 FAIL. Item 9 is counted as PASS.

## Observations
- In the Viewer's Governance screen, one **Approve** button is rendered in the Approvals list. The server refuses Viewer actions, but the control should not be shown.
- `/reviews?org=` opens Studio's personal workspace rather than a review screen. Responsible AI is reached through Governance.
- The F401 lint findings (unused imports) in `operations.py`, `schedules.py` and `studio.py` are not blocking.

## Expenditure
- Import, one suite run with a rerun, one hosted API script and three browser sessions.
- No remediation was started.
- Fixing items 20 and 21 needs approval. Item 20 is about 2 credits through Codex or here. Item 21 is a platform limit.
