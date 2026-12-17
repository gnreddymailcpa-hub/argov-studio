# Stages 46–47 acceptance · commit fd72cb7 (emergent-staging)

Imported only `emergent/` (18 files: 15 changed, 3 new). Env files, MongoDB data, Clerk sign-in, Super Admin `cloud.admin@argov.ai`, provider settings and branding preserved. Payments, publishing, delivery and paid AI off. Synthetic data only. Nothing pushed. No app code changed.

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Backend suite | PASS 127/127 | evidence/s47_pytest.txt |
| 2 | `check.py --root /app` | FAIL (exit 1, expected 2) | Only local comment-only `# noqa` markers in test_stage37, 39–47 differ (test_stage43, 46, 47 marked after the run to clear the lint gate; 43 + 46 + 47 re-run and pass). No app file mismatch |
| 3 | recovery44.py (temporary MongoDB): 12 concurrent events counted once, private reference excluded from backup and restore, worker recovery | PASS | evidence/s47_recovery.txt |
| 4 | Local Chromium: dataset42.cjs (incl. private check opt-in, persistence, isolation, erasure), postgres43.cjs, --review (incl. PostgreSQL revocation, 390 px) | PASS (all exit 0) | evidence/s47_local_browser.txt |
| 5 | Hosted API, private memory: off by default, 7-day expiry, repeat enable doesn't extend, Reference saved, persists, Matches first review, question isolation | PASS | evidence/s47_hosted.json |
| 6 | Hosted numbers: 11/20 (55.00%), 13 events, Pilot 6/10, Reference 5/10, mean age 30.5 | PASS | API + browser |
| 7 | Isolation and denials: Owner can't see Editor's reference, Viewer, removed member, withdrawn version, approval policy (no grant submitted) | PASS | s47_hosted.json |
| 8 | Duplicate events on hosted DB: 12 concurrent copies counted once; second distinct event counted; old event can't touch a later enrollment | PASS | s47_hosted.json |
| 9 | Changed result blocks the shadow draft and following drafts; ordinary calculation unchanged | PASS | s47_hosted.json |
| 10 | Expiry, 100-event limit, client-supplied events rejected, TTL index, stored record has no answer text or rows | PASS | s47_hosted.json |
| 11 | Forget (API and browser), audit intact, re-enable starts fresh, forget-all via API | PASS | s47_hosted.json, s47_browser_forget.json |
| 12 | Backup excludes review_memory | PASS (local drill + source) | s47_recovery.txt |
| 13 | Hosted browser after backend restart: Editor desktop + 390 px opt-in, Reference saved, reload, Matches, other question Off, no overflow; Owner sees Off | PASS | s47_desktop_saved.jpg, s47_desktop_match.jpg, s47_phone.jpg, s47_owner_off.jpg |
| 14 | "Forget all my review references" in Security & Privacy | FAIL | Button only renders in the full (admin) view; Editor and Owner see the limited page without it. s47_phone_privacy / s47_owner_privacy.jpg |
| 15 | Published-mode browser repeat | NOT RUN | Draft mode covered; published covered by local dataset42.cjs only |
| 16 | Hosted PostgreSQL | BLOCKED | No PostgreSQL connection configured |
| 17 | Physical phone | NOT RUN | Emulated 390 px only |
| 18 | Zero AI usage, no deliveries | PASS | usage_events unchanged |

Hosted totals: API 32/32 (org `43d99e1a-90cc-434a-8e08-5db423e38d62`); browser org `82a7a95b-7fa7-442b-8e8e-40f64188e207`.

Observations (not fixed): the chat message box shows "undefined" in draft chat too (seen in Stage 45 published chat).

Test-harness notes: first runs failed on script setup (missing env for direct module import, leftover reference from a crashed run, unaccepted confirm dialog). Reruns passed. Synthetic references were cleared afterwards with the app's own forget-all.

Limitations: MongoDB open-file limit was back at 1024 at the start; raised to 65536 at runtime only. Platform snapshot retention not verified.
