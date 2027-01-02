# TrialLens · Judges walkthrough

Open frontend/judges.html locally in Chrome or use /judges after a separately authorized preview import. The page uses only the original Stage 90 CPVIA synthetic extract. Its participant IDs are aliases. No sign-in, upload, external model or live governance request is needed.

Choose Start interactive demo. The investigation plan reports completed local checks. Expand Why TrialLens chose these checks for the reasoning behind each step. Follow the 96 reports through 90 qualifying reports to 42 people. Inspect event row 26 for an exclusion and row 3 for a repeat. Expand the source records or repeated IDs as needed. Print opens the evidence sections for the report. Compare the four investigations within the same workbook.

Try automatic approval demonstrates a local denial. View evaluation evidence shows the historical Stage 85I blocked release, independently of these calculations.

Verify sha256sum -c STAGE91.sha256 in a clean checkout. Run python tests/judges86.py and python tests/cpvia89_verify.py /path/to/adam_test_cpvia.xlsx with the original test source available. The only runtime file changed from Stage 90 is frontend/judges.html. Existing routes, authentication and the backend remain unchanged.
