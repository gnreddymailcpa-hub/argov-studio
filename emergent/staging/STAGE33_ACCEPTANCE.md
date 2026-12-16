# Stage 33 — Returns pilot acceptance

Stage 32 baseline 966664f. This change adds a regression journey and acceptance notes only.
The last reported hosted build was 7448d77. Local results do not establish hosted acceptance.

## Local evidence

From backend, run python -m pytest -q -n0 tests/test_stage22a.py -k stage33
against a disposable MongoDB instance only. The suite resets its test database.
The journey passed with injected test identities, real local MongoDB and simulated AI.

1. Create two businesses. Invite an Editor and Viewer to the first. Check Owner-only Pilot limits.
2. Upload returns.csv as Editor. Submit, refuse self-approval, approve as Owner.
   Verify the same Owner cannot read the document from the second business.
3. Publish one agent with the approved reference. Deny Viewer execution and check the
   Editor receives a versioned citation with the approved policy in the model context.
4. Hold the refund route for independent approval. Refuse self-approval, execute once,
   reject replay and verify the separate approving and executing identities.
5. Deny Viewer access to Operations. Export as Owner and verify private input is absent.

Separate local Chromium runs passed roles_browser.cjs, approvals_browser.cjs,
library_browser.cjs and knowledge_browser.cjs. The approval component uses fixtures.
The other three use a disposable loopback server with synthetic identities.

## Hosted checks still required

- Import only emergent/ from the candidate into the preview, preserving secrets, settings
  and data. Verify the commit and keep payments, external providers and publishing off.
- Run python scripts/check_mongo_limit.py PID with the local mongod process ID.
  Record the limit after restart. If below 64000 or unavailable, seek platform support
  before heavy testing. Use synthetic files outside the repository for transfer checks.
- In separate signed-in sessions verify /reviews?org=ID, reload and return to Governance.
  Only eligible independent Owners should see decision controls. Repeat at 390 px.
- Repeat the returns pilot through the UI with approved test accounts. Record any
  external calls blocked by budget or missing configuration as blocked.
- Verify real Super Admin MFA separately. Record hosted version, region, recovery
  and capacity evidence before release. Never include secrets or raw backups in Git.
