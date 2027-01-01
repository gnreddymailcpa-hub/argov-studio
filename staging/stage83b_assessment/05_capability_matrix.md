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


