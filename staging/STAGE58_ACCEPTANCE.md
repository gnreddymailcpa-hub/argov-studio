# Stage 58A–E · Combined staging handoff

Import only emergent/ from the commit containing this updated pilot manifest. Preserve local evidence, environment, credentials, database and platform exclusions. Match all 219 application files using the pilot checker. No test-file edits should be needed. Record the exact imported commit and manifest revision separately.

## Browser checks

Use synthetic organizations and independent test accounts. Repeat on desktop and at 390 px.

1. Follow STAGE58B_ACCEPTANCE.md. Verify old Templates links (#p3) open the catalogue under Create Agent. The sidebar has one creation entry.
2. For an Owner or Editor with a saved agent and no workflows, check Workflows opens the planner. Select Priority routing, then Preview plan. Changing text invalidates the result. Cancel and reload without creating a workflow. Confirm only Save as workflow persists a proposed plan. New workflow and Save sample workflow create editable workflows directly. Check Reuse saved steps and resume after independent approval. Dismiss Plan with AI and verify no AI request.
3. In an empty team list, type an objective, create the team and reload. Preview handoffs without calling AI. Verify direct and reviewed runs remain distinct. Dismiss paid confirmations. Never enable simulated models on the shared preview.
4. In Govern → Review inbox, verify the organization follows Open approvals and Review inbox back to Studio. Check workspace switching and direct #p22 access. Viewers and personal workspaces must not see this inbox. Verify the existing read-only governance journey. Team approval releases text only. Workflow approval still requires resuming the original run.
5. Record test results and screenshots. Carry forward the isolated model and environment checks from STAGE58A_AUDIT.md. A seeded ticket or intercepted browser response cannot establish end-to-end AI acceptance.

## Local checks

Run designer52.cjs, planner55.cjs and team57.cjs from staging/pilot with synthetic backend settings and Playwright. inbox58.cjs also requires esbuild, React and React DOM. It mounts the Governance page using synthetic authentication and service responses. The navigation_browser.cjs harness requires a separate loopback server and disposable database.
