# Argov Studio: Engineering Principles (permanent)

Principles: **Simplicity · Reusability · Responsibility and Accountability · Security · Scalability · Portability.**
Every change maps to a pillar (BUILD, CONNECT, OPERATE, GOVERN) or a shared service. Review existing components before creating new ones.

## Rules
1. **One home per capability.** Shared services are authentication, authorization, asset registry, versioning, approval engine, governance engine, execution engine, provider adapters, metering, entitlements, notifications, audit, data access, errors and validation. Routes call these services and never re-implement them.
2. **Single responsibility.** Routes are thin adapters. Business rules live in `core/`, and persistence only in `core/db.py`.
3. **Backend enforcement.** The UI may hide things, but only the server decides. Governance runs in every mode.
4. **Secure by default.** No secrets in the frontend, Git, logs, audit or reusable assets. Same-origin plus JSON checks on mutations. Deny when unsure.
5. **No breaking propagation.** Versions are immutable, dependents are pinned, and upgrades are opt-in.
6. **Simple for users.** Advanced settings are hidden until needed. Plain language with actionable errors. The existing design tokens, components and typography are preserved.
7. **No unnecessary complexity.** A modular monolith, with no microservices until measured need.
8. **Portable.** Database, identity and AI provider each sit behind an interface. Exports use open formats.
9. **Verified, not claimed.** Each stage ships automated tests plus evidence. Nothing is reported as working without a test.

## Current duplication and safe-reuse opportunities (Stage 22A review)
| # | Duplication found | Risk | Safe consolidation | When |
|---|---|---|---|---|
| 1 | Authorization checks are spread across `routes/studio.py` (`load_org`, role checks), `routes/governance.py` (`owner_only`, `tenant`) and `core/admin_mfa.py` | Inconsistent rules | One `core/authz.py` (tenant, role, platform-role, entitlement) used by all routes | With the governance corrections |
| 2 | Two audit streams: `audit_log` (admin and org events) and `execution_audit` (runs) | Fragmented evidence | Keep both collections, behind one `core/audit.py` API with shared fields and redaction | Governance corrections |
| 3 | Two rate-limit mechanisms: the ledger `window` (AI per minute) and the `rate_limits` collection (requests, MFA) | Drift | One limiter service, with the ledger keeping budgets only | Governance corrections |
| 4 | Two quota systems: `organizations.limit/used` (monthly calls) and meter policies (budget, tokens, credits) | Confusing limits | One entitlement and quota service fed by the plan | Stage 22B billing port |
| 5 | Two "published" sources: agent config `published` and the registry `lifecycle_status` | Conflicting state | The registry is the source of truth. The UI flag is derived | Asset registry R1 |
| 6 | `agent_registry` is agent-only, while the requirement covers 15 asset types | Rework later | Make the agent registry the first type of the generic `assets` registry | **Recommended: within the governance corrections** (avoids rebuilding twice) |
| 7 | Tool permissions are held in the browser (`tools.js` Disabled/Ask/Allow) and in server governance | Browser-side bypass | Server-side tool grants as assets. The browser setting becomes a display of them | Governance corrections |
| 8 | Templates in three places: built-in (`studio.js`), marketplace starters (`market-schema.js`) and launch templates | Divergent content | All become `assets` with `certified=true` in the Argov Certified library | R3 |
| 9 | Skills: built-in list (`extensions.js`) and `custom_skills` | Two models | Skill assets with version history | R2 |
| 10 | Request guards (origin, JSON, UUID, body size) are repeated in each route | Missed checks | Shared FastAPI dependencies | Governance corrections |
| 11 | Original Node meter and tenant logic sit beside the Python port | Intended during migration | Keep Node as the parity reference until the Stage 22B port completes, then archive it | 22B end |
