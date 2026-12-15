# Argov AI Governance: Stage 22A foundations (design for approval)

Status: **Stage 22A foundations implemented and tested.** §1–§4 are live in the backend: `core/governance.py`, `routes/governance.py`, `/api/run`. §5–§6 are plans. No certification or legal compliance is claimed.

Implemented API (owner-managed, backend-enforced, `?org=` for an organization, otherwise the personal workspace):
`GET /api/governance/agents` · `PATCH /api/governance/agents/{id}` (risk, autonomy, lifecycle, owner, suspend) · `GET|POST /api/governance/policies` · `PATCH /api/governance/policies/{id}` · `GET /api/governance/approvals` · `POST /api/governance/approvals/{id}` (an owner, never the requester. Personal workspaces need an MFA-verified Super Admin) · `GET /api/governance/audit`.
Defaults for new agents: risk `limited`, autonomy `L0`, lifecycle `draft` or `published`, approved model `openai:gpt-4.1-mini`. Agents saved before governance existed are registered automatically at startup.

## 1. Execution architecture: enforcement before every agent and tool step
```
Browser (unchanged Studio UI)
   │  POST /api/run {agent name, input, tools}. The agent is resolved by name in the workspace (duplicate names = DENY); no UI change was needed
   ▼
FastAPI ── Policy Enforcement Point (PEP), in routes/studio.py
   │   builds an ExecutionContext {org, user, role, agent_id, agent_version, model, tools, estimated_cost}
   ▼
core/governance.py ── Policy Decision Point (PDP)
   checks, in this order (first DENY stops evaluation):
   1 tenant isolation     the membership is loaded server-side
   2 user authorization   the role allows a run (Viewer = DENY)
   3 agent ownership      the agent belongs to this workspace and is registered in the inventory
   4 lifecycle/suspension suspended or retired = DENY. Draft = MONITOR
   5 approved model       the model is in the org's approved list in model_registry, else DENY
   6 spending limits      the existing meter holds plus the platform cap, else DENY
   7 org policies         rules matched on risk class, autonomy and tools
                          → ALLOW | DENY | REQUIRE_APPROVAL | MONITOR
   result: Decision {effect, reasons[], policy_ids[], obligations[]}
   ▼
effect = DENY             → 403 {error, decision}. No model call
effect = REQUIRE_APPROVAL → 202 {approval_id}. An approval_request is created and NOTHING executes.
                            It is re-checked on retry. Only an approved, unexpired, single-use grant
                            for the same agent version and input hash allows execution
effect = MONITOR / ALLOW  → model call. MONITOR adds a flagged audit record
   ▼
Tool-call gate: when the model returns a function call, the PDP runs again for that tool (tool permission
references) BEFORE the call is returned to the browser. A DENY or REQUIRE_APPROVAL outcome is never passed on.
   ▼
execution_audit: one record per decision and per model/tool step
```
Combining rule: DENY > REQUIRE_APPROVAL > MONITOR > ALLOW. Approval requests have no automatic "allow on timeout"; expiry means DENY.

Known gap to close in Stage 22B: external REST and MCP tools are still called from the browser in 1.9.1. The gate above controls whether a tool call is released, but true server-side enforcement needs those calls moved to the backend.

## 2. Agent governance record (`agent_registry`, the AI inventory, implemented in 22A)
| Field | Notes |
|---|---|
| agent_id (UUID, unique), org_id, workspace_id | Server-assigned. Stored inside the agent config as `agentId` so the UI round-trips it |
| agent_version (int), config_hash | Incremented when the config hash changes. Published snapshot version kept |
| business_owner (user_id/email) | Defaults to the creator. Owner-editable |
| risk_class | `minimal`, `limited`, `high` or `prohibited` (EU AI Act-style tiers. The classification is the customer's) |
| lifecycle_status | `draft`, `in_review`, `approved`, `published`, `suspended` or `retired` |
| autonomy_level | `L0 suggest`, `L1 act with approval`, `L2 act and notify` or `L3 autonomous` |
| approved_model_ids[], tool_permission_ids[], budget_ref, policy_ids[] | References to model_registry, tool permissions (existing Disabled/Ask/Allow), usage_ledgers and governance_policies |
| suspended (bool), suspended_reason, suspended_by, suspended_at | |
| created_at, updated_at, created_by, updated_by | |

## 3. Collections
**Implemented in 22A (minimum needed for enforcement):**
- `agent_registry`
- `model_registry`: model_id, provider, name, status, price refs, approved_for_orgs or global
- `governance_policies`: policy_id, org_id or platform, name, version, enabled, conditions (JSON rule), effect, priority
- `approval_requests`: approval_id, org_id, agent_id and version, requester, input hash, reason, status (pending, approved, denied, expired), approver, decided_at, expires_at. Single use
- `execution_audit`: see §4

**Designed only, with schemas documented for later stages:**
- `risk_assessments`: agent_id, method, likelihood, impact, controls, residual risk, reviewer, next review
- `guardrails`: id, type (input, output or tool), rule (PII, toxicity, topic, regex, LLM-judge), action
- `ai_evaluations`: agent_id and version, dataset, metrics, pass/fail thresholds, run evidence
- `ml_models`: non-LLM models, lineage, datasets, drift monitors
- `compliance_controls`: framework, control_id, mapping to evidence, owner, status
- `governance_incidents`: severity, linked executions, containment, root cause, closure
- `audit_evidence`: control_id, artefact reference, hash, collected_at, retention

All of them have `org_id` plus indexes, JSON-schema validation, and access only through `core/db.py` (portable to PostgreSQL).

## 4. Execution audit record (`execution_audit`, append-only)
`event_id, execution_id, step (decision, model or tool), org_id, user_id, agent_id, agent_version, model, tool_name, decision {effect, policy_ids, reasons}, input_tokens, output_tokens, cached_tokens, cost_nanousd, outcome (completed, denied, pending_approval, failed), latency_ms, timestamp`.
Never stored: passwords, API keys, OAuth tokens, prompt or response text (only an input SHA-256 for approval matching). The retention period is configurable per org.

## 5. Governance Center UI plan (future, existing design system)
- A new sidebar group "Govern", next to Studio, Resources and Manage, using the same `.nav` buttons, `section` cards, tables and badges.
- Pages: Overview, AI Inventory, Policies (no-code builder), Approvals queue, Risk, Guardrails, Evaluations, Incidents, Compliance and Reports.
- An agent page gains a "Governance" card showing risk, lifecycle, autonomy and owner.

## 6. Roadmap
| Stage | Scope |
|---|---|
| 22A+ (this addendum) | Inventory record, model registry, PDP with four outcomes, approval gate (API only), execution audit, suspension |
| G1 Agent governance | Lifecycle workflow, reviewer sign-off, version diff and rollback, governance card in the UI |
| G2 Human-in-the-loop | Approvals queue UI, email notifications, delegation, SLA expiry |
| G3 Policy builder | No-code conditions (risk, autonomy, tool, data class, cost, time) with simulation mode |
| G4 Guardrails | Input and output PII redaction, prompt-injection checks (OWASP LLM Top 10), tool allowlists, output filters |
| G5 Model and ML governance | Model approval, evaluations, drift, model cards, provider fallback policy |
| G6 Data governance | Data classification of knowledge sources, residency, retention, DSAR (GDPR and DPDP) |
| G7 Incidents and compliance | Incident workflow, control library mapped to ISO/IEC 42001, NIST AI RMF, EU AI Act, ISO 27001, SOC 2, evidence collection |
| G8 Reporting | Enterprise dashboards, exportable audit packs |

Alignment is a design goal only. Mappings are offered as customer aids and are not attestations.
