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

## Dataset import checks

Use the fictional workbook in a new test organization. Leave all earlier datasets in place.

1. Select the intended agent and import only ADSL and ADAE. Repeat the same selection, including once with a renamed copy. Expect one dataset and the message “Already imported. No copy was created.” Verify the agent selection survives each import. Check the short dataset ID and the local upload date and time.
2. With a second synthetic user in the same workspace, repeat the import while the first version is private. The second user must receive a private dataset of their own with no indication of the first one. Repeat in another workspace.
3. Submit the first version and approve it as a different Owner. Link v1 to the draft. Ask dataset should open immediately. Verify the card identifies the linked agent and offers Ask dataset in place of a second Link button. Wait for cloud save, reload and check the agent and short ID.
4. Import the same filename with the third worksheet selected too. Check that Cancel leaves the existing version alone. Repeat and choose Save as v2. Verify that v2 stays private, with its own timestamp, and that the link and calculation still use v1. Saving a new version during review requires confirmation because it cancels the pending review.
5. Import a different selection under the same filename and choose Create separate dataset. Check the two short IDs differ and the linked v1 still works. Keep both for the duration of the test. Never withdraw a dataset merely because its name matches.

Matching uses the creator's active datasets in this workspace. It compares the parsed selected sheets, including their names, column headers, values, types and order. Formatting and excluded sheets do not affect the comparison. Upload new version checks only the chosen dataset's own history. A repeat import never edits a link or merges older duplicates.

## Published agent chat

Use only a fresh synthetic agent and the fictional workbook. Leave existing agents and datasets unchanged.

1. Give the agent a goal, step and reference notes. Link the approved ADSL and ADAE selection to the draft. Publish this synthetic agent in the test workspace with any required approval. Wait for cloud save and reload.
2. Open My Agents → Run. Under Answer from, verify the published dataset ID and version. Send `Average AGE in ADSL`. The generated workbook should yield mean 30.5 across 20 records. Send `How many subjects had adverse events by arm?` and verify 11 of 20, Pilot 6 of 10 and Reference 5 of 10. Verify the filename and version on both answers. Check the published dataset.calculate audit records and zero AI cost.
3. Request the report as an Editor. Expect the same independent review as in Dataset Library. Unsupported questions must return guidance without a model request. Leave AI chat off during hosted testing.
4. Verify a draft-only link cannot be used by the prior published agent. Add a new approved version to the draft and verify the published answer still uses v1. With multiple published datasets, require an explicit selection. Check governance denials and withdrawal without any AI fallback.
5. Test at 390 pixels and desktop width. Dataset answers are transient. They should not enter remembered AI chat or reappear after reloading the page.

## Local checks and limits

With Playwright, Chromium and the Python test dependencies available in a development checkout, run `node staging/pilot/dataset42.cjs` from the imported application directory. Set `CHROMIUM_PATH` for a system Chromium. This offline check uses a generated workbook, synthetic identities and an in-memory API. It seeds the server draft link, stubs cloud save and uses the Owner approval API directly. It checks the dataset and report components at 390 and 1280 pixels. No workbook is stored in the checkout.

The local full suite passed 81 tests with a disposable MongoDB 7.0.14 instance and in-memory fixtures. Six concurrent imports against that MongoDB produced one asset and five duplicate responses. The Chromium check passed, including both download formats and published chat with synthetic notes, memory and skills. The MongoDB regression also covered publishing, reloading, draft changes, version pinning and withdrawal. Hosted sign-in, real cloud save, the Owner controls in a signed-in browser, restart and physical device checks still need hosted evidence.
