# Stage 59 acceptance results · e4e066e + Stage59.patch (local manifest stage59-local-sha256:735240a8…)

The patch was not applied before (`git apply --reverse --check` failed). I applied it once to `/app` only, then confirmed with a reverse check. No commit and no push. The preview database, settings and sign-in were preserved.

Usage journal: 24 before and **24 after**. In the browser, AI endpoints were blocked and any `/api/workflows/run` containing `reviewTeam` was aborted; 0 requests were blocked (none attempted). All paid dialogs were dismissed. No unauthorized AI request occurred.

| # | Check | Session | Result | Evidence |
|---|---|---|---|---|
| 1 | 219/219 files match the patched local manifest; lint passes. Not a Git commit (per runbook) | local | PARTIAL (local manifest, not yet pinned upstream) | s59_pilot_check.txt |
| 2 | validate59.py, isolated: disposable MongoDB, localhost-only sockets, FakeChat, fake key, 0 external provider calls, 22 simulated calls. All listed scenarios pass | isolated simulated | PASS (exit 0) | s59_validate59.txt, s59_validate_shots/ |
| 3 | Handoff entry appears only on the approved pending run, not on incidence runs. "Choose a team first." The confirmation names the team and the paid calls; dismissed; run stays pending_approval | real, Editor 390/768 | PASS | s59_handoff_390.jpg, s59_handoff_768.jpg, s59_release_api.json |
| 4 | Server refusals before inference: no confirmAI 400; extra fields 400; Viewer 403; non-requester Owner 409; unknown team 400; stale workspace 409; unapproved run refused | real API | PASS | s59_hosted_api.json |
| 5 | Confirmed hosted handoff | – | BLOCKED: would call AI on the shared preview; covered only by #2 | – |
| 6 | Independent approval and release (SEEDED, linked by workflowRunId): requester sees ticket only; Owner approves in browser; requester receives exact text; rejection withheld; Viewer 403 | real browser + API | PASS (seeded) | s59_owner_inbox_1440.jpg, s59_release_api.json |
| 7 | Replay: completed route cannot be handed to a team (409); second normal resume refused | real API | PASS | s59_hosted_api.json |
| 8 | Dataset privacy: incidence handoff refused before inference; the original approval still gives 11 of 20 locally; no team entry for incidence runs | real API + browser | PASS | s59_hosted_api.json |
| 9 | Layouts at 390, 768 and 1440, no sideways scrolling | real | PASS | screenshots |
| 10 | Requester release shown in the browser | real | NOT RUN (sign-in ticket reuse); verified via API | s59_release_api.json |
| 11 | Security headers (investigation only) | curl | FAIL (finding H59-01) | s59_headers.txt |

## H59-01 headers (no infrastructure changed)
- **Preview HTML:** CSP, nosniff, no-referrer and Permissions-Policy are present, but no HSTS.
- **Production HTML** (`https://argov-staging.emergent.host/`, `/reviews`): **no CSP, nosniff, Referrer-Policy, Permissions-Policy or HSTS.**
- **API (both environments):** nosniff and no-referrer only.

Cause:
- The HTML headers come from the CRA dev server (`frontend/craco.config.js` line 30), which production's static build does not use.
- The API headers come from `backend/server.py` (lines 75–76).
- HSTS exists only in `staging/launch/Caddyfile` line 4 (self-hosting).

Remediation needs the platform edge or static host to add the headers, or the backend to serve the built frontend with the same middleware. This needs Emergent Support.

Hosted org: `1dec8ff7-386d-4d1f-a84f-d21b300c7539`.

## Addendum: row 10 rerun (2026-12-24)
Row 10 (requester release in the browser): **PASS**. Original row entry above left unchanged as historical record.
- Fresh single-use sign-in token for requester bob (Editor); Review inbox at 1440 px.
- Before and after a full page reload: review 218c9533 shows `approved` with the exact text "SEEDED S59 answer A: escalate within one hour."; review 6b6bb2f6 shows `rejected` with no answer text.
- No AI requests attempted (AI routes blocked, none hit), no dialogs, usage journal still 24.
- Evidence: evidence/s59_r10_requester.json, evidence/s59_r10_requester_before_refresh_1440.jpg, evidence/s59_r10_requester_after_refresh_1440.jpg
