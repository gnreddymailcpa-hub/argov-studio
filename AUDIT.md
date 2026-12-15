# Argov Studio 1.9.1 | Deployment audit

## Decision

Keep this release private. It is a single-server deployment candidate for staging. Production infrastructure, third-party processing, commercial approvals and statutory compliance remain unverified. No customer launch or live transaction is part of this audit.

## Scope and fixes

- Identity and workspace access. The application relies on upstream identity. The owner account is pinned. Regression checks cover membership, conditional saves, staff revocation, agency isolation, maintenance and release controls. Recheck actual sign-in, multifactor policy, denied accounts and account recovery against the intended identity provider.
- Recovery. An earlier restore could carry forward a paid allowlist, review decisions and notification settings. The restore now stages a validated copy, starts in maintenance with commercial access paused, clears release and website approvals, resets delegated support access and disables notifications. Reconcile restored permissions, personal data, orders and any changes after the backup before reopening. The last database is retained separately. A damaged existing database may require operator-assisted recovery.
- Storage. SQLite snapshots now finalize in standalone journal mode. Manual backup jobs also enforce the 14-snapshot rotation. Archive encryption uses bounded chunks and publishes the restored file only after authentication. Wrong passwords, modified ciphertext and prior-data preservation are covered with synthetic data. Old temporary files and off-site storage remain the operator's responsibility.
- Installation. Compose uses pinned images, an unprivileged process and no published application port. Preflight checks configuration, identity key retrieval, volume permissions and a minimum disk working margin. This check cannot predict total space for all snapshots, logs, previous releases or growth. Keep separate disk alerts and encrypted off-site copies.
- Application. Tests exercise the builder, team and workflow state, integrations with simulated providers, accounting, marketplace, onboarding, document decisions, support, access holds, simulated checkout and rollback. No provider credentials are required for these tests. Independent penetration testing and legal sign-off are outside their scope.

## Reproducible validation

Run npm test and node ops/check.mjs with Node 24 in the extracted release folder. Run node ops/benchmark.mjs for a local synthetic workload. Rebuild with docker compose --env-file .env.example build studio. Never deploy the example credentials. See START-HERE.md for the operator procedure.

A development-machine sample used 1, 10, 25 and 50 concurrent synthetic sessions with 100 requests each, four reads per write and 4 KiB notes. All 8,600 requests completed without an observed error. The respective p95 latencies were 1.3, 7.9, 18.8 and 24.3 ms. This short in-process sample excludes production traffic, HTTP transport, Cloudflare and model latency. Establish capacity on the target server.

## Remaining release conditions

1. Install on an encrypted staging server. Validate DNS, TLS, Access audience, owner and denied identities and the complete tunnel route. Test external downtime monitoring independently.
2. Confirm privacy contact, data flows, backup retention, deletion, service agreements and legal review. Run a full off-site recovery and rehearse rollback under operator supervision.
3. Verify supported AI tools, provider limits, email and payment sandbox behavior with dedicated test accounts. Scheduled browser workflows still need an open session. Single-node SQLite has no automatic failover.
4. Keep live approval and merchant credentials unset until Argov authorization. Stripe access is prepaid and customer-verified. Automatic renewals, refunds, disputes and webhook reconciliation are unavailable. Review identical plan entitlements before offering paid access.
5. Use Launch Center and the administrator manual for pilot evidence and final sign-off. This report does not approve any checklist item.
