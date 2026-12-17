# Stages 36–38 Consolidated Acceptance: candidate `c081e3f` (17 Dec 2026, UTC 05:45–05:58)

## Import
- **Source:** `emergent-staging` `c081e3fbd01414f70e2175c842817254e00c3c18`, `emergent/` only (21 files).
- **Includes:** Stage 37 `cca2ccc` (commercial estimates and renewals), Stage 38 `27a38ab` (preview page protection and launch kit) and the manifest refreshes `f619a45`/`c081e3f`.
- **Preserved:** Clerk, database, credentials, Super Admin (`cloud.admin@argov.ai`), branding and `.env`.
- **Not done:** no source edits, no push, no publication, payments off.
- **My Stage 36 workspace patch has been superseded:**
  - Codex's `frontend/security.cjs` and `craco.config.js` replace my `craco` headers.
  - `backend/server.py` reverted to the upstream version, so **`/api/*` no longer sends HSTS**. Per the Stage 38 README, HSTS is applied at the production HTTPS edge.

## Results
| # | Area | Check | Result | Evidence |
|---|---|---|---|---|
| 1 | Source | `pilot/check.py --root . --origin`: 0 mismatches, 0 missing | PASS (exit 0) | `evidence/s38_pilot_check.txt` |
| 2 | Headers | `node staging/launch/check_headers.cjs`: "Preview policy checks passed" | PASS | `evidence/s38_check_headers.txt` |
| 3 | Headers | `launch/test_verify.py` self-test | PASS | `evidence/s38_launch_selftest.txt` |
| 4 | Headers | `launch/verify.py <preview> --frame https://app.emergent.sh`: `/` passes and all API checks pass. **`/welcome`, `/reviews`, `/governance` and `/operations` fail** | FAIL (verifier false negative) | `evidence/s38_launch_verify.txt` |
| 4a | Headers | Root cause: `verify.py` sends no `Accept` header, so the webpack dev server returns its own 404 page (different CSP, no "Argov Studio"). With `Accept: text/html` (any browser), every deep route returns 200 with `base-uri 'none'; object-src 'none'; frame-ancestors 'self' https://app.emergent.sh` plus `nosniff` | PASS in browser | `evidence/s38_accept_header_probe.txt`; Playwright response headers for `/` and `/governance` |
| 5 | Headers | HSTS on the preview: none on frontend or `/api` | NOT APPLICABLE (edge) | the Stage 38 README assigns HSTS to the production edge |
| 6 | Regression | full suite: **67 passed** | PASS | `evidence/s38_pytest.txt` |
| 7 | Commercial | `test_stage35`, `test_stage37` and `test_release_controls` with `mongomock-motor`: **14 passed, 0 skipped**. Covers pricing, the $12.15 / $14.34 example at 18 %, renewal and expiry rules, and the gateway-off state | PASS (offline) | `evidence/s38_offline_commercial.txt` |
| 8 | Commercial | hosted pricing edits, duplicate-edit conflict, expiry and renewal on an isolated tenant | BLOCKED | needs `cloud.admin@argov.ai` with MFA |
| 9 | Commercial | non-admin Owner: `/api/tenants`, `/pricing` and `/commercial` all 403; the `/commercial` page shows no data and returns to Studio | PASS | `evidence/r38_billing_estimate.txt`, `r38_owner_commercial_denied.jpeg` |
| 10 | Billing | Owner Billing estimate (hosted): Pilot, active; 2 of 500 requests; 1 of 10 seats; estimate $0.00 with base, members, managed AI (2 calls, 0 included), customer key and tax lines; "Payments are disabled" | PASS | `r38_owner_billing_estimate.jpeg` |
| 11 | Billing | Editor and Viewer cannot read the subscription or estimate (403) | PASS | `evidence/r38_pilot_hosted.log` |
| 12 | Pilot | Stage 36 pilot journey rerun on c081e3f: **24/24** (invitations, knowledge approval, isolation, held review, self-approval denied, replay 409, attribution, Viewer limits, export privacy, removal) | PASS | same |
| 13 | Tenant isolation | Editor and Viewer cannot read the separate organisation; a separate organisation cannot read the document | PASS | same |
| 14 | Suspended Owner | approval is refused (403 "Organization access is suspended.") and the request stays pending. Reinstated, the Owner approves once and the run succeeds once | PASS | `evidence/r38_final_hosted.log` |
| 15 | Returns AI | real call: "30 days", citing `returns.csv · v1 · CSV row 2`. 335 input / 23 output tokens; cost $0.0001708 | PASS | same (two script field checks re-evaluated from stored records, noted in the log) |
| 16 | Database | `check_mongo_limit.py`: 65,536 (still the temporary raise from 17 Dec; persistence is unverified) | BLOCKED (platform) | `evidence/s38_mongo_limit_before.txt` |
| 17 | Launch | deployed SHA, HTTPS edge, certificate, redeploy repeat, rollback, managed database capacity and alerts | BLOCKED | the Stage 38 decision is **HOLD** |
| 18 | Admin | Super Admin MFA journey | BLOCKED | `cloud.admin@argov.ai` |
| 19 | Device | physical Android | NOT RUN | — |

**Totals:** 13 PASS, 1 FAIL (verifier tool), 1 N/A, 4 BLOCKED, 1 NOT RUN. No permission, privacy or integrity failure, so the stop rule was not triggered.

## Outstanding blockers
1. **`staging/launch/verify.py`:** send `Accept: text/html` for page probes. This is a Codex change, about 0 credits here.
2. **Super Admin hosted commercial drill:** MFA, fictional rates producing $12.15 / $14.34, a duplicate edit, expiry and renewal, then a reset. You sign in as `cloud.admin@argov.ai`. Observing and recording it here costs about 1–2 credits.
3. **Persistent MongoDB limit:** send `staging/SUPPORT_REQUEST_MONGODB_NOFILE.md`.
4. **Hosting edge headers:** HSTS and frame-ancestors on Emergent static hosting; verify after the first deployment.
5. **Launch sign-off:** release owner, support contact, managed database region and capacity.
6. **Privacy review:** third-party overlay and analytics scripts in `frontend/public/index.html`, as the Stage 38 README requires.

## Recommended hosting cost
**Launch tier: 125 credits per month (about USD 25), standard Emergent-managed MongoDB Atlas, no dedicated database.**
- These figures are the Emergent tier and USD prices that support supplied in Milestone 3D. Please confirm the current amount on the publish screen before approving.
- A Dedicated Database (+400 credits per month) is not recommended for the private pilot.

## Credit estimate before any further paid work
| Item | Estimate |
|---|---|
| Hosted Super Admin commercial drill, recorded | 1–2 credits |
| Retest after Codex's `verify.py` fix, plus a post-deployment header and redeploy check | 2–3 credits |
| Physical Android | user-run (0) |

This acceptance run used one import, test runs, three hosted scripts (one real AI call, $0.00017 model cost) and one browser session.

## Workspace deviation from c081e3f
- `backend/tests/test_stage37.py` lines 10 and 57: added `# noqa: F811` (comment only) to clear a blocking platform lint check on the pytest fixture import. Behaviour unchanged; 2 passed. Codex should apply the same change, or import the fixture through `conftest.py`.
