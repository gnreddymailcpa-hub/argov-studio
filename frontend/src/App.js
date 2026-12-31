import Tenants from "@/pages/Tenants";
import Operations from "@/pages/Operations";
import { useEffect, useState } from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route, Navigate, Link, useNavigate } from "react-router-dom";
import { SignIn, SignUp, useAuth, useClerk } from "@/components/auth/Identity";
import ClerkAuthProvider from "@/components/auth/Identity";
import AdminSecurity from "@/pages/AdminSecurity";
import Welcome from "@/pages/Welcome";
import Support from "@/pages/Support";
import Governance from "@/pages/Governance";
import Championship82 from "@/pages/Championship82";

export const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export async function api(path, getToken, options = {}) {
  const token = await getToken();
  const r = await fetch(`${API}${path}`, { credentials: "include", ...options, headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}`, ...(options.headers || {}) } });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body.error || `Request failed (${r.status})`);
  return body;
}

export const BrandMark = () => (
  <svg className="brandmark" viewBox="0 0 40 40" aria-hidden="true"><path d="M5 31 18 7h5l-3 7-9 17zm17-14 3-6 11 20h-7zM15 31l4-7h4l3 7z" /></svg>
);

function StagingBanner() {
  const { isSignedIn, getToken } = useAuth();
  const [me, setMe] = useState(null);
  useEffect(() => { if (isSignedIn) api("/me", getToken).then(setMe).catch(() => setMe(null)); }, [isSignedIn, getToken]);
  return (
    <div className="staging-banner" data-testid="staging-environment-banner">
      <b>STAGING</b><span>Synthetic test data only · Payments disabled</span>
      {isSignedIn && <Link to={"/governance"+window.location.search} data-testid="banner-governance-link">Governance</Link>}
      {me?.super_admin && <Link to="/admin-security" data-testid="banner-admin-security-link">Admin security{me.elevated ? " · verified" : ""}</Link>}
      {isSignedIn && <a href="/signout-with-chatgpt" data-testid="banner-sign-out-link">Sign out</a>}
    </div>
  );
}

function AuthPage({ children }) {
  return (
    <div className="auth-shell">
      <aside className="auth-brand">
        <strong><BrandMark /><span>Argov Studio<small>Argov Technologies</small></span></strong>
        <h1>Build. Connect. Operate. Govern.</h1>
        <p>Create an agent, connect its tools and run your first workflow.</p>
      </aside>
      <main className="auth-main" data-testid="auth-form-container">{children}</main>
    </div>
  );
}

function StudioFrame() {
  const { isLoaded, isSignedIn, getToken } = useAuth();
  const [denied, setDenied] = useState("");
  useEffect(() => { if (isSignedIn) api("/me", getToken).catch((e) => setDenied(e.message)); }, [isSignedIn, getToken]);
  if (!isLoaded) return null;
  if (!isSignedIn) return <Navigate to="/sign-in" replace />;
  if (denied) return <div className="notice" data-testid="staging-access-denied"><h2>Access restricted</h2><p>{denied}</p><a href="/signout-with-chatgpt">Sign out</a></div>;
  return <iframe title="Argov Studio" className="studio-frame" src={`${API}/studio${window.location.search}${window.location.hash}`} data-testid="studio-frame" />;
}

function SignOut() {
  const { signOut } = useClerk();
  const { getToken } = useAuth();
  const navigate = useNavigate();
  const [warn, setWarn] = useState(false);
  useEffect(() => {
    // End the admin elevation server-side while the Clerk session is still valid (max 5 s), then sign out.
    const timeout = new Promise((_, reject) => setTimeout(() => reject(new Error("timeout")), 5000));
    Promise.race([api("/admin-security/end", getToken, { method: "POST", body: "{}" }), timeout])
      .then(() => signOut().then(() => navigate("/sign-in", { replace: true })))
      .catch(() => signOut().then(() => setWarn("signed-out"), () => setWarn("failed")));
  }, [signOut, navigate, getToken]);
  if (warn === "failed") return (
    <div className="notice" data-testid="signout-failed">
      <h2>Sign-out could not be completed</h2>
      <p>You may still be signed in on this device. Check your connection, then try again. On a shared device, close the browser when you are done.</p>
      <button onClick={() => window.location.reload()} data-testid="signout-retry-button">Try again</button>
    </div>
  );
  if (warn) return (
    <div className="notice" data-testid="signout-warning">
      <h2>You are signed out</h2>
      <p>The server could not confirm that your administrator session ended. It cannot be used without your sign-in and expires on its own. Sign in again and sign out to make sure.</p>
      <a href="/sign-in" data-testid="signout-continue-link">Continue to sign in</a>
    </div>
  );
  return <p className="notice" data-testid="signing-out-message">Signing out…</p>;
}

// Lift all internal routes out of the Studio iframe, never out of the Emergent preview.
function App() {
  const [insideStudio] = useState(() => {
    try {
      return window.parent !== window &&
        window.parent.document.querySelector('[data-testid="studio-frame"]')?.contentWindow === window;
    } catch { return false; }
  });
  const [fallback, setFallback] = useState(false);
  useEffect(() => {
    if (!insideStudio) return;
    const timer = setTimeout(() => setFallback(true), 1500);
    try { window.parent.location.replace(window.location.href); }
    catch { setFallback(true); }
    return () => clearTimeout(timer);
  }, [insideStudio]);
  if (insideStudio && !fallback) return null;
  return (
    <BrowserRouter>
      <ClerkAuthProvider>
        {!insideStudio && <StagingBanner />}
        <Routes>
          <Route path="/" element={<StudioFrame />} />
          <Route path="/sign-in/*" element={<AuthPage><SignIn routing="path" path="/sign-in" /></AuthPage>} />
          <Route path="/sign-up/*" element={<AuthPage><SignUp routing="path" path="/sign-up" /></AuthPage>} />
          <Route path="/admin-security" element={<AdminSecurity />} />
          <Route path="/tenants" element={<Tenants api={api} />} />
          <Route path="/operations" element={<Operations api={api} />} />
          <Route path="/reviews" element={<Governance reviewsOnly />} />
          <Route path="/governance" element={<Governance />} />
          <Route path="/championship82" element={<Championship82 />} />
          <Route path="/signout-with-chatgpt" element={<SignOut />} />
          <Route path="/welcome" element={window.location.hash === "#manage" ? <Support /> : <Welcome />} />
          <Route path="/support" element={<Support />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </ClerkAuthProvider>
    </BrowserRouter>
  );
}

export default App;
