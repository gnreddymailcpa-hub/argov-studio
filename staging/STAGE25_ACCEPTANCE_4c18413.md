# Consolidated Staging Acceptance: Stages 22B–25, candidate `4c18413` (16 Dec 2026)

**Overall: FAIL / BLOCKED.**
- The candidate is imported and the executed backend tests pass.
- Hosted browser acceptance was not executed. The independent run (iteration 8) again produced only code-review findings and no executed browser cases or screenshots.
- I stopped there to stay within the 25-credit ceiling.

## Import
- **Source:** `emergent-staging` `4c184138b93cedb2bd6fbe23377309057e39af5e`, `emergent/` only, read through the GitHub connector. No push.
- **Files:** 42 updated. After import, the workspace matches the candidate exactly.
- **Preserved:** database, authentication, `.env` and user data, all unchanged.
- **My earlier local fixes:**
  - R-BUG-128: the `chatRevision` exclusion is included in the candidate.
  - R-BUG-147 and R-BUG-151: superseded by Codex.
- **Dependencies installed:** `pypdf 6.21.4`, `python-docx 1.2.0`, `openpyxl 3.1.5`.
  - A full `pip install -r requirements.txt` reports an existing conflict between `emergentintegrations` and `litellm`.
  - This conflict is unrelated to the candidate. The running packages are unaffected.
- **Startup:** the backend starts and `/api/healthz` returns OK.

## Executed tests: `evidence/s25_pytest.txt`
- **Main suite:** 39 passed, 1 skipped.
  - The skip is `test_release_controls`, which needs `mongomock-motor`.
- **`test_document_formats`:** 1 passed, run separately with its own `MONGO_URL` and `DB_NAME`.
  - Collected together with the main suite, it errors with `KeyError` on `MONGO_URL`/`DB_NAME`. That is a test-isolation issue in the candidate.

## The seven findings: executed evidence
| Finding | Executed test (candidate `4c18413`) | Result | Iteration 8 review |
|---|---|---|---|
| R-BUG-128 publication status after reload | `test_closure_publish_approval` (pending status for the requester). Line-level fix present | PASS (server). Hosted reload: **BLOCKED** | not re-raised |
| R-BUG-127 startup publishes an expired intent | `test_closure_publish_approval`: crash-left intent with an expired grant, then startup, then not published | PASS | not re-raised |
| R-BUG-118 correction above the reserved amount | `test_m3_financial_integrity` / `test_closure_usage_journal`: an adjustment above the reserved cost returns `None` (refused) | PASS | not re-raised |
| R-BUG-115 token counts lost after a crash | `test_closure_usage_journal`: the call stays at the reserved maximum, never zero | PASS (documented residual) | **re-raised HIGH**: an inherent crash window that Codex accepted as a residual risk |
| R-BUG-153 request slots after a crash | `test_dead_worker_recovery`, `test_offline_recovery_and_boot_preferences` | PASS (local dead process) | **re-raised HIGH**: legacy or foreign holders need the offline procedure by design |
| R-BUG-157 budget lease | same tests | PASS (local) | **re-raised HIGH**: same reason |
| R-BUG-158 workspace lease | same tests | PASS (local) | **re-raised HIGH**: same reason |

**New HIGH: R-BUG-169.** A live restore copies current `assets` records instead of the backed-up Library and Knowledge revisions. Not verified by an executed test.

## Acceptance criteria
| # | Criterion | Result | Evidence or reason |
|---|---|---|---|
| C1 | Sign-in and roles (Owner, Editor, Viewer) on candidate 4c18413 | BLOCKED | Hosted run not executed. Earlier milestones passed on older builds |
| C2 | Publication status after reload | BLOCKED (hosted); PASS (server test) | see above |
| C3 | Activity and log persistence | BLOCKED | Hosted run not executed. R-BUG-122 is reopened in review: activity again forces versioned saves |
| C4 | Timed background execution | BLOCKED | `test_server_schedules` passes (simulated). Elapsed hosted run not observed |
| C5 | Team screen and live run | BLOCKED | `test_saved_team_runtime` passes with simulated AI |
| C6 | Integrations, Library, Models, Knowledge screens | BLOCKED | Tests for library, models, MCP/REST and knowledge pass. Screens not captured |
| C7 | Administrator MFA | BLOCKED | Requires admin@argov.ai; settings were not to be changed |
| C8 | Onboarding and single STAGING banner | PASS (earlier build 826f5fa) | `evidence/s22b_welcome_390.jpeg`. Not re-captured on 4c18413 |
| C9 | Responsive layout | BLOCKED | not captured |
| C10 | Database file limit after restart | FAIL (preview) | mongod is limited to 1,024 open files and the suite needs about 1,100. The temporary raise via `prlimit` to 65,536 resets on restart |
| C11 | Security & Privacy screen | FAIL | R-BUG-176: the initial security read returns 501 and the screen does not render |

## Other open review findings (iteration 8)
**Medium:**
- R-BUG-122: activity forces versioned saves, so chats can stop autosaving.
- R-BUG-147: team results lost after reload.
- R-BUG-148 and R-BUG-164: team error attribution and the reviewer not receiving the plan.
- R-BUG-168: a schedule can complete during a pause.
- R-BUG-170: DOCX headers, footers and tables are missing or reordered.
- R-BUG-171: duplicate imports on double-click.
- R-BUG-172: a knowledge search with no matches is not flagged.
- R-BUG-173: missing index.
- R-BUG-174: Viewers are redirected away from Knowledge and Library.
- R-BUG-175: a model-route recheck consumes quota or an approval.
- R-BUG-166, R-BUG-167, R-BUG-177: reporting gaps, addressed by this report.

## Expenditure
- **Import and dependency install:** small.
- **One independent verification run:** the largest share.
- I estimate the combined total at about 15–20 of the 25-credit ceiling. Exact figures are only available in your account balance.
- **Stopped:** a second hosted browser run would likely exceed the ceiling.

## To complete acceptance
- A hosted browser run with real sign-in, about 10–15 credits. It needs a new allowance.
- The administrator journey with admin@argov.ai, which you perform.
- A decision on accepting the residual risks for R-BUG-115 and R-BUG-153/157/158 (foreign holders need the offline procedure).
- Codex corrections for R-BUG-169, R-BUG-176 and R-BUG-122.
