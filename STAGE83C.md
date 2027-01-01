# Stage 83C TrialLens preview

Apply only backend/review83.py, backend/stage82_remote.py, frontend/workspace.html and frontend/study-tools.html over 83A b075e03 after rollback snapshots. Pair with the Stage 83C Studio branch only after separate configuration approval. Leave sign-in and MFA untouched. No activation, deployment or live calls.

Only a verified Studio draft gets a 15-minute encrypted review ticket. The assigned analyst explicitly submits to the existing TrialLens reports queue. The Studio correlation ID identifies one report. Independent decisions and evidence remain in TrialLens under existing retention, authorisation and export rules. No Studio database mirror. Local analysis cannot issue a ticket.

Run sha256sum -c STAGE83C.sha256. Use disposable fixtures only. From root run node frontend/build.js, python tests/stage83c_review.py (mongomock_motor), python tests/check_review_link.py with and without --query, python tests/workspace83a.py ORIGINAL REVISED NEWSTUDY and python tests/ui83.py STUDIO_ROOT . ORIGINAL REVISED NEWSTUDY. The browser integration simulates policy and provider receipts. No hosted attestation.
