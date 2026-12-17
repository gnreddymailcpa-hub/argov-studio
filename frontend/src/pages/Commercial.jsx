import {useState} from "react";

const money = cents => (cents/100).toLocaleString("en-US",{style:"currency",currency:"USD"});
const plans = ["Pilot","Team","Enterprise"];
const fields = {monthly:"Monthly base ($)",seat:"Per member ($)",included:"Managed calls included",managed:"Extra managed call ($)",byok:"Customer-key call ($)"};

export default function Commercial({api,getToken}){
  const [data,setData]=useState(null);
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState("");
  const [plan,setPlan]=useState("Pilot");
  const [sale,setSale]=useState(100);
  async function load(change){
    setBusy(true);
    setMessage("");
    let saved=false;
    try{
      if(change){
        await api("/commercial",getToken,{method:"POST",body:JSON.stringify(change)});
        saved=true;
      }
      setData(await api("/commercial",getToken));
      if(saved)setMessage("Pricing saved. No payments collected.");
    }catch(e){
      if(saved)setData(null);
      setMessage(saved?"Saved. Reload to view updated estimates.":e.message);
    }finally{setBusy(false);}
  }
  function save(e){
    e.preventDefault();
    const f=new FormData(e.currentTarget);
    const cents=k=>Math.round(Number(f.get(k))*100);
    const rate=Object.fromEntries(Object.keys(fields).map(k=>[k,k==="included"?Number(f.get(k)):cents(k)]));
    const catalog={...data.catalog,[plan]:rate,tax:cents("tax"),commission:cents("commission"),gateway:f.get("gateway")};
    if(window.confirm("Update "+plan+" and platform-wide tax, commission and gateway preferences? Estimates will refresh for the current month.")){
      load({catalog,revision:data.revision,reason:f.get("reason")});
    }
  }
  return <section>
    <h2>Pricing and revenue preview</h2>
    <p>Simulation only · USD · No invoices or transactions</p>
    <button disabled={busy} onClick={()=>load()}>{data?"Refresh estimates":"Open pricing"}</button>
    <p role="status">{message}</p>
    {data&&<>
      <p>{data.month} UTC · {data.tenants} organizations · Revision {data.revision}</p>
      <div className="ops-grid">
        {[["Estimated revenue",data.revenue],["Managed AI cost",data.cost],["Revenue less AI cost",data.contribution],["Estimated tax",data.tax]].map(([label,value])=>
          <article key={label}>{label}<strong>{money(value)}</strong></article>)}
      </div>
      <p>Uses current licenses and rates for the full month. Excludes {data.pending} unsettled calls, hosting, overhead and marketplace sales. Trials are free.</p>
      <label>Plan to edit<select disabled={busy} value={plan} onChange={e=>setPlan(e.target.value)}>{plans.map(p=><option key={p}>{p}</option>)}</select></label>
      <form key={plan+data.revision} onSubmit={save}>
        <div className="ops-grid">{Object.entries(fields).map(([k,label])=>
          <label key={k}>{label}<input type="number" name={k} required min="0" max="1000000" step={k==="included"?1:0.01} defaultValue={data.catalog[plan][k]/(k==="included"?1:100)}/></label>)}</div>
        <p>Extra calls count only within the organization's existing hard limit. Customer-key calls have a separate platform fee.</p>
        <h3>All plans</h3>
        <div className="ops-bar">
          {Object.entries({tax:"GST or tax (%)",commission:"Marketplace commission (%)"}).map(([k,label])=>
            <label key={k}>{label}<input type="number" name={k} required min="0" max="100" step="0.01" defaultValue={data.catalog[k]/100}/></label>)}
          <label>Preferred gateway · offline<select name="gateway" defaultValue={data.catalog.gateway}><option>Disabled</option><option>Stripe</option><option>Razorpay</option></select></label>
        </div>
        <label>Reason for change<input required name="reason" minLength="3" maxLength="180"/></label>
        <button disabled={busy}>Save preview rates</button>
      </form>
      <h3>Marketplace simulator</h3>
      <label>Example sale ($)<input type="number" min="0" max="1000000" step="0.01" value={sale} onChange={e=>setSale(e.target.value)}/></label>
      {sale!==""&&sale>=0&&sale<=1000000&&<p>Commission at saved rate · {money(Math.round(Math.round(sale*100)*data.catalog.commission/10000))}</p>}
      <details><summary>Pricing history</summary>{[...data.history].reverse().map(h=><p key={h.revision}>{h.revision} · {h.actor} · {h.time} · {h.reason}</p>)}</details>
    </>}
  </section>;
}
