# TrialLens Stage 92

In the judges workspace choose the unchanged original adam_test_cpvia.xlsx or the aliased extract from Download CPVIA extract. Use included CPVIA file selects the same extract. File verification runs locally. Choose an investigation, optionally enable Step through checks, then Run investigation. Next check advances once. Run remaining checks finishes the plan. Stop discards the run. Check times measure local work. Elapsed time includes pauses. The historical ARGOV evaluation is separate. No live model or governance requests occur.

## Verification

Check sha256sum -c STAGE92.sha256 in a clean checkout. With TL_JUDGES_PREVIEW unset run the following using the original workbook outside the repository.

    python tests/cpvia89_verify.py /path/to/adam_test_cpvia.xlsx
    python tests/judges86.py /path/to/adam_test_cpvia.xlsx
    python tests/preview91a.py

## Preview import

Require Stage 91A routing and the unchanged build.js and server.js in the manifest. For this revised How it works section, verify the prior judges.html SHA-256 is either the first Stage 92 version 09b221614b02948aa35f3674f0483e71fbe3b379fe649e201487a730e4e7c63e or Stage 91A b26c40e80139ebe3f4e18aebcd84756e59043e78b0a6c7ff7448ec71a08306d5. Back up that file privately, replace only frontend/judges.html and rebuild the preview frontend. Keep TL_JUDGES_PREVIEW=on only in preview. Check embedded and standalone entry, protected routes and local-only operation. Restore the backup and rebuild the preview frontend if needed. No deployment.
