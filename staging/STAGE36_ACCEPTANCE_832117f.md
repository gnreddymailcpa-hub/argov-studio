# Stages 32–36 Hosted Acceptance and Private Pilot: candidate `832117f` (17 Dec 2026, UTC 05:20–05:35)

**Environment:** Emergent preview `argov-staging--40sc7m6l.preview.emergentagent.com`.

**Commit:** imported `832117fbd3a4b6f50abb13ce59c18fbd4af70964`. The pilot kit's application baseline is `5f5031111a6a0a632014bbdaae9dbd194f101dcc`.

**Preserved and disabled:**
- `emergent/` only was imported (22 files changed).
- Kept as they were: database, Clerk, credentials, `.env` (Super Admin `cloud.admin@argov.ai`) and branding.
- Off: payments, providers and publishing. Nothing was pushed or published, and no application code was changed.

## Results
| # | Area | Check | Result | Evidence |
|---|---|---|---|---|
| 1 | Source | `pilot/test_check.py` self-test | PASS | `evidence/s36_pilot_selftest.txt` |
| 2 | Source | `check.py --root /app`: 176 expected files, 0 mismatches against 5f50311 | PASS (exit 2 by design: hosted evidence incomplete) | `evidence/s36_pilot_source.txt` |
| 3 | Source | anonymous HTTPS probes (`--origin` preview): 5/5 | PASS (exit 0) | `evidence/s36_pilot_probes.txt` |
| 4 | Regression | full suite on the local disposable test databases: **64 passed** | PASS | `evidence/s36_pytest.txt` |
| 5 | Security | `test_stage35.py` + `test_release_controls.py`: **11 passed, 0 skipped** | PASS | `evidence/s36_security_tests.txt` |
| 6 | Database | `check_mongo_limit.py`: **1024** on arrival (exit 1). Raised temporarily to 65,536 for testing | FAIL (platform) | `evidence/s36_mongo_limit_before.txt` |
| 7 | Recovery | backup → seal (Fernet key held only in the session) → unseal → `recovery_drill.py` on a separate disposable mongod (port 27099): `ok: true`, 3.86 s | PASS | `evidence/s36_recovery_drill.json` |
| 8 | Recovery | restored counts equal the source (organisations 12, memberships 21, assets 19, approvals 6, workspaces 18). A sample organisation and asset revision match. `audit_log` has 100 vs 99 (+1 drill entry) | PASS | same |
| 9 | Recovery | drill database dropped, drill instance removed, plaintext copies removed. Only the sealed copy remains, at `/root/argov-secure-backups/s36_*/sealed` (outside Git) | PASS | — |
| 10 | Readiness | `/api/readyz` returns 200 | PASS | `evidence/r36_pilot_hosted.json` |
| 11 | Pilot 1 | Editor and Viewer join by invitation; only the Owner reads plan limits (500) | PASS | same |
| 12 | Pilot 2 | Editor imports `returns.csv` and submits. Self-approval is denied; Owner approves v1. A separate organisation gets 404 | PASS | same |
| 13 | Pilot 3 | approved document linked; Returns published | PASS | same |
| 14 | Pilot 3 | AI answer "30 days" with citation | BLOCKED | AI usage not authorised for this run |
| 15 | Pilot 4 | refund review held. Self-approval and Viewer approval denied; Owner approves once; output "Ready for review"; replay 409. Audit shows requester, approver (alice) and executor (bob) | PASS | same; `r36_editor_reviews_desktop.jpeg` |
| 16 | Pilot 5 | Viewer cannot run, edit, approve or open Operations | PASS | same |
| 17 | Pilot 5 | Reviews reloaded on desktop and phone (390 px). Owner sees decision controls; Editor sees "Only an eligible independent approver can decide" and no controls; no horizontal overflow; return to Governance keeps the organisation | PASS (phone emulated) | `r36_owner_reviews_*.jpeg`, `r36_editor_reviews_*.jpeg` |
| 18 | Pilot 6 | Operations export omits the private input `case-36-private` | PASS | `r36_pilot_hosted.json` |
| 19 | Tenant | Editor and Viewer cannot read the separate organisation; removing the Viewer stops access immediately | PASS | same |
| 20 | Pilot 6 | cleanup: pending request rejected, test members removed, no schedules remaining | PASS | — |
| 21 | Security headers | Studio API: CSP with `frame-ancestors 'self'` and Emergent origins, `nosniff`, `no-referrer`, `no-store`. **The React shell `/` sends no CSP, `nosniff`, referrer policy or frame protection. No HSTS on any response from the preview** | FAIL (observation) | `evidence/s36_headers.txt` |
| 22 | Privileged access | real Super Admin MFA; Staging checks → Check deployment; session end | BLOCKED | needs `cloud.admin@argov.ai` |
| 23 | Governance | suspended Owner cannot approve (needs a second Owner account) | NOT RUN | — |
| 24 | Continuity | region, capacity, alert delivery, deployed commit, redeploy and repeat | BLOCKED | not deployed; needs platform support and approval |
| 25 | Physical Android | — | NOT RUN | emulation only |

**Totals:** 20 PASS, 2 FAIL (#6 platform, #21 headers), 3 BLOCKED, 2 NOT RUN. The pilot's privacy and permission checks all passed, so the pilot stop rule was not triggered.

## Failures and estimated remediation (not started)
| Item | Owner | Estimate |
|---|---|---|
| #21 React shell security headers (CSP, `nosniff`, referrer policy, frame-ancestors) and HSTS. HSTS may come from the production ingress; verify after deployment | Codex or this workspace | about 2–3 credits including a retest |
| #6 Persistent MongoDB open-file limit at 64,000 or more | Emergent platform support | no credits; preview only. Production uses managed Atlas |
| #14 one authorised AI citation check | — | under 1 credit if approved |
| #22–24 administrator MFA, deployed evidence, redeploy, repeat | you and the platform; hosting approval | hosting per your later approval |
