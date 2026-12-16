# Stage 24 • Workspace model controls

Sync emergent-staging and restart the backend. Existing workspaces continue with the managed GPT-4.1 mini route. Open AI Costs → Manage workspace model as Owner. Select one route, check the region and rates, tick approved agents and apply. The choice affects future draft and published calls, teams and workflows. AI drafting uses this workspace route without an agent. A new agent needs explicit approval for a custom route. Switching back to default restores the original per-agent model checks. Suspensions, governance, platform model blocks and budgets still apply.

## Provisioning

Set ARGOV_MODELS in the server environment to a JSON array. Replace the workspace with the exact internal org-UUID or person-userID. Each profile belongs to one workspace. Use unique immutable route IDs. For example:

```json
[
  {"id":"local","workspace":"person-TEST","provider":"ollama","model":"demo","region":"local","billing":"local","url":"http://127.0.0.1:11434/v1/chat/completions","input":0,"cached":0,"output":0},
  {"id":"partner","workspace":"org-UUID","provider":"partner","model":"example","region":"eu","billing":"customer","keyEnv":"ARGOV_KEY_PARTNER","url":"https://example.invalid/v1/chat/completions","input":1,"cached":0.5,"output":2}
]
```

Use actual provider contract rates in USD per million tokens. Example rates are illustrative. Store the customer's secret separately as ARGOV_KEY_PARTNER in the deployment secret manager. Use billing managed for an Argov-paid profile. Rotate credentials by replacing the referenced secret and restarting. No keys belong in the JSON, Studio, chat or Git. A local profile counts toward customer-side usage without consuming managed credits.

Only OpenAI-compatible Chat Completions endpoints accepting max_tokens and providing token usage are supported. Tool-enabled agents also need function calling. Local loopback runs on the backend host, never the user's phone. For remote inference use an authenticated HTTPS endpoint reachable from the backend. Region is a declared property. Verify provider processing, storage and logging terms separately.

Set ARGOV_ROUTE_ALLOWLIST to e.g. `{"org-UUID":["partner"]}` to enforce a fixed provider and region even for Owners. Omitted workspaces allow default and their provisioned routes. An empty list pauses that workspace. A missing or modified profile blocks calls until reselected. No automatic fallback. The staging cap includes estimated costs from all routes. Unknown usage follows the existing unconfirmed reservation process.

## Verification

Run tests/test_stage22a.py with isolated MongoDB. The model test mocks the HTTP response and checks workspace boundaries, owner access, agent approval, stale saves, server key handling, rate accounting, loss of the configured route, allowlist and return to default.

Run tests/models_browser.cjs using the disposable Chromium harness described in STAGE23_LIBRARY.md with the local profile above scoped to its synthetic identity. Check phone selection and desktop reload. This exercises settings only. Before customer use, verify real provider connectivity, token reports, tool compatibility and regional controls with authorized test credentials and synthetic data. No hosting, checkout or provider purchase is required for the automated tests.
