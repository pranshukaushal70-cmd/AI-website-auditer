import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, type AuthSession, type AuthUser } from "../api";

export function Identity({ mode, onAuthenticated }: { mode: "login" | "register"; onAuthenticated: (session: AuthSession) => void }) {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const session = mode === "login" ? await api.login(email, password) : await api.register(email, name, password);
      onAuthenticated(session);
      const next = params.get("next");
      navigate(next?.startsWith("/") && !next.startsWith("//") ? next : "/dashboard", { replace: true });
    } catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }
  return <div className="identity-wrap"><form className="panel identity-card" onSubmit={submit}>
    <div className="eyebrow">YOUR PRIVATE WORKSPACE</div><h1>{mode === "login" ? "Welcome back." : "Create your workspace."}</h1>
    <p className="muted">{mode === "login" ? "Sign in to view your audits and reports." : "Your audits and reports are visible only to your account."}</p>
    {mode === "register" && <label className="field">Display name<input className="input" autoComplete="name" required maxLength={100} value={name} onChange={e => setName(e.target.value)} /></label>}
    <label className="field">Email<input className="input" type="email" autoComplete="email" required maxLength={254} value={email} onChange={e => setEmail(e.target.value)} /></label>
    <label className="field">Password<input className="input" type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} required
      minLength={mode === "register" ? 12 : 1} maxLength={128} value={password} onChange={e => setPassword(e.target.value)} /></label>
    {mode === "register" && <p className="small muted">Use at least 12 characters. Password recovery is not configured for this local installation.</p>}
    {error && <p role="alert" className="notice notice-error">{error}</p>}
    <button className="btn btn-primary" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create account"}</button>
    <p className="small muted">{mode === "login" ? <>New here? <Link to="/register">Create an account</Link></> : <>Already registered? <Link to="/login">Sign in</Link></>}</p>
  </form></div>;
}

export function Profile({ user, onUser, onSignedOut }: { user: AuthUser; onUser: (user: AuthUser) => void; onSignedOut: () => void }) {
  const [name, setName] = useState(user.display_name);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  async function saveName(event: FormEvent) {
    event.preventDefault(); setError(""); setMessage("");
    try { onUser(await api.updateProfile(name)); setMessage("Profile saved."); }
    catch (err) { setError((err as Error).message); }
  }
  async function savePassword(event: FormEvent) {
    event.preventDefault(); setError(""); setMessage("");
    try { await api.changePassword(current, next); onSignedOut(); }
    catch (err) { setError((err as Error).message); }
  }
  return <div className="stack profile-page"><div><div className="eyebrow">ACCOUNT SETTINGS</div><h1>Profile</h1><p className="muted">{user.email}</p></div>
    {message && <p role="status" className="notice">{message}</p>}{error && <p role="alert" className="notice notice-error">{error}</p>}
    <div className="grid grid-2"><form className="panel identity-card" onSubmit={saveName}><h2>Profile details</h2>
      <label className="field">Display name<input className="input" required maxLength={100} value={name} onChange={e => setName(e.target.value)} /></label>
      <button className="btn btn-primary">Save profile</button></form>
    <form className="panel identity-card" onSubmit={savePassword}><h2>Change password</h2>
      <label className="field">Current password<input className="input" type="password" autoComplete="current-password" required value={current} onChange={e => setCurrent(e.target.value)} /></label>
      <label className="field">New password<input className="input" type="password" autoComplete="new-password" minLength={12} maxLength={128} required value={next} onChange={e => setNext(e.target.value)} /></label>
      <p className="small muted">Changing your password signs out all sessions.</p><button className="btn">Change password</button></form></div>
  </div>;
}
