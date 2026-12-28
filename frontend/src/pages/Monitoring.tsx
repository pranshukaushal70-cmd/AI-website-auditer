import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, isActive, type Audit, type WatchedSite } from "../api";
import { EmptyState, ErrorPanel, PageSkeleton } from "../components/ui";

export function Monitoring() {
  const [sites, setSites] = useState<WatchedSite[] | null>(null);
  const [audits, setAudits] = useState<Audit[]>([]);
  const [url, setUrl] = useState(""); const [frequency, setFrequency] = useState<WatchedSite["frequency"]>("weekly");
  const [busy, setBusy] = useState(""); const [error, setError] = useState<unknown>(null);
  function refresh() { Promise.all([api.watchlist(), api.listAudits({ limit: 100 })]).then(([a, b]) => {
    setSites(a.items); setAudits(b.items); setError(null);
  }).catch(setError); }
  useEffect(() => { refresh(); const timer = window.setInterval(refresh, 10000); return () => clearInterval(timer); }, []);
  async function add(event: FormEvent) {
    event.preventDefault(); setBusy("add"); setError(null);
    try { await api.addWatch(url, frequency); setUrl(""); refresh(); }
    catch (err) { setError(err); } finally { setBusy(""); }
  }
  async function action(id: string, call: () => Promise<unknown>) {
    setBusy(id); setError(null);
    try { await call(); refresh(); }
    catch (err) { setError(err); } finally { setBusy(""); }
  }
  return <div className="stack"><div><div className="eyebrow">WEBSITE MONITORING</div><h1>Keep watch on real changes.</h1>
    <p className="muted">Schedules run only while this local application is running. Every run uses the same bounded, robots-aware engine and its safety limits.</p></div>
    {error !== null && <ErrorPanel error={error} title="Monitoring request failed" />}
    <form className="panel competitor-add" onSubmit={add}><h2>Add a website to monitor</h2>
      <label className="field">Public website URL<input className="input" type="url" required value={url} onChange={e => setUrl(e.target.value)} /></label>
      <label className="field">Frequency<select className="input" value={frequency} onChange={e => setFrequency(e.target.value as WatchedSite["frequency"])}>
        <option value="daily">Daily</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option></select></label>
      <button className="btn btn-primary" disabled={Boolean(busy)}>Add watch</button></form>
    {!sites ? <PageSkeleton label="Loading watchlist" /> : sites.length === 0 ? <EmptyState title="Your watchlist is empty">Add a site to schedule recurring audits.</EmptyState> :
      <div className="grid grid-2">{sites.map(site => { const latest = audits.find(a => a.id === site.last_audit_id);
        const running = latest && isActive(latest.status);
        return <article key={site.id} className="panel monitor-site"><div className="eyebrow">{site.enabled ? "MONITORING ON" : "PAUSED"}</div>
          <h2>{site.host}</h2><p className="small muted break">{site.url}</p>
          <div className="grid grid-2"><label className="field">Frequency<select className="input" value={site.frequency}
            onChange={e => void action(site.id, () => api.updateWatch(site.id, e.target.value as WatchedSite["frequency"], Boolean(site.enabled)))}>
            <option value="daily">Daily</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option></select></label>
            <div><span className="small muted">Next due</span><p>{site.enabled ? site.next_due_at.replace("T", " ").slice(0, 16) + " UTC" : "Paused"}</p></div></div>
          <p className="small muted">{latest ? <>Last run: <Link to={`/audits/${latest.id}`}>{latest.status} · {latest.created_at.slice(0, 10)}</Link></> : "No monitoring audit yet."}</p>
          {site.last_error && <p className="small notice notice-error">Last scheduling error: {site.last_error}</p>}
          <div className="row monitor-actions"><button className="btn btn-primary" disabled={Boolean(busy)} onClick={() => void action(site.id, () => api.runWatch(site.id))}>Run now</button>
            {running && <button className="btn" disabled={Boolean(busy)} onClick={() => void action(site.id, () => api.cancelWatch(site.id))}>Cancel run</button>}
            <button className="btn" disabled={Boolean(busy)} onClick={() => void action(site.id, () => api.updateWatch(site.id, site.frequency, !site.enabled))}>{site.enabled ? "Pause" : "Resume"}</button>
            <button className="btn" disabled={Boolean(busy)} onClick={() => void action(site.id, () => api.removeWatch(site.id))}>Remove</button></div>
        </article>; })}</div>}
    <p className="small muted">Monitoring alerts appear in the <Link to="/notifications">notification center</Link>. Audits that fail or collect partial evidence are labelled as such.</p>
  </div>;
}
