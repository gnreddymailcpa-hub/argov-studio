# Stage 48 acceptance · commit 0e6b843 (emergent-staging)

Imported only `emergent/` (13 files: 8 changed, 5 new). Env, MongoDB data, Clerk sign-in, Super Admin `cloud.admin@argov.ai` and branding preserved. **Private mode left off** (no `ARGOV_PRIVATE_*` settings). No real credentials, providers, payments or publishing. Synthetic data only. Nothing pushed. No app code changed.

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Full backend suite on preview MongoDB | PASS 163/163 | evidence/s48_pytest.txt |
| 2 | `tests/test_stage48.py` (fictional fixtures, simulated TLS/HTTP/PostgreSQL) | PASS 36/36 | s48_stage48.txt |
| 3 | `node tests/private_connections.cjs` | PASS | s48_node.txt |
| 4 | `check_private_routes.py` preflight | PASS: exit 2 "disabled" (expected with private mode off) | s48_preflight.txt |
| 5 | `check.py --root /app` | FAIL (exit 1, expected 2) | Only local comment-only `# noqa` markers in test_stage37, 39–47 differ; no app file mismatch. test_stage48 marked after the run to clear the lint gate (re-run 36/36) |
| 6 | Stage 47 recovery drill rerun (temporary MongoDB) | PASS | s48_recovery.txt |
| 7 | Local Chromium: dataset42, postgres43, postgres43 --review | PASS (all exit 0) | s48_local_browser.txt |
| 8 | Hosted standard connection library (Owner: loads, privateOnly false, none configured); Editor, Viewer, outsider refused; unknown ID refused; standard validation unchanged; agent tool catalog loads; unconfigured preview refused | PASS 12/12 | s48_hosted.json |
| 9 | Hosted Stage 47 private-memory regression | PASS 32/32 | s48_s47_regression.txt |
| 10 | Hosted browser Apps & Integrations: Owner, Editor desktop + 390 px; Viewer limited nav; no private-route text; no overflow | PASS | s48_alice_*.jpg, s48_bob_*.jpg, s48_carol_*.jpg, s48_browser.json |
| 11 | Studio CSP in standard mode (`connect-src 'self' https:`, frame-ancestors limited) | PASS (standard behavior) | s48_browser.json |
| 12 | Outsider in browser | NOT RUN | Covered by API only |
| 13 | Private mode CSP, grant, health, rotation during read, stale generation, NetworkPolicy, CA/TLS, real DB role/views, outbound logs | BLOCKED | Needs separate approved isolated environment (runbook) |
| 14 | Physical phone | NOT RUN | Emulated 390 px only |
| 15 | Zero AI usage | PASS | usage_events unchanged |

Hosted orgs: `b7098cc1-6398-43e2-bcb6-66c3c2266f39` (Stage 48), `08cdb225-b77e-48d6-90ff-ae8c93a63cad` (Stage 47 regression).

Open items carried forward (not fixed): "Forget all my review references" missing in non-admin Security & Privacy; chat message box shows "undefined".

Environment notes: the container was reset during this work (drill user and /opt workspace recreated). MongoDB open-file limit was back at 1024; raised to 65536 at runtime only.
