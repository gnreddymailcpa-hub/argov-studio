# Stage 49 · Model releases, drift review and rollback

## Emergent handoff

Import only `emergent/` from the Stage 49 handoff on `emergent-staging`. Preserve data, users, credentials, authentication, branding and settings. Keep paid calls, payments, external actions and deployment off. Verify `python staging/pilot/check.py --root /app` against the pinned application revision. Record the handoff commit separately. A result of 2 with no mismatches leaves hosted checks outstanding.

**Keep the shared preview on its current model policy.** On that preview check Governance in an organization as Owner, Editor and Viewer. Owners should see Model releases and Refresh. If no eligible profiles exist the panel should explain why. Other roles should see no controls and receive 403 from the API. Check desktop and 390 px layouts. Run the synthetic tests below. Keep the remaining hosted tests pending until a dedicated synthetic environment with two independent Owners and two approved versioned profiles is available.

## Operating boundary

This is an opt-in control for a whole organization. The first approval changes its model policy. There is no single-Owner override or switch back to an unreviewed profile. Keep at least two active Owners. Standard workspaces keep the existing model policy.

- Configure versioned profiles separately in the deployment's existing `ARGOV_MODELS` catalog. Use unique IDs and set `releaseVersion` to an immutable build identifier such as `build-001`. Adding a field to an existing profile changes its fingerprint. Create new profiles to avoid disrupting active routes. Each must be ready, permitted under sovereignty and allowlist rules and approved in the platform model registry. The default provider alias cannot be selected. The operator must verify that the provider serves the declared version. Argov cannot attest to remote weights.
- Only selected published agents can call the controlled model. AI drafting, test chat, workflow and team model calls are unavailable in this mode. Local dataset calculations keep their own governance rules. Approval replaces the route's agent list. Between proposals, Owners can use AI Costs to add an agent for publication on the same model. Its model calls still require a new release.
- A release covers up to 25 selected publications. Each has a version and hashes of the published snapshot, prompt template and skills. Re-evaluate changes to the published agent, model profile or evaluator. Runtime inputs and retrieved passages vary by request. The panel records human-supplied evaluations. It does not train models, collect metrics automatically or perform statistical validation.
- Record an intended use, versioned evaluator, cohort code and whole-number quality score from 0 to 100. Higher scores are better. For predictive models also supply calibration error in percent, where lower is better, and 2–20 distinct subgroup scores. Use consistent measurement definitions and pseudonymous group codes. Never enter patient information, credentials or sensitive prompts.
- A new observation compares against the approved baseline. The largest overall score drop, subgroup drop or increase in calibration error determines drift. At or above the threshold the system pauses model calls, cancels pending changes and requires another independent approval. A later favorable observation cannot clear the pause. An in-flight provider request may still be billed. Argov checks the release again before returning a controlled result.
- Rollback restores the prior approved model profile and its publication pins when still eligible. It cannot revert agent edits, restore data or undo external calls. A paused release cannot become the rollback target. The first activation has no predecessor. After rollback propose a fresh release before switching again.
- The model policy, pending proposal, release state and latest 100 decisions and observations share one revision-checked document. Export review evidence for longer retention. Controlled execution records include the release ID, revision, evaluator, profile fingerprint and publication pin. Protect exports as internal governance records.

## Isolated acceptance sequence

1. Use fictional records, two Owners, an Editor, a Viewer and a second tenant. Provision isolated test profiles A and B with a synthetic responder. Publish a test agent. Confirm the original model policy is active before approval.
2. In Governance → Model releases propose A with baseline 90, threshold 5 and evaluator v1. Verify the proposal's baseline, agent, model and hashes. Reject self-approval and stale decisions. Have the other Owner approve. Reload, verify the activated profile and run the published chat against the synthetic responder. Check the release ID in exported review evidence. Check denial for the draft and another tenant.
3. Propose B with the same publication and approve independently. Use predictive scores 90 overall, 88 and 92 across two groups, and 4% calibration error. Record 86 overall with unchanged groups and calibration. Confirm calls remain available. Record 9% calibration error. Confirm the pause, repeat with 4% and verify the pause remains. Confirm a local authorized dataset calculation still works.
4. Request rollback. Confirm self-approval fails. Have the other Owner approve and verify profile A after restart. Confirm no single-Owner route switch in AI Costs. Change the published prompt or skills. Confirm the new publication cannot call the model until independently re-evaluated.
5. Verify role removal, model withdrawal, pending version changes and concurrent decisions against the hosted database. Collect redacted evidence with timestamps and actual commit. Report any mismatch or unexpected provider traffic and stop.

## Local verification

From the backend directory with test dependencies installed, use synthetic settings and no real keys.

~~~sh
python -m pytest -n0 -q tests --ignore=tests/test_stage22a.py
python -m pytest -n0 -q tests/test_stage22a.py -k 'test_stage29_keys_and_transfer or test_stage29_gateway or test_portable_layouts'
node tests/private_connections.cjs
node tests/publication_status.cjs
node tests/release_controls.cjs
~~~

The release panel check needs esbuild, React and react-dom on the Node module path. The local run passed 121 Python tests in the first group including 10 Stage 49 cases, plus 3 in the second group. The three Node checks and an esbuild bundle of the app passed. In-process HTTP, simulated identities and provider responses, an in-memory database and static React rendering were used. The other 49 database integration cases, hosted browser, live provider verification and deployment remain unverified. Stage 50 requires independent end-to-end testing and a separate release decision.
