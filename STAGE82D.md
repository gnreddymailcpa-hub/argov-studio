# Stage 82-D1: Two-project external Atlas isolation candidate
Base: triallens-stage82-studio-combined, 6a910e78f22ee5f6011bd57559bbaba2ff968b26.
No additional Emergent application. Existing TrialLens branch cadea4f remains unchanged.
Operator approved application-level isolation subject to security testing, and at most one Universal Key verification call with maximum 0.1 Emergent credit. No calls made from this source workspace.

## Scope and limits
This candidate adds optional keyword database dependencies to the existing canonical Studio core repositories, decision engine, reviews, publication/release checks, subscriptions, model profile configuration, meter, and locks. Existing callers continue with the original database by default. Stage 82 request runtime supplies the explicit dedicated database to each scoped call. Dedicated connection is constructed only after HMAC request verification, and closes after status/run. No global database mutation, no shared fallback from the dedicated request adapter, no new policy engine. Existing middleware and normal Studio endpoints run as before, not isolated from the shared database. Both database connections exist in the same backend process; this is not a separate worker or a protection against arbitrary compromised code inside the process.

The normal Studio UI currently uses the existing database. **Dedicated human onboarding, model configuration, policy/release approval UI/API scoping, isolated startup/schema migration and recovery reconciliation, and hosted authorization regression are NOT completed.** Do not create approval records directly or use dummy identities. Provisioning must reuse actual verified Studio identities and canonical role, approval and publication paths; the new management path must explicitly bind the dedicated database and enforce owner/independent approver access. The normal project must not be deployed with this candidate until its regression and security gates pass. Do not set STUDIO82D_RELEASE_APPROVED or STUDIO82_ENABLED yet. This is not live certification.

## Atlas operator provisioning
Use a separate Atlas project and cluster, with an exact database argov_stage82_champ. Runtime principal must have only built-in readWrite on that database and be restricted to that cluster; never broad readWriteAnyDatabase/atlasAdmin/dbAdmin. Use password-based database user with a strong generated password in secret manager; no chat values. Restrict Atlas IP access list to verified actual Emergent egress for the workload (preview coverage needs confirmation). Do not allow 0.0.0.0/0. Use verified TLS and the actual Atlas SRV hostname. If schema migration needs collMod, the runtime readWrite user must not be elevated: conduct a separate operator-reviewed, database-restricted migration under separately provisioned temporary migration credentials. Revoke those credentials after migration. No clinical workbook in Mongo. Do not touch existing MONGO_URL/DB_NAME.

Secret names (placeholder only in source):
- STUDIO82_MONGO_URL: actual mongodb+srv://.../argov_stage82_champ with encoded user/password, trusted TLS, w=majority. Supported options retryWrites, w, appName, authSource=admin, tls=true.
- STUDIO82_MONGO_HOST: exact verified SRV host, e.g. a real cluster hostname ending .mongodb.net.
- STUDIO82_EXPECTED_DB_NAME: argov_stage82_champ
- APP_ENV: staging; keep current DB_NAME for normal Studio.
- STUDIO82D_RELEASE_APPROVED: unset until genuine provisioning, isolation and independent review acceptance.
- STUDIO82_ENABLED: unset.
- STUDIO82D preflight: run from backend source root with real credentials in protected environment:
  python -m triallens82.atlas_scope

Preflight is read-only. It verifies TLS connectivity, exact database-restricted role and privilege resources, denied listCollections on other databases (on Atlas, not a probe of the local shared Mongo), and own database metadata access. Driver errors are redacted. No record data returned. This is not a full application cross-tenant security test. If Atlas does not support the privilege introspection command or denies access, the check fails closed; do not bypass it. An approved schema and real provisioning records are independently required.

## Next engineering gates
1. Real preflight on existing Studio preview through approved restricted network/secret manager. No app source replacement required to run the independent preflight module in a private scratch copy.
2. Design management UI/API route for authentic, scoped identity and organisation onboarding, service user, agent builder publication, model/quota approval, 15 policy review actions and dedicated maintenance controls. Preserve normal UI and existing role/MFA checks. Perform dedicated migration then verify indexes and validator versions. Wire dedicated recovery meter/leases and global app readiness separately. No generated approval records.
3. Independently review all explicit database dependency call paths (including provisioning and error handling); execute normal Studio regressions and actual two-database security tests with authorized test organisation records, not fabricated clinical workbooks. Verify denied cross-DB reads/writes using dedicated principal against approved empty test collections; do not modify existing shared organisation records. Check no workbook, secret, or clinical detail sent to model.
4. Verify Universal Key with one tiny live call only if known maximum cost <=0.1 Emergent credit; no retries, no workbook. Inspect real response ID, exact requested/reported model, prompt/completion usage and provider provenance. A proxy ID alone does not establish upstream provider identity. No certification on missing evidence. Operator-approved direct key alternative only.
5. Human approvals and actual published asset, tenant, model route, capability policies, independent reviewer evidence, billing cap, HMAC signing keys, then hosted readiness. Enable only after independent acceptance. Use the original CPVIA workbook, exactly one authorized batch, no generated revised study. The comparison and other legitimate HOLDs remain HOLD; protected action must be real DENY.
6. Keep Azure production and existing published apps unchanged until expressly authorized redeployment. No third hosting app.

## Local evidence
Run python tests/stage82d_scoping.py and python -m compileall -q backend tests. Pure syntax/configuration/source-call assertions are not live tests. No model, MongoDB, approvals or clinical simulation. Current live certification: HOLD 0/11.


## Password-only configuration option

Use STUDIO82_MONGO_AUTH_MODE=password and STUDIO82_ATLAS_DB_PASSWORD as the raw strong Atlas database password (minimum 24 characters). Enter the password only through the secure secret card. The server fixes the username to argov_stage82_runtime, checks the separately configured STUDIO82_MONGO_HOST and STUDIO82_EXPECTED_DB_NAME, percent-encodes the password, and constructs the TLS SRV URI with majority write concern. The old STUDIO82_MONGO_URL is deliberately ignored in password mode; no fallback if the new password is missing or invalid. Remove the obsolete championship URL secret after password-only setup is verified, without touching MONGO_URL. Legacy URI mode remains available if explicitly chosen or no mode is set. Do not enable Stage 82 or redeploy the existing published app for this preflight. The real password must match the Atlas runtime user, and any rotation must be restricted to that user. No model calls, no clinical data, no generated receipts.


## Atlas managed-service denial classification

The operator reported a real TLS connection and exact runtime role on Atlas Free, with cross-database listCollections attempts denied as code 8000. Code 8000 alone is not proof of denial. In addition to standard MongoDB code 13, accept only the exact server errmsg template "user is not allowed to do action [listCollections] on [<probed database>.]" for code 8000. The exact full raw message was not supplied to Codex; this pinned template must be confirmed by the real hosted retest. Do not widen matching to arbitrary 8000 errors or messages without a database namespace. If the retest fails, return the redacted exact errmsg and code only. No credential, URI, records or model output. Password-only mode remains explicit, the old championship URL ignored, live execution disabled.

## D3 management candidate
See STAGE82D3.md for the narrow scoped setup console, explicit empty-target
migration with no default model approval, pinned real identities and independent
review steps. This is a source candidate, not approval to migrate, deploy,
enable live execution or claim application isolation certification.
