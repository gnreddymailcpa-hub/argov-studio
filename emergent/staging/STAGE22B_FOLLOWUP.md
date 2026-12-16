# Stage 22B follow-up • Acceptance still open

This candidate builds on Stage 25 b56d338. It is separate from the Emergent preview of 826f5fa. Preserve the preview's unpublished changes and compare them before importing this candidate. Do not import workspace Git history, secrets or backup data.

## Local evidence

The combined MongoDB and format suite passed 38 tests with synthetic identities. test_dead_worker_recovery terminates a disposable child and checks that local orphans clear while live and foreign locks remain. test_server_schedules changes the enable decision between claim and dispatch and verifies resumption. test_saved_team_runtime checks plan and specialist output with simulated AI. The model policy revision is now part of the approval policy fingerprint so the publication input hash remains comparable on reload. Organization activity and tool log changes now use version-checked workspace saves. Concurrent edits can still require reload.

Using the disposable harness from STAGE23_LIBRARY.md, tests/runtime_browser.cjs checked a team preview and integration settings at phone width, then created, reloaded and stopped a server schedule at desktop width. The document browser journey also passed. These checks do not cover live providers, hosted sign-in, elapsed scheduled execution or real administrator MFA. During startup /api/security and /api/legal?preference returned 501. Check their intended scope before acceptance.

## Recovery boundary

Automatic recovery at startup is limited to tagged dead processes on the same Linux boot and PID namespace with the same effective user. No time-based lock stealing. Old, foreign or unverifiable holders need offline operator investigation. Never clear locks based on age alone. An applying restore remains locked for rollback. A job interrupted after dispatch still requires explicit restart.

## Outstanding

Obtain the complete Emergent STAGE22B_ACCEPTANCE.md, map each of its seven high findings against the exact candidate, run hosted role journeys, verify activity and publication persistence after reload, verify database limits after restart and retain sanitized evidence. Do not publish until release acceptance.
