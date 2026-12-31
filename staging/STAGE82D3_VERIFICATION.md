# Stage 82-D3 verification (f46c9b5), 2026-12-31. Source review only. Nothing was migrated, deployed or enabled.

## Results
| # | Check | Result |
|---|---|---|
| 1 | Read STAGE82D3.md and STAGE82D.md | Done |
| 2 | 241/241 manifest hashes (scratch /tmp/d3) | PASS |
| 3 | stage82d3_management_source, stage82d_scoping (24 config / 13 denial assertions), stage82_db_binding (9), compileall, ruff F | PASS |
| 4 | Migration vs M0: 36 collections with `$jsonSchema` validators, 69 indexes (34 unique, 6 TTL, no text/partial/sparse); empty target, so only createCollection/createIndexes are needed; dbAdmin@db is supported on M0; 500-collection limit not reached | Compatible (not executed) |
| 5 | Default model: `ensure_schema(seed_default_model=False)` and argov_stage82_* names never seed `gpt-4.1-mini`; migration HOLDs if any model_registry record exists. No identities, policies, approvals or billing are created | PASS (source) |
| 6 | Management routes (details below) | Reviewed: no blocker |
| 7 | Runtime preflight at f46c9b5 (password mode) | PASS (exit 0), s82d3_runtime_preflight.txt |
| 8 | STUDIO82_MONGO_URL ignored in password mode (same URI whether absent, present or hostile) | PASS. MONGO_URL/DB_NAME unchanged; shared DB still 59 orgs, usage 24 |

Row 6 detail, management routes:
- `/api/championship82/state`, `/command` and `/console` are bound to the Atlas handle from `verified_connection` only, with no shared fallback.
- Gates:
  - STUDIO82D_MANAGEMENT_ENABLED=preview, with live switches unset;
  - three distinct pinned real user IDs, with a verified email and session;
  - same-origin plus JSON for writes, and no query parameters;
  - a verified schema marker, the maintenance gate and a per-org lease.
- Authority comes from existing core code:
  - governance.evaluate / consume_grant / audit;
  - assets.sync_agents / authorize_publish / set_published;
  - models.configure;
  - releases.change.
- Approvals:
  - Policy and approval reviews mirror the canonical governance_api update semantics, with the database passed explicitly.
  - The reviewer must be a distinct pinned Owner, so self-approval is impossible.
  - Policies are inserted disabled at version 1. Only the reviewer can enable one, which moves it to version 2. The runtime requires version 2 or higher plus the requester and reviewer pins.

## Observations (non-blocking, for Codex)
- O1: Management write routes use the shared `app.state.reconciled` flag. A dedicated recovered flag for the championship DB is needed (see R below).
- O2: The billing approval is a `platform_settings` record that the runtime checks. It is not wired into the meter's ledger budget policy, so per-call spend enforcement relies on `meter.reserve` with STAGING_AI_BUDGET_USD plus STUDIO82_MODEL_LIMIT. Confirm this is intended.
- O3: STUDIO82_MONGO_AUTH_MODE=password must be set as a (non-secret) environment setting when this code is imported. It isn't set in the app today.

## R. Remaining dedicated recovery and reconciliation (required before STUDIO82D_RECOVERY_VERIFIED=yes)
Shared startup (server.py) runs these only on test_database:
- gate.journal_applying;
- process_owner.recover / release_orphans;
- backfill_inventory;
- meter.reconcile(rebuild=True);
- recovery.interrupt;
- the schedules pause.

Nothing runs them on argov_stage82_champ. This needs Codex source; a local edit would break the 241 hashes.
1. A `championship_recover(database)` routine run under `gate.exclusive(database, ...)`. It runs the steps above in the same order, plus `governance.expire_approvals(database=...)`. It runs at the start of every Stage 82 status/run/management request (or once per process, with a dedicated flag), and fails closed while the journal is applying.
2. A dedicated readiness flag replacing `app.state.reconciled` for championship routes.
3. A Mongo-backed nonce/lease sweep for expired Stage 82 nonces and leases.
4. Live tests on the championship DB with authorised empty test records:
   - a run interrupted between `meter.reserve` and `settle` is reconciled to a held/unconfirmed state, never silently completed;
   - stale leases are released;
   - an expired approval cannot be consumed;
   - an interrupted restore keeps maintenance on;
   - the shared DB is untouched (count and checksum before and after).
5. Only after those pass, and the operator accepts the results, set STUDIO82D_RECOVERY_VERIFIED=yes.

## Migration execution plan (awaiting Owner approval, not executed)
1. Owner approves in chat and enters STUDIO82D_MIGRATOR_PASSWORD in the secure card. It must be 24 or more characters and different from the runtime password.
2. Agent creates the Atlas user through the Admin API with your service account:
   - name `argov_stage82_migrator`, authDb admin;
   - roles readWrite and dbAdmin on argov_stage82_champ only;
   - scope CLUSTER argov-championship;
   - `deleteAfterDate` = now + 2 h.
3. Agent confirms the role with connectionStatus.
4. Operator sets STUDIO82D_MIGRATION_APPROVED=yes, with STUDIO82_ENABLED, STUDIO82D_RELEASE_APPROVED and STUDIO82D_MANAGEMENT_ENABLED all unset.
5. Run `python -m triallens82.migrate_championship` from the f46c9b5 scratch backend.
   - It checks the role, the three cross-database denials and an empty target.
   - It creates the schema, verifies the validators and indexes, checks the model registry is empty, and writes the stage82d3 marker.
6. Agent deletes the migrator user immediately (expects GET 404), clears STUDIO82D_MIGRATION_APPROVED and the migrator secret, and re-runs the runtime preflight.
7. On any HOLD, stop. Nothing is dropped or reset, and the result goes to a repair review.

Cost: $0 (M0), no model calls.
