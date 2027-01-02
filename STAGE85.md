# TrialLens Stage 85 — Investigation Settings and Agent Details

TrialLens base f9679199460f86655863ff9401c4b2ec8a8d95d2. The only runtime change is frontend/workspace.html. Compare its pre-import SHA-256 with 268fec132007e2c9490e23dd581880d0df02e3b5801d62e985eb95a5f2a466ee and back it up before replacing it. Rebuild the preview frontend. To roll back, restore the backup and rebuild.

ARGOV Studio owns agent authoring, publication, permissions, model routing and budget. Investigation Settings selects a session scope within the assigned analyst's existing permissions. Agent Details separates configuration from the current investigation receipt. Local calculations do not establish a Studio decision. Independent review remains required.

## Offline checks

Use isolated checkouts with Node, Python, openpyxl, Playwright and Chromium plus project test dependencies. Set STUDIO to the Studio checkout at 156ffcbefe1c1563b3ac1a792b7fd1482847fda0. Set ORIG and REV to the private synthetic CPVIA workbooks. Run from the TrialLens root.

```sh
sha256sum -c STAGE85.sha256
(cd frontend && node build.js)
python tests/cpvia85.py "$ORIG" "$REV" tests/NewStudy.xlsx
python tests/ui83.py "$STUDIO" "$PWD" "$ORIG" "$REV" "$PWD/tests/NewStudy.xlsx"
python tests/workspace83a.py "$ORIG" "$REV" "$PWD/tests/NewStudy.xlsx"
```

The browser fixtures use simulated identities and simulated Studio and provider responses. They do not verify hosted connectivity, live planning, metering or independent reviewer sign-off. Keep workbooks and screenshots outside Git.
