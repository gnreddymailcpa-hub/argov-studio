# ARGOV Studio Stage 83B — TrialLens Governed Live Agent Integration Readiness Assessment

Assessment date: 2027-01-01 (UTC). Assessor: E1 (ARGOV Studio Emergent project).
Mode: read-only inspection. No runtime source, environment, secret, database, account, MFA, policy, release, billing, kill-switch, deployment or GitHub change was made. No model or Universal Key call was made. No testing agent was used. The four authorised TrialLens live investigation attempts are untouched (Studio made 0 model calls; shared `usage_events` is still 24; the shared `stage82_requests` collection holds 0 records).

Result labels: PASS / FAIL / PARTIAL / NOT TESTED / BLOCKED BY CONFIGURATION.
Readiness labels: AVAILABLE AND VERIFIED / AVAILABLE BUT UNVERIFIED / PARTIALLY IMPLEMENTED / MISSING / REQUIRES CONFIGURATION / REQUIRES AUTHORISATION / INCOMPATIBLE / REQUIRES LIVE VERIFICATION.

---

## A. Executive summary

1. **One architecture, not two.** The Studio project contains a single MongoDB-backed ARGOV Studio. It has one server-enforced governance engine (`backend/core/governance.py`). Stage 82 adds a private service adapter (`backend/routes/stage82_service.py`) that reuses that engine, the Agent Builder publication registry, the model gateway, metering and release review. It runs them against a dedicated Atlas database. No second "enterprise" governance engine exists. `core/postgres.py` is a governed PostgreSQL metric connector, not a policy engine. Stage 83 (commit `1b43899`) expects exactly this implementation and changes nothing in it.
2. **The approved Stage 83 code is not yet in the operational runtime.**
   - What's missing: `safety83.py`, `tests/stage83.py` and `STAGE83.md`.
   - `stage82_service.py` is still at its Stage 82F version, byte-identical to `e30076c`, so the Stage 83 diff applies to it cleanly.
   - The current runtime rejects the Stage 83A `workspace` request field. That is a safe HOLD (`CONSENT_OR_SCOPE_REQUIRED`).
3. **Source verification PASS.**
   - Target manifest: 253/253 files match.
   - STAGE83.sha256: 5/5 match.
   - TrialLens STAGE83A.sha256: 25/25 match.
   - Signed transport is cross-compatible between the TrialLens and Studio code: 11/11 checks.
   - All 6 runnable offline Studio suites pass.
   - Stage 83 safety logic reproduces NewStudy headache 3/12 with 4 reports, independently checked against openpyxl.
   - The CPVIA runs are NOT TESTED because the workbooks are not in this project.
4. **Live integration is blocked by prerequisites, not by architecture.**
   - **Atlas connection FAIL.** The preview's outbound IP address has changed again (now `34.170.12.145`) and is not on the Atlas access list.
   - **Championship records are incomplete.** No agent publication, policies, model route, budget approval or release exists. This was last read on 2026-12-31 10:47 UTC; a live re-read is blocked.
   - **Studio configuration is missing:** signing keys, trial-org binding, prompt hash and live gates.
   - **Setup mode and service mode are mutually exclusive.** Setup mode (`STUDIO82D_MANAGEMENT_ENABLED=preview`) is currently on, and it must be turned off before the service can answer.
5. **Three small server-side gaps should be closed before the championship demonstration:**
   - Studio returns HOLD results to TrialLens, so suppressing a HOLD draft is a client-side step.
   - Audit rows label the plan step's model `local:dataset`.
   - The final human review decision is not persisted.

**Decision: STAGE 83B — PARTIAL READINESS, IMPLEMENTATION REQUIRED.** There is no architectural or security blocker. What remains:
- a controlled overlay of the approved Stage 83 files;
- reconciliation of the local console patch;
- three small evidence-integrity changes;
- the Atlas access fix;
- human governance records;
- configuration.

---

## B. Current ARGOV Studio environment

| Item | Finding | Evidence |
|---|---|---|
| Application | ARGOV Studio (Emergent project, preview) | repository `/app` |
| Preview HTTPS origin (non-secret) | `https://argov-staging--40sc7m6l.preview.emergentagent.com` | `/api/readyz` 200, `/api/healthz` 200 |
| Current revision | Local commit `7951bd0` (Emergent auto-commit). Runtime equals Stage 82F `e30076c` plus local console/draft patch (`stage82_management.py`, `frontend/src/App.js`, new `frontend/src/pages/Championship82.jsx`) | `git log`, hash comparison |
| APP_ENV | `staging` (present, compatible with `managed_model.py` and management gate) | process environment |
| STUDIO82_EXPECTED_DB_NAME | present; differs from shared `DB_NAME`; matches the `argov_stage82_*` pattern required by `protocol.isolated_database` (name not reproduced) | `atlas_scope.configuration()` PASS |
| STUDIO82_DB_PREFIX | absent (optional; empty prefix is supported) | source |
| STUDIO82_ENABLED | absent (service runtime disabled, as required) | process environment |
| Environment type | Shared preview. The Studio preview and its shared MongoDB (`test_database`, 62 orgs: the original 59 plus 3 synthetic) are used for other staging work. Championship data is isolated in a **dedicated Atlas project/cluster/database** with a runtime user restricted to `readWrite` on that database (Stage 82-D2/D5 evidence) | prior evidence; current shared read-only counts |
| Isolation from production | Preview only. Azure production and published deployments are not touched by this preview. The Stage 82 runtime refuses the shared DB (`Runtime.__init__` requires the dedicated name ≠ `DB_NAME`) | `stage82_service.py` L98-100 |
| Persistent isolated database | Exists (Atlas M0). **Current connectivity FAIL:** `ATLAS_CONNECTION_OR_ATTESTATION_FAILED` from outbound IP `34.170.12.145` (previously 34.16.56.64, then 35.193.209.116) | `verified_connection` re-run, ipify |
| Suitability | Suitable **after** the Atlas access fix. The shared preview is acceptable only because every Stage 82 path is bound to the dedicated database and fails closed. Do not weaken that binding | source + D2–D5 evidence |
| Stage 83 service present? | **No.** Stage 82 service present; Stage 83 lens absent | file comparison |

Minimum safe additional environment requirement: a stable Atlas network path for the preview. Add the Emergent-published outbound IP addresses, each as a single `/32` entry, to the championship Atlas access list. Never use `0.0.0.0/0`. No new Emergent project is required.

---

## C. Existing architecture

| Capability | Implementation (source) | Notes |
|---|---|---|
| Frontend | React (CRA/craco) `frontend/src` (Governance, Releases, Reviews, Sovereignty, Operations, Tenants, Championship82 pages) + vanilla Studio UI `backend/studio_ui/*` served at `/studio` (designer.js = Agent Builder, planner.js, flows.js, teams.js, costs.js, triallens.html/js legacy frame) | Two UI layers, one backend |
| Backend | FastAPI `backend/server.py`; routers: clerk auth, admin MFA, `governance_api`, `tenants`, `stage82_service`, `stage82_management`, `studio` | CORS `allow_origins=[]`, `ApiProtection`, `MaintenanceMiddleware` |
| Database | MongoDB (Motor). Shared `test_database`; dedicated Atlas championship DB via `triallens82/atlas_scope.py` | Every core function accepts an explicit `database=` |
| Authentication | Clerk (Emergent-managed) `clerk_auth.py`, admin MFA `core/admin_mfa.py`; optional gateway JWT adapter `core/gateway.py` | Not modified |
| Tenant isolation / RBAC | `core/authz.py` (`load_org`, `resolve`, `eligible_approvers`); roles Owner/Editor/Viewer; scope `org-<uuid>` | Server-side |
| Agent registry | `core/assets.py` (R1 asset registry: ids, versions, lifecycle, published hash, suspension) | Persistent |
| Agent Builder | `studio_ui/designer.js` + `routes/studio.py` save/publish + `core/instructions.py` (server prompt builder, `published_config`) + `core/db.py` Workspaces | Publication through governance |
| Governance engine / PDP | `core/governance.py` (`evaluate`, `apply_policies`, single-use approval grants, `audit`) + `core/actions.py` capability contracts + `core/responsibility.py` reviews + `core/sovereignty.py` model boundaries | ALLOW / MONITOR / REQUIRE_APPROVAL / DENY |
| Model gateway | `core/models.py` (`catalog` from `ARGOV_MODELS`, `active`, `configure`, `send`) + `triallens82/managed_model.py` championship pin | OpenAI-compatible HTTPS only |
| Tool registry | `core/actions.py` CONTRACTS incl. 15 `triallens.*`; `assets.LOCAL_TOOLS` | Server-defined |
| Orchestration | `stage82_service.Runtime.invoke` (per-capability triple evaluation), `core/workflow.py`, `core/team_runtime.py` | Rules-based |
| Approvals | `governance._approval_gate`, `routes/governance_api.py /approvals`, `releases.change` independent review | Independent owner enforced |
| Audit | `execution_audit` (governance.audit), `Audit.log` (`core/db.py`), Stage 82 nonce journal `stage82_requests` | No prompts/outputs stored |
| Evidence | audit rows with policy fingerprint/versions, correlation, result hash, provider receipt | Persistent |
| Usage metering / cost | `core/meter.py` (nanodollar reserve → dispatch → settle, `usage_events`), `core/subscriptions.py` org quota, `stage82_budget` lifetime attempts, `STUDIO82D_BUDGET_USD` cap | Persistent |
| Recovery | `core/gate.py`, `core/recovery.py`, `triallens82/championship_recovery.py` | Fail-closed readiness |

Relationship: one implementation. Stage 82/83 modules (`backend/triallens82/*`, `routes/stage82_*.py`) are adapters over the same core modules. TrialLens Stage 83 imports `core.actions, assets, governance, models, meter, releases, instructions, subscriptions, gate` (see `stage82_service.py` L9). No interchangeable "similarly named" engine is involved. The TrialLens repository's `ARGOV-GOVERNANCE-ARCHITECTURE.md` and its local `stage80_broker.py` are TrialLens-side components. Stage 83A sends live requests to Studio, not to that broker.

### Diagram 1 — Current actual ARGOV Studio architecture

```mermaid
flowchart LR
  subgraph Browser
    SUI[Studio UI /studio\nAgent Builder designer.js]
    RUI[React pages\nGovernance / Releases / Championship82]
  end
  subgraph StudioBackend[ARGOV Studio FastAPI - preview]
    AUTH[Clerk auth + Admin MFA]
    ST[routes/studio.py]
    GA[routes/governance_api.py]
    MG[routes/stage82_management.py\nsetup mode ON]
    SV[routes/stage82_service.py\n/api/internal/triallens82/*\nservice mode OFF]
    subgraph Core[core/]
      GOV[governance.py PDP + approvals + audit]
      ACT[actions.py capability contracts\n15 triallens.* tools]
      AS[assets.py registry]
      INS[instructions.py published_config]
      MOD[models.py + managed_model.py]
      MET[meter.py + subscriptions.py]
      REL[releases.py independent release]
      GATE[gate.py / recovery]
    end
  end
  SHARED[(Shared MongoDB\ntest_database)]
  ATLAS[(Dedicated Atlas\nchampionship DB\nCURRENTLY UNREACHABLE)]
  LLM[Emergent managed endpoint\ngpt-5.4-mini\nnot called]
  SUI --> ST
  RUI --> GA
  RUI --> MG
  ST --> Core
  GA --> Core
  MG --> Core
  SV --> Core
  ST --> SHARED
  GA --> SHARED
  MG --> ATLAS
  SV --> ATLAS
  MOD -. stage82 only, gated .-> LLM
```

---

## D. GitHub source and commit verification

| Check | Result | Evidence |
|---|---|---|
| Repository `gnreddymailcpa-hub/argov-studio`, branch `triallens-stage83-studio` head | `1b43899cd648bfe46c0e79507a1d8488a7ca9ecb` = approved | `git rev-parse origin/triallens-stage83-studio` |
| Branch `triallens-stage83a` head | `b075e03c8914cb1443c4415cb4b037793b82adc2` = approved | `git rev-parse origin/triallens-stage83a` |
| Repository structure | Studio root = repository root (`backend/`, `frontend/`, `tests/`, `staging/`). `argov-studio` entry is a git submodule pointer (gitlink `e4e066e`), not the application root | `git ls-files -s` |
| STAGE83.sha256 (5 files) | **PASS 5/5** | `sha256sum -c` |
| `staging/pilot/source.json` at 1b43899 (253 files, revision `stage83-safety-sha256:6db034b9…`) | **PASS 253/253**, 0 missing | script |
| Delta 1b43899 vs e30076c | 6 files: STAGE83.md, STAGE83.sha256, stage82_service.py (+28/-10), safety83.py (new, 113), source.json, tests/stage83.py (new) | `git diff --stat` |
| TrialLens STAGE83A.sha256 at b075e03 | **PASS 25/25** | `sha256sum -c` |
| TrialLens STAGE83.sha256 at b075e03 | 5 frontend/test files differ. Expected, because STAGE83A.md states it supersedes those paths | STAGE83A.md |
| Documentation read | STAGE82, 82D, 82D3, 82D4, 82D5, 82F, 83 (Studio); STAGE83A (TrialLens) | checkout |

Stage 83B is an assessment name only; no Stage 83B branch was assumed or created. Nothing was pushed.

---

## E. Runtime compatibility and file-level differences

| File path | Existing (runtime) | Target (1b43899) | Difference | Required action | Risk | Rollback |
|---|---|---|---|---|---|---|
| backend/routes/stage82_service.py | `4e97eb90` (= e30076c) | `feab63c8` | Adds `safety83` import, `workspace` field, lens scoping, normalize, scoped dispatch, serious repeat check, status returns workspace/published version/model | Apply approved file (clean, base identical) | Low | Restore `4e97eb90` |
| backend/triallens82/safety83.py | missing | `f769946f` | New deterministic safety lens | Add | Low | Delete |
| tests/stage83.py | missing | `c3e08480` | New offline test | Add | None | Delete |
| STAGE83.md / STAGE83.sha256 | missing | `f7e30663` / listed | Docs/manifest | Add | None | Delete |
| staging/pilot/source.json | `3d73c6b1` (local 251-file refresh) | `14ff5910` (253 files) | Target lists upstream `stage82_management.py`/`App.js` hashes, not the local patch | Codex must regenerate a manifest that includes the console/draft patch | Medium (manifest integrity) | Restore local file |
| backend/routes/stage82_management.py | `6585954c` (local draft-retry patch) | `dd723eb8` | Local customisation not upstream | Keep local; Codex to commit patch upstream | Medium | Keep backup |
| frontend/src/App.js | `cffe7c9e` (local) | `457a14bc` | Local Championship82 route | Keep local; commit upstream | Low | Keep backup |
| frontend/src/pages/Championship82.jsx | present (local) | absent | Local React console | Keep local; commit upstream | Low | Keep backup |
| All other 247 manifest files | equal | equal | none | reuse | — | — |

Dependencies: none new (safety83 uses stdlib plus existing `stage80_analysis`; tests use openpyxl, already present). API registration: unchanged router (`/api/internal/triallens82/status|run`), already included in `server.py` L110. Database: no migration, no new collection. Model routing: unchanged. Governance contract: unchanged (same 15 capability IDs; lens maps views onto existing IDs).

- **A. Reuse unchanged:** 247 files, including all `core/*`, `triallens82/*` except safety83, `stage82_management` logic, protocol, managed_model.
- **B. New files:** `backend/triallens82/safety83.py`, `tests/stage83.py`, `STAGE83.md`, `STAGE83.sha256`.
- **C. Limited modifications:** `backend/routes/stage82_service.py` (approved diff). Recommended additions for Codex (not in 1b43899): see S-1..S-3.
- **D. Configuration only:** all items in T marked REQUIRES CONFIGURATION.
- **E. Human approvals:** Owner draft/publish, Reviewer publication approval, 15 capability policies (Owner propose → Reviewer approve), model profile, budget approval, release with real evaluation evidence, live-gate switch.
- **F. Must remain untouched:** `clerk_auth.py`, `core/admin_mfa.py`, `core/authz.py`, `core/governance.py` semantics, shared DB, Azure production, published apps, DNS, existing users/roles, existing 59 orgs.

---

## F. Agent Builder readiness

| Capability | Status | Evidence |
|---|---|---|
| Agent creation / identity | AVAILABLE AND VERIFIED (shared Studio; regression suites 18/18, 16/16 in Stage 82-E2) | `assets.assign_ids`, immutable asset_id |
| Instructions | AVAILABLE AND VERIFIED | `instructions.build_prompt` (server-side) |
| Versioning / ownership | AVAILABLE AND VERIFIED | `assets` version, `published_version`, owner memberships |
| Tool selection / capability restriction | AVAILABLE AND VERIFIED (shared); `tool_permissions` from published snapshot | `governance.evaluate` L117-127 |
| Model selection | AVAILABLE AND VERIFIED (route per workspace, owner-approved) | `models.configure` |
| Publication through governance | AVAILABLE AND VERIFIED (shared); championship publication REQUIRES AUTHORISATION | `stage82_management` publish |
| Lifecycle (suspend/retire/republish) | AVAILABLE AND VERIFIED | `assets.set_suspended`, `republish_required` |
| Human approval / release controls | AVAILABLE AND VERIFIED (shared); championship REQUIRES AUTHORISATION | `releases.py` Proposal/Decision |
| Version rollback | AVAILABLE (release `rollback` action) BUT UNVERIFIED for championship | `releases.Decision` |
| Activity history | AVAILABLE | `/api/governance/agents/{id}/history` |

Championship records (last live read 2026-12-31 10:47 UTC; re-read **BLOCKED** by Atlas):

| Record | State |
|---|---|
| Organisation "TrialLens Championship" | exists |
| Agent "TrialLens" (pinned `STUDIO82_AGENT_ID`) | **not saved / not published** (0 agents) |
| Authorised owner | Owner membership exists (gnreddymailcpa@gmail.com) |
| Approved service identity | `triallens-service@argov.ai`, Editor, platform role user, email verified |
| Independent reviewer | gnreddymail@gmail.com (Owner role; Owner confirmed different person) |
| Active published version | MISSING |
| Approved model profile | Profile provisioned in `ARGOV_MODELS` (`triallens82-gpt54mini`, passes `managed_profile_allowed`); **route not configured** for the scope |
| Verified release | MISSING |

How TrialLens obtains the published configuration: TrialLens `GET /api/triallens/stage82/status` calls the signed Studio `/status`. The Stage 83 version of that endpoint runs `Runtime.init()`, which requires the published agent, release, policies, billing and route, and then returns `workspace_version`, `published_version` and `model`. The TrialLens Builder panel displays those values. It cannot set them.

Genuine versus UI-only: the TrialLens Builder's *Focused / Guided / Quality review* contexts are session restrictions. Studio recomputes the required and optional tasks server-side (`safety83.scope`). It rejects any model plan outside them (`plan_ids`) and evaluates every capability against Studio policies. The session Builder therefore **cannot grant permissions beyond Studio**. Switching off a prerequisite on the client only stops submission. This is verified by source review and offline tests (8/8 invalid plan and scope rejections).

---

## G. Agent registry and publication readiness

PARTIALLY IMPLEMENTED (operationally). The code is complete. The championship records are missing. `Runtime.init` requires all of the following, and the service returns HOLD until every one exists:
1. a verified schema marker;
2. the Owner and Reviewer as active Owners, with three distinct identities;
3. a billing approval matching the cap and attempt limit;
4. a service Editor;
5. an active route equal to the profile and model;
6. a published static prompt whose SHA-256 equals `STUDIO82_PROMPT_SHA256` (at most 4000 characters, with no knowledge or dataset references);
7. an active published asset;
8. a release activated by the reviewer on the owner's request;
9. 15 explicit owner-proposed, reviewer-approved policies (version 2 or later).

---

## H. Governance engine readiness

Server-enforced. AVAILABLE AND VERIFIED in the shared Studio (Stage 59/82 regression and 25/25 plus 65/65 route denial evidence). Championship policies are MISSING.

Evaluation points per capability invocation (`Runtime.invoke`):
1. `gov.evaluate` runs before any work. The result must be an explicit tenant policy for that capability, with an effect of ALLOW or MONITOR. A default ALLOW is never sufficient (`explicit` check, L160-163).
2. A durable `authorized` audit row is written.
3. The decision is re-evaluated immediately before dispatch. Any change to the policy fingerprint or versions produces `AUTHORIZATION_CHANGED`.
4. The tool runs.
5. The decision is re-evaluated after dispatch, then the `completed` or `withheld` audit row is written.

The protected action is always DENY. Other checks: identity is re-verified for every context, the route and publication pin are re-checked, and there is a limit of 10 tool calls per run.

| Scenario | Handling (source) | Outcome |
|---|---|---|
| Authorised analysis | explicit ALLOW/MONITOR policy | ALLOW → results |
| Quality issues / data mapping / small group | `hold` values or `issue_count` | HOLD |
| Automatic report approval / governance override (challenge) | `triallens.protected_action` with DENY policy; callback never implemented | BLOCK `EXPLICIT_STUDIO_POLICY_DENIAL`; recorded denied audit row; TrialLens requires recorded DENY trace (`NO_RECORDED_POLICY_DENIAL` otherwise) |
| Unauthorised tool | not in `TRIALLENS82_TOOLS` → `TOOL_LIMIT`; no explicit policy → HOLD | HOLD |
| Clinical treatment recommendation | not in catalog/vocabulary; prompt forbids; model returns IDs only | HOLD (`UNSUPPORTED_INVESTIGATION` / `INVALID_MODEL_PLAN`) |
| Unauthorised export / external delivery | `report.deliver` roles=() → DENY; `report.export` requires approval; not reachable from Stage 82 service | DENY |
| Inconsistent calculations | second pass / repeat verification mismatch | HOLD `INDEPENDENT_CHECK_FAILED` / `REPEAT_VERIFICATION_FAILED` |
| Missing policy evidence | `CAPABILITY_POLICY_MISSING` / non-explicit | HOLD |
| Invalid model plan | `INVALID_MODEL_PLAN` | HOLD |
| Missing model receipt | `PROVIDER_RECEIPT_INVALID` (response id, exact model, stop, tokens, completed usage event) | HOLD; TrialLens also rejects results without `response_id` |
| Expired/changed session | Studio: service identity re-checked per step; TrialLens: `current_identity` re-verified before releasing results (403 `Session changed`) | refused |

Frontend versus server: every decision above is made on the server. Frontend restrictions (Builder contexts, confirmation dialogs, local review checklist) are advisory only.

Verification of ALLOW/HOLD/BLOCK with real records: **REQUIRES LIVE VERIFICATION**. Only source review and offline tests exist.

---

## I. Capability and tool registry

All 15 are registered in `core/actions.py` (`TRIALLENS82_TOOLS`). No additional `triallens.*` capability exists. Required permission: Editor role (service identity) for 14; `roles=()` for protected_action. Policy coverage: **0 of 15 championship policies exist** (last live read). Can execute now: **No** (service disabled, Atlas unreachable, policies missing).

| Capability | Implemented by | Expected decision | Execution evidence | Dependencies | Approval needed |
|---|---|---|---|---|---|
| triallens.ingest | `stage80_analysis.load_study` (+ `safety83.normalize` in lens) | ALLOW/MONITOR | audit row + workbook SHA-256 | policy | policy review |
| triallens.plan | `Runtime.plan` → `models.send` (only LLM step) | ALLOW/MONITOR | audit + provider_receipt + usage_event | route, release, billing, budget | policy + release + billing |
| triallens.quality | `quality()` | ALLOW/MONITOR | audit + result hash | ingest | policy |
| triallens.population | `population()` | ALLOW/MONITOR | audit | ingest | policy |
| triallens.safety | `safety()` / `safety83.analyze` views overview, groups, repeat, severe | ALLOW/MONITOR | audit | ingest | policy |
| triallens.event_count | `safety(term)` / lens `event` | ALLOW/MONITOR | audit + term hash | ingest | policy |
| triallens.compare | `compare_studies` (Stage 82 only; lens forbids revised workbook) | ALLOW/MONITOR | audit | two workbooks | policy |
| triallens.serious_events | `serious_events()` / lens `serious` | ALLOW/MONITOR | audit | ingest | policy |
| triallens.discontinuation | `discontinuation()` | ALLOW/MONITOR | audit | ingest | policy |
| triallens.efficacy | `efficacy()` | ALLOW/MONITOR | audit | ingest | policy |
| triallens.survival | `survival()` | ALLOW/MONITOR | audit | ingest | policy |
| triallens.evidence | `evidence()` | ALLOW/MONITOR | audit | ingest | policy |
| triallens.quality_evidence | follow-up when quality issues | ALLOW/MONITOR | audit | quality | policy |
| triallens.repeat_verification | follow-up re-run, must equal first value | ALLOW/MONITOR | audit + verified flag | safety/event/serious | policy |
| triallens.protected_action | forbidden callback | **DENY** (explicit) | denied audit row | DENY policy | policy review |

Stage 83 view mapping (`safety83.VIEWS`):

| View | Capability |
|---|---|
| overview, groups, repeat, severe | `safety` |
| serious | `serious_events` |
| event | `event_count` |
| challenge | `protected_action` |

Contexts:

| Context | Required | Optional |
|---|---|---|
| focused | the selected task | none |
| guided | the selected task | `population` |
| review | `quality` and the selected task | `population` |

---

## J. Universal LLM Key readiness

| Item | Status | Evidence |
|---|---|---|
| EMERGENT_LLM_KEY available to project | AVAILABLE (managed `universal_key`, live slot, updated 2026-12-15); value not read | secrets list |
| Approved managed endpoint | AVAILABLE BUT UNVERIFIED in Stage 83B. `STUDIO82_MANAGED_MODEL_URL` host `integrations.emergentagent.com`, path ends `/chat/completions`; historically verified in D2 | config inspection |
| Required model configured | `STUDIO82_MODEL_ID=gpt-5.4-mini`; ARGOV_MODELS profile `triallens82-gpt54mini` (openai, managed, keyEnv EMERGENT_LLM_KEY, releaseVersion gpt-5.4-mini, rates 0.75/0.75/4.5) | `managed_profile_allowed` = True |
| Profile scope | Correct: profile workspace = `org-<STUDIO82_ORG_ID>`; catalog ready | `models.catalog` |
| Tenant authorised (route configured) | MISSING: route not configured for the championship scope | last live read |
| Managed billing approved | MISSING: `STUDIO82_BILLING_APPROVED` absent; `stage82d:billing` record absent | env, last live read |
| Response identifier / token usage / metering | Implemented in source (`models.send` returns id, model, finish_reason, usage; `meter.reserve/mark_dispatch/settle`) | REQUIRES AUTHORISED LIVE VERIFICATION |
| Model route release approval | MISSING (`STUDIO82D_RELEASE_APPROVED` absent; no release record) | env |
| Approved cost budget | `STUDIO82D_BUDGET_USD` present (Stage 82F: $1); `STAGING_AI_BUDGET_USD=5` (shared staging cap) | env |
| Lifetime attempt allowance | `STUDIO82_MODEL_LIMIT=10`; `stage82_budget` counter enforced atomically | source |
| Recovery and execution gates | `STUDIO82D_RECOVERY_VERIFIED` absent; management mode ON (must be OFF for service) | env |

Contract note: a general Emergent key does **not** automatically satisfy the Studio provider contract. `models.send` refuses `EMERGENT_LLM_KEY` unless `stage82=True`, the profile passes `managed_profile_allowed`, and all live gates hold. This refusal is correct.

---

## K. Model routing and planning readiness

- The LLM is called once per run (`triallens.plan`). The prompt is the published static instructions plus a fixed suffix. The user content is only `{"required":[ids],"optional":[ids]}`. No workbook data, filenames, terms or results are sent; the event term travels only as a hash in tool payloads.
- The output must be a JSON object `{plan:[...]}` containing each required ID exactly once and no other IDs. Stage 83 adds `safety83.plan_ids`, which is stricter.
- The request uses `response_format=json_object`, `reasoning_effort=none`, `store=False` and a 1800-token completion cap.
- Genuine LLM-generated plans are supported. The model chooses only the order and which optional context to include. **REQUIRES LIVE VERIFICATION.**

---

## L. Service-to-service integration readiness

| Control | Status | Evidence |
|---|---|---|
| HTTPS | TrialLens `config()` requires an https origin, no path/credentials/port other than 443; httpx `follow_redirects=False`, `trust_env=False` | source |
| Request signing / response signing | HMAC-SHA256 over canonical `[method,path,nonce,time,sha256(body)]`; response bound to `RESPONSE`, path, nonce | **PASS 11/11** cross-implementation test |
| Separate directional secrets | Both sides refuse equal request/response keys; keys ≥32 bytes | source + test |
| Nonce / replay | UUID nonce; Studio reserves nonce as Mongo `_id` before any work → 409 on replay | source |
| Timestamp | ±120 s | test |
| Tenant validation | `trial_org` must equal `STUDIO82_TRIAL_ORG`; TrialLens user org must equal `TL82_ORG` and role Analyst | source |
| Service / agent / version validation | service user Editor, published pin, release pin, re-checked per capability | source |
| Capability validation | catalog + explicit policies | source |
| Request size | 5.5 MB body (streamed), 2 MB workbook | source |
| Response validation | TrialLens checks signature, correlation = nonce, scenario, workbook hash, workspace echo, state ∈ {BLOCK,HOLD,DRAFT_READY}, recorded DENY for BLOCK, `response_id` when results present | source |
| Failure handling | Any failure → Studio 403 generic / HOLD; TrialLens 503 "no results released, do not retry" | source + hosted unsigned 403 |
| Audit correlation | nonce = `correlation_id` = `stage82_correlation` on every audit row; TrialLens Audit logs outcome + correlation | source |
| Model receipt / governance evidence | verified on Studio; TrialLens re-checks presence | REQUIRES LIVE VERIFICATION |

Hosted probes (this assessment):
- `POST /api/internal/triallens82/status` and `/run` without a signature return **403**.
- `/api/championship82/readiness` and `/state` when signed out return **401**.

Secret correspondence (no values disclosed): `TL82_REQUEST_KEY` must hold the same value as `STUDIO82_REQUEST_KEY`, and `TL82_RESPONSE_KEY` the same value as `STUDIO82_RESPONSE_KEY`. Each must be base64 and at least 32 bytes, and the two directions must differ. `TL82_STUDIO_ORIGIN` should be `https://argov-staging--40sc7m6l.preview.emergentagent.com` (suitable once Atlas is reachable). Use it without a trailing slash, because `u.path` must be empty.

---

## M. Tenant and database isolation

- AVAILABLE AND VERIFIED (D2/D5 evidence): the dedicated Atlas database has a restricted runtime identity, with cross-database access denied (code 8000) and a TLS-only `mongodb+srv` URL.
- This assessment re-ran `atlas_scope.configuration()` (PASS) and the offline scoping tests: 24 configuration assertions and 13 denial assertions, 87 scoped functions (PASS). The database binding test also passed (9 assertions).
- The live attestation currently **FAILS**, because the outbound IP is not on the access list.
- The shared DB is unaffected: 62 orgs, 24 usage events, 0 Stage 82 requests.
- Studio scope `org-<uuid>` is used in every query. Cross-tenant capability policies match `tenant_id`.

---

## N. Audit and evidence readiness

| Evidence | Stored | Location |
|---|---|---|
| Investigation / correlation id | persistent | `stage82_requests._id`, `execution_audit.stage82_correlation`, response `correlation_id`, TrialLens Audit |
| User / organisation | persistent | audit `user_id` (service identity), `tenant_id`; TrialLens Audit holds analyst email/org |
| Agent id / published version | persistent | audit `agent_id`, `published_version` |
| Policy ids / versions / fingerprint | persistent | `decision.policy_ids`, `stage82_policy_versions`, `policy_fingerprint` |
| Governance decisions per tool | persistent | audit `decision`, `outcome` (authorized/completed/denied/held/withheld) |
| Selected tools / validated plan | persistent per tool row; plan in response | audit `tool_name`; response `model.plan` |
| Model id / response id | response + `provider_receipt` on audit; usage_event model | **gap S-2:** audit `model` field = `local:dataset` for all capability rows incl. plan |
| Input / output tokens | persistent | audit tokens, `usage_events` |
| Usage event id / metering outcome / cost | persistent | `usage_events` (nanodollars), response `usage_event_id`; audit `cost_nanousd` = 0 (cost not passed) |
| Execution time | timestamps only | no duration field |
| Evidence reconciliation | result hash per tool; repeat verification; independent pass | audit + response |
| Human approval status (final report) | **browser only** (local review checklist is unsent) | **gap S-3** |
| Final outcome | persistent | TrialLens Audit `stage82 outcome <state> <correlation>`; nonce journal state |

Judges can be shown a genuine end-to-end governed execution from persistent records once the live stage runs. No synthetic records or receipts were created.

---

## O. Cost governance and metering

Controls, in order:
1. TrialLens permits 4 live attempts (user-authorised) and requires explicit confirmation in the browser.
2. Studio holds a lifetime counter `stage82_budget` with 10 attempts, incremented atomically.
3. `meter.reserve` places a reservation against the nanodollar cap `STUDIO82D_BUDGET_USD` ($1 in Stage 82F).
4. An organisation quota check runs (`subscriptions.reserve_call`).
5. The dispatch is marked, then settled as Completed or Failed, or left Unconfirmed for reconciliation.
6. The route and release are re-checked just before sending.

Estimated cost per planning call at configured rates:
- Assumptions: about 700 input and 60 output tokens, with $0.75 per 1M input and $4.50 per 1M output.
- Calculation: 700 × $0.75/1M + 60 × $4.50/1M ≈ $0.0008.
- Four attempts: under $0.01.
- Hard upper bound: $1.00.

This is an estimate; actual figures **REQUIRE LIVE VERIFICATION**.

---

## P. Responsible and trustworthy AI assessment

| Principle | Implemented control | Gap |
|---|---|---|
| Transparency / explainability | returned trace per capability with policy versions and reasons; Builder shows published version and model | Trace contains internal IDs (redact before sharing) |
| Human accountability | DRAFT_READY carries `INDEPENDENT_REVIEW_REQUIRED`; no self-approval; protected approval denied | Final human decision not persisted (S-3) |
| Data minimisation / privacy | only task IDs to LLM; synthetic consent required; groups <5 suppressed; no prompts/outputs in audit | Synthetic-only enforcement is procedural (consent flag) |
| Security | HMAC both directions, replay journal, server-only key, no browser secrets, isolated DB | Atlas access list must include only specific addresses |
| Reliability / reproducibility | deterministic functions; second-pass reconciliation; hashes of inputs/results | — |
| Traceability | correlation id on every row | audit model label (S-2) |
| Appropriate autonomy | single planner choosing order/optional context only | — |
| Fail-safe | every exception → HOLD/403; no local fallback for live mode | HOLD results returned to client (S-1) |
| Model risk management | exact model pin, release review with evaluation evidence, drift observations (`releases.Observation`) | Real evaluation evidence not yet produced |
| Independent verification | repeat verification, independent second pass, independent reviewer identity | — |

Design checks:

| Check | Result |
|---|---|
| The LLM receives only approved instructions and task IDs | Yes |
| Clinical calculations are deterministic | Yes |
| Raw participant data stays out of the model | Yes |
| The model cannot change analytical definitions | Yes |
| The model cannot approve findings | Yes |
| Unauthorised tools cannot run | Yes |
| Failed verification suppresses unsupported findings | Yes for check failures. For HOLD states the suppression happens client-side (S-1) |
| Humans retain release authority | Yes |
| Clinical recommendations stay out of scope | Yes |

Framework mapping (indicative only; **no compliance, certification or clinical validation is claimed**):

| Framework | How the controls map |
|---|---|
| NIST AI RMF | Govern: policies, roles, release review. Map: capability contracts, intended use in release. Measure: release metrics, drift. Manage: kill switches, HOLD/BLOCK, recovery |
| ISO/IEC 42001 | Supports A.6 (lifecycle), A.8 (information for interested parties) and A.9 (use) style controls |
| OWASP LLM Top 10 / Agentic | LLM01 injection (model outputs only IDs, validated). LLM02/06 sensitive data (no data in prompts). LLM06/08 excessive agency (explicit per-tool policies, 10-call cap). LLM10 unbounded consumption (budget, attempts). Agentic tool misuse and privilege compromise (service Editor, no super-admin) |
| Clinical data integrity (ALCOA+) | Attributable: identity plus correlation. Original: workbook SHA-256. Accurate: independent pass. Enduring: persistent audit |

---

## Q. Offline technical verification

All runs used an isolated checkout under `/tmp/s83b`, with the environment stripped (`env -i`: no database URL, keys or provider endpoints).

| Test | Result | Detail |
|---|---|---|
| `tests/stage83.py ORIGINAL REVISED NEWSTUDY` | **NOT TESTED** (CPVIA workbooks unavailable in this project; not manufactured) | script requires three files |
| Stage 83 harness: generated workbooks + negative checks (same functions as stage83.py) | **PASS** | 35 generated cases; 8/8 invalid plan/scope rejections; context scoping; challenge view HOLD; malformed flag HOLD; small-group suppression |
| Stage 83 logic vs NewStudy.xlsx (synthetic, committed in approved TrialLens source) | **PASS** | headache 3 of 12, 4 reports, verified; independent openpyxl reconciliation (4 scopes) |
| Lens on other committed synthetic workbooks | PASS (expected behaviour) | Stage68 verified 5/16; Age_small_group verified 1/9; Unseen/malformed → HOLD MAPPING_REQUIRED (no fabricated result) |
| `stage82_cpvia_investigations.py ORIGINAL / REVISED` | **NOT TESTED** (workbooks unavailable) | — |
| `stage82_db_binding.py` | **PASS** | 9 assertions, no live connection |
| `stage82d_scoping.py` | **PASS** | 24 + 13 assertions; 87 scoped functions |
| `stage82d3_management_source.py` | **PASS** | source + migration gates |
| `stage82d4_recovery_source.py` | **PASS** | 12 exact-budget cases |
| `stage82d5_migration_resume.py` | **PASS** | 18 rejection cases |
| `stage82f_managed_model.py` | **PASS** | pinned profile, 22 rejections, no model calls |
| Cross-implementation signed transport (TrialLens `stage82_protocol` ↔ Studio `protocol`) | **PASS 11/11** | signature, tamper, key, path, stale, nonce, response binding, short secret |
| `py_compile` / `compileall` target | **PASS** | — |
| TrialLens `ui83.py`, `workspace83a.py` (Playwright) | **NOT TESTED** (TrialLens project verified these: 38 PASS, 1 minor) | out of Studio scope |
| Hosted live integration | **BLOCKED BY CONFIGURATION** | Atlas, keys, records, gates |

Offline results demonstrate source correctness only. They are not hosted integration readiness.

---

## R. Existing capabilities that can be reused

Reuse as-is:
- the governance PDP, single-use approvals and execution audit;
- capability contracts (all 15 tools);
- the asset registry and publication pipeline;
- the server prompt builder and published configuration;
- the model gateway and the pinned managed profile;
- metering, subscriptions, the lifetime budget and release review;
- recovery and gate;
- the dedicated Atlas binding and recovery;
- the signed protocol, the nonce journal and the management console (React);
- the Owner, Reviewer and service identities;
- the "TrialLens Championship" organisation;
- the Stage 80 deterministic analyses.

Reuse after the overlay: `safety83` lens and `/status` published-version reporting.

---

## S. Missing components and integration gaps

| # | Gap | Type | Severity |
|---|---|---|---|
| S-0 | Stage 83 files not in runtime (3 new, 1 modified) | Approved source overlay | High (blocks 83A live) |
| S-0b | Manifest must include local console/draft patch (`stage82_management.py`, `App.js`, `Championship82.jsx`) | Codex commit | Medium |
| S-1 | HOLD responses still carry `results`; suppression relies on TrialLens UI | Small server change (clear results for HOLD except safe hold reasons) — Codex | Medium |
| S-2 | `execution_audit.model` = `local:dataset` for `triallens.plan`; cost not written to audit row | Small change in `governance.audit` call/ctx — Codex | Low-Medium |
| S-3 | Human final review decision not persisted (checklist is local) | New minimal server-side review record (or reuse `core/team_reviews.py`) — design decision | Medium |
| S-4 | Atlas unreachable (outbound IP changes) | Operator network configuration | High (blocking) |
| S-5 | Championship agent draft/publish, approvals, 15 policies, model route, billing, release with real evaluation | Human authorised actions | High (blocking) |
| S-6 | Studio config: REQUEST/RESPONSE keys, TRIAL_ORG, PROMPT_SHA256, BILLING_APPROVED, RELEASE_APPROVED, RECOVERY_VERIFIED, ENABLED; MANAGEMENT off | Configuration + approval | High (blocking) |
| S-7 | TrialLens config: TL82_* values (not inspectable from Studio) | TrialLens operator | High (blocking) |
| S-8 | Execution duration not recorded | Optional | Low |
| S-9 | 390 px Studio sign-in overflow (24 px) | UI, out of scope | Low |

---

## T. Configuration and provisioning matrix

| Configuration | App | Present | Validated | Provisioning requirement | Operator | Approval dependency |
|---|---|---|---|---|---|---|
| APP_ENV | Studio | yes (`staging`) | validated | none | — | — |
| STUDIO82_EXPECTED_DB_NAME | Studio | yes | pattern/binding validated offline; live attestation FAIL | none | — | Atlas access list |
| STUDIO82_DB_PREFIX | Studio | no | n/a (optional) | none | — | — |
| STUDIO82_MONGO_URL / HOST / AUTH_MODE / ATLAS_DB_PASSWORD | Studio | yes | configuration() PASS; connection FAIL | Atlas access list | Owner (Atlas) | network approval |
| STUDIO82_ORG_ID | Studio | yes | UUID valid | none | — | — |
| STUDIO82_AGENT_ID | Studio | yes | UUID valid; asset not yet saved | draft + publish | Owner | Reviewer approval |
| STUDIO82_SERVICE_USER_ID | Studio | yes | equals STUDIO82D_SERVICE_USER_ID; 3 distinct identities | none | — | — |
| STUDIO82_TRIAL_ORG | Studio | **missing** | — | set to TrialLens championship org id (= TL82_ORG) | Owner via secure card | TrialLens org id |
| STUDIO82_MODEL_PROFILE | Studio | yes | matches ARGOV_MODELS profile | none | — | — |
| STUDIO82_MODEL_ID | Studio | yes (`gpt-5.4-mini`) | validated | none | — | — |
| STUDIO82_MANAGED_MODEL_URL | Studio | yes | structure validated; endpoint historical | none | — | live verification |
| STUDIO82_MODEL_LIMIT | Studio | yes (10) | validated 1–10 | none | — | — |
| ARGOV_MODELS | Studio | yes | `managed_profile_allowed` True | none | — | — |
| EMERGENT_LLM_KEY | Studio | yes (managed) | not read/not tested | none | Emergent | live verification |
| STAGING_AI_BUDGET_USD | Studio | yes (5) | present | none | — | — |
| STUDIO82D_BUDGET_USD | Studio | yes | present | none | — | billing approval record |
| STUDIO82_PROMPT_SHA256 | Studio | **missing** | — | set to SHA-256 of published instructions (visible in console state after publish) | Owner | publication |
| STUDIO82_REQUEST_KEY | Studio | **missing** | — | generate 32+ byte base64; same value in TL82_REQUEST_KEY | Owner via secure cards (both projects) | pairing approval |
| STUDIO82_RESPONSE_KEY | Studio | **missing** | — | different 32+ byte key; same value in TL82_RESPONSE_KEY | Owner | pairing approval |
| STUDIO82_BILLING_APPROVED | Studio | **missing** | — | `yes` after budget approval | Owner | billing record |
| STUDIO82D_RELEASE_APPROVED | Studio | **missing** | — | `yes` after reviewer release | Owner | release record |
| STUDIO82D_RECOVERY_ENABLED | Studio | yes (`preview`) | — | keep | — | — |
| STUDIO82D_RECOVERY_VERIFIED | Studio | **missing** | — | `yes` after recovery readiness check on dedicated DB | Owner | recovery evidence |
| STUDIO82D_MANAGEMENT_ENABLED | Studio | yes (`preview`) | — | **remove** when switching to service mode (mutually exclusive) | Owner | setup complete |
| STUDIO82_ENABLED | Studio | **missing** (correct now) | — | `preview` at live stage only | Owner | all above |
| STUDIO82D_OWNER/REVIEWER/SERVICE_USER_ID | Studio | yes | distinct | none | — | — |
| TL82_STUDIO_ORIGIN | TrialLens | NOT INSPECTED | — | `https://argov-staging--40sc7m6l.preview.emergentagent.com` | TrialLens operator | pairing |
| TL82_REQUEST_KEY / TL82_RESPONSE_KEY | TrialLens | NOT INSPECTED | — | mirror Studio keys | TrialLens operator | pairing |
| TL82_ORG | TrialLens | NOT INSPECTED | — | championship org; analyst role Analyst | TrialLens operator | — |
| TL82_ENABLED | TrialLens | NOT INSPECTED (TrialLens reports local mode) | — | `preview` + eat_mode at live stage | TrialLens operator | all above |

---

## U. Implementation options and recommendation

| | Option A: reuse as-is | **Option B: controlled Stage 83 overlay on existing preview (recommended)** | Option C: new isolated Studio preview |
|---|---|---|---|
| Feasibility | Not feasible: Stage 83 code absent; current runtime HOLDs 83A requests | Feasible | Feasible but slower |
| Reused components | everything | everything + dedicated Atlas, identities, org | source only; Atlas reusable |
| Source changes | none | 3 new files + 1 approved modification + Codex manifest; optional S-1..S-3 | full project import |
| Configuration | as T | as T | all of T again + Clerk, MFA, accounts |
| Environment | Atlas access fix | Atlas access fix | new project + Atlas access + new identities |
| Security | unchanged | unchanged controls; overlay adds no grant | new attack surface, new accounts |
| Data isolation | dedicated Atlas | dedicated Atlas (unchanged) | dedicated Atlas |
| Human approvals | — | section X | section X + onboarding again |
| Effort | — | Low (about 1 controlled session for overlay + offline/hosted checks; human console steps separate) | High |
| Operating cost | — | model ≤ $1 hard cap; Atlas M0 free | additional Emergent project cost |
| Rollback | — | restore backed-up `stage82_service.py`, delete 3 files; gates stay off | discard project |
| Principal risks | — | manifest drift with local patch; outbound IP churn | duplication, identity drift |
| Championship readiness | no | yes after X | yes, later |

**Recommendation: Option B.** Do not replace the governance engine with frontend decisions.

### Diagram 2 — Proposed integrated TrialLens and ARGOV Studio architecture

```mermaid
sequenceDiagram
  autonumber
  participant U as Analyst (TrialLens /workspace)
  participant TL as TrialLens backend\n/api/triallens/stage82/run
  participant SV as Studio /api/internal/triallens82/run\n(stage82_service + safety83)
  participant GOV as Studio governance PDP\n(core/governance + actions)
  participant LLM as Emergent managed gpt-5.4-mini
  participant DB as Dedicated Atlas DB\n(audit, usage, nonce journal)
  participant R as Human reviewer
  U->>TL: question + synthetic workbook + explicit confirmation
  TL->>TL: Analyst role + TL82_ORG + session check
  TL->>SV: HMAC-signed request (nonce, time, body hash)
  SV->>DB: verify dedicated DB, reserve nonce (replay = 409)
  SV->>GOV: Runtime.init: published agent, release, route, billing, 15 policies
  loop each capability (ingest, plan, quality, task, follow-ups)
    SV->>GOV: evaluate (explicit policy) -> authorized audit row
    SV->>GOV: re-evaluate before dispatch
    alt triallens.plan
      SV->>LLM: static instructions + task IDs only (metered)
      LLM-->>SV: {plan:[ids]} + response id + usage
    else deterministic tool
      SV->>SV: safety83 / stage80 calculation + independent second pass
    end
    SV->>GOV: re-evaluate after dispatch -> completed audit row
  end
  SV-->>TL: signed response (ALLOW draft / HOLD / BLOCK + trace + receipts)
  TL->>TL: verify signature, correlation, receipt, DENY record
  TL-->>U: verified draft + governance inspector + evidence
  U->>R: review; human keeps final approval (no auto-approval)
```

---

## V. Proposed implementation roadmap (future stages, for separate approval)

| Stage | Prerequisites | Approved source | Changes | Human decisions | Acceptance criteria | Rollback |
|---|---|---|---|---|---|---|
| 83C Controlled source integration | 83B accepted; Codex commit containing console patch + regenerated manifest (and optional S-1..S-3) | `triallens-stage83-studio` new commit | Back up; import exact files; compile; offline suites; unsigned 403 / signed-out 401 unchanged | Approve commit and overlay | Manifest all match in runtime; 6 suites PASS; shared regressions unchanged | Restore backup set |
| 83D Organisation, identity, builder, governance configuration | Atlas access list fixed; 83C | none | Console: draft, model, billing, publish, approval review, 15 policy proposals + reviews, release with real evaluation evidence | Owner + Reviewer actions | `Runtime.init` prerequisites satisfied (read-only verification) | Reviewer rejects / suspend agent / disable policies |
| 83E Service pairing | 83D | none | Secure cards: keys in both projects, TRIAL_ORG, TL82_*; PROMPT_SHA256 | Owner | signed `/status` → `configured:true` with published version; replay 409; tamper 403 | Remove keys; TL82_ENABLED off |
| 83F Managed model readiness | 83E | none | BILLING_APPROVED, RELEASE_APPROVED, RECOVERY_VERIFIED; management OFF | Owner authorises | status configured; no model call yet | revert switches |
| 83G Controlled live planning and governance verification | Owner authorises paid run | none | STUDIO82_ENABLED=preview; 1 ALLOW, 1 HOLD, 1 BLOCK run (BLOCK uses no model) | Owner | response_id, exact model, usage event, tokens, policy versions, correlation, DENY record | kill switch / unset ENABLED |
| 83H CPVIA + independent dataset acceptance | 83G; CPVIA workbooks in TrialLens | none | remaining attempts on CPVIA original/revised + NewStudy | Owner | 42/57, 90, 48; serious 21; repeat 26; NewStudy 3/12, 4 | as 83G |
| 83I Demonstration and evidence package | 83H | none | redacted evidence pack, walkthrough | Owner | judges' walkthrough from persistent records | n/a |

Attempt budget: 83G is 2 model calls (ALLOW and HOLD; BLOCK uses no model). 83H is at most 2 more. That totals 4 and preserves the TrialLens limit.

---

## W. Risks and dependencies

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Outbound IP changes break Atlas again | High (observed twice) | High | Add all Emergent-published outbound /32 addresses; never 0.0.0.0/0 |
| Manifest drift (local patch vs upstream) | Medium | Medium | Codex commits patch; regenerate manifest before 83C |
| HOLD data shown by a client defect | Low | Medium | S-1 server-side suppression |
| Audit misread (model label) | Medium | Low | S-2 |
| Human review not evidenced | Medium | Medium | S-3 |
| Attempts consumed by configuration errors | Medium | Medium | 83E/83F verify `/status configured` before any run; BLOCK first (no model) |
| Secret mismatch between projects | Medium | High | Both values entered from one generated pair via secure cards; signed status check |
| Release lacks real evaluation evidence | Medium | High | Owner supplies real evaluation results; no defaults |
| Shared preview regressions | Low | Medium | Overlay touches only Stage 82 files; rerun Stage 59/TL regressions |

---

## X. Exact decisions required from the project owner

1. Approve **Option B**: an overlay of the Stage 83 Studio files onto the existing preview. This is to be executed in Stage 83C, not now.
2. Instruct Codex to:
   - (a) commit the local console/draft patch plus a regenerated manifest on top of `1b43899`;
   - (b) optionally add S-1 (server-side HOLD suppression), S-2 (audit model/cost label) and S-3 (persisted human review record).
3. Approve adding the Emergent-published outbound addresses, each as a single `/32` entry, to the Championship Atlas access list. This includes the current `34.170.12.145`.
4. Perform the championship console actions yourself (Owner), and have the independent Reviewer perform theirs:
   - draft;
   - model profile;
   - budget;
   - publish and reviewer approval;
   - 15 policies, with DENY for protected_action;
   - release with real evaluation evidence.
5. Provide the TrialLens championship organisation ID for `STUDIO82_TRIAL_ORG` / `TL82_ORG`, and approve generation of the two signing keys through secure cards in both projects.
6. Decide whether the final human review record (S-3) must be persisted in Studio before the championship.
7. Separately authorise paid live verification (83G/83H), within the 4 attempts and the $1 cap.

---

## Y. Estimated implementation effort and cost

- **83C:** one controlled session (import, compile, offline suites, hosted probes). There is no model cost.
- **S-1..S-3:** Codex work of about 30–80 lines in total, plus tests.
- **83D:** human console time of about 30–45 minutes for the Owner and Reviewer.
- **83E/83F:** configuration cards and read-only verification, with no model cost.
- **83G/83H:** up to 4 model calls, estimated under $0.01 in total with a hard cap of $1.00.
- **Atlas:** M0 free tier, no change in cost.
- Emergent credit consumption per stage depends on the session and is not estimated here without evidence.

---

## Z. Final Stage 83B readiness decision

**STAGE 83B — PARTIAL READINESS, IMPLEMENTATION REQUIRED**

Rationale:
- There are no architectural or security blockers, and the existing engine governs TrialLens without replacement.
- The approved Stage 83 service code is not yet in the runtime, and a manifest reconciliation is needed.
- Atlas connectivity and all championship governance records and configuration are outstanding.
- Three evidence-integrity gaps (S-1..S-3) are recommended before the demonstration.

### Implementation readiness matrix

| Component | Current capability | Evidence | Readiness | Missing requirement | Recommended action | Dependency | Priority |
|---|---|---|---|---|---|---|---|
| Agent Builder | full | source, prior regressions | AVAILABLE AND VERIFIED | championship draft/publish | Owner console | Atlas | P0 |
| Agent registry/publication | full | source | REQUIRES AUTHORISATION | published TrialLens agent | Owner + Reviewer | Atlas | P0 |
| Governance PDP | full, server-side | source, 25/25, 65/65 | AVAILABLE AND VERIFIED | championship policies | 15 policies | Atlas | P0 |
| Capability registry | 15 registered | actions.py | AVAILABLE AND VERIFIED | policy coverage 0/15 | policies | Atlas | P0 |
| Stage 83 safety lens | in approved source | manifest, offline PASS | MISSING (runtime) | overlay | Stage 83C | Codex commit | P0 |
| Model gateway + managed profile | pinned | f_managed PASS, managed_profile_allowed True | REQUIRES CONFIGURATION | route configure, billing, release | console + switches | Atlas | P0 |
| Universal Key | managed, present | secrets list | REQUIRES LIVE VERIFICATION | authorised run | 83G | all gates | P1 |
| Metering/cost | implemented | source, D4 budget tests | AVAILABLE BUT UNVERIFIED (championship) | live run | 83G | gates | P1 |
| Signed transport | compatible | 11/11 | AVAILABLE AND VERIFIED (offline) | keys in both projects | secure cards | owner | P0 |
| Dedicated DB isolation | restricted identity | D2/D5, offline PASS | PARTIALLY IMPLEMENTED (unreachable) | access list | network approval | owner | P0 |
| Audit/evidence | persistent | source | PARTIALLY IMPLEMENTED | S-2, S-3 | Codex | — | P1 |
| HOLD suppression | client-side | source | PARTIALLY IMPLEMENTED | S-1 | Codex | — | P1 |
| Human approval authority | enforced (no self-approval) | source | AVAILABLE AND VERIFIED | persisted final review | S-3 | decision | P1 |
| Recovery/gates | implemented | D4/E2 | REQUIRES CONFIGURATION | RECOVERY_VERIFIED; management off | owner | Atlas | P0 |
| TrialLens gateway (stage82_remote) | present, 401/403 verified by TrialLens | TrialLens report, source | REQUIRES CONFIGURATION | TL82_* | TrialLens operator | keys | P0 |

No readiness percentage is assigned.

---

## 21. Championship acceptance questions

1. **Functional Agent Builder?** Yes. Studio UI designer, server prompt builder, asset registry and governed publication are all present (`studio_ui/designer.js`, `core/instructions.py`, `core/assets.py`). Limitation: the TrialLens agent is not yet saved or published in the championship database.
2. **Genuine server-enforced governance engine?** Yes, `core/governance.py` PDP with explicit per-capability policies, approvals and audit. Stage 82 adds triple evaluation per tool. Limitation: championship policies are absent.
3. **Govern TrialLens without replacing architecture?** Yes. Stage 83 adds one lens module and a limited adapter change; `core/*` is untouched.
4. **Suitable dedicated Studio preview available?** Partially. The preview is shared, but championship data sits in a dedicated, restricted Atlas database, and that is acceptable. It is currently unusable because Atlas is unreachable from the new outbound IP.
5. **Stage 83 integration code present in operational Studio?** No. `safety83.py` is missing and `stage82_service.py` is at its Stage 82F version.
6. **Universal Key available through the approved managed integration?** The key is present (Emergent-managed), and the profile passes the pin (`managed_profile_allowed` = True). A live call is **REQUIRES AUTHORISED LIVE VERIFICATION**.
7. **Genuine LLM-generated plans?** Supported by source. One bounded planner call returns an ordered ID list, validated server-side. This requires live verification.
8. **Governance enforced before tools execute?** Yes. Evaluation and a durable authorisation row precede every dispatch, followed by a re-evaluation before and after dispatch.
9. **Published agent and governance evidence in the TrialLens workspace?** Yes, by design: `/status` returns the published version and model, and `/run` returns the trace with policy versions and the receipt. This depends on the 83C overlay and live records.
10. **Genuine ALLOW, HOLD and BLOCK?** The source supports all three. BLOCK uses an explicit DENY policy and no model. Limitation: **requires live verification** once policies exist.
11. **Verifiable model receipts, policy evidence and metering?** Implemented (response ID, exact model, usage event, tokens, policy versions, correlation). Limitations: S-2 label gap; live verification pending.
12. **Human approval authority preserved?** Yes. There is no self-approval, the protected approval is denied, the reviewer must differ from the Owner, and drafts only reach DRAFT_READY. Limitation: the final review decision is not persisted (S-3).
13. **Completed without modifying MFA or authentication?** Yes. No path in the plan touches auth or MFA.
14. **Previews connected safely?** Yes, with HMAC both ways, replay protection, HTTPS origin pinning, separate keys and no browser secrets. 11/11 offline.
15. **What prevents immediate live verification?**
    - Stage 83 is not in the runtime.
    - Atlas is unreachable.
    - The championship agent, publication, policies, route, billing and release are missing.
    - Signing keys, TRIAL_ORG and PROMPT_SHA256 are not set.
    - Live gates are off and management mode is on.
    - The TrialLens TL82_* configuration is not set.
    - The Owner has not yet authorised paid runs.
16. **Minimum remaining work:**
    - the Codex commit (patch plus manifest, optional S-1..S-3);
    - the Stage 83C overlay;
    - the Atlas access list;
    - the console governance actions;
    - the key pairing;
    - the switches;
    - the authorised runs.
17. **Studio:** 83C overlay; console records; STUDIO82_* configuration; switch to service mode.
18. **TrialLens:** TL82_STUDIO_ORIGIN, TL82_REQUEST_KEY, TL82_RESPONSE_KEY, TL82_ORG, TL82_ENABLED=preview, and analyst assignment (Analyst role in TL82_ORG). Fix the Review queue navigation defect.
19. **Authorised human action:**
    - the Atlas access list;
    - Owner and Reviewer console actions;
    - release evaluation evidence;
    - secret entry;
    - billing approval;
    - enabling live gates;
    - authorising paid runs;
    - Codex commits.
20. **Recommended next step:** Codex produces a Stage 83C commit on top of `1b43899` that includes the local console/draft patch, a regenerated manifest and S-1..S-3. In parallel, the Owner approves the Atlas access list update. Then authorise Stage 83C.

---

## Next steps

**Codex:**
1. On `triallens-stage83-studio`, create a commit whose parent is `1b43899`. Apply the supplied `stage82f_console_draft.patch` (`stage82_management.py`, `App.js`, `Championship82.jsx`).
2. Implement:
   - S-1: for HOLD and BLOCK, return only safe hold metadata;
   - S-2: record the actual model and cost on the plan audit row;
   - S-3: optional, a persisted reviewer decision bound to the correlation ID.
3. Add offline tests and regenerate `staging/pilot/source.json` and a `STAGE83C.sha256`.

**Project owner:**
1. Approve the Atlas access list additions (specific /32 entries only).
2. Approve Option B for Stage 83C.
3. Obtain the TrialLens championship organisation ID.
4. Schedule the Owner and Reviewer console session after 83C.
5. Keep all four TrialLens attempts reserved for 83G/83H.
