# Stage 22A: technical report (Argov Studio staging)

## Architecture
- **Frontend:** the original 1.9.1 browser UI (`backend/studio_ui/`, copied verbatim from `main`) is served unchanged at `/api/studio` with its original CSP script hash. A thin React shell (`frontend/`) provides the Clerk sign-in and sign-up pages, the Super Admin MFA page, the STAGING banner and sign-out, and hosts the Studio in a same-origin frame.
- **Backend:** FastAPI (`backend/`). `routes/studio.py` ports the Worker routes used in this flow with the same paths, status codes and JSON shapes. `core/meter.py` ports `meter.mjs`.
- **Identity:** `core/identity.py` is a replaceable `IdentityProvider` interface (currently Clerk). Routes depend only on `Identity`.
- **Original Node source:** kept untouched at the repository root of `emergent-staging`.

## Ported vs unavailable routes
| Route | Status |
|---|---|
| /api/workspace (personal and `?org=`) GET/PUT, /api/organizations GET/POST (create, list, info, limits, invite, join, revoke, remove, role), /api/run, /api/status, /api/costs | Ported. Contract tested against Node |
| /api/me, /api/admin-security/* | New (identity and MFA) |
| billing, market, cost-admin, providers, admin, deployment, operations, launch, manual, activation, access, support, enterprise, website, legal, security, external-check | **HTTP 501, "Unavailable in the Stage 22A staging build"**. The UI shows that message |

Intentional differences from Node:
1. A user-supplied OpenAI key is rejected with 403 (the managed staging key only).
2. `release` is omitted for admins.
3. Cost-admin owner fields need an MFA-verified admin.
4. Identity comes from Clerk instead of Cloudflare Access.

## Collections (MongoDB, JSON-schema validated, strict)
| Collection | Key / unique indexes | Purpose |
|---|---|---|
| users | user_id (unique), email | Profile mirror (email, verified, env, platform_role) for portability |
| organizations | org_id (unique) | Tenant record, plan, limits, monthly usage |
| memberships | (org_id, user_id) unique, user_id | Role: Owner, Editor or Viewer |
| invites | (org_id, email) unique, TTL expires_at | Hashed invite codes, 7-day expiry |
| workspaces | workspace_id unique (`person-<uid>` or `org-<id>`) | Version (compare-and-swap), prefs |
| agents | (workspace_id, position) unique, org_id | One row per agent (name, goal, published, full config) |
| knowledge_docs, teams, custom_skills, activity_events, tool_logs | (workspace_id, position) unique | Workspace lists, one collection each |
| usage_ledgers | scope unique | Policy, monthly periods, pending holds |
| usage_events | event_id unique, (scope, time) | Each AI call: tokens, cost in nanodollars, state |
| audit_log | event_id unique, (scope, time) | Append-only admin and org events |
| admin_mfa | user_id unique | Fernet-encrypted TOTP secret, SHA-256 recovery code hashes |
| platform_settings | key unique | Pricing and future settings |
| rate_limits | key unique, TTL | Persistent per-identity request and MFA attempt counters |

Tenant isolation: every organization read or write first loads the membership server-side. The workspace id is derived from the verified identity or membership, never taken from the client.

## Authentication
- Clerk (Emergent-managed): email and password with email verification, Google, password reset (Clerk "Forgot password"), and Clerk-managed sessions (short-lived JWT, verified against JWKS).
- Studio refuses accounts whose primary email is unverified (403).
- **Super Admin:**
  - Granted only when the verified email matches `SUPER_ADMIN_EMAIL`. The first user gets no special rights.
  - Admin powers also need an MFA elevation cookie: httpOnly, Secure, SameSite=Strict, 8 hours, bound to the Clerk session.
  - The cookie is issued after a TOTP code or a single-use recovery code.
  - 5 failed codes lock verification for 15 minutes.
  - Every step is written to `audit_log`.
  - Lost both factors: run `scripts/reset_admin_mfa.py` after out-of-band verification (audited).
- Additional admins: put a comma-separated list in `SUPER_ADMIN_EMAIL` (each must verify and enrol MFA). An in-app role-management UI is Stage 22B.
- Portability: users are mirrored in `users`. Clerk user export and Clerk-native MFA are **not confirmed** by Emergent support. Passwords cannot be migrated (users reset them).

## AI usage and cap
- Model: `gpt-4.1-mini` (unchanged from 1.9.1) through the Emergent Universal Key, behind `MODEL` in `routes/studio.py`.
- Server-side cap: `STAGING_AI_BUDGET_USD=5`. Each request reserves its maximum estimated cost first and is refused with 402 if recorded spend plus the reservation would exceed $5.
- Spend is computed at the configured list rates ($0.40, $0.10 and $1.60 per million tokens). Universal Key billing can differ slightly. Your Emergent balance is the authoritative figure.

## Operations scripts (`backend/scripts/`)
- **`backup.py`:** gzip JSON per collection, plus a manifest with counts and SHA-256.
- **`restore.py`:** verifies checksums first and restores into a separate database by default. It refuses a non-empty target without `--force`.
- **`integrity_check.py`:** checks referential links, that each org has an Owner and a workspace, that no rows are orphaned, and validator compliance.
- **`import_sqlite.py`:** one-way, read-only migration from a 1.9.1 `argov.sqlite`. Dry run by default, with uid mapping.

## Future PostgreSQL migration
All database access lives in `core/db.py`, so a port swaps only that layer. Collection-to-table mapping:
- **One table per collection**, with the same unique keys as primary or unique constraints.
- **Foreign keys:** memberships.org_id → organizations, agents.workspace_id → workspaces.
- **JSONB columns:** agents.config, workspaces.prefs, usage_ledgers.policy, usage_ledgers.periods.
- **Compare-and-swap:** `UPDATE … WHERE version = $1`.
- **pgvector:** a `chunks(embedding vector)` table is reserved for the RAG stage.
- **Data move:** `backup.py` output, then a loader script (Stage 22B), then `integrity_check`-style SQL checks.

## Milestone 2: governance corrections, centralized authorization, R1 and the publishing status
- **Central authorization (`core/authz.py`):** tenant resolution, membership, roles, the staging fallback approver and approver eligibility. `routes/studio.py` and `routes/governance_api.py` both use it.
- **R1 asset registry (`core/assets.py`, collection `assets`):**
  - 16 asset types are defined. Only `agent` is enabled.
  - Agent IDs are immutable and are returned to the browser on save (`ids`). Studio sends `agentId` on every run (small invisible change in cloud.js, tools.js, flows.js and teams.js).
  - Display names are never used for authorization.
- **Migration from `agent_registry` to `assets`:**
  - Idempotent and keeps the same IDs. The source is left untouched.
  - Runs at startup and through `scripts/migrate_r1.py`.
  - Integrity checks are extended to agent rows, assets and the migration.
  - Backup, restore and integrity check have been verified on the migrated data.
- **Execution checks (`core/governance.py`):**
  - Missing or unknown agent ID: DENY, including Team roles without an agent.
  - Builder (AI drafting): no tools allowed. Still checked for role, model, policy and budget.
  - Tools: only the agent's saved local tool permissions (`calculate`, `statistics`, `count_words`, `format_json`, `search_notes`) are released. Every external tool action is DENY.
  - Estimated cost is passed to cost policies.
- **Approvals:**
  - Each approval is bound to tenant, workspace, requesting user, agent ID and version, action, tool, a hash of the tool arguments, the input hash and the policy-version fingerprint, plus an expiry. Grants are single use and atomic.
  - Approving or rejecting needs an Owner who is not the requester. Rejecting needs a reason.
  - Personal workspaces, and single-owner orgs that are not on `STAGING_FALLBACK_APPROVAL_ORGS`, are blocked with an explanation of what to do.
  - On authorized synthetic orgs only, an MFA-verified Super Admin can act as the independent fallback approver.
- **Publishing status:** the asset's `lifecycle_status` is the only source of truth. A new or changed published snapshot goes through the publishing check first (high risk needs approval). It is recorded with `published_version`.
- **UI:** a `/governance` page in the shell (brand styles) with the agent inventory (search, ID, version, owner, organization, risk, lifecycle, operational status), Suspend and Resume with a reason and the responsible admin, per-agent audit history, an Approvals list (pending, approved, rejected, expired, with requester, agent and version, action, risk, time and reason), and the Super Admin fallback queue. The Studio sidebar is unchanged.
- **Frame embedding:** preview wrapper origins are allowed only when the instance is not live (`pk_test`). The live instance gets `frame-ancestors 'self'`.
