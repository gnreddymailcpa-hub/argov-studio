# TrialLens judges workspace

Open /judges in a private window. Select Start interactive demo to see four headache reports from three distinct participants in Cedar. Twelve of thirteen participants qualify for the safety population. Check the duplicate ID in Source evidence, expand the counting rules, and compare the ADAE row numbers with Download workbook. Switch to Iris and run Headache to see five affected participants out of twenty. Try All events, Serious and Severe. Print or save a PDF from the results.

View evaluation evidence explains why ARGOV blocked release. The historical figures are from the supplied Stage 85I report. One plan passed and one was withheld. No qualifying baseline exists. These figures are a static summary. The two fictional workbooks are analysed in the browser independently of that evaluation. No login, model, clinical data, Studio connection or approval action is needed.

## Preview verification

Verify sha256sum -c STAGE87.sha256 in this checkout. From the Stage 86 judges branch only frontend/judges.html changes at runtime. From TrialLens Stage 85H include frontend/server.js and frontend/build.js as well. Preserve the existing private workspace. Back up the affected files and generated output before import. Build with node build.js in frontend. Only restart the preview frontend.

Run python tests/judges86.py and python tests/workspace83a.py "$ORIG" "$REV" "$OTHER" (original CPVIA, revised CPVIA and NewStudy workbook paths) in the offline test environment with Chromium. Check both workbooks, eight investigations, evidence and responsive layouts. Test /judges in an anonymous browser and verify existing signed-in routes independently. The header uses an inline SVG recreation of the supplied ARGOV mark.
