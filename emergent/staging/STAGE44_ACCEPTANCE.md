# Stage 44 · Recovery rehearsal

## Handoff to Emergent

Use the Stage 44 handoff commit on `emergent-staging`. Import only `emergent/`. Preserve data, authentication, environment files, credentials, branding and provider settings. Keep publishing, payments, external actions and paid model calls off. Install the pinned dependencies, including the Stage 43 driver. Check the pilot manifest with `python staging/pilot/check.py --root /app`. An exit code of 2 with no mismatches means the source check passed and hosted probes remain pending.

Use synthetic accounts and a disposable test organization. Do not kill the hosted worker or restore over the preview. The separate drill below owns its temporary database and child processes. No provider delivery endpoint or permission has been enabled.

## Workflow recovery

In **Workflows → Server routing**, expand a run to inspect its timeline. The run ID stays stable across explicit continuations. Each new claim gets a higher number and a fresh attempt ID. Internal routing retries recompute only the pure preflight. They keep the same worker claim. Run history excludes workflow inputs, outputs, receipt details and the definition hash.

An Editor sees their own recent runs. Owners can inspect recent workspace activity. Only the original requester with current access can resume or cancel a manual saved route. Select the same agent and workflow, refresh history, expand the run and choose **Resume run**. **Run now** starts a new request. A consumed or expired approval cannot be used again. Cancel invalidates the linked unused review, which may also be referenced by an identical request.

A resume recomputes the bounded read-only route from the saved definition. It never resumes an interactive AI or connector step. The pilot limits continuations to ten claims in total per run. The application keeps showing the most recent 30 runs in its existing history view. Replaying a request ID or using a superseded attempt returns a conflict. A stale worker cannot mark an attempt complete or release its output through the route response.

| Situation | Accountable role | Required response |
| --- | --- | --- |
| Interrupted manual route | Original requester | Check the workflow, access and current source. Resume explicitly or cancel. |
| Delayed approval | Independent organization Owner | Review the unchanged action. Approve once or reject. The requester checks the outcome before continuing. |
| Expired, revoked or used review, edited workflow or changed policy | Workspace Owner | Verify what changed. Require a fresh authorized request as appropriate. |
| Stopped schedule | Original schedule Owner | Review in Operations. Resume only a future interval. Recreate schedules copied from backup after review. |
| Stale claim or duplicate event | Workspace Owner | Inspect the existing run ID and current attempt. Do not retry with a new ID to bypass a conflict. |
| Restored operation | Recovery operator with workspace Owner | Compare the restored ledger with current evidence. Never replay an open record from a backup. |
| Unconfirmed delivery | Delivery reconciler | Check the provider receipt against the exact operation and definition. With no matching receipt, leave the action quarantined. |
| Uncertain AI usage | Authenticated usage operator | Follow the existing usage reconciliation procedure. No AI charge is created by this drill. |

These are responsibilities. Assign actual people before a hosted exercise. The delivery reconciler is a simulated identity in this rehearsal.

## Local rehearsal

Use the backend test environment on an isolated development host with MongoDB, PostgreSQL, Playwright and Chromium. Run from `emergent/` with an unprivileged account. Keep temporary files outside the checkout.

```sh
export MONGOD_BIN=/path/to/mongod
export PG_BIN=/path/to/postgresql/bin
export CHROMIUM_PATH=/path/to/chromium
python staging/pilot/recovery44.py
node staging/pilot/postgres43.cjs --review
node staging/pilot/postgres43.cjs
node staging/pilot/dataset42.cjs
```

The Python drill starts its own temporary localhost MongoDB. It takes a backup through the application's backup script, terminates its test worker after the fixture checkpoint and calls the same recovery function used under the drained startup gate. It races two claims, rejects the superseded worker and restores the checked backup into another database on the disposable instance. A separate simulated recipient stores receipts keyed by operation. The test uses no external network service.

The Chromium harness uses Studio scripts, an in-process API, synthetic users, in-memory workspace storage and disposable PostgreSQL over a private socket. The review case checks approval across reload, a stable run ID, a second claim, cancellation and a 390 px viewport. The regular runs also check Excel and PostgreSQL calculations and revocation.

## Hosted checks outstanding

1. As Editor, save a workflow with Owner review and a final text step. Run once. Confirm the approval is pending. Check the requester cannot self-approve.
2. Approve in a separate Owner session. Reload as Editor. Resume from history. Verify one completion on the same ID and a new attempt. Confirm an old tab cannot resume it again.
3. Repeat and cancel while waiting. Confirm no output and no usable approval. Repeat with a removed user, a suspended approver, a changed workflow and a paused policy. Check denials before release.
4. Repeat with the approved synthetic dataset if available. With PostgreSQL unconfigured keep the database journey marked blocked. Run no live deliveries. Record the imported commit, evidence and any pending hosting checks.

## Boundaries

The ledger is authoritative for attempt state. Approval consumption, audit insertion and receipt of the HTTP response are separate writes or events. A crash may leave a used grant with no response or a completed ledger record without a corresponding audit event. Inspect both records before starting another request. The default content-only restore preserves the live ledger. A full copied backup freezes open routes and pauses copied schedules. A backup alone cannot identify requests created after its cutoff.

Real provider receipts, paid calls, independent deployment recovery, remote database TLS, identity-provider sessions and physical devices are outside the local evidence. Do not infer exactly-once external delivery or production readiness. Stage 45 remains a separate, shadow-only evaluation.
