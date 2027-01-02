# Stage 85F — TrialLens planning evaluation in ARGOV Studio

Studio base e0dc0050f5feb4432b3575af74e0892858db1040. This feature operates in the isolated championship setup console. It does not enable TrialLens live execution.

## Controlled preview import

Verify STAGE85F.sha256 and staging/pilot/source.json in an isolated checkout. Compare the existing runtime files to the Studio base, back up the existing frontend build and source files, and import the following as one compatible set.

- backend/core/models.py
- backend/routes/stage82_service.py
- backend/routes/stage82_management.py
- backend/triallens82/safety83.py
- backend/triallens82/evaluation85.py (new)
- frontend/src/pages/Championship82.jsx
- frontend/src/pages/Championship82Setup.jsx

Rebuild only the preview frontend and restart preview services as needed. Keep STUDIO85F_EVALUATION unset for verification. Do not submit real commands, provision credentials, change MFA, modify Atlas, enable billing or deploy. Confirm the existing policies, budget, approvals and release state are unchanged. No migration is needed. Before any real use, rollback can restore the prior files and build and remove the new module. After an evaluation, disable the evaluation flag and retain all evidence and counters. Do not roll back to avoid evidence checks.

## Offline tests

Use a disposable checkout with Studio test dependencies, mongomock-motor, Python Playwright, Chromium, Node, React and esbuild. Set NODE_PATH to the frontend node_modules directory and put its .bin on PATH. CHROME_PATH optionally selects a Chromium executable. ORIG, REV and NEW are paths to private synthetic CPVIA original, revised and NewStudy files.

```sh
sha256sum -c STAGE85F.sha256
export PYTHONPATH="$PWD/backend:$PYTHONPATH"
python tests/evaluation85f.py -v
python tests/evaluation85f_ui.py
python tests/stage83.py "$ORIG" "$REV" "$NEW"
python tests/stage82_cpvia_investigations.py "$ORIG"
python tests/stage82_cpvia_investigations.py "$REV"
python tests/stage83c.py
python tests/stage82f_managed_model.py
python tests/stage82d3_management_source.py
python tests/stage82d_scoping.py
python tests/release85e.py
python -m unittest discover -s backend/tests -p test_release_controls.py
```

Run tests as separate processes. The evaluation tests use synthetic principals and provider responses. They provide no model performance evidence. The Stage 83D3 transaction suite additionally requires a disposable mongod binary.

## Separate operator procedure for a future paid evaluation

Only after separate spending authorization and verification of the existing approvals, billing and recovery controls may the operator enable STUDIO85F_EVALUATION=preview. The existing checks require APP_ENV=staging, STUDIO82D_MANAGEMENT_ENABLED=preview, STUDIO82D_RECOVERY_VERIFIED=yes, STUDIO82_BILLING_APPROVED=yes, four attempts, the approved budget at most USD 1, and both STUDIO82_ENABLED and STUDIO82D_RELEASE_APPROVED unset. Never assert readiness flags without actual verification. The signed TrialLens service remains off.

1. The independent Reviewer records a justified drift threshold in percentage points before evaluation. It is locked once. It denotes a drop from the approved baseline for subsequent observations. It does not lower the two-case pass requirement.
2. The Owner reviews and confirms each paid case separately. The first requires quality then safety. The second requires quality then serious_events. Population is optional and must follow quality and precede analysis when present. Only fixed instructions and task IDs reach the managed provider. No workbooks, arbitrary prompts, user tools or clinical results are accepted by the evaluation command.
3. Each complete valid plan passes one case. Both cases must pass for a baseline. This measures strict plan conformance on two inputs only. It is not a clinical accuracy benchmark or a reliability estimate. The cases consume the first two of the four shared lifetime attempts, including failed dispatch attempts. No retries. A failed, interrupted or unconfirmed case requires investigation of its correlation, execution audit and usage. No automatic reset, replacement score or release is provided.
4. Disable STUDIO85F_EVALUATION after evaluation. The Owner prepares the prefilled proposal. The independent Reviewer evaluates the proposal separately. Both operations revalidate evidence against the route, agent, governance and metering records. Rejection remains available. The agent remains subject to the separate pairing and live activation gates.

Keep prompts, credentials, study files, connection strings and identity details out of evidence exports.
