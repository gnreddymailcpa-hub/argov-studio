import { useEffect, useState } from "react";

export default function Sovereignty({scope,getToken,api}){
  const path="/governance/sovereignty"+scope;
  const [data,setData]=useState(null);
  const [draft,setDraft]=useState(null);
  const [notice,setNotice]=useState("");
  const [busy,setBusy]=useState(false);
  function show(result){
    const {provider,region,mode,revision}=result.policy;
    setData(result);
    setDraft({provider,region,mode,revision});
  }
  useEffect(()=>{
    let active=true;
    api(path,getToken).then(r=>{if(active)show(r);}).catch(e=>{if(active)setNotice(e.message);});
    return ()=>{active=false;};
  },[path,getToken,api]);
  if(!data)return notice?<p role="alert">{notice}</p>:null;
  const allowed=p=>(!draft.region||draft.region===p.region)&&(!draft.provider||draft.provider===p.provider)
    &&(draft.mode==="any"||draft.mode===p.billing)&&(draft.mode!=="local"||p.loopback);
  const matches=data.profiles.filter(allowed);
  async function save(){
    if(data.active&&!allowed(data.active)&&!window.confirm("This blocks the current AI route. Continue?"))return;
    setBusy(true);
    try{
      await api(path,getToken,{method:"POST",body:JSON.stringify(draft)});
      show(await api(path,getToken));
      setNotice("Model restrictions saved.");
    }catch(e){setNotice(e.message);}finally{setBusy(false);}
  }
  const options=k=>[...new Set(data.profiles.map(p=>p[k]))].filter(v=>v!=="unspecified");
  return <section aria-label="AI sovereignty">
    <h2>AI sovereignty</h2>
    <p>Restrict model requests for this workspace. Regions are declared by the administrator. These settings do not move stored data.</p>
    <div className="gov-row" style={{display:"block",overflowWrap:"anywhere"}}>
      <b>{data.active?.ready?"Current route · "+data.active.provider+" / "+data.active.model+" · "+data.active.region:"No available route. Check model settings in AI Costs."}</b>
      <p>Sign-in · {data.identity}　 OAuth keys · {data.customerVault?"Customer configured":"Deployment default"}</p>
      <div className="gov-filters">
        {["provider","region"].map(k=><label key={k}>{k==="provider"?"AI provider":"Processing region"}
          <select value={draft[k]} onChange={e=>setDraft({...draft,[k]:e.target.value})}>
            <option value="">All configured</option>
            {options(k).map(v=><option key={v}>{v}</option>)}
            {draft[k]&&!options(k).includes(draft[k])&&<option value={draft[k]}>{draft[k]} (unavailable)</option>}
          </select></label>)}
        <label>Model access<select value={draft.mode} onChange={e=>setDraft({...draft,mode:e.target.value})}>
          <option value="any">All configured</option><option value="customer">Customer API key only</option><option value="local">Local server only</option>
        </select></label>
      </div>
      <p>Matching routes · {matches.length}</p>
      {matches.map(p=><p key={p.id}>{p.id} · {p.provider} / {p.model} · {p.region} · {p.ready?"Configured":"Needs credentials"}</p>)}
      <button disabled={!matches.length||busy} onClick={save}>Save restrictions</button>
      <p role="status">{notice}</p>
    </div>
  </section>;
}
