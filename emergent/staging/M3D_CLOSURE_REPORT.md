# Milestone 3D Release Closure: Report (15 Dec 2026)

**Verdict: FAIL (not yet accepted).** All 17 agreed corrections are implemented and the regression suite passes (26/26). The independent review (`iteration_6`) still reports high-severity findings, so the "zero high" acceptance criterion is not met.

## Implemented
| Package | Findings | Shared component |
|---|---|---|
| A. Ownership | R-BUG-114 | Safe-update lease `core/safe.py` |
| B. Financial | R-BUG-115, 118, 119, 126 | Usage journal `core/meter.py` |
| C. Recovery | R-BUG-097, 120, 121 | Recovery gate `core/gate.py` |
| D. Agent identity | R-BUG-049 | Safe-update lease |
| E. Instruction integrity | R-BUG-061 | Instruction builder `core/instructions.py` |
| F. Approval | R-BUG-127 | Safe-update lease, plus the authorized-publish record |
| Mediums | R-BUG-101, 113, 117, 122, 125, 130 | — |

These 17 corrections were made before the review.

## Fixed after the iteration_6 review
- **R-BUG-134:** edits made while an autosave was in progress could be lost.
- **R-BUG-132:** a live rollback was blocked by its own lock.
- **R-BUG-122 (follow-up):** activity events no longer force a version-checked save in organisations.

## Still open from iteration_6
**Material**
- **Lease expiry and long-running requests:**
  - R-BUG-097, 049 and 114: the 3-minute request slot and the 30-second lease have no renewal or fencing.
  - R-BUG-144: reads are allowed during a live swap.
  - R-BUG-135 and 141: startup repair and reconciliation run without the gate.
- **Crash windows in financial records:**
  - R-BUG-115: provider usage is lost if every outcome write fails.
  - R-BUG-119 and 099: the "applied" flag is set before the budget change.
  - R-BUG-145: cancelling a never-sent call can fail.
  - R-BUG-118: per-event adjustments run outside the gate.
- **R-BUG-137:** the operator identity in the reconciliation command is self-declared.
- **R-BUG-138:** MFA writes during a full restore.
- **R-BUG-127:** the grant expiry is not re-checked at publication.
- **R-BUG-128:** after a reload, a rejected republish is shown as Published.

**Medium:** R-BUG-124, 136, 139, 142, 143 and 146.

**Process**
- R-BUG-133 and 130: `emergent-staging` on GitHub does not yet contain this source. It needs a "Save to GitHub" push from the workspace, which is suspended until INC-01 synchronisation is cleared.
- R-BUG-140: the final evidence (this report).

## Historical observations (tracked separately)
R-BUG-123 and 131 (`emergent-dec-15`): no change. Do not deploy or export from that branch.

## Evidence
- Regression suite: `staging/evidence/m3d_closure_pytest.txt` (26 passed).
- Independent review: `.emergent/testing/reports/iteration_6/run-report.json`.
- Restart check passed:
  - health OK;
  - maintenance released;
  - integrity check OK;
  - no running-request records or leases left behind.

## Infrastructure
- **Published database:** Emergent-managed MongoDB Atlas (shared cluster).
- **Unverified:** the connection, open-file and storage limits, the restore procedure, and the data region. Ask support@emergent.sh to confirm these.
- **Backups:** automated, with 7-day point-in-time recovery and AES-256 encryption at rest.
- **Recommended staging hosting tier:** Launch, 125 credits/month (US). Requires separate approval.

## Milestone 4 readiness
Not ready.
