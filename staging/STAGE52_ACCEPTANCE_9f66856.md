# Stage 52 acceptance · commit 9f668563ac94086cdd6f408f1ad11cbb9374fc19

Imported only `emergent/` (9 files). Data, credentials, sign-in, branding and settings were preserved. No AI usage (usage events stayed at 23; "Suggest steps with AI" was never clicked). Nothing published, deployed or pushed.

| # | Check | Role / width | Result | Evidence |
|---|---|---|---|---|
| 1 | Source manifest 209 files | – | PARTIAL: 208/209; only test_stage45.py differs (local `# noqa: F821` required by lint gate) | check.py output |
| 2 | Lint, test_stage52 (1/1) | – | PASS | – |
| 3 | Local designer52.cjs | Editor 390, Owner 1440, Viewer 390 | PASS | evidence/s52_designer_local.txt |
| 4 | Manual template cards still shown (4) | Editor 390, Owner 1440 | PASS | s52_editor390.json, s52_owner_viewer.json |
| 5 | Quick draft, reuse offer ("Open Returns helper"), duplicate-name warning, cancel and reload; no new or changed agent | Editor 390, Owner 1440 | PASS | s52_editor390_duplicate.jpg, s52_hosted_api.json |
| 6 | Guided discussion; Back restores the previous answer; edit name and Step 2; skills advisory "(not linked)"; no links in the builder; no sideways scrolling | Editor 390 | PASS | s52_editor390_review.jpg |
| 7 | One confirm; cloud sync; reload shows one unpublished draft with edited steps and reviewer/source text; no permissions, datasets, tools or skills | Editor 390, Owner 1440 | PASS | s52_editor390_created.jpg, s52_hosted_api.json |
| 8 | Viewer: no builder or templates, read-only catalog, save 403, builder model call 403 | Viewer 390 | PASS | s52_viewer390.jpg |
| 9 | Template creation (Start blank) still works | Editor 390, Owner 1440 | PASS | s52_*_manual.jpg |
| 10 | Published Excel dataset chat still 11/20 (55.00%) | Owner API | PASS | s52_hosted_api.json |
| 11 | Manual vs guided timing | both widths | Recorded (automated, not human) | see below |

## Step 4 observations (automation timings, not user speed)
| Path | Width | Seconds to verified save | Duplicates | Review/source instructions in saved draft |
|---|---|---:|---:|---|
| Guided | 390 | 4.5 | 0 | Yes (goal and Step 3) |
| Guided | 1440 | 4.3 | 0 | Yes |
| Manual (Start blank) | 390 | 4.1 | 0 | No: steps empty, sources and reviewer only where typed into the goal |
| Manual (Start blank) | 1440 | 4.1 | 0 | No: steps empty |

The scripted times say nothing about human speed. No speed improvement is claimed.

Other observations:
- "Start blank" saves a draft as soon as it is clicked, before any content is entered.
- The quick-draft proposal defaults its reviewer to "A human reviewer".

Test orgs: guided `34f2cf6a-6ec0-4f4d-ac4c-a41cfb6b1921`, manual `6c29502d-8970-4640-9107-b62472845fdf`.

Still pending from earlier stages: Super Admin two-factor sign-in and recovery, preview HSTS, PostgreSQL, drift and rollback, database restart limit, physical Android.
