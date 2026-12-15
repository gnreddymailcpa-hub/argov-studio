# Argov Studio — Stage 21 Assessment (v1.9.1)

Source: `gnreddymailcpa-hub/argov-studio`, branch `main`, commit `c02db037f15266e1aab4278104e53779a09322cf` (2 commits total).
Imported read-only into `/app/argov-studio` (unchanged copy). `main` not touched. No code changed, nothing deployed.
Regression evidence: `npm test` ran on Node 24.19 and passed all 20 suites (exit 0). Log: `/app/memory/stage21_regression_tests.log`.

---

## 1. Existing architecture

| Layer | Implementation |
|---|---|
| Runtime | Node 24, zero npm dependencies. `build.mjs` concatenates ~20 browser scripts into one inline `<script>` (CSP sha256 hash) and ~17 server modules into `dist/server/index.js`, a Cloudflare-Worker-style `fetch(req, env)` handler |
| Origin | Written first as a **ChatGPT Site / Cloudflare Worker** (identity from `oai-authenticated-user-id/email` headers, R2-style `env.BUCKET`). `ops/runtime.mjs` adapts it to a single Node server |
| Frontend | Vanilla JS DOM SPA (`index.html` + `brand.css` + 20 scripts, ~3,000 lines), hash routing (`#p0`–`#p20`), plus `welcome.html` (website, onboarding, support desk) |
| Identity | **No own authentication.** Relies on Cloudflare Access JWT (RS256, verified in `ops/access.mjs`), mapped to the ChatGPT-style headers. Platform owner = `ARGOV_ADMIN_EMAIL`, pinned to first matching UID |
| Storage | `ops/store.mjs`: SQLite (`node:sqlite`, WAL), **one key-value table** `objects(key, value JSON, etag, metadata)` with optimistic concurrency (etag compare-and-swap). All domain data is JSON documents under key prefixes (`accounts/{uid}/studio.json`, `organizations/{id}`, `memberships/…`, `meter/…`, `platform/…`) |
| Workspace model | Each user's or organization's whole workspace (agents, workflows, teams, docs, skills, logs) is **one JSON blob**, up to 8–32 MB, saved in full on every change |
| AI | Server proxy `/api/run` → OpenAI Responses API, **hard-coded `gpt-4.1-mini`**. Key = the user's session key (BYOK, tab memory) or server `OPENAI_API_KEY` |
| Ops | Docker + Compose (read-only, non-root), Cloudflare Tunnel, hourly/daily SQLite snapshots (14 kept), AES-256-GCM encrypted backup/restore scripts, monitor, incidents, maintenance mode, capacity benchmark |

## 2. Feature inventory: functional, partial, simulated or missing

Legend: ✅ works · 🟡 partial · 🧪 simulated or sandbox only · ❌ missing

| Required capability | Status | Evidence and notes |
|---|---|---|
| Public website | 🟡 | `/welcome` exists but sits **behind the identity gate**. No public marketing site |
| Registration and onboarding | 🟡 | Profile registration plus a template wizard for already-authenticated users. Not real sign-up |
| Authentication and password recovery | ❌ | Delegated to Cloudflare Access. No passwords, no reset, no sessions of its own |
| Multi-tenant organizations | ✅ | `tenant.mjs`: create, invite codes (7-day expiry), seats, suspension, monthly request caps |
| RBAC | 🟡 | Owner/Editor/Viewer per org, platform owner, support staff. No custom roles or fine-grained permissions |
| User dashboard | ✅ | Agent metrics (all, published, draft) |
| Visual agent builder | ✅ | Name, goal, tone, ordered steps (drag-and-drop), notes, review flag, AI step generation |
| Drag-and-drop workflow builder | 🟡 | `flows.js`: steps for text, if-contains branch, approval, AI, local tool, REST/MCP and team. Vertical list editor (no node canvas). **Runs in the browser only**. Schedules run only while the tab is open |
| Agent templates | ✅ | 4 built-in templates plus marketplace starters |
| Agent skills | ✅ | 20 built-in plus custom skills, injected into the prompt |
| Tools and function calling | 🟡 | 5 local JS tools (calculator, stats, counter, JSON, note search) with Disabled/Ask/Allow permissions. OpenAI function calling, up to 3 rounds |
| MCP client | 🟡 | Streamable HTTP client **in the browser** (CORS-limited), tokens held in tab memory |
| MCP server | ❌ | Not present |
| Knowledge base and ingestion | 🟡 | Paste text or .txt/.md files up to 40 KB, **copied into agent notes**. No PDF/DOCX, chunking or file storage |
| RAG | ❌ | "Knowledge search" is an exact substring match. No embeddings or vector store |
| Agent memory | 🟡 | User-approved context plus recall of the last 12 messages |
| Multi-agent orchestration | 🟡 | Teams (manager, specialists, reviewer), sequential or parallel, run from the browser |
| Testing playground | ✅ | Test chat, workflow check without a key, sample flow |
| Agent versioning | 🟡 | One published snapshot per agent. No version history, diff or rollback |
| Publishing and deployment | 🟡 | "Publish" is an in-app runnable snapshot. No external endpoint, embed widget or channel |
| API endpoints and webhooks for agents | ❌ | No public agent API, API keys, inbound webhooks or async jobs |
| Execution history and debugging | 🟡 | Metadata only (no inputs or outputs). Last 500 events and 30 runs, stored in the workspace blob |
| Analytics and reporting | 🟡 | Request success and failure counts, AI cost ledger, launch and onboarding reports |
| Multiple AI providers | ❌ | OpenAI only, single model |
| Admin-configurable models and pricing | 🟡 | Admin sets token prices and markup. Model is fixed |
| Secure credential management | 🟡 | Server keys in env (good). User keys and integration tokens are pasted per session. No encrypted credential vault |
| Token tracking and cost calculation | ✅ | `meter.mjs`: input, cached and output tokens, nanodollar accounting, holds, markup |
| Quotas and budget controls | ✅ | Monthly budget, token limits, credits, thresholds, concurrent-hold protection |
| Provider fallback | ❌ | — |
| Rate limits | 🟡 | In-memory per-process (180 writes and 480 reads per minute per identity) plus an AI per-minute policy. Lost on restart. Single instance only |
| Integration framework | 🟡 | Google Gmail, Calendar, Drive and Sheets, Slack and WhatsApp proxied by the server, **but the user pastes a raw OAuth access token**. No OAuth flow. Admin can set each to off, read or write per org (default off ✅) |
| Microsoft 365, CRM, databases | ❌ | Not present |
| Subscription plans and enterprise | 🧪 | Plans with caps, Agency/Enterprise. Paid access is a prepaid month or year. Every plan grants identical access |
| Free trials and coupons | 🧪 | Trial days and coupon codes in sandbox billing |
| Usage billing and credits | 🧪 | Credit packs and sandbox invoices |
| Invoices | 🧪 | Sandbox invoice records. No PDF or tax-compliant invoice |
| Payment gateways | 🧪 | Stripe and Razorpay **test keys only**. Live mode gated by `ARGOV_LIVE_APPROVAL=APPROVED` plus a typed approval. No webhooks, renewals, refunds or disputes ✅ (gates intact) |
| Marketplace and revenue share | 🧪 | Private catalog, approval, ratings and commissions. Premium purchases are simulated |
| White-label | ✅ | Per-org name, colour, logo, agency reseller model |
| Super Admin | ✅ | Orgs, plans, costs, providers, deployment center, operations, launch center, legal, website, activation |
| Audit logging | 🟡 | Bounded (200 security events, 200 per org). Not immutable |
| Encryption | 🟡 | Encrypted backups (AES-256-GCM, PBKDF2 600k). At-rest relies on disk. No field-level encryption |
| Backup and recovery | ✅ (for SQLite) | Snapshots, encrypted archives, restore hold. **Not applicable to a managed database** |
| Support desk and legal/privacy | ✅ | Tickets, SLAs, ratings, privacy requests, legal draft publishing (extra value beyond the brief) |

**Misleading or simulated items to label clearly in the UI:** website sample playground (scripted), premium marketplace purchases, sandbox billing, Deployment Center wording tied to Cloudflare and Docker, and the `/signout-with-chatgpt` route and `chatgpt.com` frame-ancestor references.

## 3. Frontend and backend gap summary

**Backend gaps (priority order)**
1. Own identity: sign-up, login, sessions, password reset, email verification, replacing Cloudflare Access and ChatGPT headers
2. Normalized persistence instead of the single JSON blob per workspace (agents, versions, flows, runs, docs and chunks, credentials, usage events, invoices)
3. Server-side execution engine: chat, workflows, teams, tools and scheduled runs, with run logs including inputs and outputs (redacted)
4. Multiple providers (OpenAI, Anthropic, Gemini), model registry, fallback chain, per-provider pricing
5. RAG: PDF/DOCX/TXT ingestion, file storage, chunking, embeddings, vector search
6. Public agent API (API keys), inbound and outbound webhooks, embeddable chat widget
7. Persistent rate limiting, immutable audit log, encrypted credential vault
8. OAuth integration flows (Google, Microsoft, Slack), MCP server endpoint
9. Billing: webhooks, renewals, usage-based invoices (still sandbox and disabled)

**Frontend gaps:** keep the existing vanilla UI. Add login, sign-up and reset screens, provider and model pickers, a document upload UI, version history, API key and webhook pages, and run detail views. Swap browser-side `fetch` execution for server endpoints. Label every unavailable action.

## 4. Platform compatibility (critical)

Confirmed with Emergent support:
- Deployable backends on Emergent: **Python FastAPI** (with React frontend) or Next.js. **A standalone Node 24 + `node:sqlite` server is not a supported deployment stack**, and local disk is not a persistence guarantee.
- The built-in database is **MongoDB**. Preview runs a local instance. Production is **MongoDB Atlas**, auto-provisioned on first deploy and **persistent across restarts and redeploys**.
- Backups: no confirmed automatic point-in-time restore on the shared cluster. Export is per collection (JSON) from the Database Manager. `mongodump` from outside is blocked (network allowlist). An optional dedicated cluster (2 vCPU, 2 GB, 10 GB, plus a backup node) costs 400 credits per month.
- External DBs are allowed: Supabase/PostgreSQL via secrets, or your own Atlas via `MONGO_URL` (allowlisting Emergent egress IPs).

**Implication:** to stage on Emergent, the server modules (~1,900 dense lines across `*.mjs`) must be **ported to FastAPI**, keeping the exact API contracts (`/api/workspace`, `/api/organizations`, `/api/run`, `/api/billing` and others) so the existing browser UI runs **unchanged**. The UI is served as static assets from the React shell. This is a port, not a rebuild. Business rules, messages and limits are carried over one for one.

Alternative (no port): keep Node and deploy with the repo's own Docker plus Cloudflare tooling on an Argov-owned server. Emergent would then only develop and push code; staging would not run on Emergent.

## 5. Database recommendation (built-in, portable)

- **MongoDB with a repository layer:** one Python module per aggregate. No Mongo-specific calls outside it, so a later PostgreSQL swap only touches that layer.
- Normalized collections, each with `org_id` or `owner_id` plus indexes: `users, sessions, organizations, memberships, invites, agents, agent_versions, workflows, workflow_runs, teams, team_runs, skills, tools, integrations, credentials (encrypted), documents, chunks (embedding vector), conversations, messages, memory, usage_events, ledgers, plans, subscriptions, invoices, coupons, marketplace_items, purchases, audit_log, feature_flags, platform_settings, support_tickets, legal_docs`.
- Optimistic concurrency kept through a `version` field (mirrors today's etag CAS). Unique indexes and JSON-schema validation act as constraints.
- **Vector search:** store embeddings in `chunks` and compute cosine similarity in-app for staging volumes (enough for thousands of chunks per tenant). Plan Supabase pgvector or Atlas Vector Search for production scale.
- **Migration from SQLite:** a one-way import script reads `objects` key prefixes from a v1.9.1 `argov.sqlite` or backup, splits each workspace blob into normalized records, and does a dry run with a count report. Non-destructive: the source file is never modified.
- Also provide SQL DDL (PostgreSQL schema plus pgvector) alongside, as the documented future migration target.
- Backups: scheduled JSON export of every collection to object storage, plus a restore script. A dedicated cluster is optional (paid, so it needs your approval).

## 6. UI/UX preservation

Brand tokens to preserve exactly: purple `#6038e8`, blue `#2563eb`, ink `#111a33`, canvas `#f5f6fb`, dark sidebar `#0b1020`, the gradient brand mark, `Inter, system-ui` typography, light and dark themes, the 3-group sidebar (Studio, Resources, Manage) with 21 pages, hero gradient and card grid. Plan: reuse `index.html`, `brand.css` and all browser scripts verbatim. Only add new pages using the same `el()`/`section` patterns. No React rewrite. Risk: low, as long as the API contracts are preserved.

## 7. Security and multi-tenancy assessment

Strengths: org membership checked server-side on every scoped call, Viewer write blocks, owner UID pinning, origin plus content-type checks on mutations, strict CSP with a script hash, size limits, no secrets in the frontend, live payments double-gated, maintenance mode, 20 regression suites.
Weaknesses: identity fully external; workspace blob means editors share everything; in-memory rate limits; bounded and mutable audit; tokens pasted by users; browser-side REST and MCP calls (CORS, token exposure in the tab); no encryption of stored credentials; no MFA of its own.
Stage plan: managed or hashed-password auth with httpOnly sessions, tenant guard dependency on every route, encrypted credential vault (Fernet key in env), Mongo-backed rate limits, append-only audit log, and all tests re-run as Python API tests.

## 8. External integration readiness

| Integration | Today | Path |
|---|---|---|
| Google Workspace (Gmail, Calendar, Drive, Sheets) | Server proxy, pasted token | Proper OAuth app (Argov's Google Cloud client) needed for end users. Disabled until configured |
| Microsoft 365 | None | OAuth (Azure app registration). Disabled until configured |
| Slack | Pasted bot token | Slack app OAuth. Disabled until configured |
| WhatsApp | Meta token, phone ID | Meta Business credentials. Disabled until configured |
| CRM, databases | None | Generic REST, API key and webhook connectors plus MCP, server-side |
| MCP | Browser client | Server-side client plus an Argov MCP server endpoint per agent |
| Stripe, Razorpay | Sandbox | Kept **disabled and sandbox-only** until Argov approves |
| Email (alerts, support, password reset) | Resend (optional) | Emergent-managed email (no key) or Argov's Resend |

## 9. Staging infrastructure requirements

- Emergent deployment: FastAPI + static UI + Atlas MongoDB. Launch tier recommended (0.25 to 0.5 vCPU, 1 to 2 GB)
- Secrets: session and encryption keys (generated), LLM access (Emergent Universal Key or Argov's provider keys), optional `STRIPE_TEST_SECRET` and `RAZORPAY_TEST_*`, email
- Synthetic seed data only (demo orgs, users and agents), with an admin email you nominate (no seeded admin password)
- Object storage for uploaded documents (Emergent Object Storage)
- Scheduled jobs (backups, scheduled workflows) via platform cron

## 10. Stage-wise roadmap (each stage independently verified)

| Stage | Deliverable | Verification |
|---|---|---|
| 22 | Create the `emergent-staging` branch. FastAPI skeleton, storage repository layer (Mongo), port of the workspace, organization, tenant and security core with identical contracts. Serve the existing UI unchanged | Port of the JS regression cases to pytest. UI screenshots match |
| 23 | Authentication (sign-up, login, reset, sessions), admin nomination, RBAC guard, audit log, rate limits | Tenant isolation and role tests |
| 24 | Normalized data model plus SQLite import tool plus PostgreSQL DDL doc | Import dry run on synthetic `argov.sqlite`. Restart persistence test |
| 25 | Server-side AI: multiple providers, model registry, fallback, metering and quotas ported | Token and cost tests. Live call through the Universal Key |
| 26 | Server-side workflow, team and tool execution, run history, scheduled runs | Execution tests |
| 27 | Knowledge base: upload PDF/DOCX/TXT, chunking, embeddings, RAG retrieval | Retrieval accuracy tests |
| 28 | Agent versions, publish, public API keys, webhooks, embed widget, MCP server | API and webhook tests |
| 29 | Integration framework (OAuth, API key, webhook, MCP), all disabled until configured | Config-gate tests |
| 30 | Billing port (sandbox only), marketplace, white-label, super admin completion | Sandbox billing tests. Live gate test |
| 31 | Staging deployment, persistence across redeploy, backups and export, docs set (architecture, API, admin and user manuals, recovery, costs) | Full testing-agent run plus evidence pack |

## 11. Cost estimates (approximate, not quotes)

Development (Emergent credits, 5 credits ≈ US$1). Ranges depend on revisions:
- Stage 22 to 24 (port, auth, data): ~1,000 to 1,750 credits
- Stage 25 to 28 (AI, execution, RAG, API): ~1,250 to 2,000 credits
- Stage 29 to 31 (integrations, billing, deploy, docs): ~750 to 1,500 credits
- **Total ≈ 3,000 to 5,250 credits (≈ US$600 to 1,050)**

Recurring hosting (credits per month, US pricing): Starter 50 · **Launch 125 (recommended for staging)** · Grow 225 · Scale 450. Optional dedicated DB +400 per month. AI usage is billed separately (Universal Key balance or Argov's provider accounts). OAuth apps, Stripe and Meta accounts are free to create but are Argov's responsibility.

## 12. Risks, dependencies and blockers

1. **Stack port required** for Emergent hosting (Node server not deployable). Risk: behavioural drift. Mitigation: contract-level tests ported first.
2. Built-in Mongo instead of the preferred PostgreSQL. Mitigation: repository layer plus DDL. Supabase is possible later with your keys.
3. No confirmed point-in-time restore on the shared DB. Mitigation: scheduled exports. Dedicated cluster is paid and needs your approval.
4. The existing SQLite backup, encryption, Deployment Center and Cloudflare tooling becomes N/A on Emergent. It needs relabeling, while being kept in `main` for self-hosting.
5. OAuth integrations need Argov-owned developer apps (Google, Microsoft, Slack, Meta).
6. Payments stay disabled. Live use needs Argov merchant credentials plus written approval.
7. Legal review, penetration testing and DPDP/GDPR sign-off are outside engineering scope.
8. GitHub: the connected account has full `repo` scope across your repositories (a GitHub OAuth limitation). Only `argov-studio` is read. Branch creation waits for your approval.

## Decisions needed before Stage 22
- Approve the FastAPI port on Emergent (recommended) **or** keep Node and self-host.
- Approve creating the `emergent-staging` branch from `main`.
- Nominate the Super Admin email(s).
- Sign-in method: Emergent-managed (email, password and Google, with reset) or a custom email and password.
- AI access for staging: Emergent Universal Key, or Argov's own OpenAI, Anthropic or Gemini keys.
