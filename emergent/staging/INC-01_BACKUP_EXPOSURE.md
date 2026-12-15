# Incident INC-01: database backups committed to the `emergent-dec-15` branch. Containment and cleanup plan

**Severity:** High.

**Data involved:** synthetic staging data only. No customer or production data.

**Status:**
- **Contained:** further sync is now prevented.
- **Pending your approval:** cleanup of the files already in history and rotation of the affected credentials.

## What happened
- The Emergent workspace export branch `emergent-dec-15` mirrors the `/app` workspace.
- `/app/backups/` held 14 backup folders (365 files; a 15th, created later, was never committed) created by `scripts/backup.py`. Its default output folder was inside the workspace, so the export committed them.
- **3 folders are preview-database backups.** Their categories:
  - synthetic user records, including the email addresses of 4 test accounts and 1 real tester (yours);
  - organisations and memberships;
  - audit and usage records.
- **Correction to my Milestone 3C report:** that report said the backups contained encrypted MFA secrets and recovery-code hashes. I have now checked every manifest: **0 MFA enrollment records in all 15 backup folders**, so no MFA secrets or recovery codes were committed.
- **11 folders are throwaway test-database backups** with fictitious users.
- **Not exposed:**
  - `MFA_ENCRYPTION_KEY`, the Clerk keys, the AI key and every other secret. `.env` is git-ignored and was never committed.
  - Passwords. Clerk holds them; the app never sees them.

## Containment done (2026-12-15)
1. Added `backups/`, `/backups` and `*.json.gz` to `/app/.gitignore`.
2. Moved all 14 folders out of the workspace to `/root/argov-secure-backups`. They were moved, not deleted, and are readable by the owner only.
3. Changed the default backup folder in `scripts/backup.py` to `/root/argov-secure-backups` (outside the repository).
4. The next Emergent workspace commit will show the backups as removed from the branch tip. **History still contains them** until the cleanup below is approved.

## Cleanup plan (each step needs your approval)

| # | Action | Who | Notes |
|---|---|---|---|
| 1 | Rewrite `emergent-dec-15` history to purge `backups/` (git filter-repo), then force-push | Me, once you approve the rewrite and force push | Only `emergent-dec-15` is affected. `main` and `emergent-staging` never contained backups. Old commit SHAs on that branch change. |
| 2 | Ask GitHub Support to purge cached views of the removed commits | You (repository owner) | Needed because forks and cached pull-request views can keep old objects. |
| 3 | Rotate `MFA_ENCRYPTION_KEY` | Optional | The key was not exposed and no encrypted secrets were committed. Recommended only as hygiene before production. |
| 4 | Reset Super Admin MFA enrollments | Not needed | There are no MFA enrollments in the backups or in the preview database. `admin@argov.ai` has not enrolled. |
| 5 | Revoke all admin sessions | Me | Already automatic on restore. A one-time revoke-all is also available. |
| 6 | Rotate Clerk test-account passwords for alice and bob | Me | Passwords were not exposed. Optional hygiene. |
| 7 | Review repository access: collaborators, deploy keys, Emergent GitHub app scope | You | I can list what the connection can see if you want. |
| 8 | Secure backup storage for staging | Me | Keep backups outside the repository. Production should use managed database backups or encrypted object storage. |
| 9 | Prevention | Done; check planned for 3D | The ignore rules are in place. A regression check will fail the suite if any `*.json.gz` or `backups/` path is tracked. |

## Reporting rules
None of the backup contents, emails or MFA material are shown in any report.
