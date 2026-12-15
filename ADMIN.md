# Argov Studio | Administrator manual

## Before granting access

1. Install using START-HERE.md. Limit Cloudflare Access to the owner and require MFA. Keep personal and staging data separate. Never paste server secrets into Studio.
2. In Super Admin, open Deployment Center. Verify the hostname, Access team and server health. Set alert destinations. Confirm an encrypted copy is stored off-site. Test restoration on a separate host. Run the local capacity check and a sustained test with your expected workload.
3. Review privacy contact, approved providers, spend limits and legal documents with the responsible teams. Publish only reviewed documents. Verify current prices and approve the private website. Review the release checklist. An owner check records an assertion. Keep supporting evidence separately.
4. In Launch Center, examine each pending check. For the initial pilot, use Commercial activation to apply the exact email list before granting those users access through Cloudflare. Confirm an unlisted account is denied. Share the customer manual through approved channels. Studio sends no invitation.

## Pilot acceptance test

Use an invited test identity. Open /welcome, read and accept both required agreements, register and create a draft. Edit and reload it. Verify that another account cannot access the draft. Submit a test ticket, assign it, reply, close and rate it. Check the onboarding report and verify support delivery. Record the results with the deployment date and version.

## Paid access

Use the sandbox first. Confirm merchant authorization, taxes, privacy, refund policy and support cover with Argov. Check that the reviewed prices and prepaid offer match what customers will see. Complete the five owner confirmations in Launch Center and type APPROVE. The recorded approval alone does not admit customers or enable checkout.

Follow START-HERE.md for the server-side Stripe settings. Apply paid access separately in Commercial activation. This replaces the email list and affects existing customers. Verify access with a designated account only after transaction authorization. Never use a real customer or card for an unapproved test.

## Daily operations

Review the Support queue, unresolved incidents, overdue backups, payment exceptions and access changes. Download a readiness report after changes. Counts use current stored records across the installation. An active term measures its expiry date and does not prove that a user can currently sign in. The report counts verified gross purchases by verification month. Reconcile fees, refunds, disputes and settlement dates directly with Stripe. Protect reports containing operator identifiers.

## Pause and recovery

1. For a customer incident, select Pause customer access and type PAUSED. Restrict the upstream access policy to the owner. Remove live server approval and expire open checkout sessions in Stripe if stopping sales. Capture outstanding order references.
2. Investigate in Deployment Center and Support. If needed, back up the database and redeploy the previous trusted ZIP using the same .env and volumes. Do not run multiple instances against one database. For data loss, rehearse recovery with restore.sh on an isolated host before replacing a live database. Reconcile payments, deletions, permissions and approvals after restoration.
3. Restore this pilot restores the displayed free access list only when the reviewed configuration still matches. Confirm every email, then type ROLLBACK. The action does not restore data or cancel a purchase. A stale configuration requires a fresh review. Verify sign-in, draft access and support before reopening the access policy.
4. Pausing or restoring a pilot clears final approval. Returning to paid access always requires new approval. Recheck release and commercial settings after an upgrade.

## Restore hold

An encrypted database restore in 1.9.1 forces maintenance and a commercial pause. Sign in with the original owner, review the preserved prior database separately, and reconcile all access, orders and privacy actions since the backup. Configure support staff and alert channels again. End maintenance only with the owner-only access policy still in place. Repeat the website, release and pilot reviews before onboarding. See AUDIT.md.
