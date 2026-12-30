"""Optional local axe-core and headless Edge scan of the isolated Compose UI."""

from __future__ import annotations

import json
import secrets
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
AXE = ROOT / "frontend" / "node_modules" / "axe-core" / "axe.min.js"
OUT = ROOT / "backend" / "var" / "phase65"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
BASE = "http://127.0.0.1:18002"


def main() -> None:
    if not AXE.is_file() or not EDGE.is_file():
        raise SystemExit("local axe-core or headless Edge is unavailable")
    screenshots = OUT / "phase7-screenshots"
    screenshots.mkdir(parents=True, exist_ok=True)
    results = []
    manual = {}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=str(EDGE), headless=True)
        for label, width, height in (("desktop", 1440, 900), ("tablet", 768, 1024), ("mobile", 390, 844)):
            page = browser.new_page(viewport={"width": width, "height": height}, reduced_motion="reduce")
            errors = []
            page.on("pageerror", lambda error, errors=errors: errors.append(str(error)))
            for route, name in (("/", "landing"), ("/login", "login"), ("/register", "register")):
                response = page.goto(BASE + route, wait_until="networkidle")
                assert response and response.status == 200
                if label == "mobile" and name == "login":
                    page.keyboard.press("Tab")
                    manual = {"first_keyboard_focus": page.evaluate("document.activeElement.textContent.trim()"),
                              "reduced_motion_active": page.evaluate(
                                  "matchMedia('(prefers-reduced-motion: reduce)').matches"),
                              "horizontal_overflow": page.evaluate(
                                  "document.documentElement.scrollWidth > document.documentElement.clientWidth")}
                page.add_script_tag(path=str(AXE))
                result = page.evaluate("""async () => {
                    const result = await axe.run(document, {runOnly: {type: 'tag', values:
                        ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']}});
                    return {violations: result.violations.map(v => ({id: v.id, impact: v.impact,
                        nodes: v.nodes.map(n => n.target)})), incomplete: result.incomplete.map(v => v.id),
                        passes: result.passes.length};
                }""")
                page.screenshot(path=str(screenshots / f"{label}-{name}.png"), full_page=True)
                results.append({"view": label, "route": route, "width": width, "page_errors": len(errors), **result})
            page.close()

        page = browser.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
        authenticated_errors = []
        page.on("pageerror", lambda error: authenticated_errors.append(str(error)))
        page.goto(BASE + "/register", wait_until="networkidle")
        page.get_by_label("Display name").fill("Phase 7 accessibility")
        page.get_by_label("Email").fill(f"phase7-access-{secrets.token_hex(5)}@example.test")
        page.get_by_label("Password").fill(secrets.token_urlsafe(20))
        page.get_by_role("button", name="Create account").click()
        page.wait_for_url("**/dashboard", timeout=15000)
        for route, name in (("/dashboard", "dashboard"), ("/audits/new", "new-audit"),
                            ("/history", "history"), ("/compare", "compare"),
                            ("/competitors", "competitors"), ("/analytics", "analytics"),
                            ("/monitoring", "monitoring"), ("/notifications", "notifications"),
                            ("/profile", "profile")):
            authenticated_errors.clear()
            response = page.goto(BASE + route, wait_until="networkidle")
            assert response and response.status == 200
            page.add_script_tag(path=str(AXE))
            result = page.evaluate("""async () => {
                const result = await axe.run(document, {runOnly: {type: 'tag', values:
                    ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']}});
                return {violations: result.violations.map(v => ({id: v.id, impact: v.impact,
                    nodes: v.nodes.map(n => n.target)})), incomplete: result.incomplete.map(v => v.id),
                    passes: result.passes.length};
            }""")
            page.screenshot(path=str(screenshots / f"desktop-{name}.png"), full_page=True)
            results.append({"view": "desktop", "route": route, "width": 1440,
                            "page_errors": len(authenticated_errors), **result})
        page.close()
        browser.close()
    (OUT / "phase7-accessibility.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps([{"view": r["view"], "route": r["route"], "violations": len(r["violations"]),
                       "ids": [v["id"] for v in r["violations"]], "incomplete": r["incomplete"],
                       "passes": r["passes"], "page_errors": r["page_errors"]} for r in results]))
    print(json.dumps(manual))


if __name__ == "__main__":
    main()
