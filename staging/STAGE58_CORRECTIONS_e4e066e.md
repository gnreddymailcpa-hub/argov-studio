# Stage 58 corrections retest · commit e4e066e3677df1e57407f011ffeb6f220ae12e77 (manifest 46e09bb)

Imported only `emergent/`: 12 files changed since 3c743cc. The separate patch was not applied. No app modifications. Real hosted browser sessions as Owner (alice) in org `9166130e-a1a5-45cc-9aea-a82b8b53f576`.

AI endpoints were blocked in the browser (`/api/run`, `/api/workflows/plan-ai`, `/api/teams/run`, `/api/chat`, `/api/build`, `/api/suggest`). Every dialog was dismissed. Blocked requests: 0. **The usage journal stayed at 24, with zero additional AI usage.**

| Check | Result | Evidence |
|---|---|---|
| 219/219 files match manifest 46e09bb, no local edits; lint passes | PASS | s58fix_pilot_check.txt |
| **S58-01** with a real second tab: Create draft refused ("Workspace changed. Draft not saved. Copy your answers before reloading."), page stays on #p2, header "Workspace changed · Draft not saved". Probe not saved; tab-2 edit kept. After reload, a normal Create draft opens the editor only once the save is confirmed (1 saved copy) | PASS | s58fix_s01_conflict_1440.jpg, s58fix_api.json |
| **S58-02** at 1440 and 390: the theme toggle shows "Theme resets on reload unless storage is enabled."; reload returns to light as stated | PASS (documented behaviour; theme is not persisted on this preview) | s58fix_s02_theme_{1440,390}_{chosen,reload}.jpg |
| **S58-03** Save sample twice gives "Priority routing (2)" and "(3)". Earlier duplicates created before the fix remain in the test org | PASS | s58fix_s03_names_1440.jpg |
| **S58-04** "Run team": "Use up to 3 potentially paid AI calls? Show the final result directly without Owner review." "Run for Owner review": "...Share the final draft with organization Owners for seven days for independent review." Both dismissed, status Ready, 0 requests | PASS | s58fix_s04_teams_1440.jpg, s58fix_results.json |

Remaining open dependencies (unchanged):
- Stage 56 confirmed AI planning and Stage 57 confirmed team run: need an isolated simulated model.
- PostgreSQL.
- Super Admin two-factor sign-in and recovery.
- Preview HSTS.
- Drift and rollback.
- DB restart limit.
- Physical Android.
