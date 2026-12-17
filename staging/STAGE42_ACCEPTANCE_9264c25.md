# Stage 42 Hosted Acceptance: commit `9264c25` (17 Dec 2026, UTC 08:28–08:43)

## Setup
- **Source:** `emergent-staging` `9264c258be264b1d01a9141cdd7e704f88ea5925` (Stage 42: governed actions, server-side reports, duplicate import handling). `emergent/` imported (18 files).
- **Preserved:** data, agents, connections, Clerk, Super Admin and settings. Rebuilt and restarted.
- **Disabled:** payments, AI spend, provider changes, publication and pushes.
- **Datasets:** none from earlier runs were touched.
- **Source check:** only the five test files carrying local `# noqa: F811` comment markers differ: `test_stage37/39/40/41/42`.
- **Regression:** **80 passed.**
- **Workbook:**
  - `synthetic41.py` now runs in the `/app` layout.
  - The generated workbook is kept in `/root/s42` (outside Git), with a renamed copy `Renamed-copy.xlsx`.
- **Accounts:** the existing synthetic Clerk test accounts were used, because staging admits only allow-listed addresses. No new accounts were added.
- **Organisations:** new "Stage 42 Test" (`5d49f9d6…`) and "Stage 42 Other" (`4efcea68…`).
  - Owner A: alice
  - Owner B: sa-verify
  - Editor: bob
  - Viewer: carol

## Matrix
| # | Check | Result | Evidence |
|---|---|---|---|
| **Imports** | | | |
| I1 | Target agent "Stage 42 analyst" kept across three imports | PASS | `s42_editor_duplicate_*.jpeg` |
| I2 | Same selection again, and with a renamed copy: one dataset, "Already imported. No copy was created." | PASS | same |
| I3 | Card shows short ID `#3fd6a907` and local upload time | PASS | same |
| I4 | Second user in the same workspace gets their own private dataset (`d3a7d194`), with no duplicate flag or hint. The same user in another workspace gets a new dataset (`188d789a`) | PASS | `s42_api_import.txt` |
| I5 | Submit, then a different Owner approves; Link v1. Ask dataset opens immediately, the card says "Already linked to Stage 42 analyst · draft" with an Ask dataset button, and no second Link button | PASS | `s42_owner_linked_card.jpeg`, `s42_editor_saved_v2.jpeg` |
| I6 | After cloud save and reload, the link is saved (API shows Stage 42 analyst → `3fd6a907` v1) | PASS | `s42_api_import.txt` |
| I6a | **Difference:** after reload the Target agent selector resets to the first agent ("Helper"), so that card shows "Link v1 to draft" until the linked agent is selected again | OBSERVATION | `s42_owner_linked_reload.jpeg` |
| I7 | Same name with a third sheet shows the prompt "selected data differs" with "Save as v2 · #3fd6a907 · created …", "Create separate dataset" and Cancel. Cancel leaves no v2 | PASS | `s42_editor_choose_version.jpeg` |
| I8 | Save as v2: v2 is private with its own timestamp; link and calculation stay on v1 | PASS | `s42_editor_saved_v2.jpeg` |
| I9 | Different selection under the same name, then Create separate dataset: new `#aa21bdc0`; linked v1 still works | PASS | `s42_editor_separate.jpeg` |
| **Governed actions** | | | |
| A1 | Synthetic results: 11 of 20 (55 %), 13 event records, Pilot 60 % vs Reference 50 % (+10 pp). Zero AI usage events | PASS | `s42_actions_hosted.json` |
| A2 | Editor filters Pilot and compares with Reference, then clicks Download filtered CSV: no file; "Download pending. Ask another Owner to approve in Governance…" | PASS | `s42_editor_export_pending.jpeg` |
| A3 | Owner B session approves in Reviews; the Editor's retry with the same settings downloads the CSV. It has one data row, +10 pp, `Source · …xlsx v1` and original run `673c6285…` | PASS | `s42_owner_review_export.jpeg`; `/root/s42/approved_*.csv` |
| A4 | A further retry needs a new approval (single use) | PASS | `s42_editor_retry_needs_new.jpeg` |
| A5 | Changing the selection, reference, format, requesting user (409, run belongs to another user) or dataset version (409) cannot reuse the approval | PASS | `s42_actions_hosted.json` |
| A6 | Agent-version change | NOT RUN hosted | covered by `test_stage42` (80 suite) |
| A7 | HTML approved separately: no script, includes run, v1, "6 of 10" and the calculation | PASS | `/root/s42/approved_report.html` |
| A8 | Empty result disables both download buttons in the UI | PASS | Stage 41 evidence, same component |
| A8a | **Difference:** sending an *empty selection* through the API as an Editor creates an approval request (403 "Download pending") before the selection is validated. An Owner gets 400 "No matching report selection." The UI cannot send this; the test requests were rejected afterwards | FAIL (minor) | API log |
| A9 | Owner, in a signed-in Governance browser session: "Download a local report → Block for workspace" | PASS | `s42_owner_block_export.jpeg` |
| A9a | With exports blocked, calculation still succeeds and the download is refused: "Blocked by governance: Policy: S42 block report.export" | PASS | `s42_owner_download_blocked.jpeg` |
| A9b | Remove block restores the download. Calculation and preview blocks each refuse their action. Only this test's policies were changed, and all are disabled again | PASS | same and JSON |
| A10 | `report.deliver` refused for the Owner; the UI shows "External report delivery is disabled" | PASS | same |
| A11 | Viewer calculation and export denied; outsider denied; suspended Owner B cannot approve | PASS | JSON |
| A12 | Agent suspension blocks calculation and export; resume restores them | PASS | JSON |
| A13 | Withdrawal of this test's linked dataset: calculation returns 409 "Remove or replace the unavailable dataset version." | PASS | `s42_restart_closeout.txt` |
| A14 | Removing the Editor: next workspace and dataset requests return 403 | PASS | same |
| A15 | Distinct labels in execution records (`dataset.preview`, `dataset.calculate`, `report.export`). Export records carry an artifact hash, and no raw rows appear in the audit | PASS | JSON |
| **Layout and restart** | | | |
| L1 | Governance permissions and Studio at 390 px: no overflow; buttons stack | PASS (emulated) | `s42_owner_permissions_390.jpeg` |
| L2 | Keyboard: chips and Calculate work with Enter (Stage 41 run, same component) | PASS | — |
| L3 | Preview restart: pin and calculation unchanged | PASS | `s42_restart_closeout.txt` |
| L4 | Physical device | NOT RUN | — |

**Totals:** 37 PASS, 1 FAIL (minor, API-only), 1 OBSERVATION, 2 NOT RUN.

No permission, isolation or calculation failure. Per the handoff, the stop rule applies only to those.

## Differences for Codex (not fixed)
1. **A8a:** `routes/studio.py` export path. Validate the selection (`report_export.selection` / non-empty indices) before the Editor approval decision, so that empty or invalid selections return 400 rather than creating review requests.
2. **I6a:** the Dataset Library Target agent selector does not remember, or default to, the agent linked to the dataset after a reload.
3. **Test markers:** `test_stage39.py` and `test_stage42.py` now carry `# noqa: F811` markers, which brings the total to 5 marked test files.

## Test records left in place
- **Organisations:** "Stage 42 Test" and "Stage 42 Other", the earlier test organisations, and all earlier datasets.
- **Datasets:**
  - `3fd6a907` (withdrawn, v1 approved, v2 private);
  - `aa21bdc0` (private);
  - `d3a7d194` (Owner B, private);
  - `188d789a` (other workspace, private).
- **Policies:** three disabled test policies named "S42 block …".
- **Approvals:** test requests that were rejected.
- **Local only:** files in `/root/s42`.
