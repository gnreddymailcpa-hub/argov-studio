# Stage 26 • Governed routing in Workflows

Import the reviewed emergent-staging commit into an isolated preview and restart the backend to create the routing_runs collection. Existing agents and schedules need no bulk migration. Preserve credentials, identity settings and private data. Leave payments and external actions disabled.

## Walkthrough

1. Open Workflows and select Try priority routing. Set the condition to Starts with. Run now. The urgent example takes the priority path. Change the input to see the other path. Conditions also support contains, equals and ends with, ignoring case.
2. Open Reuse saved steps. Select a workflow in the workspace and copy its route or append a step with its nested branches. Copies are independent and retain literal step text. Trigger inputs, execution history and permissions are excluded. Inspect text before reusing it.
3. In an organization with an independent Owner, add Owner review inside a branch. Run as Editor with a matching input. The system computes the deterministic path privately, then withholds all results until approved. Review the saved workflow in Studio and the request in Governance. Another Owner approves or rejects it. Refresh run history and run the unchanged workflow again after approval. A fresh run consumes the grant once. Multiple matched checkpoints require one approval for the exact route. No second Owner means no self-approval. Review checkpoints cannot run unattended.
4. Under Server routing, Owners choose manual and scheduled, manual only, independent approval for every run, or pause. The policy applies across the workspace to saved server routes. Changes invalidate earlier route approvals. A blocked background job pauses when due. Review and recreate it if needed.
5. Set zero, one or two retries for transient errors during preflight and pure routing. The server uses short exponential delays. Invalid routes, refusals and approval consumption are never retried. Run history shows the last 30 requests with status, attempts, trigger, elapsed time, agent ID and run ID. Owners see workspace activity, Editors see their own. Inputs and outputs are excluded.
6. Schedule a text and condition route for one minute, leave Studio, then return and check Last run. Repeated delivery with the same request ID is rejected. Scheduled IDs derive from schedule ID and due time. An intentional new click creates a new request. Interrupted runs are marked at startup. In-flight schedules pause for review after restart.

## Limits and verification

Server routing handles text, conditions and independent review. Scheduled routes handle only text and conditions. They make no paid calls. Mixed AI, tool and team workflows remain interactive and use their existing permissions and metering. Confirm in this tab is a local prompt. It cannot grant independent approval. Browser repeats require an open page. No general-purpose unattended external execution, automatic resumption after approval, or exactly-once delivery guarantee is included.

Run python -m pytest -n0 tests with the disposable test environment from STAGE25_RETEST.md. Use tests/routing_browser.cjs and tests/runtime_browser.cjs with separate fresh synthetic workspaces. Set TIMED_SCHEDULE=1 for the runtime test with a verified and allowlisted synthetic account. Hosted acceptance and real MFA remain separate checks.
