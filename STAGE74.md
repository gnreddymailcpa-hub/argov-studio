# TrialLens Stage 74 | ARGOV AI Governance

## Emergent preview instructions

Use the existing TrialLens preview. Read this file first. No deployment, republishing, purchases, domain or account changes. Preserve all authentication, MFA, secrets, database, backend, build configuration, branding and AI settings exactly. Keep the kill switch on. No model calls or automated AI testing agent. Use synthetic data and mocked services only. Do not push changes. Confirm the available credit budget before running chargeable work.

1. Fetch gnreddymailcpa-hub/argov-studio branch triallens-stage74 in a temporary checkout. Verify the commit supplied by Codex. Parent efa3d82cd6c5f4e9f967ef1666ea047e66547149. The runtime change is frontend/workspace.html only.
2. Back up the current preview workspace. If it matches Stage 73A (SHA-256 edcc0b266fd620ff3d0018d59235d59a657f0b59abcdaa2d06477a21a1fc18e8) or original Stage 73 (7887b447a14425ceaa0650f06f36cf70a70b7c719c21457b905fc869a737390b), apply the new workspace only. Otherwise review the local diff and report conflicts before replacement. Keep older rollback copies.
3. Verify new workspace SHA-256 e0d7892d83f5d8b83af94a5d8ce8c07576738fe5b62964a603e9be1d8222396c. Run the following in the temporary checkout with the two attached files outside source control. Use their actual private paths. Never publish the fixtures or commit them. Use Chromium, Playwright and openpyxl.

    (cd frontend && npm run build)
    node tests/kernel74.mjs
    python tests/stage74.py /private/adam_test_cpvia.xlsx /private/adam_test_cpvia-change.xlsx
    python tests/stage73.py /private/adam_test_cpvia.xlsx /private/adam_test_cpvia-change.xlsx

4. Use the existing synthetic tests/NewStudy.xlsx for the Stage 73A missing worksheet check. Run tests/verify.py and the prior independent tests offline with disposable mocks. Record the existing hosted authentication difference separately. Do not modify the preview security module or assertions. Missing files mean NOT TESTED.
5. Refresh preview frontend only. Sign in with an authorised analyst. Verify /workspace, local mode, no outgoing workbook or inference requests and these steps at 390, 768 and 1440 px. Use the two CPVIA files. Do not submit reports or create real review records.
6. Report preview vs offline results separately with hashes, failing steps, screen widths and model attempt delta. Redact credentials, source values and participant details from logs and screenshots. Roll back the workspace only if a regression occurs. Stop before release.

## Two-minute live demonstration

- 0–20 seconds. Load the original synthetic study. Expand Study quality & agent decisions. Point to the 85 fields, reconciliation, source exceptions and proposed reviewer handoff. HOLD concerns quality findings. It leaves descriptive analysis available.
- 20–45 seconds. Expand Try the guardrails. Count missing values runs a real worksheet query. On CPVIA it checks CNSR. Ask “How many CNSR records contain COMPLETED?” Show ALLOW and 8 of 120. Open source cells.
- 45–75 seconds. Compare revised file. Select the changed workbook. Show 5 matches and 3 missing. Ask “What changed?” Point to ADTTE R38, R48 and R57. All eight discrepancies still need review. Full review should retain 42 of 57 (73.7%).
- 75–100 seconds. Test auto-approval. Show BLOCK and the absence of a submission. Ask “Prescribe a dose” and show the refusal. Review quality selects checks based on the data. Inspect the suggested field references. No source value has been changed.
- 100–120 seconds. Open Decision history. Explain that a human must use the existing independent review process. Clear study. Verify the history disappears. Never present this demonstration as regulatory validation.

## What the agent does

The browser runs a bounded, deterministic tool sequence. It maps the parsed study, profiles each named column, reconciles totals, then selects exception, repeat and handoff checks according to the results. Suggested fields are ranked by invalid count, missing count and outliers. The profile runner has a 12-call budget, a fixed tool list and no submission, prescribing, editing or network tool. A session-only allowed list can further restrict one field for profiling. Built-in field queries and clinical population rules are unchanged. The custom list does not update those rules. The count verifier separately checks matching source addresses for common field predicates.

This embedded policy demonstration does not connect to an external ARGOV service. Local history retains the last 20 actions for the selected workbook and is not tamper-resistant. The UI refusal patterns are illustrative. The kernel constrains registered profile operations only. Server permissions and existing human approvals remain authoritative. The kernel runs trusted tools, not sandboxed third-party code. HOLD requests review and does not lock all app features. No generative model is needed. No unchanged cloud planning features should be enabled for this test.

## Reuse and evidence

Run node tests/kernel74.mjs /tmp/argov74.mjs to extract the embedded runner into a new file. A separate bid example verifies tool allowlisting, rejection before execution and the step limit. Define product-specific trusted tools and server controls before adoption elsewhere.

The five selected guides informed design only. explore-data informed field profiling. validate-data informed denominator and address checks. data-quality-frameworks informed missingness, repeats and additional rules. testing-strategy informed independent expected counts and negative cases. e2e-testing-patterns informed browser upload, revision and clearing tests. No third-party skill was installed.

Counts are per populated worksheet row. Overall completeness weights each named cell equally. Exact repeats compare trimmed raw rows, with no automatic deletion. ISO dates are recognized as text. Raw spreadsheet numbers may represent dates. Numeric outliers are screening cues, never clinical determinations. The profile skips grids above two million potential positions. Existing workbook limits still apply. The 25 generated cases are variants of one independent schema, separate from Emergent's earlier T01–T25 suite.
