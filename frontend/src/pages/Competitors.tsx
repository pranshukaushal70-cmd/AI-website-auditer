import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, hasReport, type Audit, type Competitor, type CompetitiveView } from "../api";
import { EmptyState, ErrorPanel, PageSkeleton } from "../components/ui";
import { safeHref } from "../lib/format";

const names: Record<string, string> = { geo: "GEO", aeo: "AEO", technical_seo: "Technical SEO", content_quality: "Content quality",
  trust_credibility: "Trust", accessibility: "Accessibility" };

function Radar({ view }: { view: CompetitiveView }) {
  const entries = Object.entries(view.categories);
  const complete = entries.every(([, value]) => value.base !== null && value.competitor !== null);
  const polygon = (side: "base" | "competitor") => entries.map(([, value], i) => {
    const angle = -Math.PI / 2 + i * Math.PI * 2 / entries.length;
    const radius = (value[side] ?? 0) / 100 * 108;
    return `${160 + Math.cos(angle) * radius},${150 + Math.sin(angle) * radius}`;
  }).join(" ");
  return <svg className="radar-chart" viewBox="0 0 320 300" role="img" aria-label="Category scores for your site and competitor. Exact values follow in the table.">
    {[36, 72, 108].map(r => <circle key={r} cx="160" cy="150" r={r} fill="none" stroke="var(--line-strong)" />)}
    {entries.map(([name], i) => { const a = -Math.PI / 2 + i * Math.PI * 2 / entries.length;
      return <g key={name}><line x1="160" y1="150" x2={160 + Math.cos(a) * 108} y2={150 + Math.sin(a) * 108} stroke="var(--line-strong)" />
        <text x={160 + Math.cos(a) * 132} y={150 + Math.sin(a) * 132} textAnchor="middle" fill="var(--muted)" fontSize="9">{names[name] ?? name}</text></g>; })}
    {complete && <><polygon points={polygon("competitor")} fill="rgba(172,151,255,.13)" stroke="var(--violet)" strokeWidth="2" />
      <polygon points={polygon("base")} fill="rgba(114,225,232,.14)" stroke="var(--accent)" strokeWidth="2" /></>}
    {!complete && <text x="160" y="150" textAnchor="middle" fill="var(--muted)" fontSize="11">Chart unavailable: unassessed category</text>}
  </svg>;
}

export function Competitors() {
  const [sites, setSites] = useState<Competitor[] | null>(null);
  const [audits, setAudits] = useState<Audit[]>([]);
  const [url, setUrl] = useState(""); const [label, setLabel] = useState("");
  const [base, setBase] = useState(""); const [target, setTarget] = useState("");
  const [view, setView] = useState<CompetitiveView | null>(null);
  const [error, setError] = useState<unknown>(null); const [busy, setBusy] = useState(false);
  function refresh() { Promise.all([api.competitors(), api.listAudits({ limit: 100 })])
    .then(([a, b]) => { setSites(a.items); setAudits(b.items); setError(null); }).catch(setError); }
  useEffect(refresh, []);
  async function add(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(null);
    try { await api.addCompetitor(url, label); setUrl(""); setLabel(""); refresh(); }
    catch (err) { setError(err); } finally { setBusy(false); }
  }
  async function run(id: string) {
    setBusy(true); setError(null);
    try { await api.auditCompetitor(id); refresh(); }
    catch (err) { setError(err); } finally { setBusy(false); }
  }
  async function remove(id: string) {
    setBusy(true); setError(null);
    try { await api.removeCompetitor(id); refresh(); }
    catch (err) { setError(err); } finally { setBusy(false); }
  }
  async function compare(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(null); setView(null);
    try { setView(await api.compareCompetitor(base, target)); }
    catch (err) { setError(err); } finally { setBusy(false); }
  }
  const baselines = audits.filter(a => hasReport(a) && !a.competitor_id);
  const competitorRuns = audits.filter(a => hasReport(a) && a.competitor_id);
  return <div className="stack">
    <div><div className="eyebrow">COMPETITOR INTELLIGENCE</div><h1>Compare what evidence shows.</h1>
      <p className="muted">Registered sites use the same bounded audit engine. Differences are shown only where both audits have usable evidence.</p></div>
    {error !== null && <ErrorPanel error={error} title="Competitor request failed" />}
    <form className="panel competitor-add" onSubmit={add}><h2>Add a competitor</h2>
      <label className="field">Public website URL<input className="input" type="url" required value={url} onChange={e => setUrl(e.target.value)} placeholder="https://competitor.example" /></label>
      <label className="field">Label<input className="input" maxLength={100} value={label} onChange={e => setLabel(e.target.value)} placeholder="Optional" /></label>
      <button className="btn btn-primary" disabled={busy}>Add site</button></form>
    {!sites ? <PageSkeleton label="Loading competitors" /> : sites.length === 0 ?
      <EmptyState title="No competitors yet">Add a public site you are permitted to audit.</EmptyState> :
      <div className="grid grid-2">{sites.map(site => <article className="panel competitor-site" key={site.id}>
        <div className="eyebrow">REGISTERED COMPETITOR</div><h2>{site.label}</h2><p className="break muted">{site.url}</p>
        <div className="row"><button className="btn btn-primary" disabled={busy} onClick={() => void run(site.id)}>Run comparable audit</button>
          <button className="btn" disabled={busy} onClick={() => void remove(site.id)}>Remove from list</button></div>
        {audits.filter(a => a.competitor_id === site.id).slice(0, 3).map(a => <p className="small" key={a.id}>
          <Link to={`/audits/${a.id}`}>{a.created_at.slice(0, 10)} · {a.status} · {a.readiness_score ?? "not assessed"}</Link></p>)}
      </article>)}</div>}
    <form className="panel comparison-form" onSubmit={compare}><div className="panel-title"><h2>Side-by-side comparison</h2><span className="small muted">Stored completed audits only</span></div>
      <div className="grid grid-2"><label className="field">Your site audit<select className="input" required value={base} onChange={e => setBase(e.target.value)}>
        <option value="">Choose an audit</option>{baselines.map(a => <option key={a.id} value={a.id}>{a.host} · {a.created_at.slice(0, 10)}</option>)}</select></label>
      <label className="field">Competitor audit<select className="input" required value={target} onChange={e => setTarget(e.target.value)}>
        <option value="">Choose an audit</option>{competitorRuns.map(a => <option key={a.id} value={a.id}>{a.host} · {a.created_at.slice(0, 10)}</option>)}</select></label></div>
      <button className="btn btn-primary" disabled={busy || !base || !target}>Compare reports</button>
      {(!baselines.length || !competitorRuns.length) && <p className="small muted">Run at least one audit of your site and one registered competitor to compare them.</p>}</form>
    {view && <section className="panel comparison-result"><div className="panel-title"><div><div className="eyebrow">{view.model}</div><h2>Competitive evidence</h2></div>
      <div className="row"><a className="btn" href={api.competitorExportUrl(base, target, "csv")}>Export CSV</a>
        <a className="btn" href={api.competitorExportUrl(base, target, "pdf")}>Export PDF</a></div></div>
      <p className="small muted">{view.note}</p>{view.caveats.map((c, i) => <p className="notice" key={i}>{c}</p>)}
      <div className="comparison-layout"><Radar view={view} /><div className="table-wrap"><table><thead><tr><th>Category</th><th>Your site</th><th>Competitor</th><th>Delta</th><th>Coverage</th></tr></thead>
        <tbody>{Object.entries(view.categories).map(([name, c]) => <tr key={name}><td>{names[name] ?? name}</td><td>{c.base ?? "Unassessed"}</td>
          <td>{c.competitor ?? "Unassessed"}</td><td>{c.delta ?? (c.delta === 0 ? "0" : "—")}</td>
          <td>{c.base_coverage ?? "—"} / {c.competitor_coverage ?? "—"}</td></tr>)}</tbody></table></div></div>
      <div className="grid grid-2">{(["observed_gaps", "observed_strengths"] as const).map(key => <div key={key}>
        <h3>{key === "observed_gaps" ? "Observed gaps" : "Observed strengths"}</h3>
        {view[key].length ? view[key].map(item => <article className="comparison-evidence" key={item.check_id}>
          <strong>{item.check_id}</strong><p>{item.evidence}</p><p className="small muted">{item.severity} · {Math.round(item.confidence * 100)}% confidence</p>
          {item.source_urls.map(source => safeHref(source) ? <a key={source} href={safeHref(source)} target="_blank" rel="noopener noreferrer nofollow">{source}</a> : <span key={source}>{source}</span>)}</article>) :
          <p className="muted small">No shared assessed check supports a difference.</p>}</div>)}</div>
    </section>}
  </div>;
}
