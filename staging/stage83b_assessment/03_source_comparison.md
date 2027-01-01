## D. GitHub source and commit verification

| Check | Result | Evidence |
|---|---|---|
| Repository `gnreddymailcpa-hub/argov-studio`, branch `triallens-stage83-studio` head | `1b43899cd648bfe46c0e79507a1d8488a7ca9ecb` = approved | `git rev-parse origin/triallens-stage83-studio` |
| Branch `triallens-stage83a` head | `b075e03c8914cb1443c4415cb4b037793b82adc2` = approved | `git rev-parse origin/triallens-stage83a` |
| Repository structure | Studio root = repository root (`backend/`, `frontend/`, `tests/`, `staging/`). `argov-studio` entry is a git submodule pointer (gitlink `e4e066e`), not the application root | `git ls-files -s` |
| STAGE83.sha256 (5 files) | **PASS 5/5** | `sha256sum -c` |
| `staging/pilot/source.json` at 1b43899 (253 files, revision `stage83-safety-sha256:6db034b9…`) | **PASS 253/253**, 0 missing | script |
| Delta 1b43899 vs e30076c | 6 files: STAGE83.md, STAGE83.sha256, stage82_service.py (+28/-10), safety83.py (new, 113), source.json, tests/stage83.py (new) | `git diff --stat` |
| TrialLens STAGE83A.sha256 at b075e03 | **PASS 25/25** | `sha256sum -c` |
| TrialLens STAGE83.sha256 at b075e03 | 5 frontend/test files differ. Expected, because STAGE83A.md states it supersedes those paths | STAGE83A.md |
| Documentation read | STAGE82, 82D, 82D3, 82D4, 82D5, 82F, 83 (Studio); STAGE83A (TrialLens) | checkout |

Stage 83B is an assessment name only; no Stage 83B branch was assumed or created. Nothing was pushed.

---



## E. Runtime compatibility and file-level differences

| File path | Existing (runtime) | Target (1b43899) | Difference | Required action | Risk | Rollback |
|---|---|---|---|---|---|---|
| backend/routes/stage82_service.py | `4e97eb90` (= e30076c) | `feab63c8` | Adds `safety83` import, `workspace` field, lens scoping, normalize, scoped dispatch, serious repeat check, status returns workspace/published version/model | Apply approved file (clean, base identical) | Low | Restore `4e97eb90` |
| backend/triallens82/safety83.py | missing | `f769946f` | New deterministic safety lens | Add | Low | Delete |
| tests/stage83.py | missing | `c3e08480` | New offline test | Add | None | Delete |
| STAGE83.md / STAGE83.sha256 | missing | `f7e30663` / listed | Docs/manifest | Add | None | Delete |
| staging/pilot/source.json | `3d73c6b1` (local 251-file refresh) | `14ff5910` (253 files) | Target lists upstream `stage82_management.py`/`App.js` hashes, not the local patch | Codex must regenerate a manifest that includes the console/draft patch | Medium (manifest integrity) | Restore local file |
| backend/routes/stage82_management.py | `6585954c` (local draft-retry patch) | `dd723eb8` | Local customisation not upstream | Keep local; Codex to commit patch upstream | Medium | Keep backup |
| frontend/src/App.js | `cffe7c9e` (local) | `457a14bc` | Local Championship82 route | Keep local; commit upstream | Low | Keep backup |
| frontend/src/pages/Championship82.jsx | present (local) | absent | Local React console | Keep local; commit upstream | Low | Keep backup |
| All other 247 manifest files | equal | equal | none | reuse | — | — |

Dependencies: none new (safety83 uses stdlib plus existing `stage80_analysis`; tests use openpyxl, already present). API registration: unchanged router (`/api/internal/triallens82/status|run`), already included in `server.py` L110. Database: no migration, no new collection. Model routing: unchanged. Governance contract: unchanged (same 15 capability IDs; lens maps views onto existing IDs).

- **A. Reuse unchanged:** 247 files, including all `core/*`, `triallens82/*` except safety83, `stage82_management` logic, protocol, managed_model.
- **B. New files:** `backend/triallens82/safety83.py`, `tests/stage83.py`, `STAGE83.md`, `STAGE83.sha256`.
- **C. Limited modifications:** `backend/routes/stage82_service.py` (approved diff). Recommended additions for Codex (not in 1b43899): see S-1..S-3.
- **D. Configuration only:** all items in T marked REQUIRES CONFIGURATION.
- **E. Human approvals:** Owner draft/publish, Reviewer publication approval, 15 capability policies (Owner propose → Reviewer approve), model profile, budget approval, release with real evaluation evidence, live-gate switch.
- **F. Must remain untouched:** `clerk_auth.py`, `core/admin_mfa.py`, `core/authz.py`, `core/governance.py` semantics, shared DB, Azure production, published apps, DNS, existing users/roles, existing 59 orgs.

---


