# Stages 46–47 · Verified outcomes and private consistency checks

## What changed

Stage 46 (78430ee) verifies that each completed shadow review followed the allowed steps and produced both a baseline and a draft. Repeated events trigger one grouping step to protect the subject denominator. A timed-out PostgreSQL read can be retried once on the same pin after rechecking permissions. An error, second timeout or changed permission ends the attempt. The original 15-second budget covers both reads. Planner version 2 invalidates older shadow approval bindings.

Stage 47 handles one internal event, a verified shadow result. The handler runs synchronously before returning the draft. There is no webhook, external queue, unattended database poll, delivery, or model call. This pilot cannot consume arbitrary external events. The ordinary calculation path is unchanged.

## Use it

1. In a draft or published agent chat, select a linked version under **Answer from**. Expand **Shadow review**. Use the approved synthetic workbook from Stage 45.
2. Select the question and choose **Enable for 7 days** under **Private consistency check**. It starts off. Only the next successful review establishes a reference.
3. Click **Compare in shadow**. Expect **Reference saved**. Reload and repeat on the same pin and question. Expect **Matches the first review**. Different retry paths for the same verified aggregates produce the same fingerprint.
4. Choose **Forget and turn off** to clear this reference. In **Security & Privacy**, **Forget all my review references** also clears your dormant references across workspaces. The execution audit remains intact.

## Limits and stop rules

- Each private reference is scoped to the actor, membership, workspace, role, agent, version, draft or published mode, dataset pin, metric, planner contract and governance binding. An Owner cannot use another person's reference. A change of scope starts with no matching reference. Current link and access checks still apply. The controls are unavailable under a policy requiring approval. Checking settings never submits or consumes a grant.
- The pilot stores a per-enrollment fingerprint of the first verified aggregate, hashed execution IDs, a count, status and timestamps. It stores no answer text, uploaded rows or prompts in the memory collection. This comparison detects differences in calculated facts. It cannot detect every change in raw data.
- The first result stays fixed. A differing result for the same pin blocks the shadow draft and subsequent shadow drafts for that reference. Investigate the approved snapshot, source mapping and audit before clearing it. Ordinary calculations still follow their existing rules. A match does not establish clinical validity.
- Expiry is seven days from enabling. Events never extend it. Access is checked immediately on use, and MongoDB removes expired rows asynchronously. At 100 distinct events, further comparisons are withheld until expiry or erasure. Studio backups exclude private references. Platform snapshots have separate retention rules.
- The server's execution ID deduplicates repeated delivery of the same internal event. Two separate manual runs have different IDs. One atomic record holds the count, first fingerprint and deduplication history. Revocation removes that record. An old event cannot recreate it or update a later enrollment. Memory and execution audit are separate writes. A process interruption can leave a counted check without a delivered draft. No automatic replay or exactly-once delivery guarantee is provided.

## Verification

Local tests passed for 75 backend cases excluding the MongoDB integration module test_stage22a.py. This includes 50 tests for Stages 42–47. The synthetic API tests exercise 12 deliveries of one event, expiry, count limits, revocation, changed results, role and user isolation, and rejection of client-supplied events. An earlier local Chromium run during development passed opt-in, persistence on reload, comparison, question isolation, erasure and PostgreSQL revocation. The final typed aggregate fingerprint change was verified in the backend tests. Final full-suite, database recovery and browser reruns remain unverified after interruption. No hosted acceptance has been performed here.

Run these in an isolated development checkout with the dependencies described in Stages 43–45. Use a fresh disposable MongoDB for the full backend suite. The recovery script starts a separate temporary database and terminates its own synthetic worker.

```sh
(cd backend && python -m pytest -n0 -q tests)
python staging/pilot/recovery44.py
node staging/pilot/dataset42.cjs
node staging/pilot/postgres43.cjs
node staging/pilot/postgres43.cjs --review
```

Verify the TTL index, one reference for twelve concurrent copies of an event, a second distinct event, and absence of review_memory from the Studio backup and restored database. Repeat after a restart. Record any database limit or platform failure separately.

## Emergent handoff

Import only emergent/ from the pinned Stage 47 handoff on emergent-staging. Preserve existing data, branding, environment, sign-in, credentials and provider settings. Keep payments, customer publishing, live delivery and paid AI calls off. Run the pilot manifest check from /app. Exit 2 with zero mismatches means the source matches and hosted probes are pending.

Use the fictional Stage 45 fixture with separate Owner and Editor sessions. Confirm 11 of 20 subjects, 13 events, Pilot 6 of 10, Reference 5 of 10, and mean age 30.5. Repeat the steps above on desktop and at phone width. Verify an Owner cannot see the Editor's reference, and check Viewer, removed member, withdrawn version and policy denials. Exercise changes to identical pins only on disposable test data. Verify erasure, reload and restart. Do not provision new live services. Record unconfigured database tests as blocked. Stop on any disclosure, unexpected write, incorrect denominator or duplicate event count. Report the exact candidate, results and redacted evidence before any further changes.
