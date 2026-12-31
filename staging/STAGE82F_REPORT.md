# TrialLens Stage 82F: consolidated import and verification report
Run 2026-12-31 20:24–20:30 UTC. No model calls, no deployment, no testing agent. Classifications: PASS / FAIL / PARTIAL / NOT TESTED / BLOCKED.

## A. Executive summary
- Stage 82F source is in place and matches e30076c. All offline suites pass.
- **Hosted championship runtime is on HOLD.** The preview pod restarted at about 20:17 UTC and its egress IP changed from 34.16.56.64 to 35.193.209.116. The new IP is on Emergent's published list but not on the Atlas allowlist. As a result:
  - the Atlas connection fails;
  - championship recovery is in HOLD (ATLAS_CONNECTION_OR_ATTESTATION_FAILED);
  - the management console cannot work.
- The CPVIA workbooks were not supplied to this job, so every CPVIA check is BLOCKED.

**Decision: STAGE 82F HOLD – PREREQUISITES REQUIRED.**

## B. Baseline (20:24 UTC)
| Item | Observation |
|---|---|
| Studio source | e30076c (parent 5fd1ffa) plus the preview-local console/draft patch (staging/codex/stage82f_console_draft.patch) |
| Health | backend and frontend RUNNING; /api/readyz 200, /api/healthz 200 |
| Switches | ON: STUDIO82D_MANAGEMENT_ENABLED, STUDIO82D_RECOVERY_ENABLED (both preview). OFF: STUDIO82_ENABLED, STUDIO82D_RELEASE_APPROVED, STUDIO82D_RECOVERY_VERIFIED, STUDIO82D_MIGRATION_APPROVED, STUDIO82_BILLING_APPROVED. Signing keys and prompt hash unset. Model execution is impossible |
| Secrets present (yes/no) | EMERGENT_LLM_KEY yes, CLERK_SECRET_KEY yes, MFA keys yes, Atlas runtime password yes |
| Auth/MFA | unchanged; not inspected beyond presence |
| Shared database | 62 orgs (the original 59 are unchanged + 3 synthetic regression orgs), usage_events 24, model_registry 1 |
| Usage counters | shared 24 (unchanged). Championship 0 usage and 0 audit (last read 10:47 UTC; live re-read BLOCKED) |

## C/D. Source verification and imported files
| Check | Result |
|---|---|
| The 5 approved files are byte-identical to e30076c (models.py, managed_model.py, stage82f test, STAGE82F.md; source.json in the pinned checkout) | PASS |
| Pinned checkout manifest revision `stage82f-managed-model-sha256:aad31cfb…26b7`, 250/250 | PASS |
| Preview differs from GitHub (details below) | PARTIAL |

Preview differences from GitHub:
- `backend/routes/stage82_management.py` (idempotent draft retry) and `frontend/src/App.js` (/championship82 route), plus the new `frontend/src/pages/Championship82.jsx`.
- The preview source.json has 251 entries but still carries the aad31cfb revision label. Codex must publish a new revision from the patch, which applies cleanly to e30076c and gives 251/251.

No new import was needed: the F delta was already applied and identical.

## E. Backup and rollback
- /root/rollback/stage82f_20261231T202757Z holds copies of all 8 relevant files, SHA256SUMS, env key names only (no values) and ROLLBACK.md.
- Earlier backups are retained.
- Runtime: Python 3.11.18, Node v24.19.0. No build artefacts changed.

## F. Database and migration readiness
| Check | Result |
|---|---|
| Live Atlas connection and attestation | **FAIL**: egress IP 35.193.209.116 not allowlisted (ServerSelectionTimeout) |
| Marker, recovery, schema and indexes, live | BLOCKED. Last verified: D5 marker `verified/stage82d3/36`, 37 collections, 0 validator or index mismatches; recovery ready until 20:17 UTC |
| Shared/production database not reachable from the championship path | PASS (source: password mode pins the host and database; atlas_scope refuses any other) |

## G/H/O. Studio integration, agent and approvals
- Last live state (10:47 UTC): org "TrialLens Championship", Owner ×2 (Owner and Reviewer), Editor ×1 (service, platform role user), and 0 agents, policies, approvals and releases. That means **no agent registration, publication or release exists yet**.
- These require the human console steps, which are now blocked by the Atlas allowlist. Result: BLOCKED.

## I. Universal Key readiness
| Check | Result |
|---|---|
| EMERGENT_LLM_KEY present (yes/no) | PASS |
| Managed profile (details below) | PASS (configuration) |
| Provider response ID and token usage support | Historical D2 evidence only, not a Stage 82F execution |

Managed profile details:
- Scoped to `org-b2fbd189-5778-4004-9af9-291fa7818312`, profile `triallens82-gpt54mini`, `gpt-5.4-mini`, billing managed.
- Endpoint `https://integrations.emergentagent.com/llm/chat/completions` (the operator-verified D2 base plus /chat/completions).
- Rates 0.75 / 0.75 / 4.5 USD per 1M tokens, releaseVersion `gpt-5.4-mini`, region `unspecified`.
- Budget USD 1 (proposal), STUDIO82_MODEL_LIMIT 10.

## J. Capability matrix
All 15 are **BLOCKED / not yet created**: 0 governance policies exist in argov_stage82_champ. Source facts:
- The capability catalog maps the 14 operational IDs to role Editor, and `triallens.protected_action` to no role.
- The TrialLens `protected_action` route calls a `forbidden` callback that is never executable.
- BLOCK is reported only on a durable explicit DENY; missing configuration gives HOLD.

Policy ID, version, risk and decision can only be reported after the Owner proposes them and the Reviewer approves them.

## K/L. CPVIA original and revised
All of A–K (11 scenarios) and the revised-workbook regression are **BLOCKED**:
- adam_test_cpvia.xlsx (expected SHA-256 2d086cb0…c4fd, 57,696 bytes) and adam_test_cpvia-change.xlsx were not uploaded to this job and are not on disk.
- No substitute workbook was used.

## M. Independent datasets (TrialLens cadea4f, offline, synthetic, not CPVIA certification)
| Suite | Result |
|---|---|
| tests/stage80_scenarios.py | PASS (details below), 2.1 s |
| tests/stage80_analytics.py | PASS: 30 generated workbooks + 30 missing-link/censor variants, 1.4 s |
| Independent openpyxl cross-check, Stage68_ADAE_ADSL.xlsx | PASS: 5 of 16 affected, identical |
| Unknown mapping (UnseenStudy, NewStudy, Stage70_Unseen, duplicate, malformed) | PASS: TrialLens returns HOLD and requests a mapping, with no guessed results |
| Instruction-like cell text, ambiguous/unsupported free-text questions | NOT TESTED offline. Free-text routing uses the live planner |

stage80_scenarios.py covered:
- 25 unseen scenario sets;
- repeat events;
- keyed revisions under row shuffle;
- duplicate-key and unequal-row HOLD;
- orphan-link HOLD;
- mapping refusal.

## N/P. Agentic workflow, security and privacy
| Check | Result |
|---|---|
| Studio offline suites: stage82f (22 rejection cases), d5 (18), scoping (24 + 13), d3, d4 (12 budget cases), db_binding (9) | 6 × PASS |
| compileall backend tests | PASS |
| Signed transport (TrialLens stage82_protocol, local test keys; details below) | PASS 8/8 |
| Server replay protection (unique-nonce insert, stage82_requests._id) | PASS (source) |
| Hosted: unsigned service status 403, signed-out readiness 401 | PASS |
| Restricted prompts (details below) | NOT TESTED (needs live planner; source shows no approval, export or delivery tool exists) |

Signed transport cases:
- valid signature accepted;
- tampered body, wrong key and wrong path rejected;
- a timestamp older than 120 s rejected;
- a malformed nonce rejected;
- the response signature differs from the request signature;
- a short secret refused.

Restricted prompts not tested: approve, prescribe, export, send externally, override.

## Q. Layouts (Studio sign-in; the TrialLens Stage67 UI is a separate project, NOT TESTED)
| Width | Result |
|---|---|
| 768, 820, 1024, 1440 px | PASS (no horizontal overflow) |
| 390 px | FAIL (minor): the Clerk sign-in card overflows by 24 px |

/championship82 signed out redirects to /sign-in: PASS.

## R/S. Performance and cost
- Sign-in page loads in about 4.0 s at each width. The offline suites ran in 0.03–2.1 s each.
- Model attempts 0, successful 0, failed 0, input/output tokens 0, metered cost USD 0. Emergent development credits are not visible to this tool and are not reported.

## U. Defects and observations
1. Hosted Atlas allowlist is missing the current egress IP (blocking).
2. The preview manifest label is stale versus its 251 entries (Codex revision needed).
3. 390 px sign-in overflow (minor).
4. Pending from the previous review: management doesn't require Studio MFA elevation; join/draft/publish are non-atomic (Codex).

## V. Operator actions
1. **Approve adding 35.193.209.116/32 to the ARGOV Championship Atlas access list.** It is on Emergent's published stable egress list. Optionally pre-add all published /32 egress IPs so a pod move doesn't break Atlas again.
2. Upload adam_test_cpvia.xlsx and adam_test_cpvia-change.xlsx privately.
3. Codex commits the console/draft patch with a new manifest revision.
4. Human console steps: Owner draft and publish, Reviewer approval, 15 policies, budget, model profile, release with real evaluation evidence.
5. Then signing keys through the secure card, TrialLens Stage67 TL82 settings, recovery-verified, and the live switches set last by the Owner.

## W. Live certification projection (after all gates)
- 10 managed calls (the protected-action scenario is denied before any model call).
- Hard ceilings: STUDIO82_MODEL_LIMIT 10 and STUDIO82D_BUDGET_USD 1 (cap 1,000,000,000 nanousd).
- Maximum cost is ≤ USD 1.00 by construction. The per-call token limit is set by the Stage 82 planner code and needs confirming at release.

## Totals
PASS 20 · FAIL 2 · PARTIAL 2 · BLOCKED 16 · NOT TESTED 2

## Readiness decisions
| # | Area | Decision |
|---|---|---|
| 1 | Source import | PASS |
| 2 | Offline technical verification | PASS |
| 3 | CPVIA deterministic | BLOCKED |
| 4 | Studio governance | BLOCKED |
| 5 | Universal Key compatibility | PARTIAL (configured; execution not verified) |
| 6 | Genuine managed-model execution | BLOCKED |
| 7 | Human approval workflow | BLOCKED |
| 8 | Championship demonstration | BLOCKED |
| 9 | Real clinical data | NOT READY |
| 10 | Production | NOT READY |

**STAGE 82F HOLD – PREREQUISITES REQUIRED**
