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


