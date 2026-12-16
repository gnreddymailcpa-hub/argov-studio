# Stage 23 • Asset Library

Sync the reviewed emergent-staging commit into the preview and restart the backend. Keep existing secrets outside Git and use a disposable test workspace. No bulk import is required. Open Studio → Asset Library. Existing skills remain available for manual import.

## Acceptance walkthrough

1. Create a private skill, use it in a draft and wait for Cloud saved. Edit the skill and reload. Confirm the draft still uses v1. Select v2 explicitly and save.
2. Share one version with a member. Confirm a different member cannot browse the private version. Revoke direct access. Existing copies and saved drafts retain their content. Sharing into a workspace draft makes that content visible to workspace collaborators.
3. Submit a revision to the organization. Have another Owner review it. Verify that further edits stay private until approved. Check the dependent agents before withdrawing an asset. Withdrawal prevents new uses and preserves existing pins.
4. Restore a previous revision as a new version. To undo an agent update, select the desired version and save. Published agents require a separate publish.
5. Use a template to start an agent from its name, goal and steps. Configure connections and permissions separately.

## Verification

Run tests/test_stage22a.py with an isolated staging MongoDB. For tests/library_browser.cjs use Playwright with Chromium at /usr/bin/chromium in a disposable isolated environment. Serve the backend on 127.0.0.1 port 28923 against an empty test database with a synthetic signed-in identity provided by the local test harness. Run node tests/library_browser.cjs from backend. Never deploy a test identity override. The check uses 390 × 860 and 1366 × 900 browser viewports. It does not verify hosted authentication or physical devices.

## Scope

Skills and templates support up to 50 revisions each. Copies are independent. Skill text is reference material. Keep secrets out of all assets. Argov Certified has no certified inventory. Marketplace links to the existing screen. Commercial checkout, live external actions and hosting are outside this release.
