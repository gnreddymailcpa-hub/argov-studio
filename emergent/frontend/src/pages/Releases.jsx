import { useEffect, useState } from "react";

const grid = {display:"grid", gridTemplateColumns:"repeat(auto-fit,minmax(min(175px,100%),1fr))", gap:10};
const code = {required:true, maxLength:100, pattern:"[a-zA-Z0-9][a-zA-Z0-9 _.\\/:+\\-]*"};

function Lineage({ release, agents }) {
  const { profile, baseline, pins } = release;
  return <>
    <b>{profile.provider} · {profile.model} · {profile.releaseVersion}</b>
    <p>{release.intendedUse} · {release.category} · {profile.region}</p>
    <p>Evaluator {release.evaluator} · Cohort {release.cohort} · Baseline {baseline.score}/100 · Pause at {release.threshold} points of deterioration</p>
    {baseline.calibration != null && <p>Calibration error {baseline.calibration}% · {baseline.groups.map(g=>g.label+" "+g.score+"/100").join(" · ")}</p>}
    {pins.map(p=><div key={p.agent}>
      {agents.find(a=>a.pin.agent===p.agent)?.name || p.agent} · v{p.version}
      {!agents.some(a=>a.pin.agent===p.agent && a.pin.snapshot===p.snapshot && a.pin.version===p.version) &&
        <b className="error"> · Publication changed or unavailable</b>}
    </div>)}
    <details><summary>Version fingerprints</summary>
      <p>Release {release.id}<br/>Profile {profile.fingerprint}</p>
      {pins.map(p=><p key={p.agent}>Agent {p.agent}<br/>Snapshot {p.snapshot}<br/>Prompt {p.prompt}<br/>Skills {p.skills}</p>)}
    </details>
  </>;
}

function Score({ label, name, min=0 }) {
  return <label>{label}<input name={name} type="number" min={min} max="100" required/></label>;
}

function Metrics({ predictive, labels }) {
  const [count,setCount]=useState(2);
  return <>
    <div style={grid}>
      <Score label="Overall score / 100" name="score"/>
      {predictive && <Score label="Calibration error (%)" name="calibration"/>}
    </div>
    {predictive && <>
      {Array.from({length:labels?.length ?? count}, (_,i)=><div style={grid} key={i}>
        <label>Subgroup {i+1}<input {...code} readOnly={!!labels} defaultValue={labels?.[i]} name="group"/></label>
        <Score label={"Subgroup "+(i+1)+" score / 100"} name="groupScore"/>
      </div>)}
      {!labels && <div className="gov-filters">
        <button type="button" disabled={count>=20} onClick={()=>setCount(count+1)}>Add subgroup</button>
        {count>2 && <button type="button" onClick={()=>setCount(count-1)}>Remove last subgroup</button>}
      </div>}
    </>}
  </>;
}

export function measurements(form) {
  const data={score:Number(form.get("score"))};
  if(form.has("calibration")){
    data.calibration=Number(form.get("calibration"));
    const scores=form.getAll("groupScore");
    data.groups=form.getAll("group").map((label,i)=>({label,score:Number(scores[i])}));
  }
  return data;
}

function Proposal({ agents, profiles, disabled, send }) {
  const [type,setType]=useState("generative");
  const [selected,setSelected]=useState([]);
  if(!profiles.length)return <p>No eligible versioned model. Ask your operator to provision a versioned profile allowed by the workspace policy.</p>;
  if(!agents.length)return <p>Publish an eligible agent before proposing a release.</p>;
  function propose(e){
    e.preventDefault();
    const f=new FormData(e.currentTarget);
    send({action:"propose",category:type,profile:f.get("profile"),pins:selected,baseline:measurements(f),
      evaluator:f.get("evaluator"),cohort:f.get("cohort"),intendedUse:f.get("purpose"),threshold:Number(f.get("threshold"))});
  }
  return <details><summary>Propose an evaluated release</summary>
    <form onSubmit={propose}>
      <label>Versioned model<select name="profile" required defaultValue="">
        <option value="" disabled>Select a model</option>
        {profiles.map(p=><option key={p.id} value={p.fingerprint}>{p.id} · {p.provider} · {p.model} · {p.releaseVersion} · {p.region}</option>)}
      </select></label>
      <b>Published agents · select up to 25</b>
      {agents.map(a=><label key={a.digest}>
        <input style={{width:"auto", margin:0}} type="checkbox" checked={selected.includes(a.digest)}
          disabled={selected.length>=25 && !selected.includes(a.digest)}
          onChange={e=>setSelected(e.target.checked?[...selected,a.digest]:selected.filter(v=>v!==a.digest))}/>
        {" "}{a.name} · v{a.pin.version} · {a.pin.agent}
      </label>)}
      <label>Intended use<input name="purpose" minLength={5} maxLength={240} required/></label>
      <div style={grid}>
        <label>Evaluation type<select value={type} onChange={e=>setType(e.target.value)}>
          <option value="generative">Generative AI</option><option value="predictive">Predictive ML</option>
        </select></label>
        <Score label="Pause threshold (points)" name="threshold" min={1}/>
        <label>Evaluator version<input name="evaluator" {...code}/></label>
        <label>Cohort ID<input name="cohort" {...code}/></label>
      </div>
      <Metrics predictive={type==="predictive"}/>
      <button className="primary" disabled={disabled || !selected.length}>Submit for independent review</button>
    </form>
  </details>;
}

export function ReleasePanel({ data, busy, submit }) {
  const [reason,setReason]=useState("");
  const {control,profiles,agents,independent}=data;
  const {active,pending,previous,blocked,last,history=[]}=control;
  const disabled=busy || reason.trim().length<3;
  const send=body=>submit({...body,reason,revision:control.revision,routeRevision:data.routeRevision});
  function observe(e){
    e.preventDefault();
    send({action:"observe", evaluator:active.evaluator, cohort:active.cohort, observed:measurements(new FormData(e.currentTarget))});
  }
  return <div style={{overflowWrap:"anywhere"}}>
    <p>Approval changes the organization’s model route. Only selected published agents can call the model. Draft, workflow, team and builder model calls stop. Further changes require release review.</p>
    <p>Enter aggregate results from an independent evaluation. Keep personal data and secrets out of these records. Use whole numbers from 0 to 100.</p>
    {active && <>
      <h3>Current release</h3><Lineage release={active} agents={agents}/>
      {!profiles.some(p=>p.fingerprint===active.profile.fingerprint) && <p className="error">Approved model unavailable. Check the version and workspace policy.</p>}
      {blocked && <p role="alert" className="error">Model calls paused. Another Owner must approve a fresh evaluation or rollback to resume.</p>}
      {last && <p>Last review · {new Date(last.time).toLocaleString()} · Worst deterioration {last.worst} points
        {Object.entries(last.changes).filter(([,v])=>v>0).map(([k,v])=>" · "+k+" "+v)}</p>}
    </>}
    <label>Reason for this action<input value={reason} onChange={e=>setReason(e.target.value)} minLength={3} maxLength={240} placeholder="Required for each decision"/></label>
    {pending ? <>
      <h3>Pending {pending.kind==="rollback"?"rollback":"release"}</h3>
      <Lineage release={pending.candidate} agents={agents}/>
      <p>Requested by {pending.requester} · {pending.reason}</p>
      {independent ? <button className="primary" disabled={disabled} onClick={()=>send({action:"approve"})}>Approve and activate</button>
        : <p>Waiting for another Owner to decide.</p>}
      <button disabled={disabled} onClick={()=>send({action:"reject"})}>{independent?"Reject":"Withdraw proposal"}</button>
    </> : <>
      <Proposal agents={agents} profiles={profiles} send={send} disabled={disabled}/>
      {previous && <details><summary>Review rollback target</summary>
        <Lineage release={previous} agents={agents}/>
        <button disabled={disabled} onClick={()=>send({action:"rollback"})}>Request rollback</button>
      </details>}
    </>}
    {active && <details><summary>Record a drift review</summary>
      <p>Repeat {active.evaluator} on {active.cohort}. A score drop or calibration error increase of {active.threshold} points or more pauses model calls and cancels pending changes.</p>
      <form onSubmit={observe}>
        <Metrics predictive={active.category==="predictive"} labels={active.baseline.groups.map(g=>g.label)}/>
        <button disabled={disabled}>Record observation</button>
      </form>
    </details>}
    {!!history.length && <details><summary>Release history · latest {history.length} decisions and reviews</summary>
      {[...history].reverse().map(e=><p key={e.revision}>#{e.revision} · {e.action} {e.kind} · {new Date(e.time).toLocaleString()} · {e.actor} · {e.reason}</p>)}
    </details>}
  </div>;
}

export default function Releases({scope,api,getToken}){
  const [data,setData]=useState(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const path="/governance/releases"+scope;
  useEffect(()=>{
    let live=true;
    api(path,getToken).then(r=>{if(live)setData(r);}).catch(e=>{if(live)setError(e.message);});
    return ()=>{live=false;};
  },[path,api,getToken]);
  async function submit(body){
    setError(""); setBusy(true);
    try{
      if(body)await api(path,getToken,{method:"POST",body:JSON.stringify(body)});
      setData(await api(path,getToken));
    }catch(e){setError(e.message+" Refresh before retrying.");}
    finally{setBusy(false);}
  }
  const state=data?.control;
  return <section aria-label="Model releases" className="model-releases">
    <h2>Model releases</h2>
    <div className="gov-filters" role="status">
      <b className={"badge "+(state?.blocked?"suspended":"")}>{!state?(error?"Unavailable":"Loading…"):state.blocked?"Paused for drift":state.active?"Release approved":"Standard model policy"}</b>
      {state?.pending && <b className="badge pending">Review pending</b>}
    </div>
    {error && <p className="error" role="alert">{error}</p>}
    <button disabled={busy} onClick={()=>submit(null)}>Refresh</button>
    {data && <ReleasePanel key={data.control.revision+"-"+data.routeRevision} data={data} busy={busy} submit={submit}/>}
  </section>;
}
