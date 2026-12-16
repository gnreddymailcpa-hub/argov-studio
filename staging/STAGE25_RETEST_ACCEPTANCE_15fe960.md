# Stages 22B–25 Hosted Acceptance: candidate `15fe960` (16 Dec 2026)

## Scope and method
- **Source:** `emergent-staging` `15fe960e5ab82b6619dd4aec40bda091188e85e7`, `emergent/` imported (16 files). No push.
- **Preserved:** database, Clerk authentication, `.env`, branding and user data, all unchanged.
- **Test-only dependency:** `mongomock-motor 0.0.36`. `requirements-test.txt` as a whole conflicts with the existing `emergentintegrations`/`litellm` pin, so only this package was installed.
- **Hosted execution against the preview URL:**
  1. **Real Clerk sessions:** for `alice+clerk_test@example.com` (Owner) and `bob+clerk_test@example.com` (Editor, then Viewer), scripted with `staging/acceptance/r25_hosted.py`. Results are in `evidence/r25_hosted_api.json`.
  2. **Real Chromium sign-in through the Clerk form** (password), with Studio screens captured in the hosted iframe.
- **No model calls were made.** The schedule used a text-routing workflow.

## Executed backend suite
`python -m pytest -n0 tests`: **48 passed** (`evidence/s25r_pytest.txt`).

## Acceptance matrix
| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Onboarding: Explore link, welcome screen, single STAGING banner | PASS | Explore link present (1), welcome page has 1 visible banner at 390 px. `r25_welcome_390.jpeg` |
| 2 | Owner: create organisation, invite, save, publish, approval policy | PASS | `r25_hosted_api.json`, checks 1–6 |
| 3 | Editor: joins by code; cannot suspend (403); cannot create a server schedule (403) | PASS | checks 2, 5, 18 |
| 4 | Viewer: cannot save (403), cannot run (403); can read the governance inventory | PASS | checks 22–24 |
| 5 | Publication status after reload (pending) | PASS | `publishStatus` = `pending`; published v1 still live |
| 6 | Publication status after reject and reload | PASS | `publishStatus` = `rejected`; v2 not shown as Published |
| 7 | Concurrent chat saving after a colleague's shared save | PASS | Owner saved, then the Editor's private chat saved with 200 (no 409) and persisted after reload. Owner cannot see it |
| 8 | Activity persistence (per member) | PASS | the Editor's event persists after reload and is not visible to the Owner |
| 9 | Timed schedule (1 minute) runs on the server and can be stopped | PASS | Executed about 60 s after creation (`runId`, trace "Format text", `finished` time recorded). Stop returned 200 |
| 10 | Teams screen | PASS (screen) / BLOCKED (live run) | `r25_teams_1280.jpeg`. A live paid team run was not executed, to stay within the ceiling. Simulated runtime tests pass |
| 11 | Integrations: no credentials, disabled gracefully | PASS | `r25_integrations_1280.jpeg`: "No destinations approved", no errors |
| 12 | Asset Library | PASS (screen) | `r25_library_1280.jpeg`. Revision restore is covered by the tests |
| 13 | Models | PARTIAL | "Manage models" entry visible on Integrations; the model dialog was not opened. Model tests pass |
| 14 | Knowledge | PASS (screen) / BLOCKED (upload) | `r25_knowledge_1280.jpeg`. A hosted document upload was not executed. Knowledge tests pass |
| 15 | Security & Privacy (was a 501 failure) | PASS | `r25_security_1280.jpeg` renders: account, session clearing, encrypted workspace copy, unavailable features named |
| 16 | Governance page (hosted, Editor/Viewer account) | PASS | `r25_bob_governance_1280.jpeg`, `r25_bob_organizations_1280.jpeg` |
| 17 | Administrator MFA journey | BLOCKED | needs admin@argov.ai with an authenticator. Settings were not changed |
| 18 | Preview database limit after restart | BLOCKED | mongod currently has 65,536 (temporary raise). The default after restart is 1,024; confirm with platform support |
| 19 | Phone layout | PASS (welcome) | Studio screens captured at 1280 px only |

**Totals: 15 PASS, 1 PARTIAL, 3 BLOCKED, 0 FAIL.** Rows 10 and 14 are counted as PASS for the screen, and their blocked live parts are noted in the row.

## The seven reported findings
- The executed suite (48 passed) covers R-BUG-115, 118, 127, 128, 153, 157 and 158.
- R-BUG-128 is also confirmed hosted (rows 5–6).
- The accepted residual risks are unchanged:
  - R-BUG-115 charges the reserved maximum after a crash;
  - foreign or legacy lock holders use the offline recovery procedure.

## Credits
Import plus hosted verification is estimated within the 15-credit allowance. Exact usage is shown in your account balance.

No development, publication, purchases or pushes were made.
