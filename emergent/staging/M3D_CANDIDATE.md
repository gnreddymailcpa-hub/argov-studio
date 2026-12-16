# Argov Studio staging candidate

Based on emergent-staging 7ab74b0. Hold deployment until integration checks pass.

## Operations

* Stop all old workers before upgrading. A live request keeps its slot until completion. Lease review times are diagnostic only. A crashed worker can leave maintenance, a resource or restore blocked. Confirm **all** workers, scripts and background writers have stopped before offline recovery. Preserve a secured snapshot, inspect restore_journal and complete any applying rollback with scripts/restore.py before ordinary service resumes. Clear only confirmed orphan inflight rows and leases after writer shutdown. Never clear an applying journal or override an active restore. Rebuild usage under exclusive maintenance and check integrity before reopening. No automatic takeover.
* Corrections use POST /api/admin-security/usage-correction with the elevated operator session, matching origin, event_id, fresh authenticator code in code, input_tokens, output_tokens, cached and not_charged. For confirmed zero cost send zero counts and not_charged true. Keep provider evidence. The usage CLI only lists or reconciles. Unconfirmed events still reserve the maximum and may debit internal credits pending correction. Keep real payments off.
* Legacy organisation conversations with no provable author remain isolated. Decide retention and verified recovery before customer rollout.

## Checks

Run from emergent/backend with motor and mongomock-motor 0.0.36 available in the test environment.

    python -m unittest discover -s tests -p test_release_controls.py
    python -m unittest discover -s tests -p test_publication_status.py
    node tests/publication_status.cjs
    node --check studio_ui/cloud.js
    python -m compileall -q core scripts routes server.py

Seven simulated database tests, one publication status test and four card assertions passed locally. These checks do not exercise MongoDB server semantics, the real identity provider or full browser flows.

## MongoDB integration run

The first run passed 19 of 26. The restore journal index caused the temporary database to contain an empty journal that could overwrite rollback evidence. The swap now excludes that collection. Empty chat revision maps are omitted for Node compatibility. Repository checks resolve paths from the test file. Budget tests exercise the configured cap and compare all tenants against the platform journal.

The second run passed 26 of 26. The final run added an API regression for stale private saves, maintenance and operator identity. With a disposable standalone MongoDB 7.0.14 and Python 3.12, python -m pytest -q tests/test_stage22a.py --tb=short --disable-warnings returned 27 passed, 7 warnings in 37.23s. Test identities were injected. An external test-only Python adapter substituted the suite's FakeChat and a local message object for the unavailable Emergent SDK. This includes the governance case normally calling a real model. No external AI or email was exercised. The test adapter and temporary database are excluded from Git.

## Before release

Repeat test_stage22a with the deployed dependencies and an isolated database. Exercise interrupted admission and settlement, crash recovery, expired approval during save, blocked reads and MFA throughout restore, two tabs, and authenticated corrections. Benchmark the global budget lease and journal scan under representative history and load. Confirm old workers cannot resume after recovery. Verify sign-up, reset, all four roles, real administrator MFA and physical Android. Obtain independent evidence against the exact candidate commit. Confirm managed database region, limits, recovery procedure, hosting price and authorisation before publishing. Verify persistence after redeploy. Keep external actions and live billing disabled.
