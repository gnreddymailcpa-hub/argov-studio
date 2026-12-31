# Stage 82-D5: verify-only migration recovery

Base: db86a816cb934da7ee6c2d0525d67d73835899ea (D4).
Source candidate only. No Atlas migration or live certification was performed here.

Emergent reports the previous migration created the complete empty schema (36
defined collections plus restore_journal, 69 named canonical indexes plus
the restore journal state index and default _id indexes), then stopped because
Motor's list_collections coroutine was not awaited. The marker was not written.

## Explicit owner-approved resume

Do not rerun normal creation or manually insert a marker. The existing create
mode still rejects any existing collection. The new verify-existing mode is
explicit and limited to argov_stage82_champ in password mode. No automatic
fallback. Both modes require migration authorization and management, recovery,
recovery verification and release/live switches all unset.

1. Verify this commit and manifest in a scratch checkout. Run the local tests
   below. Compare the expected canonical metadata to the existing Atlas schema.
2. Keep the dedicated workload quiescent: no concurrent setup, recovery,
   investigation, migration or other writer. Keep normal Studio and Azure
   unchanged. Confirm exact pinned cluster, scoped runtime preflight, and
   shared before-state using existing read-only evidence.
3. Ask the Owner to explicitly approve one verify-existing run, separately
   from prior creation approval. Create the temporary migrator scoped to
   argov_stage82_champ and its cluster, with only readWrite and dbAdmin and
   expiry of at most two hours. Use password secret management. Do not print
   passwords, URIs, or error text. MONGO_URL and DB_NAME stay unchanged (needed
   by core.db import); all actual migration operations use the dedicated client.
4. In the scratch checkout's backend, with the existing approved staging
   settings and temporary migrator secret available, run once:

   STUDIO82D_MIGRATION_APPROVED=yes STUDIO82D_MIGRATION_MODE=verify-existing python -m triallens82.migrate_championship

   The script performs TLS and exact-role checks, then verifies cross-database
   denials, exact collection names, validators and validation settings, exact
   indexes including journal/default indexes, and emptiness of every collection.
   It rejects extra fields in collection/index settings that could change
   semantics. It never calls ensure_schema in resume mode. The sole write on
   success is insert_one of the existing D3 schema marker, with the existing
   unique key. No upsert, schema mutation, seed, model approval or record deletion.
   Unknown metadata, unexpected records, existing marker, driver errors or
   any other discrepancy remain HOLD. Generic driver errors report only
   phase and exception class. A multi-collection metadata/read check is not
   an atomic snapshot; the operator must ensure no concurrent writer.
5. Always revoke the temporary migrator, confirm deletion, clear one-run
   authorization/mode and remove the temporary secret. Run read-only runtime
   preflight, verify the marker and confirm it is the only document across
   all dedicated collections. If the write outcome is ambiguous, check the
   actual marker read-only and report HOLD for review; do not retry blindly.
   Inspect shared before/after evidence. Do not enable any gates, run recovery
   faults, approve policies, call the model or redeploy under this authorization.

## Local verification

    python tests/stage82d5_migration_resume.py
    python tests/stage82d_scoping.py
    python tests/stage82d3_management_source.py
    python tests/stage82d4_recovery_source.py
    python -m compileall -q backend tests

The new test uses local metadata contract fixtures only, not live Atlas.
Acceptance requires real Atlas verification, migration marker and subsequent
separately authorized dedicated recovery testing, human setup and policy
approvals, signed TrialLens integration and CPVIA-only investigation evidence.
D5 is not live certification.
