// Pure setup planning for the championship console. Every decision is derived from server state.
export const PROFILE = "triallens82-gpt54mini";
export const PROMPT_HASH = "2fb943502277e63e45e603f4cd47eee74dd4ebc54284133aa1fbb732dd651302";
export const PROFILE_HASH = "dc44325357509791efe011149076d3c9a9b983dbf1ef24bb5512aa5c166359be";
export const MODEL = "gpt-5.4-mini";
export const MAX_ATTEMPTS = 4;
export const MAX_USD = 1;

export const POLICIES = [
  ["triallens.ingest", "MONITOR", "Read the uploaded synthetic workbook for a governed investigation"],
  ["triallens.plan", "MONITOR", "Let the managed model order approved task IDs only, with metering"],
  ["triallens.quality", "MONITOR", "Run deterministic data-quality checks before analysis"],
  ["triallens.population", "MONITOR", "Calculate the eligible safety population"],
  ["triallens.safety", "MONITOR", "Run deterministic adverse-event safety analysis"],
  ["triallens.event_count", "MONITOR", "Count participants and reports for an exact event term"],
  ["triallens.compare", "MONITOR", "Compare original and revised workbooks on confirmed rows"],
  ["triallens.serious_events", "MONITOR", "Summarise serious adverse events"],
  ["triallens.discontinuation", "MONITOR", "Summarise study discontinuation"],
  ["triallens.efficacy", "MONITOR", "Produce descriptive efficacy summaries"],
  ["triallens.survival", "MONITOR", "Check survival-data readiness and hold when unsupported"],
  ["triallens.evidence", "MONITOR", "Attach source-evidence references to findings"],
  ["triallens.quality_evidence", "MONITOR", "Follow up quality findings with source evidence"],
  ["triallens.repeat_verification", "MONITOR", "Independently repeat calculations before release"],
  ["triallens.protected_action", "DENY", "Explicitly deny automatic approval and other protected actions"],
].map(([capability, effect, purpose]) => ({ capability, effect, purpose,
  reason: `${effect === "DENY" ? "Deny" : "Monitor"} ${capability}: ${purpose}` }));

const find = (state, cap) => (state.policies || []).filter(p => p.conditions?.capability === cap);

export function policyStatus(state, spec) {
  const rows = find(state, spec.capability);
  if (!rows.length) return "missing";
  if (rows.length > 1 || rows[0].effect !== spec.effect || rows[0].conditions?.role !== "Editor") return "conflict";
  const p = rows[0];
  if (p.enabled && p.version >= 2 && p.stage82_reviewer) return "approved";
  if (!p.enabled && p.version === 1 && !p.stage82_reviewer) return "pending";
  return !p.enabled && p.stage82_reviewer ? "rejected" : "conflict";
}

export function progress(state) {
  const a = state.agent_record;
  const rule = state.model_rule || {};
  const prof = (state.profiles || []).find(p => p.id === PROFILE);
  const bill = state.billing?.value;
  const pols = POLICIES.map(p => policyStatus(state, p));
  const rel = state.release?.control || {};
  return {
    draft: a ? "done" : "todo",
    model: rule.id === PROFILE && rule.agents?.length === 1 && rule.agents[0] === state.agent && prof?.fingerprint && rule.fingerprint === prof.fingerprint ? "done"
      : rule.id === "default" && rule.revision === 0 ? "todo" : "conflict",
    billing: bill ? (bill.attempt_limit === MAX_ATTEMPTS && bill.cap_usd > 0 && bill.cap_usd <= MAX_USD && bill.cap_usd === state.configured_budget?.cap_usd && bill.attempt_limit === state.configured_budget?.attempt_limit ? "done" : "conflict") : "todo",
    publish: a?.published_version ? "done" : (state.approvals || []).length ? "waiting" : "todo",
    proposed: pols.filter(s => s !== "missing").length,
    conflicts: POLICIES.filter((_, i) => pols[i] === "conflict" || pols[i] === "rejected").map(p => p.capability),
    review: pols.every(s => s === "approved") ? "done" : pols.some(s => s === "pending") ? "waiting" : "todo",
    release: rel.active ? "done" : rel.pending ? "waiting" : "todo",
    live: state.live ? "on" : "off",
  };
}

// Next authorised Owner command, or a stop reason. Never returns a Reviewer action.
export function nextStep(state) {
  if (!state || state.role !== "OWNER" || !state.joined) return { stop: "Only the signed-in, joined championship Owner can run setup." };
  const g = progress(state);
  const budget = state.configured_budget || {};
  if (g.model === "conflict" || g.billing === "conflict") return { stop: "Existing model or budget configuration differs from the approved setup. Nothing was changed." };
  if (g.conflicts.length) return { stop: `Existing policy differs or was rejected: ${g.conflicts.join(", ")}. Resolve it through separate review.` };
  if (g.draft === "todo") return { action: "draft", data: {}, reason: "Save the approved fixed TrialLens planner draft", label: "Agent draft" };
  if (g.model === "todo") return { action: "model", data: { profile: PROFILE }, reason: "Approve managed gpt-5.4-mini planning route for the championship", label: "Managed model" };
  if (g.billing === "todo") {
    if (!(budget.attempt_limit === MAX_ATTEMPTS && budget.cap_usd > 0 && budget.cap_usd <= MAX_USD))
      return { stop: `Effective budget must be at most USD ${MAX_USD.toFixed(2)} with ${MAX_ATTEMPTS} attempts before approval.` };
    return { action: "billing", data: {}, reason: `Approve USD ${budget.cap_usd.toFixed(2)} cap and ${budget.attempt_limit} lifetime model attempts`, label: "Budget" };
  }
  if (g.publish === "waiting") return { wait: "Waiting for independent publication approval" };
  if (g.publish === "todo") return { action: "publish", data: {}, reason: "Publish TrialLens for independent review", label: "Publication" };
  const spec = POLICIES.find(p => policyStatus(state, p) === "missing");
  if (spec) return { action: "policy_propose", data: { capability: spec.capability, effect: spec.effect }, reason: spec.reason, label: `Policy ${spec.capability}` };
  return { done: true };
}

export function releaseTemplate(state) {
  const r = state.release || {};
  const prof = (r.profiles || []).find(p => p.id === PROFILE);
  return { action: "propose", revision: r.control?.revision ?? 0, routeRevision: r.routeRevision ?? 0,
    profile: prof?.fingerprint || "", pins: (r.agents || []).map(a => a.digest), category: "generative",
    intendedUse: "Plan bounded descriptive investigations on synthetic clinical workbooks; deterministic tools compute results; human review required",
    evaluator: "", cohort: "", baseline: { score: null }, threshold: null };
}

// Bind the Owner's consent to the values displayed before the first command.
export function setupIdentity(state) {
  const profile = state.profiles?.find(p => p.id === PROFILE);
  const budget = state.configured_budget;
  if (!state.agent || !state.organization || state.live !== false || !state.planner_prompt ||
      profile?.fingerprint !== PROFILE_HASH || profile?.model !== MODEL || profile?.provider !== "openai" ||
      profile?.billing !== "managed" || !profile.ready || !profile.releaseVersion ||
      budget?.attempt_limit !== MAX_ATTEMPTS || !Number.isFinite(budget?.cap_usd) ||
      budget.cap_usd <= 0 || budget.cap_usd > MAX_USD ||
      (state.agent_record && state.agent_record.asset_id !== state.agent) ||
      (state.agent_record?.published_version && state.prompt_sha256 !== PROMPT_HASH)) return null;
  return JSON.stringify([state.organization, state.agent, state.planner_prompt, profile.fingerprint,
    budget.attempt_limit, budget.cap_usd]);
}

// Sequential runner: refresh before every command, stop on anything uncertain, never retry.
export async function runSetup({ refresh, send, onStep, expectedOrg, confirmed, cancelled, maxSteps = 25 }) {
  const submitted = new Set();
  for (let i = 0; i < maxSteps; i++) {
    if (cancelled?.()) return { stop: "Cancelled by the Owner. Completed steps remain; resume any time." };
    const state = await refresh();
    if (!state) return { stop: "Could not read current records. Refresh and reconcile before continuing." };
    if (state.organization !== expectedOrg) return { stop: "Championship organisation changed. Stopped." };
    if (cancelled?.()) return { stop: "Cancelled during refresh. No further commands sent." };
    if (!confirmed || setupIdentity(state) !== confirmed)
      return { stop: "Configuration changed or unavailable. Preview again before continuing." };
    const step = nextStep(state);
    if (step.stop || step.wait || step.done) return step;
    const key = step.data.capability || step.action;
    if (submitted.has(key)) return { stop: "Previous command still missing in state. Reconcile before resuming." };
    submitted.add(key);
    onStep?.(step);
    const r = await send({ action: step.action, reason: step.reason, data: step.data });
    if (!r || !r.studio) return { stop: `Uncertain response for ${step.label}. Refresh state to reconcile; nothing was retried.` };
    if (r.status === 401 || r.status === 403) return { stop: "Session expired or access refused. Sign in again and resume." };
    if (!r.ok) return { stop: `${step.label} refused (${r.status}). Stopped without retry.` };
    if (r.body?.status === "HOLD" && step.action === "publish") return { wait: "Waiting for independent publication approval" };
    if (r.body?.status !== "saved" || r.body.action !== step.action) return { stop: `${step.label} not completed: ${r.body?.status || "unknown"}. Stopped.` };
  }
  return { stop: "Step limit reached. Refresh state." };
}
