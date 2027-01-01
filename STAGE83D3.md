# Stage 83D-3 | Independent policy package review

Studio preview only. Base 27eea745da7301cf84f87dcc74fac525b3e9dbc5. Use the existing /championship82 console, management switch, membership checks, separate Owner and Reviewer identities, same-origin checks, scoped database and management lease.

## Decision contract

The Reviewer gets a server-computed reference for the exact 15 pending proposals. The reference binds the organisation, identities, published agent and version, managed route, approved budget and all proposal fields. The server rejects an unexpected policy, extra condition, changed reason, non-pending row, different requester, changed profile or changed budget. The pinned profile fingerprint is specific to the approved championship setup. Review the profile if it changes.

The Reviewer reads the table and chooses approve or reject, enters a reason and confirms once. No decision is selected by default. Approval enables 14 MONITOR rules and the DENY rule. Rejection leaves all 15 disabled. Both produce version 2 and 15 separate audit_log entries with a common package_id, plus stage83_package on each policy. Existing individual decisions remain available. A partially decided set is ineligible for package review. Publication, model release, human report review and model execution remain separate.

The policy update and audit inserts run inside one MongoDB snapshot transaction with majority write concern. There is no fallback to sequential writes. A transaction-capable replica set or sharded deployment is required. For an uncertain response refresh the server records and reconcile the package reference and audit entries before taking any further action. Do not retry automatically. Restoring code does not reverse committed decisions.

## Verification

Check STAGE83D3.sha256 and the source inventory in staging/pilot/source.json at this revision. Preserve historical manifests as records of earlier commits. Offline tests use a disposable localhost replica set with a fresh temporary database, fixture roles and isolated browser UI. No Atlas credentials or provider calls. Use an isolated lab with Studio dependencies, mongod, esbuild, React, Playwright and Chromium. From the Studio root:

```sh
export REVIEW_FIXTURE_OUT="$(mktemp)"
python tests/stage83d3.py
FIXTURE_DECISION=reject python tests/stage83d3.py
python tests/stage83d3_ui.py
node tests/setup_fixtures.mjs
python tests/state_budget_fixture.py
python tests/stage83c.py
python tests/stage82d_scoping.py
python tests/stage82d3_management_source.py
python tests/stage83.py ORIGINAL REVISED NEWSTUDY
```

MONGOD, ESBUILD, CHROMIUM and SHOT_DIR may point to local tools and a private screenshot directory. No tests against real identities or real policy proposals.
