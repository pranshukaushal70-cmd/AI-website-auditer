"""Offline positive, negative and edge fixtures for new sampled-site signals."""

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "crawl-render-audit" / "scripts"))
sys.path.insert(0, str(ROOT / "skills" / "audit-orchestrator" / "scripts"))
import check_technical
import compose_report


class TestSampledSignals(unittest.TestCase):
    def setUp(self):
        self.previous = os.environ.get("BRAND_AUDIT_DISABLE_RENDER")
        os.environ["BRAND_AUDIT_DISABLE_RENDER"] = "1"
        self.home = "https://example.com/"
        self.page = "<html><head><title>Example</title><meta property='og:title' content='Example'><meta property='og:description' content='Description'></head><body><h1>Example</h1><a href='/missing'>Missing</a><p>" + ("Useful original text. " * 20) + "</p></body></html>"

    def tearDown(self):
        if self.previous is None:
            os.environ.pop("BRAND_AUDIT_DISABLE_RENDER", None)
        else:
            os.environ["BRAND_AUDIT_DISABLE_RENDER"] = self.previous
        os.environ.pop("BRAND_AUDIT_CHECK_LLMS_TXT", None)

    def fetch(self, url, **_):
        if url.endswith("/robots.txt"):
            return 200, "User-agent: *\nAllow: /", {}
        if url.endswith("/sitemap.xml"):
            return 404, "", {}
        if url.endswith("/missing"):
            return 404, "", {}
        if url.endswith("/llms.txt"):
            return 200, "# Example\n\nA short description.", {}
        return 200, self.page, {}

    def test_broken_link_is_only_claimed_for_confirmed_404(self):
        result = check_technical.analyze_technical(self.home, max_crawl_pages=2, fetch_fn=self.fetch)
        self.assertEqual(result["broken_internal_links"]["status"], "warning")
        self.assertEqual(result["broken_internal_links"]["affected_pages"], [self.home + "missing"])
        self.assertEqual(result["og_metadata"]["status"], "pass")
        self.assertEqual(result["metadata_check"]["status"], "warning")  # no meta description

    def test_llms_txt_is_opt_in_and_not_a_defect_when_absent(self):
        result = check_technical.analyze_technical(self.home, max_crawl_pages=1, fetch_fn=self.fetch)
        self.assertEqual(result["llms_txt"]["status"], "skipped")
        os.environ["BRAND_AUDIT_CHECK_LLMS_TXT"] = "1"
        result = check_technical.analyze_technical(self.home, max_crawl_pages=1, fetch_fn=self.fetch)
        self.assertEqual(result["llms_txt"]["status"], "pass")

    def test_metadata_present_is_a_pass(self):
        self.page = self.page.replace("<title>Example</title>",
            "<title>Example</title><meta name='description' content='A precise site summary'>")
        result = check_technical.analyze_technical(self.home, max_crawl_pages=1, fetch_fn=self.fetch)
        self.assertEqual(result["metadata_check"]["status"], "pass")

    def test_llms_txt_respects_robots_disallow(self):
        os.environ["BRAND_AUDIT_CHECK_LLMS_TXT"] = "1"
        requested = []

        def fetch(url, **kwargs):
            requested.append(url)
            if url.endswith("/robots.txt"):
                return 200, "User-agent: *\nDisallow: /llms.txt\nAllow: /", {}
            return self.fetch(url, **kwargs)

        result = check_technical.analyze_technical(self.home, max_crawl_pages=1, fetch_fn=fetch)
        self.assertEqual(result["llms_txt"]["status"], "unavailable")
        self.assertNotIn(self.home + "llms.txt", requested)

    def test_typed_evidence_does_not_fabricate_source_url(self):
        checks = compose_report.structured_checks(
            {"crawler_block": {"status": "unavailable", "evidence": "fetch failed"}}, None, None,
            "2026-01-01T00:00:00Z")
        self.assertEqual(checks[0]["status"], "unavailable")
        self.assertEqual(checks[0]["source_urls"], [])
        self.assertIsNone(checks[0]["confidence"])

    def test_unavailable_category_does_not_preserve_default_pass(self):
        checks = compose_report.structured_checks(
            {"indexability_check": {"status": "pass", "confidence": 0.95, "evidence": ""}},
            None, None, "2026-01-01T00:00:00Z", ["technical"])
        self.assertEqual(checks[0]["status"], "unavailable")
        self.assertIsNone(checks[0]["confidence"])

    def test_quote_readiness_is_derived_only_from_an_observation(self):
        checks = compose_report.structured_checks(None, None,
            {"answerability": {"status": "pass", "quote_readiness_score": 30, "evidence": "observed"}},
            "2026-01-01T00:00:00Z")
        quote = next(c for c in checks if c["id"] == "engagement.quote_readiness")
        self.assertEqual((quote["status"], quote["provenance"]["method"]), ("failed", "derived_from_answerability"))


if __name__ == "__main__":
    unittest.main()
