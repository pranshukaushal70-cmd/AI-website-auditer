"""Phase 2 diagnostic scoring must never penalize missing evidence."""

import pytest

from brand_platform import intelligence
from brand_platform.config import Settings


def check(id, status, severity="medium", confidence=1.0):
    return {"id": id, "status": status, "severity": severity, "confidence": confidence,
            "source_urls": ["https://example.com/"]}


def test_legacy_report_is_not_scored_as_perfect():
    out = intelligence.compute({})
    assert out["overall"] is None
    assert all(v["score"] is None for v in out["categories"].values())


def test_unavailable_and_inconclusive_do_not_reduce_score():
    checks = [check("technical.faq_schema_check", "passed"), check("engagement.answerability", "passed"),
              check("engagement.h1_audit", "unavailable"), check("engagement.readability", "inconclusive")]
    out = intelligence.compute({"checks": checks})
    assert out["categories"]["aeo"]["score"] == 100.0
    assert out["categories"]["aeo"]["coverage"] == 0.5
    assert out["evidence_coverage"]["unavailable"] == 1


def test_failed_check_has_traceable_penalty_and_custom_weights():
    checks = [check("technical.faq_schema_check", "failed", "high", 0.5),
              check("engagement.answerability", "passed"), check("engagement.h1_audit", "passed")]
    out = intelligence.compute({"checks": checks}, intelligence.ScoringConfig(
        severity_penalties={"critical": 30, "high": 20, "medium": 7}))
    aeo = out["categories"]["aeo"]
    assert aeo["score"] == 90.0
    assert aeo["penalties"][0]["check"] == "technical.faq_schema_check"
    assert aeo["penalties"][0]["source_urls"] == ["https://example.com/"]
    assert out["overall"] is None  # only one category has enough evidence


def test_invalid_configuration_is_rejected():
    with pytest.raises(ValueError):
        intelligence.ScoringConfig(category_weights={"geo": 1})


def test_failed_check_without_confidence_cannot_produce_a_perfect_score():
    checks = [check("technical.faq_schema_check", "failed"), check("engagement.answerability", "passed")]
    checks[0]["confidence"] = None
    out = intelligence.compute({"checks": checks})["categories"]["aeo"]
    assert out["score"] is None
    assert out["missing_confidence"] == ["technical.faq_schema_check"]


def test_experimental_llms_txt_is_off_by_default_and_opt_in(monkeypatch):
    monkeypatch.delenv("BRAND_PLATFORM_EXPERIMENTAL_LLMS_TXT", raising=False)
    assert Settings().experimental_llms_txt is False
    monkeypatch.setenv("BRAND_PLATFORM_EXPERIMENTAL_LLMS_TXT", "1")
    assert Settings().experimental_llms_txt is True


def test_non_numeric_scoring_configuration_is_rejected(monkeypatch):
    monkeypatch.setenv("BRAND_PLATFORM_INTELLIGENCE_WEIGHTS",
                       '{"geo":true,"aeo":1,"technical_seo":1,"content_quality":1,"trust_credibility":1,"accessibility":1}')
    with pytest.raises(ValueError):
        Settings()
