# Milestone 3D: Release Closure Proposal (no work started)

Source of findings: the independent review in `iteration_5` (code review only; no functional cases were run). It produced 24 findings: 4 were fixed in 3D (R-BUG-070, 128, 129, 124), and 20 are outstanding.
Candidate source: `emergent-staging` @ `0dde8cf`. `main` @ `c02db03` is untouched.

## 1. Release closure matrix

Columns: **Origin** = milestone in which the area was built or last fixed. **Status** = new in 3D, or reopened (previously reported and fixed, but the fix was incomplete). **Paid?** = whether paid remediation already covered this item.

| ID | Sev | Origin | Status | Paid? | Root cause | Business impact | Correction (package) | Acceptance test | Cr |
|---|---|---|---|---|---|---|---|---|---|
| R-BUG-114 | H | M2 (membership) | New | No | Owner-count check and update are separate operations | An organisation can be left with no Owner and become unmanageable | Owner-count guard inside one atomic conditional update (A) | Two parallel demote/remove calls: exactly one succeeds, at least one Owner remains | 5 |
| R-BUG-115 | H | 3B (meter) | New | Partly (3B meter work) | Provider token counts are held only in memory until the insert succeeds | Real usage is recorded as zero or Unconfirmed, so customers are under-billed | Usage journal write-ahead record before the provider reply is released (B) | Fault-injected crash or failed insert: actual tokens are recovered | 8 |
| R-BUG-118 | H | 3B | New | Partly | Budget recompute overwrites the live reservation total from a scan | The approved spending cap can be exceeded | Recompute by delta/increment under a lock; never overwrite live totals (B) | Concurrent reservations during recompute: total stays exact | 5 |
| R-BUG-119 | H | 3B | New | Partly | The event is finalised before the ledger and audit are updated | Wrong charges or credits that cannot be retried | Ledger, audit, then event finalisation in one idempotent journal step (B) | Fail mid-reconcile, then retry: the ledger is correct exactly once | 5 |
| R-BUG-097 | H | 3B/3C (recovery) | **Reopened** | **Yes** | Maintenance mode blocks new requests but does not drain in-flight ones | A suspension made during a restore can be lost (governance) | Request gate with an in-flight counter; restore waits for drain (C) | Suspension in flight during restore: either rejected or preserved | 6 |
| R-BUG-120 | H | 3C | New | Partly | Version pointers are restored without their versioned skills, events and tool-log rows | Skills and activity history disappear after a restore | Restore manifest covers every versioned collection (C) | Restore an older version: skills and activity match the backup | 6 |
| R-BUG-121 | H | 3C | New | Partly | The unlock in the `finally` block runs before journal rollback completes | Users write to a half-restored database | Unlock only after rollback is verified; otherwise stay locked (C) | Forced swap failure: database stays locked until rollback completes | 4 |
| R-BUG-049 | H | M2/3B (registry) | **Reopened** | **Yes** | Registry sync re-reads rows that a newer save can delete | Live agents can be retired unexpectedly | Sync from the committed snapshot payload, not a re-read; version-checked (D) | Overlapping saves: no agent retired; registry matches the latest commit | 6 |
| R-BUG-061 | H | M3 (instruction integrity) | **Reopened** | **Yes** | The fix covered published chat only; draft, workflow and team runs still embed notes, memory and skills in the system prompt | Manipulated answers in test, workflow and team runs | Use the same server-side prompt builder on every run path (E) | An injection note in each run mode does not change the system instructions | 8 |
| R-BUG-127 | H | 3B (approvals) | New | Partly | The snapshot is committed before the grant is consumed; startup backfill publishes without rechecking the grant | An agent can go live without a valid approval | Consume the grant and commit the snapshot in one transaction; backfill re-validates (F) | Expired or used grant plus a restart: the agent is not published | 6 |
| R-BUG-113 | M | 3B (tool audit) | New | Partly | Tool-result validation is not bound to the chat session | Accountability records attribute tool results to the wrong session | Add the session ID to the tool-call key | Replay a call in another session: rejected | 3 |
| R-BUG-122 | M | 3D (privacy) | New | Partly | Private chat save shares the workspace version lock | A colleague's chat stops saving (privacy and data loss) | Separate per-user conversation save path, no workspace version | Two members chat concurrently: both histories persist | 5 |
| R-BUG-126 | M | 3B | New | Partly | Reconciliation omits cached tokens | Wrong cached-token totals in AI Costs | Included in the B journal step | Settled call: cached total updated | 1 |
| R-BUG-125 | M | 3D | New | Partly | Missing `(workspace_id, user_id)` index | Workspace loads slow down as history grows | Add the index | Query plan uses the index | 1 |
| R-BUG-117 | M | M2 (governance UI) | New | No | The inventory endpoint excludes Viewers | Viewers cannot see the agents they are meant to observe | Allow read-only access for the Viewer role | Viewer gets 200 for reads, 403 for actions | 2 |
| R-BUG-101 | M | 3C | Previously reported | Yes (3C/3D) | `frontend/yarn.lock` is untracked | Deployments may not reproduce the dependencies | Track the lockfile | Clean checkout installs with the identical lockfile | 1 |
| R-BUG-130 | M | 3D (INC-01) | New | Yes (INC-01 scope) | Exclusions cover only `backups/` | Dumps or credentials in `data/` or `secrets/` could be committed | Add ignore rules for `data/`, `secrets/`, `*.bson`, `*.dump`, `*.env*` | `git check-ignore` passes for each pattern | 1 |
| R-BUG-116 | M | 3B | New | No | Settlement is only available as a server command | Owners cannot settle uncertain charges themselves | Option: Owner-facing settle action (this is new UI) | Owner settles one Unconfirmed call; audit entry recorded | 8 |
| R-BUG-123 | Hist | 3D (INC-01) | Repository observation | Yes (INC-01) | `emergent-dec-15` holds a pre-3D tree | Deploying from it would bring back fixed defects | Policy: deploy only from `emergent-staging`; update dec-15 later from a clean tree (user-run) | Deployment candidate commit equals the verified commit | 0 |
| R-BUG-131 | Hist | 3D (INC-01) | Repository observation | Yes (INC-01) | `emergent-dec-15`'s `.gitignore` and `backup.py` are pre-fix | Backups could be recommitted from that branch | Same as R-BUG-123 | Same as R-BUG-123 | 0 |

**Reopened defects (fixes already paid for, but incomplete):** R-BUG-049, R-BUG-061, R-BUG-097. R-BUG-101, 130, 123 and 131 also sit within earlier agreed scope (3C/INC-01). These 7 items total **about 21 credits** under previously agreed work.

## 2. Shared engineering components (no isolated fixes)

1. **Atomic guard service** (A, F, D): a single conditional-update/transaction helper on `core/db.py`, used for the Owner count, grant consumption with snapshot commit, and version-checked registry sync.
2. **Usage journal** (B, plus R-BUG-126): one write-ahead, idempotent ledger step used by metering, reconciliation and budget recompute. This removes the shared root cause of R-BUG-115, 118, 119 and 126.
3. **Maintenance gate and restore manifest** (C): request drain counter, a manifest listing every versioned collection, and unlock-after-verified-rollback. Shared by `backup.py`, `restore.py` and `integrity_check.py`.
4. **Single prompt builder** (E): one server function used by the chat, draft, workflow and team run paths. The browser sends references only.

## 3. Medium findings: disposition

| ID | Classification | Reason |
|---|---|---|
| R-BUG-113 | **Staging blocker** | Accountability/governance |
| R-BUG-122 | **Staging blocker** | Privacy and data loss |
| R-BUG-126 | **Staging blocker** | Financial accuracy (included in B) |
| R-BUG-130 | **Staging blocker** | Sensitive-data protection |
| R-BUG-101 | **Staging blocker** | Reproducible deployment candidate |
| R-BUG-117 | **Staging blocker** | Governance visibility (low cost) |
| R-BUG-125 | Can be deferred | Performance only, no integrity risk. Recommended to fix anyway because it costs 1 credit |
| R-BUG-116 | Can be deferred | Settlement is a new Owner capability. The operator command is safe and audited once B is fixed |

## 4. Database infrastructure (confirmed with Emergent support)

- **Preview database:** a local mongod inside the preview pod. This is the instance that crashed three times and hit the 1024 open-files limit. It does not carry over to production.
- **Published database:** on first publish, preview data migrates to **Emergent-managed MongoDB Atlas** (shared cluster). It is independent of preview after that.
- **Configuration:** ulimits and mongod settings cannot be changed on the managed cluster. Support could not confirm the cluster's connection or open-file limits. These must be requested from support@emergent.sh before acceptance.
- **Options:**
  1. **Managed shared cluster:** no separate fee; limits unknown.
  2. **Dedicated Database:** 2 vCPU, 2 GB RAM, 10 GB storage. **400 credits/month** (4,000/year).
  3. **Your own MongoDB Atlas:**
     - set `MONGO_URL` and `DB_NAME` and allowlist Emergent's egress IPs;
     - requires a Pro plan;
     - billed by MongoDB;
     - migrating back to Emergent-managed Atlas is not supported.
- **Monitoring:**
  - Manage → Monitoring shows app CPU and memory.
  - There are no confirmed database-level metrics (open files, connections) on the managed cluster.
  - Atlas monitoring is available only with your own Atlas.
- **Backups (managed):**
  - hourly backups kept 7 days, daily 7 days, weekly 4 weeks, monthly 12 months, yearly 1 year;
  - 7-day point-in-time recovery;
  - AES-256 encryption at rest;
  - the self-serve restore procedure is unconfirmed (ask support).
- **Hosting (US, monthly):**
  - deployment tiers: Starter 50, Launch 125, Grow 225, Scale 450, Elite 1,100 credits;
  - 1 USD = 5 credits;
  - a database upgrade, if chosen, is extra.
- **Recommendation:** Launch tier with a Dedicated Database, giving a restricted staging budget of **525 credits/month**. Or use your own Atlas if you want direct database metrics. No purchase has been made.

## 5. Verification included in every option

- Full regression suite. 21 tests are planned, growing to about 33 with a new test for each corrected finding.
- Independent testing agent with functional execution (not review-only).
- Retest of each corrected finding.
- Regression of the four existing browser persona journeys at desktop, tablet and Android sizes.
- Restart test of the application and database.
- Registration, email verification and password recovery: tested with Clerk's development-mode test addresses (`+clerk_test`, fixed codes). The real admin@argov.ai mailbox remains a step for you to perform.
- Final screenshots and a report on the exact candidate commit on `emergent-staging`. Pushed by your "Save to GitHub" action only after INC-01 synchronisation is cleared, because the workspace export remains suspended.

Verification costs about 30 credits for implementation testing, plus about 10 for the independent run with retest.

## 6. Commercial options (fixed scope, maximum credits)

| | Option A | Option B (recommended) | Option C |
|---|---|---|---|
| Corrections | All 10 high and 8 medium | All 10 high plus 6 medium blockers and R-BUG-125 | A (5), D (6), E (8), F (6), R-BUG-115 (8), 113, 122, 126, 117, 101, 130 (14) |
| Safely disabled | None | None | Live restore (offline restore only, app stopped), which removes the R-BUG-097, 120 and 121 risk. Online budget recompute and operator reconcile (startup/maintenance only), which removes the R-BUG-118 and 119 risk |
| Development | 98 | 89 | 52 (+6 to disable and verify) |
| Verification | 40 | 40 | 35 |
| **Maximum** | **140** | **130** | **95** |
| Of which previously agreed work | about 21 | about 21 | about 21 |
| Remaining limitations | Real-mailbox and physical-device tests need you; database limits depend on the hosting choice | R-BUG-116 (Owner settlement UI) is deferred | No live recovery. Recovery means an outage window plus point-in-time restore. Reconciliation happens only in maintenance windows. C must be revisited before customers |
| Hosting | 50–1,100 per month by tier, plus 400 if dedicated | Same | Same |

Credit figures are estimates. Platform usage consumes credits as work runs; I cannot waive charges, so the previously-agreed portion is itemised for your accounting.

**Deliverables (all options):** corrected code on `emergent-staging`, an updated regression suite, the independent test report, an updated traceability matrix, browser evidence, a restart and recovery report, an infrastructure decision record, and the final PASS/FAIL report.

**Definition of done:**
- zero open critical or high findings;
- no material tenant, financial, approval/authorisation or recovery defects;
- the independent functional run passes;
- restart verified;
- infrastructure option selected;
- medium findings documented with their disposition;
- restricted staging configuration working;
- the candidate commit matches the verified commit;
- `main` unchanged;
- nothing published.
