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


