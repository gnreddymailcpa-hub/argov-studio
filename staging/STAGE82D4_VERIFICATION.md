# Stage 82-D4 verification (db86a81), 2026-12-31

## A. Source results (not hosted tests)
| Check | Result |
|---|---|
| 245/245 manifest hashes (scratch /tmp/d4) | PASS |
| tests/stage82d_scoping.py (24 config / 13 denial assertions) | PASS |
| tests/stage82d3_management_source.py | PASS |
| tests/stage82d4_recovery_source.py (12 exact-budget cases) | PASS |
| tests/stage82_db_binding.py (9) | PASS |
| compileall | PASS |
| ruff F | 5 findings, all older unused imports in core/operations, routing and schedules. None in Stage 82 files |

## B. Code review
Startup recovery is `championship_recovery.startup`. It does nothing unless STUDIO82D_RECOVERY_ENABLED=preview, password mode is set and the migration authorisation is cleared. It runs in this order:
1. Requires a verified Atlas connection and the D3 schema marker.
2. Refuses if a restore journal is applying.
3. process_owner.recover, then gate.exclusive.
4. release_orphans. It holds on any unproven lease owner or remaining inflight entry.
5. meter.reconcile(rebuild=True) on the championship DB. It holds on pending ledgers or unresolved usage.
6. recovery.interrupt and expire_approvals. Running schedules are paused.
7. Running nonces are marked interrupted, with 24 h retention and a TTL index. Old legacy nonces and released locks/inflight entries are cleaned up.
8. It holds on any Unconfirmed provider spend.
9. It writes the ready marker with that generation.

It never resets the attempt counter or quota, and never deletes audit or provider usage.

Readiness is `ready()`, which needs all of:
- the in-process flag AND a matching durable generation;
- recovery enabled;
- no maintenance gate;
- no Unconfirmed usage.

It is used by the service routes (status/run) and the management routes, each inside `gate.request_slot(database)` for the whole request. `/api/championship82/readiness` reports true/false only. The shared `app.state.reconciled` is no longer used.

Budget is set by STUDIO82D_BUDGET_USD: an exact decimal string, more than 0 and at most 10 USD, converted to integer nanodollars.
- The runtime passes it to the canonical `meter.reserve`, which calls `Ledgers.budget_reserve` against the championship DB's own `ai_budget`. This is the same nanodollar unit shared Studio uses (`USD*1e9`).
- The Owner billing record stores cap_nanousd.
- It has no fallback to STAGING_AI_BUDGET_USD, which is unchanged.

Migration compatibility (unchanged D3 script) on M0:
- 36 collections with `$jsonSchema` and 69 indexes (34 unique, 6 TTL) on an empty target. M0 supports dbAdmin@db.
- D4 recovery adds one `stage82_requests` TTL index. createIndex is within readWrite.

## C. Actual recovery results
None yet. No hosted recovery, migration or fault injection has run.

## D. Fault-injection test plan (awaiting approval; nothing provisioned)
The fixed usernames already exist in ARGOV Championship and are bound to argov_stage82_champ. STAGE82D4 therefore requires a separate disposable project and cluster.
1. You create the Atlas project **ARGOV Recovery Test** (free) and add the existing service account with the same 4 project roles.
2. Agent creates a free M0 cluster `argov-recoverytest` (GCP CENTRAL_US, $0), with access from 34.16.56.64/32 only.
3. Agent creates `argov_stage82_runtime` (readWrite) and `argov_stage82_migrator` (readWrite + dbAdmin, deleteAfterDate +2 h), both on `argov_stage82_recoverytest_d4` only and scoped to that cluster.
   - Passwords are generated in memory for this disposable test only. They are set through the Admin API and passed to one subprocess, never stored or printed.
4. Preflight → D3 migration on the empty test DB → delete migrator → run `tests/stage82d4_recovery_atlas.py`.
   - Test-only flags: STUDIO82D_RECOVERY_TEST_APPROVED=yes and RECOVERY_ENABLED=preview.
   - All live, management, migration and verified flags stay unset.
5. Before and after counts: shared organisations, usage and audit, plus argov_stage82_champ (empty).
6. Covered:
   - a genuinely killed child holding a reservation;
   - an abandoned lease or inflight entry;
   - an interrupted run;
   - an expired pending fixture;
   - nonce handling;
   - budget recompute;
   - the journal-applying guard (test marker);
   - post-dispatch Unconfirmed HOLD.
7. NOT covered: an actual provider charge interruption, or a full snapshot restore.
8. Test evidence stays in the disposable DB. The project can be deleted afterwards on your instruction.

Cost: $0 (M0) and no model calls.
