# TrialLens · CPVIA judges walkthrough

Start at /judges. The original CPVIA test workbook contains 96 adverse-event rows. Six lack the treatment-emergent flag Y. Of 60 participants, 57 qualify for the safety analysis. Among them, 42 have at least one qualifying report. The 90 reports include 48 additional reports across 26 repeat participants. Select ADAE row 26 to examine an exclusion or row 3 for a repeat.

Choose Compare with CPVIA revised. The safety result is unchanged. The ADTTE censoring flag check shows eight invalid values in the original versus five invalid and three missing in the revision. Both need eight reviews. Neither changes the safety calculation. No survival analysis is performed.

The browser uses minimized extracts of adam_test_cpvia.xlsx and adam_test_cpvia-change.xlsx. Each preserves row order, treatment labels, 60 ADSL records, 96 ADAE records and 120 ADTTE records. P001–P060 are roster-order aliases. The original files, original identifiers, unrelated fields and ADTR are excluded. The downloadable extracts and JSON are visible to anyone with page access. Use only for approved synthetic test data.

The agent follows local rules. The policy example is illustrative and the historical Stage 85I blocked release is unchanged. No external model or approval request is made.

## Offline checks

Run python tests/judges86.py in the Chromium test environment. With the two original workbooks available locally, run python tests/cpvia89_verify.py "$ORIG" "$REV" and python tests/cpvia85.py "$ORIG" "$REV" "$OTHER" with NewStudy as OTHER. The optional tests/cpvia89_extract.py generator accepts the original, revision and a destination HTML copy in that order. It checks the two input hashes. Rebuilding XLSX files can change archive timestamps.

## Emergent preview only

Verify sha256sum -c STAGE89.sha256 in an isolated checkout. Compare runtime files with the approved TrialLens base. From Stage 86, 87 or 88 only frontend/judges.html changes at runtime. From 85H include frontend/server.js and frontend/build.js from this commit. Stop on unexpected changes. Back up affected files and generated output, run node build.js in frontend and restart only the preview frontend if needed. Test /judges signed out, both versions, four questions, evidence, policy denial, downloads, print and protected /workspace. No MFA, backend, billing, release or production changes. No paid calls.
