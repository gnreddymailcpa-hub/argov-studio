# Stage 22B staging operations

Use the emergent directory from the verified GitHub revision. Compare against the current Emergent workspace first. Preserve the managed database, environment settings and any private changes. Never upload workspace history, local credentials or backups. Rebuild the API and frontend together. Keep live payments disabled.

## Team runs

In Teams assign a saved agent to every role. One agent can serve several roles. Preview handoffs without model calls first. Run team sends the saved team ID, workspace revision and objective to the API. The server loads saved roles and agent definitions, then requests a plan, specialist results and a final review. Sequential specialists receive earlier contributions. Parallel specialists work independently. The maximum is eight specialists. Each model request goes through the regular tenant, policy, approval, budget and audit path. A stopped or failed team may already have incurred costs. No automatic retry or resume of partially completed teams. Avoid sensitive data in shared team objectives and saved team history.

## Schedules

In Workflows save a text or branch workflow and select an interval. Owners can choose Schedule on server. Repeat in this tab retains interactive behavior while Studio stays open. Background runs exclude model calls, external tools, team steps and human approvals. They record the route and last run metadata without storing result text in the schedule. Refresh schedules to see changes. Stop and recreate paused jobs after review.

The FastAPI process polls MongoDB every ten seconds. A single atomic claim reserves each tick. The worker checks the initiating user's stored verification, staging allowlist, current ownership, workspace, workflow fingerprint and current agent governance. Closing a tab does not cancel server schedules. If the entire app sleeps, runs wait for the API to return. Missed ticks are not replayed. Server clocks must be synchronized. Deleting an identity externally requires removing it from the local allowlist or revoking its workspace access too. Restore from a complete backup pauses imported schedules. After a crash follow M3D_CANDIDATE.md for stale request slots before restarting.

An elevated Super Admin can pause or resume background runs from Admin security. Pausing blocks new runs. In-progress runs may finish.

## REST and MCP

The server reads ARGOV_CONNECTORS from deployment settings. Leave it empty or set it to [] to disable the catalog. Use unique lowercase IDs across the deployment. Each entry fixes one workspace, agent, endpoint and optional MCP operation. Only configure reviewed services with restricted credentials and network egress controls. Example using a deliberately non-routable service name:

    [{"id":"demo_stock","scope":"org-<organization UUID>","agentId":"<agent UUID>","label":"Check inventory","kind":"MCP","url":"https://inventory.invalid/mcp","operation":"lookup_stock"}]

Set the optional bearer secret in ARGOV_TOKEN_DEMO_STOCK through the hosting secret manager. Never put credentials in the catalog. Use GET or POST for REST and omit operation. GET arguments are query parameters and can appear in provider logs. POST sends JSON. MCP supports JSON responses to initialize and tools/call with a session header when supplied. Streaming-only MCP servers and OAuth discovery are outside this build.

In Integrations choose a saved agent, add an approved tool, enable it, wait for save, then review the exact arguments before a manual call. Interactive workflow calls also require confirmation. External model-directed calls remain disabled. Approval policies can require a second reviewer. The browser cannot supply a different endpoint to the server. Verify each live integration using synthetic data and a read-only endpoint before enabling other operations. Do not retry uncertain writes automatically.

## Evidence and acceptance

Local MongoDB 7 with synthetic identities, FakeChat and mocked HTTPS providers passed 32 integration tests with seven warnings. Chromium with simulated API responses exercised Studio at 390 and 1280 pixels including starting and stopping a schedule, team output and the integrations page. The React shell compiled with esbuild. These are local checks.

Before acceptance verify the actual deployed revision, sign-up and reset, MFA, role isolation, managed database region and restore, real provider connectivity, clock behavior after a restart and browser-close scheduling. Test only approved providers within the authorized budget. No paid hosting, publication, checkout or real customer actions are authorized by this document.
