import { useCallback, useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "@/components/auth/Identity";
import { api } from "@/App";

function RuntimeControls() {
  const {getToken} = useAuth();
  const [state, setState] = useState(null);
  const [error, setError] = useState("");
  const load = useCallback(async enabled => {
    try {
      setError("");
      setState(await api("/runtime-settings", getToken, enabled === undefined ? {} :
        {method: "POST", body: JSON.stringify({enabled})}));
    } catch (e) { setError(e.message); }
  }, [getToken]);
  useEffect(() => { load(); }, [load]);
  return <section><h2>Background workflows</h2>
    {state && <><p>{state.enabled ? "Enabled" : "Paused"} across all workspaces · {state.scheduled} scheduled · {state.paused} need review</p>
      <button onClick={() => load(!state.enabled)}>{state.enabled ? "Pause all schedules" : "Resume schedules"}</button></>}
    {error && <p role="alert">{error}</p>}
  </section>;
}

export default function AdminSecurity() {
  const { isLoaded, isSignedIn, getToken } = useAuth();
  const [status, setStatus] = useState(null);
  const [enroll, setEnroll] = useState(null);
  const [codes, setCodes] = useState(null);
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const refresh = useCallback(() => api("/admin-security/status", getToken).then(setStatus).catch((e) => setError(e.message)), [getToken]);
  useEffect(() => { if (isSignedIn) refresh(); }, [isSignedIn, refresh]);
  if (isLoaded && !isSignedIn) return <Navigate to="/sign-in" replace />;
  if (!status) return <div className="admin-sec"><p>{error || "Loading…"}</p></div>;

  const act = async (path, body) => {
    setError("");
    try {
      const r = await api(path, getToken, { method: "POST", body: JSON.stringify(body || {}) });
      setCode("");
      return r;
    } catch (e) { setError(e.message); return null; }
  };

  return (
    <div className="admin-sec" data-testid="admin-security-page">
      <h1>Super Admin security</h1>
      <p>Signed in as <b data-testid="admin-security-email">{status.email}</b></p>
      {!status.super_admin && <section data-testid="admin-not-authorized"><p>This account is not an authorized Super Admin. Admin access is granted only to the verified address configured on the server.</p></section>}
      {status.super_admin && !status.enrolled && !enroll && (
        <section><h2>Set up an authenticator app</h2><p>Multi-factor authentication is mandatory before Super Admin tools open.</p>
          <button className="primary" data-testid="mfa-enroll-start-button" onClick={async () => setEnroll(await act("/admin-security/enroll"))}>Start setup</button></section>
      )}
      {enroll && !codes && (
        <section><h2>Scan this code</h2><img src={enroll.qr_svg} alt="Authenticator QR code" className="qr" data-testid="mfa-qr-code" />
          <p>Or enter this key manually: <code data-testid="mfa-manual-secret">{enroll.secret}</code></p>
          <label htmlFor="mfa-code">6-digit code</label>
          <input id="mfa-code" value={code} onChange={(e) => setCode(e.target.value)} inputMode="numeric" autoComplete="one-time-code" data-testid="mfa-confirm-code-input" />
          <button className="primary" data-testid="mfa-confirm-button" onClick={async () => { const r = await act("/admin-security/confirm", { code }); if (r) { setCodes(r.recovery_codes); refresh(); } }}>Confirm</button></section>
      )}
      {codes && (
        <section data-testid="mfa-recovery-codes"><h2>Save your recovery codes</h2><p>Each code works once if you lose your authenticator. They will not be shown again.</p>
          <pre>{codes.join("\n")}</pre><button className="primary" data-testid="mfa-codes-saved-button" onClick={() => { setCodes(null); setEnroll(null); }}>I have saved them</button></section>
      )}
      {status.super_admin && status.enrolled && !status.elevated && !codes && (
        <section><h2>Verify to open Super Admin</h2>
          <label htmlFor="mfa-verify">Authenticator or recovery code</label>
          <input id="mfa-verify" value={code} onChange={(e) => setCode(e.target.value)} autoComplete="one-time-code" data-testid="mfa-verify-code-input" />
          <button className="primary" data-testid="mfa-verify-button" onClick={async () => { if (await act("/admin-security/verify", { code })) refresh(); }}>Verify</button></section>
      )}
      {status.elevated && !codes && (
        <section data-testid="mfa-elevated-state"><h2>Super Admin verified</h2><p>Recovery codes left: {status.recovery_remaining}. The admin session ends after 8 hours or on sign-out.</p>
          <RuntimeControls />
          <a className="button primary" href="/#p16" data-testid="open-super-admin-link">Open Super Admin</a>
          <a className="button" href="/tenants">Manage tenant subscriptions</a>
          <button data-testid="end-admin-session-button" onClick={async () => { await act("/admin-security/end"); refresh(); }}>End admin session</button></section>
      )}
      {error && <p className="error" role="alert" data-testid="admin-security-error">{error}</p>}
    </div>
  );
}
