# Stage 82-D4: dedicated championship recovery candidate

Base f46c9b53d355b803d57f9823ae96f278392aa83c. Source only, no deployment,
migration, real human approvals or live model calls. Staging Atlas preflight
PASS reported by Emergent; application recovery and CPVIA still HOLD.

## Changes and security boundaries

- Dedicated startup recovery is disabled by default. Enable only in the scratch
  or authorized staging workload with STUDIO82D_RECOVERY_ENABLED=preview,
  APP_ENV=staging, STUDIO82_MONGO_AUTH_MODE=password, verified restricted Atlas
  runtime credentials and the D3 verified schema marker. Clear migration
  authorization after use. Normal Studio recovery and Azure remain unchanged.
- Both championship setup actions and signed investigation/status requests
  use the actual dedicated gate.request_slot for their full lifetime. They
  require the independent process readiness flag AND its matching durable
  generation in the dedicated database. Neither can proceed during maintenance
  or interrupted restore. No shared readiness flag is used by these routes.
  Existing outer shared API/auth middleware remains in place. The two databases
  are still credentials-isolated within one process, not worker isolation.
- Startup refuses interrupted restores. Reuses canonical process ownership,
  exclusive gate, meter settlement and budget rebuild, interrupted run handling,
  and approval expiry, all explicitly bound to the verified Atlas database.
  It pauses running schedules, marks abandoned stage82 nonces interrupted,
  retains nonces 24 hours (signature window 120 sec), creates a TTL index on
  terminal expires_at, cleans legacy old nonce rows and released locks/inflight
  entries. No automatic execution, retry, refund of lifetime attempt counter,
  or reset of quota. No deletion of audit or provider usage records.
- A proven-dead local worker can be recovered. A stale timestamp alone cannot
  establish death; a different PID namespace/boot or unknown owner remains HOLD.
  Do not bypass with manual flag changes, forced unlock or time-based deletion.
  Requires one backend worker for this limited championship candidate; a second
  recovery generation invalidates the previous process readiness. Unknown owner
  or stuck recovery after a container replacement requires an independently
  reviewed stopped-workload recovery procedure, not automated takeover.
- Canonical meter cancellation of a pre-dispatch abandoned reservation is
  safe. If dispatch was marked and usage cannot be confirmed, the reserved
  maximum remains charged against the available budget, state Unconfirmed.
  Dedicated readiness stays HOLD until genuine provider reconciliation and
  human review. No provider call is repeated. Canonical meter checks for remaining
  unsettled events/holds; a partial reconciliation never marks ready.
- Set **STUDIO82D_BUDGET_USD** separately (decimal string >0 and <=10 USD,
  exact nanodollars). Owner billing action records cap_nanousd plus readable
  cap_usd, attempt limit and approver. Runtime checks that record and passes
  the same exact cap to the canonical meter on the dedicated database. No
  fallback to STAGING_AI_BUDGET_USD, no change to shared Studio budget.
  The provider's actual final cost can exceed an estimate; do not promise an
  absolute provider-side spending guarantee from pre-reservation alone.
- Authenticated /api/championship82/readiness reports only ready true/false,
  separate from /api/readyz. Readiness is not live certification: keep
  STUDIO82D_RECOVERY_VERIFIED, STUDIO82D_RELEASE_APPROVED and STUDIO82_ENABLED
  unset until hosted validation, approvals and release acceptance.

## Migration (unchanged D3 script)
Owner must explicitly approve the empty-target migration separately, using
temporary DB-scoped migrator as documented in STAGE82D3.md. Do not run it on
a nonempty database. No default model is approved. Revoke migrator and clear
STUDIO82D_MIGRATION_APPROVED immediately after attempt. Stage 82-D4 recovery
creates one nonce collection/TTL index if absent via restricted runtime role;
check hosted M0 compatibility. No recovery before verified migration marker.

## Source tests
From repo root:
  python tests/stage82d_scoping.py
  python tests/stage82d3_management_source.py
  python tests/stage82d4_recovery_source.py
  python -m compileall -q backend tests

These check pure configuration, syntax, dependency and gate source assertions.
They are NOT hosted tests.

## Real database fault-injection acceptance (not a clinical or provider simulation)
Use a separate disposable Atlas DB named argov_stage82_recoverytest_<suffix>,
with independent DB-scoped temporary/runtime credentials and same verified TLS
and denial checks. If the fixed Atlas usernames collide in the existing Atlas project, provision a separate disposable Atlas project/cluster with operator cost approval; never repoint or widen the championship runtime user. No third Emergent project necessary. Do not use championship
or shared DB. Review and obtain operator approval before provisioning/testing;
use the D3 migration only on an empty test DB. Revoke migrator. Confirm both
live flags, management switch, migration authorization and certification flag
unset. Set test-only STUDIO82D_RECOVERY_TEST_APPROVED=yes and recovery enabled.
Run python tests/stage82d4_recovery_atlas.py. It refuses other DB names, nonempty
data, or live switches. It intentionally retains test evidence; do not copy it
to championship. Use same process namespace so proven-dead process detection is
real. Do not rerun on a contaminated test DB.

The harness uses real Atlas and canonical meter operations with a genuinely
killed child process. Checks cancelled unsent reservation, abandoned lease and
inflight register, interrupted run, expired *pending* test fixture (no grant or
approval), abandoned nonce, old nonce cleanup, budget recompute, actual applying
journal guard using a test-only marker (not a full restore), and post-dispatch
marker interruption preserving the estimate and HOLD. No provider contacted,
no real charge receipt, no clinical workbook or approved test record.
It does NOT certify an actual interrupted provider charge or actual snapshot
restore. Those require separately authorized provider-backed/restore testing
or explicit risk acceptance; do not claim them as passed. No additional
Universal Key call is authorized by this change.

Independently record before/after shared organization, usage and audit
counts/hashes via an existing read-only operator check; attest no Stage 82
writes. A changing shared workload may produce unrelated changes; investigate
rather than assert equality. Record exact cross-database denial evidence.
Then run positive and negative authenticated hosted route tests (roles, CSRF,
readiness false, migration absent, maintenance active, generation mismatch,
replay, concurrent request while recovery drains), normal Studio regressions,
and verify setup remains off. Only with actual human acceptance of the observed
results can the operator consider recovery verification. No release switch
until the remaining D3 and Stage 82 approvals and signed end-to-end tests.
