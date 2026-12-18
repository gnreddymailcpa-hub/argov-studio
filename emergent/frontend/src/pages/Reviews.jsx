import Releases from "./Releases";
import Sovereignty from "./Sovereignty";
import { useEffect, useState } from "react";

function Assessment({ item, save, busy }) {
  const [reason, setReason] = useState("");
  const [draft, setDraft] = useState(item.assessment || {
    risk: "limited", accuracy: "", safety: "", relevance: "", minimum: 80, oversight: false
  });
  const change = (key, value) => setDraft({ ...draft, [key]: value });
  const blocked = busy || reason.trim().length < 3;
  const act = (action) => save({
    action, subject: item.subject, version: item.version, revision: item.revision, reason,
    ...(action === "assess" ? {
      risk: draft.risk, oversight: draft.oversight, minimum: draft.minimum,
      accuracy: draft.accuracy, safety: draft.safety, relevance: draft.relevance
    } : {})
  });
  const complete = ["accuracy", "safety", "relevance"].every(k => draft[k] !== "");
  return <div className="gov-row" style={{display:"block", overflowWrap:"anywhere"}}>
    <b>{item.status} · {item.reason}</b>
    {item.assessment && <p>Last score {item.assessment.score}/100 · {item.assessment.risk} risk</p>}
    {item.actor && <p>{item.lastReason} · {item.actor} · {new Date(item.time).toLocaleString()}</p>}
    {item.incident && <p role="alert">{item.incident.status} incident · Reported by {item.incident.reporter}. Runs stay blocked until resolution.</p>}
    <label>Reason for this action
      <input value={reason} maxLength={300} placeholder="Brief explanation without sensitive data" onChange={e=>setReason(e.target.value)} />
    </label>
    <div className="gov-filters">
      {!item.incident && <button disabled={blocked} onClick={()=>act("open")}>Open incident and block runs</button>}
      {item.incident?.status === "Open" && <button disabled={blocked} onClick={()=>act("escalate")}>Escalate incident</button>}
      {item.incident && <button disabled={blocked} onClick={()=>act("resolve")}>Resolve incident</button>}
    </div>
    <details>
      <summary style={{cursor:"pointer"}}>Assess risk and quality</summary>
      <p>Rate observed results from 0 to 100. A score below the minimum blocks runs. High risk requires another Owner’s approval. Prohibited risk blocks all runs.</p>
      <form onSubmit={e=>{e.preventDefault(); if(!blocked) act("assess");}}>
        <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(min(145px,100%),1fr))",gap:12}}>
          <label>Risk level<select value={draft.risk} onChange={e=>change("risk",e.target.value)}>
            {["minimal","limited","high","prohibited"].map(v=><option key={v}>{v}</option>)}
          </select></label>
          {["accuracy","safety","relevance","minimum"].map(k=><label key={k}>{k[0].toUpperCase()+k.slice(1)}
            <input type="number" required min="0" max="100" value={draft[k]} onChange={e=>change(k,e.target.value===""?"":Number(e.target.value))}/>
          </label>)}
        </div>
        <label><input type="checkbox" checked={draft.oversight} onChange={e=>change("oversight",e.target.checked)}/> Require independent approval</label>
        <p>{complete && "Average score "+Math.floor((draft.accuracy+draft.safety+draft.relevance)/3)+"/100"}</p>
        <button disabled={blocked}>Save assessment</button>
      </form>
    </details>
  </div>;
}

export default function Reviews({ scope, api, getToken }) {
  const [data,setData]=useState(null);
  const [subject,select]=useState("");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const path="/governance/reviews"+scope;
  useEffect(()=>{
    let active=true;
    api(path,getToken).then(r=>{if(active)setData(r);}).catch(e=>{if(active)setError(e.message);});
    return ()=>{active=false;};
  },[path,getToken,api]);
  async function perform(body) {
    setBusy(true); setError("");
    try {
      if(body==="export"){
        const evidence=await api(path+(scope?"&":"?")+"evidence=true",getToken);
        const link=document.createElement("a");
        link.href=URL.createObjectURL(new Blob([JSON.stringify(evidence,null,2)],{type:"application/json"}));
        link.download="argov-review-evidence.json"; link.click();
        setTimeout(()=>URL.revokeObjectURL(link.href),2000);
      }else{
        if(body)await api(path,getToken,{method:"POST",body:JSON.stringify(body)});
        setData(await api(path,getToken));
      }
    }catch(e){setError(e.message);}finally{setBusy(false);}
  }
  if(!data)return error?<p role="alert">{error}</p>:null;
  if(!data.owner)return null;
  const items=data.items, item=items.find(i=>i.subject===subject)||items[0];
  return <section aria-label="Responsible AI">
    <Sovereignty scope={scope} getToken={getToken} api={api}/>
    {scope && <Releases scope={scope} api={api} getToken={getToken}/>}
    <h2>Responsible AI</h2>
    <div className="gov-filters">
      {["Unassessed","Reviewed","Approval","Blocked"].map(s=><b key={s}>{s} · {items.filter(i=>i.status===s).length}</b>)}
      <b>Incidents · {items.filter(i=>i.incident).length}</b>
    </div>
    <p>Review controls apply alongside existing governance policies. Unassessed items keep their existing rules.</p>
    <div className="gov-filters">
      <select aria-label="Agent or model" value={item?.subject||""} disabled={busy} style={{maxWidth:"100%"}} onChange={e=>select(e.target.value)}>
        {items.map(i=><option key={i.subject} value={i.subject}>{i.subject.startsWith("agent:")?"Agent":"Model"} · {i.name} · {i.subject.slice(-8)} · {i.status}</option>)}
      </select>
      <button disabled={busy} onClick={()=>perform(null)}>Refresh reviews</button>
      <button disabled={busy} onClick={()=>perform("export")}>Export evidence</button>
    </div>
    {error && <p role="alert">{error}</p>}
    {item && <Assessment key={item.subject+"@"+item.revision+"@"+item.version} item={item} save={perform} busy={busy}/>}
  </section>;
}
