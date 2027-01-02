# TrialLens Stage 91A · One preview landing page

This stage changes frontend routing only. With TL_JUDGES_PREVIEW=on in the preview frontend build and Node process, /, /welcome and /judges serve the same Stage 91 judges.html. The old welcome switch has no effect on those routes in this mode. Only https://app.emergent.sh may frame the judges page under the Node server policy. Keep the preview on the Node frontend. A static build alone cannot enforce frame-ancestors. Verify hosting-layer restrictions in the actual Emergent embed.

The original CPVIA extract and application files remain unchanged. /login and /workspace are direct staff entry points. /demo keeps its existing redirect to /workspace. Switching the preview flag off or leaving it unset retains the previous routing. Do not set this flag on a live site.

## Verify before preview import

Check sha256sum -c STAGE91A.sha256 at the repository root. Run python tests/preview91a.py for both modes. Run the historical tests with TL_JUDGES_PREVIEW unset in an isolated checkout using python tests/judges86.py, python tests/welcome.py and python tests/landing.py. The extract can be checked with python tests/cpvia89_verify.py /path/to/adam_test_cpvia.xlsx.

## Preview handoff

Confirm the Stage 91 baseline and back up frontend/build.js, frontend/server.js, generated build output and the previous preview flag state. Import the two JS files only. Set TL_JUDGES_PREVIEW=on for the preview frontend process and its build. Run node build.js from frontend with the same setting. Restart the preview frontend only. Check the embedded preview, new tab, private window and existing staff entry points. No source changes are needed to judges.html, login, protected application pages or backend.

For rollback, restore the previous preview flag state, the two backed-up JS files and previous generated output, then restart only that frontend.
