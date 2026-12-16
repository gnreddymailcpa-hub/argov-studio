# Stage 22B reconciliation after 4f94b49

This candidate includes Stages 23–25. Preserve the Emergent workspace diff and reports before importing the candidate. Install backend requirements in the application Python environment. Do not copy database files, secrets or old repository history. Keep external actions, payments and publication disabled.

## Findings

- R-BUG-128. The display comparison excludes chatRevision just as the Studio client does. Test a rejected and pending change after private chat activity and reload. Verify that the previously published version still runs.
- R-BUG-127. Startup never replays a publication intent tied to a grant. Interrupted publication requires fresh review. A completed publication stays published.
- R-BUG-118. Corrections above the reserved cost are refused and stay unresolved. Investigate mismatches against provider invoices. Do not change the cap automatically.
- R-BUG-115. Before usage is durable, a crash can still lose provider counts. Newly unconfirmed calls hold spending capacity and managed credits without a final customer debit. Only reconciliation confirms a debit or releases the hold. Review historic charges separately. Existing uncertain charges are not retroactively changed. Run scripts/reconcile_usage.py --list to identify unresolved events.
- R-BUG-153, 157 and 158. Verified local exits recover at startup. Legacy, cross-container or foreign holders require the offline procedure. No clock-based lock takeover.
- R-BUG-147 and 151. Retain the GitHub team response and versioned activity history fixes.

## Offline recovery

Only an operator with direct database access should use this procedure. Stop all API replicas, schedulers and maintenance jobs using the target database. Verify the database and ensure a recoverable backup. Run python scripts/recover_workers.py with MONGO_URL and DB_NAME set in the environment. Review the database name and counts. If all workers are stopped, run python scripts/recover_workers.py --apply PLAN_DIGEST --all-workers-stopped using the displayed digest. A changed plan, local active worker, restore in progress or other active maintenance blocks recovery. The script cannot prove remote processes stopped. Never run against a serving deployment. Restart one instance first, check reconciliation and workspace integrity, then resume other workers.

## Acceptance remaining

The session-only security read returns the 15-minute local credential timeout. The legal preference read disables persistent theme storage. Full legal management and privacy administration remain unavailable. These responses do not establish compliance. Confirm the preview database file limit after restart. In hosted staging verify sign-in and roles, administrator MFA, publication status after reload, log persistence, timed background execution, and the team and integration screens. Record the exact commit and distinguish simulated from live requests. No paid work or deployment is included.
