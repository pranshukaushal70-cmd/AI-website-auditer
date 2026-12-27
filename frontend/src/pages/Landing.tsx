import { lazy, Suspense, useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { precheckAuditUrl } from "../lib/url";

const IntelligenceOrb = lazy(() => import("../components/IntelligenceOrb").then((m) => ({ default: m.IntelligenceOrb })));

const capabilities = [
  { no: "01", tag: "GEO", title: "Be legible to AI discovery", copy: "Check crawl access, entity clarity, structured facts and source consistency across sampled pages." },
  { no: "02", tag: "AEO", title: "Make every answer count", copy: "Find unclear headings, missing answer-first content, and gaps between visible FAQs and structured data." },
  { no: "03", tag: "SEO", title: "Strengthen the foundations", copy: "Review robots directives, indexability, canonicals, redirects, metadata and sampled internal links." },
  { no: "04", tag: "TRUST", title: "Show the evidence", copy: "Inspect freshness, authorship, identity and credibility signals with confidence and source URLs." },
] as const;
const flow = ["Crawl", "Verify", "Specialists", "Prioritize", "Explain"] as const;

export function Landing() {
  const navigate = useNavigate();
  const root = useRef<HTMLDivElement>(null);
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const reducedMotion = typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!root.current || typeof IntersectionObserver !== "function" || reducedMotion) return;
    const sections = root.current.querySelectorAll(".landing-section, .landing-cta");
    const observer = new IntersectionObserver((entries) => entries.forEach((entry) => {
      if (entry.isIntersecting) { entry.target.classList.add("is-visible"); observer.unobserve(entry.target); }
    }), { rootMargin: "0px 0px -40px 0px", threshold: 0.08 });
    sections.forEach((section) => observer.observe(section));
    root.current.classList.add("has-reveal");
    return () => observer.disconnect();
  }, []);

  function submit(event: FormEvent) {
    event.preventDefault();
    const result = precheckAuditUrl(url);
    if (!result.ok) { setError(result.message); return; }
    setError("");
    navigate(`/audits/new?url=${encodeURIComponent(result.url)}`);
  }

  return <div className="landing-page" ref={root}>
    <section className="hero hero-premium" aria-labelledby="hero-title">
      <div className="hero-copy">
        <div className="hero-kicker"><span className="pulse-dot" /> THE INTELLIGENCE LAYER FOR THE OPEN WEB</div>
        <h1 id="hero-title">Make your website<br /><span className="gradient-text">AI-ready.</span></h1>
        <p className="lead">An evidence-first audit for the way people discover brands now. Understand what AI systems can access, answer and trust — then see what to improve.</p>
        <form className="hero-url" onSubmit={submit} noValidate>
          <label className="sr-only" htmlFor="hero-site">Website URL</label>
          <span className="hero-url-icon" aria-hidden="true">↗</span>
          <input id="hero-site" type="text" inputMode="url" placeholder="Enter your website URL" value={url} onChange={(event) => { setUrl(event.target.value); if (error) setError(""); }}
            aria-invalid={Boolean(error)} aria-describedby={error ? "hero-url-error" : "hero-url-note"} />
          <button type="submit">Analyze site <span aria-hidden="true">→</span></button>
        </form>
        {error ? <p id="hero-url-error" className="field-error" role="alert">{error}</p> :
          <p id="hero-url-note" className="hero-note">Read-only · robots-aware · up to six representative pages</p>}
        <div className="hero-actions"><Link to="/dashboard">Explore dashboard <span aria-hidden="true">↗</span></Link><a href="#how-it-works">How it works ↓</a></div>
      </div>
      <div className="orb-stage">
        <div className="orb-overline">ANALYSIS / VISUAL MODEL</div>
        <Suspense fallback={<div className="orb-fallback" aria-hidden="true" />}><IntelligenceOrb /></Suspense>
        <div className="orb-caption"><span className="orb-caption-line" /><span>Signals become evidence.<br />Evidence becomes action.</span></div>
      </div>
    </section>

    <section className="landing-strip" aria-label="Platform capabilities">
      <span>BUILT FOR CLARITY</span><span>GEO INTELLIGENCE</span><span>AEO READINESS</span><span>TECHNICAL SEO</span><span>EVIDENCE-LED AI</span>
    </section>

    <section className="landing-section" id="capabilities">
      <div className="section-heading"><div><div className="eyebrow">THE AUDIT FRAMEWORK</div><h2>See the whole picture.<br /><span className="muted">Then act on what matters.</span></h2></div>
        <p>Four complementary views reveal the conditions behind discoverability, answerability and trust. Every finding stays tied to observed evidence.</p></div>
      <div className="capability-grid">{capabilities.map((cap) => <article className="capability-card" key={cap.no}>
        <div className="capability-top"><span>{cap.no} / 04</span><span className="capability-icon" aria-hidden="true">✳</span></div>
        <div className="capability-tag">{cap.tag}</div><h3>{cap.title}</h3><p>{cap.copy}</p>
      </article>)}</div>
    </section>

    <section className="landing-section flow-section" id="how-it-works">
      <div className="section-heading"><div><div className="eyebrow">FROM URL TO ROADMAP</div><h2>Intelligence, with receipts.</h2></div>
        <p>The deterministic audit engine collects the signals. Specialist agents turn verified checks into prioritized actions without inventing findings.</p></div>
      <div className="flow-grid">{flow.map((name, index) => <div className="flow-node" key={name}><span className="flow-index">0{index + 1}</span><strong>{name}</strong><span className="flow-arrow" aria-hidden="true">{index < flow.length - 1 ? "→" : "✓"}</span></div>)}</div>
      <div className="landing-split"><div><div className="eyebrow">SPECIALIST AGENTS</div><h3>One report. Multiple lenses.</h3><p>Technical SEO, GEO, AEO, content quality, trust and accessibility specialists read the same verified audit evidence. A recommendation agent and report composer organize the next steps.</p></div>
        <div className="agent-tags"><span>TECHNICAL SEO</span><span>GEO</span><span>AEO</span><span>CONTENT QUALITY</span><span>TRUST</span><span>ACCESSIBILITY</span></div></div>
    </section>

    <section className="landing-cta"><div className="eyebrow">READY TO SEE CLEARLY?</div><h2>Know where your site stands.</h2><p>Start with a bounded audit. Finish with an evidence-linked action plan.</p><Link className="btn btn-primary" to="/audits/new">Start an audit <span aria-hidden="true">→</span></Link></section>
    <p className="landing-disclaimer">The readiness index is an internal diagnostic, not an Adobe score or a prediction of search ranking or AI citations. Browser rendering is disabled in this local platform for network safety.</p>
  </div>;
}
