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


