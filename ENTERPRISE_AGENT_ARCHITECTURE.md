# Enterprise agent architecture

> Give one accountable agent a narrow choice of approved actions. Let Argov enforce permissions, perform calculations and verify the outcome at every step.

Argov Technologies | Architecture decision brief | Approved design baseline | Stages 42–50

## The decision before Stage 42

Start with a governed, read-only business process. Use the same report definition with an approved Excel snapshot and a customer-owned PostgreSQL view. Keep the existing four pillars, one visible agent and one shared execution path. Defer additional infrastructure until the pilot demonstrates a need.

## Where AI earns its place

|Task|Recommended execution|
|---|---|
|“Give me the weekly report.”|A saved workflow calculates a known metric, checks the totals and prepares a draft. No model call is necessary.|
|“Why did the count change?”|One agent chooses from approved checks such as data freshness, cohort changes and duplicate events. It asks for clarification if the intended population is unclear.|
|“Send the report to the sponsor.”|A named reviewer sees the exact file and recipients. The pilot stops at a draft. A future delivery service would need a fresh authorization and a receipt.|

## Three priorities

1. Close hosted acceptance for Stages 39–41 with synthetic data. Resolve the distinction between a dataset calculation, an AI request and an export before adding database access.

2. Define a reusable action, a governed metric and an evidence record. Use them first in the existing Python application. Keep MongoDB for Argov state during this experiment.

3. Compare a fixed workflow with a constrained planner on the same tasks. Expand autonomy only when measured outcomes justify it. A second agent needs a distinct responsibility or a measured benefit.

**Release gate** — Complete [hosted acceptance](emergent/staging/STAGE41_HANDOFF.md) before implementation. Approval of the architecture grants no authority to publish, spend credits, enable payments or process live customer records.

# What the evidence supports

> Start with the simplest system that completes the business task reliably. Increase autonomy where the path genuinely depends on evidence discovered during the run.

## Findings and their limits

|Evidence|Implication for Argov|
|---|---|
|Production practice [1]|Measuring Agents in Production reports 20 case studies and a survey of 86 practitioners across 26 domains. It reports 68% executing at most ten steps before human intervention. This describes a sample. It does not establish a universal step limit.|
|Agent count [2]|Across 260 configurations and six benchmarks, the scaling study reports relative changes from +80.8% on decomposable financial reasoning to −70% on sequential planning. Test the actual workflow before funding a team architecture. These are not forecasts for Argov.|
|Design guidance [3–5]|OpenAI, Anthropic and Microsoft all recommend beginning with lower complexity. Keep calculations and policy decisions deterministic. Use a planner when the next safe check depends on the last result.|
|Evaluation [6, 7]|The tau-bench study examines reliability across repeated trials. Anthropic describes grading actual end states. Check what changed in the system, including unintended work, regardless of how convincing the final response sounds.|
|Control placement [8–11]|NIST emphasizes governance, provenance, testing and incident handling. OWASP identifies agent-specific risks. AWS demonstrates gateway enforcement, and Cedar documents explicit permits with overriding prohibitions. Apply the principle without committing to a vendor.|

## How this changes the strategy

The earlier roadmap went directly from database access to planning and autonomous execution. Introduce the action permissions, evidence requirements and recovery tests first. Otherwise each connector creates its own rules, and every new autonomous feature inherits those differences.

**Research quality** — The production and scaling studies are empirical preprints. Vendor guidance describes design patterns. Standards and guidance inform controls. None of these sources establishes clinical validity, product certification or a return on investment.

# What Argov can reuse today

> The largest opportunity is to connect existing controls across the full life of a task. Replacing the application or adding a second approval system would increase risk.

## Source review

The local manifest at a5adeed references application baseline 4e50f0f. All 187 listed files matched their SHA-256 hashes. This confirms local source consistency only. The last hosted evidence supplied for Excel covers the document importer at e589c71. Combined hosted validation for Stages 39–41 is still unconfirmed.

|Observed in the application [24]|Architecture consequence|
|---|---|
|Dataset identity|core/datasets.py stores versioned rows as JSON. core/analytics.py checks saved or published links and runs supported questions locally. Reuse pins. Add a source reference and metric version for external data.|
|Authorization order|routes/studio.py evaluates governance before setting the local dataset tool and model labels. Existing role and link checks still apply. The policy decision should see the true operation, data scope and destination before any release of results.|
|Connection semantics|core/connections.py returns a maximum of ten rows for PostgREST reads. That is suitable for preview. A complete population metric needs a dedicated aggregate query or a verified complete snapshot.|
|Approval and restart|core/routing.py tracks request identity and reviews. core/schedules.py limits unattended work. server.py marks interrupted runs and pauses schedules on startup. Preserve these safeguards until automatic recovery is proven safe.|
|Teams and evaluation|core/team_runtime.py assigns manager, specialists and reviewer. Stage 28 records human ratings. Retain both for appropriate uses. Add repeatable end-state tests before relying on planning or machine review.|
|Exports|studio_ui/reports.js generates HTML and CSV in the browser. A local file can outlive access. Future controlled exports need authorization, server-side redaction, evidence and an explicit disclosure policy.|

**Scope boundary** — This is a targeted source review and comparison with supplied reports. It is not a new penetration test, full runtime audit, hosted acceptance run or verification of deployment terms.

# Four pillars, one execution path

> A business user sees a goal, the evidence available, what the agent proposes and what needs their decision. Administrators manage delegation, versions and limits once.

Request → Plan → Decide → Execute → Verify. Shared identity, tenant boundaries, limits, evidence and stop controls.

## Responsibilities and boundaries

|Pillar|Owns the decision|
|---|---|
|BUILD|Who owns this agent, what outcome is expected, which approved skills are available and which tests must pass? Publish an immutable release with pinned dependencies.|
|CONNECT|Which data, identities, models and destinations are approved? Bind a connection per tenant. Keep credentials, schema discovery, metric definitions and source adapters here.|
|OPERATE|What happened, what remains and who needs to act? Show one run timeline, cost, deadlines, exceptions, recovery and outcome. Stop and resume must respect current access.|
|GOVERN|Who may authorize which action, for what purpose and under which conditions? Maintain policies, reviews, evaluations, incidents and evidence. Enforce rules for scheduled and manual work alike.|

## Deployment choice

Keep a modular FastAPI application and a separate worker process when needed. The control plane stores approved definitions and policy. The execution plane accesses customer data under scoped credentials. The evidence store records decisions and outcomes with tenant isolation. These can start as logical modules.

**Portability rule** — Separate a business data connection from hosting Argov's own application database. For customer-cloud deployments, move the worker and secret resolution into the customer's network first. Confirm every outbound destination before claiming residency.

# Permission belongs to the action

> A user may be allowed to compute an aggregate while being denied permission to export it, send it elsewhere or put it in a model prompt. Check each action separately.

## One reusable contract for skills, tools and models

|Contract element|Required fields and enforcement|
|---|---|
|Definition|Stable ID, version, owner, purpose, input and output schemas, risk, data class, allowed roles, runtime limits, retry behavior and required proof. A reusable asset carries no credentials or inherited grants.|
|Delegation|Bind tenant, user or service principal, agent and release, allowed resource, action, purpose, audience and expiry. The executor obtains short-lived authority. Use distinct downstream tokens and validate their audience [12–14].|
|Decision|Evaluate effective rights from user, agent, source and tenant policy. Deny missing scope or unknown destinations. A monitoring requirement adds evidence. It never overrides a denial. A mandatory approval takes precedence over ordinary permission.|
|Approval|Seal the plan step, canonical arguments, input snapshot, destination, content digest, policy and expiry. A separate eligible human approves once. Recheck current roles, suspension and source access on resume. A material change invalidates consent.|
|Result|Return a typed status, aggregate result or protected artifact reference, source version, timestamp, cost and verification receipt. Record requester, approver, executor and beneficiary separately. Keep raw prompts and patient values out of general logs.|

## Defence against misleading content

Treat documents, database text, tool descriptions, model output and retrieved memory as untrusted data. A result can suggest the next check but cannot introduce a new destination or authorize a tool. Use schema validation, approved destinations and restricted outbound network paths [14, 15].

**Separation of duties** — A second model can critique an answer. It cannot serve as an independent human approver. Platform administrators should not acquire customer data access through their operational role. Emergency access needs an explicit, expiring and reviewed process.

# One metric across Excel and SQL

> Define the clinical question once. Excel and PostgreSQL should give the same numerator, denominator and exclusions when they represent the same approved snapshot.

## First reusable analysis

Question — How many subjects in each assigned arm have at least one recorded adverse event? This is a descriptive count. It does not establish causality, clinical significance or treatment-emergent risk.

|Rule|Specification for the pilot|
|---|---|
|Population|One eligible ADSL row per subject at an agreed cutoff. Specify the study, dates, safety population and arm definition. For multiple studies use STUDYID plus USUBJID unless global uniqueness is verified.|
|Event definition|Count a subject once if a matching ADAE record meets the approved definition. Multiple events do not increase the subject count. Preserve the event count separately. If treatment-emergent events are requested, require a new approved definition.|
|Calculation|Use an existence check or deduplicate subject keys before joining. Keep subjects with zero events in the denominator. Report numerator, denominator, rate, missing keys, duplicates, unmatched events and snapshot timestamp.|
|Quality gate|An invalid key, missing required field, changed schema, inconsistent cutoff or incomplete extraction stops the report. If a source has changed, label the result stale. Never silently switch to a different source.|
|Disclosure|Use aggregate-only output by default. Apply customer-approved suppression, including complementary cells and repeated-query risks. Test downloads separately. A minimum group size alone does not ensure anonymity.|

## First database connection

Start with administrator-approved views, verified TLS, private connectivity where required and a dedicated read-only role. Enforce row and column restrictions at the source. Test the actual execution identity. PostgreSQL owners and BYPASSRLS roles can bypass ordinary row policies [16].

Compile typed requests to approved parameterized templates. Allowlist identifiers and joins. Bound query cost, duration, concurrency and result size. Record data cutoff and provenance. A live query timestamp alone cannot reproduce a past result. Retain an approved immutable extract or a recoverable source version where justified.

**Clinical boundary** — Use synthetic or authorized de-identified test data. A qualified reviewer determines fitness for use. Production use in clinical investigations requires a separate intended-use, quality, privacy and regulatory assessment [17].

# Recover work without repeating it

> A restart must distinguish an action that never started, one that succeeded and one whose outcome is unknown. Each requires different recovery behavior.

## State and recovery

Plan → Validate → Authorize → Wait if required → Execute → Verify → Complete. From any active step allow cancellation or escalation. An uncertain external outcome enters Reconciliation. No automatic retry is allowed there without proof that it is safe.

|Failure or change|Required behavior|
|---|---|
|Two workers claim a task|Use conditional writes and a monotonically increasing claim number. The storage layer must reject stale writers. Keep one stable operation ID across retries. A fresh attempt gets its own attempt ID.|
|Approval expires while waiting|Pause before dispatch. Check current policy and the approved step digest. Request fresh review for changed arguments, artifact, recipient, permissions or data snapshot.|
|Provider accepts, worker crashes|Use a provider idempotency key and retrieve its receipt. If unavailable, quarantine the attempt and assign a human reconciler. Never promise exactly-once delivery across independent systems.|
|Cost or usage is uncertain|Reserve against the budget, mark the amount provisional and reconcile against provider evidence. Keep an authenticated correction trail. A reservation is insufficient evidence for a final customer invoice.|
|Model or region unavailable|Fail closed or use a pre-approved equivalent with the same processing boundaries and evaluations. Record fallback identity. Never silently move data, change providers or spend a different tenant's credits.|

## Build or adopt

Keep the present scheduler for bounded, side-effect-free jobs. Before adding long waits or external writes, compare the current worker with Temporal using identical restart tests. Temporal offers durable workflow execution. Activities that write still need idempotency [18]. LangGraph persistence can help reasoning checkpoints [19]. Introduce one owner of run state.

**Storage rule** — Persist a pending action together with its local state transition, using a single atomic record or a supported database transaction [20]. Never place network calls inside retried database transactions. Verify actual hosting support before choosing the mechanism.

# Prove the platform in one pilot

> Freeze the success criteria before implementation. This sequence records the approved direction. Each phase earns the next through evidence from the exact candidate release.

## Recommended sequence

|Phase|Deliverable and stop rule|
|---|---|
|39–41 acceptance|Import the combined release. Run hosted Excel → review → agent link → calculation → chart → export with synthetic data. Test separate roles, revocation, withdrawal, cross-tenant reads, phone layout and restart. Resolve material failures first.|
|42 · Action controls|Classify dataset reads, calculations and exports before policy evaluation. Version the action contract and evidence record. Prove that permission to calculate does not grant permission to export, share or deliver.|
|43 · Source parity|Add one read-only PostgreSQL adapter and one governed metric. Prove Excel parity, isolation, data freshness, suppression, timeout behavior and immediate revocation. Use the same metric in a second workflow.|
|44 · Recovery|Rehearse worker termination, duplicate events, stale claims, backup restoration, delayed approval and uncertain delivery against a simulator. Assign the accountable operator for each exception.|
|45 · Bounded agent|In shadow mode, let one agent choose approved checks and draft explanations. Compare it with the fixed baseline. Prohibit external writes. Stop when evidence is insufficient, limits are reached or the task changes.|
|46+ · Controlled expansion|Select the next connector or action by measured customer need. Add external execution only after independent review, explicit release approval, operational monitoring, tested rollback and a narrow tenant allowlist.|

## Expansion milestones

- **46** — Outcome evaluation, recovery and bounded replanning. Verify end states after every attempt.
- **47** — Event-driven execution and persistent memory. Require event deduplication, scoped retention and revocation.
- **48** — Enterprise connectors and private infrastructure. Verify network isolation, credential rotation and outbound controls.
- **49** — Advanced governance for agents, AI and ML. Verify model lineage, drift review and rollback.
- **50** — Independent end-to-end validation and commercial readiness assessment. Any release requires a separate decision.

## Outstanding operating decisions

Confirm database region, backup restore procedure, capacity, alert delivery, authentication recovery and the actual deployment identity. Recheck the reported root security headers and preview database limit on the relevant environment. Keep preview and production evidence separate.

**Commercial boundary** — No hosting purchase is implied. Compare cost per verified outcome, including inference, database, orchestration, support and reviewer effort. Collect real baseline measurements before selecting a managed workflow service.

# How to decide if the agent adds value

> Test the outcome and the permissions together. A persuasive answer with an incorrect denominator, a leaked value or an unapproved side effect is a failed run.

## Proposed experiments and release gates

|Test|Evidence required|
|---|---|
|Baseline versus planner|Use the same data, permissions, tools and task set. Compare a fixed workflow, one constrained agent and optional human assistance. Blind the reviewer to which method produced the draft.|
|Repeatability|Start with 30 synthetic scenarios, each run five times per design. Include routine, ambiguous, denied, adversarial and recovery cases. Record first-attempt success and the share of scenarios passing all five attempts [6, 7].|
|Non-negotiable checks|Require exact subject and event counts, approved rounding, valid lineage and no unsafe releases in the test suite. Stop for any unauthorized action, cross-tenant disclosure, duplicate delivery or incorrect clinical denominator. Zero observed incidents is not a safety guarantee.|
|Planner limits|Proposed starting limits are five tool calls, one replan and no external writes. Set monetary and time limits per tenant before trials. Escalate a repeated failure or unresolved ambiguity. These are pilot values, not industry rules.|
|Business improvement|Measure time to verified result, reviewer minutes, corrections, cost per accepted outcome and p95 latency. Pre-agree a meaningful improvement with the process owner. Retain the fixed workflow if the agent provides no clear benefit.|
|Model and ML changes|Pin provider, model, prompt, skill and evaluator versions. For predictive models record intended use, evaluation cohorts, calibration, subgroup performance and drift thresholds. Re-evaluate materially changed versions and retain rollback.|

## What the end user sees

“Prepare this week's safety summary” → select an approved study and cutoff → inspect the proposed checks → see the denominator and supporting evidence → approve or request changes. Only show technical details on demand. Keep clinical interpretation with the assigned reviewer.

**Scale decision** — A second agent needs a measured benefit on separable work or a genuinely different authority boundary. Reuse a skill for a new calculation. Use a human for independent accountability.

# Evidence and design choices

> Select a source title to open it. Citations distinguish primary research, standards, product documentation and Argov-specific observations.

1. [Measuring Agents in Production](https://arxiv.org/abs/2512.04123) — Research · survey and cases
2. [Towards a Science of Scaling Agent Systems](https://arxiv.org/abs/2512.08296) — Research · controlled benchmark
3. [OpenAI · A practical guide to building agents](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf) — Orchestration and guardrails
4. [Anthropic · Building effective agents](https://www.anthropic.com/engineering/building-effective-agents) — Workflow and agent selection
5. [Microsoft Azure · AI agent orchestration patterns](https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/ai-agent-design-patterns) — Complexity and design choices
6. [Tau-bench · Tool, agent and user interaction](https://arxiv.org/abs/2406.12045) — Research · repeated trials
7. [Anthropic · Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) — Outcome-based evaluation
8. [NIST AI 600-1 · Generative AI Profile](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) — Risk management guidance
9. [OWASP · Top 10 for Agentic Applications 2026](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/) — Security risk taxonomy
10. [AWS · Policy in Amazon Bedrock AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy.html) — Example of gateway controls
11. [Cedar · Authorization algorithm](https://docs.cedarpolicy.com/auth/authorization.html) — Decision semantics
12. [IETF RFC 9700 · OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700.txt) — Privilege restriction and OAuth
13. [IETF RFC 8693 · OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.txt) — Delegation and actor identity
14. [MCP · Authorization, 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization) — Audience and token handling
15. [OpenAI · Designing AI agents to resist prompt injection](https://openai.com/index/designing-agents-to-resist-prompt-injection/) — Untrusted content and actions
16. [PostgreSQL · Row security policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) — Database enforcement
17. [FDA · E6(R3) Good Clinical Practice, September 2025](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/e6r3-good-clinical-practice-gcp) — Clinical quality and reliability
18. [Temporal · Activity definition](https://docs.temporal.io/activity-definition) — Idempotency and retries
19. [LangChain · LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/durable-execution) — Checkpoint and resume
20. [MongoDB · Transactions](https://www.mongodb.com/docs/manual/core/transactions/) — Atomicity and deployment scope
21. [A2A · Protocol specification](https://a2a-protocol.org/latest/specification/) — Independent agent interoperability
22. [OpenTelemetry · Handling sensitive data](https://opentelemetry.io/docs/security/handling-sensitive-data/) — Telemetry and minimization
23. [NIST · AI Agent Standards Initiative](https://www.nist.gov/caisi/ai-agent-standards-initiative) — Standards development
24. [Argov · Source tree at a5adeed, private](https://github.com/gnreddymailcpa-hub/argov-studio/tree/a5adeedf47ead8336a3bff7edf5d4ddc4039ac7e/emergent) — Baseline and staging documents

**Interoperability decision** — Use MCP when a governed external tool needs it. Consider A2A only when separately operated agents must collaborate [21]. Minimize telemetry [22]. Track the NIST agent initiative [23] without treating evolving standards as certification.
