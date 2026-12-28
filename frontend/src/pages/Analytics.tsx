import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, hasReport, type Audit, type Timeline, type TimelinePoint } from "../api";
import { EmptyState, ErrorPanel, PageSkeleton } from "../components/ui";

const categories: Record<string, string> = { readiness: "Readiness", geo: "GEO", aeo: "AEO", technical_seo: "SEO",
  content_quality: "Content", trust_credibility: "Trust", accessibility: "Accessibility" };

function Trend({ points, metric }: { points: TimelinePoint[]; metric: string }) {
  const value = (point: TimelinePoint) => metric === "readiness" ? point.readiness : point.categories[metric];
  const x = (i: number) => 42 + i * (500 / Math.max(1, points.length - 1));
  const y = (score: number) => 205 - score * 1.65;
  const groups: string[][] = [];
  points.forEach((point, i) => {
    const score = value(point);
    if (score == null) { groups.push([]); return; }
    if (!groups.length || point.comparable_to_previous === false) groups.push([]);
    groups[groups.length - 1]!.push(`${x(i)},${y(score)}`);
  });
  return <svg className="trend-chart" viewBox="0 0 590 240" role="img" aria-label={`${categories[metric] ?? metric} trend. Exact values follow in the table.`}>
    {[0, 50, 100].map(n => <g key={n}><line x1="42" x2="550" y1={y(n)} y2={y(n)} stroke="var(--line-strong)" />
      <text x="34" y={y(n) + 4} fill="var(--muted)" textAnchor="end" fontSize="10">{n}</text></g>)}
    {groups.filter(g => g.length > 1).map((group, i) => <polyline key={i} points={group.join(" ")} fill="none" stroke="var(--accent)" strokeWidth="3" />)}
    {points.map((point, i) => { const score = value(point); return score == null ? null : <circle key={point.audit_id} cx={x(i)} cy={y(score)} r="5" fill="var(--accent)">
      <title>{point.at.slice(0, 10)}: {score}/100{point.comparable_to_previous === false ? " · method or scope break" : ""}</title></circle>; })}
  </svg>;
}

export function Analytics() {
  const [audits, setAudits] = useState<Audit[] | null>(null);
  const [host, setHost] = useState(""); const [start, setStart] = useState(""); const [end, setEnd] = useState("");
  const [metric, setMetric] = useState("readiness"); const [timeline, setTimeline] = useState<Timeline | null>(null);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => { api.listAudits({ limit: 100 }).then(result => { setAudits(result.items); const first = result.items.find(hasReport);
    if (first) setHost(first.host); }).catch(setError); }, []);
  useEffect(() => { if (!host) return; let live = true; setTimeline(null);
    api.timeline(host, start, end).then(result => { if (live) { setTimeline(result); setError(null); } }).catch(err => { if (live) setError(err); });
    return () => { live = false; }; }, [host, start, end]);
  const hosts = [...new Set((audits ?? []).filter(hasReport).map(a => a.host))].sort();
  return <div className="stack"><div><div className="eyebrow">HISTORICAL ANALYTICS</div><h1>Track meaningful change.</h1>
    <p className="muted">Timelines come from stored audits. A changed engine, scoring method or crawl scope breaks the trend line.</p></div>
    {error !== null && <ErrorPanel error={error} title="Could not load analytics" />}
    {!audits ? <PageSkeleton label="Loading audit history" /> : !hosts.length ? <EmptyState title="No report history yet">Complete an audit to see a timeline.</EmptyState> : <>
      <div className="panel analytics-filters"><label className="field">Website<select className="input" value={host} onChange={e => setHost(e.target.value)}>
        {hosts.map(name => <option key={name} value={name}>{name}</option>)}</select></label>
        <label className="field">From<input className="input" type="date" value={start} max={end || undefined} onChange={e => setStart(e.target.value)} /></label>
        <label className="field">To<input className="input" type="date" value={end} min={start || undefined} onChange={e => setEnd(e.target.value)} /></label>
        <label className="field">Metric<select className="input" value={metric} onChange={e => setMetric(e.target.value)}>
          {Object.entries(categories).map(([key, name]) => <option key={key} value={key}>{name}</option>)}</select></label></div>
      {!timeline ? <PageSkeleton label="Loading timeline" /> : !timeline.count ? <EmptyState title="No audits in this range">Adjust the dates or run another audit.</EmptyState> :
        <section className="panel"><div className="panel-title"><div><div className="eyebrow">{timeline.count} STORED REPORTS</div><h2>{host} timeline</h2></div>
          <div className="row"><a className="btn" href={api.timelineExportUrl(host, "csv", start, end)}>Export CSV</a>
            <a className="btn" href={api.timelineExportUrl(host, "pdf", start, end)}>Export PDF</a></div></div>
          <p className="small muted">{timeline.note}</p><Trend points={timeline.points} metric={metric} />
          <div className="table-wrap"><table><thead><tr><th>Audit</th><th>Readiness</th><th>{categories[metric]}</th><th>Coverage</th><th>Issues (new / resolved / recurring)</th><th>Trend</th></tr></thead>
            <tbody>{timeline.points.map(point => <tr key={point.audit_id}><td><Link to={`/audits/${point.audit_id}`}>{point.at.slice(0, 10)}</Link></td>
              <td>{point.readiness ?? "Unassessed"}</td><td>{metric === "readiness" ? point.readiness ?? "Unassessed" : point.categories[metric] ?? "Unassessed"}</td>
              <td>{point.coverage.observed} observed · {point.coverage.unavailable} unavailable</td>
              <td>{point.change ? `${point.change.new} / ${point.change.resolved} / ${point.change.recurring}` : "First run"}</td>
              <td>{point.comparable_to_previous === false ? "Method/scope break" : point.change?.readiness_delta ?? "—"}</td></tr>)}</tbody></table></div>
          {timeline.points.flatMap(point => point.caveats.map((caveat, i) => <p className="small muted" key={`${point.audit_id}-${i}`}>{point.at.slice(0, 10)}: {caveat}</p>))}
        </section>}
    </>}
  </div>;
}
