# Stages 26–27 Hosted Acceptance: candidate `9c980f1` (16 Dec 2026)

## Scope and method
- **Source:** `emergent-staging` `9c980f1abd4315beef30d4655e1c5ab7243a8b58`, which includes Stage 26 `f6227ad` and Stage 27. `emergent/` imported (17 files). No push.
- **Preserved:** data, Clerk authentication, branding and `.env`, all unchanged.
- **Disabled:** `ARGOV_CONNECTIONS`, `ARGOV_CONNECTORS` and OAuth keys are unset; payments and publishing are off.
- **Hosted execution against the preview:**
  1. **Real Clerk sessions:** Alice (Owner) and Bob (Editor, then Viewer).
     - Stage 26–27 checks: `staging/acceptance/r27_hosted.py`, results in `evidence/r27_hosted_api.json`.
     - Stage 22B–25 regression rerun on this candidate: `evidence/r25_rerun_on_9c980f1.log`.
  2. **Chromium sign-in through the Clerk form**, with Studio and Governance captured.
- **No model calls, no external provider calls.**

## Executed backend suite
**50 passed** (`evidence/s27_pytest.txt`).

## Matrix
| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Stage 22B–25 regression on 9c980f1: roles, publication status after reload, concurrent chat, activity, 1-min schedule, Viewer limits | PASS 24/24 | `r25_rerun_on_9c980f1.log` |
| 2 | Routing workflow with an Owner-review branch: Editor run withheld (403, no output) | PASS | `r27_hosted_api.json` |
| 3 | Repeated request ID rejected (409) | PASS | same |
| 4 | Requester cannot self-approve (403); an independent Owner approves (200) | PASS | same; `r27_governance_approvals_1280.jpeg` (Pending + "Approved · used") |
| 5 | Approved route runs once with deterministic output; the next run is withheld again (grant consumed once) | PASS | output "Review Priority request" |
| 6 | Run history: Editor sees own runs, no inputs stored | PASS | statuses `pending_approval`/`completed`, attempts recorded |
| 7 | Routing policy: Editor cannot change it (403); Owner pause blocks runs; Owner restores it | PASS | same |
| 8 | Condition "contains", ignoring case | PASS | "Fast lane an urgent case" |
| 9 | Review checkpoints cannot be scheduled (400) | PASS | same |
| 10 | Text+condition route scheduled at 1 minute executes on the server and is recorded as scheduled; Owner stops it | PASS | run `dcd1e78f…`, `scheduled=True`, trace Matched → Format text. One script check misread a field name; re-evaluated from the stored record (noted in the JSON) |
| 11 | Workflows screen: priority routing, Reuse saved steps, Owner review step, Run monitor, Background schedules, Server routing | PASS | `r27_workflows_routing_1280.jpeg` |
| 12 | Connection library with no configuration: "No providers configured" and an empty list | PASS | `r27_integrations_1280.jpeg`; `GET /api/connections` → `[]` |
| 13 | Editor cannot grant connection access (403); Owner cannot grant an unprovisioned connection (404) | PASS | `r27_hosted_api.json` |
| 14 | Viewer cannot run server routes (403) or manage connections (403) | PASS | same |
| 15 | Real OAuth consent and provider health/data (Google, Microsoft, HubSpot, PostgREST, MCP) | BLOCKED | needs provisioned profiles and secrets (kept unconfigured by instruction) |
| 16 | Administrator MFA | BLOCKED | needs admin@argov.ai |
| 17 | Interrupted-run marking at startup, plus pausing in-flight schedules after restart | NOT RUN (hosted) | covered by the executed suite |

**Totals: 14 PASS, 2 BLOCKED, 1 not run on the hosted preview, 0 FAIL.**

## Observations (no defect raised)
- **Approval reason wording:** the route request says "Draft test run (browser configuration) is monitored". The run was a saved server route, so this wording may confuse reviewers.
- **"Used by" on the approved request:** the card shows "Approved · used by alice". This appears to record the approver rather than the Editor whose run consumed the grant. Accountability should be confirmed.
- **Preview database:** mongod still runs with the temporary 65,536 open-file limit. The default after a restart is 1,024.

## Credits
Import plus verification was kept to the minimum: a few scripted hosted runs and three browser sessions. Exact usage is shown in your account balance. No further work was started.

## Workspace deviation from 9c980f1
- `backend/core/routing.py` lines 18-19: `type(x)!=int` changed to `type(x) is not int` to clear a blocking lint check (E721). Behaviour is identical; the Stage 26 test passes. Apply the same change upstream, or accept it when re-importing.
