# Offline verification | Stage 75 preview candidate

Use Chromium, Playwright, openpyxl and the existing offline backend test dependencies. Keep synthetic workbooks private. Run from repository root. The two variables below denote private absolute paths.

```sh
sha256sum -c STAGE75.sha256
(cd frontend && npm run build)
node tests/kernel74.mjs
python tests/stage75.py "$ORIGINAL" "$REVISED"
python tests/stage74.py "$ORIGINAL" "$REVISED"
python tests/stage73.py "$ORIGINAL" "$REVISED"
PYTHONPATH=backend python tests/verify.py
```

Stage 75 screenshots go to /tmp/triallens75 unless SHOTS is set. Use a private directory and redact any identifying details before sharing. Only use the synthetic fixtures.

## Observed offline

- Build, kernel permissions and budget, independent bid example and five schema probes passed.
- Two CPVIA workbooks, 85 fields each. 170 profiles matched. CNSR COMPLETED fell from 8/120 to 5/120. Missing rose from 0 to 3. Eight still require review. R38, R48 and R57 changed. Safety stayed at 42/57. The unknown ADSL worksheet check refused the request.
- Stage 74 generated 25 variants of one independent schema. The separate Stage 75 test generated a two-sheet Lab and Roster study, reordered revision and small-group variant. Covered AND, OR, grouping, cross-sheet linkage, invalid ISO dates, editing and toggling rules, duplicate keys, repeats, outliers, cancellation and rejection of an unregistered adapter.
- Browser runs at 1440, 1024, 768 and 390 CSS pixels exercised both CPVIA files and five guardrail controls. One local run took 4.251, 0.765, 1.019 and 0.492 seconds respectively from file selection to the visible trace. Timing includes browser overhead. Synthetic network interception saw only the mocked configuration route beyond page and mock identity. No external inference.
- The first generic query implementation intercepted Average age by arm. Restoring clinical routing fixed the test. The mocked verify suite passed including clinical holds, independent review, isolation and export. Existing local welcome and landing scripts from Stage 71 also passed against the unchanged frontend. They are outside this commit.

## Scope limits

No hosted import or hosted tests. The separate Emergent stage73_independent.py suite was unavailable. Confirm it and any approved test-only corrections there. Hosted telemetry, kill switch value, authentication differences, credits and server audit retention remain unverified. No accounts or settings changed. Advanced grouping, session rules and key comparisons are local draft operations. Only supported field queries compare previous counts automatically. No database or persistent governance integration. The URL, credentials, model provider and current preview configuration are outside this change.
