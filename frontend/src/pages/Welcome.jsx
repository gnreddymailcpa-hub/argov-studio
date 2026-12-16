import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth/Identity";
import { api, BrandMark } from "@/App";

const pillars = [
  ["Build", "Start with a template and give your agent a job.", "#p2"],
  ["Connect", "Connect approved apps and tools.", "#p4"],
  ["Operate", "Review service targets, costs and alerts.", "operations"],
  ["Govern", "Review approvals and pause agents.", "governance"]
];

export default function Welcome() {
  const { isLoaded, isSignedIn, getToken, userId } = useAuth();
  const [orgs, setOrgs] = useState([]);
  const [mode, setMode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    setOrgs([]);
    if (isSignedIn) api("/organizations", getToken)
      .then(r => { if (active) setOrgs(r.organizations); })
      .catch(e => { if (active) setError(e.message); });
    return () => { active = false; };
  }, [userId, isSignedIn, getToken]);

  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    const value = event.currentTarget.elements.entry.value.trim();
    setBusy(true);
    setError("");
    try {
      const [id, code, extra] = value.split(".");
      const join = mode === "join";
      if (join && (!id || !code || extra !== undefined)) throw Error("Paste the full invitation code, including the dot.");
      const result = await api("/organizations" + (join ? "?org=" + encodeURIComponent(id) : ""), getToken, {
        method: "POST", body: JSON.stringify(join ? {action: "join", code} : {action: "create", name: value})
      });
      window.location.assign("/?org=" + encodeURIComponent(join ? id : result.id) + "#p0");
    } catch (e) { setError(e.message); setBusy(false); }
  }

  return <main className="entry">
    <nav><a href="/"><BrandMark /> Argov Studio</a><a href="/support">Support</a></nav>
    <section className="intro">
      <small>ARGOV TECHNOLOGIES</small>
      <h1>{isSignedIn ? "Choose your workspace" : "Build your first AI agent"}</h1>
      <p>{isSignedIn ? "Work privately or join your team. Each workspace keeps its own agents and settings." : "Give one agent the skills to handle a business process. Decide when it needs your approval."}</p>
      {!isLoaded ? <p>Checking your session…</p> : isSignedIn ?
        <div className="choices"><a className="primary" href="/#p0">Open personal Studio →</a>
          <button disabled={busy} onClick={() => setMode("create")}>Create organization</button>
          <button disabled={busy} onClick={() => setMode("join")}>Join with code</button></div> :
        <div className="choices"><a className="primary" href="/sign-up">Create account</a><a href="/sign-in">Sign in</a></div>}
    </section>
    {mode && isSignedIn && <form key={mode} onSubmit={submit}>
      <label>{mode === "join" ? "Invitation code from your organization owner" : "Organization name"}
        <input name="entry" required autoComplete="off" maxLength={mode === "join" ? 300 : 80} /></label>
      <button disabled={busy}>{busy ? "Opening…" : mode === "join" ? "Accept invitation" : "Create workspace"}</button>
      <button type="button" disabled={busy} onClick={() => setMode("")}>Cancel</button>
    </form>}
    {error && <p role="alert">{error}</p>}
    {isSignedIn && orgs.length > 0 && <><h2>Your organizations</h2><div className="choices">
      {orgs.map(o => <a key={o.id} href={"/?org=" + encodeURIComponent(o.id) + "#p0"}>{o.name} →</a>)}</div></>}
    <h2>Explore Studio</h2>
    <div className="pillars">{pillars.map(([name, text, route], index) =>
      <a key={name} href={isSignedIn ? "/" + route : "/sign-in"}><small>0{index+1}</small><h3>{name} ↗</h3>{text}</a>)}</div>
    <p>Staging workspace · Use synthetic data only. Payments are disabled.</p>
  </main>;
}
