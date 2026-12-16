import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth/Identity";
import { api } from "@/App";

export default function Support() {
  const { isLoaded, isSignedIn, getToken, userId } = useAuth();
  const queue = ["#queue","#manage"].includes(window.location.hash);
  const [tickets,setTickets] = useState([]);
  const [error,setError] = useState("");
  const [busy,setBusy] = useState(false);
  const path = queue ? "/support?queue=true" : "/support";
  useEffect(() => {
    let active = true;
    setTickets([]);
    if (isSignedIn) api(path,getToken).then(r => { if (active) setTickets(r.tickets); })
      .catch(e => { if (active) setError(e.message); });
    return () => { active = false; };
  }, [isSignedIn,userId,getToken,path]);
  async function send(event, id) {
    event.preventDefault();
    const form = event.currentTarget;
    setError(""); setBusy(true);
    try {
      const result = await api(path,getToken,{method:"POST",body:JSON.stringify({id,text:form.elements.message.value})});
      setTickets(rows => [result.ticket,...rows.filter(t => t.id !== result.ticket.id)]);
      form.reset();
    } catch(e) { setError(e.message); } finally { setBusy(false); }
  }
  return <main className="entry">
    <nav><a href="/welcome">Argov Studio</a><a href="/">Open Studio →</a></nav>
    <h1>{queue ? "Support queue" : "How can we help?"}</h1>
    {!isLoaded ? <p>Checking your session…</p> : !isSignedIn ? <a href="/sign-in">Sign in to request help</a> :
      <>{queue ? <a href="/admin-security">Verify administrator access</a> :
        <form onSubmit={e => send(e)}>
          <label>Describe the issue or account enquiry. Leave out passwords, keys and customer data.
            <textarea name="message" required maxLength={2000} rows={5} /></label>
          <button disabled={busy}>Submit request</button>
        </form>}
        {error && <p role="alert">{error}</p>}
        <h2>{queue ? "Recent requests" : "Your requests"}</h2>
        {tickets.map(t => <article key={t.id}><b>{t.reply ? "Answered" : "Open"} · {new Date(t.created).toLocaleString()}</b>
          <p>{t.text}</p>{t.reply ? <p>Support reply · {t.reply}</p> : queue &&
          <form onSubmit={e => send(e,t.id)}><label>Response<textarea required name="message" maxLength={2000} /></label>
          <button disabled={busy}>Send response</button></form>}</article>)}
      </>}
  </main>;
}
