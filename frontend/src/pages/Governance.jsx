import { useCallback, useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "@clerk/react";
import { api } from "@/App";

const STATUS = { pending: "Pending", approved: "Approved", rejected: "Rejected", expired: "Expired", used: "Approved · used" };
const when = (t) => (t ? new Date(t).toLocaleString() : "—");

function Inventory({ scope, getToken }) {
  const [q, setQ] = useState("");
  const [rows, setRows] = useState([]);
  const [role, setRole] = useState("");
  const [error, setError] = useState("");
  const [reason, setReason] = useState({});
  const [history, setHistory] = useState({});
  const load = useCallback(() => api(`/governance/agents${scope}${scope ? "&" : "?"}q=${encodeURIComponent(q)}`, getToken)
    .then((r) => { setRows(r.agents); setRole(r.role); setError(""); }).catch((e) => setError(e.message)), [scope, q, getToken]);
  useEffect(() => { load(); }, [load]);
  const act = async (id, suspended) => {
    try { await api(`/governance/agents/${id}${scope}`, getToken, { method: "PATCH", body: JSON.stringify({ suspended, reason: reason[id] || "" }) }); load(); }
    catch (e) { setError(e.message); }
  };
  const showHistory = async (id) => {
    try { const r = await api(`/governance/agents/${id}/history${scope}`, getToken); setHistory({ ...history, [id]: r.events }); } catch (e) { setError(e.message); }
  };
  return (
    <section data-testid="governance-inventory">
      <h2>Agent inventory</h2>
      <input placeholder="Search by name or agent ID" value={q} onChange={(e) => setQ(e.target.value)} data-testid="inventory-search-input" />
      {error && <p className="error" role="alert" data-testid="inventory-error">{error}</p>}
      {!rows.length && !error && <p data-testid="inventory-empty">No agents yet. Save an agent in Studio and it appears here.</p>}
      {rows.map((a) => (
        <div className="gov-row" key={a.asset_id} data-testid={`inventory-row-${a.asset_id}`}>
          <div className="gov-main">
            <b>{a.name || "Untitled agent"}</b>
            <span className={`badge ${a.operational_status}`} data-testid={`agent-status-${a.asset_id}`}>{a.lifecycle_status === "retired" ? "Retired" : a.operational_status === "suspended" ? "Suspended" : "Active"}</span>
            <small>ID {a.asset_id} · v{a.version} · {a.lifecycle_status} · risk {a.risk_class} · owner {a.business_owner} · {a.organization}</small>
            {a.suspension && <small data-testid={`agent-suspension-${a.asset_id}`}>Suspended by {a.suspension.by} · {when(a.suspension.at)} · {a.suspension.reason}</small>}
          </div>
          {role === "Owner" && a.lifecycle_status !== "retired" && (
            <div className="gov-actions">
              {a.operational_status === "active" ? <>
                <input placeholder="Reason for suspending" value={reason[a.asset_id] || ""} onChange={(e) => setReason({ ...reason, [a.asset_id]: e.target.value })} data-testid={`suspend-reason-${a.asset_id}`} />
                <button onClick={() => act(a.asset_id, true)} data-testid={`suspend-agent-${a.asset_id}`}>Suspend</button>
              </> : <button className="primary" onClick={() => act(a.asset_id, false)} data-testid={`resume-agent-${a.asset_id}`}>Resume</button>}
              <button onClick={() => showHistory(a.asset_id)} data-testid={`history-agent-${a.asset_id}`}>Audit history</button>
            </div>
          )}
          {history[a.asset_id] && <ul className="gov-history">{history[a.asset_id].map((e) => <li key={e.event_id}>{when(e.time)} · {e.action.replaceAll("_", " ")} · {e.actor} {e.detail && `· ${e.detail}`}</li>)}</ul>}
        </div>
      ))}
    </section>
  );
}

function Approvals({ scope, getToken, path = "/governance/approvals" }) {
  const [rows, setRows] = useState([]);
  const [filter, setFilter] = useState("all");
  const [reason, setReason] = useState({});
  const [error, setError] = useState("");
  const load = useCallback(() => api(`${path}${scope}`, getToken).then((r) => { setRows(r.approvals); setError(""); }).catch((e) => setError(e.message)), [path, scope, getToken]);
  useEffect(() => { load(); }, [load]);
  const decide = async (r, decision) => {
    const s = r.org ? `?org=${r.org}` : scope;
    try { await api(`/governance/approvals/${r.approval_id}${s}`, getToken, { method: "POST", body: JSON.stringify({ decision, reason: reason[r.approval_id] || "" }) }); load(); }
    catch (e) { setError(e.message); }
  };
  const shown = rows.filter((r) => filter === "all" || r.status === filter || (filter === "approved" && r.status === "used"));
  return (
    <section data-testid="governance-approvals">
      <h2>{path.includes("fallback") ? "Staging fallback approvals" : "Approvals"}</h2>
      <div className="gov-tabs">{["all", "pending", "approved", "rejected", "expired"].map((f) => <button key={f} className={filter === f ? "primary" : ""} onClick={() => setFilter(f)} data-testid={`approvals-filter-${f}`}>{f[0].toUpperCase() + f.slice(1)}</button>)}</div>
      {error && <p className="error" role="alert" data-testid="approvals-error">{error}</p>}
      {!shown.length && !error && <p data-testid="approvals-empty">Nothing here.</p>}
      {shown.map((r) => (
        <div className="gov-row" key={r.approval_id} data-testid={`approval-row-${r.approval_id}`}>
          <div className="gov-main">
            <b>{r.agent_name} · v{r.agent_version}</b><span className={`badge ${r.status}`} data-testid={`approval-status-${r.approval_id}`}>{STATUS[r.status]}</span>
            <small>Action: {r.action}{r.tool ? ` (${r.tool})` : ""} · risk {r.risk_class || "—"} · requested by {r.requested_email} · {when(r.created_at)} · expires {when(r.expires_at)}</small>
            <small>Why: {(r.reasons || []).join(" · ")}</small>
            {r.decided_by && <small>{STATUS[r.status]} by {r.decided_by} · {when(r.decided_at)}{r.decision_reason ? ` · ${r.decision_reason}` : ""}</small>}
          </div>
          {r.can_decide && (
            <div className="gov-actions">
              <input placeholder="Reason (required to reject)" value={reason[r.approval_id] || ""} onChange={(e) => setReason({ ...reason, [r.approval_id]: e.target.value })} data-testid={`approval-reason-${r.approval_id}`} />
              <button className="primary" onClick={() => decide(r, "approve")} data-testid={`approve-${r.approval_id}`}>Approve</button>
              <button onClick={() => decide(r, "reject")} data-testid={`reject-${r.approval_id}`}>Reject</button>
            </div>
          )}
          {r.status === "pending" && !r.can_decide && <small data-testid={`approval-waiting-${r.approval_id}`}>Waiting for {r.approver_hint || "an independent approver"}. You cannot approve your own request.</small>}
        </div>
      ))}
    </section>
  );
}

export default function Governance() {
  const { isLoaded, isSignedIn, getToken } = useAuth();
  const [orgs, setOrgs] = useState([]);
  const [scope, setScope] = useState("");
  const [me, setMe] = useState(null);
  useEffect(() => {
    if (!isSignedIn) return;
    api("/organizations", getToken).then((r) => setOrgs(r.organizations)).catch(() => {});
    api("/me", getToken).then(setMe).catch(() => {});
  }, [isSignedIn, getToken]);
  if (isLoaded && !isSignedIn) return <Navigate to="/sign-in" replace />;
  return (
    <div className="admin-sec gov" data-testid="governance-page">
      <h1>Governance</h1>
      <p>Govern pillar · agent inventory, suspension and approvals. Enforcement happens on the server for every run.</p>
      <label htmlFor="gov-scope">Workspace</label>
      <select id="gov-scope" value={scope} onChange={(e) => setScope(e.target.value)} data-testid="governance-workspace-select">
        <option value="">Personal workspace</option>
        {orgs.map((o) => <option key={o.id} value={`?org=${o.id}`}>{o.name}</option>)}
      </select>
      <Inventory scope={scope} getToken={getToken} />
      <Approvals scope={scope} getToken={getToken} />
      {me?.elevated && <Approvals scope="" getToken={getToken} path="/governance/fallback-approvals" />}
      <a className="button" href="/" data-testid="governance-back-to-studio">Back to Studio</a>
    </div>
  );
}
