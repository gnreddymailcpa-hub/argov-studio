# Stage 58A–E acceptance · commit 3c743cc4f2a788c8493603ee7e71e9734db37fc9 (manifest source 53480bc)

Org `9166130e-a1a5-45cc-9aea-a82b8b53f576`.

Usage journal: 23 before the first session. 24 after the earlier harness error (event f03bb12a, about USD 0.0001028). **24 after the continuation (zero additional).**

During the continuation, AI endpoints were blocked by browser routing before reaching the server: `/api/run`, `/api/workflows/plan-ai`, `/api/teams/run`, `/api/chat`, `/api/build` and `/api/suggest`. All dialogs were dismissed except "Approve this exact team result?". "Run team" (direct, no confirmation) was never clicked. No request hit the block list.

## Matrix
| # | Check | Session | Result | Evidence |
|---|---|---|---|---|
| 1 | 219/219 files match, no local edits; lint passes | local | PASS | s58_pilot_check.txt |
| 2 | Audit mapping: (1) one catalogue covered by row 6; (2) unified commit covered by rows 7, 7a and 8; (3) AI step controls collapsed, row 5; (4) shared planning screen with AI confirmation and no autosave, rows 11–13; (5) role-aware review entry, text release separate from run, rows 16–19 | desk + rows | PASS | this table |
| 3 | designer52, planner55, team57, inbox58 | simulated | PASS | s58_local_node.txt |
| 4 | Prompt-first: example, Ctrl+Enter unsaved review, Edit answers restores prompt | real, Editor 390 | PASS | s58_create_390_light.jpg |
| 5 | Guide me empty (1/4) and filled (2/4); Upload SOP opens the picker; skills and AI collapsed | real, Editor 390 | PASS | s58_editor390_create.json |
| 6 | One Create Agent entry, no Templates; #p3 is the same catalogue; Support assistant sample and notes; Back | real, Owner 1440/768, Editor 390 | PASS | s58_create_1440_light.jpg, s58_templates_{390,768,1440}.jpg |
| 7 | Start blank refusals (empty, case-insensitive duplicate); add and remove step; unique draft with default tone and review after reload | real, Editor 390, API | PASS | s58_editor390_create.json |
| 7a | Save conflict | real, Owner 1440 | PARTIAL (S58-01 open) | s58_conflict_1440.jpg |
| 8 | Adapt as new copies goal, steps and name only; source unchanged | real, Owner 1440, API | PASS | s58_adapt_1440.jpg |
| 9 | Viewer #p2/#p3/#p22 shows the read-only catalogue; no builder, inbox or nav entry | real, Viewer 390 | PASS | s58_viewer_p{2,3,22}_390.jpg |
| 10 | Dark theme at 1440, 768 and 390 with no sideways scrolling. Note: the toggle did not persist across a full reload in one Editor session | real | PASS (observation S58-02) | s58_create_1440_dark.jpg, s58_create_768_dark.jpg, s58_workflows_390_dark.jpg |
| 11 | Planner opens for an agent with no workflows; preview; edit invalidates; cancel and reload create nothing | real, Owner 1440/768 | PASS | s58_workflows_{1440,768}.jpg |
| 12 | Only Save as workflow persists a plan; New workflow ("Workflow 2") and Save sample create editable workflows; Reuse saved steps lists copy and append options | real, Owner 1440 | PASS (observation S58-03) | s58_workflows_saved_1440.jpg |
| 13 | Plan with AI confirmation shown, dismissed, 0 requests (AI endpoints also blocked). Resume after an independent Owner's approval in Governance: same run "completed · used", "Priority · URGENT refund" | real, Owner 1440 + Editor 390 | PASS (retest) | s58_resume_owner.json, s58_resume_done_390.jpg, s58_governance_1440.jpg |
| 14 | Empty team list shows "What should your team achieve?"; Create team from objective, still present after reload; Preview handoffs "no AI calls" | real, Owner 1440/768 | PASS | s58_teams_empty_1440.jpg, s58_teams_{1440,768}.jpg |
| 15 | Run team and Run for Owner review are separate buttons. Review has a confirmation ("Use up to 3 potentially paid AI calls…", dismissed). **Run team has no confirmation (code: teams.js startRun(false))**, so it was not clicked; direct-run behaviour unverified | real + static | PARTIAL | s58_resume_owner.json |
| 16 | Review inbox (#p22): approvals card with Open approvals → `/reviews?org=<current org>`, opening Governance on that org; Team results; Back to Teams. Workspace switching covered by inbox58 only | real, Owner 1440/768, Editor 390 | PASS (switching: local only) | s58_inbox_{1440,768,390}.jpg |
| 17 | Viewer and personal workspace: no inbox content and no nav entry | real, Viewer 390, Editor personal | PASS | s58_resume_editor_viewer.json |
| 18 | Governance read-only journey: workspace list, filters, approve with data-testid | real, Owner 1440 | PASS | s58_governance_1440.jpg |
| 19 | Team approval (in browser) released the seeded text to the Editor only, with no decision buttons for them. Workflow approval did not run anything; the original run needed Resume | real + SEEDED ticket | PASS (seeded) | s58_inbox_390.jpg |
| 20 | Stage 56 confirmed AI planning | – | BLOCKED: isolated simulated model | – |
| 21 | Stage 57 confirmed team run | – | BLOCKED: isolated simulated model | – |
| 22 | PostgreSQL, Super Admin two-factor sign-in, HSTS, drift and rollback, DB restart limit, physical Android | – | BLOCKED | – |

Totals: PASS 18 (1–14, 16–19, counting 7 and 10 as PASS); PARTIAL 2 (7a, 15); BLOCKED 3 (20–22).

The first session's row-13 harness failure is superseded by the retest. The paid call it caused remains recorded.

## Defects for Codex
- **S58-01 (Low, open):** Create draft during an undetected save conflict opens the editor ("Saved in session") while the header says "Unsaved · Workspace changed". Nothing is persisted. Reproduction is in the earlier section of this report's history (two tabs, edit in tab 2, Create draft in tab 1). File: `backend/studio_ui/designer.js` review().
- **S58-04 (Medium):** "Run team" starts up to N+2 potentially paid AI calls without any confirmation. Only "Run for Owner review" confirms (`backend/studio_ui/teams.js` startRun / line 181).
  1. Teams → choose a team with assigned agents.
  2. Click Run team: no dialog appears.

  Expected: the same paid-call confirmation as the review path.
- **S58-02 (Low, observation):** a theme toggle made at 390 px in the Editor session showed light after a full page reload. In other sessions the toggle persisted through hash navigation. Needs confirmation.
- **S58-03 (Low, observation):** Save sample workflow on an agent that already has "Priority routing" adds a second workflow with the same name. Workflows are named per click, with no uniqueness check.
