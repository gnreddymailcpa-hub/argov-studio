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


