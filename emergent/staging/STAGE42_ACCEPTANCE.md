# Stage 42 · Governed dataset and report actions

## Baseline

Emergent reported 22 passes, no failures, no blockers and one physical-device check outstanding for 31d1a2e. The reported source differences were four comment markers in tests. That evidence predates Stage 42. Preserve the database, authentication, configuration and existing agents. Do not push local workspace history, workbooks or exports.

## Default contracts

|Action|Rule|
|---|---|
|dataset.preview|Owners and Editors. Preview, create and replace pass this check. Existing library approval and ownership rules remain in force.|
|dataset.calculate|Owners and Editors. Requires the pinned, still-available version, current agent permissions and existing run policies. No inference call.|
|report.export|Owners are eligible. Editors must obtain one independent workspace Owner approval per download. A block overrides approval.|
|report.deliver|Disabled for everyone. No third-party delivery or recipient selection.|

The Owner can block or unblock individual actions under Governance → Agent inventory → Dataset and report permissions. The API also accepts capability and role conditions on governance policies. Existing broader policies still apply. Unblocking never overrides a different policy. The export service recomputes from the same dataset, so blocking calculation alone stops new calculations while eligible exports of existing results may continue. Block both to stop report access. Removing membership, withdrawing a dataset or suspending the agent blocks new requests.

The server records the action, scope, resource, actor, version, decision and hashes. A successful export means the server generated a file. Browser save and later handling are outside Argov. Displayed data can be copied. Download controls are not data loss prevention. Keep workbooks synthetic.

## Hosted checks required

1. Import the exact release from emergent-staging into the existing preview. Record commit, source check and any differences. Run the full test suite. Do not publish, enable payments, spend on AI, or change live provider settings.
2. Run staging/pilot/synthetic41.py in the imported layout. Keep the generated file outside Git. Follow the Stage 41 handoff through calculation with fresh synthetic accounts. Expect 11 of 20 subjects, 13 event records and a ten percentage point gap.
3. As Editor, filter Pilot and compare against Reference. Click Download filtered CSV. Expect no file, a pending message and one review request. Keep the result tab open. An independent Owner approves through Governance in another session. Retry the same download. Verify one CSV data row, the comparison, source version, original run ID and zero AI cost. Retry again and confirm a new approval is required.
4. Verify that changing the selection, reference, file format, requesting user, agent version or dataset cannot reuse the approved request. Approve HTML separately. Check the script-free report, chart, full calculation and provenance. Confirm an empty result disables downloads.
5. As Owner block exports only. Confirm calculation still succeeds but downloads are refused, including a prior result. Remove the block. Separately check preview and calculation blocks. Restore only policies changed by this test.
6. Test Viewer and outsider denials, a suspended approver, withdrawn data, agent suspension, and membership removal. Check distinct action labels and execution records. Do not include raw data or secrets in evidence.
7. Recheck desktop, 390 px layout, keyboard navigation and restart. Record any physical-device testing separately. Stop and report any permission, isolation or calculation failure.

## Local evidence boundaries

The targeted API tests use synthetic identities and in-memory storage. The Chromium component test uses an in-process API bridge with a seeded draft link and approvals through the API. The Governance page was bundled locally. Hosted Clerk, real MongoDB, the Owner controls in a signed-in browser, concurrent authorization changes and physical devices require separate verification.
