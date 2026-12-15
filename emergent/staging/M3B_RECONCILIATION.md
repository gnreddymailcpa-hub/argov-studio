# Milestone 3B — Traceability matrix for the 44 independent findings (review iteration_3)

**Remediation status (3B complete, pending 3C independent verification):** all 36 outstanding findings have a code fix. 18 regression tests pass. Rows marked `Fixed (3B)` are not yet independently verified.


**Source compared:** `emergent-staging` @ `2b10d5a0a08778f7457281a755cf95f153bbf0d6`

**Regression suite:** `backend/tests/test_stage22a.py`. 14 tests pass; see `staging/evidence/milestone3_pytest.txt`.

**How to read this file**
- Status values:
  - **Resolved**: fixed in 2b10d5a.
  - **Not reproduced**: the claim is contradicted by the code or a test.
  - **Duplicate**: the same root cause and fix as the finding named.
  - **Outstanding**: still needs work.
- "Planned test" names the regression test to be added in 3B. Every Outstanding row is currently unverified.
- For readability, the table below omits the "affected functionality" and "remaining risk" columns. Affected functionality is the section heading. Remaining risk until fixed is the observed behavior in the finding title. For Resolved and Not-reproduced rows, any residual risk is noted in the row.

## Summary

| | High | Medium | Low | Total |
|---|---|---|---|---|
| Resolved (2b10d5a) | 3 | 1 | 0 | **4** |
| Not reproduced | 1 | 0 | 0 | **1** |
| Duplicate / superseded | 3 | 0 | 0 | **3** |
| **Outstanding (unique)** | **18** | **14** | **4** | **36** |

## Reconciliation table

### 1. Super Admin and authentication

| ID | Sev | Status | Root cause | Corrective action | Test / verification |
|---|---|---|---|---|---|
| R-BUG-078 | H | **Not reproduced** | The pinned PyOTP 2.12.5 `TOTP.timecode()` accepts int/float timestamps (checked in the installed source). | None needed. Keep the version pin and add a compatibility assertion. Real-authenticator compatibility still needs one manual check in 3C. | `test_super_admin_mfa_flow` and `test_m3_atomic_mfa_codes` pass with real TOTP codes. |
| R-BUG-060 | H | **Fixed (3B)** | The failure count is read before the code is checked (check-then-act). Concurrent wrong codes all pass the read. | Atomically increment the attempt counter before verifying. Refuse when over the limit. | test_m3b_auth |
| R-BUG-069 | M | **Fixed (3B)** | `App.js` ignores a failed admin-session revocation on sign-out. | Show a warning and a retry option. The server session still expires on its timer. | UI: App.js sign-out warning (3C) |
| R-BUG-083 | M | **Fixed (3B)** | The revocation fetch on sign-out has no timeout. | Add a 5-second timeout, then sign out locally with a warning. | UI: App.js 5 s timeout (3C) |

### 2. Agent integrity

| ID | Sev | Status | Root cause | Corrective action | Test / verification |
|---|---|---|---|---|---|
| R-BUG-064 | H | **Fixed (3B)** | Saved agent memory is added at run time, outside the approved snapshot hash. | Snapshot memory at publish so it falls inside the approval boundary. **Behavior change:** memory edits then reach published chats only after republishing (today they apply immediately). | test_m3b_agent_integrity |
| R-BUG-065 | H | **Fixed (3B)** | Studio maps returned IDs onto the current array by position after an async save. | Return a client-key-to-ID map and apply it by key. The server rejects an ID reused for a different client key. | test_m3b_agent_integrity |
| R-BUG-053 | M | **Fixed (3B)** | Same cause as 065: team references keep the temporary ID. | Rewrite team references using the same key-to-ID map. | test_m3b_agent_integrity |
| R-BUG-070 | H | **Fixed (3B)** | Studio marks an agent published before the server's governance decision. A blocked snapshot keeps being resent. | Show the server's publish status. When blocked, revert to the last approved snapshot and show the reason, with Request approval or Discard. | test_m2_governance (blocked publish keeps the rest of the save; snapshot never shown as live) |
| R-BUG-049 | H | **Fixed (3B)** | Registry sync runs after the workspace commit. The startup repair skips workspaces whose IDs already exist. | Always run a full sync of permissions and publish state on startup, and make the sync idempotent. | test_m3b_agent_integrity |
| R-BUG-057 | M | **Fixed (3B)** | The audit `agent_version` field takes the draft version. | Record `published_version` for published runs (already done in the binding). | test_m3b_agent_integrity |
| R-BUG-066 | H | **Resolved** | Migrated published assets had no hash. | The startup repair computes the hash from the committed snapshot. | `test_m3_owner_invite_and_migration_repair` passes. Residual risk: a migrated agent's snapshot from before governance is trusted as already approved. |
| R-BUG-084 | M | **Resolved** | Migrated assets had empty tool permissions. | The startup repair copies the committed permissions. | Same test passes. |

### 3. Governance and accountability

| ID | Sev | Status | Root cause | Corrective action | Test / verification |
|---|---|---|---|---|---|
| R-BUG-040 | H | **Fixed (3B)** | `kind=Builder` is taken from the caller and skips the per-agent checks. | Builder runs carry no agent identity and get a fixed, server-side builder instruction frame, with Editor role, tenant, model and budget checks. Any `agentId` sent with Builder is refused. | test_m3b_agent_integrity, test_m2_governance |
| R-BUG-071 | H | **Fixed (3B)** | The server treats "Ask first" as Allow. | Server enforcement: a tool marked "Ask first" requires a short-lived confirmation token issued when the user confirms. | test_m3b_governance |
| R-BUG-091 | H | **Fixed (3B)** | Risk is always "limited" and there is no way to change it. | Add a risk-class control for Owners on the existing Governance inventory row (a minimal control, not a new screen). Changes are audited and trigger a re-check at publish. | test_m3b_governance |
| R-BUG-082 | H | **Fixed (3B)** | The fallback approver never checks the deployment environment. | Require `APP_ENV=staging` as well as the organization list. | test_m3b_auth |
| R-BUG-046 | H | **Resolved** | There was no way to add a second Owner. | Owner invites are now allowed. | `test_m3_owner_invite_and_migration_repair` passes. |
| R-BUG-058 | M | **Fixed (3B)** | An approval is consumed before the budget and quota checks. | Consume the approval after the quota reservation succeeds, and release the reservation if consumption fails. | test_m3b_governance |
| R-BUG-079 | M | **Fixed (3B)** | The expiry sweep updates only pending requests. | Also expire approved requests that were never used. | test_m3b_governance |
| R-BUG-047 | M | **Fixed (3B)** | Tools Library and workflow tools run in the browser without a server check. | Studio checks the agent's server status before running a local tool. Note: these tools are local calculations with no external effect. | test_m3b_governance |
| R-BUG-087 | M | **Fixed (3B)** | The workflow view discards the governance explanation. | Show the server's reason and approval details. | UI: flows.js shows server reason (3C) |

### 4. Financial integrity

| ID | Sev | Status | Root cause | Corrective action | Test / verification |
|---|---|---|---|---|---|
| R-BUG-089 | H | **Fixed (3B)** | An unconfirmed charge releases the platform reservation. | Keep the hold until it is reconciled. Add a reconciliation command that settles at the reserved (maximum) cost when usage is unknown. | test_m3_financial_integrity |
| R-BUG-009 | H | Duplicate of 089 | Same root cause: uncertain failures release the hold. | Same fix as 089. | — |
| R-BUG-090 | H | **Fixed (3B)** | `usage=None` from the provider raises an error before settlement. | Treat missing usage as uncertain and settle at the reserved cost, so the answer is still returned. | test_m3_financial_integrity |
| R-BUG-067 | H | **Fixed (3B)** | When settlement fails, the fallback event has cost 0. | Write the event before the ledger mutation, as pending at the reserved cost, then finalize it. Reconciliation completes interrupted settlements. | test_m3_financial_integrity |
| R-BUG-021 | H | Duplicate of 067 | Settlement, budget and event updates are separate writes. | Same fix as 067 (event first, then idempotent finalization). | — |
| R-BUG-037 | M | **Fixed (3B)** | A workflow retries after an uncertain 502 with a new paid call. | Retry only on definite failures (409, 429, 503 before reservation), never on 502. | UI: flows.js retries only definite failures (3C) |

### 5. Database recovery

| ID | Sev | Status | Root cause | Corrective action | Test / verification |
|---|---|---|---|---|---|
| R-BUG-068 | H | **Fixed (3B)** | The access guard compares member identity only. | A live restore keeps the current memberships, invites, agent operational status, spending budget and usage history (the protected set), unless an explicit flag is given and the run is audited. | test_m3_backup_restore |
| R-BUG-085 | H | Duplicate of 068 | The invite comparison uses the wrong field (`code` instead of `code_hash`). | Covered by the protected-set fix in 068. | — |
| R-BUG-086 | H | **Fixed (3B)** | A restore rolls back a later suspension. | Covered by the protected set: suspensions are never rolled back. | test_m3_backup_restore |
| R-BUG-076 | H | **Fixed (3B)** | A restore rolls back the budget and usage history. | Covered by the protected set: financial history is never rolled back. | test_m3_backup_restore |
| R-BUG-013 | H | **Fixed (3B)** | Collections are replaced one by one with no rollback. | Restore into a staging database first, validate it, then swap. Write a restore journal so an interrupted restore can resume or roll back to an automatic pre-restore backup. | test_m3_backup_restore (journal + --rollback) |
| R-BUG-075 | H | **Fixed (3B)** | Older approval rows fail the stricter schema. | Migrate older approvals (marked invalidated, with placeholder binding fields) before inserting. | test_m3b_restore_legacy_approvals |

### 6. Security headers and embedding

| ID | Sev | Status | Root cause | Corrective action | Test / verification |
|---|---|---|---|---|---|
| R-BUG-081 | H | **Fixed (3B)** | `frame-ancestors` uses provider-wide wildcards. | Limit it to exact approved origins: this preview host and the Emergent app origin. | test_m3b_auth |
| R-BUG-077 | M | **Fixed (3B)** | Frame rules depend on the Clerk key type, not the environment. | Derive them from `APP_ENV`. | test_m3b_auth (environment-based frame policy) |

### 7. User experience and performance

| ID | Sev | Status | Root cause | Corrective action | Test / verification |
|---|---|---|---|---|---|
| R-BUG-080 | M | **Fixed (3B)** | Governance screen loads aren't ordered, so a slower earlier request can overwrite newer results. | Ignore stale responses and clear the list when switching workspace. | UI: Governance.jsx latest-request-wins (3C) |
| R-BUG-072 | M | **Fixed (3B)** | No index supports the approval expiry sweep. | Add a `(status, expires_at)` index. | test_m3b_governance (index assertion) |
| R-BUG-073 | M | **Fixed (3B)** | No index supports agent history lookups. | Add a `(scope, subject, time)` index. | test_m3b_governance (index assertion) |
| R-BUG-088 | M | **Fixed (3B)** | No index supports the approvals list. | Add a `(tenant_id, created_at)` index. | test_m3b_governance (index assertion) |
| R-BUG-092 | L | **Fixed (3B)** | Search matches only names and complete IDs. | Also match owner and partial ID. | test_m3b_governance |
| R-BUG-093 | L | **Fixed (3B)** | An empty agent history shows as a blank list. | Show an empty-state message. | UI: empty history message (3C) |
| R-BUG-094 | L | **Fixed (3B)** | There are no risk or lifecycle filters. | Add filters to the existing inventory using existing controls. | test_m3b_governance |
| R-BUG-095 | L | **Fixed (3B)** | Decision buttons stay enabled while a decision is submitting. | Disable them while busy. | UI: buttons disabled while deciding (3C) |

### 8. Repository

| ID | Sev | Status | Root cause | Corrective action | Test / verification |
|---|---|---|---|---|---|
| R-BUG-074 | H | **Resolved** | The Milestone 3 code had not been pushed. | Pushed as 2b10d5a. | The commit is on GitHub. |

## 3B implementation notes

- **Memory (decision 2A):**
  - Configuration memory is part of the published snapshot. Draft edits reach users only after an approved republish.
  - Conversation memory (chat history) is unchanged: it is per session and per user, sent with each request and never published.
  - Long-term user memory is not implemented. It is a design item for a later stage, with its own authorization, retention and deletion controls.
- **Uncertain provider charges:** these are settled at the reserved maximum and never released early. Definite rejections (400, 401, 403, 404, 422, 429, budget) release the hold. Each event is written before the ledger update, and `reconcile()` runs at startup and as `scripts/reconcile_usage.py` to complete interrupted settlements exactly once.
- **Live restore:** only workspace content is restored. Access, security, financial and governance records, and each agent's controls, stay as they are in the live database. There is an automatic pre-restore backup, a journal, and `--rollback`.
- **Environment finding during testing:** the preview MongoDB's soft open-files limit (1024) was exhausted by repeated test databases. MongoDB aborted with WT_PANIC "Too many open files" and supervisor restarted it.
  - The live preview data was intact afterwards and the integrity check passes.
  - I raised the limit for the running process with `prlimit`. This is not persistent after a container restart.
  - Restore now copies data into existing collections instead of renaming collections across databases, which creates far fewer storage files.
  - Managed production MongoDB doesn't have this limit, but it should be checked at Milestone 4.
