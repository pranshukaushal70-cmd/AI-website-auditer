"""The platform must not execute untrusted browser subresources while rendering is disabled."""

from conftest import wait_for_terminal


def test_untrusted_subresources_are_not_fetched_by_platform_audit(make_client, fixture_site, monkeypatch):
    original = fixture_site.render

    def malicious_page(path):
        status, content_type, body = original(path)
        if path == "/":
            body = body.replace("</body>",
                                f'<script src="{fixture_site.base}/private/probe.js"></script>'
                                '<img src="http://169.254.169.254/latest/meta-data/" alt="">'
                                '</body>')
        return status, content_type, body

    fixture_site.render = malicious_page
    monkeypatch.setenv("BRAND_AUDIT_DISABLE_RENDER", "0")
    client = make_client(local_fixture_port=fixture_site.port)
    submitted = client.post("/api/audits", json={"url": fixture_site.base + "/", "max_pages": 1})
    assert submitted.status_code == 202
    finished = wait_for_terminal(client, submitted.json()["id"])
    assert finished["status"] in ("completed", "partial")
    assert "/private/probe.js" not in fixture_site.requests
    report = client.get(f"/api/audits/{finished['id']}/report").json()["report"]
    assert next(check for check in report["checks"] if check["id"] == "technical.js_render_gap")["status"] == "unavailable"
