# TrialLens Stage 83A • One workspace

This frontend update applies to TrialLens Stage 83 at `58372145d56603f3c03025c246a7d04a78bdaab5`. It keeps the paired Studio service at `1b43899cd648bfe46c0e79507a1d8488a7ca9ecb`. Both live in separate branches of gnreddymailcpa-hub/argov-studio. STAGE83.md describes the original split. This document supersedes its routing section. Use STAGE83A.sha256 for this change. Earlier manifests apply to their original commits.

## Entry and permissions

* Use **Open TrialLens** or **Workspace** from the public home, or directly visit `/workspace`. The embedded welcome link opens the workspace in a top-level tab. A signed-out visitor goes to the existing login. The normal sign-in result opens the workspace. Administrators retain their existing admin destination.
* `/judges` and `/demo` are legacy redirects only. The Node server returns a 302 to `/workspace`. Static hosting receives a short redirect document with a normal link. There is no judge role or separate application.
* Assigned Studio analysts see the Stage 83 Agent Builder, live planning controls, history, ARGOV decisions, evidence and review checklist in this workspace. Studio still checks identity and permissions. The browser asks for explicit confirmation for each run. No model call on page load. Studio unavailability, invalid receipts and changed sessions cannot silently trigger local calculations.
* Other analysts receiving the explicit assignment refusal, owners and reviewers can use **Run locally** on the same page. This mode checks a synthetic workbook in the browser, shows **Local checks**, and cannot approve or release a report. It issues no model or Studio tool requests and produces no governance receipt. The workspace accepts synthetic XLSX files up to 2,000,000 bytes. Choose the safety shortcuts or a supported event question.
* **Study tools** opens the previous workspace at `/study-tools` for detailed questions, data quality, comparisons and formal review. **Review queue** opens `/study-tools#review`. **Advanced** links to the existing Studio batch page where available. The TrialLens link returns to `/workspace`. Files and unsaved runs do not transfer between pages. Select the workbook again when switching tools.
* The public home and sign-in remain separate from the protected interface. No authentication, MFA, backend, account, credential, model, publication, network policy or production changes are part of this update.

## Verification in an isolated checkout

Use disposable checkouts. Keep synthetic input workbooks outside both repositories. The tests below use local browser fixtures. Never copy test doubles into a preview.

```sh
sha256sum -c STAGE83A.sha256
node frontend/build.js
python tests/workspace83a.py "$ORIGINAL" "$REVISED" "$NEWSTUDY"
python tests/ui83.py "$STUDIO_ROOT" "$TRIAL_ROOT" "$ORIGINAL" "$REVISED" "$NEWSTUDY"
python tests/welcome.py
python tests/landing.py
```

Use the dependencies in STAGE83.md and set CHROMIUM to a local Chromium if needed. The UI integration test uses the actual worksheet and scope code with fixture identity, policy, model and usage receipts. Its ALLOW, HOLD and BLOCK screens demonstrate UI handling only. It does not verify the hosted Studio connection, live identity, billing, or provider behaviour.

Historical offline tests and the isolated Stage 78 lab now read `study-tools.html` or its build output for the migrated features. Current routing and shared workspace behaviour are covered by workspace83a.py. The static build adds CSP and referrer metadata to the public home, sign-in and workspace pages.

Expected safety counts for the synthetic CPVIA pair are 42 of 57 (73.7%), 90 qualifying reports, 48 repeats. Both files have the same safety result. In Study tools, the CNSR value COMPLETED changes from 8 to 5 of 120. In NewStudy, headache affects 3 of 12 with four reports. Never use real clinical data for these checks.

## Preview scope and rollback

Preserve hashes and backups of the eight frontend paths in the manifest, recording which are new. Import these paths together only on the matching TrialLens baseline. Regenerate the preview build and restart only its frontend if necessary. Do not overwrite the Studio service, index.html, dependencies, security files or environment. Roll back the full frontend set and restore the previous build if a route, role, receipt or security check fails. Remove only newly added paths on rollback. No release or deployment is authorised.
