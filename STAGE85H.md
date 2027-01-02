# Stage 85H — TrialLens planner receipts

The configured route remains `gpt-5.4-mini`. The signed planning receipt carries that alias in `configured_model` and the provider response name in `model`. Accept exactly the alias or `gpt-5.4-mini-2026-03-17`. Review any future snapshot explicitly on both branches. The gateway's actual response remains unverified until an authorized call.

Agent Details displays the configured route and reported name separately. Legacy alias-only receipts remain readable. A snapshot requires an explicit matching configured_model. Unexpected names withhold the result.

Build with node build.js from frontend. In an isolated lab run tests/ui83.py with the Studio 85H root, TrialLens root, original and revised CPVIA paths and NewStudy path in that order. Run tests/workspace83a.py and tests/cpvia85.py with those three workbook paths. Use only simulated provider and governance receipts.
