# Stage 82-F: championship management setup (prepared 2026-12-31)

## Done now (preview only; management, live, release and recovery-verified are all OFF)
- Allowed sign-in list: added `gnreddymail@gmail.com` (reviewer) and `triallens-service@argov.ai` (service). No existing account or role was changed.
- Pins in backend/.env:

  | Setting | Value |
  |---|---|
  | STUDIO82D_OWNER_USER_ID | user_3NVIuuBuP1DHamEYrsEfoHRqHwq (gnreddymailcpa@gmail.com, Google sign-in, verified) |
  | STUDIO82D_REVIEWER_USER_ID | user_3NVJ81HKZJRgbVH5wgEXrClJ84V (gnreddymail@gmail.com, Google sign-in, verified) |
  | STUDIO82_ORG_ID | b2fbd189-5778-4004-9af9-291fa7818312 (championship org, created only in argov_stage82_champ at Owner join) |
  | STUDIO82_AGENT_ID | c3105912-01b1-45a4-8113-aa0559564d17 |
  | STUDIO82D_BUDGET_USD | 1 (proposal; it takes effect only after the Owner's `billing` action) |

- Backend restarted: "Championship recovery ready; no model called". /api/readyz 200.

## Blockers
| # | Blocker | Owner of fix |
|---|---|---|
| B1 | Service mailbox `triallens-service@argov.ai` doesn't exist. argov.ai uses Namecheap Email Forwarding (MX eforward*.registrar-servers.com), and I have no Namecheap access | You (steps below) |
| B2 | Universal Key model route: model profiles require `keyEnv` to match `ARGOV_KEY_*`. The Universal Key is the Emergent-managed `EMERGENT_LLM_KEY`, and its value can't be copied into a new secret | Codex: allow `keyEnv="EMERGENT_LLM_KEY"` only for billing=managed, Stage 82 workspace and gpt-5.4-mini exact |
| B3 | The org name ("TrialLens Championship") and agent name ("TrialLens") are fixed in source. The requested names "CPVIA TrialLens Championship" / "TrialLens Clinical Intelligence" need a source change, or the current names are accepted | Codex or you |
| B4 | Reviewer independence: `gnreddymail@gmail.com` and the Owner account look related. The code enforces a distinct Clerk account, but it can't prove a distinct person | You (attest, or choose another person) |

## Owner action 1: create the service mailbox alias (Namecheap)
1. Sign in at namecheap.com and open **Domain List**. On **argov.ai**, click **Manage**.
2. Open the **Advanced DNS** tab and scroll to **Mail Settings**. Keep **Email Forwarding** selected.
3. Click **Add Forwarder**. Set **Alias** to `triallens-service` and **Forward to** to `cloud.admin@argov.ai`. Click the tick to save.
4. Wait a few minutes. Optionally, send a test email to triallens-service@argov.ai and confirm it arrives in the cloud.admin inbox.

## Owner action 2: register the service identity (normal sign-up, real email code)
1. In a private browser window, open the preview: https://argov-staging--40sc7m6l.preview.emergentagent.com
2. Tap **Sign up**, enter `triallens-service@argov.ai`, and set a new unique password. Don't use Google.
3. Enter the email code that arrives in the cloud.admin@argov.ai inbox.
4. Reply "Service registered". I will then confirm through Clerk that it is:
   - a separate user ID with a verified email;
   - not `cloud.admin@argov.ai`;
   - platform role `user`, not super_admin.

   I'll then set STUDIO82D_SERVICE_USER_ID = STUDIO82_SERVICE_USER_ID, enable **STUDIO82D_MANAGEMENT_ENABLED=preview only**, and run the security tests.

## After management is on: console steps
All three people open **https://argov-staging--40sc7m6l.preview.emergentagent.com/api/championship82/console** after signing in to the preview in the same browser. For each step, choose the **Action**, type a real **reason**, enter **parameters**, then press **Submit** and confirm.

| Order | Who | Action | Parameters |
|---|---|---|---|
| 1 | Owner | Join championship | `{}` (creates org b2fbd189… in Atlas only, quota 1–10) |
| 2 | Reviewer | Join championship | `{}` (joins as second Owner) |
| 3 | Service | Join championship | `{}` (joins as Editor) |
| 4 | Owner | Save fixed TrialLens draft | `{}` |
| 5 | Owner | Publish through governance | `{}`. If a publication approval appears, the Reviewer does step 6 |
| 6 | Reviewer | Review pending publication approval | `{"approval_id":"<from state>","decision":"approve"}` |
| 7 | Owner | Propose capability policy (×15) | `{"capability":"triallens.<name>","effect":"MONITOR"}` (or ALLOW) for: ingest, plan, quality, population, safety, event_count, compare, serious_events, discontinuation, efficacy, survival, evidence, quality_evidence, repeat_verification. For the last one, `{"capability":"triallens.protected_action","effect":"DENY"}` |
| 8 | Reviewer | Review capability policy (×15) | `{"policy_id":"<from state>","decision":"approve"}` |
| 9 | Owner | Approve configured budget | `{}`. This records USD 1 (cap_nanousd 1000000000) and the attempt limit |
| 10 | Owner | Approve and configure model profile | `{"profile":"<profile id>"}`, after B2 is fixed and the operator sets ARGOV_MODELS |
| 11 | Owner, then Reviewer | Release proposal / independent decision | Evidence scores must come from real evaluations. None are generated |

## Security tests to run once management is on (no model calls)
1. Wrong role for each action (for example a Reviewer drafting, the Service proposing, the Owner reviewing).
2. Cross-origin or non-JSON writes.
3. Query parameters.
4. A replayed join.
5. An unpinned synthetic user.
6. A maintenance-gate denial.
7. A generation mismatch after restart.
8. Concurrent commands under the per-org lease.
9. Shared DB unchanged, and championship records only in Atlas.

The Owner, Reviewer and Service steps above are performed by the real people. The agent only runs negative and denied-path tests, and never signs in as a real person.

## Remaining release gates (live stays OFF until all pass)
- B2 model route plus operator ARGOV_MODELS / STUDIO82_MODEL_* / STUDIO82_PROMPT_SHA256.
- STUDIO82_BILLING_APPROVED.
- Hosted setup tests passed and accepted by you, then STUDIO82D_RECOVERY_VERIFIED=yes.
- Signing keys STUDIO82_REQUEST_KEY / RESPONSE_KEY entered through the secure card.
- TrialLens Stage67 TL82_* configuration.
- Management switched off, then you set STUDIO82_ENABLED=preview and STUDIO82D_RELEASE_APPROVED=yes last.
- One authorised CPVIA batch.
