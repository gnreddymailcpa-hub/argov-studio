# Argov Studio: Product Vision (permanent)

**BUILD. CONNECT. OPERATE. GOVERN.**

Every feature maps to exactly one pillar or to a shared platform service. A new feature that cannot be mapped is not started. Duplicates across modules are not allowed: one capability has one home, and other pillars link to it.

## Pillars
| Pillar | Owns |
|---|---|
| **BUILD** | Agents, agent teams, workflows, skills, templates, playground, no-code agent creation |
| **CONNECT** | Knowledge base, applications and integrations, tools, MCP servers, business data, APIs and webhooks |
| **OPERATE** | Deployment and publishing, execution, scheduling, monitoring, execution history, analytics, AI usage and costs, alerts |
| **GOVERN** | AI, agent, ML, model and data governance, policies, guardrails, approvals, risk, compliance, audit |
| Shared services | Marketplace, Settings, Help, Billing, Super Admin, Account, Organizations |

## UX principles (apply to every stage)
- Simple guided flow first. Advanced settings appear only when needed.
- Plain business language.
- Role-based navigation: Viewers see only what they can use, and Super Admin appears only after MFA.
- Contextual help, guided onboarding, secure defaults, natural-language agent creation, templates.
- Actionable errors that say what happened and what to do next.
- Works on desktop, tablet and mobile. Accessible and keyboard navigable.
- Governance enforcement is always on, in every mode, and on the backend.

## Agent creation: 5 steps
1. **Describe:** a plain-language goal, with AI drafting the steps (the existing "Create Agent" plus AI step generation)
2. **Connect:** knowledge, tools and integrations (the existing tool permissions and knowledge)
3. **Customize:** tone, steps, review, and governance defaults (risk, autonomy, owner)
4. **Test:** the playground (the existing test chat and workflow check)
5. **Publish:** governance checks, plus an approval when policy requires it

## Navigation mapping: current 1.9.1 pages to four pillars
Current 1.9.1 sidebar groups: STUDIO, RESOURCES, MANAGE. Design is unchanged: same sidebar, `.nav` buttons, cards, fonts, colours and themes. Only the group headings and order change.

| New sidebar group | Pages (current 1.9.1 page in brackets) | Change |
|---|---|---|
| (top) | Dashboard [Dashboard] | Gains 4 pillar summary cards |
| **BUILD** | My Agents [My Agents] · Create Agent [Create Agent, becomes the 5-step guide] · Templates [Templates] · Workflows [Workflows] · Teams [Teams] · Skills [Skills Library] | Regrouped |
| **CONNECT** | Knowledge [Knowledge Base] · Apps & Integrations [Integrations] · Tools & MCP [Tools Library] · APIs & Webhooks (new, Stage 28) | Regrouped, one new page |
| **OPERATE** | Activity [Execution History] · Analytics [Analytics] · AI Usage & Costs [AI Costs] · Memory [Memory] · Alerts (new) | Regrouped |
| **GOVERN** | Overview · AI Inventory · Policies · Approvals · Risk · Audit (all new, staged), plus the existing [Security & Privacy] moved here | New group |
| Shared (footer) | Marketplace [Marketplace] · Billing [Billing] · Organizations [Organizations] · Settings [Settings] · Account [Account] · Help (new) · Super Admin [Super Admin, after MFA only] | Regrouped |

Role-based visibility:
- **Viewer:** Dashboard, My Agents (read), Activity, Help.
- **Editor:** adds Build and Connect.
- **Owner:** adds Operate costs, Govern, Billing and Organizations.
- **Super Admin:** all, after MFA.

## Implementation roadmap (each step approved separately)
| Step | Scope | UI change |
|---|---|---|
| 22A | Governance enforcement foundations (backend only) | None |
| UX-1 | Regroup the sidebar into 4 pillars plus shared services, with role-based visibility | Group headings only |
| UX-2 | 5-step Create Agent guide on the existing builder, plus contextual help | New step header |
| UX-3 | Responsive and accessibility pass (tablet and mobile sidebar, focus order, ARIA labels) | Layout only |
| G1–G8 | Governance Center modules (see GOVERNANCE_ARCHITECTURE.md) | New Govern pages |
| 22B+ | Connect and Operate gaps (server-side tools, RAG, APIs and webhooks, scheduling, alerts) | New pages in their pillar |
