# Milestone 3C — Independent verification report

**Verdict: FAIL.** Independent review iteration_4 reported 23 findings against commit `dba1752` (14 high, 9 medium).

## Source consistency
- **Tested source:** `emergent-staging` @ `dba1752a68632e10596046591fc8278a637a761e`.
- **Original source:** `main` @ `c02db03`, untouched.
- **`emergent-dec-15` @ `7f4e203`** (Emergent workspace export, unrelated history):
  - `backend/` is identical to `emergent-staging:emergent/backend/`.
  - `frontend/` is identical except for the missing `yarn.lock` (R-BUG-101).
  - Its `argov-studio` submodule points to `dba1752`.
  - **NEW-01 (HIGH, needs your decision):** it also commits `backups/`: 14 database backups. Three are preview-database backups that contain synthetic users, tester emails, and encrypted MFA secrets and recovery-code hashes. The other eleven are throwaway test-database backups.
- **Authoritative deployment source:** the Emergent workspace (= `emergent-dec-15` content). The application code is the same as `emergent-staging` @ `dba1752`.

## The 44 original findings (iteration_3)
- **Not reproduced:** R-BUG-078. The reviewer withdrew it and confirmed this.
- **Reopened as partially fixed:** R-BUG-009, 037, 049 and 070.
- **Not reported again:** the other 39 (36 fixed + 3 duplicates/resolved). This counts as code-review confirmation only, not executed browser checks.

## New findings (iteration_4)
- **High:**
  - 096, 097, 109: live restore. Lifecycle and permissions roll back, and changes made during the restore are lost.
  - 098, 107, 099: settlement reconciliation. Recorded usage is discarded, there is no operator reconciliation path, and the budget flag ordering is wrong.
  - 100: an invited Owner cannot be removed.
  - 102: recalled chat memory is shared between organisation members. This is original Studio behaviour that conflicts with the new memory rules.
  - 108: browser-supplied tool descriptions in published mode.
  - 061: notes and skills are treated as system instructions.
  - 110: settlement errors after a paid answer.
  - 111: sign-out failure branch.
- **Medium:** 101, 103, 104, 105, 106, 112, 113.

## Executed evidence
- **Regression tests:** 18/18 pass (`evidence/milestone3c_pytest.txt`).
- **Backup and restore:** backup, then restore into an isolated database, then integrity check: PASS. The restore revoked sessions and invalidated approvals (`evidence/m3c_restore*.json`). Live-database integrity: PASS.
- **Published-agent run (real AI):** PASS in 3B. Recorded in the audit as `mode=published`.
- **Layouts:** browser **emulation** only, no physical device. Desktop 1440×830, tablet 820×1180, Android 412×915 (`screens/m3c_*`).
  - Studio and Governance render correctly at all three sizes, with original branding.
  - Refresh and browser back work.
- **Not executed this round:** the reviewer ran review-only (environment NOT_RUN). Still unexecuted: full browser journeys, Super Admin enrollment in the browser, sign-up and password recovery, the invite and join flow, and approvals in the browser.

## Database stability
- **Root cause:**
  - The preview `mongod` runs with a soft open-files limit (RLIMIT_NOFILE) of 1024; MongoDB recommends at least 64000.
  - WiredTiger uses one file per collection and per index, and deferred drops keep files open.
  - Repeated creation of test and restore databases exhausted the limit, causing a WT_PANIC abort at 11:03:21, 11:03:48 and 11:08:38 UTC.
- **Restart and data:** supervisor restarted MongoDB each time and journal recovery completed. Preview data was intact and the integrity check passes. No crash since the limit was raised (uptime more than 23 minutes at check time). Connections: 10 current, 399 available, 0 rejected.
- **Permanent configuration:**
  - The limit was raised to 65536 with `prlimit` for the running process only.
  - The supervisor configuration is read-only and can't be changed by me. After a container restart the limit returns to 1024.
  - Mitigations in code: restore copies into existing collections, and test databases are dropped.
  - Production uses the platform's managed database; its limits must be confirmed at Milestone 4.

## Milestone 4 readiness
**Not ready.** The high findings must be resolved first. The hosting charge has not been confirmed; the platform shows it at publish time.
