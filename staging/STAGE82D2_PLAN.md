# Stage 82-D2: live Atlas result and preparation plan (2026-12-31)

## Live result
`python -m triallens82.atlas_scope` at ed423fc ran with STUDIO82_MONGO_AUTH_MODE=password and **PASSED** (exit 0). It checked:
- TLS with certificate verification;
- the exact readWrite role on argov_stage82_champ only;
- exact-message denials (code 8000) on test_database, admin and argov_stage82_unrelated;
- target database access.

No writes were made. Evidence:
- staging/evidence/s82d2_preflight_final.txt
- s82d2_denial_classification.txt
- s82d2_password_sync.txt

## 1. Dedicated database schema migration plan (not executed)
Source: `core/db.py ensure_schema(database=...)`, covering 36 collections with validators and indexes, plus restore_journal.state.

1. **Pre-checks**
   - atlas_scope PASS.
   - argov_stage82_champ is empty (it currently is).
   - The shared DB is never passed to the migration.
2. **Credentials**
   - The operator creates a temporary Atlas user `argov_stage82_migrator` through the Admin API with readWrite and dbAdmin on argov_stage82_champ only.
   - It is scoped to cluster argov-championship, uses `deleteAfterDate` (now + 2 h), and its password comes from a dedicated secret.
   - The runtime user is never elevated.
   - On an empty DB, ensure_schema only calls createCollection and createIndexes. collMod is needed only on re-runs, which is why dbAdmin goes on the temporary user.
3. **Run**
   - A dedicated one-off script calls `ensure_schema(database=<champ handle from atlas_scope.verified_connection-equivalent for the migrator>)`.
   - The handle is passed explicitly. There is no global db change and the shared DB is never touched.
4. **Known side effect (needs Codex/operator decision)**
   - ensure_schema seeds `model_registry` with `openai:gpt-4.1-mini` status=approved.
   - Stage 82 requires a non-default, explicitly approved model.
   - Either Codex adds a `seed_default_model=False` option for the championship path, or the Owner restricts or blocks that record through the normal model governance route after migration.
5. **Verify**
   - Collection list = the 36 expected collections + restore_journal.
   - Each validator and index name matches COLLECTIONS.
   - The runtime user can CRUD only in argov_stage82_champ.
   - Re-run atlas_scope.
6. **Revoke**
   - Delete argov_stage82_migrator immediately and confirm with a GET returning 404.
   - Record the Atlas audit or Activity Feed entry.
7. **Rollback**
   - The DB is new and isolated, so rollback is drop argov_stage82_champ (operator only).
   - The shared DB is never affected.

## 2. Agent Builder registration (blocked on Codex gate 2)
STAGE82D states that the scoped management UI/API (onboarding, Agent Builder publication, model/quota approval, policy review) is **not implemented**. Today's Agent Builder writes to the shared test_database, so registering there would breach isolation.

Required before genuine registration:
1. Codex adds a championship management route bound to the dedicated DB.
   - It is Owner-only, reuses existing Clerk sign-in, role checks and MFA, and has no shared fallback.
   - It covers: org creation, Owner and independent-reviewer membership, the verified service user as Editor, and Agent Builder save/publish.
   - It also covers: model profile, release pin, quota and the 15 policy actions.
2. Owner (you) signs in and creates the dedicated organisation in the championship scope.
3. The service identity signs up through normal onboarding, is verified, then is invited as Editor. It is not a Super Admin, and its credentials are never given to judges.
4. TrialLens agent is created in Agent Builder with static bounded-planning instructions only (no memory, notes, skills, knowledge or dataset refs).
   - A risk assessment is recorded and the lifecycle starts at draft.
   - The publication goes through the normal release workflow.
   - STUDIO82_PROMPT_SHA256 = SHA-256 of the published instructions.

## 3. Governance approval workflow (requests to prepare, approvals by humans only)
| Request | Raised by | Approved by |
|---|---|---|
| Model profile (exact pinned model, no fallback, provider receipts, cost cap STUDIO82_MODEL_LIMIT=10) | Editor/operator | Owner (you) |
| TrialLens release pin and publication | Editor | Owner + independent reviewer |
| 14 ALLOW/MONITOR policies, `conditions.capability` = each `triallens.*` ID, role=Editor | Owner draft | Independent reviewer |
| `triallens.protected_action` explicit DENY | Owner draft | Independent reviewer |
| Billing approval STUDIO82_BILLING_APPROVED | — | Owner |
| HMAC STUDIO82_REQUEST_KEY / RESPONSE_KEY (different, ≥32 bytes, secret card) | — | Owner |
| STUDIO82_ENABLED=preview, STUDIO82D_RELEASE_APPROVED | — | Owner, last, after security tests |

## 4. Security tests required before enabling
- Normal Studio regressions.
- Two-database tests: the championship path cannot read or modify shared orgs, and normal traffic cannot read championship records.
- Signed transport: replay, wrong key, clock skew, wrong org/agent/actor.
- Protected-action DENY with no callback.

## 5. Housekeeping
- STUDIO82_MONGO_URL (obsolete, holds a placeholder) is ignored in password mode. Remove it after you confirm.
- ATLAS_ORG_ID holds a malformed value and is unused.
- Atlas service-account secrets can be revoked after migration.
