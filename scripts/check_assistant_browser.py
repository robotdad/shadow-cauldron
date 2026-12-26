"""Run through check_assistant.py with a Playwright-enabled interpreter."""
import json
import os
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import sync_playwright, expect


def current(page):
    return json.loads(parse_qs(urlsplit(page.url).query)["plate"][0])


def check(browser, width, height):
    page = browser.new_page(viewport=dict(width=width, height=height), has_touch=width < 1100)
    page.set_default_timeout(6000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: errors.append("unexpected render") if "/api/start" in r.url else None)
    f = page.locator
    page.goto(sys.argv[1]+"/diffusion-experiments/field-guide/geometry.html?family=harmonic&rows=4")
    f("#askStudio").click()
    expect(f("#assistSend")).to_be_enabled()
    assert current(page)["ratio"] == "3:2"
    start = current(page)
    f("#assistBrief").fill("Four phases, please. Keep the 3:2 ratio and the amber lines.")
    f("#assistBrief").press("ArrowLeft")
    assert current(page) == start
    f("#assistSend").click()
    live = "--copilot" in sys.argv
    expect(f("#assistPlates button")).to_have_count(4, timeout=110000 if live else 6000)
    assert not f("#assistStory b").count()
    f("#assistPlates button").nth(1).click()
    expect(f("#assistChange")).to_contain_text("22.5°")
    assert current(page) == start
    f("#assistCompare").click()
    expect(f("#assistApply")).to_be_disabled()
    f("#assistCompare").click()
    page.wait_for_function("document.querySelector('#big').naturalWidth>0")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert f("#assistSend").evaluate("b=>b.getBoundingClientRect().bottom<=b.closest('dialog').getBoundingClientRect().bottom")
    if os.environ.get("SC_CHECK_SHOTS"):
        name = "geometry-terra" if live else f"geometry-{width}"
        page.screenshot(path=str(Path(os.environ["SC_CHECK_SHOTS"])/(name+".png")))
    if width < 761:
        f("#assistSize").click()
        expect(f("#big")).to_be_hidden()
        f("#assistSize").click()
    f("#assistApply").click()
    assert current(page) == dict(start,phase=22.5)
    f("#assistUndo").click()
    assert current(page) == start
    if live:
        print(f("#assistStory .answer").last.inner_text().encode("ascii","replace").decode())
        assert not errors, errors
        page.close()
        return
    f("#assistBrief").fill("depth")
    f("#assistClose").click()
    f("#askPlate").click()
    expect(f("#assistBrief")).to_have_value("depth")
    f("#assistSend").click()
    expect(f("#assistPlates button")).to_have_count(3)
    f("#assistApply").click()
    assert current(page) == dict(start,phase=45,depth=2)
    f("#assistUndo").click()
    f("#assistBrief").fill("Four phases <b>test</b>")
    f("#assistSend").click()
    expect(f("#assistPlates button")).to_have_count(4)
    f("#assistPlates button").nth(1).click()
    f("#assistApply").click()
    page.wait_for_function("document.querySelector('.workActions [role=status]').textContent.includes('Saved')")
    page.reload()
    f("#askPlate").click()
    expect(f("#assistStory")).to_contain_text("Four phases")
    assert not f("#assistStory b").count()
    assert current(page) == dict(start,phase=22.5)
    f("#assistBrief").fill("interrupted")
    f("#assistSend").click()
    expect(f("#assistChoice")).to_be_visible()
    expect(f("#assistStory")).to_contain_text("Copilot stopped")
    f("#next").click()
    expect(f("#assistChoice")).to_be_hidden()
    f("#assistClear").click()
    expect(f("#assistStory .artist")).to_have_count(0)
    f("#assistBrief").fill("offline")
    f("#assistSend").click()
    expect(f("#assistStatus")).to_contain_text("unchanged")
    f("#assistClose").click()
    expect(f("#mask")).to_be_visible()
    assert not errors, errors
    page.close()
    print("Passed Geometry at", width, height)


with sync_playwright() as p:
    browser = p.chromium.launch(args=["--disable-gpu"], headless=True)
    try:
        for size in ([(1280, 900)] if "--copilot" in sys.argv else [(1280, 900), (1024, 768), (390, 844), (360, 740)]):
            check(browser, *size)
    finally:
        browser.close()
