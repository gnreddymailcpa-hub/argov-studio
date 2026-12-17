# Stages 42–43 Acceptance: commit `f2394af` (17 Dec 2026, UTC 15:40–16:05)

## Import
- **Source:** `emergent-staging` `f2394afdf8c10977e0f7df372ec250770c1a19fa`, which includes Stage 43 `1b470a1`. `emergent/` imported (17 files).
- **Preserved:** agents, data, Clerk, settings and branding.
- **Dependency:** `psycopg[binary]==3.2.13` installed (it is already pinned in the imported `requirements.txt`). Preview restarted.
- **Disabled:** publishing (app), payments, external actions and paid model calls. **0 AI usage** throughout.
- **PostgreSQL connector:** not configured. No `ARGOV_CONNECTIONS` PostgreSQL profile and no `ARGOV_KEY_*` secret, as the handoff requires when no approved PostgreSQL test environment exists.
- **Test markers:** comment-only `# noqa: F811` markers added to `test_stage43.py`. Six files now differ from the manifest only by these markers: `test_stage37`, `39`, `40`, `41`, `42` and `43`.

## Matrix
| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | `check.py --root /app` against 192 files: only the six marker files differ, none missing | PASS (documented) | `s43_pilot_check.txt` |
| 2 | Full backend regression suite: **84 passed** | PASS | `s43_pytest.txt` |
| 3 | `postgres43.py` PostgreSQL drill (temporary cluster on a Unix socket, TCP off), run as the unprivileged user `pgdrill` from an unmodified `git archive f2394af`: parity 11 of 20 (55 %), 13 events, 9 without events, Pilot 6/10, Reference 5/10. "PostgreSQL parity and rejection cases passed" | PASS (**PostgreSQL 15**) | `s43_postgres_drill.txt` |
| 4 | `postgres43.cjs` browser harness (Chromium headless shell, in-process API): "PostgreSQL published chat, saved workflow and revocation after reload PASS" | PASS (PG 15) | `s43_postgres_browser.txt` |
| 5 | `dataset42.cjs` Stage 42 browser harness: duplicate, agent choice, auto-open, cancel, v2, v1 pin, CSV and HTML downloads, no matches, separate dataset, published chat, ambiguous and draft-only links | PASS | `s43_dataset42_browser.txt` |
| 6 | Hosted: the Connection library shows no PostgreSQL profile (`{"connections": []}`) | PASS | `s43_hosted_excel.json` |
| 7 | Hosted (Excel source, real Clerk, "Stage 42 Chat"): Owner saves routes ending in **Adverse events by arm**; a manual run returns 11 of 20, 13 rows, Pilot 6/10, Reference 5/10 | PASS | same |
| 8 | Hosted Owner-review route: Editor's run is held; self-approval 403; a different Owner approves; the rerun succeeds once; a replay is refused | PASS | same |
| 9 | Hosted: Viewer cannot run the route; an incidence route cannot be scheduled ("Use only text and branch steps for background schedules.") | PASS | same |
| 10 | Hosted Stage 42 regression: published Excel chat still gives 11 of 20; an unapproved question is refused (400) with no model fallback | PASS | same |
| 11 | Hosted PostgreSQL steps 1–5 of STAGE43_ACCEPTANCE: grant, health, Dataset Library, published chat, workflow, revocation, wrong CA or hostname refusal, remote TLS | **BLOCKED** | no approved PostgreSQL test environment, CA or secret |
| 12 | Physical device | NOT RUN | — |

**Totals:** 10 PASS, 1 BLOCKED (hosted PostgreSQL), 1 NOT RUN. No calculation, permission or privacy failure.

## Deviations and environment notes
1. **PostgreSQL version:** the handoff names PostgreSQL 16 binaries, but only **PostgreSQL 15** (Debian 15+248) was available. It was installed locally with apt for the disposable drill; the service is stopped and no database is left running.
2. **Drill setup:**
   - The drill needs an unprivileged account, so the local user `pgdrill` was created.
   - `/root` was set to `711` during the drill so that `pgdrill` could reach the backend virtual environment, then restored to `700`.
   - The drill used `playwright@1.55.0` installed in `/opt/s43drill` only (`--no-save`), which is outside the project.
3. **Existing data:** no existing customer agent was modified. The route checks used the synthetic "Published analyst" in the test organisation "Stage 42 Chat". Its draft now holds two synthetic routes, and the temporary Viewer was removed afterwards.
4. **Earlier findings:** the message box showing "undefined" after reload (from the 8f670eb run) was not retested; `fd7a463` is said to address it.

## To unblock hosted PostgreSQL
These require your approval and an administrator.
- An isolated synthetic PostgreSQL with `verify-full` TLS, an approved CA and a hostname that matches its certificate.
- The two `argov43` views and a restricted login.
- A `postgres` profile appended to `ARGOV_CONNECTIONS`, scoped to a test organisation.
- `ARGOV_KEY_<ID>` supplied through the secure secret card.

After that, the hosted steps 1–5 can be run. Estimated at about 2–3 credits for the checks; any database hosting cost is separate.
