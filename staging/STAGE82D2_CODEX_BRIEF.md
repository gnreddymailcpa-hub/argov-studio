# Stage 82-D2 → Codex brief (atlas_scope.py, from 66f3450)

Live Atlas facts (2026-12-31, preview egress 34.16.56.64):
- Project ARGOV Championship 6b35f21bd89881696d2e1756, M0 GCP CENTRAL_US cluster argov-championship, MongoDB 8.0.40.
- Host argov-championship.malk54w.mongodb.net. Access list 34.16.56.64/32 only.
- User argov_stage82_runtime (authDb admin), roles [readWrite@argov_stage82_champ], scope CLUSTER argov-championship.
- Password lives only in secret STUDIO82_ATLAS_DB_PASSWORD (Atlas synced via Admin API PATCH).
- connectionStatus: 1 user; roles exactly [{readWrite, argov_stage82_champ}]; privileges only on db argov_stage82_champ (incl. system.js).
- Cross-database listCollections/find on test_database, admin and argov_stage82_unrelated are refused with **code 8000 AtlasError**, errmsg exactly "user is not allowed to do action [listCollections] on [<db>.]". The checker expects 13 and returns HOLD ATLAS_DENIAL_NOT_VERIFIED.

Requested changes (keep fail-closed):
1. Build the connection URI server-side from STUDIO82_MONGO_HOST + STUDIO82_ATLAS_DB_PASSWORD (quote_plus) + fixed user argov_stage82_runtime + STUDIO82_EXPECTED_DB_NAME + fixed options retryWrites=true&w=majority&appName=argov-championship&authSource=admin&tls=true. Keep the same host/db/option validation.
   - Drop the STUDIO82_MONGO_URL requirement, or make it mutually exclusive and never fall back.
   - Never log the URI.
2. Accept a denial only when it is either:
   - code 13; or
   - code 8000 with codeName AtlasError and errmsg exactly equal to f"user is not allowed to do action [listCollections] on [{db}.]".

   Any other code or message still means HOLD.
3. Add unit assertions for both denial forms, a wrong-database message, unknown code 8000 text, and password encoding (@ # % / ?).
4. Refresh staging/pilot/source.json and the commit. Do not set STUDIO82_ENABLED or STUDIO82D_RELEASE_APPROVED.

Evidence (no secrets):
- staging/evidence/s82d_atlas_provision.json
- s82d_atlas_preflight.txt
- s82d_atlas_denial_diagnostic.txt
- s82d_atlas_password_sync.txt
- s82d_atlas_preflight_final.txt
