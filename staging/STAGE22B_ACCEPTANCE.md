# Stage 22B Acceptance Report: Emergent preview of 826f5fa (16 Dec 2026)

**Verdict: FAIL (not accepted).** The preview runs `826f5fa` plus three unpublished local fixes. Paid development is paused.

## 1. Results by area
| Area | Result | Evidence |
|---|---|---|
| Build: backend start, frontend production build | PASS | supervisor logs; `yarn build` OK |
| Automated tests: 33 passed, 1 skipped | PASS | `evidence/s22b_pytest.txt` |
| Onboarding: welcome page, single STAGING banner (390 px and desktop) | PASS | `evidence/s22b_welcome_390.jpeg`, `evidence/s22_welcome_desktop.jpeg` |
| Team execution | NOT VERIFIED in a hosted browser | server tests only |
| Background scheduling | NOT VERIFIED in a hosted browser | server tests only |
| Governance | PARTIAL | earlier persona journeys; tests |
| Administrator controls (pause/resume) | NOT VERIFIED | needs admin@argov.ai with MFA |
| Integrations (no credentials configured) | NOT VERIFIED in a hosted browser | catalog disabled because `ARGOV_CONNECTORS` is not set |

**Why the browser checks failed:** the hosted sign-in did not complete in the last screenshot run (Clerk did not keep the session), so the Studio pages could not be captured.

**Independent review:** iteration 7 (`.emergent/testing/reports/iteration_7/run-report.json`) was code review only. It executed no cases and reported 7 HIGH, 17 MEDIUM and 1 LOW findings.

## 2. Unpublished local fixes in the preview (relative to 826f5fa)
| Fix | Files | Status in Codex 4f94b49 |
|---|---|---|
| **R-BUG-128:** rejected or pending republish shown as Published after reload. `chatRevision` was excluded from the status hash | `core/publication_status.py` (1 line) | **Not in 4f94b49.** `present()` still adds `chatRevision` before `request_status()` hashes the draft. **Carry this line over when importing** |
| **R-BUG-151:** organisation activity and tool logs lost on reload | `studio_ui/cloud.js` | **Same fix in 4f94b49.** Codex's version is equivalent and also has wording changes; use Codex |
| **R-BUG-147:** team plan and specialist results discarded | `core/team_runtime.py`, `studio_ui/teams.js` | **Fixed differently in 4f94b49** (`plan` + `contributions`, shown as run notes). Use Codex and drop mine |

No other local changes differ from `826f5fa`. Database, authentication, `.env` and user data are untouched.

## 3. The seven HIGH findings, mapped to 4f94b49
| ID | Finding | Component | Status in 4f94b49 |
|---|---|---|---|
| R-BUG-153 | After a process crash, request slots with `expires_at=null` block startup reconciliation, so unreconciled charges and interrupted schedules remain | `core/gate.py`, `server.py` | **Partly addressed.** `process_owner.py` recovers tagged dead processes on the same boot, PID namespace and user. Foreign or old holders still need an operator |
| R-BUG-157 | A crash during budget accounting leaves the platform-wide lease held, so all AI runs return 503 | `core/safe.py`, `core/meter.py` | **Partly addressed.** Same mechanism and limit as R-BUG-153 |
| R-BUG-158 | A crash mid-save leaves the workspace lease held, so later saves fail with a conflict indefinitely | `core/safe.py`, `routes/studio.py` | **Partly addressed.** Same mechanism and limit as R-BUG-153 |
| R-BUG-118 | An operator correction changes event cost outside the budget lease, so the spending cap can be exceeded | `core/meter.py` | **Open.** Not mentioned in 4f94b49 |
| R-BUG-115 | A crash after a paid reply leaves only the estimated hold, so actual token counts are lost | `core/meter.py`, `routes/studio.py` | **Open.** Residual risk: charged at the reserved maximum, never under-charged. A risk acceptance decision is needed |
| R-BUG-127 | A crash after recording the publish intent lets startup publish after the approval has expired, without re-checking | `routes/studio.py`, `core/assets.py`, `core/governance.py` | **Open.** Not mentioned in 4f94b49 |
| R-BUG-128 | Builders with remembered chats see a rejected version as Published after reload | `core/publication_status.py` | **Open in 4f94b49.** The policy-fingerprint change does not remove `chatRevision` from the hash. Fixed locally (section 2) |

## 4. MEDIUM and LOW findings (iteration 7)
| ID | Finding | Status in 4f94b49 |
|---|---|---|
| R-BUG-147 | team plan and specialist results discarded | Fixed |
| R-BUG-148 | failed specialist not identified | Open |
| R-BUG-149 | Viewer cannot repeat workflows | Open |
| R-BUG-150 | `/welcome#manage` | **Not a defect** (administrator queue by design; users use `/support`) |
| R-BUG-151 | activity and logs lost on reload | Fixed |
| R-BUG-152 | live restore leaves schedules active | Open |
| R-BUG-154 | suspended specialist detected after the manager call has already been charged | Open |
| R-BUG-143 | missing index on pending ledgers | Open |
| R-BUG-155 | missing index on the support queue | Open |
| R-BUG-156 | acceptance report and screenshots | This report |
| R-BUG-159 | refused connector attempts not audited | Open |
| R-BUG-160 | suspended agent in mixed interactive workflows | Open |
| R-BUG-161 | MCP structured content dropped | Open |
| R-BUG-162 | deleted account's schedules keep running | Open |
| R-BUG-163 | schedule claimed during a pause never resumes | **Addressed** (`schedules.py`, test added) |
| R-BUG-164 | reviewer not sent the manager's plan | Open |
| R-BUG-165 (LOW) | branded organisations hide the Explore link | Open |

## 5. Blockers before importing 4f94b49 (nothing imported yet)
1. **New Python packages** (Stage 25): `pypdf==6.21.4`, `python-docx==1.2.0`, `openpyxl==3.1.5`. These are not installed in the preview. Installing them is free, and the import needs them.
2. **R-BUG-128 local line:** carry it over, otherwise the fix regresses.
3. **Optional configuration:** `ARGOV_MODELS` (Stage 24 model routes) and `ARGOV_CONNECTORS` stay unset. The code tolerates both being absent.
4. **Endpoints returning 501:** Codex notes that `/api/security` and `/api/legal?preference` return 501. Their intended scope needs confirming.
5. **Preview database:** mongod is limited to 1,024 open files and crashes under the test suite. A temporary raise to 65,536 resets when mongod restarts. This affects the preview only.
6. **Hosted acceptance still missing:**
   - role journeys;
   - persistence of activity and publication status after reload;
   - elapsed scheduled execution;
   - administrator MFA (admin@argov.ai).

## 6. Cost
- **Comparing commits and producing this report:** no additional paid development was done.
- **Import:** about 3–5 credits. This covers copying files, installing packages, keeping the R-BUG-128 line and rerunning the suite.
- **Hosted browser acceptance:** about 15–20 credits.

Neither will start without your approval.
