# Milestone 3D Release Closure: Checkpoint (halfway point)

Recorded on 15 Dec 2026, after implementation and before independent verification.

## Done
- All 17 agreed corrections are implemented in `emergent-staging`.
- The four shared components are in place:
  - **Safe-update service:** `backend/core/safe.py`. Used for ownership changes, the workspace commit, registry sync and publication.
  - **Usage journal:** `backend/core/meter.py`. Every call is journaled before the provider request. Settlement, recovery and operator adjustment are idempotent and use one rule for recording usage (`_final`).
  - **Recovery gate and restore checklist:** `backend/core/gate.py`. Lock, drain of running requests, refusal to unlock while a restore journal is applying, and `RESTORE_CONTENT`. Used by the API, `restore.py`, the startup reconciliation and the operator reconciliation.
  - **Server-side instruction builder:** `backend/core/instructions.py`. `build_prompt` and `run_prompt` are used for published chat, draft chat, workflow and team runs.
- Regression suite: **26 passed**. The previous 21 tests were updated where behaviour intentionally changed, and 5 closure test groups were added.
- After restart the live database is healthy:
  - the integrity check is OK;
  - maintenance is released;
  - no running-request records or leases remain.

## Remaining
- Independent functional verification and retest.
- Browser persona regression.
- The final report.

## Spend
Exact credit usage is shown only in your account balance. Implementation is about half of the approved 131-credit ceiling.
