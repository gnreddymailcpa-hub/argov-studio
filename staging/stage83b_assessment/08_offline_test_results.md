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


