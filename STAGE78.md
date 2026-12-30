# TrialLens Stage 78 | Governed local planning

Synthetic demonstration only. The sole preview runtime change from d6517f0d543fe4dc2d34555f4825950ebc676673 is frontend/workspace.html. No hosted settings, access controls, backend, deployment, upstream repositories or cloud models were changed. Preserve Stage 77 for rollback. Historical checksums describe their own revisions.

## Two execution environments

The optional offline CPU lab in [local78](local78/README.md) runs actual Qwen inference in an isolated Chromium workflow, using a Python binding to llama.cpp and the approved GGUF digest. Its synthetic session and local policy exist only in that intercepted lab. It cannot submit a report to a live account. The private desktop launcher requires an installed model, never fetches weights and uses no paid inference.

The hosted workspace preserves its existing runtime policy. Browser inference requires explicit browser permission in the configuration, user opt-in and an already available device LanguageModel API. There is no network fallback or connection from a hosted page to the CPU binding. With preview AI disabled the demonstration remains rules-only. Native browser inference and hosted Stage 78 are unverified.

## Decision path

1. The workspace checks restrictions, objective, mappings, budgets and revision alignment. It supports quality, safety and revision workflows. Exact event counts and repeating the previous scope deliberately bypass the model. Use the separate investigation field for column-specific work.
2. A local prompt contains fixed instructions and the user's synthetic objective. Workbook rows, headers and findings are not appended. The rule engine independently determines scope and constrains the number of primary tools. Qwen chooses from ordered sequences of that length. One tool has three possible choices, two tools have six, and three tools have six orders for the same set. A three-tool scope match is guaranteed by construction.
3. The workspace compares the proposal to the authorised set and explicit sequence. It rejects a recognised mismatch and falls back to the deterministic plan. An unregistered plan reaching the gate blocks. Model unavailability or timeout uses local rules. Expand Planning and permissions for the proposal, authorised order, actual tool admissions and final outcome.
4. Read-only checks execute within the existing 12-call, 20-second budget. Findings trigger registered follow-ups for missing values, exceptions and repeated events. Deterministic reconciliation withholds inconsistent results. The agent cannot approve, prescribe or send records. A human must independently review drafts. Built-in restrictions and synthetic-data labels do not constitute a clinical security boundary.

## Repository compatibility

ARGOV AI Governance supplies the typed policy semantics. The embedded subset supports string eq, ne and in with deny before review before allow and default deny. The configured synthetic context is a demo assumption. Agent Factory's gateway design informs the pre-dispatch allowlist and parent dependency checks. The offline compatibility test validates decision fixtures against its v1 schema. The fixtures have deliberately expired timestamps. They are never used as grants. No server gateway, signing, real tenant validation or live policy publication is claimed.

Obtain the following pinned Git blobs from authorised checkouts under gnreddymailcpa-hub. The test checks blob identities before importing the reference engine.

- argov-ai-governance backend/core/typed_policy_engine.py at c50ee07a0924e03a151038293fb798c4f79310ab
- argov-ai-agent-factory contracts/v1/tool-authorization-decision.schema.json at 1fd7c65500171d2035687ab839784eb919b15820

    python3 tests/contracts78.py "$GOV_PY" "$FACTORY_SCHEMA"

All 83 contexts matched the reference interpreter. The corresponding ALLOW, APPROVAL_REQUIRED and DENY fixtures passed JSON Schema validation. The invalid HOLD wire value was refused. Local HOLD is a review state.

## Reproduction

Use an isolated checkout with Node, Python 3.12, Chromium, Playwright, openpyxl and jsonschema. Use private absolute paths ORIGINAL and REVISED to the synthetic CPVIA files. Run serially.

    export TL67_KILL_SWITCH=on
    sha256sum -c STAGE78.sha256
    (cd frontend && node --check server.js && node build.js)
    node tests/kernel74.mjs
    node tests/policy76.mjs
    for suite in stage78 stage77 stage76 stage75a stage75 stage74 stage73; do python3 tests/$suite.py "$ORIGINAL" "$REVISED" || exit 1; done
    python3 tests/check_hosted75a.py

Use tests/verify.py only in its isolated mock environment with backend on PYTHONPATH and no real services or credentials. The policy76 test replays historical results. Stage 78 replays scripted responses and recorded CPU proposals. Only local78/check.py and local78/benchmark.py require live offline inference.

## Findings

| Raw model experiment | Correct tool set | Exact sequence |
|---|---:|---:|
| Stage 76 historical | 67/100 | 58/100 |
| Stage 78 unrestricted length within 15 plans | 62/100 | 61/100 |
| Stage 78 rule-constrained length | 100/100 | 99/100 |
| Additional 18 constrained objectives | 16/18 | 11/18 |

The 100 prompts reuse 20 questions with five introductions. The additional set has 18 new objectives including all two-tool and three-tool orders. The 95% general planning goal remains open. These are model proposals, not clinical accuracy measures. Concurrent CPU runs distorted timings. Do not use their elapsed times as performance targets.

The successful local browser run made five real Qwen calls over both CPVIA workbooks, NewStudy and an inventory fixture. No unexpected browser request was observed. The original and revised CNSR checks yielded 8 then 5 of 120, missing 0 then 3, total needing review 8 both times. ADTTE R38, R48 and R57 became blank. Safety remained 42 of 57 (73.7%). NewStudy had four headache reports across three people. The inventory had one missing value and no safety mapping.

The regression tests cover 170 profiles, 25 generated variants and 25 independent files. Stage 75A waits for the actual responsive panel parent. Stage 76 now injects the same out-of-scope proposal in the new named format. Earlier runs included an obsolete letter fixture, a collapsed execution log assertion, a workbook reload race and a Stage 73 four-second timeout under CPU contention. The tests use the corrected fixture, DOM text and explicit readiness checks. Stage 73 passed unchanged in isolation.

Replaying the 18 additional Qwen proposals in Chromium against aligned CPVIA workbooks produced the intended primary tool sequence in 18/18. Eleven proposals were accepted and seven were rejected and replaced by the deterministic sequence. This replay did not call the model again.
