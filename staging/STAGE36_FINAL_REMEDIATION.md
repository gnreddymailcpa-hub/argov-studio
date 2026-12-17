# Stage 36 Final Remediation and Verification (17 Dec 2026)

**Base:** `832117f` (application baseline `5f50311`).
**Environment:** Emergent preview. Nothing was published, purchased or pushed. Payments are off.

## Changed files (for Codex to synchronise)
| File | Change | SHA-256 after change |
|---|---|---|
| `emergent/frontend/craco.config.js` | `SECURITY_HEADERS` on every dev-server response (all frontend routes and assets): CSP `frame-ancestors 'self' https://app.emergent.sh https://emergent.sh https://www.emergent.sh; object-src 'none'; base-uri 'self'; form-action 'self'`, plus `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy` (camera, microphone, geolocation and payment off) and `Strict-Transport-Security: max-age=31536000; includeSubDomains` | `c0d52c9f43d0de719d35f17ea694a784ee13d2f716f6d2a2ce3ccd97a3f203fd` |
| `emergent/backend/server.py` | `Strict-Transport-Security` added to the existing `/api/*` header middleware | `0af834d58e350a1b501680ce62cec5856c7a122ee86360219c93e5fca9e05163` |

- **Unified patch:** `staging/sync/stage36_headers.patch` (SHA-256 `0e41d07b33b548ccbfe32c8d377cf39ba14e4c5cf2b72ec389e11e5bf6f583b5`).
- **Codex must also** refresh `staging/pilot/source.json`. `check.py` now correctly reports these two files as mismatches against 5f50311, and it skips the probes until the manifest is updated.

**Design decisions:**
- The CSP deliberately does not restrict `script-src` or `connect-src`. Clerk scripts, Clerk API calls and the development server's hot reload must keep working.
- `X-Frame-Options` is not used because it cannot express the Emergent embedding allow-list. `frame-ancestors` supersedes it.

## Results
| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Headers on `/`, `/welcome`, `/governance`, `/sign-in`, `/reviews?org=` and `/static/js/bundle.js` | PASS | `evidence/s36f_headers.txt` |
| 2 | HTTPS enforcement: `http://` returns 301 to `https://`, which the Emergent ingress handles | PASS | same |
| 3 | HSTS on frontend routes and `/api/*` | PASS | same |
| 4 | Clerk sign-in, Studio iframe (organisation context, Owner) and Reviews after the change | PASS | `r36f_studio_after_headers.jpeg`, `r36f_reviews_after_headers.jpeg` |
| 5 | **Real AI retrieval with the Returns agent (published):** "The refund window for returns is 30 days, and owner approval is required before issuing a refund [1]." Citation [1] is `returns.csv · v1 · CSV row 2`, the Refund row | PASS | `evidence/r36_final_hosted.json` |
| 6 | **Usage:** model `openai:gpt-4.1-mini`, 335 input / 22 output / 0 cached tokens, cost 169,200 nanoUSD = **$0.000169**, state Completed, hold released | PASS | same |
| 7 | **Suspended Owner:** temporary organisation with Owner alice, a second Owner (`sa-verify+clerk_test@example.com`, synthetic) and Editor bob. Bob's request was held. With the second Owner's membership suspended, the approval got 403 "Organization access is suspended." and the request stayed pending. After reinstatement that Owner approved once, and the run succeeded once | PASS | same |
| 8 | Temporary accounts removed from the test organisation | PASS | same |
| 9 | Regression suite: **64 passed** | PASS | `evidence/s36f_pytest.txt` |
| 10 | `pilot/check.py`: mismatches limited to the two changed files; probes skipped pending a manifest update | EXPECTED | `evidence/s36f_pilot_source.txt` |

**Suspension method:** the application has no user interface for suspending an individual member; Super Admin suspends whole tenants. For test 7 the temporary membership's `suspended` flag was set directly in the preview database and then removed.

## Platform-controlled limitations
- **Headers in production:** the headers in `craco.config.js` apply to the development server that serves the preview. A production build is served by Emergent's static hosting. Those responses need the same headers configured at hosting or ingress level, or must be verified after deployment. Backend `/api/*` headers are applied in all environments.
- **HSTS** is meaningful only over HTTPS. The Emergent ingress terminates TLS and redirects HTTP. HSTS preload is not configured.
- **Preview MongoDB open-file limit:** 1,024 after a restart. The support request is in `staging/SUPPORT_REQUEST_MONGODB_NOFILE.md`.

## Remaining blockers
1. Real Super Admin MFA journey (`cloud.admin@argov.ai`), plus Check deployment.
2. Deployment evidence: deployed commit, region, capacity, alert delivery, redeploy and repeat. Needs hosting approval.
3. Persistent MongoDB limit (platform support).
4. Production header verification after any deployment.
5. Physical Android test.

## Budget
Within the 5-credit allowance:
- two small code edits;
- one real AI call ($0.000169 of model cost);
- one suite run;
- two hosted scripts;
- one browser session.

The exact platform credit usage is shown in your account balance.
