# TrialLens · Original CPVIA workbook only

Stage 90 supersedes the earlier judges instructions. Open /judges and choose Start interactive demo. The only source is adam_test_cpvia.xlsx. The page contains one minimized extract, preserving the row order of 60 ADSL, 96 ADAE and 120 ADTTE records with participant aliases. The original identifiers and ADTR are excluded. Anyone with access to the page can download this test extract.

Of 96 event reports, 90 qualify. They represent 42 of 57 eligible participants. Explore Diarrhoea, Serious or Severe, select an event row and download CPVIA-original-extract.xlsx or the investigation JSON. The JSON records the extract SHA-256. The original workbook has eight invalid censoring flags and none missing.

Run python tests/judges86.py in the Chromium test environment. Run python tests/cpvia89_verify.py /path/to/adam_test_cpvia.xlsx for the row audit. The generator tests/cpvia89_extract.py accepts only the original input and an HTML destination copy. It checks the source checksum before extracting data.

## Preview import

Verify sha256sum -c STAGE90.sha256 in the isolated checkout. Check the approved TrialLens preview base and back up the affected runtime files and generated output. From Stage 86–89 import only frontend/judges.html. From Stage 85H also import frontend/server.js and frontend/build.js from this commit. Stop on unexpected local differences. Run node build.js in frontend and restart only the preview frontend as needed. Confirm one workbook, no version controls, four investigations, source evidence, downloads, policy denial and private workspace protection. No deployment, MFA changes, provider calls or live governance actions.
