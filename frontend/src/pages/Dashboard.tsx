import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, hasReport, type Audit, type Intelligence } from "../api";
import { Bar, EmptyState, ErrorPanel, NewAuditLink, PageSkeleton, StatusBadge } from "../components/ui";
import { ScoreGauge } from "../components/ScoreGauge";
import { formatDateTime } from "../lib/format";

/** Latest completed/partial run per host, computed from the stored audit list. */
export function latestPerHost(audits: Audit[]): Audit[] {
  const seen = new Map<string, Audit>();
  for (const a of audits) {
    if (!hasReport(a)) continue;
    const prev = seen.get(a.host);
    if (!prev || a.created_at > prev.created_at) seen.set(a.host, a);
  }
  return [...seen.values()].sort((a, b) => (a.readiness_score ?? 0) - (b.readiness_score ?? 0));
}

export function Dashboard() {
  const [audits, setAudits] = useState<Audit[] | null>(null);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<unknown>(null);
  const [intelligence, setIntelligence] = useState<Intelligence | null>(null);

  useEffect(() => {
    api.listAudits({ limit: 100 }).then((r) => { setAudits(r.items); setTotal(r.total); }).catch(setError);
  }, []);

  useEffect(() => {
    const latest = audits?.find(hasReport);
    if (!latest) return;
    let live = true;
    api.intelligence(latest.id).then((result) => { if (live) setIntelligence(result); }).catch(() => { if (live) setIntelligence(null); });
    return () => { live = false; };
  }, [audits]);

  if (error) return <ErrorPanel error={error} title="Could not load the dashboard" />;
  if (!audits) return <PageSkeleton label="Loading dashboard" />;
  if (audits.length === 0) {
    return <EmptyState title="No audits yet" action={<NewAuditLink label="Run the first audit" />}>
      The dashboard summarises stored audits. Nothing is shown until a real audit has run.
    </EmptyState>;
  }

  const latest = latestPerHost(audits);
  const withReport = audits.filter(hasReport);
  const failedish = audits.filter((a) => ["failed", "timed_out", "interrupted"].includes(a.status)).length;
  const partial = audits.filter((a) => a.status === "partial").length;
  const sev = latest.reduce((acc, a) => ({ critical: acc.critical + (a.critical_count ?? 0), high: acc.high + (a.high_count ?? 0),
    medium: acc.medium + (a.medium_count ?? 0) }), { critical: 0, high: 0, medium: 0 });
  const sevMax = Math.max(1, sev.critical, sev.high, sev.medium);
  const focus = audits.find(hasReport);

  return (
    <div className="stack">
      <div className="row"><h1>Dashboard</h1><span className="spacer" /><NewAuditLink /></div>
      <p className="small muted">
        Computed from the {audits.length} most recent stored audits{total > audits.length ? ` (of ${total})` : ""}.
      </p>
      <div className="grid grid-4">
        <Stat label="Audits stored" value={total} />
        <Stat label="With a report" value={withReport.length} />
        <Stat label="Partial" value={partial} />
        <Stat label="Failed / timed out / interrupted" value={failedish} />
      </div>
      {focus && <section className="panel dashboard-focus"><div className="panel-title"><div><div className="eyebrow">LATEST REPORT / {focus.host}</div><h2>Intelligence snapshot</h2></div><Link to={`/audits/${focus.id}`}>Open full report ↗</Link></div>
        <div className="dashboard-focus-grid"><div className="focus-overall"><ScoreGauge value={focus.readiness_score} label={`Readiness index for ${focus.host}`} />
          <p className="small muted">Internal readiness index · {focus.status === "partial" ? "partial audit" : "completed audit"}</p></div>
          <div className="focus-categories">{intelligence ? Object.entries(intelligence.categories).map(([name, category]) => <div className="focus-category" key={name}>
            <span>{({ geo: "GEO", aeo: "AEO", technical_seo: "SEO", content_quality: "Content", trust_credibility: "Trust", accessibility: "Accessibility" } as Record<string,string>)[name] ?? name}</span>
            <strong>{category.score === null ? "Not assessed" : `${Math.round(category.score)}/100`}</strong>
            <Bar value={category.score ?? 0} label={`${name}: ${category.score === null ? "not assessed" : category.score}`} />
          </div>) : <p className="muted small">Category diagnostics are loading or unavailable. Open the report for evidence coverage.</p>}</div></div>
      </section>}
      <div className="grid grid-2">
        <section className="panel">
          <div className="eyebrow">Open defects · latest run per site</div>
          <h2>{sev.critical + sev.high + sev.medium} across {latest.length} site{latest.length === 1 ? "" : "s"}</h2>
          <div className="sev-bars">
            {(["critical", "high", "medium"] as const).map((s) => (
              <div className="sev-bar" key={s}>
                <span>{s[0]!.toUpperCase() + s.slice(1)}</span>
                <Bar value={sev[s]} max={sevMax} tone={s} label={`${sev[s]} ${s}`} />
                <span className="num mono">{sev[s]}</span>
              </div>
            ))}
          </div>
        </section>
        <section className="panel">
          <div className="eyebrow">Readiness index · latest run per site, lowest first</div>
          {latest.length === 0 ? <p className="muted">No completed audits yet.</p> : latest.slice(0, 6).map((a) => (
            <div className="dimension" key={a.id}>
              <Link to={`/audits/${a.id}`} className="break">{a.host}</Link>
              <Bar value={a.readiness_score ?? 0} label={`${a.host}: ${a.readiness_score}`} />
              <span className="num mono">{a.readiness_score?.toFixed(0) ?? "—"}</span>
            </div>
          ))}
        </section>
      </div>
      <section className="panel">
        <div className="panel-title"><h2>Recent audits</h2><Link to="/history">Full history →</Link></div>
        <div className="table-wrap">
          <table className="dashboard-recent-table">
            <thead><tr><th>Site</th><th>Status</th><th>Started</th><th className="num">Readiness</th><th className="num">Defects</th></tr></thead>
            <tbody>
              {audits.slice(0, 8).map((a) => (
                <tr key={a.id}>
                  <td className="break" data-label="Site"><Link to={`/audits/${a.id}`}>{a.url}</Link></td>
                  <td data-label="Status"><StatusBadge status={a.status} /></td>
                  <td data-label="Started">{formatDateTime(a.created_at)}</td>
                  <td className="num mono" data-label="Readiness">{a.readiness_score?.toFixed(1) ?? "—"}</td>
                  <td className="num mono" data-label="Defects">{a.total_findings ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return <div className="panel"><div className="eyebrow">{label}</div><div className="score-value">{value}</div></div>;
}
