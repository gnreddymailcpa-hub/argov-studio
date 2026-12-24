# Stage 59 | Approved workflow to reviewed team answer

Local candidate based on e4e066e. The manifest identifies this local file set, not a Git commit. Run the source checker before importing and record the actual revision separately. Re-pin the manifest to the upstream app commit at release.

## How to use it
1. In an organization, save a team with assigned manager, specialists and reviewer. Save a text routing workflow with an Owner review step.
2. Run the workflow. An independent Owner approves the request in Governance.
3. As the requester, refresh run history in Workflows and expand the approved entry. Choose Send to a team for review, pick the team and select Resume with team. Dismiss the confirmation to leave the run untouched. Confirming can incur AI charges.
4. The route resumes once. The team receives the saved route output. Open the Review inbox. The requester sees only a ticket until another Owner approves the exact text. Rejection keeps the result hidden. Review records last seven days.
5. The original route and team submission are separate operations. If a team fails after routing completes, inspect history and the inbox. The completed route cannot be replayed. No automatic retry or external delivery.

## Verification
Local Chromium, FastAPI TestClient, disposable MongoDB, synthetic identities and fixed model responses. Run staging/pilot/validate59.py with backend test dependencies, openpyxl, pytest, Playwright, MONGOD_BIN and CHROMIUM_PATH. PILOT_SHOTS selects an existing screenshot directory. Run only in isolated staging with test credentials. The launcher creates a disposable database and rejects external application connections.

The test provisions agents and teams via API. The Editor saves a generated plan in Chromium. Workflow requests and first approval use the API. The Editor resumes with a team on a 390 px screen. An independent Owner reviews at 1440 px. The requester receives the exact approved answer after refresh. Tests cover premature dispatch, missing confirmation, objective substitution, unauthorized roles, replay, modified decisions, suspension, and rejection. Calculations stay local. A separate synthetic workbook returns 11/20 after the team path is refused.

Hosted identity, live model behavior, infrastructure and production acceptance remain unverified. Do not run paid confirmations on the shared preview.
