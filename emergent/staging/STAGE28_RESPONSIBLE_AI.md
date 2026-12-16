# Stage 28 · Responsible AI

Open Governance, choose the workspace, then choose an agent or model in Responsible AI. Only workspace Owners can read or change assessments and export review evidence. Review reasons are visible to other Owners and exported. Keep personal data, prompts and secrets out of reasons.

1. Evaluate representative cases and enter human ratings for accuracy, safety and relevance. The score is the arithmetic mean rounded down. Set the minimum before saving. The default is 80. No model calls are involved in scoring.
2. High risk or explicit oversight requires independent Owner approval. If nobody else can approve, execution is refused. Prohibited risk and scores below the minimum block execution. Other existing rules can still deny access. Unassessed items retain existing behavior.
3. An assessment applies to one version per subject. A mismatch with the execution version blocks that path until reviewed. Reviewing a newer draft can therefore block an older live version. Model reviews apply to the configured route ID and fingerprint. The default model uses its provider and model name. Review new routes and cloned agents separately.
4. Opening an incident blocks subsequent governance decisions for that subject. Escalation records a state change for the workspace Owners. It does not notify external responders or cancel in-flight work. Resolution requires a reason and restores the assessment rules. One incident may be open per subject. Resolve before retiring an agent or removing a model.
5. Each action appends a revision. Concurrent changes to the same revision are refused. Review revisions participate in approval binding. The existing agent risk classification remains independent and continues to apply.
6. Export evidence downloads the latest 500 review events and 500 execution summaries for the workspace. Treat this file as confidential. This is a review aid, without certification or legal compliance claims.

## Verification

Run the backend pytest suite against disposable MongoDB. The Stage 28 test uses synthetic identities and simulated AI. Run tests/reviews_browser.cjs from the backend with the synthetic loopback harness on port 28923 and React, React DOM, esbuild and Playwright in NODE_PATH. It mounts the review panel in isolation against the real local API. Repeat the signed-in Governance journey on Emergent before accepting staging.
