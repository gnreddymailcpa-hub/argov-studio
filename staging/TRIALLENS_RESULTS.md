# TrialLens + Argov Studio hosted acceptance (f7c2543)

Preview: https://argov-staging--40sc7m6l.preview.emergentagent.com · 2026-12-25 · synthetic accounts and data only.
Import: emergent/ at f7c2543 synced onto the Stage 59 preview. Only 7 files differed (studio.py, studio.js, source.json, plus 4 new TrialLens files). Stage 59 files were already byte-identical. Pre-sync copies: /root/backup_pre_f7c2543.
Org d0de9bb8 (alice Owner, bob Editor, carol Viewer, sa-verify Owner). Agent "Clinical safety reviewer" 8928b912.

| # | Check | Type | Result | Evidence |
|---|---|---|---|---|
| 1 | 223/223 manifest files match, backend restarted, CSP rebuilt | source | PASS (checker exit 2 by design, hosted pending) | check.py output |
| 2 | Lint | source | PARTIAL: F821 `agent` in studio.py export path (works because calculate check runs first) | ruff --select F |
| 3 | TrialLens API: roles, stale version, unknown agent, extra fields, bad operation, cross-org, signed-out | hosted API | PASS 16/16 (audit row rechecked after a script query-key fix) | tl_hosted_api.json |
| 4 | Editor 390: TrialLens opens sandboxed (allow-scripts only), focus "safety", downloads disabled | browser | PASS | tl_editor390_open.jpeg |
| 5 | Sample study investigation: 21 of 36, local tools completed, safety objective triggered | browser | PASS | tl_editor390_sample.jpeg |
| 6 | Trust Centre: both checks Passed, investigation stays open | browser | PASS | tl_editor390_trust.jpeg |
| 7 | Unseen workbook (14 subjects, 12 safety, ADAE+ADTR): 4 of 12, zero start day and reverse subtraction flagged, IDs not shown | browser, Editor 390 + Owner 1440 | PASS | tl_editor390_unseen.jpeg, tl_owner1440_unseen.jpeg, tl_unseen_trial.xlsx |
| 8 | Editor download refused by Studio, local data cleared | browser | PASS | tl_editor390_declined.jpeg |
| 9 | Owner approve local download: HTML report 4 of 12, SHA-256 fingerprint, no participant IDs, no external URLs | browser | PASS | tl_owner1440_downloaded.jpeg, tl_owner_report_download.html |
| 10 | Privacy: /api/triallens bodies only agentId/version/operation; no workbook names or values in any API request or audit row | browser + DB | PASS | tl_editor390.json, audit query |
| 11 | Revocation: Owner suspends the agent mid-session, next inspect denied, data cleared; agent restored to active | browser (retest) | PASS | tl_owner768_suspended_declined.jpeg, audit `triallens_inspect denied` |
| 12 | Viewer 390: no TrialLens button, direct API 403 | browser | PASS | tl_viewer390_no_button.jpeg |
| 13 | Layouts 390/768/1440 without horizontal overflow | browser | PASS | tl_owner768.jpeg + above |
| 14 | Stage 59 safeguards regression (new org 9e7de1b2) | hosted API | PASS 18/18 | tl_s59_regression.txt, tl_s59_regression_api.json |
| 15 | Zero AI: usage_events 24 before and after; 23 TrialLens audit rows, 0 tokens, 0 cost; AI routes blocked in browser and never requested | DB + browser | PASS | |
| 16 | Live model, production, PostgreSQL, production headers | — | BLOCKED (out of scope / no access) | |

Retest used: the first Owner run stopped because the browser tool lacks pymongo. The retest suspended the agent through the Owner Governance API instead. That run declined at inspect as intended. The script then timed out on a hidden button. Agent restored by API (operational_status active).
Note: the Stage 59 regression script rewrote evidence/s59_hosted_api.json; the original was restored from the checkpoint, and the new run is saved as tl_s59_regression_api.json.

## Closure: 4e555a2 corrections (2026-12-25)
Imported only emergent/backend/routes/studio.py and emergent/staging/pilot/source.json from 4e555a2. The previous copies are in /root/backup_pre_4e555a2. No local corrections. Backend restarted.
- Row 1: 223/223 match (source triallens-local-sha256:f56e4bf6…). PASS
- Row 2: Lint: `ruff --select F` on studio.py passes and backend F821 count is 0. Platform lint passes. **PASS** (was PARTIAL)
- Download permissions retest, server: 8/8 PASS (tl_4e555a2_retest.json). Owner and second Owner allowed; Editor and Viewer 403; out-of-date version 409. Export audit records source_version and html.
- Download permissions retest, browser: PASS (tl_4e555a2_browser.json, tl_4e555a2_alice1440.jpeg, tl_4e555a2_bob390.jpeg).
  - Owner 1440: open, inspect, investigate and export all 200. TrialLens-review.html downloaded with 4 of 12 and no participant IDs.
  - Editor 390: export 403 "Local downloads require an Owner.", local data cleared.
  - No overflow.
- Zero AI: usage_events 24; all TrialLens audit rows 0 tokens and 0 cost; AI routes blocked in the browser and never requested.

Final: 15 PASS, 0 PARTIAL, 1 BLOCKED (row 16: live model, production, PostgreSQL, production security headers; outside scope or no access). Task closed.
