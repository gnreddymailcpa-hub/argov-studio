# Stages 39–41 Hosted Dataset Acceptance: candidate `a5adeed` (17 Dec 2026, UTC 06:50–07:03)

## Import
- **Source:** `emergent-staging` `a5adeedf47ead8336a3bff7edf5d4ddc4039ac7e`, application baseline `4e50f0f`. `emergent/` imported (17 files).
- **Preserved:** data, agents, Clerk, credentials, Super Admin, branding and `.env`.
- **Off:** payments and publication. Nothing was pushed to GitHub.
- **Rebuild and restart:** done.
- **AI cost:** zero. Dataset calculations run on the workspace server with no AI provider call (`cost_nanousd` absent, no usage events).

## Workbook and roles
- **Fictional workbook:** `evidence/fictional_trial.xlsx`.
  - ADSL: 10 subjects, AGE, ARM A/B, SEX with 1 missing.
  - ADAE: 5 events; S12 is deliberately absent from ADSL.
  - Notes: a visible sheet.
  - Hidden: a hidden sheet.
- **v2** (`fictional_trial_v2.xlsx`) removes S12.
- **Organisation:** "Datasets 41 Trial" (`e3d606de…`).
  - Owner: alice
  - Editor: bob
  - Viewer: carol

## Matrix
| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Full regression suite: **76 passed** | PASS | `s41_pytest.txt` |
| 2 | Pilot source check: only `test_stage37.py` differs (the known local comment marker) | PASS | `s41_pilot_check.txt` |
| 3 | Editor preview lists ADSL (10×4), ADAE (5×2) and Notes (2×2); the hidden sheet is excluded | PASS | `s41_editor_preview_sheets.jpeg` |
| 4 | Worksheet selection: Notes unticked; the import saved ADSL and ADAE only as a private v1 | PASS | `s41_editor_submitted.jpeg` |
| 5 | Submit for approval: "v1 · Awaiting review". The Editor has no Approve button, and an API self-approval of v2 returns 403 | PASS | same; `s41_calc_api.txt` |
| 6 | Owner approves v1 and v2; "Link v1/v2 to draft"; the draft link is saved to the cloud | PASS | `s41_owner_approved_linked.jpeg` |
| 7 | Mean AGE 49.8; summary min 29, median 50, max 70, sum 498 | PASS | `s41_calc_api.txt` |
| 8 | Missing values in ADSL: SEX has 1 | PASS | same |
| 9 | Count by ARM: A 5, B 5 | PASS | same |
| 10 | Cross-sheet match ADSL↔ADAE: 3 of 10 keys matched; right-only 1 (S12) | PASS | same |
| 11 | Adverse-event proportion on v1 (S12 unmatched) is refused: "Check missing, duplicate or unmatched subject IDs…" | PASS (governed refusal) | same; `s41_owner_calc_panel.jpeg` |
| 12 | Adverse events by arm on v2: A 40 % (2 of 5), B 20 % (1 of 5) | PASS | `s41_report_by_arm.jpeg` |
| 13 | Interactive report: Filter labels ("B" leaves 1 of 2), Order, Display (Bars or Values only) | PASS | `s41_report_filter.jpeg` |
| 14 | Comparison with B: A shows "+20 percentage points", B shows "Reference" | PASS | `s41_report_compare.jpeg` |
| 15 | HTML download: self-contained, no `<script>`, includes the calculation, source and run | PASS | `s41_Argov-406f7a8f….html` |
| 16 | CSV download: filtered rows with reference, difference, source, mode, agent, run and UTC time | PASS | `s41_Argov-406f7a8f….csv` |
| 17 | Pinned version enforced: a v1 pin after relinking to v2 is refused with 409 "Save this dataset link…" | PASS | `s41_calc_api.txt` |
| 18 | Viewer: no Dataset Library or Import control (390 px); dataset list, preview and calculate all return 403 | PASS | `s41_viewer_kb_390.jpeg`; `s41_calc_api.txt` |
| 19 | Editor can calculate on the linked approved version (200) | PASS | `s41_calc_api.txt` |
| 20 | Tenant isolation: the dataset is not visible from another organisation; running it there returns 403; a non-member gets 403 | PASS | same |
| 21 | Mobile at 390 px: report controls stack and there is no horizontal overflow (Owner and Viewer) | PASS (emulated) | `s41_report_mobile_390.jpeg` |

**Totals: 21 PASS, 0 FAIL.**

## Differences observed (not fixed)
1. **Sheet checkboxes:** in the import preview each checkbox is drawn on its own line, offset to the right of and above its sheet name. It works, but it is easy to misread which box belongs to which sheet.
2. **Refusal message:** the proportion refusal does not say which IDs are unmatched (here S12). The user has to run "Match ADSL and ADAE" to find out.
3. **Viewers and datasets:** Viewers cannot list datasets at all (403). The behaviour is consistent with the role design and is noted for confirmation.
4. **Charts:** charts are HTML bar rows rather than SVG graphics. Display, Order and Filter are interactive as specified.

## Workspace deviations from a5adeed
`backend/tests/test_stage39.py`, `test_stage40.py` and `test_stage41.py` have `# noqa: F811` comment markers on the fixture-parameter lines. Like `test_stage37.py`, they clear a blocking platform lint check; behaviour is unchanged and 8 tests pass. Codex should apply the same markers.

## Credits
- Import, suite runs and API checks.
- Seven browser sessions (two were reruns caused by the test script's own selectors).
- No paid AI calls.
- Fixing the differences above is about 1–2 credits if approved.
