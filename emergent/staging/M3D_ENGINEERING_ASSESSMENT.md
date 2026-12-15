# Milestone 3D: Engineering and Source Control Assessment (15 Dec 2026)

No implementation work was done for this assessment. No credits were spent on remediation.

## 1. Source synchronization status

**Clean commit prepared: `98c9227`, followed by a documentation commit for this assessment.** It is an ordinary commit on top of `emergent-staging` `0dde8cf` and was made in the fresh `argov-studio` checkout.

- **What was copied:** reviewed source only (`emergent/backend`, `emergent/frontend`, studio UI), the frontend `yarn.lock`, the closure reports, sanitized evidence, and the full iteration 6 review.
- **No workspace history was copied.** `git log --all` in that checkout contains 0 backup paths.
- **Excluded:**
  - `.env` files
  - backups
  - dumps
  - keys
  - runtime files
  - Clerk/tester state (e.g. `e2e_state.json`)
- **Tree scan:** no `backups/`, `*.json.gz`, `.env`, `*.pem`, `*.bson` or `*.dump` files.
- **Ignore rules:** the root `.gitignore` and `emergent/.gitignore` now also exclude `data/`, `secrets/`, `*.bson`, `*.dump`, `*.archive`, `*.sql.gz` and `*.p12`. This closes the repository side of R-BUG-130.
- **Untouched:** `main`, and the history of `emergent-dec-15`. No force push was used.
- **Not yet pushed.** This environment holds no GitHub credential: `git ls-remote` asks for a username, and the earlier session token is no longer present. Two ways to finish:
  1. **Recommended:** provide a fine-grained GitHub token, scoped to this repository with *Contents: write*, through the secure key card. I then push this ordinary commit to `emergent-staging`, with no force.
  2. Download the sanitized ZIP and git bundle (checksums below) and push from your own machine:
     `git fetch <bundle> emergent-staging && git push origin FETCH_HEAD:emergent-staging`

### Version tested
- Independent review iteration 6 ran against workspace commit `7fa0b03`. That is the 17 corrections, before the 3 follow-ups.
- The regression suite (26/26, `evidence/m3d_closure_pytest.txt`) ran after the follow-ups. Its source equals the application content of `98c9227`.
- **No independent run has been made on `98c9227` itself.**

## 2. Findings reconciliation (iteration 6: 17 high, 10 medium)

**How the review was done:** it was code review only. It contains no executed reproductions: every finding has `id/severity/title/code_loc/observed` and nothing else. "Reproduction" below says how each finding could be shown.

**Classes:**
- **F:** functional defect reachable in normal use.
- **T:** crash or timing window (needs a process crash, an outage or a timeout at a specific moment).
- **I:** infrastructure or process.
- **O:** optional improvement.

**Origin:**
- **N:** newly introduced by the closure mechanisms.
- **R:** remaining part of an originally reported defect.

**Paid:** whether the finding falls inside previously paid scope (Option B or earlier milestones).

| ID | Sev | Component | Root cause | Business impact | Class | Origin | Paid | Reproduction / acceptance test | Correction (mechanism) |
|---|---|---|---|---|---|---|---|---|---|
| R-BUG-134 | H | cloud.js autosave | The success handler stored the *current* state, not the state that was sent | An edit made during a save is never saved | F | N | Yes | **FIXED** (`sentKey`). Test: edit during a slow PUT, then reload; the edit is present | — |
| R-BUG-132 | H | restore rollback | The rollback tried to take a gate already held by the failed restore | A failed restore cannot be rolled back; users stay locked out | F | N | Yes | **FIXED**. Test: failed swap, then `--rollback` succeeds and unlocks | — |
| R-BUG-133 | H | Source control | The closure source was not on GitHub | Deploying from GitHub would lose the fixes | I | N | Yes | Push of `98c9227` pending a credential (section 1) | Push |
| R-BUG-049 | H | Workspace lease | 30 s lease, no renewal or fencing | A save running over 30 s can sync stale agents | T | R | Yes | Pause a save for 31 s; a second save runs; no agent may be retired | M1 lease with renewal and fencing |
| R-BUG-114 | H | Ownership lease | Same | The last Owner can be lost if an update stalls for over 30 s | T | R | Yes | Stall one owner change past its lease; owner count stays ≥ 1 | M1 |
| R-BUG-097 | H | Request slot | The slot expires after 3 min while the request may still write | A change can be lost during a restore | T | R | Yes | A request lasting over 3 min blocks the drain | M1 (renewing slot) + M6 |
| R-BUG-144 | H | Restore | Reads are allowed during the per-collection swap | A user opens a half-restored workspace and saves over it | T | N | Yes | GET /api/workspace during a swap returns 503 | M6 |
| R-BUG-135 | H | Startup | Registry backfill runs before the gate and outside the lease | A restart during a restore can retire agents | T | N | Yes | Start the app while a journal is applying: no backfill | M6 |
| R-BUG-141 | H | Startup | `reconcile()` runs even when the gate is held by someone else | Usage corrections are overwritten during a restore | T | N | Yes | Gate held: startup skips reconcile | M6 |
| R-BUG-138 | H | MFA routes | MFA writes do not use the gate; a full restore replaces them | A newly enrolled authenticator is lost | T | N | Yes | Enrol during a full restore returns 503 | M6 |
| R-BUG-115 | H | Usage journal | When *every* outcome write fails, the real token counts exist only in memory | Real token counts are lost and the customer is charged the reserved maximum | T + I | R | Yes | Fail the DB after the reply; on recovery the call is Unconfirmed at the maximum | M3 + an accepted residual (see section 3) |
| R-BUG-118 | H | Budget | Per-event adjustment runs outside the gate that the rebuild uses | Wrong spending cap | T | R | Yes | Adjust during a rebuild; the total is exact | M3 (budget derived from entries, no overwrite) |
| R-BUG-119 | H | Budget | The "applied" flag is set before the budget change | A crash leaves the budget wrong for good | T | R | Yes | Crash between the flag and the change; retry fixes it | M3 |
| R-BUG-145 | H | Usage journal | A failed cancellation leaves a hold that recovery charges | A call that was never sent is charged | T | N | Yes | Fail the cancel; the hold is released with zero charge | M3 |
| R-BUG-127 | H | Approvals | The grant is consumed before the save, and its expiry is not re-checked when publishing | Publication could happen just after the grant expires | T | R | Yes | Expire the grant between consume and publish; the publish is still valid (authorised at consume time) or blocked | M1 (fenced publication) |
| R-BUG-137 | H | Operator command | `--operator` is free text | A shell user can alter charges under any name | F (needs shell access) | N | Yes (R-BUG-116 restriction) | A non-admin or wrong TOTP is refused | M5 (Super Admin + TOTP) |
| R-BUG-128 | H | Studio card | The pending-republish flag exists only in the browser | After a reload, a rejected version shows as Published | F | R (fixed in 3D, reload case missed) | Yes | Reject a republish, reload: card says "awaiting approval" | Server status (already in the registry) |
| R-BUG-122 | M | Org chat | Activity events forced a versioned save | A colleague's chat stops saving | F | R | Yes | **FIXED**. Two members chat: no 409 | — |
| R-BUG-139 | M | Conversations | A workspace save from a stale tab overwrites newer chats | A private chat is lost across tabs | F | N | Yes | An old-tab save keeps the newer chat | M2 (per-conversation version) |
| R-BUG-124 | M | Chat migration | Old shared chats go to a synthetic user | Pre-upgrade chats are unreachable | F | R | Yes | A member can load legacy chats (Owner-only copy) | Migration rule |
| R-BUG-136 | M | Publish | An exception after consuming a grant never returns it | Approval must be requested again | T | N | Yes | Throw after consume; grant returned | M1 |
| R-BUG-099 | M | Budget | Same pattern as R-BUG-119 | Budget held back after a completed call | T | R | Yes | As R-BUG-119 | M3 |
| R-BUG-130 | M | Repo | The exclusions were only in the workspace repo | A dump or secret could be committed on GitHub | I | R | Yes | **FIXED in `98c9227`** (pending push) | — |
| R-BUG-140 | M | Evidence | Final evidence was missing from the repo | Closure cannot be accepted | I | N | — | **FIXED in the sync commit** (reports + iteration 6 report) | — |
| R-BUG-142 | M | Portability | The gate, lease and journal query MongoDB outside `core/db.py` | A database migration takes longer | O | N | No | — | Move them into the `db.py` abstraction |
| R-BUG-143 | M | Performance | The pending-ledger scan is not indexed | Recovery slows as data grows | O | N | No | Index used | Add a `has_pending` field + index |
| R-BUG-146 | M | Performance | `restore_journal.state` is not indexed | Slower checks | O | N | No | Index used | Add the index |

### Counts after the latest three corrections
- **High: 14 open.** R-BUG-133 is additionally closed as soon as the push happens.
  - F (functional): 2 (R-BUG-128, 137)
  - T (timing): 12
- **Medium: 7 open.**
  - F: 2 (R-BUG-139, 124)
  - T: 2 (R-BUG-136, 099)
  - O: 3 (R-BUG-142, 143, 146)
- **Fixed in this round:** R-BUG-134, 132, 122.
- **Fixed in the sync commit:** R-BUG-130 and 140 (repository side).

## 3. Shared mechanisms for the remaining material findings
| Mechanism | Resolves | Notes |
|---|---|---|
| **M1 Renewable lease with fencing token:** heartbeat renewal, and every write is checked against the current token | R-BUG-049, 114, 097, 127, 136 | Extends `core/safe.py`. The request slot becomes a renewing lease |
| **M2 Atomic versioned updates:** the existing workspace compare-and-swap extended to per-user conversations | R-BUG-139 | Uses the existing `Workspaces.save` pattern |
| **M3 Durable financial journal, with the budget derived from journal entries:** the platform "reserved" figure becomes a sum over indexed events, not a counter | R-BUG-118, 119, 099, 145 | Removes counter overwrites and flag ordering entirely. One idempotent function, no second code path |
| **M4 Transactional reconciliation:** Atlas (production) supports multi-document transactions; the preview database is standalone | Hardens M3 | Use transactions where available, with M3 idempotency as the portable fallback |
| **M5 Authenticated operator identity:** reconciliation requires the Super Admin email plus a current authenticator code (existing MFA service) | R-BUG-137 | Reuses `admin_mfa`. No new user interface |
| **M6 Complete maintenance state:** the gate covers *all* reads/writes, including MFA, and startup backfill/reconcile run only under the gate | R-BUG-144, 135, 141, 138 | Extends `core/gate.py` |
| **M7 Instruction governance:** already consistent across all run paths | — | No further work |

**Residual risk that should be accepted rather than engineered away (R-BUG-115):**
- If the database is unreachable for every retry right after a paid reply, the exact token counts can only come from the provider.
- The design charges the reserved maximum and flags the call Unconfirmed for operator reconciliation. The customer is never charged less than the real usage.

## 4. Why each cycle finds more high-severity issues
1. **The review is code review without executed cases or a stopping rule.** Each pass inspects the newest mechanisms and lists every theoretical crash or timing window as HIGH. 12 of the 14 open highs are of that kind.
2. **The preview database is a standalone MongoDB without transactions.** Multi-document invariants (ownership, publication, financial counters) therefore need application-level protocols. Every new protocol adds surface the next review can inspect.
3. **My own fixes were incomplete in places, and I accept responsibility for this:**
   - Leases had no renewal or fencing.
   - The budget flag was ordered before the change.
   - Startup was not fully gated.
   - Two regressions came from my fixes:
     - R-BUG-134 was introduced by the R-BUG-122 fix.
     - R-BUG-132 was introduced by the gate.
4. **Recommended stopping rule for the next cycle:**
   - Acceptance needs executed functional tests plus fault-injection tests for each finding.
   - A residual crash window is accepted when it fails safe (no data loss, no under-charge, no unauthorised access) and is documented.

## 5. Minimum remaining closure scope (not started; needs approval)
| Item | Max credits |
|---|---|
| M1, M3, M5, M6 + R-BUG-128, 139, 124 (all material F and T findings) | 50 |
| R-BUG-143 and 146 indexes | 1 |
| Regression suite + new fault-injection tests | 8 |
| Independent functional verification (executed cases) + one corrective retest round | 20 |
| Browser persona regression, restart check, final report, GitHub sync | 6 |
| **Total maximum** | **85** |

- **Of which previously agreed (Option B) rework: about 35 credits.** This covers R-BUG-049, 114, 097, 115, 118, 119, 127 and 128, which were in paid scope and remain incomplete. Platform usage is charged as work runs; I cannot waive it, so it is itemised for your commercial reconciliation.
- **Excluded (optional):** R-BUG-142 (database-layer portability refactor). Estimated separately: about 8 credits.

## 6. Staging readiness
- **Hosting tier:** Launch, 125 credits/month (US). This is a recommendation; other tiers are Starter 50, Grow 225, Scale 450 and Elite 1,100.
- **Database:**
  - The preview mongod (crash-prone, 1,024 open files) is *not* used in production.
  - On first publish, data migrates to **Emergent-managed MongoDB Atlas** (shared cluster, replica set, so transactions are available).
- **Region:** not confirmed. Ask support@emergent.sh.
- **Backups:**
  - managed hourly/daily/weekly/monthly/yearly backups;
  - 7-day point-in-time recovery;
  - AES-256 at rest;
  - the restore procedure is not confirmed (support).
  - The app's own `backup.py`/`restore.py` work against any `MONGO_URL`.
- **Connection and storage limits:** not confirmed for the shared cluster. The Dedicated Database option (400 credits/month, 2 vCPU, 2 GB, 10 GB) has not been purchased, as you instructed.
- **Data export:** application-level gzip JSON export via `scripts/backup.py`. Migrating to your own Atlas is possible; migrating back is not supported.
- **Deployment dependencies:**
  - Emergent-managed Clerk (a production instance and domain are needed at publish);
  - the Emergent LLM key;
  - `MONGO_URL` and `DB_NAME` (managed);
  - `SUPER_ADMIN_EMAIL` and `STAGING_ALLOWED_EMAILS`;
  - no payment provider (disabled).
- **Monthly recurring cost:** Launch tier, 125 credits (about USD 25). Nothing has been purchased.
