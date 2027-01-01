// Offline fixtures for the championship Owner setup orchestration. No network, no provider, no database.
const { PROMPT_HASH, setupIdentity, POLICIES, nextStep, progress, policyStatus, runSetup, releaseTemplate } = await import((process.env.REPO_ROOT || process.cwd()) + "/frontend/src/pages/championship82Plan.mjs");

let ok = 0, n = 0;
const check = (name, c, d = "") => { n++; if (c) ok++; console.log(`${c ? "PASS" : "FAIL"} ${name}${d ? `  [${d}]` : ""}`); };
const FP = "dc44325357509791efe011149076d3c9a9b983dbf1ef24bb5512aa5c166359be";
const AGENT = "agent-1", ORG = "org-1";

// In-memory double of the existing server command semantics (role checks mirror stage82_management.command).
function server({ publishHold = false, expireAfter = Infinity, dropAt = -1, limit = 4, cap = 1 } = {}) {
  const s = { role: "OWNER", joined: true, organization: ORG, agent: AGENT, live: false, agent_record: null, model_rule: { id: "default", revision: 0, agents: [] },
    profiles: [{ id: "triallens82-gpt54mini", fingerprint: FP, ready: true, releaseVersion: "fixture", billing: "managed", provider: "openai", model: "gpt-5.4-mini" }], billing: null, policies: [], approvals: [],
    release: { control: { revision: 0 }, routeRevision: 0, profiles: [{ id: "triallens82-gpt54mini", fingerprint: FP }], agents: [] },
    configured_budget: { cap_usd: cap, attempt_limit: limit }, planner_prompt: "p" };
  const log = []; let calls = 0; let providerCalls = 0;
  const send = async (cmd) => {
    calls++;
    if (calls > expireAfter) return { ok: false, status: 401, studio: true, body: {} };
    if (calls === dropAt) { apply(cmd); return null; }            // saved server-side, response lost
    if (s.role !== "OWNER") return { ok: false, status: 403, studio: true, body: {} };
    const r = apply(cmd); log.push(cmd); return r;
  };
  function apply({ action, data, reason }) {
    if (reason.length < 3) return { ok: false, status: 422, studio: true, body: {} };
    if (action === "draft") { if (s.agent_record) return { ok: false, status: 409, studio: true, body: {} }; s.agent_record = { asset_id: AGENT, version: 1, published_version: null }; }
    else if (action === "model") { s.model_rule = { id: data.profile, revision: 1, agents: [AGENT], fingerprint: FP }; s.release.routeRevision = 1; }
    else if (action === "billing") s.billing = { value: { cap_usd: cap, attempt_limit: limit } };
    else if (action === "publish") {
      if (publishHold && !s.approvedPublish) { s.approvals = [{ approval_id: "ap-1" }]; return { ok: true, status: 200, studio: true, body: { status: "HOLD" } }; }
      s.prompt_sha256 = PROMPT_HASH; s.agent_record.published_version = 1; s.release.agents = [{ digest: "d".repeat(64) }];
    } else if (action === "policy_propose") {
      if (s.policies.some(p => p.conditions.capability === data.capability)) return { ok: false, status: 409, studio: true, body: {} };
      if ((data.capability === "triallens.protected_action") !== (data.effect === "DENY")) return { ok: false, status: 403, studio: true, body: {} };
      s.policies.push({ policy_id: `p-${s.policies.length}`, effect: data.effect, conditions: { capability: data.capability, role: "Editor" }, enabled: false, version: 1, created_by: "owner@x", stage82_reason: reason });
    } else if (action === "policy_review") return { ok: false, status: 403, studio: true, body: {} };
    return { ok: true, status: 200, studio: true, body: { status: "saved", action } };
  }
  return { s, send, log, refresh: async () => structuredClone(s), get calls() { return calls; }, get providerCalls() { return providerCalls; } };
}

// 1. Full authenticated Owner setup
let sv = server();
let res = await runSetup({ refresh: sv.refresh, send: sv.send, expectedOrg: ORG, confirmed: setupIdentity(sv.s) });
check("Owner setup completes draft, model, budget, publication and 15 proposals", res.done && sv.log.length === 19, `${sv.log.length} commands`);
check("commands run in the approved order", sv.log.slice(0, 4).map(c => c.action).join() === "draft,model,billing,publish");
check("model command uses triallens82-gpt54mini only", sv.log[1].data.profile === "triallens82-gpt54mini");
const props = sv.log.filter(c => c.action === "policy_propose");
check("exactly 15 proposals, one per capability", props.length === 15 && new Set(props.map(p => p.data.capability)).size === 15);
check("14 MONITOR + protected_action DENY", props.filter(p => p.data.effect === "MONITOR").length === 14 && props.find(p => p.data.capability === "triallens.protected_action").data.effect === "DENY");
check("every proposal has an individual meaningful reason", new Set(props.map(p => p.reason)).size === 15 && props.every(p => p.reason.length > 20));
check("all proposals remain disabled v1 pending review", sv.s.policies.every(p => !p.enabled && p.version === 1) && POLICIES.every(p => policyStatus(sv.s, p) === "pending"));
check("no Reviewer action ever submitted by the runner", !sv.log.some(c => ["policy_review", "approval_review", "release"].includes(c.action)));
check("progress shows 15 of 15 proposed, review waiting, live off", (g => g.proposed === 15 && g.review === "waiting" && g.live === "off")(progress(sv.s)));
check("no provider calls during setup", sv.providerCalls === 0);

// 2. Resumption / duplicate prevention
const again = await runSetup({ refresh: sv.refresh, send: sv.send, expectedOrg: ORG, confirmed: setupIdentity(sv.s) });
check("re-running after completion submits nothing (no duplicates)", again.done && sv.log.length === 19);
sv = server({ dropAt: 6 });
res = await runSetup({ refresh: sv.refresh, send: sv.send, expectedOrg: ORG, confirmed: setupIdentity(sv.s) });
check("uncertain response stops without retry", !!res.stop && /Uncertain/.test(res.stop) && sv.calls === 6, res.stop);
res = await runSetup({ refresh: sv.refresh, send: sv.send, expectedOrg: ORG, confirmed: setupIdentity(sv.s) });
check("resumption reconciles server state and continues without duplicating the saved step", res.done && sv.s.policies.length === 15 && new Set(sv.s.policies.map(p => p.conditions.capability)).size === 15);

// 3. Publication HOLD
sv = server({ publishHold: true });
res = await runSetup({ refresh: sv.refresh, send: sv.send, expectedOrg: ORG, confirmed: setupIdentity(sv.s) });
check("publication HOLD pauses with the waiting message", res.wait === "Waiting for independent publication approval" && !sv.s.policies.length);
res = await runSetup({ refresh: sv.refresh, send: sv.send, expectedOrg: ORG, confirmed: setupIdentity(sv.s) });
check("resume while approval pending keeps waiting (no bypass)", res.wait && sv.log.filter(c => c.action === "publish").length === 1);
sv.s.approvals = []; sv.s.approvedPublish = true;
res = await runSetup({ refresh: sv.refresh, send: sv.send, expectedOrg: ORG, confirmed: setupIdentity(sv.s) });
check("after genuine Reviewer approval the Owner resumes to completion", res.done && sv.s.policies.length === 15);

// 4. Conflicts and budget
sv = server(); sv.s.policies.push({ policy_id: "x", effect: "ALLOW", conditions: { capability: "triallens.protected_action", role: "Editor" }, enabled: false, version: 1 });
res = await runSetup({ refresh: sv.refresh, send: sv.send, expectedOrg: ORG, confirmed: setupIdentity(sv.s) });
check("existing conflicting policy stops setup before any command", !!res.stop && sv.calls === 0, res.stop);
sv = server(); sv.s.model_rule = { id: "other-profile", revision: 3, agents: [AGENT] };
res = await runSetup({ refresh: sv.refresh, send: sv.send, expectedOrg: ORG, confirmed: setupIdentity(sv.s) });
check("existing different model route is not overwritten", !!res.stop && sv.calls === 0);
sv = server({ limit: 10 });
res = await runSetup({ refresh: sv.refresh, send: sv.send, expectedOrg: ORG, confirmed: setupIdentity(sv.s) });
check("budget approval refused when limit is not 4", !!res.stop && !sv.s.billing && sv.log.length === 0, res.stop);
sv = server({ cap: 2 });
res = await runSetup({ refresh: sv.refresh, send: sv.send, expectedOrg: ORG, confirmed: setupIdentity(sv.s) });
check("budget approval refused when cap exceeds USD 1.00", !!res.stop && !sv.s.billing);
sv = server(); sv.s.billing = { value: { cap_usd: 1, attempt_limit: 10 } };
check("existing different budget record is reported as conflict", /differs/.test(nextStep(sv.s).stop || ""));

// 5. Access and session
sv = server(); sv.s.role = "REVIEWER";
res = await runSetup({ refresh: sv.refresh, send: sv.send, expectedOrg: ORG, confirmed: setupIdentity(sv.s) });
check("Reviewer cannot run Owner setup", !!res.stop && sv.calls === 0);
sv = server(); sv.s.joined = false;
check("unjoined identity refused", !!nextStep(sv.s).stop);
sv = server(); sv.s.role = "SERVICE";
check("service identity refused", !!nextStep(sv.s).stop);
sv = server({ expireAfter: 3 });
res = await runSetup({ refresh: sv.refresh, send: sv.send, expectedOrg: ORG, confirmed: setupIdentity(sv.s) });
check("session expiry stops and asks for sign-in", /Sign in again/.test(res.stop || "") && sv.log.length === 3);
sv = server();
res = await runSetup({ refresh: async () => ({ ...(await sv.refresh()), organization: "other" }), send: sv.send, expectedOrg: ORG, confirmed: setupIdentity(sv.s) });
check("organisation change stops setup", /organisation/.test(res.stop || "") && sv.calls === 0);
sv = server(); let stopFlag = false;
res = await runSetup({ refresh: sv.refresh, send: sv.send, expectedOrg: ORG, confirmed: setupIdentity(sv.s), cancelled: () => stopFlag, onStep: () => { if (sv.calls >= 2) stopFlag = true; } });
check("Owner cancel stops after the current step", /Cancelled/.test(res.stop || "") && sv.calls === 3);

// 6. Reviewer status mapping and release template
const st = { policies: [{ effect: "MONITOR", conditions: { capability: "triallens.safety", role: "Editor" }, enabled: true, version: 2, stage82_reviewer: "rev" },
  { effect: "MONITOR", conditions: { capability: "triallens.plan", role: "Editor" }, enabled: false, version: 2, stage82_reviewer: "rev" }] };
check("approved and rejected policies classified correctly",
  policyStatus(st, POLICIES[4]) === "approved" && policyStatus(st, POLICIES[1]) === "rejected" && policyStatus(st, POLICIES[0]) === "missing");
sv = server(); await runSetup({ refresh: sv.refresh, send: sv.send, expectedOrg: ORG, confirmed: setupIdentity(sv.s) });
const t = releaseTemplate(sv.s);
check("release template uses verified state, leaves evaluation blank",
  t.revision === 0 && t.routeRevision === 1 && t.profile === FP && t.pins.length === 1 && t.category === "generative"
  && t.evaluator === "" && t.cohort === "" && t.baseline.score === null && t.threshold === null);
sv = server();
const savedIdentity = setupIdentity(sv.s);
const unchanged = await sv.refresh();
res = await runSetup({refresh: async () => unchanged, send:sv.send, expectedOrg:ORG, confirmed:savedIdentity});
check("stale server state stops before resubmission", !!res.stop && sv.calls === 1);
for (const change of [
  s => {s.configured_budget.cap_usd = .5;}, s => {s.agent = "switched";},
  s => {s.profiles[0].fingerprint = "other";}, s => {s.planner_prompt = "changed";},
  s => {s.model_rule = {id:"triallens82-gpt54mini", agents:[AGENT],fingerprint:"different"};},
  s => {s.live = true;}
]) {
  sv = server(); change(sv.s);
  res = await runSetup({refresh:sv.refresh,send:sv.send,expectedOrg:ORG,confirmed:savedIdentity});
  check("configuration drift refused " + change, !!res.stop && sv.calls === 0);
}
sv = server(); let cancelled = false;
res = await runSetup({refresh:async()=>{cancelled = true;return sv.refresh();},send:sv.send,expectedOrg:ORG,confirmed:savedIdentity,cancelled:()=>cancelled});
check("cancel during refresh stops dispatch",!!res.stop && sv.calls === 0);
console.log(`TOTAL ${ok} / ${n}`);
process.exit(ok === n ? 0 : 1);
