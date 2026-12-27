import { useEffect, useState, type FormEvent } from "react";
import { api, type AgentAnalysis, type AssistantAnswer, type Severity } from "../api";

const labels: Record<string, string> = {
  critical_fixes: "Critical fixes", quick_wins: "Quick wins", short_term: "Short term", long_term: "Long term",
};

export function AgentPanel({ auditId }: { auditId: string }) {
  const [analysis, setAnalysis] = useState<AgentAnalysis | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [severity, setSeverity] = useState<Severity | "all">("all");
  const [confidence, setConfidence] = useState(0);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<AssistantAnswer | null>(null);

  useEffect(() => {
    let live = true;
    setAnalysis(null);
    api.recommendations(auditId).then((result) => { if (live) setAnalysis(result); })
      .catch((err: Error) => { if (live) setError(err.message); });
    return () => { live = false; };
  }, [auditId]);

  async function enhance() {
    setBusy(true); setError("");
    try { setAnalysis(await api.enhanceRecommendations(auditId)); }
    catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }

  async function ask(event: FormEvent) {
    event.preventDefault();
    setBusy(true); setError(""); setAnswer(null);
    try { setAnswer(await api.askAssistant(auditId, question)); }
    catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }

  return <section className="panel stack" aria-labelledby="agent-heading">
    <div className="panel-title"><h2 id="agent-heading">Evidence-grounded action plan</h2>
      <span className="small muted">{analysis ? `${analysis.progress.completed}/${analysis.progress.total} agents complete` : "Loading agents…"}</span></div>
    {error && <p role="alert" className="notice notice-error">{error}</p>}
    {analysis && <>
      <p className="small muted">{analysis.evidence_note} Provider: {analysis.provider}.</p>
      <div className="row">
        <label>Severity <select className="input" value={severity} onChange={(e) => setSeverity(e.target.value as Severity | "all")}>
          <option value="all">All</option><option value="critical">Critical</option><option value="high">High</option><option value="medium">Medium</option>
        </select></label>
        <label>Minimum confidence <select className="input" value={confidence} onChange={(e) => setConfidence(Number(e.target.value))}>
          <option value={0}>All</option><option value={0.7}>70%</option><option value={0.9}>90%</option>
        </select></label>
        <button className="btn" type="button" onClick={enhance} disabled={busy}>Enhance steps with configured AI</button>
      </div>
      {Object.entries(analysis.action_plan.groups).map(([key, items]) => <div key={key}>
        <h3>{labels[key] ?? key} ({items.length})</h3>
        <p className="small muted">{analysis.action_plan.note}</p>
        {items.filter((item) => analysis.recommendations.some((r) => r.id === item.recommendation_id &&
          (severity === "all" || r.severity === severity) && r.confidence >= confidence)).map((item) => {
          const rec = analysis.recommendations.find((r) => r.id === item.recommendation_id)!;
          return <details key={rec.id} className="section"><summary>{rec.issue} · {rec.severity} · {Math.round(rec.confidence * 100)}% confidence</summary>
            <p>{rec.evidence}</p><p>Source: <a href={rec.source_url} target="_blank" rel="noopener noreferrer">{rec.source_url}</a></p>
            <p>Expected benefit: {rec.expected_benefit}</p><p>Difficulty: {rec.implementation_difficulty}; effort: {rec.estimated_effort}</p>
            <ol>{rec.implementation_steps.map((step, i) => <li key={i}>{step}</li>)}</ol>
            {rec.example && <pre className="break">{rec.example}</pre>}
            <p>Verify: {rec.verification_method}</p>
            {rec.ai_generated_steps && <p className="small muted">AI proposed steps; review before implementation.</p>}
          </details>;
        })}
      </div>)}
      {analysis.recommendations.length === 0 && <p>No verified failed checks with sufficient evidence. Review audit coverage.</p>}
    </>}
    <form onSubmit={ask} className="stack"><h3>Ask about this audit</h3>
      <label htmlFor="audit-question">Question</label><input id="audit-question" className="input" value={question} maxLength={500}
        onChange={(e) => setQuestion(e.target.value)} placeholder="Which issues should I fix first?" />
      <button className="btn" disabled={busy || question.trim().length < 3}>Ask assistant</button>
      {answer && <div aria-live="polite"><p>{answer.answer}</p><p className="small muted">Check references: {answer.citations.join(", ") || "none"}</p></div>}
    </form>
  </section>;
}
