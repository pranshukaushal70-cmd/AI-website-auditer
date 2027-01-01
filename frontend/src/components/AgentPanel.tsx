import { useEffect, useState, type FormEvent } from "react";
import { api, type AgentAnalysis, type AssistantAnswer, type Severity } from "../api";
import { safeHref } from "../lib/format";
import { SafeMarkdown } from "./SafeMarkdown";

const labels: Record<string, string> = {
  critical_fixes: "Critical fixes", quick_wins: "Quick wins", short_term: "Short term", long_term: "Long term",
};
const agentLabels: Record<string, string> = {
  master_orchestrator: "Orchestrator", technical_seo: "Technical SEO", geo: "GEO intelligence", aeo: "AEO intelligence",
  content_quality: "Content quality", trust_credibility: "Trust & credibility", accessibility: "Accessibility",
  recommendation: "Recommendations", report_composer: "Report composer",
};
const suggestions = ["Why is my score low?", "Which issues should I fix first?", "How can I improve GEO readiness?", "Why was a check unavailable?"];
type Message = { role: "user" | "assistant"; content: string; citations?: string[]; provider?: string };

export function AgentPanel({ auditId }: { auditId: string }) {
  const [analysis, setAnalysis] = useState<AgentAnalysis | null>(null);
  const [error, setError] = useState("");
  const [enhancing, setEnhancing] = useState(false);
  const [asking, setAsking] = useState(false);
  const [severity, setSeverity] = useState<Severity | "all">("all");
  const [confidence, setConfidence] = useState(0);
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [feedback, setFeedback] = useState("");
  const latestAssistant = [...messages].reverse().find((message) => message.role === "assistant");

  useEffect(() => {
    let live = true;
    setAnalysis(null); setMessages([]); setError("");
    api.recommendations(auditId).then((result) => { if (live) setAnalysis(result); })
      .catch((err: Error) => { if (live) setError(err.message); });
    api.conversation(auditId).then((result) => { if (live) setMessages((current) => current.length ? current : result.items); })
      .catch(() => { /* A report can still be used if conversation history is unavailable. */ });
    return () => { live = false; };
  }, [auditId]);

  async function enhance() {
    setEnhancing(true); setError("");
    try { setAnalysis(await api.enhanceRecommendations(auditId)); }
    catch (err) { setError((err as Error).message); }
    finally { setEnhancing(false); }
  }

  async function askQuestion(prompt: string) {
    const trimmed = prompt.trim();
    if (trimmed.length < 3 || asking) return;
    setAsking(true); setError(""); setQuestion("");
    setMessages((current) => [...current, { role: "user", content: trimmed }]);
    try {
      const answer: AssistantAnswer = await api.askAssistant(auditId, trimmed);
      setMessages((current) => [...current, { role: "assistant", content: answer.answer, citations: answer.citations, provider: answer.provider }]);
    } catch (err) { setError((err as Error).message); }
    finally { setAsking(false); }
  }
  function ask(event: FormEvent) { event.preventDefault(); void askQuestion(question); }
  async function copy(text: string) {
    try { await navigator.clipboard.writeText(text); setFeedback("Response copied"); window.setTimeout(() => setFeedback(""), 2000); }
    catch { setFeedback("Clipboard unavailable"); }
  }

  return <section className="agent-section" aria-labelledby="agent-heading">
    <div className="section-heading agent-section-head"><div><div className="eyebrow">MULTI-AGENT INTELLIGENCE</div><h2 id="agent-heading">From evidence to action.</h2></div>
      <p>Recommendations are derived from verified failed checks in this completed audit. Estimates are labelled; unavailable checks are never treated as passes.</p></div>
    {error && <div role="alert" className="notice notice-error">{error}</div>}
    {!analysis ? <div className="page-skeleton" role="status" aria-label="Loading agent analysis"><div /><div /></div> : <>
      <div className="agent-flow panel"><div className="panel-title"><h3>Execution flow</h3><span className="small muted">{analysis.progress.completed}/{analysis.progress.total} agents complete</span></div>
        <div className="agent-flow-track"><span>Verified checks</span><span aria-hidden="true">→</span><span>Specialists</span><span aria-hidden="true">→</span><span>Action plan</span></div>
        <div className="agent-status-grid">{Object.entries(analysis.agent_status).map(([name, status]) => <div className="agent-status" key={name}>
          <span className="agent-status-symbol" aria-hidden="true">{status === "completed" ? "✓" : "·"}</span><span>{agentLabels[name] ?? name}</span><small>{status}</small>
        </div>)}</div>
      </div>
      <div className="panel action-plan"><div className="panel-title"><div><div className="eyebrow">PRIORITIZED ROADMAP</div><h3>What to fix next</h3></div>
        <span className="small muted">{analysis.recommendations.length} evidence-linked action{analysis.recommendations.length === 1 ? "" : "s"}</span></div>
        <p className="small muted">{analysis.evidence_note} {analysis.action_plan.note}</p>
        <div className="action-toolbar"><label className="field">Severity <select className="input" value={severity} onChange={(event) => setSeverity(event.target.value as Severity | "all")}>
          <option value="all">All severities</option><option value="critical">Critical</option><option value="high">High</option><option value="medium">Medium</option>
        </select></label><label className="field">Confidence <select className="input" value={confidence} onChange={(event) => setConfidence(Number(event.target.value))}>
          <option value={0}>Any confidence</option><option value={0.7}>70% and above</option><option value={0.9}>90% and above</option>
        </select></label><button className="btn" type="button" onClick={enhance} disabled={enhancing}>{enhancing ? "Enhancing…" : "Enhance steps with configured AI"}</button></div>
        <p className="small muted">Recommendation source: {analysis.provider === "deterministic" ? "deterministic fallback" : analysis.provider}. {analysis.token_usage && `Tokens: ${analysis.token_usage.input} in / ${analysis.token_usage.output} out.`}</p>
        {Object.entries(analysis.action_plan.groups).map(([key, items]) => {
          const visible = items.filter((item) => analysis.recommendations.some((rec) => rec.id === item.recommendation_id &&
            (severity === "all" || rec.severity === severity) && rec.confidence >= confidence));
          return <div className="roadmap-group" key={key}><h4>{labels[key] ?? key}<span>{visible.length}</span></h4>
            {visible.map((item) => { const rec = analysis.recommendations.find((entry) => entry.id === item.recommendation_id)!;
              return <details className="recommendation-card" key={rec.id}><summary><span className={`severity-rail severity-${rec.severity}`} />
                <span><strong>{rec.issue}</strong><small>{rec.category.replaceAll("_", " ")} · {rec.estimated_effort}</small></span>
                <span className={`badge badge-${rec.severity}`}>{rec.severity}</span><span className="rec-confidence">{Math.round(rec.confidence * 100)}%</span></summary>
                <div className="recommendation-detail"><p><strong>Observed evidence</strong><br />{rec.evidence}</p>
                  <p><strong>Source</strong><br />{safeHref(rec.source_url) ? <a href={safeHref(rec.source_url)} target="_blank" rel="noopener noreferrer nofollow">{rec.source_url}</a> : rec.source_url}</p>
                  <p><strong>Expected benefit</strong><br />{rec.expected_benefit}</p>
                  <p><strong>Difficulty</strong> {rec.implementation_difficulty} · <strong>Estimated effort</strong> {rec.estimated_effort}</p>
                  {rec.dependencies.length > 0 && <p><strong>Dependencies</strong> {rec.dependencies.join(", ")}</p>}
                  <strong>Implementation steps</strong><ol>{rec.implementation_steps.map((step, i) => <li key={i}>{step}</li>)}</ol>
                  {rec.example && <pre className="fix">{rec.example}</pre>}<p><strong>Verify</strong><br />{rec.verification_method}</p>
                  {rec.ai_generated_steps && <p className="small muted">AI-proposed steps · review before implementation</p>}
                </div>
              </details>;
            })}
          </div>;
        })}
        {analysis.recommendations.length === 0 && <p className="empty">No verified failed checks with sufficient evidence. Review audit coverage.</p>}
      </div>
    </>}
    <div className="panel assistant-panel" aria-labelledby="assistant-heading"><div className="panel-title"><div><div className="eyebrow">ASK YOUR REPORT</div><h3 id="assistant-heading">Audit assistant</h3></div>
      <span className="badge badge-info">{latestAssistant?.provider === "gemini" ? "Gemini-assisted" : "Deterministic"} · evidence-grounded</span></div>
      <p className="small muted">Conversation history is saved under this audit in your workspace. Responses cite check IDs from this report.</p>
      <div className="chat-suggestions" aria-label="Suggested questions">{suggestions.map((prompt) => <button key={prompt} type="button" onClick={() => void askQuestion(prompt)} disabled={asking}>{prompt}</button>)}</div>
      <div className="chat-transcript" role="log" aria-label="Audit conversation" aria-live="polite">
        {messages.length === 0 && <div className="chat-empty">Ask about a score, an unavailable check or what to fix first.</div>}
        {messages.map((message, index) => <div className={`chat-message chat-${message.role}`} key={index}>
          <div className="chat-avatar" aria-hidden="true">{message.role === "assistant" ? "✦" : "U"}</div><div className="chat-bubble">
            <div className="chat-label">{message.role === "assistant" ? `ASTRA / ${message.provider === "gemini" ? "GEMINI" : message.provider === "deterministic" ? "DETERMINISTIC" : "EVIDENCE-GROUNDED"}` : "YOU"}</div><SafeMarkdown text={message.content} />
            {message.citations && <div className="chat-citations">Evidence: {message.citations.length ? message.citations.map((id) => <a key={id} href={`#check-${id}`}>{id}</a>) : "none in this report"}</div>}
            {message.role === "assistant" && <button type="button" className="copy-response" onClick={() => void copy(message.content)}>Copy response</button>}
          </div></div>)}
        {asking && <div className="chat-message chat-assistant"><div className="chat-avatar" aria-hidden="true">✦</div><div className="chat-bubble"><span className="spinner" /> Reading report evidence…</div></div>}
      </div>
      <form className="chat-compose" onSubmit={ask}><label className="sr-only" htmlFor="audit-question">Question</label>
        <input id="audit-question" className="input" value={question} maxLength={500} onChange={(event) => setQuestion(event.target.value)} placeholder="Ask a question about this audit…" />
        <button className="btn btn-primary" disabled={asking || question.trim().length < 3}>Ask assistant <span aria-hidden="true">→</span></button></form>
      {feedback && <p role="status" className="small muted">{feedback}</p>}
    </div>
  </section>;
}
