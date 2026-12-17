# Stage 37 — Commercial preview

Open Tenant subscriptions after Super Admin MFA. Open pricing, choose Pilot,
Team or Enterprise and enter USD rates. The included allowance covers managed
requests. The monthly ceiling in each contract still blocks excess usage.
Customer-key calls have a separate platform fee. Enter a reason to save.
Prices default to zero. Tax and marketplace commission default to zero.
Preferred gateway records a choice only. Both payment gateways remain disabled.
No credentials, invoices, payouts, refunds or live transactions are processed.

Owners see estimates under Billing. Only the elevated administrator can access
the portfolio or change rates. Pricing and history (last 50 edits) update together.
Concurrent edits require a reload. A new rate reprices the entire current UTC
month for simulation. The result is never posted to the usage ledger.

Monthly estimate = base + current members × seat rate + completed managed calls
above allowance × managed rate + completed customer-key calls × platform rate.
Tax applies to the subtotal, rounded half up to cents. There is no proration.
Trials, inactive or suspended contracts have zero estimated revenue. Unconfirmed
calls are excluded. The contribution estimate subtracts completed managed AI
cost across current organizations, including free trials. It excludes overhead,
hosting and marketplace proceeds. GST is a configurable scenario only.

Set a fixed term by applying active status with renewal days. A positive value
extends from the later of now and the prior end. Zero preserves the term.
Original open-ended plans remain open-ended until assigned a term. An expired
fixed term requires positive renewal days to resume paid-plan access. Suspension
and cancellation preserve the end date. No automatic renewals occur.

## Acceptance
Run the Stage 35 offline suite plus tests/test_stage37.py with mongomock-motor.
On an isolated hosted tenant verify MFA, duplicate edits, Owner and Viewer
access, expiry, renewal and no gateway traffic. Using fictional rates of
$10 base, $1 per seat, one managed call included, $0.10 extra managed and
$0.05 per customer-key call, two members and two managed calls plus one
customer-key call produce $12.15 before tax and $14.34 at 18 percent.
Reset test pricing after the drill. Never use estimates as an accounting ledger.
