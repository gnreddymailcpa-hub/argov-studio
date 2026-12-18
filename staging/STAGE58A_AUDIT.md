# Stage 58A · Creation and review audit

Baseline 4ae4582 on emergent-staging. Static source review. Hosted counts below come from the supplied Emergent report. The only proposed source change in this phase reconciles the test_stage45.py line 153 F821 comment. The loop at line 120 evaluates the baseline pass first. Keep the comparison assertion.

## Findings and implementation order

1. **Create and Templates share a catalogue.** backend/studio_ui/studio.js lines 152–153 render the same template list on pages 2 and 3. Page 2 adds the guided designer and blank option. Put one catalogue behind Create with a Templates shortcut. Keep old links, Viewer restrictions and back navigation. Opening either entry must leave the agent count unchanged.
2. **Draft creation has different side effects.** studio.js start() immediately pushes a draft with preferences. designer.js review() checks conflicts and names, sets empty permissions and copies selected skills on confirmation. Both use index.html fresh(). Route blank and template selections through a preview with one explicit commit. Preserve safe preferences, check duplicate names and never copy credentials, grants or publication state. Test cancel, double click, stale workspace and reload. This is the highest priority.
3. **Two AI step controls serve different moments.** designer.js suggests steps before creation. index.html exposes Build steps with AI while editing. Share language and preview/accept behavior while retaining editing. Preserve existing steps on cancel or failure. Keep procedure extraction and discovery.js suggestions optional. Opening a suggested existing agent should never silently clone it.
4. **Planning already shares a screen.** flows.js calls planWorkflow and offers manual, sample and copy actions. planner.js prepare() selects separate rules and AI endpoints. Group starting choices in the existing screen. Keep explicit AI confirmation, no automatic save, and invalidate stale previews. Preserve server review and resume. Local confirmation in flows.js is insufficient for independent approval.
5. **Reviews have different effects.** frontend/src/pages/Reviews.jsx manages governance reviews. flows.js directs users to Governance for route approval. teams.js teamInbox uses scoped /api/teams/reviews to release text. Provide one role-aware navigation entry with distinct destinations and action labels. Never convert a text decision into permission to run. Test self-approval, tenant switch, replay and rejection.

## Acceptance carryover

The supplied matrix reports 18 passes, one partial and three blocked rows. Recheck the imported manifest without editing local tests. Preserve the exact-hash check. Rows 19–20 covered seeded submissions only.

- Row 15 needs isolated simulated AI, first-match/default paths, malformed and extra actions, changed inputs and no automatic save.
- Row 18 needs manager, specialists, synthesis, mid-call policy change, a generated ticket and independent review through release. Verify zero paid calls and use no shared-preview model changes.
- Row 22 groups PostgreSQL, privileged MFA and recovery, HSTS, model drift and rollback, database restart limits and physical Android. Track each separately.

No new hosted acceptance or production clearance is implied.
