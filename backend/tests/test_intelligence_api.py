"""Integration test for additive evidence, category scoring and JSON export."""

from conftest import wait_for_terminal


def test_audit_exposes_typed_checks_and_intelligence(make_client, fixture_site):
    client = make_client(local_fixture_port=fixture_site.port)
    submitted = client.post("/api/audits", json={"url": fixture_site.base + "/", "max_pages": 2})
    assert submitted.status_code == 202
    audit_id = submitted.json()["id"]
    finished = wait_for_terminal(client, audit_id)
    assert finished["status"] in ("completed", "partial")
    report_response = client.get(f"/api/audits/{audit_id}/report")
    assert report_response.status_code == 200
    report = report_response.json()["report"]
    checks = report["checks"]
    assert checks and all(c["status"] in ("passed", "failed", "unavailable", "inconclusive") for c in checks)
    assert all(c["recorded_at"] == report["audited_at"] and c["provenance"]["stage"] for c in checks)
    intelligence = client.get(f"/api/audits/{audit_id}/intelligence").json()
    assert intelligence["model"] == "intelligence-v1"
    assert set(intelligence["categories"]) == {"geo", "aeo", "technical_seo", "content_quality", "trust_credibility", "accessibility"}
    assert client.get(f"/api/audits/{audit_id}/report.json").json()["intelligence_v1"] == intelligence
    recommendations = client.get(f"/api/audits/{audit_id}/recommendations")
    assert recommendations.status_code == 200
    assert recommendations.json()["progress"]["completed"] == recommendations.json()["progress"]["total"]
    assert client.post(f"/api/audits/{audit_id}/assistant", json={"question": "What should I fix first?"}).status_code == 200
    assert client.post(f"/api/audits/{audit_id}/assistant", json={"question": "x"}).status_code == 422
    assert client.get(f"/api/audits/{audit_id}/report.json").json()["agent_analysis"]["model"] == "agents-v1"
    assert client.get(f"/api/audits/{audit_id}/report.pdf").content.startswith(b"%PDF")
