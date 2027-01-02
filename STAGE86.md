# TrialLens Stage 86 — judges’ workspace

Serve /judges directly from the TrialLens frontend. The only runtime changes are frontend/judges.html, frontend/server.js and frontend/build.js. Parent 3772a03a6282ec8eb0dcce1af5a1c142e2a17b87. Keep /demo redirecting to the authenticated /workspace. The normal login form still honors an explicit next=judges destination. The public URL requires no authentication at application level. Confirm the host permits guest access in a fresh browser before sharing.

## Two-minute walkthrough

1. Open /judges in current Chrome or Edge. Run Headache on Cedar. Four qualifying reports represent three of twelve eligible participants (25%). Open the workbook to verify ADAE rows 2–5.
2. Compare serious and severe events. Both affect two people, but the two sets of rows differ. Change to Iris and run All events. Twelve qualifying reports represent ten of twenty eligible people.
3. Read the historical governance decision. One plan passed and one was withheld. No model release qualified. Open the cost details or print the results.

## Boundaries and provenance

Cedar and Iris are fictional, embedded workbooks created for this walkthrough. No CPVIA files, user input, private records, keys or signed receipts are included. Results are computed in the browser by the pinned Stage 85H localSafety code. Keep the engine identical to workspace.html when making changes. The page has no uploads, sign-in, backend actions, model requests or persisted session state. The browser may send ordinary same-origin cookies on the initial navigation. The page never reads them.

The read-only summary is transcribed from the supplied Stage 85I report (private evidence ZIP SHA-256 30c9a90e1d1f9b0637ff84ce4b94ac6bfbe1479f96b06e727cf1fd55611cc7b4). It represents two past synthetic planning calls. It is not a live receipt verifier, clinical validation or a production release.

## Offline checks

Run python tests/judges86.py with Node, Python, Playwright, Chromium and openpyxl installed. It builds the static files, exercises the server on loopback, validates both downloaded workbooks independently, and checks eight investigations at six widths. Run tests/workspace83a.py and tests/cpvia85.py with the original, revised and NewStudy workbooks as arguments. tests/welcome.py and tests/landing.py cover the existing frontend.

For a controlled preview import first compare all three runtime files with their parent, back up the originals and generated build, copy only the three runtime files, run node build.js from frontend and restart only the preview frontend if required. Roll back by restoring those files and the matching build. No Studio, backend, authentication or evaluation settings are required.
