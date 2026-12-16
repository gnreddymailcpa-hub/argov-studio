# Stage 31 · Organization subscriptions and readiness

## Customer onboarding

Create an organization from Welcome. Open Billing inside that organization as its Owner to see the plan, monthly AI request consumption, seats including active invitations, the scheduling entitlement and onboarding steps. Personal workspaces retain separate policies. Billing is informational. No checkout, invoices, money collection or automated renewal is enabled.

New organizations start on Pilot with ten seats and 500 monthly AI requests. Existing organizations without contract ceilings keep at least their existing limits. Owners can set stricter caps in Organizations. Membership mutations and plan changes use the same organization lock. AI request slots are reserved atomically against both caps. Model calls count individually. The AI Costs budget, tokens, provider rules and governance remain additional checks.

## Platform administration

Verify Super Admin MFA in Admin security and open Manage tenant subscriptions. Select the organization by name and ID. Review seat commitments and usage. Assign Pilot, Team or Enterprise with explicit limits and background scheduling permission. Plan labels do not prescribe pricing or increase allowances automatically. Enter a reason and confirm. The page shows up to 50 recent changes. The platform audit records the action.

- Trial starts a 1–90 day period. Editing an existing trial preserves its end date. Expiry blocks access on the next organization request. An administrator may start a new trial or activate the contract.
- Suspension and cancellation block organization access while preserving data. Reactivation does not reset current-month usage or clear separate security suspensions.
- Seat reductions cannot displace members or unexpired invitations. A stricter Owner limit, including a zero AI limit, survives upgrades. Review it after changing plans.
- Disabling schedules prevents new schedules and stops dispatch at the next worker check. Resume paused jobs under Operations after re-enabling. Already dispatched requests are not recalled.
- No external billing provider or provider keys are required for this stage.

## Staging checks

Set ARGOV_RELEASE_SHA to the full candidate commit at deployment. After sign-in with MFA select Check deployment. The report verifies staging mode, identifier format, database connectivity and collections, maintenance state and elevated access. Compare the actual build to the configured identifier independently. This check does not establish production capacity, legal compliance, backup recoverability or payment readiness.

Run pytest -n0 tests on a disposable database. The Chromium tenant test requires the isolated synthetic harness with a test identity and an elevated administrator dependency override. Never enable this harness on a hosted environment. Repeat with separate real administrator and Owner sessions in staging. Verify trial expiry, suspension, tenant isolation, current-month usage retention, schedule restrictions and audit history before acceptance.
