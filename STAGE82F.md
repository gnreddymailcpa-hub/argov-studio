# Stage 82-F: restricted managed model compatibility

Base 5fd1ffa4fdb06ea0eb3fbbb9eb9e19b9694b3d47. Source change only.
Existing names TrialLens Championship and TrialLens stay unchanged.
No account, approval, provider call, database mutation or deployment here.

The prior operator-approved Universal Key receipt is reported to contain the
exact gpt-5.4-mini model, response ID and usage, relayed by Emergent. Use the
same independently verified HTTPS chat-completions endpoint from that test,
not an assumed public URL. No second probe authorized by this patch.

For the dedicated staging profile only, set the existing STUDIO82_ORG_ID,
STUDIO82_MODEL_PROFILE, STUDIO82_MODEL_ID=gpt-5.4-mini and a non-secret
STUDIO82_MANAGED_MODEL_URL equal to that exact operator-verified complete proxy
endpoint. Configure the server-owned ARGOV_MODELS entry for workspace
org-<pinned organization UUID>, matching profile ID, provider=openai,
billing=managed, model=gpt-5.4-mini, keyEnv=EMERGENT_LLM_KEY, same exact url,
operator-verified region/rates and real releaseVersion. Preserve every other
existing profile and allowlist; append only the scoped championship entry.
Never disclose key values. Do not label the proxy response provider provenance
as independently obtained. The normal default route and ARGOV_KEY_* validation
remain unchanged. Missing/incorrect scope, model, billing, profile, secret
name, endpoint pin or environment refuses the managed profile. Inference
additionally requires the Stage 82 call path, live/release/recovery gates
and management off. Existing metering, governance and release checks remain.

Run from root:
    python tests/stage82f_managed_model.py
    python tests/stage82d5_migration_resume.py
    python tests/stage82d_scoping.py
    python tests/stage82d3_management_source.py
    python tests/stage82d4_recovery_source.py
    python -m compileall -q backend tests

Import only the changed model file, new helper, test, documentation and source
manifest into the verified preview after checking all manifest hashes.
Use the existing management console for real owner/reviewer approvals, not
direct database writes. Do not turn on management until genuine independent
reviewer and separately verified non-admin service identity are pinned.
Do not enable live execution or make a model call during this import.
No rename, shared account privilege change, production deploy or Azure update.
Hosted regression, approval, exact model/provider response contract and live
CPVIA acceptance remain pending.
