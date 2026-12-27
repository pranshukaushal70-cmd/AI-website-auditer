"""Evidence-based, additive category diagnostics (intelligence-v1).

Scores describe observed checks only. They do not predict rankings or citations.
Legacy reports without typed checks return unassessed categories.
"""

from __future__ import annotations

from dataclasses import dataclass, field

MODEL = "intelligence-v1"
CATEGORY_CHECKS = {
    "geo": ("technical.crawler_block", "technical.structured_data", "technical.fact_parity",
            "technical.js_render_gap", "trust.multi_signal_freshness", "trust.corroboration_check",
            "trust.entity_confidence", "engagement.quote_readiness"),
    "aeo": ("technical.faq_schema_check", "engagement.answerability", "engagement.h1_audit",
            "engagement.readability"),
    "technical_seo": ("technical.robots_txt", "technical.canonical_check", "technical.redirect_check",
                      "technical.indexability_check", "technical.structured_data", "technical.viewport_check",
                      "technical.broken_internal_links", "technical.duplicate_content", "technical.og_metadata",
                      "technical.metadata_check"),
    "content_quality": ("engagement.readability", "engagement.answerability", "engagement.quote_readiness",
                        "trust.multi_signal_freshness", "technical.duplicate_content"),
    "trust_credibility": ("trust.eeat_check", "trust.corroboration_check", "trust.entity_confidence",
                          "trust.ambiguity_check", "technical.fact_parity"),
    "accessibility": ("technical.viewport_check", "technical.rendered_mobile", "engagement.h1_audit"),
}
DEFAULT_WEIGHTS = {category: 1.0 for category in CATEGORY_CHECKS}
DEFAULT_PENALTIES = {"critical": 30.0, "high": 18.0, "medium": 7.0}


@dataclass(frozen=True)
class ScoringConfig:
    category_weights: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    severity_penalties: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_PENALTIES))

    def __post_init__(self):
        if set(self.category_weights) != set(CATEGORY_CHECKS) or set(self.severity_penalties) != set(DEFAULT_PENALTIES):
            raise ValueError("Scoring keys must match the documented categories and severities.")
        if any(not 0 < value <= 100 for value in self.category_weights.values()):
            raise ValueError("Category weights must be greater than zero and at most 100.")
        if any(not 0 <= value <= 100 for value in self.severity_penalties.values()):
            raise ValueError("Severity penalties must be between zero and 100.")


def compute(report: dict, config: ScoringConfig | None = None) -> dict:
    config = config or ScoringConfig()
    checks = {c.get("id"): c for c in report.get("checks", []) if isinstance(c, dict) and isinstance(c.get("id"), str)}
    categories = {}
    for category, ids in CATEGORY_CHECKS.items():
        present = [checks[key] for key in ids if key in checks]
        assessed = [c for c in present if c.get("status") in ("passed", "failed")
                    and isinstance(c.get("confidence"), int | float)]
        unavailable = [c["id"] for c in present if c.get("status") == "unavailable"]
        inconclusive = [c["id"] for c in present if c.get("status") == "inconclusive"]
        missing_confidence = [c["id"] for c in present if c.get("status") in ("passed", "failed")
                              and not isinstance(c.get("confidence"), int | float)]
        # Require more than one real check and at least 40% of the mapped evidence.
        enough = len(assessed) >= 2 and len(assessed) / len(ids) >= 0.4
        penalties = []
        for check in assessed:
            if check["status"] != "failed":
                continue
            severity = check.get("severity") or "medium"
            confidence = check.get("confidence")
            if severity not in config.severity_penalties or not isinstance(confidence, int | float):
                continue
            confidence = min(1.0, max(0.0, float(confidence)))
            penalties.append({"check": check["id"], "severity": severity, "confidence": confidence,
                              "penalty": round(config.severity_penalties[severity] * confidence, 2),
                              "source_urls": check.get("source_urls") or []})
        score = round(max(0.0, 100.0 - sum(x["penalty"] for x in penalties)), 1) if enough else None
        categories[category] = {"score": score, "assessed": enough, "checks_assessed": len(assessed),
                                "checks_expected": len(ids), "coverage": round(len(assessed) / len(ids), 2),
                                "unavailable": unavailable, "inconclusive": inconclusive,
                                "missing_confidence": missing_confidence, "penalties": penalties}

    scored = [(name, value["score"]) for name, value in categories.items() if value["score"] is not None]
    denominator = sum(config.category_weights[name] for name, _ in scored)
    overall = round(sum(config.category_weights[name] * score for name, score in scored) / denominator, 1) if len(scored) >= 3 else None
    all_checks = list(checks.values())
    with_confidence = [c["confidence"] for c in all_checks if c.get("status") in ("passed", "failed")
                       and isinstance(c.get("confidence"), int | float)]
    return {"model": MODEL, "overall": overall, "categories": categories,
            "evidence_coverage": {"observed": sum(c.get("status") in ("passed", "failed") for c in all_checks),
                                  "unavailable": sum(c.get("status") == "unavailable" for c in all_checks),
                                  "inconclusive": sum(c.get("status") == "inconclusive" for c in all_checks),
                                  "mean_confidence": round(sum(with_confidence) / len(with_confidence), 2) if with_confidence else None},
            "parameters": {"category_weights": config.category_weights,
                           "severity_penalties": config.severity_penalties,
                           "minimum_category_coverage": 0.4, "minimum_scored_categories": 3},
            "method": "Heuristic penalties on verified failed checks only. Unavailable and inconclusive checks never incur penalties. Scores are diagnostics, not predictions of rankings, citations, or search visibility."}
