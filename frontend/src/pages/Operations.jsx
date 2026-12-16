import { useState, useEffect, useRef } from "react";
import { useAuth } from "@/components/auth/Identity";
import "./Operations.css";

const usd=n=>"$"+(n/1e9).toFixed(6);
const count=(rows,k)=>rows.reduce((n,r)=>n+r[k],0);

export function Dashboard({scope,api,getToken}){
  const [data,setData]=useState(null);
  const [days,setDays]=useState(7);
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [refresh,setRefresh]=useState(0);
  const seq=useRef(0);
  const path="/governance/operations";
  const query=scope+(scope?"&":"?")+"days="+days;
  useEffect(()=>{
    async function load(){
      const id=++seq.current;
      try{
        const result=await api(path+query,getToken);
        if(seq.current===id){setData(result);setError("");}
      }catch(e){if(seq.current===id){setData(null);setError(e.message);}}
    }
    load();
    const timer=setInterval(()=>{if(!document.hidden)load();},60000);
    return ()=>{clearInterval(timer);seq.current++;};
  },[api,getToken,query,refresh]);
  async function act(type,body){
    setBusy(true);
    try{
      if(type==="export"){
        const report=await api(path+query+"&export=true",getToken);
        const link=document.createElement("a");
        link.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));
        link.download="argov-operations-"+days+"d.json";
        link.click();setTimeout(()=>URL.revokeObjectURL(link.href),2000);
      }else{
        await api(path+"/"+type+scope,getToken,{method:"POST",body:JSON.stringify(body)});
        setRefresh(v=>v+1);
      }
    }catch(e){setError(e.message);}finally{setBusy(false);}
  }
  return <main className="ops">
    <a href={"/governance"+scope}>← Governance</a>
    <h1>Operations</h1>
    <div className="ops-bar">
      <select aria-label="Reporting period" value={days} disabled={busy} onChange={e=>{setData(null);setDays(+e.target.value);}}>
        <option value="1">Last 24 hours</option><option value="7">Last 7 days</option><option value="30">Last 30 days</option>
      </select>
      <button onClick={()=>setRefresh(v=>v+1)}>Refresh</button>
      <button disabled={busy||!data} onClick={()=>act("export")}>Export audit report</button>
    </div>
    {error&&<p role="alert">{error}</p>}
    {!data&&!error&&<p>Loading workspace metrics…</p>}
    {data&&<>
      <p>{data.workspace} · Updated {new Date(data.generated).toLocaleTimeString()} · Refreshes every minute</p>
      <div className="ops-grid">
        <article>AI success<strong>{data.success===null?"—":data.success.toFixed(2)+"%"}</strong>Target ≥ {data.targets.success}%</article>
        <article>AI cost<strong>{usd(count(data.models,"cost"))}</strong>{count(data.models,"input")+count(data.models,"output")} tokens</article>
        <article>Mean route time<strong>{data.routes.average===null?"—":Math.round(data.routes.average)+" ms"}</strong>{data.routes.slow} over {data.targets.latency} ms</article>
        <article>Failed AI calls<strong>{count(data.models,"failed")}</strong>{count(data.models,"uncertain")} unconfirmed</article>
      </div>
      <p>Success uses completed and failed model calls. Cost includes unconfirmed reservations and customer keys. Route time covers completed and failed server workflows.</p>
      <section><h2>Alerts and recovery</h2>
        {!data.alerts.length&&<p>No active alerts.</p>}
        {data.alerts.map(a=><p className="ops-alert" key={a}>{a}</p>)}
        {data.jobs.map(job=><div className="ops-bar" key={job.id}>{job.label} · Every {job.minutes} min
          {job.mine&&job.started?<button disabled={busy} onClick={()=>{if(window.confirm("Schedule the next interval without replaying the last run?"))act("resume",{id:job.id,started:job.started});}}>Resume schedule</button>:<span>Ask the original Owner to review.</span>}
        </div>)}
      </section>
      <section><h2>Agent performance</h2><p>Audited events by outcome. Quality is the latest human score for the current version.</p>
        {!data.agents.length&&<p>No agent events in this period.</p>}
        {data.agents.map(a=><article key={a.id||"none"}><b>{a.name} · {a.id?.slice(-8)}</b>
          <p>{a.completed} completed · {a.failed} failed · {a.denied} denied · {a.pending} approval requests · Quality {a.quality??"—"}</p></article>)}
      </section>
      <section><h2>Model usage</h2>
        {!data.models.length&&<p>No recorded AI calls.</p>}
        {data.models.map(m=><article key={m.model}><b>{m.model}</b><p>{m.input} input · {m.output} output · {usd(m.cost)} cost · {usd(m.charged)} charged</p></article>)}
      </section>
      <section><h2>Service targets</h2>
        <form className="ops-bar" key={data.targets.revision} onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);act("targets",{revision:data.targets.revision,success:+f.get("success"),latency:+f.get("latency")});}}>
          <label>AI success (%)<input required type="number" min="1" max="100" name="success" defaultValue={data.targets.success}/></label>
          <label>Route limit (ms)<input required type="number" min="1" max="600000" name="latency" defaultValue={data.targets.latency}/></label>
          <button disabled={busy}>Save targets</button>
        </form>
      </section>
    </>}
  </main>;
}

export default function Operations({api}){
  const {isLoaded,isSignedIn,getToken}=useAuth();
  const org=new URLSearchParams(window.location.search).get("org");
  if(!isLoaded)return null;
  return isSignedIn?<Dashboard scope={org?"?org="+encodeURIComponent(org):""} getToken={getToken} api={api}/>:<a href="/sign-in">Sign in</a>;
}
