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
