"""Opt-in end-to-end smoke for a disposable Phase 7 localhost Compose project.

Run only after confirming port 18002 belongs to the fresh project-specific test volume.
"""

from __future__ import annotations

import json
import secrets
import time
from datetime import datetime

import httpx

BASE = "http://127.0.0.1:18002"
PASSWORD = secrets.token_urlsafe(20)


def checked(response: httpx.Response, expected: int = 200) -> httpx.Response:
    assert response.status_code == expected, (response.request.method, response.request.url.path,
                                              response.status_code)
    return response


def terminal(client: httpx.Client, audit_id: str, limit: float = 160) -> dict:
    deadline = time.monotonic() + limit
    while time.monotonic() < deadline:
        item = checked(client.get(f"/api/audits/{audit_id}")).json()
        if item["status"] not in ("queued", "running"):
            return item
        time.sleep(0.5)
    raise AssertionError(f"audit did not finish within {limit} seconds")


def signup(client: httpx.Client, label: str) -> tuple[str, str]:
    email = f"phase7-{label}-{secrets.token_hex(5)}@example.test"
    result = checked(client.post("/api/auth/register", json={"email": email, "display_name": label,
                                                             "password": PASSWORD}), 200).json()
    client.headers["X-CSRF-Token"] = result["csrf_token"]
    return email, result["user"]["id"]


def main() -> None:
    with httpx.Client(base_url=BASE, timeout=20, trust_env=False) as alice, \
            httpx.Client(base_url=BASE, timeout=20, trust_env=False) as bob:
        checked(alice.get("/api/ready"))
        checked(alice.get("/api/audits"), 401)
        email_a, user_a = signup(alice, "alice")
        email_b, user_b = signup(bob, "bob")
        assert user_a != user_b
        checked(alice.patch("/api/auth/profile", json={"display_name": "Alice Phase 7"},
                            headers={"X-CSRF-Token": "invalid"}), 403)
        checked(alice.patch("/api/auth/profile", json={"display_name": "Alice Phase 7"}))

        first = checked(alice.post("/api/audits", json={"url": "https://example.com/", "max_pages": 1}), 202).json()
        aid = first["id"]
        checked(bob.get(f"/api/audits/{aid}"), 404)
        checked(bob.get(f"/api/audits/{aid}/report.json"), 404)
        other = checked(bob.post("/api/audits", json={"url": "https://example.org/", "max_pages": 1}), 202).json()
        cancellation = bob.post(f"/api/audits/{other['id']}/cancel")
        assert cancellation.status_code in (200, 409), cancellation.status_code
        first = terminal(alice, aid)
        assert first["report_version"] == 1, first
        checked(alice.get(f"/api/audits/{aid}/findings"))
        checked(alice.get(f"/api/audits/{aid}/readiness"))
        checked(alice.get(f"/api/audits/{aid}/intelligence"))
        recommendations = checked(alice.get(f"/api/audits/{aid}/recommendations")).json()
        enhanced = checked(alice.post(f"/api/audits/{aid}/recommendations/enhance")).json()
        assert enhanced["provider"] == "deterministic"
        checked(alice.post(f"/api/audits/{aid}/assistant", json={"question": "What should I fix first?"}))
        assert len(checked(alice.get(f"/api/audits/{aid}/conversation")).json()["items"]) == 2
        export = checked(alice.get(f"/api/audits/{aid}/report.json")).json()
        assert export["export_format"] == "brand-ai-readiness/1"
        assert checked(alice.get(f"/api/audits/{aid}/report.pdf")).content.startswith(b"%PDF")

        competitor = checked(alice.post("/api/competitors", json={"url": "https://www.python.org/",
                                                               "label": "Python"}), 201).json()
        cid = competitor["id"]
        checked(bob.post(f"/api/competitors/{cid}/audit"), 404)
        second = checked(alice.post(f"/api/competitors/{cid}/audit"), 202).json()
        second = terminal(alice, second["id"])
        assert second["report_version"] == 1, second
        params = {"base": aid, "target": second["id"]}
        checked(alice.get("/api/compare", params=params))
        checked(alice.get("/api/competitors/compare", params=params))
        assert "category" in checked(alice.get("/api/competitors/compare.csv", params=params)).text
        assert checked(alice.get("/api/competitors/compare.pdf", params=params)).content.startswith(b"%PDF")
        checked(alice.get("/api/analytics/timeline", params={"host": "example.com"}))
        assert "audit_id" in checked(alice.get("/api/analytics/timeline.csv",
                                               params={"host": "example.com"})).text
        assert checked(alice.get("/api/analytics/timeline.pdf",
                                 params={"host": "example.com"})).content.startswith(b"%PDF")

        watch = checked(alice.post("/api/watchlist", json={"url": "https://example.com/",
                                                             "frequency": "weekly"}), 201).json()
        wid = watch["id"]
        checked(bob.post(f"/api/watchlist/{wid}/run"), 404)
        run = checked(alice.post(f"/api/watchlist/{wid}/run"), 202).json()
        run = terminal(alice, run["id"])
        deadline = time.monotonic() + 45
        history, notices = [], []
        while time.monotonic() < deadline:
            history = checked(alice.get("/api/watchlist/history")).json()["items"]
            notices = checked(alice.get("/api/notifications")).json()["items"]
            if history and notices:
                break
            time.sleep(1)
        assert history and notices
        checked(bob.post(f"/api/notifications/{notices[0]['id']}/read"), 404)
        checked(alice.post(f"/api/notifications/{notices[0]['id']}/read"))

        checked(bob.post("/api/auth/logout"))
        checked(bob.get("/api/auth/me"), 401)
        login = checked(bob.post("/api/auth/login", json={"email": email_b, "password": PASSWORD})).json()
        assert login["user"]["id"] == user_b
        queue_wait = (datetime.fromisoformat(first["started_at"].replace("Z", "+00:00")) -
                      datetime.fromisoformat(first["created_at"].replace("Z", "+00:00"))).total_seconds()
        print(json.dumps({"registration": 2, "tenant_404": True, "first_status": first["status"],
                          "first_queue_wait_s": round(queue_wait, 3), "second_status": second["status"],
                          "monitor_status": run["status"], "monitor_history": len(history),
                          "notifications": len(notices), "cancel_http": cancellation.status_code,
                          "recommendations": len(recommendations["recommendations"]),
                          "exports": ["json", "pdf", "competitor_csv", "competitor_pdf", "timeline_csv", "timeline_pdf"],
                          "logout_revoked": True, "relogin": True, "provider": enhanced["provider"]}))


if __name__ == "__main__":
    main()
