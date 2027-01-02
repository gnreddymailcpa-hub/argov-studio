import { useEffect, useRef, useState } from "react";
import { setupIdentity, PROMPT_HASH, POLICIES, PROFILE, MODEL, MAX_ATTEMPTS, MAX_USD, progress, policyStatus, runSetup, releaseTemplate } from "./championship82Plan.mjs";

const COLOR = { done: "#1f8a4c", waiting: "#c27c0e", conflict: "#c0392b", todo: "#8a8599", on: "#c0392b", off: "#8a8599" };
const TEXT = { done: "Completed", waiting: "Waiting for review", conflict: "Blocked", todo: "Not started", on: "Enabled", off: "Disabled" };

async function sha256(text) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(d)].map(b => b.toString(16).padStart(2, "0")).join("");
}

function Row({ label, value, id }) {
  return <div className="c82-row" data-testid={`c82-progress-${id}`}>
    <span>{label}</span><b style={{ color: COLOR[value] || COLOR.todo }}>{TEXT[value] || value}</b></div>;
}

export function SetupProgress({ state }) {
  const g = progress(state);
  const pol = g.conflicts.length ? "conflict" : g.proposed === 15 ? "done" : g.proposed ? "waiting" : "todo";
  return <section className="c82-card" data-testid="c82-setup-progress"><h2>TrialLens agent configuration</h2>
    <Row id="draft" label="Agent draft" value={g.draft} /><Row id="model" label="Managed model" value={g.model} />
    <Row id="budget" label="Budget" value={g.billing} /><Row id="publish" label="Publication" value={g.publish} />
    <div className="c82-row" data-testid="c82-progress-policies"><span>Policy proposals</span>
      <b style={{ color: COLOR[pol] }}>{g.proposed} of 15</b></div>
    <Row id="review" label="Independent review" value={g.review === "todo" && g.proposed ? "waiting" : g.review} />
    <Row id="release" label="Release approval" value={g.release} /><Row id="live" label="Live execution" value={g.live} />
  </section>;
}

export function OwnerSetup({ state, refresh, send, busy, setBusy, onPrepareRelease }) {
  const [open, setOpen] = useState(false);
  const [agree, setAgree] = useState(false);
  const [hash, setHash] = useState("");
  const [log, setLog] = useState([]);
  const stop = useRef(false);
  const identity = setupIdentity(state);
  useEffect(() => {
    let current = true;
    setHash(""); setAgree(false);
    if (state.planner_prompt) sha256(state.planner_prompt).then(value => {
      if (current) setHash(value);
    }).catch(() => { if (current) setHash("unavailable"); });
    return () => { current = false; };
  }, [identity, state.planner_prompt]);
  const valid = identity && hash === PROMPT_HASH;
  const prof = (state.profiles || []).find(p => p.id === PROFILE) || {};
  const budget = state.configured_budget || {};
  const run = async () => {
    if (!valid || !agree || busy) return;
    stop.current = false; setBusy(true); setLog([]);
    try {
    const res = await runSetup({ refresh, send, confirmed: identity, expectedOrg: state.organization, cancelled: () => stop.current,
      onStep: s => setLog(l => [...l, `Submitting: ${s.label}`]) });
    setLog(l => [...l, res.done ? "All Owner setup steps are complete. Independent review is next." : res.wait || res.stop]);
    } catch {
      setLog(l => [...l, "Setup interrupted. Refresh and reconcile before resuming."]);
    } finally { setBusy(false); setOpen(false); setAgree(false); }
  };
  return <section className="c82-card" data-testid="c82-owner-setup"><h2>Configure TrialLens Agent</h2>
    <p>Runs your existing Owner commands one at a time, as you. Reviewer decisions are never made here.</p>
    <button data-testid="c82-setup-preview" disabled={busy} onClick={() => setOpen(true)}>Preview configuration</button>
    {open && <div data-testid="c82-setup-summary">
      <dl className="c82-dl">
        <dt>Agent</dt><dd data-testid="c82-summary-agent">TrialLens (fixed approved draft)</dd>
        <dt>Purpose</dt><dd>Plan bounded descriptive clinical-study investigations from the supplied task identifiers only.</dd>
        <dt>Prompt SHA-256</dt><dd data-testid="c82-summary-hash"><code>{hash || "computing…"}</code></dd>
        <dt>Model</dt><dd data-testid="c82-summary-model">{PROFILE} · {prof.provider || "openai"} {prof.model || MODEL} · managed billing · server-side key reference EMERGENT_LLM_KEY</dd>
        <dt>Limits</dt><dd data-testid="c82-summary-budget">Configured: {budget.attempt_limit ?? "?"} attempts, USD {budget.cap_usd?.toFixed(2) ?? "?"} (required exactly {MAX_ATTEMPTS} and ≤ USD {MAX_USD.toFixed(2)})</dd>
      </dl>
      <table className="c82-table" data-testid="c82-summary-policies"><thead><tr><th>#</th><th>Capability</th><th>Effect</th><th>Purpose</th></tr></thead>
        <tbody>{POLICIES.map((p, i) => <tr key={p.capability}><td>{i + 1}</td><td><code>{p.capability}</code></td>
          <td>{p.effect}</td><td>{p.purpose}</td></tr>)}</tbody></table>
      <ul><li>Each policy stays disabled until the independent Reviewer approves it; you cannot approve your own proposals.</li>
        <li>Publication may pause for independent approval; a HOLD is never bypassed.</li>
        <li>No automatic clinical report approval. No production deployment. Live execution stays off.</li></ul>
      {!valid && <p role="alert">Check the approved prompt, model profile, agent and budget before proceeding.</p>}
      <label className="c82-check"><input type="checkbox" data-testid="c82-setup-agree" checked={agree} onChange={e => setAgree(e.target.checked)} />
        I confirm the model profile, the budget approval and the agent publication request above.</label>
      <button data-testid="c82-setup-confirm" disabled={!valid || !agree || busy} onClick={run}>Confirm and configure</button>
      <button data-testid="c82-setup-cancel" className="c82-secondary" onClick={() => { stop.current = true; setOpen(false); setAgree(false); }}>Cancel</button>
    </div>}
    {busy && <button data-testid="c82-setup-stop" className="c82-secondary" onClick={() => { stop.current = true; }}>Stop after current step</button>}
    {log.length > 0 && <ol data-testid="c82-setup-log">{log.map((l, i) => <li key={i}>{l}</li>)}</ol>}
    <button data-testid="c82-release-prepare" className="c82-secondary" disabled={busy || !state.evaluation?.evidence || !!state.release?.control?.pending || !!state.release?.control?.active || progress(state).review !== "done" || progress(state).publish !== "done"}
      onClick={() => onPrepareRelease({ ...releaseTemplate(state), ...state.evaluation.evidence })}>Prepare release proposal</button>
  </section>;
}

function PackageDecision({ state, digest, busy, decide }) {
  const [reason, setReason] = useState("");
  const [choice, choose] = useState("");
  const sending = useRef(false);
  const ready = !busy && choice && reason.trim().length >= 3;
  const submit = async () => {
    if (!ready || sending.current) return;
    sending.current = true;
    try {
      await decide({ action: "policy_package", reason: reason.trim(),
        data: { digest, decision: choice, confirmed: true } });
    } finally {
      sending.current = false;
      choose(""); setReason("");
    }
  };
  const budget = state.billing.value;
  return <div data-testid="package-review" style={{background:"#f5f3ff",borderRadius:16,padding:18,marginBlock:16}}>
    <strong>TrialLens v{state.agent_record.published_version} · 15 pending policies</strong>
    <p>14 MONITOR · 1 DENY · Editor scope · {state.model_rule.id} · {budget.attempt_limit} attempts · USD {budget.cap_usd}</p>
    <details><summary>Review package reference</summary><code style={{overflowWrap:"anywhere"}}>{digest}</code></details>
    <p>Review all rows above. Approval enables monitoring and enforces the denial of protected actions.
      Rejection leaves all 15 disabled. Model release and report approval stay separate.</p>
    <label>Independent review justification
      <textarea data-testid="package-reason" disabled={busy} rows={2} maxLength={240}
        value={reason} onChange={e => setReason(e.target.value)} /></label>
    <label>Package decision
      <select data-testid="package-choice" disabled={busy} value={choice} onChange={e => choose(e.target.value)}>
        <option value="">Choose a decision</option><option value="approve">Approve all 15</option>
        <option value="reject">Reject all 15</option>
      </select></label>
    <button data-testid="package-confirm" disabled={!ready} onClick={submit}>
      {choice ? `Confirm ${choice === "approve" ? "approval" : "rejection"} of all 15 policies` : "Confirm package decision"}
    </button>
    <button className="c82-secondary" disabled={busy} onClick={() => {choose(""); setReason("");}}>Cancel</button>
  </div>;
}

export function ReviewerPanel({ state, decide, busy }) {
  const [reason, setReason] = useState("");
  const rows = POLICIES.map(p => ({ spec: p, row: (state.policies || []).find(x => x.conditions?.capability === p.capability), status: policyStatus(state, p) }));
  const act = (action, data, what) => {
    if (reason.trim().length < 3) return window.alert("Enter your review reason first.");
    if (window.confirm(`${data.decision === "reject" || data.action === "reject" ? "Reject" : "Approve"} ${what} as your signed-in identity?`))
      { setReason(""); decide({ action, reason, data }); }
  };
  const rel = state.release || {};
  const digest = state.policy_package?.digest;
  const eligible = digest && state.role === "REVIEWER" && state.joined && state.live === false &&
    state.policies.length === 15 && rows.every(r => r.status === "pending");
  const receipt = rows[0].row?.stage83_package;
  const recorded = receipt && rows.every(r => r.row?.stage83_package === receipt && r.status === rows[0].status);
  return <section className="c82-card" data-testid="c82-reviewer-panel"><h2>Independent review</h2>
    {recorded && <p role="status" data-testid="package-receipt" style={{overflowWrap:"anywhere"}}>
      15 policies {rows[0].status} · {rows[0].row.stage82_reviewed_at} · Package {receipt}
    </p>}
    <style>{`
      .c82-review-table{table-layout:fixed}
      .c82-review-table td,.c82-review-table th{overflow-wrap:anywhere}
      .c82-review-table td:first-child,.c82-review-table th:first-child{width:25%}
      .c82-review-table th:nth-child(2){width:23%}
      .c82-review-table th:nth-child(5){width:6%}
      .c82-review-table button{padding:6px;margin:2px;font-size:12px}
      .c82-review-table summary{cursor:pointer;color:#5630c5}
      @media(max-width:900px){
        .c82-review-table thead{display:none}
        .c82-review-table tr{display:grid;grid-template-columns:1fr 1fr;padding:8px;border-bottom:1px solid #ddd}
        .c82-review-table td,.c82-review-table td:first-child{border:0;width:auto;min-width:0}
        .c82-review-table td:first-child,.c82-review-table td:nth-child(2),.c82-review-table td:last-child{grid-column:1/-1}
        .c82-review-table td:nth-child(5):before{content:"Version "}
      }
    `}</style>
    <label>Reason for an individual decision<input data-testid="c82-review-reason" value={reason} maxLength={240} onChange={e => setReason(e.target.value)} /></label>
    {(state.approvals || []).map(a => <div key={a.approval_id} className="c82-row" data-testid={`c82-approval-${a.approval_id}`}>
      <span>Pending publication approval</span><span>
        <button disabled={busy} onClick={() => act("approval_review", { approval_id: a.approval_id, decision: "approve" }, "publication")}>Approve</button>
        <button disabled={busy} className="c82-secondary" onClick={() => act("approval_review", { approval_id: a.approval_id, decision: "reject" }, "publication")}>Reject</button></span></div>)}
    <table className="c82-table c82-review-table" data-testid="c82-review-policies"><thead><tr><th>Capability</th><th>Purpose</th><th>Effect</th><th>Requested by</th><th>Ver.</th><th>Status</th><th>Decision</th></tr></thead>
      <tbody>{rows.map(({ spec, row, status }) => <tr key={spec.capability} data-testid={`c82-review-row-${spec.capability}`}>
        <td><code>{spec.capability}</code></td><td>{spec.purpose}{row && <details><summary>Proposal</summary><small style={{overflowWrap:"anywhere"}}>{row.stage82_reason} · {row.policy_id}</small></details>}</td><td>{row?.effect || spec.effect}</td>
        <td>{row?.created_by || "—"}</td><td>{row?.version ?? "—"}</td><td>{status}</td>
        <td>{status === "pending" && <>
          <button disabled={busy} data-testid={`c82-approve-${spec.capability}`} onClick={() => act("policy_review", { policy_id: row.policy_id, decision: "approve" }, spec.capability)}>Approve</button>
          <button disabled={busy} className="c82-secondary" data-testid={`c82-reject-${spec.capability}`} onClick={() => act("policy_review", { policy_id: row.policy_id, decision: "reject" }, spec.capability)}>Reject</button></>}</td>
      </tr>)}</tbody></table>
    {eligible ? <PackageDecision key={digest} state={state} digest={digest} busy={busy} decide={decide} />
      : !recorded && <p role="status">{state.policy_package?.unavailable || "Package review unavailable. Refresh state."}</p>}
    {rel.control?.pending && rel.independent && <div className="c82-row" data-testid="c82-release-decision"><span>Pending model release</span><span>
      <button disabled={busy} onClick={() => act("release", { action: "approve", revision: rel.control.revision, routeRevision: rel.routeRevision }, "the model release")}>Approve release</button>
      <button disabled={busy} className="c82-secondary" onClick={() => act("release", { action: "reject", revision: rel.control.revision, routeRevision: rel.routeRevision }, "the model release")}>Reject release</button></span></div>}
  </section>;
}
