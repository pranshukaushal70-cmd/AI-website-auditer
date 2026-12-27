import { Fragment, useId, useMemo, useState } from "react";
import type { Category, Finding, Severity } from "../api";
import { CATEGORY_LABEL, hostPath, safeHref } from "../lib/format";
import { Bar, SeverityBadge } from "./ui";

export function filterFindings(findings: Finding[], opts: { query: string; category: Category | ""; severity: Severity | ""; showProactive: boolean }): Finding[] {
  const q = opts.query.trim().toLowerCase();
  return findings.filter((f) => {
    if (!opts.showProactive && f.proactive) return false;
    if (opts.category && f.category !== opts.category) return false;
    if (opts.severity && (f.proactive || f.severity !== opts.severity)) return false;
    if (!q) return true;
    return f.title.toLowerCase().includes(q) || f.evidence.toLowerCase().includes(q) ||
      f.affected_pages.some((p) => p.toLowerCase().includes(q));
  });
}

type Sort = "priority" | "severity" | "confidence";
const severityRank = { critical: 0, high: 1, medium: 2 };
export function sortFindings(findings: Finding[], sort: Sort): Finding[] {
  return [...findings].sort((a, b) => {
    if (sort === "confidence") return b.confidence - a.confidence || a.id - b.id;
    if (sort === "severity") return severityRank[a.severity] - severityRank[b.severity] || a.id - b.id;
    return (a.priority?.rank ?? Number.MAX_SAFE_INTEGER) - (b.priority?.rank ?? Number.MAX_SAFE_INTEGER) || a.id - b.id;
  });
}

export function FindingsExplorer({ findings }: { findings: Finding[] }) {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<Category | "">("");
  const [severity, setSeverity] = useState<Severity | "">("");
  const [showProactive, setShowProactive] = useState(true);
  const [sort, setSort] = useState<Sort>("priority");
  const ids = { q: useId(), c: useId(), s: useId(), sort: useId() };
  const visible = useMemo(() => sortFindings(filterFindings(findings, { query, category, severity, showProactive }), sort),
    [findings, query, category, severity, showProactive, sort]);

  return <section aria-labelledby="findings-heading">
    <div className="panel-title"><div><div className="eyebrow">AUDIT EVIDENCE</div><h2 id="findings-heading">Prioritised findings</h2></div>
      <span className="muted small" aria-live="polite">Showing {visible.length} of {findings.length}</span></div>
    <div className="filters">
      <div className="field"><label htmlFor={ids.q}>Search</label><input id={ids.q} className="input" type="search" placeholder="Title, evidence, or page URL" value={query} onChange={(event) => setQuery(event.target.value)} /></div>
      <div className="field"><label htmlFor={ids.c}>Category</label><select id={ids.c} className="input" value={category} onChange={(event) => setCategory(event.target.value as Category | "")}>
        <option value="">All categories</option>{(Object.keys(CATEGORY_LABEL) as Category[]).map((c) => <option key={c} value={c}>{CATEGORY_LABEL[c]}</option>)}</select></div>
      <div className="field"><label htmlFor={ids.s}>Severity</label><select id={ids.s} className="input" value={severity} onChange={(event) => setSeverity(event.target.value as Severity | "")}>
        <option value="">All severities</option><option value="critical">Critical</option><option value="high">High</option><option value="medium">Medium</option></select></div>
      <label className="toggle"><input type="checkbox" checked={showProactive} onChange={(event) => setShowProactive(event.target.checked)} /> Show suggestions</label>
    </div>
    <div className="findings-sort"><label htmlFor={ids.sort}>Sort by</label><select id={ids.sort} className="input" value={sort} onChange={(event) => setSort(event.target.value as Sort)}>
      <option value="priority">Recommended priority</option><option value="severity">Severity</option><option value="confidence">Confidence</option></select></div>
    {visible.length === 0 ? <p className="empty">No findings match these filters.</p> :
      <div className="table-wrap findings-wrap"><table className="findings-table"><caption className="sr-only">Audit findings. Expand a row for evidence, source pages and recommended fixes.</caption>
        <thead><tr><th>Rank</th><th>Finding</th><th>Category</th><th>Severity</th><th className="num">Confidence</th></tr></thead>
        <tbody>{visible.map((f) => <FindingRow key={f.id} finding={f} />)}</tbody>
      </table></div>}
  </section>;
}

function FindingRow({ finding: f }: { finding: Finding }) {
  const [open, setOpen] = useState(false);
  const bodyId = useId();
  const action = f.suggested_action;
  return <Fragment>
    <tr className="finding-row">
      <td className="mono" data-label="Rank">{f.priority ? `#${f.priority.rank}` : "—"}</td>
      <td data-label="Finding"><button className="finding-row-button" aria-expanded={open} aria-controls={bodyId} onClick={() => setOpen((value) => !value)}>
        <span className="finding-title">{f.title}</span><small>{f.finding_code} · {f.affected_pages.length} page{f.affected_pages.length === 1 ? "" : "s"}</small><span aria-hidden="true">{open ? "−" : "+"}</span>
      </button></td>
      <td data-label="Category">{CATEGORY_LABEL[f.category]}</td>
      <td data-label="Severity"><SeverityBadge severity={f.severity} proactive={f.proactive} /></td>
      <td className="num mono" data-label="Confidence">{Math.round(f.confidence * 100)}%</td>
    </tr>
    {open && <tr className="finding-detail-row"><td colSpan={5}><div className="finding-body" id={bodyId}>
      {f.proactive && <p className="small muted">This is a proactive suggestion, not a detected defect. It does not affect the readiness index or the ranking.</p>}
      <div><h4>Evidence (rule output)</h4><div className="evidence">{f.evidence}</div></div>
      <div><h4>Affected pages</h4><ul className="small break">{f.affected_pages.map((page) => <li key={page}>
        {safeHref(page) ? <a href={safeHref(page)} target="_blank" rel="noopener noreferrer nofollow">{hostPath(page)}</a> : page}</li>)}</ul></div>
      <div><h4>Recommended fix</h4><p>{action.summary}</p>{action.how_to_fix && action.how_to_fix !== action.summary && <pre className="fix">{action.how_to_fix}</pre>}</div>
      {f.priority && <div><h4>Why it ranks #{f.priority.rank} ({f.priority.model})</h4>
        <p className="small muted">Score = 100 × severity × confidence × reach × evidence × effort = <strong>{f.priority.score.toFixed(1)}</strong>. Each factor is between 0 and 1.</p>
        {f.priority.factors.map((factor) => <div className="factor" key={factor.name} title={factor.explanation}><span>{factor.name}</span><span className="mono">{factor.value.toFixed(2)}</span>
          <Bar value={factor.value} max={1} label={`${factor.name} ${factor.value.toFixed(2)}: ${factor.explanation}`} /></div>)}
        <ul className="small muted">{f.priority.factors.map((factor) => <li key={factor.name}><strong>{factor.name}</strong> ({String(factor.input)}): {factor.explanation}</li>)}</ul>
      </div>}
    </div></td></tr>}
  </Fragment>;
}
