# Argov Studio: SaaS Architecture

Status: Stage 22A. Sections marked **Implemented** exist in `emergent-staging`. Everything else is design, and each part is built only after approval.

## 1. Layers
```
Studio UI (1.9.1 vanilla JS, unchanged)  +  React shell (sign-in, MFA, STAGING banner)
        │ same-origin /api
FastAPI ─ routes/        thin HTTP adapters (studio, governance, admin-security)
        ─ core/identity  replaceable identity interface (Clerk today)                 [Implemented]
        ─ core/authz     tenant + role + platform-role decisions                       [Planned: consolidates checks now spread across routes]
        ─ core/governance policy decision point, approvals, execution audit            [Implemented: foundations]
        ─ core/meter     usage, cost, budgets, platform AI cap                         [Implemented]
        ─ core/assets    shared asset registry, versions, dependencies, grants         [Planned R1]
        ─ core/execution agent, team, workflow and tool runtime (server-side)          [Planned 22B]
        ─ core/providers AI provider adapters + model registry                         [Partial: one model]
        ─ core/db        the ONLY database access layer (MongoDB; PostgreSQL-ready)   [Implemented]
MongoDB (built-in). Object storage for files (planned). No microservices.
```

## 2. Tenancy model
- Tenant = an organization (`org-<id>`) or a personal workspace (`person-<uid>`). Every tenant-owned record carries `tenant_id` or `org_id`. **Implemented**
- Membership and role are always read server-side. The client never supplies a tenant or workspace id that is trusted. **Implemented**
- Roles today: Owner, Editor and Viewer, plus the platform Super Admin (verified email + MFA). Planned additions: Approver designation, Technical owner.
- Entitlements (plan → features and limits) are evaluated alongside authorization, by one function, before any action. Planned, and it replaces the overlapping `org.limit` and meter policy checks.

## 3. Reusable asset model (design)
One registry serves every asset type: agent, team, skill, tool, workflow, prompt, knowledge base, connector, MCP integration, model config, guardrail, policy, approval workflow, evaluation template, industry solution.

| Collection | Purpose | Key fields |
|---|---|---|
| `assets` | Identity and accountability | `asset_id` (immutable UUID), `type`, `tenant_id`, `workspace_id`, `name`, `creator`, `business_owner`, `technical_owner`, `approver`, `purpose`, `risk_class`, `autonomy_level`, `capabilities[]`, `data_scope`, `spend_limit_ref`, `lifecycle_status` (draft, in_review, approved, published, deprecated, suspended, retired), `review_frequency_days`, `last_review`, `next_review`, `current_version`, `license`, `certified` (bool), `source_asset_id` and `source_version` (lineage for duplicates) |
| `asset_versions` | Immutable snapshots | `asset_id`, `version` (semver), `change_type` (patch, minor, breaking), `content` (sanitized, never secrets), `content_hash`, `dependencies[]` pinned `{asset_id, version}`, `created_by`, `approved_by`, `approval_id` |
| `asset_dependencies` | Impact analysis | `from_asset@version` → `to_asset@version`, edge type (uses, calls, grounds-on) |
| `asset_grants` | Access and sharing | `asset_id`, grantee (user, org or public-marketplace), permission (use, duplicate, customize, manage), `granted_by`, expiry |
| `asset_usage` | Usage tracking | `asset_id`, version, tenant, execution_id, time. Aggregated from `execution_audit` |

**Reuse actions** (same three buttons everywhere):
- **USE:** run the shared asset pinned to a version. Permissions and governance are re-evaluated for the *using* tenant.
- **DUPLICATE:** a new `asset_id` with lineage. Content is copied *without* credentials, connector tokens, private knowledge content or privileged grants.
- **CUSTOMIZE:** duplicate, then a guided edit. The original is never modified.

**Change propagation:** dependents stay pinned. A breaking version never auto-upgrades. Impact analysis lists affected assets, and owners opt in.

**Import and export:** a signed JSON bundle (asset, versions, dependency manifest, no secrets). Import re-validates against the target tenant's policies and entitlements.

**Rollback:** promote a previous immutable version to current. This is audited, and dependents are unaffected.

**Libraries:** My Assets · Shared with Me · Organization Library · Argov Certified · Marketplace. Each is a filtered view over `assets` and `asset_grants`, not separate stores.

## 4. Accountability and publishing gate (design)
Publishing a consequential asset (risk ≥ limited, autonomy ≥ L1, or any external capability) requires business owner, technical owner, purpose, data scope, spend limit, a review date and an approval from an eligible approver who is not the requester. This is enforced by the governance engine, not the UI. Emergency suspension (owner, approver or Super Admin) applies instantly to every execution path. Responsibility transfer needs the new owner to accept, and it is audited. Retirement blocks execution and keeps the audit history.

## 5. Traceability
`execution_audit` records a single `execution_id` across agent → team member → workflow step → tool → model call, with asset id and version at each step. **Implemented** for agent, model and tool steps. Teams and workflows follow when execution moves server-side.

## 6. Portability
- All persistence goes through `core/db.py`, with documented PostgreSQL mappings.
- Identity sits behind `IdentityProvider`.
- AI providers sit behind adapters.
- Asset bundles are a portable exchange format.
