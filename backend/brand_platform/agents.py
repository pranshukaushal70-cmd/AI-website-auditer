"""Bounded, evidence-grounded advisory agents over a completed deterministic report."""

from __future__ import annotations

from dataclasses import dataclass

from .intelligence import CATEGORY_CHECKS

AGENT_CHECKS = {
    "technical_seo": CATEGORY_CHECKS["technical_seo"],
    "geo": CATEGORY_CHECKS["geo"],
    "aeo": CATEGORY_CHECKS["aeo"],
    "content_quality": CATEGORY_CHECKS["content_quality"],
    "trust_credibility": CATEGORY_CHECKS["trust_credibility"],
    "accessibility": CATEGORY_CHECKS["accessibility"],
}
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2}
FIXES = {
    "technical.robots_txt": "Review the robots.txt rule for the affected URL and intended crawler.",
    "technical.crawler_block": "Restore public crawler access only if the page is intended to be indexed.",
    "technical.structured_data": "Add valid Schema.org JSON-LD that matches visible page facts.",
    "technical.faq_schema_check": "If the visible FAQ is eligible, add matching FAQPage JSON-LD.",
    "technical.viewport_check": "Add <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">.",
    "technical.broken_internal_links": "Update or remove the broken links and confirm each destination returns a useful page.",
    "technical.metadata_check": "Write a distinct page title and meta description for the affected page.",
    "technical.og_metadata": "Add og:title and og:description that accurately describe the page.",
    "technical.duplicate_content": "Consolidate exactly duplicated pages or give each page distinct useful content.",
    "technical.canonical_check": "Correct canonical declarations so they point to the intended page.",
    "technical.indexability_check": "Review noindex and other indexing directives against the page's publishing intent.",
    "technical.fact_parity": "Make visible facts and structured data agree after checking the source of truth.",
    "engagement.answerability": "Add a concise, factual answer near the relevant question heading.",
    "engagement.h1_audit": "Use a clear primary heading that reflects the page's topic.",
    "engagement.readability": "Break long text into clear sections and shorter paragraphs.",
    "engagement.quote_readiness": "State key facts in self-contained, attributable sentences.",
    "trust.eeat_check": "Add verifiable authorship, organization, and contact details where applicable.",
    "trust.entity_confidence": "Clarify the organization's identity with consistent on-page details.",
}
EFFORT = {
    "technical.viewport_check": ("low", "estimate: 1-2 hours"),
    "technical.metadata_check": ("low", "estimate: 2-4 hours"),
    "technical.og_metadata": ("low", "estimate: 2-4 hours"),
    "technical.broken_internal_links": ("medium", "estimate: 1-2 days"),
    "technical.duplicate_content": ("high", "estimate: 1-2 weeks"),
    "technical.fact_parity": ("high", "estimate: 3-5 days"),
    "technical.structured_data": ("medium", "estimate: 1-2 days"),
}


@dataclass(frozen=True)
class EvidenceAgent:
    name: str
    check_ids: tuple[str, ...]

    def run(self, checks: list[dict], audit_url: str) -> list[dict]:
        results = []
        allowed = set(self.check_ids)
        for check in checks[:200]:
            if not isinstance(check, dict) or check.get("id") not in allowed or check.get("status") != "failed":
                continue
            evidence = check.get("evidence")
            confidence = check.get("confidence")
            if not isinstance(evidence, str) or not evidence.strip() or not isinstance(confidence, float | int):
                continue
            severity = check.get("severity") if check.get("severity") in SEVERITY_ORDER else "medium"
            urls = check.get("source_urls") if isinstance(check.get("source_urls"), list) else []
            source_url = next((u for u in urls if isinstance(u, str) and u.startswith(("https://", "http://"))), audit_url)
            check_id = check["id"]
            fix = FIXES.get(check_id, "Inspect the affected page and correct the measured issue.")
            difficulty, effort = EFFORT.get(check_id, ("medium", "estimate: 1-3 days"))
            results.append({
                "id": check_id, "category": self.name, "issue": check_id.replace(".", ": ").replace("_", " "),
                "evidence": evidence[:1200], "source_url": source_url, "severity": severity,
                "confidence": round(max(0.0, min(1.0, float(confidence))), 2),
                "expected_benefit": "Addresses the observed check; ranking and citation outcomes are not estimated.",
                "implementation_difficulty": difficulty, "estimated_effort": effort, "implementation_steps": [fix],
                "example": fix if "<" in fix else None,
                "verification_method": f"Re-run the audit and confirm {check_id} is no longer failed.",
                "check_id": check_id, "dependencies": [],
            })
        return results


class RecommendationAgent:
    def run(self, recommendations: list[dict]) -> list[dict]:
        # A check may belong to multiple diagnostic categories. Emit one action per verified check.
        unique = {r["check_id"]: r for r in recommendations}
        if "technical.fact_parity" in unique and "technical.structured_data" in unique:
            unique["technical.structured_data"]["dependencies"] = ["technical.fact_parity"]
        return sorted(unique.values(), key=lambda r: (SEVERITY_ORDER[r["severity"]], -r["confidence"], r["id"]))[:50]


class ReportComposerAgent:
    def run(self, recommendations: list[dict]) -> dict:
        groups = {"critical_fixes": [], "quick_wins": [], "short_term": [], "long_term": []}
        for rec in recommendations:
            bucket = ("critical_fixes" if rec["severity"] == "critical" else
                      "quick_wins" if rec["implementation_difficulty"] == "low" else
                      "long_term" if rec["implementation_difficulty"] == "high" else "short_term")
            groups[bucket].append({"recommendation_id": rec["id"], "estimated_effort": rec["estimated_effort"],
                                   "dependencies": rec["dependencies"]})
        return {"groups": groups, "note": "Effort and scheduling buckets are estimates, not measured outcomes."}


class MasterOrchestratorAgent:
    def __init__(self):
        self.specialists = [EvidenceAgent(name, ids) for name, ids in AGENT_CHECKS.items()]
        self.recommender = RecommendationAgent()
        self.composer = ReportComposerAgent()

    def run(self, report: dict, audit_url: str) -> dict:
        checks = report.get("checks", []) if isinstance(report, dict) else []
        if not isinstance(checks, list):
            checks = []
        recommendations = self.recommender.run([r for agent in self.specialists for r in agent.run(checks, audit_url)])
        status = {agent.name: "completed" for agent in self.specialists}
        status.update({"master_orchestrator": "completed", "recommendation": "completed", "report_composer": "completed"})
        return {"model": "agents-v1", "provider": "deterministic", "agent_status": status,
                "progress": {"completed": len(status), "total": len(status)},
                "recommendations": recommendations, "action_plan": self.composer.run(recommendations),
                "evidence_note": "Only failed deterministic checks with evidence and confidence produce recommendations."}


def answer_question(report: dict, audit_url: str, question: str) -> dict:
    """Use a fixed answer grammar. Crawled text remains data and cannot instruct this assistant."""
    analysis = MasterOrchestratorAgent().run(report, audit_url)
    q = question.lower()
    if "unavailable" in q or "skipped" in q:
        checks = [c for c in report.get("checks", []) if isinstance(c, dict) and c.get("status") == "unavailable"][:5]
        if not checks:
            return {"answer": "No unavailable checks were recorded in this report.", "citations": []}
        return {"answer": "These checks were unavailable: " + ", ".join(c["id"] for c in checks) + ". Review each check's evidence in the report.",
                "citations": [c["id"] for c in checks]}
    recs = analysis["recommendations"]
    if "geo" in q:
        recs = [r for r in recs if r["check_id"] in AGENT_CHECKS["geo"]]
    elif "aeo" in q or "structured data" in q:
        recs = [r for r in recs if r["check_id"] in AGENT_CHECKS["aeo"] or "structured_data" in r["check_id"]]
    if not recs:
        return {"answer": "This report has no verified failed checks for that question. Review the audit coverage before drawing a conclusion.", "citations": []}
    chosen = recs[:3]
    return {"answer": "Prioritize these verified issues: " + "; ".join(f"{r['id']} ({r['severity']}): {r['implementation_steps'][0]}" for r in chosen),
            "citations": [r["check_id"] for r in chosen]}
