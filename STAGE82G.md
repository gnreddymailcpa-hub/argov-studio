# TrialLens Stage 82-G: governed clinical investigation engine

Source-only extension of Stage 82-F. No changes to live configuration, shared
database, Atlas schema, budgets, approved model, accounts or published agent.

## Private contract

The existing authenticated POST /api/internal/triallens82/run accepts the
additional scenario agentic_investigation, using the unchanged workbook,
trial_org, synthetic_consent and model_consent request fields. This is an
additional aggregate investigation, not a replacement for the existing
eleven scenarios. The judges broker and UI must independently be updated
to expose it after integration acceptance. Do not upload identifiable data
or put source workbooks, graph outputs or credentials in Git.

The new scenario requires STUDIO82_INVESTIGATOR_ENABLED=yes, existing
readiness and budget gates, plus an explicit owner-proposed and
independent-reviewer-approved triallens.investigate policy. Other scenarios
do not require this new capability. The new path uses the existing signed
transport, isolated runtime, model, policy, budget and audit pipeline.
Ten governed invocations maximum: ingest, initial model plan, prepare,
four domain probes, follow-up model plan, hypothesis test batch, report.
Two model calls use existing lifetime limits and accounting; only bounded
server-approved task identifiers reach the provider. No provider fallback,
automatic approval, source changes or model calls in the local test.

## Investigation workflow

1. The live model orders mandatory subject, safety, tumour and endpoint probes.
2. Deterministic tool results create findings and source-cell evidence.
3. Mandatory hypothesis tests examine shared coordinate patterns and OS/PFS
   date overlap. A counter-test of subject independence becomes available
   only if multiple domains have invalid numeric observations.
4. The second live plan orders required tests and may select the optional
   counter-test. The server refuses unknown or missing required task IDs.
5. A signed, review-only result contains eleven investigations, graph nodes
   and edges, result hash and root-cause hypothesis statuses. Evidence is
   derived from the uploaded data; coordinates are not assumed to represent
   the same subject. Clinical and causal claims are not certified.
6. De-identified pattern candidates can be extracted for independent review.
   Candidates are NOT published knowledge; no automatic promotion or retrieval.
   The existing Stage 82 release prohibits knowledge references. Persistent
   approved pattern assets, scope-bound retrieval, independent review and
   recovery/withdrawal tests require a separate isolated release. Do not
   use global-db knowledge functions from the championship runtime.

The source test is intentionally read-only and runs on an operator-supplied
workbook. It also tests a disposable in-memory counterfactual, not a live
or clinical data modification. Execute from repository root:

    python tests/stage82g_investigator.py /private/path/actual.xlsx
    python -m compileall -q backend tests

Before hosted acceptance: verify manifest hashes, run existing Stage 82
regressions, approve the new capability in the management console,
verify recovery and remaining model budget, enable only the dedicated
preview, then verify genuine signed responses, all audit events,
provider receipts, replay denial, failure withholding, isolation and
the optional planning path. Run on the actual study, an authorized
corrected copy and a schema-invalid copy. Confirm unchanged shared DB.
No live acceptance or certification is implied by this source change.
