# Deploy Argov Studio · private single-server release 1.9.1

**First deployment** needs a Linux server with Docker Engine and Compose v2, a domain on Cloudflare, and a Cloudflare Zero Trust account. Use an encrypted disk. This package runs one application instance with SQLite. The existing ChatGPT Site stays separate. No customer data or keys are bundled.

## 1. Protect the hostname before connecting it

In Cloudflare Zero Trust, create a **self-hosted Access application** for the full hostname, for example `studio.yourcompany.com`. Cover every path. Allow only your owner email for the first login. Require MFA through the identity provider. Do not add a bypass rule.

Copy the application audience (AUD) and note the Zero Trust team slug. If the team domain is `example.cloudflareaccess.com`, enter only `example`.

Create a **remotely managed Cloudflare Tunnel**. Use a published application route for the same hostname, with service type HTTP and destination **studio:8080**. Copy the tunnel token, not the whole install command. Compose runs the connector for you. Do not open a public server port.

## 2. Run one command

Extract the ZIP on the server. From its folder run

```bash
bash deploy.sh
```

Enter the hostname, team slug, AUD, owner email and tunnel token. The script creates a private .env file, builds the application, runs automated tests, checks the Access key service and storage permissions, and starts both containers. Keep .env out of source control, shared folders and support messages.

## 3. Confirm before inviting anyone

- Open the hostname in a private window. Confirm that Access requires login and the owner sees Super Admin. Confirm another unapproved email cannot enter.
- Create a test agent. Reload and verify it remains. Check Security & Privacy, set a privacy contact and test an encrypted backup.
- Optional AI chat uses a session API key under Integrations. A server key is optional. Setting OPENAI_API_KEY in .env and restarting makes Argov-funded calls possible. Configure cost controls first. Billing defaults to sandbox mode. Leave live approval unset.
- Run `docker compose ps` and `docker compose logs --tail=50 studio`. Confirm Studio is healthy and the connector is connected. If authentication fails, check the hostname, issuer slug, audience and allow policy. Never remove the Access gate to resolve a login failure.

## Backups and recovery

Data and backups live on separate Docker volumes on the same machine. The server takes a verified snapshot when none exists and every 24 hours by default. Automatic cleanup retains the latest 14 dated backups. Restarts use the newest snapshot timestamp. Schedule the following independent job on the host as well, and monitor its exit code.

```bash
bash backup.sh
```

The script writes an encrypted off-host-ready archive using AES-256-GCM and requests a separate backup password. Copy both the .argov and .sha256 files to independent storage. For scheduled jobs set BACKUP_PASSWORD_FILE to a protected file outside the release directory. Losing the password loses the archive. Protect backups like the live database. Do not run docker compose down with the volumes option.

The restore script stops Studio after successful decryption. Use a trusted backup. Verify your password, the saved file checksum and the restored workspace before returning traffic. Run

```bash
bash restore.sh /path/to/your-backup.argov
```

The script asks for confirmation, preserves the current database and restarts the stack. Keep a matching .env and the original Access application. Account identity and data are tied to that deployment. Exercise recovery on a separate server before real onboarding.

## Updates and rollback

Keep the last known-good release and an off-host backup. Use the same project name and .env. Run `bash deploy.sh` from the new folder. To roll back, run it from the previous trusted release with the same .env. This rebuilds the previous application while retaining the data volumes. Restore data separately only if necessary. Never point two instances at the same SQLite database.

## Release boundary

This is a private deployment package, not a public launch or certified capacity guarantee. The Cloudflare Access setup replaces Sites authentication. No SMTP, public registration, automatic renewal, multi-server replication or background workflow service is included. A new deployment starts empty. Only import a personal encrypted workspace you trust. Do not expect organization memberships, admin records, marketplace, usage or billing history to migrate.

Complete the remaining launch checks in SECURITY.md before real customer onboarding. Benchmark your own workload and verify identity, operational monitoring, encrypted off-site backups, restoration, domain routing, live providers and applicable legal obligations. Configure a privacy contact and approval process. The packaged browser interface may still contain references to the private pilot.

## Deployment Center
Open Super Admin in your personal workspace and choose Deployment Center. Save the hostname and team slug, follow Install, check Health & recovery and record the Launch review. Confirmations and approval are environment-specific. On the installed server, Setup reads the live host and team from the environment. Save the setup again after configuration changes. Local snapshots share the same disk. Schedule encrypted off-site backups separately.

## Capacity test
Use a staging installation with the same disk and CPU allocation as the proposed production server. Run one job at a time from the extracted folder after deploying.

```bash
docker compose run --rm --no-deps -T -e TMPDIR=/data studio node ops/benchmark.mjs --record
```

In the installed Super Admin → Deployment Center → Capacity, refresh checks and download the JSON before repeating. Each completed test replaces the previous report for this version. A failed run may leave an older timestamp. Exit 2 indicates a completed run with missed targets. The private Site displays a separate Cloud sample.

The test signs synthetic identities and exercises the in-process request handler and temporary SQLite store. Four bursts at 1, 10, 25 and 50 concurrent sessions each perform 100 sequential requests per session. Each write includes 4 KiB of notes. CPU includes the test driver. SQLite measurements cover synchronous get and put calls including serialization, up to 1,000 samples each. Timings exclude HTTP transport, external APIs and Cloudflare. Targets are illustrative. Confirm business-specific targets and run sustained end-to-end staging tests before launch. Release reviews are version-specific. Save setup and review the new release separately.

## Operations and recovery
Open Super Admin → Deployment Center → Operations on the installed server. Set the backup interval (1–168 hours), free disk threshold, process memory limit and local readiness latency. Defaults are 24 hours, 2 GiB, 768 MiB and 250 ms. A failed scheduled backup retries after 15 minutes. Keep separate encrypted off-site copies. Sampled availability counts completed minute probes over 24 hours. Missing samples are excluded. Set up independent external monitoring for host failure, disk exhaustion, DNS, authentication and tunnel outages.

For optional email, add RESEND_API_KEY, ALERT_FROM (verified sender) and ALERT_TO to .env. For a webhook, set ALERT_WEBHOOK to a trusted HTTPS endpoint accepting JSON with a text field. Redeploy and explicitly enable each channel. The server sends one attempt per automatic incident transition. Check delivery status and logs for failed attempts. No incident notes or workspace content are sent. Manual incidents stay local.

Acknowledge active incidents and resolve manual ones after remediation. Automatic incidents resolve on a healthy probe. Maintenance blocks new non-owner API requests. It leaves owner access, scheduled jobs and browser-local activity available. Before recovery, restrict Cloudflare Access to the owner. Verify snapshot copy checks a temporary database copy on the data volume. Allow enough free space. For a full drill use restore.sh on a separate isolated host, verify sign-in and saved agents, and record elapsed time and any data loss. After a real restore, review the restored access, alert and maintenance settings before reopening traffic.

## Legal and compliance review
Each installation has a separate library. Open Super Admin → Legal & compliance → Manage drafts. Download the review pack. Confirm which entity, regions, users, providers, data flows and roles apply. Have qualified counsel review the six drafts, including any deployment-specific storage and backup periods. Replace the bracketed prompts, save each draft, then publish only an approved version. Published text is visible inside the signed-in application. Arrange a separate public notice before collecting data on a public website. Execute DPAs separately.

Users can review published versions and their own decision history in Security & Privacy → Legal & compliance. Optional theme storage starts off. The built-in storage choice is available even before publication. Updated versions require a new decision to show acceptance. Recording a decline does not block access. Account records are owner-only. Keep exports protected. Decisions and published versions remain stored until separately removed through the operator's retention process. Assess legal holds before deleting records. Clearing a personal workspace does not erase those records.

Use Security & Privacy to set a contact and closed request retention, review privacy requests and record outcomes. Retention applies to closed requests on the next security update. History pruning and workspace clearing are separate actions. Verify deletion across vendors, exports, backups and restored copies before marking the request complete. Document the review and approval outside Studio.

## Stage 17 website and onboarding
Visit /welcome on your installation or open Super Admin → Website & enquiries. The preview uses the existing access gate. Registration creates a profile for an authenticated user. It does not issue passwords or grant anyone access. Each wizard submission creates an unpublished personal agent. The sample playground uses scripted illustrations. Review agent notes before live model use.

Adjust prices in Billing settings. A plan enquiry does not subscribe or charge the user. Sales and support messages stay inside the installation. Owners can reply in Manage. Customers return to Contact for replies. Profile and enquiry data are separate from agent data. Include those records in privacy request reviews. Saving website copy or changing billing settings invalidates website approval.

Approval records a review of copy and pricing only. Public marketing hosting and self-service external identity enrollment require separate deployment decisions. Keep Studio behind its identity gate. Review legal notices, registration terms, monitoring and public data collection before any public rollout.

## Stage 18 · White-label and enterprise
1. Create the organization under Organizations. Return to the personal workspace and open Super Admin. Expand its record and select White-label & enterprise. Enable custom branding and save. Disabling branding clears that identity.
2. Switch into the client organization as its owner. Open Organizations → White-label & enterprise. Set the product and company names, initials or a small PNG, color, support address and welcome message. Preview and apply. Members see the changes on reload. The personal workspace, platform notices, legal materials and /welcome retain Argov identity.
3. For a reseller, first assign the Agency plan to its own organization in Super Admin. On each client record, select the agency and save. The agency owner can open its own enterprise page for client usage, seats and plan summaries. Separately allow branding edits if required. No membership is granted. Clear the agency selection to revoke access permanently. Suspension and plan changes can prevent access temporarily. Review existing assignments before reactivating an agency.
4. Client owners can restrict new invites to exact email domains and reserve published snapshot changes for owners. Applying domains revokes incompatible outstanding invitations. Review existing members separately. Domain restrictions do not configure authentication. Export the latest 200 administrative events from this page and protect the exported file.
5. Owners can submit a hostname and identity provider request. Super Admin reviews it on the client record. This only tracks status. The package still uses one configured hostname and Cloudflare Access audience per deployment. Provision DNS, TLS and the identity provider outside Studio. Use a separate deployment for a dedicated hostname or identity boundary. Verify login and access restrictions before onboarding.

## Stage 20E · Commercial activation

**Start with owner-only Cloudflare Access.** Preview mode retains the hosting provider's access rules. Use Super Admin → Commercial activation on the installed server. Keep the owner account allowed in Cloudflare. Pause blocks non-owner workspace access. After pausing, reapply a reviewed pilot or paid list to admit customers.

1. Run deployment and recovery checks, publish the reviewed legal library, configure a privacy contact and review the website and USD prices. Review and approve the release in Deployment Center. Verify monitoring and domain routing independently.
2. Enter the invited emails and apply the free pilot before extending Cloudflare Access to those same users. No invitation email is sent. Visit /welcome with a test customer account, accept both policies, register and test the draft editor. The list is replaced on every application. Owner access is separate.
3. Test hosted payment integrations with sandbox credentials only in Billing. STRIPE_TEST_SECRET, RAZORPAY_TEST_ID and RAZORPAY_TEST_SECRET are server settings. Keep live credentials out of the test environment. Razorpay remains test-only.
4. Only after Argov approves real payments, put STRIPE_LIVE_SECRET and ARGOV_LIVE_APPROVAL=APPROVED in the protected server .env and redeploy. Verify your Stripe account, payment methods, compliance and refund process separately. Record final approval in Launch Center, then review the customer list, confirm financial review and type PAID. This can block existing pilot users immediately. A configured key is not evidence of merchant approval. Do not enable until the commercial offer and support procedures are ready.
5. Customers buy a single calendar month or year of personal access through Stripe Checkout. Every plan currently grants identical access. Team limits are separate. Prices are final USD amounts. No sandbox credits, coupons, additional tax calculations or automatic renewals apply. Customers return to /welcome#access and select Verify payment. Studio verifies the order with Stripe before granting the term from verification time. A redirect alone never grants access.
6. Reconcile pending orders and verified sessions with Stripe through Commercial activation. No webhook reconciliation, automatic refunds, dispute handling or chargeback revocation is included. Handle these in Stripe and remove affected accounts from the list as needed. If the first checkout request times out, retry the same plan promptly. If the session cannot be recovered within 23 hours, reconcile with Stripe before any manual repair. Customers can verify a known session after new payments are disabled if the live key remains configured and paid mode is retained.
7. To stop new sales, remove server approval and redeploy. Expire outstanding sessions separately in Stripe. Pause blocks workspace access and order verification for all non-owners. Release, website, pricing, legal version, privacy contact or reviewed hostname changes require fresh owner review. Protect order records and include them in your retention process. Public signup remains disabled.

## Stage 20F · Support desk
Visit /support or select Support desk in Studio. Use My tickets for your own enquiries and Queue for staff work. The original website inbox shares these records. Earlier enquiries retain the last reply that was stored. Open a ticket to see subsequent messages. Customers can follow up, reopen a closed ticket and give one rating per ticket. Include support threads and audit events in your privacy and retention reviews.

The platform owner manages Settings. Add verified staff emails only after authorizing them through the identity provider and, for pilot or paid mode, the invitation list. Support access does not require a payment. It does not grant extra privileges in other APIs. Enrolling staff in the installation may also give them normal customer access. The owner sees all tickets. Staff see only assigned tickets in Queue. Removing a staff email revokes that role. Reassign their tickets before reusing the email address.

Set first-response targets in elapsed hours. Default targets are 24 hours for normal priority and four hours for urgent. Deadlines run from creation. Newly assigned priority recalculates a pending target. The queue flags overdue unanswered tickets on refresh. Manual escalation flags the case for the owner. There is no background deadline email. The on-time percentage includes answered tickets and overdue unanswered tickets. Satisfaction averages submitted ratings. Publish help articles through Settings. Article text is visible to signed-in support users.

Email is off by default. On the installed server, configure RESEND_API_KEY, ALERT_FROM (verified sender) and SUPPORT_EMAIL (support mailbox), redeploy and explicitly enable notifications in Settings. A ticket reference and sign-in link go to the support mailbox for new cases or escalations, to the assigned staff for routing and follow-ups, and to the customer for replies. No message body is forwarded. Delivery is attempted once. Review the provider log for bounces and failures.

Release reviews are version-specific. Before upgrading a pilot or paid deployment, plan a maintenance window and repeat release and commercial approval for v1.9.1 before reopening access.

## Stage 20G · Launch Center

Open Super Admin → Launch Center for configuration checks, operating manuals, verified prepaid sales, onboarding counts, approval and recovery. See ADMIN.md for the runbook and CUSTOMER.md for the customer journey. The manuals are also available at /api/manual?role=admin (owner only) and /api/manual (signed-in accounts).

Apply an invitation-only pilot through Commercial activation first. Complete staging tests, retain evidence externally, then record final approval in Launch Center before applying paid access. Earlier releases require a new review. Launch Center does not change DNS, grant public access, send invitations, or authorize payments by itself. Pausing clears paid approval. Restoring a previous pilot reinstates the displayed email list for free access only when the reviewed setup still matches. See the administrator manual for software and data rollback.

## Recovery hold in 1.9.1

After restore, keep Cloudflare restricted to the original owner. The restored database starts in maintenance with commercial access paused. Revalidate staff assignments, membership, approvals, data deletion requests, transactions and alert recipients. Run a new snapshot and recovery check. Re-enable notifications deliberately. End maintenance only after reconciliation, then repeat release and pilot review. See AUDIT.md before installation.
