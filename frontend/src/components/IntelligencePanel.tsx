import type { EngineReport, Intelligence } from "../api";

const LABELS: Record<string, string> = {
  geo: "GEO", aeo: "AEO", technical_seo: "Technical SEO", content_quality: "Content quality",
  trust_credibility: "Trust and credibility", accessibility: "Accessibility",
};

export function IntelligencePanel({ intelligence, report }: { intelligence: Intelligence; report: EngineReport }) {
  return (
    <section className="panel" aria-labelledby="intelligence-heading">
      <h2 id="intelligence-heading">Evidence-based intelligence</h2>
      <p className="small muted">{intelligence.method}</p>
      <p><strong>Overall diagnostic:</strong> {intelligence.overall === null ? "Not assessed" : `${intelligence.overall}/100`}</p>
      <p className="small">Evidence: {intelligence.evidence_coverage.observed} observed, {intelligence.evidence_coverage.unavailable} unavailable, {intelligence.evidence_coverage.inconclusive} inconclusive. Mean recorded confidence: {intelligence.evidence_coverage.mean_confidence ?? "not available"}.</p>
      <div className="grid grid-3">
        {Object.entries(intelligence.categories).map(([name, value]) => (
          <div className="panel" key={name}>
            <h3>{LABELS[name] ?? name}</h3>
            <strong>{value.score === null ? "Not assessed" : `${value.score}/100`}</strong>
            <p className="small muted">{value.checks_assessed}/{value.checks_expected} mapped checks observed</p>
            {value.unavailable.length > 0 && <p className="small">Unavailable: {value.unavailable.join(", ")}</p>}
            {value.inconclusive.length > 0 && <p className="small">Inconclusive: {value.inconclusive.join(", ")}</p>}
            {(value.missing_confidence?.length ?? 0) > 0 && <p className="small">Not scored without confidence: {value.missing_confidence!.join(", ")}</p>}
          </div>
        ))}
      </div>
      <details className="section">
        <summary>Check evidence and technical explanations ({report.checks?.length ?? 0})</summary>
        {(report.checks ?? []).map((check) => (
          <details className="panel small" key={check.id}>
            <summary>{check.id} — {check.status}{check.severity ? ` (${check.severity})` : ""}</summary>
            <p>{check.evidence || "No detail recorded."}</p>
            <p className="muted">Confidence: {check.confidence ?? "not assessed"}; recorded: {check.recorded_at}; provenance: {check.provenance.stage} / {check.provenance.method}</p>
            {check.source_urls.length > 0 && <p className="break">Source URLs: {check.source_urls.join(", ")}</p>}
          </details>
        ))}
      </details>
    </section>
  );
}
