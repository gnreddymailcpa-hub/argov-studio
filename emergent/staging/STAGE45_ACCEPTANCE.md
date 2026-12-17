# Stage 45 · Shadow review for linked datasets

## What the pilot does

Use one existing agent with a pinned dataset. Open its test chat or published chat. Select the version under **Answer from**, expand **Shadow review**, choose the question and press **Compare in shadow**. Expand **Fixed result and checks** for the baseline, the selected checks and run ID. The ordinary Send and Calculate paths are unchanged. Changing the goal or source clears the display. An in-flight request may still log a check on the server.

This is a deterministic policy with templated explanations. It selects checks from a closed list based on the source, question and observed evidence. It does not call a model, retry, replan, write to the source, send reports, export results, change agent settings or save drafts in chat. Internal governance requests, approval consumption and audit recording still apply. The result is a draft for human review with no clinical recommendation.

| Evidence | Selected checks | Limitations |
|---|---|---|
| Excel, adverse events by arm | Check unique ADSL subjects, match ADAE events, reconcile repeated events when present, count within arms, compare | Requires USUBJID on both sheets and ADSL.ARM. Each arm needs at least five subjects. All ADAE rows count regardless of severity or timing. |
| Excel, mean age | Check unique subjects, verify AGE and compute the mean, compare | Requires at least five subjects with complete numeric AGE in the pilot range 0–130. Confirm units separately. |
| PostgreSQL, adverse events by arm | Check approved totals, cell sizes and suppression, recompute rates and compare | One read of the Stage 43 aggregate. Both paths use the same approved rows. This cannot detect an incorrect SQL view or verify patient records. |

Version 1 allows five planner checks, zero model spend and a 15-second comparison window including source loading and permission rechecks. These pilot limits apply uniformly. The fixed calculation and authorization checks are separate from the check count. No client-defined goals, tools, instructions or execution limits are accepted. A changed binding, missing evidence, discrepancy, expired permission or exceeded limit withholds the draft. Recheck the version, fields, population, rounding and access with the responsible Owner. Do not retry by switching to AI chat.

The existing dataset.calculate permission applies. A shadow approval is bound to the task, pin, versioned planner limits and normal governance context. It cannot authorize the normal calculation or a download. Audit metadata includes the role, source ID and version, agent version, check codes, elapsed time, decision, input digest and a result digest on success. A shadow receipt cannot serve as an export receipt.

## Reproduce locally

Use an isolated development environment and disposable databases as in Stages 42–44. From emergent/ with the backend dependencies, Playwright, Chromium and the Stage 43 driver installed, run the following.

```sh
(cd backend && python -m pytest -n0 -q tests/test_stage45.py)
node staging/pilot/dataset42.cjs
node staging/pilot/postgres43.cjs
node staging/pilot/postgres43.cjs --review
```

The paired API experiment uses 30 fictional scenarios, five attempts per design, for 300 scored attempts plus denial prechecks for recovery. The oracle checks expected answers and refusals. The five groups cover six routine, six ambiguous or incomplete, seven denied, seven adversarial and four recovery cases. Recovery trials re-enable an authorized fixture after a denial. The separate Stage 44 drill covers process termination. Independent human review, production latency, reviewer time and business benefit remain unmeasured.

## Hosted acceptance pending

1. Import only emergent/ from the Stage 45 handoff commit on emergent-staging. Preserve credentials, environment, sign-in, data, branding and connector settings. Keep payments, publishing, external delivery and paid AI calls off. Restart the preview. From /app run `python staging/pilot/check.py --root /app`. Exit 2 with no mismatches means hosted checks are still pending.
2. Use a disposable organization and the synthetic41.py workbook outside Git. Select ADSL and ADAE only. As Editor submit version 1 for independent Owner approval and link it to a synthetic draft. Use an existing approved synthetic published agent for published checks if available. Record a blocker if missing. Never use real patient data.
3. Confirm 11 of 20 subjects (55.00%), 13 events, Pilot 6/10, Reference 5/10 and mean age 30.5. Verify the extra repeated-event check, version and audit ID. Compare draft and published pins after reload. Confirm no download action on shadow output and no shadow content in chat.
4. Switch question or source while waiting. Verify no stale output. Test Viewer, removed member, expired approval, withdrawn source, different organization and a blocked calculation. Stop on any unauthorized result. Verify the same behavior on desktop and a phone. Record physical and emulated devices separately.
5. If an approved synthetic PostgreSQL connection is provisioned, confirm the single supported question, cutoff, totals, suppression and refusal after revocation. Otherwise leave it unconfigured and mark this part blocked. Record the exact commit, role, environment and redacted results. Do not publish, push from the preview or start paid work.

## Local results

Both designs met the expected outcome on the first attempt for 30/30 scenarios and on all five attempts for 30/30. All 34 Stage 45 tests passed within the 121-test regression suite (six warnings). The concurrent MongoDB import check produced one asset from six requests. Local Chromium passed the Excel and disposable PostgreSQL journeys including published pinning, changed questions, 390 px layout, revocation and delayed workflow approval. The browser harness uses synthetic identities and an in-process API. These results establish repeatability for the tested cases only. Keep the fixed workflow as the default pending hosted and independent review.
