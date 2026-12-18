import Reviews from "./Reviews";
import { useCallback, useEffect, useRef, useState } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "@/components/auth/Identity";
import { api } from "@/App";

const STATUS = { pending: "Pending", approved: "Approved", rejected: "Rejected", expired: "Expired", used: "Approved · used", invalidated: "Invalidated" };
const when = (t) => (t ? new Date(t).toLocaleString() : "—");

const RISKS = ["minimal", "limited", "high", "prohibited"];

// Latest-request-wins loader: a slower earlier response (other workspace or search) can never overwrite newer results.
function useLatest(fetcher, deps, onData, onError) {
  const seq = useRef(0);
  const load = useCallback(() => {
    const n = ++seq.current;
    return fetcher().then((r) => { if (n === seq.current) onData(r); }).catch((e) => { if (n === seq.current) onError(e); });
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps
  return load;
}

function DataRules({ scope, getToken }) {
  const [current, setCurrent] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const path = "/governance/policies";
  const load = useLatest(() => api(path+scope, getToken), [scope, getToken], setCurrent, e => setError(e.message));
  useEffect(() => { load(); }, [load]);
  async function change(rule, spec) {
    setBusy(true);
    setError("");
    try {
      const body = rule ? {enabled: !rule.enabled} : {name: spec.purpose + " blocked", effect: "DENY", conditions: {capability: spec.action}};
      await api(path+(rule ? "/"+rule.policy_id : "")+scope, getToken, {method: rule ? "PATCH" : "POST", body: JSON.stringify(body)});
      await load();
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }
  return <details className="gov-row">
    <summary>Dataset and report permissions</summary>
    <p>Owners and Editors may preview and calculate. Editors need independent Owner approval for every export. Blocking previews also blocks new imports. Blocking calculations stops new results. Block exports separately to restrict downloads of prior results.</p>
    <p>Removing a block leaves all other rules in force. Previously downloaded files remain outside Studio.</p>
    {error && <p role="alert">{error}</p>}
    {(current?.capabilities || []).map(spec => {
      const rule = current.policies.find(p => p.effect === "DENY" && p.conditions.capability === spec.action && Object.keys(p.conditions).length === 1);
      return <div className="gov-row" key={spec.action}>
        <span>{spec.purpose}</span>
        {!!spec.roles.length && <button disabled={busy} onClick={() => change(rule, spec)}>
          {rule?.enabled ? "Remove block" : "Block for workspace"}
        </button>}
      </div>;
    })}
  </details>;
}

function Inventory({ scope, getToken }) {
  const [q, setQ] = useState("");
  const [risk, setRisk] = useState("");
  const [lifecycle, setLifecycle] = useState("");
  const [rows, setRows] = useState(null);
  const [role, setRole] = useState("");
  const [error, setError] = useState("");
  const [reason, setReason] = useState({});
  const [history, setHistory] = useState({});
  const [busy, setBusy] = useState("");
  useEffect(() => { setRows(null); setHistory({}); }, [scope]);
  const qs = `${scope}${scope ? "&" : "?"}q=${encodeURIComponent(q)}&risk=${risk}&lifecycle=${lifecycle}`;
  const load = useLatest(() => api(`/governance/agents${qs}`, getToken), [qs, getToken],
    (r) => { setRows(r.agents); setRole(r.role); setError(""); }, (e) => { setRows([]); setError(e.message); });
  useEffect(() => { load(); }, [load]);
  const patch = async (id, body) => {
    setBusy(id);
    try { await api(`/governance/agents/${id}${scope}`, getToken, { method: "PATCH", body: JSON.stringify(body) }); await load(); }
    catch (e) { setError(e.message); } finally { setBusy(""); }
  };
  const showHistory = async (id) => {
    try { const r = await api(`/governance/agents/${id}/history${scope}`, getToken); setHistory((h) => ({ ...h, [id]: r.events })); } catch (e) { setError(e.message); }
  };
  return (
    <section data-testid="governance-inventory">
      <h2>Agent inventory</h2>
      <div className="gov-filters">
        <input placeholder="Search by name, owner or agent ID" value={q} onChange={(e) => setQ(e.target.value)} data-testid="inventory-search-input" />
        <select value={risk} onChange={(e) => setRisk(e.target.value)} aria-label="Risk filter" data-testid="inventory-risk-filter">
          <option value="">All risk levels</option>{RISKS.map((r) => <option key={r} value={r}>Risk: {r}</option>)}
        </select>
        <select value={lifecycle} onChange={(e) => setLifecycle(e.target.value)} aria-label="Lifecycle filter" data-testid="inventory-lifecycle-filter">
          <option value="">All lifecycle states</option><option value="draft">Draft</option><option value="published">Published</option><option value="retired">Retired</option>
        </select>
      </div>
      {error && <p className="error" role="alert" data-testid="inventory-error">{error}</p>}
      {role === "Owner" && <DataRules scope={scope} getToken={getToken} />}
      {rows === null && !error && <p data-testid="inventory-loading">Loading…</p>}
      {rows && !rows.length && !error && <p data-testid="inventory-empty">No matching agents. Save an agent in Studio and it appears here.</p>}
      {(rows || []).map((a) => (
        <div className="gov-row" key={a.asset_id} data-testid={`inventory-row-${a.asset_id}`}>
          <div className="gov-main">
            <b>{a.name || "Untitled agent"}</b>
            <span className={`badge ${a.operational_status}`} data-testid={`agent-status-${a.asset_id}`}>{a.status}</span>
            <small>ID {a.asset_id} · v{a.version}{a.published_version ? ` (published v${a.published_version})` : ""} · risk {a.risk_class} · owner {a.business_owner} · {a.organization}</small>
            {a.status === "Unpublished changes" && <small>Changes are saved as a draft. Publish to make them available to users.</small>}
            {a.status === "Republish required" && <small>Risk level changed. Publish again in Studio (approval may be required).</small>}
            {a.suspension && <small data-testid={`agent-suspension-${a.asset_id}`}>Suspended by {a.suspension.by} · {when(a.suspension.at)} · {a.suspension.reason}</small>}
          </div>
          {role === "Owner" && a.lifecycle_status !== "retired" && (
            <div className="gov-actions">
              <select value={a.risk_class} disabled={busy === a.asset_id} onChange={(e) => patch(a.asset_id, { risk_class: e.target.value })} aria-label="Risk level" data-testid={`risk-select-${a.asset_id}`}>
                {RISKS.map((r) => <option key={r} value={r}>Risk: {r}</option>)}
              </select>
              {a.operational_status === "active" ? <>
                <input placeholder="Reason for suspending" value={reason[a.asset_id] || ""} onChange={(e) => setReason({ ...reason, [a.asset_id]: e.target.value })} data-testid={`suspend-reason-${a.asset_id}`} />
                <button disabled={busy === a.asset_id} onClick={() => patch(a.asset_id, { suspended: true, reason: reason[a.asset_id] || "" })} data-testid={`suspend-agent-${a.asset_id}`}>Suspend</button>
              </> : <button className="primary" disabled={busy === a.asset_id} onClick={() => patch(a.asset_id, { suspended: false })} data-testid={`resume-agent-${a.asset_id}`}>Resume</button>}
              <button onClick={() => showHistory(a.asset_id)} data-testid={`history-agent-${a.asset_id}`}>Audit history</button>
            </div>
          )}
          {history[a.asset_id] && (history[a.asset_id].length
            ? <ul className="gov-history">{history[a.asset_id].map((e) => <li key={e.event_id}>{when(e.time)} · {e.action.replaceAll("_", " ")} · {e.actor} {e.detail && `· ${e.detail}`}</li>)}</ul>
            : <p data-testid={`history-empty-${a.asset_id}`}>No audit events for this agent yet.</p>)}
        </div>
      ))}
    </section>
  );
}

function Approvals({ scope, getToken, path = "/governance/approvals" }) {
  const [rows, setRows] = useState(null);
  const [role, setRole] = useState("");
  const [filter, setFilter] = useState("all");
  const [reason, setReason] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  useEffect(() => { setRows(null); }, [scope]);
  const load = useLatest(() => api(`${path}${scope}`, getToken), [path, scope, getToken],
    (r) => { setRole(r.role); setRows(r.approvals.map(row => ({
      ...row, can_decide: row.status === "pending" && row.can_decide === true &&
        (path === "/governance/fallback-approvals" || r.role === "Owner" || r.role === "FallbackApprover")
    }))); setError(""); }, (e) => { setRole(""); setRows([]); setError(e.message); });
  useEffect(() => { load(); }, [load]);
  const decide = async (r, decision) => {
    const s = r.org ? `?org=${r.org}` : scope;
    setBusy(r.approval_id);
    try { await api(`/governance/approvals/${r.approval_id}${s}`, getToken, { method: "POST", body: JSON.stringify({ decision, reason: reason[r.approval_id] || "" }) }); await load(); }
    catch (e) { setError(e.message); } finally { setBusy(""); }
  };
  const shown = (rows || []).filter((r) => filter === "all" || r.status === filter || (filter === "approved" && r.status === "used"));
  return (
    <section data-testid="governance-approvals">
      <h2>{path.includes("fallback") ? "Staging fallback approvals" : "Approvals"}</h2>
      {scope && ["Owner","Editor"].includes(role) &&
        <a className="button" href={`/${scope}#p22`}>Review inbox</a>}
      <div className="gov-tabs">{["all", "pending", "approved", "rejected", "expired"].map((f) => <button key={f} className={filter === f ? "primary" : ""} onClick={() => setFilter(f)} data-testid={`approvals-filter-${f}`}>{f[0].toUpperCase() + f.slice(1)}</button>)}</div>
      {error && <p className="error" role="alert" data-testid="approvals-error">{error}</p>}
      {rows === null && !error && <p data-testid="approvals-loading">Loading…</p>}
      {rows && !shown.length && !error && <p data-testid="approvals-empty">{filter === "all" ? "No approval requests in this workspace." : `No ${filter} requests.`}</p>}
      {shown.map((r) => (
        <div className="gov-row" key={r.approval_id} data-testid={`approval-row-${r.approval_id}`}>
          <div className="gov-main">
            <b>{r.agent_name} · v{r.agent_version}</b><span className={`badge ${r.status}`} data-testid={`approval-status-${r.approval_id}`}>{STATUS[r.status]}</span>
            <small>Action: {r.action}{r.tool ? ` (${r.tool})` : ""} · risk {r.risk_class || "—"} · requested by {r.requested_email} · {when(r.created_at)} · expires {when(r.expires_at)}</small>
            <small>Why: {(r.reasons || []).join(" · ")}</small>
            {r.decided_by && <small>{r.status === "rejected" ? "Rejected" : "Approved"} by {r.decided_by} · {when(r.decided_at)}{r.decision_reason ? ` · ${r.decision_reason}` : ""}</small>}
            {r.status === "used" && <small>{r.used_by ? `Used by ${r.used_by}` : "Used"} · {when(r.used_at)}</small>}
          </div>
          {r.can_decide && (
            <div className="gov-actions">
              <input placeholder="Reason (required to reject)" value={reason[r.approval_id] || ""} onChange={(e) => setReason({ ...reason, [r.approval_id]: e.target.value })} data-testid={`approval-reason-${r.approval_id}`} />
              <button className="primary" disabled={busy === r.approval_id} onClick={() => decide(r, "approve")} data-testid={`approve-${r.approval_id}`}>Approve</button>
              <button disabled={busy === r.approval_id} onClick={() => decide(r, "reject")} data-testid={`reject-${r.approval_id}`}>Reject</button>
            </div>
          )}
          {r.status === "pending" && !r.can_decide && <small data-testid={`approval-waiting-${r.approval_id}`}>Waiting for {r.approver_hint || "an independent approver"}. Only an eligible independent approver can decide.</small>}
          {r.status === "approved" && <small>{r.capability ? "Approved. Retry the same action once with the original settings." : "Approved. The requester can now run or publish it once."}</small>}
        </div>
      ))}
    </section>
  );
}

export default function Governance({reviewsOnly = false}) {
  const { isLoaded, isSignedIn, getToken } = useAuth();
  const [orgs, setOrgs] = useState([]);
  const [scope, setScope] = useState(() => {
    const id = new URLSearchParams(window.location.search).get("org");
    return id ? "?org=" + encodeURIComponent(id) : "";
  });
  const [me, setMe] = useState(null);
  useEffect(() => {
    if (!isSignedIn) return;
    api("/organizations", getToken).then((r) => setOrgs(r.organizations)).catch(() => {});
    api("/me", getToken).then(setMe).catch(() => {});
  }, [isSignedIn, getToken]);
  if (isLoaded && !isSignedIn) return <Navigate to="/sign-in" replace />;
  return (
    <div className="admin-sec gov" data-testid="governance-page">
      <h1>{reviewsOnly ? "Reviews" : "Governance"}</h1>
      {reviewsOnly ? <p>Review requests in the selected workspace. Approval rules depend on the action.</p> :
        <a className="button" href={`/operations${scope}`}>Operations dashboard</a>}
      {!reviewsOnly && <p>Manage agents, review policies and check approval requests.</p>}
      <label htmlFor="gov-scope">Workspace</label>
      <select id="gov-scope" value={scope} onChange={(e) => { setScope(e.target.value); window.history.replaceState(window.history.state, "", window.location.pathname+e.target.value); }} data-testid="governance-workspace-select">
        <option value="">Personal workspace</option>
        {orgs.map((o) => <option key={o.id} value={`?org=${o.id}`}>{o.name}</option>)}
      </select>
      {reviewsOnly && <Approvals key={"approvals"+scope} scope={scope} getToken={getToken} />}
      <Reviews key={scope} scope={scope} getToken={getToken} api={api} />
      {!reviewsOnly && <Inventory key={"inventory"+scope} scope={scope} getToken={getToken} />}
      {reviewsOnly && <a href={`/governance${scope}`}>Full governance inventory</a>}
      {!reviewsOnly && <Approvals key={"approvals"+scope} scope={scope} getToken={getToken} />}
      {me?.elevated && <Approvals scope="" getToken={getToken} path="/governance/fallback-approvals" />}
      <a className="button" href={"/"+scope} data-testid="governance-back-to-studio">Back to Studio</a>
    </div>
  );
}
