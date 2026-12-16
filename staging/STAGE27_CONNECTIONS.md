# Stage 27 · Reusable connections

In Studio → Integrations, an Owner chooses a saved agent, authorizes an account if needed, checks health, and grants access. An Owner or Editor can then add the tool to that agent, enable it, wait for a cloud save and review each request. Grant another agent access to reuse the same account. An Owner can revoke a single grant or disconnect all agents. After disconnecting and reconnecting, remove stale agent copies and add the tool again. A disconnected static profile remains provisioned until the operator removes the server key.

## Provisioning

Leave ARGOV_CONNECTIONS unset to disable the library. Configure it as a JSON list in the server environment. Replace org-EXAMPLE with the exact workspace scope. Use globally unique lowercase lib_ IDs. Reserve this prefix for new connections and rename any existing legacy connectors using it before upgrade.

```json
[
  {"scope":"org-EXAMPLE","id":"lib_drive","label":"Google Drive files","provider":"google"},
  {"scope":"org-EXAMPLE","id":"lib_onedrive","label":"OneDrive files","provider":"microsoft"},
  {"scope":"org-EXAMPLE","id":"lib_crm","label":"HubSpot contacts","provider":"hubspot"},
  {"scope":"org-EXAMPLE","id":"lib_stock","label":"Inventory view","provider":"postgrest","url":"https://db.example.invalid/inventory"},
  {"scope":"org-EXAMPLE","id":"lib_lookup","label":"Catalog lookup","provider":"mcp","url":"https://tools.example.invalid/mcp","operation":"lookup"}
]
```

- Use server secrets ARGOV_KEY_LIB_CRM, ARGOV_KEY_LIB_STOCK and ARGOV_KEY_LIB_LOOKUP for these three bearer profiles. Use a read-only HubSpot private app and a tenant-restricted PostgREST view exposing only the approved columns. No raw SQL or client-supplied filters. Use trusted HTTPS servers and restrict outbound traffic at the network boundary. Change the profile version field when changing accounts or privileges to invalidate prior grants. Never reuse IDs or revert to a retired profile version.
- Google and Microsoft require ARGOV_GOOGLE_CLIENT_ID, ARGOV_GOOGLE_CLIENT_SECRET or the corresponding ARGOV_MICROSOFT_* pair. Register ARGOV_OAUTH_REDIRECT_URI as https://YOUR-HOST/api/connections/callback with both providers. Set a dedicated persistent ARGOV_OAUTH_ENCRYPTION_KEY using Fernet.generate_key() in a secret manager. Disable access logging of callback query strings at the server and proxy before enabling OAuth. Open Studio directly on the registered host with a valid Clerk session cookie. Allow pop-ups. Complete consent within ten minutes, return to Studio and refresh. Microsoft uses organizational accounts. Access is delegated by the consenting owner to approved agents and their authorized users. Use a dedicated, restricted account.
- The vault stores encrypted provider tokens and pending PKCE verifiers separately from Studio. Scripted exports exclude the vault. A new database requires fresh grants. Disconnect clears local tokens and grants. Revoke upstream consent at the provider as well, especially before removing profiles or owners. Managed database backups may include the encrypted vault.
- Preset reads accept {} and return up to ten rows of Drive file metadata, OneDrive root entries, CRM contacts or view rows. Health checks perform the same read and discard results. MCP health checks look for the approved operation on the first tools/list page without executing it. MCP supports JSON responses over HTTPS. Streaming-only servers are unsupported. Checks are on demand. A configured status alone does not prove availability.
- Owner changes and check outcomes go to the audit log. Executions use the existing governed, manually confirmed connector route. No unattended external actions or live payments are enabled.

## Verification

Run pytest -n0 tests against disposable MongoDB with the existing staging test harness. test_stage27_library uses HTTPX MockTransport for all provider calls. tests/connections_browser.cjs uses the synthetic loopback harness with a configured HubSpot profile named CRM and an unconfigured Google profile named Drive. Hosted consent, refresh, provider permissions, network restrictions and real provider data require separate staging validation with approved accounts.
