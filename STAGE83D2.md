# TrialLens championship setup • Stage 83D-2

Studio only, based on 3829cc888e0097caa1b6da88f0fa51c8a8c1e0e5. The first commit imports the verified Emergent handoff (patch SHA-256 8fa7c0f99e9adc4ec4c8d86ce76351d7eb20d534e67b92d62eebda8f8c70a003). The second commit tightens preflight and refresh checks and updates the inventory. Historical manifests apply to their own commits.

Verify with `sha256sum -c STAGE83D2.sha256` and check the full staging/pilot/source.json inventory in the pinned checkout. For the already patched preview, verify the original four handoff file hashes before applying just the reviewed frontend delta. Back up source and generated output, keep verification files private, refresh the preview frontend only, check sign-out boundaries and roll back on any discrepancy. Never alter authentication, Atlas or production.

The setup uses the signed-in Owner and existing server commands. Compare the fixed prompt hash, pinned managed route fingerprint, effective budget, and all 15 effects. The four-attempt limit and maximum USD 1 apply to this guided workflow. Existing manual server commands retain their own limits. The sequence is not a database transaction. Reconcile partial state after any interruption. A publication HOLD needs independent review before an Owner can resume. There is no automatic policy review or release. An independent Reviewer must assess each proposal. Require genuine evaluation data for a release.

Run from the Studio root with test dependencies installed:
- `node tests/setup_fixtures.mjs`
- `python tests/state_budget_fixture.py` (expect 2 / 2)
- `python tests/stage83c.py`, `python tests/stage82d3_management_source.py`, `python tests/stage82d_scoping.py`
- `python tests/stage83.py ORIGINAL REVISED NEWSTUDY`

No live model or authenticated preview actions are part of these tests.
