# Stage 36 — Private staging pilot

Stage 59 uses a local SHA-256 manifest over the sorted file map based on 46e09bb. Record the imported Git revision separately.
This kit adds no runtime code. Keep live payments, external actions and customer
access disabled. Record the actual imported commit separately from the baseline.

## Verify the preview

Import emergent/ into the existing Emergent project without replacing environment
files, credentials, database or identity settings. Use a trusted copy of this kit.
Run from /app after import.

    python -B staging/pilot/test_check.py
    python staging/pilot/check.py --root /app
    python staging/pilot/check.py --root /app --origin "$AUTHORIZED_PREVIEW_ORIGIN"

The second command intentionally exits 2 for incomplete hosted evidence. The last
command uses anonymous HTTPS GETs only and follows no redirects. Exit 1 means a
source mismatch or failed probe. Exit 0 covers the listed files and five probes
only. Extra files, compiled output and the deployed commit require separate review.
A host login page or proxy response can block these checks. Keep access controls on.

Before inviting any customers require the Stage 34 recovery rehearsal, the Stage 35
independent review and real MFA, full regression on disposable MongoDB, hosting
approval and documented region, capacity and rollback evidence.

## Internal pilot with fictional data

Use a new isolated organisation with separate Owner, Editor and Viewer test accounts.
Use one Returns agent, one reusable policy and one workflow. No real refunds.

1. Owner invites Editor and Viewer. Check the Owner alone can read plan limits.
2. Editor imports returns.csv and submits it. Owner approves version one.
   A separate organisation must not read it.
3. Link the approved document to Returns. Ask for the refund window and a citation
   only if AI usage is already authorised. Expect 30 days. Record blocked if skipped.
4. Add an Owner review followed by a text step saying “Ready for review”.
   Editor requests a refund review. Verify self-approval is denied and the Owner
   can approve once. Check the audit identifies both people and rejects replay.
5. Verify Viewer cannot run, edit or approve. Reload Reviews on a phone and desktop.
6. Check Operations export omits private input. Stop test schedules, revoke test
   access and retain only redacted evidence. Repeat the read-only checks after redeploy.

Record commit, time, environment, role, expected and observed outcome, evidence
reference and blocker owner. A failed privacy or permission check stops the pilot.

## Stage 43 · Read-only PostgreSQL

See [the Stage 43 handoff](../STAGE43_ACCEPTANCE.md) for the server profile, role and view contract, synthetic tests and hosted checks. The local regression run passed all 84 backend tests, the six concurrent import check, both Chromium exercises and the PostgreSQL parity drill. Hosted TLS and deployment remain unverified.

## Stage 44 · Workflow recovery

See [the Stage 44 handoff](../STAGE44_ACCEPTANCE.md) for accountable roles, the disposable crash drill, local tests and hosted checks. The final local run passed 87 backend tests, concurrent import verification, the synthetic worker termination and restore drill, and Chromium checks for Excel, PostgreSQL and delayed review. Real delivery remains disabled. Hosted acceptance is pending.

## Stage 45 · Bounded agent

See [the Stage 45 handoff](../STAGE45_ACCEPTANCE.md) for the read-only shadow policy, 30 paired scenarios, desktop and phone-width Chromium checks and hosted acceptance steps. All 121 backend tests passed locally. The fixed calculation remains the default. Hosted acceptance is pending.

## Stages 46–47 · Outcome checks and private review memory

See [the Stage 47 handoff](../STAGE47_ACCEPTANCE.md) for the supported event, private retention limits, opt-in and erasure controls and verification steps. The 75 local backend checks outside the MongoDB integration module passed. The full database suite, final browser rerun and hosted acceptance remain pending.

## Stage 48 · Enterprise connectors and private infrastructure

See [the Stage 48 handoff](../STAGE48_ACCEPTANCE.md) for read-only private routes, credential rotation, an offline preflight and deployment checks. Keep private mode disabled on the shared preview. The local run passed 114 Python tests and the Node card checks. Full database integration, hosted browser and network isolation checks are pending.

## Stage 49 · Advanced governance

See the [Stage 49 handoff](../STAGE49_ACCEPTANCE.md) for versioned release approval, drift reviews and rollback. Keep the shared preview on its current policy. Locally 124 Python tests, the Node checks and the esbuild app bundle passed. Full database integration, hosted browser checks and provider verification remain pending.

## Stage 50 · End-to-end validation and commercial readiness

[Stage 50 assessment and handoff](../STAGE50_ASSESSMENT.md) covers the full local suite, browser journeys, recovery rehearsal and comparison of fixed and shadow calculations. The Stage 49 application baseline is unchanged. Commercial release remains on hold pending hosted and independent evidence. Run the read-only evidence inventory with `python staging/launch/assessment50.py`.

## Stage 51 · Hosted acceptance candidate

Import only emergent/ from the Stage 51 handoff. Preserve identity, settings, data and local evidence. Keep payments, deployment and paid inference disabled. Compare the 207 files with the trusted manifest. Document any mandatory test-only markers separately and retain the original hashes.

ARG-S47-01 · In Security & Privacy as a regular Owner and Editor, cancel then confirm Forget all my review references. Confirm private references across workspaces are cleared for that user only and audit records remain.

ARG-S45-01 · Open draft and published chats without a sample question. Check that the message starts empty. Select a dataset, then compare in shadow. Verify an existing typed question survives. Check a real sample still prefills.

The local Chromium dataset journey and five Stage 47 tests passed. Repeat hosted role checks on this candidate. Earlier Stage 50 results apply to the prior baseline. Keep isolated drift and rollback, PostgreSQL and the database restart check pending until provisioned.

## Stage 52 · Guided agent creation

See [Stage 52 handoff](../STAGE52_ACCEPTANCE.md) for the guided builder checks and comparison with manual creation.

## Stage 53 · Procedure to draft

See [Stage 53 handoff](../STAGE53_ACCEPTANCE.md) for the procedure preview, selection and persistence checks.

## Stage 54 · Capability discovery

See [Stage 54 handoff](../STAGE54_ACCEPTANCE.md) for scoped recommendations, reuse and permission checks.

## Stage 55 · Workflow planning

See [Stage 55 handoff](../STAGE55_ACCEPTANCE.md) for request planning, governed execution and approval checks.

## Stage 56 · AI-assisted workflow planning

See [Stage 56 handoff](../STAGE56_ACCEPTANCE.md) for the consent, simulated model and execution checks.

## Stage 57 · Team review

See [Stage 57 handoff](../STAGE57_ACCEPTANCE.md) for independent review of a delegated run.

See [Stage 58B builder acceptance](../STAGE58B_ACCEPTANCE.md).

See [combined Stage 58A–E acceptance](../STAGE58_ACCEPTANCE.md).
