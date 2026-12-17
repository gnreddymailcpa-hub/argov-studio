# Stages 39–41 Hosted Acceptance, per STAGE41_HANDOFF: commit `31d1a2e` (17 Dec 2026, UTC 07:20–07:37)

## Setup
- **Candidate:** `emergent-staging` `31d1a2e61999062393e95aa0de9aa188b9527006`.
  - Application source is unchanged from `a5adeed`/`4e50f0f`.
  - Only `staging/STAGE41_HANDOFF.md` and `staging/pilot/synthetic41.py` were new; both were imported.
- **Environment:** Emergent preview, real Clerk sign-in, preview MongoDB.
- **Preserved:** agents, data, authentication, branding and settings. Frontend and backend restarted.
- **Disabled:** no paid AI calls, no providers, no external delivery, no publication, payments off.
- **Organisation:** "Datasets 41 Hosted" (`baafcdf2…`).
  - Owner: `alice+clerk_test@example.com`
  - Editor: `bob+clerk_test@example.com`
  - Viewer: `carol+clerk_test@example.com`
  - Outsider: `sa-verify+clerk_test@example.com`
- **Workbook:** `synthetic41.py` produced ADSL 20×3, ADAE 13×2 and Exclude 1×1, all visible.
  - The script's repository guard uses `parents[3]`, which is `/` in the `/app` layout, so it refused every path. It was run from an unmodified copy at `/root/s41run/emergent/staging/pilot/`.
  - The workbook and all downloads are kept in `/root` outside the repository. Nothing was committed.

## Matrix
| # | Check | Role | Result | Evidence |
|---|---|---|---|---|
| 1 | Source: `check.py` against 4e50f0f (187 files). Only the 4 test files carrying the local `# noqa: F811` markers differ | — | PASS (documented differences) | `s41h_pilot_check.txt` |
| 2 | Regression suite: **76 passed, 0 skipped** | — | PASS | `s41h_pytest.txt` |
| 3 | Preview shows ADSL 20, ADAE 13 and Exclude 1. Only ADSL and ADAE selected | Editor | PASS | `s41h_editor_preview.jpeg` |
| 4 | Private v1 (ADSL and ADAE only) survives reload | Editor | PASS | `s41h_editor_private_v1_reload.jpeg` |
| 5 | Owner cannot see the private version before submission ("No datasets yet") | Owner | PASS | `s41h_owner_before_submit.jpeg` |
| 6 | Editor submits ("v1 · Awaiting review") and has no Approve control | Editor | PASS | `s41h_editor_submitted.jpeg` |
| 7 | Independent Owner approves v1 and links it to "Synthetic analyst". After reload the same pin appears ("Ask dataset · draft · … v1") | Owner | PASS | `s41h_owner_linked_reload.jpeg` |
| 8 | A new private v2 from the Editor leaves the pin at v1, and a v2 pin is refused (409) | Editor/Owner | PASS | `s41h_api.txt` |
| 9 | **Overall:** 11 subjects with at least one ADAE record. 11 of 20 keys matched (**55.00 %**), **13 matching event records**. Left-only 9, right-only 0, missing keys 0 | Owner | PASS | `s41h_api.txt`; HTML report |
| 10 | By arm: Pilot 6 of 10 (60 %), Reference 5 of 10 (50 %). Distinct subjects counted once (13 rows → 11 subjects) | Owner | PASS | `s41h_owner_by_arm.jpeg` |
| 11 | Compare with Reference and filter "Pilot": 1 of 2 shown, **+10 percentage points** | Owner | PASS | `s41h_owner_compare_filter.jpeg` |
| 12 | Zero AI cost: 0 usage events added, model `local:dataset`, no cost. Execution audit row: `execution_id` 906c9e39…, `step` dataset, `tool_name` dataset_analysis, outcome completed | Owner | PASS | `s41h_api.txt` |
| 13 | Filtered CSV: exactly one data row (Pilot 60, Reference, +10, `Source · Argov-41-synthetic.xlsx v1`, draft, agent, run, UTC) | Owner | PASS | `/root/argov-test-assets/s41h_*_pilot.csv` |
| 14 | HTML report: no script; full calculation, source v1, mode and execution ID | Owner | PASS | `/root/argov-test-assets/s41h_*.html` |
| 15 | Zero-match filter "zzz": "0 of 2 shown … No matches"; downloads are disabled | Owner | PASS | `s41h_owner_zero_match.jpeg` |
| 16 | Keyboard: the question chip and Calculate both work with Tab/focus and Enter | Owner | PASS | script log |
| 17 | Viewer, desktop and 390 px: only the read-only catalog, no Knowledge Base or dataset controls. Import and run return 403 | Viewer | PASS | `s41h_viewer_desktop.jpeg`, `s41h_viewer_390.jpeg`, `s41h_api.txt` |
| 18 | A non-member cannot list datasets or use the pin (403) | Outsider | PASS | `s41h_api.txt` |
| 19 | Revoking the Editor's membership: next request 403 for both workspace and run | Owner/Editor | PASS | same |
| 20 | Withdrawal: Owner withdraws, the linked version is then refused (409 "Remove or replace the unavailable dataset version."), and an unrelated agent save still returns 200 | Owner | PASS | same |
| 21 | Authorised preview restart (backend and frontend): pin and calculation unchanged afterwards | Owner | PASS | same |
| 22 | Desktop (1366) and 390 px report layouts: controls stack, no horizontal overflow | Owner/Viewer | PASS (emulated) | `s41h_owner_report_390.jpeg` |
| 23 | Physical device | — | NOT RUN | — |

**Totals: 22 PASS, 0 FAIL, 0 BLOCKED, 1 NOT RUN.**
- Synthetic results confirmed: **11 of 20 subjects (55 %), 13 event records.**
- No privacy, permission or calculation failure.

## Differences (not fixed)
1. **`synthetic41.py` guard:** like `portable.py`, it uses `Path(__file__).parents[3]` as the repository root. In the Emergent `/app` layout that resolves to `/`, so the script refuses to write anywhere. The workaround was an unmodified copy run from `/root`.
2. **Audit reason wording:** the execution audit reason reads "Draft test run (browser configuration) is monitored." That is accurate for a draft-pinned calculation, but it is generic.
3. **Zero-match filter:** both downloads are disabled rather than producing an empty CSV. This is reasonable; recorded for confirmation.
4. **Earlier fictional files:** the fictional test workbooks from the earlier `a5adeed` run were committed to this workspace's local history (not GitHub) before this handoff's rule. They are now moved to `/root/argov-test-assets`.

## Closeout and remaining test assets
- **Kept:** organisation "Datasets 41 Hosted" with Owner and Viewer (Editor removed). The withdrawn dataset `68573a31…` (v1 approved, v2 private) is retained for audit.
- **From earlier runs:** organisation "Datasets 41 Trial" and the pilot organisations.
- **Local only:** files in `/root/argov-test-assets`, `/root/s41tmp` and `/root/s41run`.
- **Not deleted:** nothing was deleted without explicit authorisation.
