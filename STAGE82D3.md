# Stage 82-D3 management candidate, not a hosted acceptance

Base ed423fc. Reuses existing canonical Studio repositories, model configuration,
policy evaluator, publication state, release review and audit. The fixed TrialLens
draft and operator console are a narrow additional Agent Builder entry point, not
a new governance engine. Normal Studio routes and database remain unchanged.
Application-level isolation only. Existing auth and outer middleware use shared
infrastructure as before; authentic sign-in may update ordinary identity/session
metadata. No shared organization creation, policy changes or clinical data.

## Migration gate (separate authorization needed)

In the existing ARGOV Agentbuilder Govern Staging project only, first review
the commit in a scratch checkout. Confirm the dedicated Atlas runtime preflight
still passes in password mode. Remove only obsolete STUDIO82_MONGO_URL after
operator consent; never remove MONGO_URL. No new Universal Key test.

Keep all live and management switches unset. Review schema/index requirements
against the Atlas tier. Provision an expiring database-scoped temporary
argov_stage82_migrator with exactly readWrite and dbAdmin on the dedicated
database (if Atlas cannot supply the needed exact privileges, HOLD). Never
elevate the runtime user. Set STUDIO82D_MIGRATOR_PASSWORD securely, plus
STUDIO82D_MIGRATION_APPROVED=yes ONLY after actual operator approval, then
run python -m triallens82.migrate_championship from backend. This first migration
requires an empty target, verifies cross-database listCollections refusals,
creates canonical collections, validates their schema/index definitions, requires
empty model registry, writes an explicit versioned schema marker. No implicit
gpt-4.1-mini or any model approval. Any partial migration must remain HOLD
pending explicit repair review; do not drop or reset a database. Revoke the
temporary migration user and remove its secret/authorization after the attempt.
Retest runtime Atlas privileges. Do not import into the published workload until
source and normal Studio regression tests and operator redeploy approval.

## Setup gate

After successful migration, real sign-in, and approved preview-only import,
configure these server-side pins from actual verified accounts:
STUDIO82D_OWNER_USER_ID, STUDIO82D_REVIEWER_USER_ID, STUDIO82D_SERVICE_USER_ID
(the latter equals STUDIO82_SERVICE_USER_ID). All three unique. Operator
selects actual fresh UUIDs for STUDIO82_ORG_ID and STUDIO82_AGENT_ID. These
are identifiers, not approvals. No synthetic users or credentials. Configure
the approved exact non-default model profile via existing ARGOV_MODELS and
model secret reference, STUDIO82_MODEL_PROFILE, STUDIO82_MODEL_ID,
STUDIO82_MODEL_LIMIT (1..10) and approved STAGING_AI_BUDGET_USD. No model calls.
Enable STUDIO82D_MANAGEMENT_ENABLED=preview for setup only, not live runtime.

With the normal Studio authenticated session open, use
/api/championship82/console. Owner initializes one organization; independent
Reviewer and service Editor sign in themselves and join. Owner saves fixed
draft, approves configured model and billing, and publishes via canonical
governance. If canonical approval is required, reviewer decides the actual
pending request and Owner retries publication. Owner proposes all 15 explicit
capability policies, one action each; proposals are disabled. Reviewer approves
or rejects each actual version. Owner submits genuine release evaluation
evidence via canonical release command; reviewer independently decides.
Never enter invented evaluation scores or fabricate audit records.
Read actual prompt hash for STUDIO82_PROMPT_SHA256; do not set live.

## Remaining blockers

The console is deliberately minimal and uses same-origin authenticated calls.
Local checks are source/configuration and syntax only. Hosted identity, role
denial, CSRF, concurrent/partial writes, Atlas migration tier compatibility,
cross-database read/write probes, normal Studio regression, real approval
actions and independent review are NOT tested. Dedicated recovery/reconciliation
must be implemented and verified before STUDIO82D_RECOVERY_VERIFIED=yes;
do not set this based on source checks. Budget, release and policy evidence
must match actual records. Turn setup switch off before runtime. Do not set
STUDIO82D_RELEASE_APPROVED or STUDIO82_ENABLED, and do not connect TrialLens
until operator/security acceptance and recovery gate pass. No model calls or
clinical execution in this candidate. CPVIA live certification remains 0/11.

## D4 update
See STAGE82D4.md. The dedicated recovery candidate supersedes the earlier
missing-recovery source blocker, but hosted verification remains required.
Use STUDIO82D_BUDGET_USD instead of STAGING_AI_BUDGET_USD for championship
billing and runtime cap. Operator migration authorization remains separate.
