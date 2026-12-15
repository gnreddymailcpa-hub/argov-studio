# Argov Studio · Private pilot security and privacy

## Release decision

Keep the Site owner-only. Do not accept production customer data or live payments. Stage 19 is an engineering baseline. It does not establish legal compliance or supply an independent assurance opinion.

## Access and recovery

Sites controls authentication and the audience. The first authenticated request matching the server-side ARGOV_ADMIN_EMAIL binds that account's stable Site ID. Subsequent platform administrator checks require both. Verify the owner in a separate browser before adding any pilot users. During a change of ownership, restrict the audience, verify both principals independently, preserve change evidence, update the identity record and email under approved change control, redeploy and verify that prior access has ended. Never reset identity automatically.

Organization membership and workspace roles are enforced by the Worker. Editors share the full workspace. Invite codes expire in seven days. On offboarding revoke membership, pending invitations and Site access, then rotate any shared provider credentials. Downloaded copies cannot be recalled. Sign out on shared devices. Idle expiry clears in-memory provider keys only. It does not end the Sites login. Request pauses do not undo external side effects.

## Data map and retention

| Records | Purpose and access | Retention and disposal |
|---|---|---|
| Signed-in identity, organization roles and invites | Access control and collaboration | Remove access on departure. Expired invite records are cleaned on organization updates. |
| Agent prompts, references, memory and workflows | Personal owner or shared editors | Until removed. Recall is optional and capped at 12 saved messages per chat. Personal reset replaces the workspace only. |
| Execution metadata | Monitoring and support | Last 500 tool and AI events, 30 runs per workflow or team. One-time pruning available. |
| Cost, sandbox transactions and marketplace | Quotas, tests and distribution | Separate records. Meter keeps monthly totals and 200 recent attempts. Review deletion requests manually. Listing removal cannot recall installed copies. |
| Privacy requests | Rights handling, keyed to authenticated ID | Open records persist. Closed retention defaults to manual. Positive day limits hide expired records and remove them on the next security mutation. |
| Admin history | Accountability | Last 200 security events, 200 changes per organization. These are bounded operational records, not immutable audit evidence. |
| Session keys | User-authorized provider access | Cleared on reload, explicit action or idle expiry. Do not place secrets in ordinary workspace fields. |
| Downloads and legacy browser records | Portability and recovery | User controlled. Encrypted backup is separate from plain agent exports and invoices. |

Model calls use the supplied context, tools and memory with store disabled. Provider retention, logs, location, subprocessors, encryption at rest and contractual terms require separate verification. No claim of zero retention. Treat model and connector outputs as untrusted. Review all outgoing requests. Do not include sensitive data unless the provider and purpose have been approved. Custom REST and MCP access is browser-side. The external pause is enforced server-side for managed API actions and checked by the UI before browser calls. It is not a network firewall.

## Incident and privacy response

1. Assign an incident lead and privacy contact. Record UTC discovery time, scope, affected tenants, categories and initial containment. Pause affected integrations and AI. Restrict Site access and isolate affected organizations. Avoid copying prompt content, credentials or unnecessary personal details into tickets.
2. Preserve evidence in a restricted independent location. Revoke compromised credentials at the provider, rotate applicable secrets and review deployment, admin, usage and provider histories. Determine whether data was accessed or changed.
3. Have qualified counsel assess controller and processor duties, applicable jurisdictions, current commencement dates and reporting deadlines immediately. Where GDPR Article 33 applies, evaluate supervisory notification within 72 hours of awareness and document the risk decision. Evaluate high-risk individual notices without undue delay. Check applicable Indian DPDP, CERT-In and contractual reporting separately.
4. Restore a known-good release. Test data integrity and permissions using synthetic accounts. Re-enable one service at a time with owner approval. Record remediation and follow-up.
5. Review the request inbox daily during the pilot. Verify the requester and authority for shared records. Check all data categories, legal holds, exports and processor copies. Respond through the inbox, explain any refusal and available escalation. Closing a ticket performs no erasure. Never request identity documents through the free-text field.

## Recovery exercise

Export a personal encrypted backup using a unique passphrase held separately in a password manager. Use only trusted files. Test restoration in an isolated pilot workspace with synthetic records, then compare agent counts, saved notes and settings. AES-256-GCM authenticates the ciphertext. PBKDF2-SHA256 uses 600,000 iterations with a random salt. The file does not restore organizations, account membership, metering, marketplace, security or billing records. Arrange independent encrypted infrastructure backups, recovery time and recovery point targets, key management and a hosted restoration drill before onboarding customers. Reverting source alone does not restore customer data.

## Mandatory review before a commercial release

- Obtain legal review of pilot notices, terms and applicable GDPR and Indian DPDP obligations. Document actual processing purposes, legal bases, consent and withdrawal flows, grievance handling, children’s data restrictions, international transfers, processor agreements and deletion schedules. Check applicability of DPIA, DPO and related obligations. Set an approved privacy contact.
- Validate hosted sign-in, identity binding, account switching, offboarding, backup restoration and accessibility in real browsers. Review authorized providers and audit evidence. Exercise rights requests end to end.
- Arrange an independent security assessment, dependency and infrastructure review, MFA policy verification, monitoring, centralized protected logs and production-capacity testing. Set limits on non-AI endpoints at the platform layer. Review object storage contention and backup policies.
- Verify the owner-only audience, disabled payments and all keys before widening access. Obtain business sign-off. No public or commercial launch is included here.

## Automated assurance

Run npm test. The suite uses simulated storage, synthetic identities, a DOM stub and mock external calls. Coverage includes access checks, concurrent quota requests, idle-policy configuration, session-independent owner ID binding, encrypted backup round trip, incorrect passphrase and modified file rejection, privacy request isolation, pause controls and 100 simultaneous simulated tenant reads. It does not measure hosted throughput, establish legal compliance or substitute for a browser test.
