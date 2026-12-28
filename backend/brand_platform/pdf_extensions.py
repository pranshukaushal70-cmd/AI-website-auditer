"""Small evidence-linked PDF exports for competitor and historical views."""
from __future__ import annotations

import io

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from .pdf_report import _styles, _t


def _build(title: str, story: list) -> bytes:
    output = io.BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=17 * mm, bottomMargin=17 * mm, title=title,
                            author="Brand AI-Readiness Intelligence Platform")
    doc.build(story)
    return output.getvalue()


def competitor_pdf(result: dict) -> bytes:
    styles = _styles()
    story = [Paragraph("Competitor intelligence", styles["title"]),
             Paragraph(_t(f"Base: {result['base']['url']} | Competitor: {result['competitor']['url']}"), styles["body"]),
             Spacer(1, 8), Paragraph("Executive summary", styles["h2"]),
             Paragraph(_t(f"Comparable on current method and scope: {'yes' if result['comparable'] else 'no'}. "
                          f"Observed gaps: {len(result['observed_gaps'])}; observed strengths: {len(result['observed_strengths'])}."),
                       styles["body"]), Paragraph(_t(result["note"]), styles["small"])]
    for caveat in result["caveats"]:
        story.append(Paragraph(_t("Scope / evidence caveat: " + caveat), styles["small"]))
    story.append(Paragraph("Category diagnostics", styles["h2"]))
    for name, values in result["categories"].items():
        story.append(Paragraph(_t(f"{name}: base {values['base']}; competitor {values['competitor']}; "
                                  f"delta {values['delta'] if values['delta'] is not None else 'not comparable'}; "
                                  f"coverage {values['base_coverage']} / {values['competitor_coverage']}"), styles["body"]))
    for label, key in (("Observed gaps", "observed_gaps"), ("Observed strengths", "observed_strengths")):
        story.append(Paragraph(label, styles["h2"]))
        if not result[key]:
            story.append(Paragraph("No shared assessed check supports a difference.", styles["body"]))
        for item in result[key][:40]:
            story.append(Paragraph(_t(f"{item['check_id']} | severity {item['severity']} | confidence {item['confidence']}"), styles["h3"]))
            story.append(Paragraph(_t(item["evidence"], 500), styles["body"]))
            story.append(Paragraph(_t("Sources: " + ", ".join(item["source_urls"]), 500), styles["small"]))
    return _build("Competitor intelligence", story)


def history_pdf(result: dict) -> bytes:
    styles = _styles()
    story = [Paragraph("Historical improvement report", styles["title"]),
             Paragraph(_t(f"Host: {result['host']} | audits: {result['count']}"), styles["body"]),
             Paragraph(_t(result["note"]), styles["small"]), Spacer(1, 8)]
    for point in result["points"]:
        story.append(Paragraph(_t(f"{point['at']} | readiness {point['readiness']} | engine {point['engine_version']}"), styles["h2"]))
        story.append(Paragraph(_t(f"Pages checked {point['pages_checked']}; model {point['scoring_model']}; "
                                  f"observed checks {point['coverage']['observed']}; unavailable {point['coverage']['unavailable']}."),
                               styles["body"]))
        if point["change"]:
            c = point["change"]
            story.append(Paragraph(_t(f"New {c['new']}; resolved {c['resolved']}; recurring {c['recurring']}; "
                                      f"inconclusive {c['inconclusive']}; readiness delta "
                                      f"{c['readiness_delta'] if c['readiness_delta'] is not None else 'not comparable'}."), styles["small"]))
        for caveat in point["caveats"]:
            story.append(Paragraph(_t("Caveat: " + caveat), styles["small"]))
    return _build("Historical improvement report", story)
