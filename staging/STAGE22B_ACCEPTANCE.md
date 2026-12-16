# Stage 22B Acceptance Report: candidate 826f5fa (16 Dec 2026)

**Verdict: FAIL (not accepted).** The candidate is imported and builds, and its tests pass. Functional browser acceptance for teams, schedules, administrator controls and integrations was not completed in this round. The independent review (iteration 7) reported 7 HIGH findings. It reviewed code only and executed no test cases.

## Import
- **Source:** `emergent-staging` `826f5fa`, `emergent/` directory, read through the GitHub connector. Nothing was pushed.
- **Newer commits not imported (as instructed):** `b3f9afd`, `6617cc4`, `b56d338`.
- **Preserved:** authentication, database, `.env`, organisations and user data. No local changes existed before the import.
- **Unchanged settings:** `ARGOV_CONNECTORS` is not set (connector catalog disabled). Payments are disabled.

## Results by area
| Area | Result | Evidence |
|---|---|---|
| Build: backend start, frontend production build | PASS | supervisor logs; `yarn build` OK |
| Automated tests: 33 passed, 1 skipped | PASS | `evidence/s22b_pytest.txt` |
| Onboarding: welcome page, single STAGING banner at 390 px | PASS | `evidence/s22b_welcome_390.jpeg`, plus the earlier `s22_welcome_desktop.jpeg` |
| Team execution | NOT VERIFIED in a browser | Server tests pass. The review found that the plan and specialist results were discarded (R-BUG-147); **fixed** |
| Background scheduling | NOT VERIFIED in a browser | Server tests pass. Review findings R-BUG-152, 162 and 163 (medium) are open |
| Governance | PARTIAL | Earlier persona journeys; tests pass |
| Administrator controls: pause/resume schedules | NOT VERIFIED | Needs the admin@argov.ai account with MFA |
| Integrations, with no credentials configured | NOT VERIFIED in a browser | Catalog disabled by configuration |

## Fixed in this round
- **R-BUG-128:** a rejected or pending version showed as Published after reload when chats were remembered.
- **R-BUG-151:** organisation activity and tool logs were lost on reload. This is a regression of my earlier R-BUG-122 change.
- **R-BUG-147:** team runs now return and show the plan and every specialist's result as well as the final review.

## Outstanding
- **HIGH:**
  - R-BUG-153, 157, 158: crash recovery of request slots and leases.
  - R-BUG-118, 115: crash and timing windows in financial records.
  - R-BUG-127: publishing after a restart does not re-check the approval's expiry.
- **MEDIUM:**
  - Teams: R-BUG-148, 154, 164.
  - Viewer workflows: R-BUG-149.
  - Schedules: R-BUG-152, 162, 163.
  - Connector audit and MCP structured results: R-BUG-159, 161.
  - Suspended agent in interactive workflows: R-BUG-160.
  - Indexes: R-BUG-143, 155.
  - This report: R-BUG-156.
- **LOW:** R-BUG-165, branded organisations hide the Explore link.
- **Not a defect:** R-BUG-150. `/welcome#manage` is the administrator queue by design; users submit requests at `/support`.

## Preview infrastructure
- The preview mongod crashed again during the test suite because it is limited to 1,024 open files. The suite needs about 1,090.
- I raised the limit to 65,536 with `prlimit`. This is temporary and resets when mongod restarts. It is a preview-only limitation.

## To complete acceptance
- **Credits:** none required so far.
- **Browser acceptance** of teams, schedules, integrations and administrator controls, with real AI kept to a few calls, is estimated at **15–20 credits**. It needs your approval.
- **Administrator controls** need the admin@argov.ai account (you sign in and pass MFA).
