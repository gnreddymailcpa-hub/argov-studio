import { useCallback, useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "@/components/auth/Identity";
import { API } from "@/App";
import { OwnerSetup, ReviewerPanel, SetupProgress } from "./Championship82Setup";

const EXAMPLES = {
  join: {}, draft: {}, model: { profile: "triallens82-gpt54mini" }, publish: {}, billing: {},
  policy_propose: { capability: "", effect: "MONITOR" }, policy_review: { policy_id: "", decision: "approve" },
  approval_review: { approval_id: "", decision: "approve" },
  release: { action: "propose", revision: 0, routeRevision: 0, profile: "", pins: [], category: "generative",
    intendedUse: "", evaluator: "", cohort: "", baseline: { score: null }, threshold: null },
};
const LABELS = {
  join: "Join championship", draft: "Save fixed TrialLens draft", model: "Approve and configure model profile",
  billing: "Approve configured budget", publish: "Publish through governance", policy_propose: "Propose capability policy",
  policy_review: "Review capability policy", approval_review: "Review pending publication approval",
  release: "Model release proposal or independent decision",
};

// Fresh Clerk token per request (getToken refreshes it); same-origin JSON keeps the server CSRF check.
async function call(getToken, path, options = {}) {
  const token = await getToken({ skipCache: true });
  if (!token) throw new Error("Please sign in again.");
  const r = await fetch(`${API}/championship82${path}`, {
    ...options, credentials: "include", cache: "no-store",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
  });
  const studio = (r.headers.get("content-type") || "").includes("application/json");
  const body = await r.json().catch(() => ({}));
  return { ok: r.ok, status: r.status, body, studio };
}

const message = (r) => !r.studio
  ? `Unconfirmed Studio response (HTTP ${r.status}). Refresh state and reconcile before retrying.`
  : r.body.error || (typeof r.body.detail === "string" ? r.body.detail : r.body.detail?.[0]?.msg) || `Refused (${r.status})`;

function ActionForm({ busy, onSubmit, preset }) {
  const [action, setAction] = useState("join");
  const [reason, setReason] = useState("");
  const [payload, setPayload] = useState("{}");
  useEffect(() => { if (preset) { setAction("release"); setPayload(JSON.stringify(preset, null, 2)); } }, [preset]);
  const pick = (a) => { setAction(a); setPayload(JSON.stringify(EXAMPLES[a], null, 2)); };
  const submit = () => {
    let data;
    try { data = JSON.parse(payload); } catch { return onSubmit(null, "Parameters must be valid JSON."); }
    if (!window.confirm("Submit this real governance action as your signed-in identity?")) return;
    onSubmit({ action, reason, data });
  };
  return <section className="c82-card">
    <p>Each person signs in as themselves. The Owner creates the workspace and proposes policies; the independent Reviewer reviews; the service Editor only joins. Never enter passwords, credentials or workbook data.</p>
    <label>Action<select data-testid="c82-action" value={action} onChange={e => pick(e.target.value)}>
      {Object.keys(LABELS).map(k => <option key={k} value={k}>{LABELS[k]}</option>)}
    </select></label>
    <label>Actual review reason<input data-testid="c82-reason" value={reason} maxLength={240} autoComplete="off" onChange={e => setReason(e.target.value)} /></label>
    <label>Action parameters<textarea data-testid="c82-payload" rows={9} value={payload} onChange={e => setPayload(e.target.value)} /></label>
    <button data-testid="c82-submit" disabled={busy || reason.trim().length < 3} onClick={submit}>Submit action</button>
  </section>;
}

export default function Championship82() {
  const { isLoaded, isSignedIn, getToken } = useAuth();
  const [state, setState] = useState(null);
  const [status, setStatus] = useState("Loading…");
  const [busy, setBusy] = useState(false);
  const refresh = useCallback(async () => {
    try {
      const r = await call(getToken, "/state");
      const good = r.ok && r.studio;
      if (good) setState(r.body);
      setStatus(good ? "Connected to championship setup. Live execution off." : message(r));
      return good ? r.body : null;
    } catch (e) { setStatus(e.message || "Connection unavailable"); return null; }
  }, [getToken]);
  useEffect(() => { if (isSignedIn) refresh(); }, [isSignedIn, refresh]);
  const submit = async (body, error) => {
    if (!body) return setStatus(error);
    setBusy(true);
    try {
      const r = await call(getToken, "/command", { method: "POST", body: JSON.stringify(body) });
      if (body.action === "policy_package") {
        const confirmed = r.ok && r.studio && r.body?.status === "saved" && r.body.count === 15 &&
          r.body.package_id === body.data.digest && r.body.decision === body.data.decision;
        const fresh = await refresh();
        if (!fresh) setState(null);
        const outcome = confirmed
          ? `15 policy decisions recorded · ${r.body.decision} · ${r.body.package_id}`
          : "Decision unconfirmed. Check the refreshed records before taking further action.";
        setStatus(fresh ? outcome : outcome + " Refresh state to reconcile.");
        return;
      }
      if (!r.ok || !r.studio) return setStatus(message(r));
      const outcome = r.body.status === "saved" ? `Saved: ${body.action}` : `Not completed: ${r.body.status} ${JSON.stringify(r.body.decision || {})}`;
      const fresh = await refresh();
      setStatus(fresh ? outcome : `${outcome}. Records could not be refreshed; press Refresh state before the next action.`);
    } catch (e) {
      if (body.action === "policy_package") {
        setState(null);
        setStatus("Decision unconfirmed. Refresh state before continuing.");
      } else setStatus(e.message || "Connection unavailable");
    }
    finally { setBusy(false); }
  };
  const send = async (body) => { try { return await call(getToken, "/command", { method: "POST", body: JSON.stringify(body) }); } catch { return null; } };
  const [preset, setPreset] = useState(null);
  if (!isLoaded) return <p data-testid="c82-loading">Checking sign-in…</p>;
  if (!isSignedIn) return <Navigate to="/sign-in" replace />;
  return <main className="c82" data-testid="championship-console">
    <style>{`.c82{max-width:850px;margin:auto;padding:24px;font:16px system-ui;color:#201b37}.c82 header{background:#231c3d;color:#fff;padding:20px;border-radius:12px}.c82-card{background:#fff;border:1px solid #ddd8ea;border-radius:12px;padding:18px;margin:16px 0}.c82 label{display:block;font-weight:600;margin-top:12px}.c82 input,.c82 textarea,.c82 select{box-sizing:border-box;width:100%;padding:12px;border:1px solid #aaa3bd;border-radius:6px;font:inherit}.c82 button{background:#5630c5;color:#fff;border:0;padding:12px 18px;border-radius:6px;margin:12px 6px 0 0}.c82 button:disabled{opacity:.5}.c82 pre{white-space:pre-wrap;overflow-wrap:anywhere}.c82-row{display:flex;justify-content:space-between;gap:12px;padding:8px 0;border-bottom:1px solid #eee}.c82-table{width:100%;border-collapse:collapse;font-size:14px;margin:12px 0}.c82-table th,.c82-table td{border-bottom:1px solid #eee;padding:6px;text-align:left;vertical-align:top}.c82-dl dt{font-weight:700;margin-top:8px}.c82-dl dd{margin:2px 0 0;overflow-wrap:anywhere}.c82 .c82-secondary{background:#fff;color:#5630c5;border:1px solid #5630c5}.c82-check{display:flex!important;gap:8px;align-items:flex-start}.c82-check input{width:auto}.c82-card{overflow-x:auto}`}</style>
    <header><strong>ARGOV STUDIO / TRIALLENS</strong><h1>Championship governance setup</h1><p>Real operator actions only. Live execution is disabled.</p></header>
    {state?.joined && state.role !== "SERVICE" && <SetupProgress state={state} />}
    {state?.joined && state.role === "OWNER" && <OwnerSetup state={state} refresh={refresh} send={send} busy={busy} setBusy={setBusy} onPrepareRelease={setPreset} />}
    {state?.joined && state.role === "REVIEWER" && <ReviewerPanel state={state} decide={submit} busy={busy} />}
    <ActionForm busy={busy} onSubmit={submit} preset={preset} />
    <p role="status" data-testid="c82-status">{status}</p>
    <section className="c82-card"><h2>Current championship records</h2>
      <button data-testid="c82-refresh" disabled={busy} onClick={refresh}>Refresh state</button>
      <pre data-testid="c82-state">{state ? JSON.stringify(state, null, 2) : "Loading…"}</pre></section>
  </main>;
}
