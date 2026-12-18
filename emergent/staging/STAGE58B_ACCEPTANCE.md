# Stage 58B · Unified agent creation

Import with the consolidated build. Use synthetic data and scoped test accounts. Leave shared model settings and real credentials untouched.

## Local checks

Run staging/pilot/designer52.cjs with Playwright from a synthetic test environment. It builds the server HTML and intercepts browser requests. The simulated conflict and mocked AI replies are local checks. Run backend/tests/navigation_browser.cjs only with its dedicated loopback server.

## Hosted checklist

1. As Editor at 390 px and Owner at 1440 px, open Create Agent (#p2). Try a quick description, guided answers, SOP preview, Browse templates, Start blank and Adapt an agent. Check no horizontal scrolling. Previewing a procedure sends the file to the workspace server.
2. Check Templates (#p3) opens the same catalogue. Select Support assistant and inspect its sample and reference notes. Back, cancel and reload before confirmation must leave the catalogue of saved agents unchanged.
3. Start blank. Try an empty field, a duplicate name with different capitalization, adding and removing a step and a workspace save conflict. Refusals must create nothing. After resolving the conflict, create a uniquely named draft once, wait for cloud sync and reload. Confirm the defaults for tone and review and the edited steps.
4. From My Agents choose Adapt as new. Verify the source remains unchanged. Only the goal, steps and suggested copy name come from the source. Check for no inherited permissions, links, skills, publication, notes, workflows, chat or memory. Separately selected skills are explicit additions.
5. Check Viewer access to both hashes and the limited catalogue. Check cancellation creates no agent. Use no paid AI. Preserve evidence with the exact revision and role.

Versioned Asset Library use and package installation have separate provenance and installation rules and are unchanged. This stage does not change editing, publication, workflow planning or team review policy. Carry forward the outstanding isolated and hosted checks in STAGE58A_AUDIT.md.

## Prompt-first layout

Verify that Preview draft and Ctrl/Command + Enter show an unsaved proposal. Try an editable example, return via Edit answers, and check the original prompt. Guide me works with an empty prompt or continues from a filled one. Upload SOP expands the file picker. Check Skills and related work and Refine steps with AI are collapsed until opened. Avoid paid requests. Check both themes and phone width.
