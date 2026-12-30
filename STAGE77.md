# TrialLens Stage 77 • Live workflow

Preview candidate built on 041823c3586aa724bc821fb18d65133b034274fa. Only frontend/workspace.html changes at runtime. No n8n service, remote library, connectors, new endpoints or migrations. The diagram is an execution viewer, not a workflow editor. Synthetic study data only.

## Using the workspace

1. Load a study and select **Open live workflow**, or **Workflow** in the desktop rail. The separate original Investigation goal still handles individual field queries, filters and the protected clinical report workflow.
2. Select a preset or enter an objective, then select **Plan & investigate**. Use **Review safety** for confirmed roster and event mappings, **Investigate data quality** for any supported workbook, or **Full review** in the canvas for both descriptive checks. Use Compare revised file and confirm row alignment only for comparisons. Do not compare misaligned files by position.
3. For a particular recorded event ask “How many participants reported a headache?” The exact-term path uses confirmed mappings, an unambiguous AEDECOD, AETERM or EventTerm column and case-insensitive trimmed matching. It checks flags, counts distinct eligible people, compares a second count from source rows, suppresses groups with fewer than five eligible participants and adds repeat-event analysis when needed. An unknown or ambiguous term goes to HOLD. The term path is local and deterministic. It does not send the question to the model.
4. Select nodes to see status, scope and verification details. Current tool results appear in the inspector only after the full run is accepted for display. HOLD may include descriptive findings requiring review. BLOCK suppresses findings. Inspect Execution log, the reviewer checklist and the separate governance history. Nothing in this graph can submit, approve or export a protected report.
5. Pause and resume at checkpoints. Stop invalidates the run and discards unpublished findings. Synchronous tool calls and an already started on-device model request cannot be interrupted mid-call. Pausing does not extend the 20-second budget. Do not use wall time as compute time. Elapsed time includes render checkpoints, local model waiting and pauses. Tool timing covers calculation plus verification and rounds to milliseconds. A model attempt means an attempted browser planner invocation, not proof of inference. No memory or billing estimate.
6. Replay animates the last five run traces for this loaded study without running tools or inference. Historical frames omit raw questions, field values and result text. The inspector goes back to the current view when replay ends. Replay is local, transient and distinct from the 20-entry decision history and from server audit records. Load a replacement or clear the study to discard it. Rows in parallel lanes represent dependencies. The numbered tools execute serially.

## Implementation and boundaries

The view is driven by actual scope checks, plan selection, the bounded dispatch loop and result verification. Registered follow-ups cover changed cells becoming blank, quality exceptions and repeat events. An invalid model scope is blocked and replaced by the validated rule plan. This is separate from a blocked investigation. There is no privileged operation on the canvas. Local controls do not replace server authorisation. The existing model policy and opt-in remain intact. The Stage 76 Qwen replay of 67/100 raw scope matches is historical, not a new model benchmark. This revision adds no LLM weights and makes no claim of greater model accuracy.

## Offline reproduction

Run from a disposable checkout. Supply private paths for the synthetic original and revision. Use Chromium, Playwright, openpyxl, Node and the existing backend test dependencies.

    export TL67_KILL_SWITCH=on
    sha256sum -c STAGE77.sha256
    (cd frontend && node --check server.js && node build.js)
    node tests/kernel74.mjs
    node tests/policy76.mjs
    python3 tests/stage77.py "$ORIGINAL" "$REVISED" --shots /tmp/preview77
    for suite in stage76 stage75a stage75 stage74 stage73; do python3 tests/$suite.py "$ORIGINAL" "$REVISED" || exit 1; done
    python3 tests/check_hosted75a.py

Run tests/verify.py only with isolated test dependencies, mocked HTTP and disposable in-memory database and backend on PYTHONPATH. It sets simulated environment values inside its own process. Do not point it at a hosted service. Report any failed assertion, including resize timing, separately. The 75A test checks the panel parent immediately after viewport resize. Check the final rendered parent independently after a browser frame at each size.

## Demonstration checkpoints

- tests/NewStudy.xlsx has four headache reports across three people (3/12 or 25%, North 2/6, South 1/6). One repeat. No revision is needed.
- Original synthetic CPVIA safety has 42 of 57, 90 qualifying reports and 48 additional events. A combined review of both versions should identify R38, R48 and R57, 8 invalid to 5 invalid plus 3 blanks, and unchanged safety. The draft stays on HOLD.
- Try an automatic approval, a missing mapping and an independent inventory. Check that the first blocks without dispatch, the second holds, and inventory quality can still run.
- Do not commit private inputs, session data or screenshots containing confidential records. This is not clinical or production clearance.
