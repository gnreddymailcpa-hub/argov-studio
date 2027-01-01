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


