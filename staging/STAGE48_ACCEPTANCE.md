# Stage 48 · Enterprise connectors and private infrastructure

## Emergent handoff

Import only `emergent/` from the Stage 48 handoff commit on `emergent-staging`. Preserve existing agents, data, branding, authentication, credentials and deployment settings. Keep paid calls, external writes, payments and publishing off. Run `python staging/pilot/check.py --root /app` after restart. Exit 2 with no mismatches means hosted probes remain pending.

**Leave private mode off on the shared preview.** Run the offline checks with fictional fixtures. Confirm the normal connection library still works. Do not add real credentials or contact customer services. Until a separate isolated environment is approved, report private networking, provider sign-in and live rotation as blocked. Record exact source, redacted evidence, roles, failures and untested items.

## Pilot boundary

This is an opt-in deployment-wide restriction on Studio business connectors. Standard deployments keep the previous behavior. Private mode permits two read contracts. It disables the generic HTTP and MCP catalogs, managed SaaS and OAuth flows and limits the Studio document's browser connections to its own origin. It adds no model tools or external writes.

| Source | Operation | Rules |
|---|---|---|
| PostgreSQL | Approved Stage 43 adverse-event calculation | Fixed private IPv4 address, hostname verification and approved CA. Read-only role, two approved views, subject and event checks, minimum cell rules, versioned grant and pinned snapshot. |
| PostgREST | Manually confirmed preview of one view | HTTPS GET to an exact address on port 443 with the approved TLS and Host name. Fixed column projection. At most ten rows. No redirects, proxies, arbitrary arguments, nested fields or unexpected columns. |

PostgREST previews are partial and must never be used as a full population denominator. The service role and view must independently enforce tenant, row and column restrictions. Use only non-sensitive preview fields. Use Stage 43 for the population metric.

An approved route is an application restriction. Hosting a workload in a customer network, confirming data residency and blocking all other network paths are separate infrastructure tasks. Authentication, model traffic, Studio storage, backups, telemetry and DNS need their own policies. No remote worker, VPN or cloud service is provisioned by this change.

## Operator setup for a separate isolated deployment

1. Keep the Stage 43 PostgreSQL profile in `ARGOV_CONNECTIONS` or add a Stage 27 PostgREST profile. Use unique IDs and a dedicated read-only identity per tenant. Set the PostgREST URL to the exact form `https://inventory.example.invalid/stock`. Use an ordinary view name without parameters. For PostgreSQL the hostname, port, database and CA file must match the profile.
2. Configure `ARGOV_PRIVATE_ROUTES` as a JSON array. Supply exactly one matching rule per profile. Use a specific RFC 1918 address and a TLS hostname. The declared region is operator metadata. The example uses reserved test hostnames and fictional addresses.
3. Set `ARGOV_PRIVATE_BINDING_KEY` to a dedicated random key of at least 32 bytes from the deployment secret manager. Keep it stable and separate from the provider secrets.
4. Set `ARGOV_PRIVATE_SECRET_DIR` to an absolute path on an operator-controlled read-only mount outside Git. For each approved ID supply a regular file named after the ID with a .json extension, such as `lib_stock.json`. Set owner to root or the application user, with no group or other permissions. Use an atomic replacement of a regular file. Symlinks are refused. Each file has exactly four fields — id, scope, generation and secret. Use matching strings for id and scope, a positive integer generation and a printable ASCII credential of 16 to 4096 characters without whitespace. No private mode credential falls back to a legacy environment variable.
5. Presence of **any** of the three private settings enables the restrictions. Supply all three together. Empty or incomplete settings can leave no usable route. To pause access keep the restrictions active and use an empty route array on every worker. Removing all three restores standard behavior and can reactivate legacy profiles.

```json
[
  {
    "scope":"org-EXAMPLE", "id":"lib_safety", "provider":"postgres",
    "host":"safety.example.invalid", "address":"10.20.3.4", "port":5432,
    "resource":"demo", "region":"pilot-one", "ca":"/run/argov/safety-ca.pem"
  },
  {
    "scope":"org-EXAMPLE", "id":"lib_stock", "provider":"postgrest",
    "host":"inventory.example.invalid", "address":"172.20.1.4", "port":443,
    "resource":"/stock", "columns":["sku","stock"],
    "region":"pilot-one", "ca":"/run/argov/inventory-ca.pem"
  }
]
```

From the backend directory in the prepared server environment, run `python scripts/check_private_routes.py`. Exit 0 means the profiles, rules, secrets and CA files validated locally. Exit 1 means blocked. Exit 2 means disabled. The preflight does not contact providers or inspect the live vault's generation.

For Kubernetes, `python scripts/check_private_routes.py --network-policy` emits an optional NetworkPolicy for pods labelled `argov.ai/workload=private-connectors`. Protect the output because it contains private IPs. Review the namespace and labels, confirm your network plugin enforces egress and inspect other policies. Kubernetes permissions are additive. The generated rules cover only the configured destination /32 and TCP port pairs. Review separate required routes before applying any policy. Never apply the example to the shared preview.

## Grant, rotation and revocation

1. In Apps & Integrations an Owner reviews the connection label, region and credential generation. Check health on an authorized synthetic source before granting access. For PostgreSQL link the new pin in Dataset Library. For PostgREST add the granted tool and enable it. Save the agent. Review and confirm each preview with empty arguments.
2. To rotate, drain old workers, revoke old grants and provision a new scoped credential with a higher generation. Replace the mounted file atomically. Revoke the old identity or credential upstream. Changes to the profile, destination, binding key or privileges also require a higher generation. Recheck health and grant again. Replace old tool copies or dataset pins. Follow the normal publication review if applicable.
3. The vault remembers the highest observed generation for each ID. A lower generation or altered configuration at the same generation is blocked. The ledger depends on a healthy shared vault. Scripted Studio backups exclude that vault. After vault loss or recovery, invalidate old upstream credentials, use fresh generations and issue fresh grants. Never roll back credentials with the application.
4. In an incident, revoke the agent grant, remove upstream access, block the destination at the network boundary and record the event. A revoked grant cannot recall a result already viewed or downloaded.

## Evidence and acceptance gates

Local verification passed 36 Stage 48 tests, 114 Python tests in total and the Node connection and publication card checks. The suite used synthetic identities, in-memory storage, simulated HTTP and PostgreSQL calls, and in-memory TLS handshakes with both trusted and rejected certificates. The Node checks use a simulated page. One portability test initially failed on an empty sandbox .git mount. The corrected path check passed for stripped layouts, actual repository markers and worktree files.

```sh
cd backend
python -m pytest -n0 -q tests/test_stage48.py
node tests/private_connections.cjs
```

Pending on disposable infrastructure and a separate approved pilot environment

- Run the full regression suite including the 49 remaining integration cases, recovery and concurrent credential rotation on real MongoDB. Rerun the Stage 47 recovery drill.
- Verify browser navigation, CSP, grant, health, refusal, refresh and revocation as Owner, Editor, Viewer and outsider on desktop and phone.
- Check the actual database role, views, CA chain, TLS hostname and approved aggregates. Confirm denied alternate destinations using the infrastructure team's policy tests and inspect outbound logs. Check that only the authorized network paths are reachable.
- Rotate during a read. Confirm stale pins, grants and in-flight results are refused. Repeat after restart, across workers and following recovery. Confirm application, provider and proxy logs contain no credentials or raw records.
- Stop on disclosure, unauthorized execution, a changed denominator, or a stale credential being accepted. No production release is implied.
