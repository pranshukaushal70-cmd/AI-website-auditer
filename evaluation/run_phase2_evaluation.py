"""Small frozen, hand-labelled regression set for new sampled-site signals.

Labels are written independently of detector output. Inconclusive/unavailable results
are excluded from metrics and reported as abstentions, never counted as negatives.
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "crawl-render-audit" / "scripts"))
import check_technical  # noqa: E402 - the standalone skill script is outside the Python package

CASES = json.loads((ROOT / "evaluation" / "fixtures" / "v2" / "cases.json").read_text(encoding="utf-8"))


def evaluate(cases=CASES):
    totals = {split: {"tp": 0, "fp": 0, "fn": 0, "tn": 0, "abstained": 0} for split in ("development", "held_out")}
    mistakes = []
    old_render = os.environ.get("BRAND_AUDIT_DISABLE_RENDER")
    old_llms = os.environ.get("BRAND_AUDIT_CHECK_LLMS_TXT")
    os.environ["BRAND_AUDIT_DISABLE_RENDER"] = "1"
    os.environ["BRAND_AUDIT_CHECK_LLMS_TXT"] = "1"
    try:
        for case in cases:
            base = "https://fixture.example/"
            og = "<meta property='og:title' content='Example'><meta property='og:description' content='Summary'>" if case["og"] else ""
            link = f"<a href='{case['link']}'>More information</a>" if case.get("link") else ""
            paragraph = "Carefully written site content with meaningful details. " * 10
            home = f"<html><head><title>Example</title>{og}</head><body><h1>Example</h1>{link}<p>{paragraph}</p></body></html>"
            other = home if case.get("same_body") else f"<html><body><h1>Other</h1><p>{'Distinct product details and qualifications. ' * 10}</p></body></html>"

            def fetch(url, **_):
                if url.endswith("/robots.txt"):
                    return 200, "User-agent: *\nAllow: /", {}
                if url.endswith("/sitemap.xml"):
                    return 404, "", {}
                if url.endswith("/llms.txt"):
                    return (200, case["llms"], {}) if case.get("llms") is not None else (404, "", {})
                if url == base:
                    return 200, home, {}
                if case.get("link") and url.endswith(case["link"]):
                    status = case["sub_status"]
                    return status, other if status == 200 else "", {}
                return 404, "", {}

            result = check_technical.analyze_technical(base, max_crawl_pages=2, fetch_fn=fetch)
            for detector, expected in case["labels"].items():
                name = "llms_txt" if detector == "llms_txt_present" else detector
                status = result[name]["status"]
                if status in ("inconclusive", "unavailable", "skipped"):
                    totals[case["split"]]["abstained"] += 1
                    mistakes.append({"case": case["id"], "detector": detector, "expected": expected, "status": status})
                    continue
                predicted = status == "pass" if detector == "llms_txt_present" else status in ("warning", "fail")
                key = "tp" if predicted and expected else "fp" if predicted else "fn" if expected else "tn"
                totals[case["split"]][key] += 1
                if predicted != expected:
                    mistakes.append({"case": case["id"], "detector": detector, "expected": expected, "status": status})
    finally:
        for name, old in (("BRAND_AUDIT_DISABLE_RENDER", old_render), ("BRAND_AUDIT_CHECK_LLMS_TXT", old_llms)):
            if old is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = old
    for row in totals.values():
        tp, fp, fn = row["tp"], row["fp"], row["fn"]
        row["precision"] = round(tp / (tp + fp), 3) if tp + fp else None
        row["recall"] = round(tp / (tp + fn), 3) if tp + fn else None
        row["f1"] = round(2 * tp / (2 * tp + fp + fn), 3) if 2 * tp + fp + fn else None
    return {"dataset": "v2-small", "baseline_v1_micro_f1": 0.92,
            "note": "Different detector sets and fixtures; v1 and v2 F1 are not directly comparable.",
            "splits": totals, "mistakes_and_abstentions": mistakes}


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
