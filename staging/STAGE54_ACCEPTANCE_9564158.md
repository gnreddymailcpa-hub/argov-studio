# Stages 52–54 acceptance · commit 95641589c6f7d09a8e367ed8b7247752e344f2d5

Imported only `emergent/`: 14 files changed since 9f66856. Data, credentials, sign-in, settings and branding were preserved. No AI usage (usage events stayed at 23; "Suggest steps with AI" was never clicked). Nothing published, deployed or pushed.

| # | Check | Role / width | Result | Evidence |
|---|---|---|---|---|
| 1 | Manifest 213 files | – | PARTIAL: 212/213; only test_stage45.py differs (local lint marker) | s54_pilot_check.txt |
| 2 | Lint | – | PASS | – |
| 3 | Backend suite on a disposable MongoDB | – | PASS 176/176 | s54_pytest_disposable.txt |
| 4 | discovery54.cjs; designer52.cjs (Editor 390, Owner SOP save, Viewer 390) | local | PASS | s54_local_node.txt |
| 5 | SOP TXT, MD, DOCX and PDF: 5 fields, 3 numbered list items, example line not listed, per-format source locations | API Editor; browser Editor 390 (TXT), Owner 1440 (DOCX, PDF) | PASS | s54_hosted_api.json, s54_owner1440_sop.*.jpg |
| 6 | No step preselected; select only numbered items; edit one; review; back to selection; cancel; reload, no draft | Editor 390 | PASS | s54_editor390.json, s54_editor390_sop_choose.jpg |
| 7 | Confirm once, sync, reload: name, purpose, reviewer, 3 steps; excluded text absent; no source, permission, approval, publication or schedule. Duplicate name warned | Editor 390 | PASS | s54_persistence.json, s54_editor390_sop_review.jpg |
| 8 | Upload authorization audit | API | PASS: 10 procedure.preview events (authorized/deny), no document text stored (harness first queried the wrong collection) | s54_hosted_api.json |
| 9 | Viewer and outsider refused (preview 403, save 403); procedure.preview DENY policy blocks; empty, unsupported, oversized and scanned files refused | API | PASS | s54_hosted_api.json |
| 10 | Quick draft "Draft returns email and average": related terms; Open Refund routing goes to Workflows with Returns helper / Refund routing; no run and no saved proposal | Editor 390 | PASS | s54_editor390_open_workflow.jpg, s54_persistence.json |
| 11 | Find library matches shows only released Refund policy v1 and Returns workbook v1; no private v2, withdrawn, pending, other-org or personal items | Editor 390, Owner 390, Owner 1440 | PASS | s54_editor390_discovery.jpg, s54_owner390_discovery.jpg |
| 12 | Personal workspace shows only its own asset (Personal · v1) | Editor 1440 | PASS | s54_editor1440_personal.jpg |
| 13 | Include Email drafting then cancel, reload: no change. Unique name + create: only Email drafting copied; no dataset, tools, schedule or publication | Editor 390 | PASS | s54_persistence.json |
| 14 | SOP repeat: related terms from selected steps; purpose edited then refreshed | Owner 1440 | PASS | s54_owner_personal.json |
| 15 | Catalogue denied: earlier library results removed, "Could not check library. Unavailable results omitted." | Owner 1440 | PASS (denial simulated by blocking /api/library in the browser) | s54_owner1440_denied.jpg |
| 16 | Agent-specific PostgreSQL source excluded | – | BLOCKED: no PostgreSQL connection (covered by local fixture only) | – |
| 17 | Layouts at 390 and 1440 px, no sideways scrolling | Editor, Owner | PASS | screenshots |
| 18 | Viewer browser repeat at this commit | – | NOT RUN in browser (API 403s here; browser verified at 9f66856 and locally) | – |

Observation: the personal workspace lists "Returns personal note" twice. The setup script ran twice and created two personal skills; this is not a product defect.

Test orgs: `a7996400-cb5e-47f2-bc4b-378c913ff969`; other org `d3622c31-8816-473f-9c3f-103a6dbbbfae`.
