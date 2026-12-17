# Stage 38 — Launch decision

Current decision is HOLD. No automatic deployment, external invitations or payment activation.

## Import and verify on Emergent

Import emergent/ from the release commit, preserving environment files and data.
Use a separate staging database and Clerk instance. Check the frontend environment
STUDIO_FRAME_ANCESTORS. The development server defaults to self and https://app.emergent.sh.
List exact trusted origins separated by spaces, matching the backend configuration.
Restart the frontend after changing them. This configuration applies to CRACO start only.
A static host must apply HTTP headers at its own edge. HTML meta tags cannot enforce
frame-ancestors or HSTS. Use the actual public endpoint for verification.

From the imported application root run

    node staging/launch/check_headers.cjs
    python -B staging/launch/test_verify.py
    python staging/pilot/check.py --root . --origin "$PREVIEW_ORIGIN"
    python staging/launch/verify.py "$PREVIEW_ORIGIN" --frame https://app.emergent.sh

Use one --frame per approved external ancestor. Supply HTTPS origins without trailing
slashes. Tests reject login interstitials. Confirm Clerk sign-in, nested Studio,
workspace switching, logout, deep links and sign-in recovery in real browsers.
The CSP covers framing, objects and base URLs. It does not restrict script execution.
Review the third-party overlay and analytics scripts in frontend/public/index.html
for production privacy and consent before enabling customer traffic.

## Production edge option for external hosting

The example Caddyfile is for a dedicated domain with Clerk and a same-origin API.
Emergent-managed hosting requires equivalent platform settings. Validate with the
target Caddy version before use. Set ARGOV_DOMAIN to the approved hostname and
ARGOV_UPSTREAM to a private reachable backend address. Never expose the database.
Point DNS to the edge and permit ACME and HTTPS traffic. Build frontend with the
matching REACT_APP_BACKEND_URL and locked dependencies. Place only its build
output in /srv/argov/build. Keep secrets in the runtime secret manager. Use a
separate live identity configuration and disable staging approval exceptions.
Review staging-specific identity restrictions before any production transition.
The edge enforces one year of HSTS on this hostname. Confirm TLS continuity and
rollback support before enabling that policy.

    caddy validate --config staging/launch/Caddyfile --adapter caddyfile
    python staging/launch/verify.py "$PRODUCTION_ORIGIN" --production

Run only against an authorized provisioned host. Keep the previous release and
certificate available. During rollback stop traffic and schedules, restore the
last compatible build, verify readiness and tenant isolation before reopening.
Do not roll back billing or access state with an older database snapshot.

## Record sign-off for the exact deployed revision

| Evidence required | Current status |
| --- | --- |
| Source hashes and deployed SHA before and after redeploy | Hosted repeat needed |
| Main page, direct route and API headers, certificate and HTTP redirect | Hosted repeat needed |
| Preview MongoDB limit survives restart | Platform support needed |
| Managed database region, connection limits, load and alert delivery | Unverified |
| Isolated recovery, measured recovery objectives and rollback | Prior synthetic drill only |
| Full regression, onboarding, account recovery and physical Android | Repeat needed |
| Super Admin MFA, suspended Owner and independent security review | Hosted verification needed |
| Returns citation, subscription estimates, trial expiry and tenant isolation | Hosted verification needed |
| Merchant approval and live charging | Disabled, exclude from a free pilot |
| Named release owner, support contact and launch approval | Pending |

Run the Stage 34–37 checklists. Keep redacted evidence outside Git. Stop on
permission, privacy or integrity failures. The managed database requires its
own capacity evidence regardless of the preview limit.

## Suggested Emergent support request

Please persist the preview mongod open-file soft limit at 64000 or higher
across restarts. It repeatedly returned to 1024 and interrupted regression tests.
Please confirm the managed staging database region, connection limits, backup
retention, point-in-time restore procedure and available alert delivery options.
