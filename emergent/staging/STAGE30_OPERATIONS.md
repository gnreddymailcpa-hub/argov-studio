# Stage 30 · Operations

Open Governance, choose a workspace and follow Operations dashboard. The dashboard and export are restricted to workspace Owners. Personal workspaces use their own scope. The page checks for changes every minute while visible and supports manual refresh.

## Reading the numbers

- Periods are rolling 24-hour, seven-day and thirty-day windows. AI success is completed calls divided by completed plus failed calls. Unknown results stay separate. No calls means no percentage.
- Cost and charge are separate ledger totals in USD. Unconfirmed calls count at their reserved amount. Input tokens include cached input. Cost can include customer keys even when Argov charges zero.
- Route time covers completed and failed server workflows started in the window. The default warning thresholds are 99 percent AI success and 2,000 ms per route. Owners can change these. Thresholds evaluate the selected window, not contractual uptime.
- Agent performance counts execution audit events. A single interaction can produce several events. Quality is the latest human score for the current agent version. Missing or stale scores display a dash.
- Incidents and paused schedules reflect current state regardless of period. Alerts appear in the dashboard. No external notifications are sent.

## Recovery and evidence

Check access, policies, model availability and open incidents before resuming. Only the original scheduling Owner may resume a paused schedule. Argov validates the workflow digest, interval policy and scheduler availability, and schedules the next interval. The worker checks permissions and governance again. No immediate replay, charge correction or automatic retry of paid model calls occurs. Changed workflows need a new schedule.

Export downloads the dashboard and the latest 500 audit events in the selected window. It omits prompts, outputs, argument values and private chats. Treat identifiers and agent names as confidential. Exports, target changes and resumes are audited.

## Checks

Run pytest -n0 tests against an isolated database. tests/operations_browser.cjs uses the Stage 28 synthetic loopback harness with the actual Operations component and backend. Repeat role, workspace selection, alerts, recovery and export checks in the hosted preview before deploying.
