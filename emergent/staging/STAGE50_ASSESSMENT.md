# Stage 50 · Argov Studio acceptance and commercial decision

**Local verification passed. Commercial release remains on HOLD.** Keep the fixed workflow as the default and the constrained review in shadow mode. Do not enable new providers, charge customers or deploy from this report.

The tested handoff was `738d0768291ebd8cd8887fbd62495ab9b2a6d0e3`. All 207 listed application files matched `21972416c680218cb6f272b1bdbae0b84c8989c5`. Stage 50 adds validation and handoff materials only. No application configuration or hosted data changed. An additional acceptance harness exercised the application through HTTP and Chromium with its own expected answers. Independent human sign-off remains open.

## Executed locally

| Check | Observed outcome |
|---|---|
| Full backend suite | 173 passed, six warnings, zero skipped on a dedicated MongoDB 7.0.14 instance. Includes all 49 previously omitted integration cases. |
| Existing repeatability benchmark | All 30 scenario tests passed. Five attempts per design across two designs gave 300 expected outcomes, including safe refusals. |
| Source, HTTPS verifier and assessment unit tests | 2 + 4 + 4 passed. Node header, connector, publication and release-panel checks passed. Actual hosted headers remain unknown. |
| Recovery | Terminated a disposable worker. One competing claim won, the stale claim failed, no duplicate replay occurred, backup integrity passed and restored schedules stayed paused. Twelve concurrent events counted once. Private review memory stayed out of the backup. |
| Existing Chromium checks | Excel version pinning, downloads, private reference opt-in and erasure, published chat, 390 px layout, disposable PostgreSQL parity and revocation, delayed review after reload and cancellation passed. |
| New Stage 50 journey | Created an organization and invited a second Owner, Editor and Viewer. Uploaded a generated workbook as Editor, obtained Owner approval and saved and published a synthetic agent through the local API. Two separate browser sessions drove the release screens at 1280 and 390 px. |
| Model controls | The proposer could not self-approve. An independent synthetic Owner approved A then B. A calibration error increase from 4% to 9% met the five-point threshold. The next model call was denied before dispatch. A local calculation still passed. The second Owner approved rollback. A reload and a simulated response confirmed A. The execution evidence contained all three completed model calls. |
| Privacy and access | The Viewer and outsider could not calculate. An unlinked version was rejected. The Editor lost access immediately on removal. Synthetic subject IDs were absent from the answers and review evidence. |

### New workbook and timing

The fixture is generated from scratch and contains no customer data. In 41 verified published calculations, all results matched 43 of 60 distinct subjects (71.67%) across 96 events. North had 22 of 31 (70.97%) and South had 21 of 29 (72.41%). The fixture uses deliberately uneven arms and repeated events. These numbers establish software behavior only.

| Local API design | Calls | Median | p95 |
|---|---:|---:|---:|
| Fixed calculation | 21 | 11.27 ms | 13.40 ms |
| Constrained shadow review | 20 | 17.57 ms | 20.54 ms |

The run alternated the order across 20 pairs and included one extra fixed result during the pause. Nearest-rank timings cover the in-process request through the database and back. Browser, network, real inference and human time are excluded. Both paths returned the expected results. Shadow review took longer in this small sample. No business advantage or production service level has been demonstrated.

## Commercial assessment

The current product can demonstrate a governed, read-only analytical workflow with synthetic inputs. Commercial estimates remain simulations. No live invoice, payout or collection was tested. Earlier hosting quotes are unverified. There is no measured basis yet for a selling price, margin, managed infrastructure commitment or replacing the fixed workflow.

For the intended customer workflow, agree on the minimum meaningful improvement with the process owner before a blinded trial. Randomize presentation order, use identical authorized cases, and have a qualified reviewer score correctness, permission boundaries, corrections and acceptance without seeing the design. Include failures and retries in total cost. Count each accepted outcome only once. Compute per-design cost per accepted outcome as allocated inference, database, orchestration, hosting, support and other costs plus reviewer labor, divided by accepted outcomes. A zero denominator leaves the metric unavailable. Compare net revenue after fees and credits with those measured costs. Keep clinical interpretation with a qualified human and assess intended use, privacy, quality and regulatory obligations separately.

### Outstanding decisions and evidence

| Accountable party | Required evidence |
|---|---|
| Emergent operator | Exact hosted revision and manifest before and after redeploy, HTTPS policy across root, deep links and APIs, staging file limit after restart, managed region, capacity and delivered alerts. |
| Operations and security | Isolated hosted backup recovery, measured recovery time and data loss, failover and rollback. Confirm tenant isolation, connector isolation, credential rotation and existing residual financial and orphan-lock recovery risks. |
| Identity administrator and independent tester | Hosted sign-in and account recovery, real administrator MFA and elevation expiry, suspended Owner denial, role journeys, published datasets, drift and rollback, physical Android, independent security review. |
| Business and service owners | Blinded comparison, allocated operating costs, service commitments, support and incident ownership, pricing, contracts and applicable legal review. Merchant approval and live payment readiness remain separate from a free pilot. |

Stop on any unauthorized result, data leak, duplicate delivery or incorrect denominator. Previous pilot reports do not establish hosted acceptance for this revision.

## Handoff for Emergent

Import only `emergent/` from the Stage 50 handoff on `emergent-staging`. Retain credentials, environment, identity, data, agents and branding. Keep publishing, payments, external connections and paid calls off. Do not enable private mode or model release controls on a shared workspace. Use synthetic organizations only. Run the Stage 38 [hosting checks](launch/README.md) on the authorized preview and record the exact imported revision. Repeat the [Stage 49 sequence](STAGE49_ACCEPTANCE.md) only in a separate approved setup. Report unavailable environments or accounts as blocked. Preserve redacted evidence outside Git.

## Reproduction

Use a clean isolated environment. Use a brand new disposable MongoDB for the backend tests because integration fixtures drop test databases. Install pinned app and test dependencies plus Python Playwright, Chromium, esbuild and the Stage 43 PostgreSQL test binaries. Configure `MONGOD_BIN`, `PG_BIN`, `CHROMIUM_PATH` and Node module search paths. The recovery and Stage 50 journeys start their own separate localhost database processes. Leave sufficient temporary space for MongoDB journals. Never run these drills on a customer instance.

From the imported application root, run the following commands with the synthetic test settings.

~~~sh
python -B staging/pilot/test_check.py
python -B staging/launch/test_verify.py
python -B staging/launch/test_assessment50.py
node staging/launch/check_headers.cjs
(cd backend && python -m pytest -n0 -q tests)
(cd backend && node tests/private_connections.cjs && node tests/publication_status.cjs && node tests/release_controls.cjs)
python staging/pilot/recovery44.py
node staging/pilot/dataset42.cjs
node staging/pilot/postgres43.cjs
node staging/pilot/postgres43.cjs --review
python staging/launch/journey50.py
python staging/launch/assessment50.py
~~~

The new journey uses a local esbuild bundle of the frontend entry point. Chromium requests go to the ASGI app in process. Identity and model responses are synthetic. This does not verify Clerk, the production frontend pipeline, hosted infrastructure or a physical device.

### Evidence inventory

Run `python staging/launch/assessment50.py --template` to generate a blank internal record outside Git. Fill in the environment and separate implementer and reviewer IDs. Each passing check needs the SHA-256 of a sibling file named after the gate with a .json extension. The file contains revision, environment, reviewer, gate, status and a redacted reference to the underlying evidence. For blind_outcome_review also include comparison_sha256, computed by comparison_digest in the assessment script. Keep raw evidence and secrets outside the record.

The comparison object contains hourly_cents, costs_cents and pairs. For each design (fixed and shadow) supply costs_cents for inference, database, orchestration, hosting, support and other. Allocate non-overlapping costs for the same observation window in integer USD cents. Each item in pairs holds a fixed and shadow observation with accepted (boolean), latency_ms (positive integer for the end-to-end attempt), review_seconds and corrections (non-negative integers). Include reviewer labor only through hourly_cents and review_seconds.

Run `python staging/launch/assessment50.py /path/to/record.json`. Exit 2 means HOLD with outstanding evidence, exit 1 flags invalid input or mismatched application files and exit 0 means ready for human review only. The inventory checks consistency and file integrity. It cannot authenticate reviewers or certify evidence quality. Obtain a separate explicit release decision.
