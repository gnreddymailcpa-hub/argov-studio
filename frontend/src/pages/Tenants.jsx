import Commercial from "./Commercial";
import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth/Identity";
import "./Operations.css";

function Contract({row,save,busy}){
  const [status,setStatus]=useState(row.status==="expired"?"suspended":row.status);
  return <section>
    <h2>{row.name} · {row.status}</h2>
    <p>{row.id} · Revision {row.revision}</p>
    {row.accessSuspended&&<p role="alert">Separate security suspension remains in effect.</p>}
    <p>{row.members} members · {row.invites} invitations · {row.used} of {row.limit} monthly AI requests</p>
    {row.term_end&&<p>License end · {new Date(row.term_end).toLocaleString()}</p>}
    {row.trial_end&&<p>Trial end · {new Date(row.trial_end).toLocaleString()}</p>}
    <form onSubmit={e=>{
      e.preventDefault();
      const f=new FormData(e.currentTarget);
      if(!window.confirm("Apply "+status+" status and these limits to "+row.name+"?"))return;
      save({plan:f.get("plan"),status,reason:f.get("reason"),seats:+f.get("seats"),limit:+f.get("limit"),
        revision:row.revision,extend_days:Number(f.get("extend")||0),schedules:f.has("schedules"),trial_days:Number(f.get("days")||14)});
    }}>
      <div className="ops-bar">
        <label>Plan<select aria-label="Plan" name="plan" defaultValue={row.plan}>{["Pilot","Team","Enterprise"].map(p=><option key={p}>{p}</option>)}</select></label>
        <label>Status<select aria-label="Status" value={status} onChange={e=>setStatus(e.target.value)}>{["active","trial","suspended","cancelled"].map(s=><option key={s}>{s}</option>)}</select></label>
        {status==="trial"&&row.status!=="trial"&&<label>Trial days<input name="days" type="number" required min="1" max="90" defaultValue="14"/></label>}
        {status==="active"&&<label>{row.term_end?"Renew by days":"Set term in days"} (0 keeps current term)<input type="number" name="extend" defaultValue="0" min="0" max="366"/></label>}
        <label>Seat ceiling<input name="seats" required type="number" min={row.members+row.invites||1} max="100" defaultValue={row.caps.seats}/></label>
        <label>Monthly request ceiling<input name="limit" required type="number" min="0" max="1000000" defaultValue={row.caps.limit}/></label>
      </div>
      <p>Limits are assigned per organization. Changing the plan name alone keeps these settings. Stricter Owner limits remain in effect.</p>
      <label><span><input name="schedules" type="checkbox" defaultChecked={row.schedules}/> Allow background schedules</span></label>
      <label>Reason for change<input name="reason" required minLength="3" maxLength="180"/></label>
      <p>Suspension or cancellation blocks organization access and preserves data.</p>
      <button disabled={busy}>Apply subscription</button>
    </form>
    <h2>Recent changes</h2>
    {[...row.history].reverse().map(h=><p key={h.revision||h.contract_revision}>{new Date(h.time).toLocaleString()} · {h.actor} · {h.plan} · {h.subscription} · {h.reason}</p>)}
  </section>;
}

export function TenantPanel({api,getToken}){
  const [checks,setChecks]=useState(null);
  const [list,setList]=useState([]);
  const [next,setNext]=useState(null);
  const [row,setRow]=useState(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{
    let active=true;
    api("/tenants",getToken).then(r=>{if(active){setList(r.tenants);setNext(r.next);}})
      .catch(e=>{if(active)setError(e.message);});
    return ()=>{active=false;};
  },[api,getToken]);
  async function load(id,body){
    setBusy(true);setError("");
    try{
      if(!id){
        const r=await api("/tenants?after="+encodeURIComponent(next),getToken);
        setList(old=>old.concat(r.tenants));setNext(r.next);
      }else{
        const path="/tenants/"+id;
        if(body)await api(path,getToken,{method:"POST",body:JSON.stringify(body)});
        const current=await api(path,getToken);
        setRow(current);
        setList(old=>old.map(o=>o.id===id?{...o,plan:current.plan}:o));
      }
    }catch(e){setError(e.message);}finally{setBusy(false);}
  }
  return <main className="ops">
    <a href="/admin-security">Admin security</a>
    <h1>Tenant subscriptions</h1>
    <Commercial api={api} getToken={getToken}/>
    <p>Staging · Payments disabled. These changes never collect money.</p>
    <div className="ops-bar">
      <select aria-label="Organization" value={row?.id||""} disabled={busy} style={{maxWidth:"100%"}} onChange={e=>load(e.target.value)}>
        <option value="" disabled>Choose organization</option>
        {list.map(o=><option key={o.id} value={o.id}>{o.name} · {o.plan} · {o.id.slice(-8)}</option>)}
      </select>
      {next&&<button disabled={busy} onClick={()=>load(null)}>Load more</button>}
      {row&&<button disabled={busy} onClick={()=>load(row.id)}>Refresh</button>}
    </div>
    <section>
      <h2>Staging checks</h2>
      <button onClick={async()=>{setChecks(null);setError("");try{setChecks(await api("/release-check",getToken));}catch(e){setError(e.message);}}}>Check deployment</button>
      {checks&&<>
        <p role="status"><strong>{checks.ready ? "Automated checks passed" : "Review required"}</strong> · {Object.values(checks.checks).filter(Boolean).length} of {Object.keys(checks.checks).length} passed</p>
        <p>Configured commit · {checks.revision||"Unknown"}</p>
        {Object.entries(checks.checks).map(([k,v])=><p key={k}>{k} · {v?"Pass":"Review"}</p>)}
        <p>Confirm the running commit, restore results and independent security review before release.</p>
      </>}
    </section>
    {error&&<p role="alert">{error}</p>}
    {row&&<Contract key={row.id+":"+row.revision} row={row} save={body=>load(row.id,body)} busy={busy}/>}
  </main>;
}

export default function Tenants({api}){
  const {isLoaded,isSignedIn,getToken}=useAuth();
  if(!isLoaded)return null;
  return isSignedIn?<TenantPanel api={api} getToken={getToken}/>:<a href="/sign-in">Sign in</a>;
}
