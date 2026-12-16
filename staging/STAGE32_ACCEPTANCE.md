# Stage 32 · Studio navigation and acceptance

The landing page remains Dashboard. Desktop uses grouped navigation and screens up to 760 px use the expandable menu. Existing hash routes remain available. Open Quick guide for the steps from a reusable agent to a governed workflow.

| Area | Destinations |
| --- | --- |
| Build | Agents, creation, templates, workflows, teams, Asset Library and skills |
| Connect | Documents, apps, integrations, tools |
| Operate | Operations and alerts, activity, analytics, AI usage and costs, memory |
| Govern | Governance, security and privacy |
| Workspace | Organizations, billing, account, settings, elevated administration, guide and support |

Owners have operational controls. Editors retain authoring. Viewers get a read-only catalog and workspace, governance inventory, privacy and help links. They do not receive other members' private activity. Server permissions remain authoritative. The administration entry requires MFA elevation. Workspace links to Governance and Operations preserve the organization query.

The staging marketplace destination now presents the starter collection. No purchases, vendor services or marketplace certification are implied. The legacy white-label management link is excluded while that API is unavailable. Existing branding remains in place. Quick guide replaces the unimplemented manual link. Document upload is primary and the older text source interface is folded into a disclosure.

## Local checks

Use disposable MongoDB, a synthetic identity and the local server on 127.0.0.1:28923. Run tests/navigation_browser.cjs with Playwright to check creation, cloud persistence, 21 pages at 390, 820 and 1366 px, horizontal overflow, error responses and script exceptions. tests/roles_browser.cjs requires a separate loopback fixture that maps test-role to a synthetic email of the form editor@example.invalid and defaults to owner. Never install identity overrides in a shared deployment.

Repeat the runtime, library, models, knowledge, routing, connections, reviews, operations and tenants browser scripts under their individual staging fixtures, followed by pytest -n0 tests. The React panel checks use isolated components. These tests do not verify live Clerk, production capacity or physical devices.

## Hosted acceptance still required

1. Import the exact candidate on emergent-staging. Preserve hosted data, secrets and sign-in configuration. Keep payment collection disabled.
2. Use real test sign-ins for Owner, Editor and Viewer. Check organization continuity across Studio, Governance, Operations and back. Check the phone menu on Android.
3. Verify independent approval and attribution, a paused route, a saved skill and document, customer limits, dashboard reports and a reversible test incident.
4. Verify administrator MFA separately. Compare the deployed SHA with the GitHub candidate and run the deployment checks. Obtain hosting region, backup recovery and capacity evidence before launch. Confirm live connectors separately with approved test accounts.
5. Record screenshots and actual results against this commit. Do not publish on the basis of local tests alone.
