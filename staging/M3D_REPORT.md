# Milestone 3D — Final consolidated acceptance report

**Verdict: FAIL.** The browser acceptance journeys passed, but the independent review (iteration_5) still reports unresolved high-severity defects. I fixed 4 of the 24 in the included retest round; 20 remain open, including 10 material high ones (listed below). Under your rules I have stopped here.

## Source
- **Code under test:** workspace `/app`, which is the deployment source. Its backend and frontend are synced to `emergent-staging` (see the commit below). `main` is untouched at `c02db03`.
- **`emergent-dec-15`** (`cf6296d`, cleaned): this is an older workspace export (3C-era code). It must not be deployed or exported from until INC-01 is resolved (R-BUG-123 and 131).

## Executed browser journeys
Run in a real Chromium browser against the preview, with Clerk sessions created by ticket. Evidence: `evidence/m3d_browser_journeys.json`, `evidence/m3d_superadmin_journey.json`.

| Persona | Journey | Result |
|---|---|---|
| Owner (alice) | Create organisation; invite Editor and Viewer; create, save and publish an agent; run the published agent with **real AI** ("The returns window is 30 days.", despite injected browser instructions); find it by partial ID (status Published); suspend without a reason (400); suspend, then a run is blocked with a clear message; resume; AI Costs | PASS |
| Editor (bob) | Join with code; save a private test chat; try to suspend (403) | PASS |
| Viewer (carol) | Join with code; can't see Bob's chat; save refused (403); run refused (403); Studio loads read-only | PASS |
| Privacy | Owner can't see Bob's private chat | PASS |
| Super Admin (temporary synthetic account) | Starts unenrolled; can't open a customer organisation (403); enroll an authenticator (codes computed per RFC 6238) and confirm with 10 recovery codes, which elevates the session; End removes elevation; first recovery-code use 200, reuse 400; wrong codes give 400 ×4, then a 429 lock | PASS |
| Sign-out | Banner link signs out to `/sign-in`; Clerk session ends; the API then returns 401 | PASS |
| Isolation and access | No session gives 401 (curl); Viewer and Editor restrictions enforced | PASS |
| Layouts (**emulation only, no physical device**) | Desktop 1440×830, tablet 820×1180, Android 412×915: builder and Governance render with the original branding; refresh and back work (3C) | PASS |

**Needs manual verification:** a physical Android phone; the real admin@argov.ai mailbox; sign-up and password recovery through the interface (test accounts were created through Clerk's API).

## Regression suite
21/21 pass (`evidence/milestone3d_final_pytest.txt`). These cover all 3B and 3D fixes, including concurrency, money and restore.

## Fixed in the retest round
- **R-BUG-070:** the blocked-publish notice is kept even when another save is queued.
- **R-BUG-128:** agent cards show "Published · new version awaiting approval".
- **R-BUG-129:** AI Costs opens for Super Admins (unported workspace management disabled).
- **R-BUG-124:** chat history saved before the privacy upgrade is kept. In personal workspaces it moves to the owner. In organisations it is kept privately, visible to no member.

## Unresolved material findings (iteration_5)
- **High:**
  - 114: concurrent removal of two Owners can leave none.
  - 115 and 119: crash windows in settlement and in operator reconciliation.
  - 118: the budget rebuild can race with live runs.
  - 097 and 121: requests already in flight during a restore, and unlocking after a failed restore.
  - 120: a live restore doesn't bring back every workspace child collection.
  - 049: overlapping-save edge case.
  - 061: draft, workflow and team runs still put notes inside instructions. Published runs are fixed.
  - 127: a publish approval can expire between commit and consumption.
- **Medium:** 101, 113, 116, 117, 122, 125, 126, 130.
- **Not code defects:** 123 and 131 describe the stale `emergent-dec-15` export.

## Database stability
- **Not permanently fixed:** the open-files soft limit falls back to 1024 whenever `mongod` restarts. I observed this today: a clean restart with intact data and no fatal error, and the limit back at 1024. I raised it again temporarily with `prlimit`.
- **Usage:** about 80 files per restore cycle, released at checkpoint. After a full test run, open files reached 910, close to 1024.
- **Required permanently:** RLIMIT_NOFILE of at least 64000 for `mongod`. This needs Emergent platform support or a managed database.
- **Connections:** stable at 8 current, 0 rejected.
- **Data:** live integrity check passes. 5 back-to-back restore cycles verified.

## Milestone 4 readiness
**Not ready.** The open high findings and the permanent database limit are outstanding, and the hosting charge is unconfirmed (it is shown at publish time).

## Cleanup after testing
The temporary Super Admin was removed from `SUPER_ADMIN_EMAIL`, its synthetic MFA enrollment was deleted, and admin sessions were revoked.
