"""Owner-scoped historical series from stored audits and versioned evidence."""
from __future__ import annotations

from . import intelligence
from .compare import compare_runs
from .db import Database


def timeline(db: Database, owner_id: str, host: str, start: str | None = None, end: str | None = None,
             scoring: intelligence.ScoringConfig | None = None) -> dict:
    audits, _ = db.list_audits(host=host, limit=500, owner_id=owner_id)
    reports = [(audit, db.get_report(audit["id"])) for audit in reversed(audits)
               if audit["report_version"] is not None and (not start or audit["created_at"][:10] >= start)
               and (not end or audit["created_at"][:10] <= end)]
    points = []
    previous = None
    for audit, report in reports:
        if report is None:
            continue
        score = intelligence.compute(report, scoring)
        result = {"audit_id": audit["id"], "at": audit["created_at"], "status": audit["status"],
                  "readiness": audit["readiness_score"], "engine_version": audit["engine_version"],
                  "scoring_model": score["model"], "readiness_method": report.get("readiness", {}).get("method"),
                  "pages_checked": report.get("scope", {}).get("pages_checked"),
                  "categories": {k: v["score"] for k, v in score["categories"].items()},
                  "coverage": score["evidence_coverage"], "change": None, "comparable_to_previous": None,
                  "caveats": []}
        if previous:
            prior_audit, prior_report, prior_score = previous
            compared = compare_runs(prior_audit, db.get_findings(prior_audit["id"]), prior_report,
                                    audit, db.get_findings(audit["id"]), report)
            comparable = (prior_audit["engine_version"] == audit["engine_version"] and
                          prior_score["model"] == score["model"] and
                          prior_report.get("readiness", {}).get("method") == report.get("readiness", {}).get("method") and
                          prior_audit["max_pages"] == audit["max_pages"] and
                          prior_report.get("scope", {}).get("pages_checked") == report.get("scope", {}).get("pages_checked"))
            result["comparable_to_previous"] = comparable
            result["caveats"] = compared["caveats"]
            if not comparable:
                result["caveats"].append("Scoring method or crawl scope differs; trend deltas are suppressed.")
            result["change"] = {"new": compared["counts"]["new"], "resolved": compared["counts"]["resolved"],
                                "recurring": compared["counts"]["persistent"],
                                "inconclusive": compared["counts"]["inconclusive"],
                                "readiness_delta": compared["readiness_delta"] if comparable else None}
        points.append(result)
        previous = (audit, report, score)
    return {"host": host, "from": start, "to": end, "points": points, "count": len(points),
            "note": "Scores are internal diagnostics. Deltas are hidden when methodology or sampled scope differs."}
