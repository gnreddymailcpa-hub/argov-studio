# Stage 56 · AI-assisted workflow planning

Import only emergent/ at the paired staging revision. Keep local data, credentials, configuration, branding, sign-in and prior evidence. Verify the pinned source manifest. No paid inference, publication, deployment or external actions.

## Hosted checks

1. Repeat Stage 55 standard preview. In an organization with an independent active Owner, open Workflows → Plan a workflow. Verify that Preview plan uses the free rules path. Confirm a Viewer cannot plan.
2. Enter “Flag tickets starting with billing as Billing and those containing urgent as Priority, then prepare a review handoff.” Click Plan with AI and dismiss. Check zero calls, writes and runs. Use synthetic requests only.
3. Only with an isolated simulated workspace model, confirm the AI request. Return the following fixture. If unavailable mark the confirmed hosted journey blocked. Never point the shared preview at a new provider for this test.

       {"rules":[{"op":"starts","term":"billing","label":"Billing"},{"op":"contains","term":"urgent","label":"Priority"}],"handoff":true}

4. Check first-match order, default Standard, independent Owner review and no automatic save. Changing the request or source must discard the preview. Save explicitly. Confirm no run until Run. Verify Billing for “Billing urgent”, Priority for “urgent issue” and Standard for “other” after separate approvals. Confirm self-approval and repeat resume are refused.
5. With a synthetic approved dataset selected, only the exact incidence metric is allowed. Verify the model receives the request and fixed instructions without rows, IDs, tools, chat history or agent notes. Confirm denial before inference for an unavailable pin. Simulate malformed replies, unknown labels, extra actions and policy changes during inference. Check no workflow is created. Report revision, roles, viewport and actual results.

## Limitations

This is a constrained proposal generator. Check semantic accuracy before saving. AI attempts may incur workspace charges even if no plan is produced. A saved proposal is editable and execution is governed by the final steps and server policy. The planner cannot send messages, schedule work, change permissions or perform arbitrary calculations. Local tests use an isolated database, fake model provider and intercepted browser requests (pilot/planner55.cjs).
