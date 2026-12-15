# PRD: Argov Studio (Argov Technologies)

## Original problem statement
Complete the existing commercial multi-tenant AI Agent Builder SaaS (repo gnreddymailcpa-hub/argov-studio, v1.9.1) and deploy a staging environment. Preserve branding, UI and business logic. Work on `emergent-staging` and never touch `main`. Payments stay disabled. Work in incremental, approved stages.

## Decisions
- Emergent staging on FastAPI + MongoDB. The original Node source is preserved.
- Clerk (Emergent-managed) sign-in, plus our own TOTP MFA for the Super Admin. SUPER_ADMIN_EMAIL=admin@argov.ai
- AI: Emergent key, gpt-4.1-mini, server-side $5 staging cap. Staging access restricted by STAGING_ALLOWED_EMAILS.
- Budget: 22A max 700 credits. Hosting up to 50 credits/month, publish only after approval of the test results.

## Done
- Stage 21 (Dec 2026): assessment in /app/memory/STAGE21_ASSESSMENT.md
- Stage 22A (Dec 2026):
  - Branch emergent-staging created (c02db03), then commit 66b93e3.
  - Original UI served unchanged at /api/studio inside the React shell.
  - Ported workspace, organizations, run, status and costs routes, with Node contract parity tests.
  - 16 validated Mongo collections.
  - Backup, restore, integrity check and SQLite import scripts.
  - MFA with recovery codes and lockout. Audit log.
  - Real AI run with token and cost metering. Tenant isolation. Restart persistence verified.

## Backlog
- P0: publish to staging (needs approval). Then verify persistence after redeploy.
- P0: open review findings:
  - Admin role revocation when SUPER_ADMIN_EMAIL changes
  - Server-side revocation of MFA elevation
  - Clerk session revocation check
  - Cost accounting for failed provider calls
  - Atomic restore
  - Full SQLite importer (meter and branding)
- P1 Stage 22B: port the remaining routes (billing sandbox, market, providers, admin, support, legal, security), admin role management UI, provider-independent model registry.
