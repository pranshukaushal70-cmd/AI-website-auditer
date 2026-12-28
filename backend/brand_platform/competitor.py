"""Evidence-grounded comparison of two stored audits; no market or ranking estimates."""
from __future__ import annotations

from . import intelligence


def compare_competitors(base_audit: dict, base_report: dict, target_audit: dict, target_report: dict,
                        scoring: intelligence.ScoringConfig) -> dict:
    base = intelligence.compute(base_report, scoring)
    target = intelligence.compute(target_report, scoring)
    base_scope, target_scope = base_report.get("scope", {}), target_report.get("scope", {})
    caveats = []
    if base_audit.get("engine_version") != target_audit.get("engine_version") or base["model"] != target["model"]:
        caveats.append("Audit or category scoring methodology differs; score deltas are suppressed.")
    if base_audit.get("max_pages") != target_audit.get("max_pages") or base_scope.get("pages_checked") != target_scope.get("pages_checked"):
        caveats.append("Crawl budgets or pages checked differ; score deltas are suppressed.")
    if base_report.get("execution", {}).get("partial") or target_report.get("execution", {}).get("partial"):
        caveats.append("At least one audit is partial; missing evidence must not be read as a pass.")
    base_coverage, target_coverage = base["evidence_coverage"], target["evidence_coverage"]
    base_total = sum(base_coverage[k] for k in ("observed", "unavailable", "inconclusive"))
    target_total = sum(target_coverage[k] for k in ("observed", "unavailable", "inconclusive"))
    b_ratio = base_coverage["observed"] / base_total if base_total else 0
    t_ratio = target_coverage["observed"] / target_total if target_total else 0
    if min(b_ratio, t_ratio) < 0.75 or abs(b_ratio - t_ratio) > 0.15:
        caveats.append("Evidence coverage is low or materially different; score deltas are suppressed.")
    comparable = not caveats
    checks_b = {c["id"]: c for c in base_report.get("checks", []) if c.get("status") in ("passed", "failed")}
    checks_t = {c["id"]: c for c in target_report.get("checks", []) if c.get("status") in ("passed", "failed")}
    gaps, strengths = [], []
    for check_id in sorted(checks_b.keys() & checks_t.keys()):
        left, right = checks_b[check_id], checks_t[check_id]
        if left["status"] == right["status"]:
            continue
        failed = left if left["status"] == "failed" else right
        item = {"check_id": check_id, "category": failed.get("category"), "evidence": failed.get("evidence", ""),
                "source_urls": failed.get("source_urls", []), "severity": failed.get("severity"),
                "confidence": failed.get("confidence"),
                "interpretation": "The other site's matching check passed; review this observed gap, not a ranking prediction."}
        (gaps if left["status"] == "failed" else strengths).append(item)
    categories = {}
    for name in base["categories"].keys() | target["categories"].keys():
        a, b = base["categories"].get(name, {}), target["categories"].get(name, {})
        av, bv = a.get("score"), b.get("score")
        categories[name] = {"base": av, "competitor": bv, "base_coverage": a.get("coverage"),
                            "competitor_coverage": b.get("coverage"),
                            "delta": round(av - bv, 2) if comparable and av is not None and bv is not None else None}
    return {"base": {"audit_id": base_audit["id"], "url": base_audit["url"], "overall": base["overall"],
                      "readiness": base_audit.get("readiness_score"), "pages_checked": base_scope.get("pages_checked"),
                      "evidence_coverage": base_coverage},
            "competitor": {"audit_id": target_audit["id"], "url": target_audit["url"], "overall": target["overall"],
                           "readiness": target_audit.get("readiness_score"), "pages_checked": target_scope.get("pages_checked"),
                           "evidence_coverage": target_coverage},
            "model": base["model"], "comparable": comparable, "caveats": caveats, "categories": categories,
            "observed_gaps": gaps, "observed_strengths": strengths,
            "note": "Only shared assessed checks support gap statements. Scores are internal diagnostics, not market outcomes."}
