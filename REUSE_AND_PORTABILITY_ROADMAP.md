# Argov Studio deployment and reuse roadmap

**Build. Connect. Operate. Govern.** Minimum agents. Maximum reusability. Controlled autonomy.

Planning record only. No deployment, spend or production capability is implied. Use PRODUCT_VISION.md, ENGINEERING_PRINCIPLES.md and SAAS_ARCHITECTURE.md alongside this plan. Enterprise pilot phases below are proposed.

## Current release

Keep 3D and Milestone 4 focused on stabilization, backup containment, database limits and verified staging. Record the deployed commit and dependency lockfiles. No provider expansion while those checks are open.

## Build and Operate — prove reuse before adding agents

R2 pins immutable skill versions and records dependencies. R3 offers Use, Duplicate and Customize. R4 requires a named owner and approval for consequential actions. Never copy credentials, conversation history or access grants with an asset. Re-evaluate permissions at execution and after a version change.

Start with a deterministic workflow for fixed steps. Add one agent when judgment is required. Add another only for a distinct permission boundary, independent responsibility or measured quality improvement. Never let an agent approve its own work.

Pilot one support agent that classifies a request, searches approved knowledge, drafts an answer and routes it for human review. Reuse the same knowledge skill in a second workflow. Test that updates leave pinned versions unchanged and suspension blocks both uses. Measure correct completions, human corrections, cost per successful case, time to completion and policy violations. Require zero unauthorized actions.

## Connect and Govern — 22B implementation order

Use the existing provider, identity and database interfaces. Each item below includes a release test. Keep incomplete features off by default. Ordinary users see approved choices and an explanation when blocked. Administrators configure capabilities in existing Settings and Govern screens.

1. **Configurable AI provider restrictions.** Evaluate platform, organization and agent permissions together. Deny by default. Verify that a disallowed provider cannot be selected through retries, fallback, drafting or background work.
2. **Regional data processing policies.** Track storage, inference, embeddings, logs, backups and external tools separately. Verify vendor coverage for each endpoint. Simulate an outage and refuse routing if the destination region is unknown or disallowed. Block unsupported residency claims.
3. **Bring Your Own API Key.** Resolve tenant-scoped secret references server-side. Support validation, rotation and revocation. Test cross-tenant isolation and absence from logs, browser responses and exports. Separate customer-paid inference from Argov charges. Never silently switch to paid platform credentials.
4. **Bring Your Own AI Model.** Register a customer-approved model endpoint and version with its context, tool and usage capabilities. Require evaluation and approval before substitution. Run the same pinned skill against two approved models and verify output contracts, costs and denial of unsupported actions.
5. **Replaceable authentication providers.** Keep internal user IDs independent of the login provider. Map verified issuer and subject to an internal identity. Test a second OIDC provider with explicit account linking, offboarding, MFA and revocation. Matching email alone cannot transfer privileges.

## Portability and enterprise pilots

6. **Data portability and export — R2 schema, R3 pilot, R5 cross-organization sharing.** Export versioned JSON with schema, dependencies and checksums. Keep personal data export separate from reusable bundles. Validate a clean import in an isolated tenant, reject altered files, require new credential bindings and fresh approval. Test rollback.
7. **Local model support — after 22B model validation.** Pilot a customer-operated runtime with a private connection. Verify inference works with external AI traffic disabled and a stopped runtime produces a clear error. A local model alone does not establish local processing for other services.
8. **Bring Your Own Database — enterprise pilot 1.** Start with a dedicated customer-managed database using a supported engine. Validate tenant isolation, transactional behavior, migration, backup recovery and revocation. A read-only business data connector is a separate feature.
9. **Customer-managed encryption keys — enterprise pilot 2.** Use tenant-specific key references in a managed key service. Document coverage of data, logs and backups. Test rotation, revocation, controlled recovery and audit evidence with synthetic data. Prohibit silent substitution of platform keys.
10. **Bring Your Own Cloud — enterprise pilot 3.** Deploy one reproducible stack in a customer account. Document control-plane dependencies, outbound data, patch ownership and incident response. Demonstrate fresh deployment, upgrade, rollback, recovery and removal of Argov access.

## Evidence and ownership

For each capability record the business owner, engineering owner, data flows, permitted roles, test evidence, cost, rollback procedure and residual limitations. Require tenant isolation and an approved deployment profile before release. Keep UI defaults simple and preserve existing branding.

## Technical references

- [Anthropic on choosing simple workflows and agents](https://www.anthropic.com/engineering/building-effective-agents)
- [OpenAI data controls and residency guidance](https://platform.openai.com/docs/guides/your-data)
- [OpenID Connect Core, section 5.7](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability)
- [RFC 8493, BagIt manifests and checksums](https://www.rfc-editor.org/rfc/rfc8493.txt)
- [Ollama local API](https://docs.ollama.com/api/introduction)
- [AWS KMS key ownership and management](https://docs.aws.amazon.com/kms/latest/developerguide/concepts.html)

These sources inform design choices. Recheck service support, regional coverage and commercial terms before each pilot.
