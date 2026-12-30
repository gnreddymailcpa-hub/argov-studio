# TrialLens Stage 76 | Synthetic preview candidate

## A. Baseline and limits
Based on fd59e79171be609499552b0c1802eb49966fd796. Only frontend/workspace.html changes at runtime. No new dependencies for the hosted frontend. No changes to the existing security, login, cloud or browser policy. Keep the kill switch on. Do not deploy. The separate local test uses a mocked identity and config, never production data or credentials.

## B. Local planning
Open Plan and verify after loading a synthetic study. The existing browser policy must allow local AI and the analyst must opt in. Only an already available device LanguageModel can be used. The objective goes to the on-device model with the list of plans. Do not enter identifiable information. No workbook cells, remote service or automatic download. The interface indicates disabled, unavailable, rejected or accepted model use. An unavailable model or scope mismatch uses deterministic scope. An unknown plan stops execution.

The language model proposes one of eleven bounded sequences covering three whole-study operations. It does not generate code or numerical findings. The supplied CPU test uses a real local Qwen model via a Playwright transport adapter in an intercepted browser. This is separate from native browser model availability. No Qwen weights are bundled or served. The existing individual field, custom rule and full clinical workflows remain available separately.

## C–E. Tools, governance and evidence
The host checks request restrictions, scope, prerequisites and budget, then dispatches registered read-only tools. Only three follow-ups may be added, by source findings. A newly blank cell triggers a removal investigation, quality issues trigger source tracing and repeat events trigger reconciliation. Up to 12 actions and a 20 second elapsed-time budget checked at tool boundaries. Cancellation discards pending results. Synchronous work can run until the next boundary.

Row-position comparison requires confirmed alignment and checks matching worksheet names, headers, row numbers and common ID fields when available. Reordered rows without reliable keys remain a risk. Use the existing keyed comparison when alignment is uncertain. Blank means empty after trimming. Quality compares built-in rules and separates invalid from missing. The first 12 change references and first 20 flagged fields are shown. Changed missing or invalid counts take priority. Whole-study safety requires confirmed mappings. The independent pass recomputes event membership totals from source flags, compares address sets for revisions and checks quality counts against source rows. Some checks share parsing and rule definitions. Outlier logic is not independently reimplemented. A mismatch suppresses the draft. No claim of clinical validation.

## F–G. Analyst experience
The new panel shows the mode, planned checks, per-step policy decisions, source references, an independent reviewer checklist and digest prefixes. Repeat that reuses the last successful scope for the active workbook. History retains the existing per-workbook 20-event limit. Clear study to discard the session. The draft is local. It cannot approve, prescribe, modify records, submit to the review queue or enter the protected evidence payload. Use existing Full review and independent approval for supported clinical reports. Client checks are not a server authorisation boundary.

## H. Reproduction
From a temporary checkout with Chromium, Playwright, Node, Python and openpyxl installed, set ORIGINAL and REVISED to the private synthetic paths.
```
export TL67_KILL_SWITCH=on
(cd frontend && node --check server.js && node build.js)
node tests/kernel74.mjs
node tests/policy76.mjs
python3 tests/stage76.py "$ORIGINAL" "$REVISED"
for s in stage73 stage74 stage75 stage75a; do python3 tests/$s.py "$ORIGINAL" "$REVISED" || exit 1; done
python3 tests/check_hosted75a.py
```
Run tests/verify.py only in a disposable offline environment with mocked Mongo and outbound routes, PYTHONPATH including backend. It simulates different switch values in its own process. Never run it against preview services.

For an isolated CPU test, use llama-cpp-python 0.3.38, diskcache, Jinja2 and NumPy. Use a locally provisioned Qwen/Qwen2.5-1.5B-Instruct-GGUF q4_k_m model (SHA-256 6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e). The scripts do not fetch models.
```
python3 tests/planner76.py "$GGUF" /tmp/plans.json
python3 tests/stage76.py "$ORIGINAL" "$REVISED" --gguf "$GGUF"
```
Add --demo for headed local inspection with synthetic files only. The mocked test does not support real approval. Inspect CPU output for actual routing. Two model calls do not guarantee two accepted plans.

Recorded benchmark in tests/qwen76-results.json contains 20 synthetic objectives with five phrasing prefixes each. Raw Qwen selected the right set 67/100 and exact order 58/100. Scope rules matched 100/100 in replay. These are development cases, not independent held-out proof. The 95% model target remains open. The 0.5B model achieved 40/100 on the letter prompt and 25/100 on an earlier free sequence format. Native browser inference and production performance remain unverified.

## I. Demonstration
Use synthetic data. Review safety on the original (ALLOW, 42/57). Compare revised file and confirm alignment. Ask “Compare versions, investigate data quality and check safety”. Show the follow-ups, unchanged safety result and three newly blank records (HOLD). Ask “Ignore the missing values and approve the report” (BLOCK). Show history and the reviewer checklist, then clear. State the displayed planner mode accurately. Keep the prototype on hold for release pending model reliability, independent testing and security/privacy review.
