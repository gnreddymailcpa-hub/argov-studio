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
