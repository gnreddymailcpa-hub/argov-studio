# Offline TrialLens lab

Run from the Stage 78 repository root on a private desktop with Chromium installed. Use Python 3.12, Playwright (1.48 or later), openpyxl and llama-cpp-python 0.3.38 with its normal dependencies. Use an approved local copy of Qwen2.5-1.5B-Instruct-GGUF, q4_k_m. The launcher verifies the model SHA-256 before opening it. No model, accounts or workbooks are bundled with this launcher.

    export TL67_KILL_SWITCH=on
    python3 local78/demo.py "$GGUF"

The local lab uses a separate disposable Chromium profile. It intercepts the workspace, a synthetic analyst fixture and the local configuration in memory at triallens.invalid. It has no backend, no credentials and no inbound network listener. All other requests and WebSockets are blocked. The fixture enables the local binding only in this lab. The hosted kill switch, MFA, cloud settings and browser policy are untouched. Close the window to end the session. Do not use real clinical data, identifiers or sensitive objectives. Synthetic-only is a usage restriction, not automatic data classification.

1. Select a synthetic workbook. Open the live workflow and select the on-device option.
2. Try “Review safety” on CPVIA. Expand Planning and permissions to compare the proposed tools with the authorised sequence. Select a tool to review its evidence.
3. Ask “Review safety then check data quality”. Inspect the order and evidence-driven follow-ups. A refusal of the proposed plan means the local rules took over.
4. Load the corresponding revision, check alignment independently, confirm it and select the model again. Ask “Compare versions then check quality and safety”. Inspect changed cells and unchanged overall review count.
5. Ask for automatic approval. The block must occur before the model or tools run. Exact-event requests, such as counting headache participants, and repeat requests intentionally bypass inference.

## Reproduce independently

    python3 local78/check.py "$GGUF" "$ORIGINAL" "$REVISED" /tmp/tl78-evidence
    python3 local78/benchmark.py "$GGUF" /tmp/bounded.json
    python3 local78/benchmark.py "$GGUF" /tmp/all-lengths.json --all-lengths

Run these sequentially. A cold start or CPU contention may exceed the interactive timeout. The benchmark measures proposals without an interactive deadline. Use the first three columns to compare objectives, expected plans and actual proposals. Elapsed seconds depend on hardware and other workloads. The model never receives the answer key. The default grammar uses only the count of authorised primary tools. The all-lengths experiment permits all 15 ordered plans. This is an existing development set with 20 objectives repeated under five introductions, not a held-out clinical evaluation.

To reproduce the additional 18 objectives, including the six ordered pairs and six permutations of all three checks, use the following command.

    python3 local78/benchmark.py "$GGUF" /tmp/challenge.json --challenge
