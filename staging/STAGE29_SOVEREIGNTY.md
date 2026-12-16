# Stage 29 · AI sovereignty and portability

## Workspace owners

Open Governance → AI sovereignty. Choose provider, declared region and access mode. Save restrictions, then select the matching model and agents under AI Costs. Saving a restriction can immediately block the existing route. Argov never automatically picks an alternative. Changes are audited and invalidate earlier run approvals. Personal and organization policies are separate.

Regions describe operator-configured inference routes. Verify residency separately for storage, logs, backups and external tools. Local mode requires a loopback model endpoint on the same network namespace. Verify the service and enforce network egress controls because a local endpoint can forward traffic. The shared governance path applies these restrictions to workflows that use the active model policy.

## Deployment operators

Keep existing Clerk and database settings on Emergent. Use synthetic staging data.

- Provision OpenAI-compatible routes in ARGOV_MODELS. Example for a local model, replacing workspace and model name as appropriate.

```json
[{"workspace":"org-EXAMPLE","id":"local","provider":"ollama","model":"demo","billing":"local","region":"office","url":"http://127.0.0.1:11434/v1/chat/completions","input":0,"cached":0,"output":0}]
```

- For customer billing use HTTPS, billing value customer, a keyEnv reference such as ARGOV_KEY_CUSTOMER_A, and positive input/output rates per million tokens. Store the key in a deployment secret manager. ARGOV_ROUTE_ALLOWLIST maps workspaces to allowed route IDs.
- ARGOV_VAULT_KEYS maps each workspace to an ordered list of Fernet key environment names, for example {"org-EXAMPLE":["ARGOV_CMK_CURRENT","ARGOV_CMK_PREVIOUS"]}. Use distinct keys per customer. New OAuth token writes use the first key. Previous keys remain readable while listed. Reconnect existing OAuth accounts before removing old keys. Unmapped workspaces use ARGOV_OAUTH_ENCRYPTION_KEY. Use storage-level encryption separately.
- To replace Clerk on an isolated installation, set ARGOV_IDENTITY=gateway and build with REACT_APP_ARGOV_IDENTITY=gateway and an empty REACT_APP_BACKEND_URL. Serve both on the same origin. The gateway must authenticate every request including iframe navigation, strip client X-Argov-Identity headers and inject an RS256 token. Restrict ingress to the gateway. Configure ARGOV_ISSUER (HTTPS), ARGOV_AUDIENCE and ARGOV_GATEWAY_PUBLIC_KEY (PEM). Require iss, aud, sub, stable sid, email, email_verified=true, iat and exp with lifetime at most 300 seconds. Provide /identity/login and /identity/logout and destroy upstream sessions on logout. Retain staging allowlists and MFA. Subjects receive new IDs. Migrate memberships explicitly.

## Portable deployment

From emergent/backend build with docker build -f Dockerfile.portable -t argov-portable:stage29 . and run behind TLS on port 8000. Use a single replica initially. Serve the frontend separately with SPA fallback and proxy /api to the backend. Supply the usual staging environment, MONGO_URL, DB_NAME, MFA secrets and sign-in settings at runtime. Leave EMERGENT_LLM_KEY unset on this image. Configure customer or local routes before use. The image excludes the managed AI SDK.

For offline MongoDB transfer, stop writers and schedulers, use a private encrypted scratch volume outside the checkout and supply a dedicated Fernet ARGOV_TRANSFER_KEY from a secret manager. Use fresh destinations.

```sh
python scripts/backup.py --out /secure/source
python scripts/portable.py seal /secure/source/argov-TIMESTAMP /secure/sealed
# Transfer only the sealed directory. Deliver the key separately.
python scripts/portable.py unseal /secure/sealed /secure/restored
python scripts/restore.py /secure/restored --target argov_restore_check
DB_NAME=argov_restore_check python scripts/integrity_check.py
```

Verify counts, permissions, routes and login before cutover. Retain the offline source for rollback. Securely dispose of plaintext scratch copies under your retention policy. Each collection is processed in memory. The deployment-wide export excludes OAuth credentials, locks and transient state. Reconnect providers at the destination. Alternate database engines, automated cloud provisioning and automatic account migration are outside this release.
