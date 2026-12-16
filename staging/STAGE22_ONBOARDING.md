# Stage 22 staging handoff

Use the emergent directory in the candidate branch. Compare the Emergent workspace first and preserve outstanding changes privately. Keep local secrets outside Git. Never sync the old preview history. Rebuild both the API and frontend together, with matching origins and the existing staging authentication settings. Use synthetic data.

## Acceptance

1. From Dashboard choose Explore Argov Studio. Check /welcome and /welcome#access in the preview wrapper and standalone. There should be one staging banner. Create an account through Clerk and verify the fallback after signup. Check sign-in, recovery, logout and back navigation.
2. Open personal Studio, create a test organization, invite another allowed account and accept the full code on the welcome page. Verify the new workspace and role. Check an invalid or reused code.
3. Create a support request, check isolation using a different account, then use /support#queue as an elevated administrator and reply. The requester sees the response on reload. The queue shows the most recent 100 requests. No external email is sent.
4. Save an agent with a calculator set to Ask first. Confirm 7 * 9 in Tools. Try priority routing in Workflows after saving. Confirm the branch result and governance audit. Suspend the agent and confirm refusal.

## Evidence and scope

Local MongoDB 7, simulated provider and test identities yielded 29 passing integration tests with seven warnings. Seven isolated checks, one publication status test and four card assertions passed. Chromium at 375, 768 and 1440 CSS pixels used a local React harness with simulated authentication, requests and a Studio iframe. It verified one banner after frame navigation, invalid invitation feedback, organization creation navigation and support form rendering. The real Clerk component bundle compiled separately using esbuild. This does not verify the deployed build.

The API executes saved text and condition workflows and manual or workflow built-in tool calls. Complex workflows, team orchestration, timers and model-requested tool execution still depend on the browser. External actions remain gated. Remote MCP, durable scheduling, commercial endpoints and independent acceptance are outstanding. Keep payments disabled. Confirm the hosted database location, limits, restore process and charges before deployment.
