"""Offline approval-screen regression check. Pass an optional release studio.json."""
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ORIGIN = "https://studio.example.test"
PAGE = ORIGIN + "/diffusion-experiments/field-guide/studio.html"
CODE = "ac0489056789abcde105234567890fab"
GUIDE = Path(__file__).resolve().parents[1] / "field-guide"


def check(browser, files):
    page = browser.new_page(viewport={"width": 375, "height": 710}, has_touch=True)
    page.set_default_timeout(4000)
    approvals = []

    def respond(route):
        path = urlsplit(route.request.url).path
        if path.endswith("/studio.html"):
            return route.fulfill(content_type="text/html", body="""<!doctype html>
                <meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
                <link rel="stylesheet" href="studio.css"><body class="sc">
                <script>window.shadowStudio={provider:"host",user:"artist",member:true}</script>
                <script src="spaces.js"></script>""")
        if path.endswith("/spaces.js"):
            return route.fulfill(content_type="text/javascript", body=files["field-guide/spaces.js"])
        if path.endswith("/studio.css"):
            return route.fulfill(content_type="text/css", body=files["field-guide/studio.css"])
        if path == "/api/agent":
            body = route.request.post_data_json
            if body["action"] == "pair":
                approvals.append(body)
                return route.fulfill(json=dict(active=True, ending=body["code"][-6:], seconds=3600, scope="draft"))
            return route.fulfill(json=dict(active=False))
        return route.fulfill(json=dict(workers=[], count=0, images=0))

    page.route("**/*", respond)
    page.goto(PAGE + "#agent=artist~" + CODE)
    panel = page.locator(".agent-access")
    expect(panel.get_by_text("No agent connected")).to_be_visible()
    fingerprint = panel.locator("label pre")
    expect(fingerprint).to_be_visible()
    assert "".join(fingerprint.inner_text().split()) == CODE, fingerprint.inner_text()
    assert fingerprint.evaluate("el => el.scrollWidth <= el.clientWidth")
    panel.get_by_text("Connect a client or MCP server").click()
    expect(panel.get_by_text("python agent_client.py connect " + ORIGIN + " artist", exact=True)).to_be_visible()
    assert not approvals
    panel.get_by_role("button", name="Approve agent").click()
    expect(panel.get_by_role("status")).to_contain_text(CODE[-6:])
    assert approvals == [dict(action="pair", code=CODE, render=False, library=False)]
    expect(fingerprint).to_have_count(0)
    expect(panel.get_by_placeholder("Paste the pairing code")).to_be_visible()
    page.close()


if __name__ == "__main__":
    files = (json.loads(Path(sys.argv[1]).read_bytes())["files"] if len(sys.argv) > 1 else
             {"field-guide/"+name: (GUIDE/name).read_text("utf8") for name in ("spaces.js", "studio.css")})
    with sync_playwright() as playwright:
        for engine in (playwright.chromium, playwright.webkit):
            browser = engine.launch(headless=True, executable_path=os.getenv(engine.name.upper()+"_EXECUTABLE"))
            try:
                check(browser, files)
                print(engine.name, "mobile fingerprint, client instructions and approval passed")
            finally:
                browser.close()
