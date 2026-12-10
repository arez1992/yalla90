"""Run against an isolated running app with Playwright and local Chromium."""
import os
from urllib.request import urlopen
import json

from playwright.sync_api import sync_playwright

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import seo

base = os.environ.get("TEST_BASE", "http://127.0.0.1:8765")
with urlopen(base + "/data.json", timeout=10) as response:
    data = json.load(response)
locked = next(match for match in data["matches"] if not match.get("free"))
free = next(match for match in data["matches"] if match.get("free"))
match_id = str(locked["id"])
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM", "/usr/bin/chromium"),
                                         args=["--no-sandbox"])
    for device in ("desktop", "mobile"):
        options = {"viewport": {"width": 1440, "height": 900}} if device == "desktop" else playwright.devices["Pixel 7"]
        page = browser.new_page(**options)
        # The isolated suite exercises local rendering and APIs without contacting any third party.
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        for language in seo.LANGUAGES:
            for fixture in (None, match_id):
                path = seo.path(language, fixture)
                assert page.goto(base + path, wait_until="domcontentloaded").status == 200
                assert page.locator("html").get_attribute("lang") == seo.language_tag(language), (path, page.url, page.locator("html").get_attribute("lang"), errors)
                assert page.locator("#lang").input_value() == seo.language_tag(language)
                assert "YALLA90" in page.title()
                assert page.locator("link[rel=canonical]").get_attribute("href") == base + path
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                if fixture:
                    row = page.locator("#list .mr")
                    assert row.count() == 1 and row.get_attribute("href") == path
                    assert row.locator(".od.lock").count() == 1
        page.locator("#lang").select_option("ar")
        page.wait_for_url(base + seo.path("ar", match_id))
        assert page.locator("html").get_attribute("dir") == "rtl"
        page.locator("#list .mr").click()
        page.locator("#ov").wait_for(state="visible")
        page.locator("#mdX").click()
        page.goto(base + seo.path("en", str(free["id"])))
        row = page.locator("#list .mr")
        assert row.get_attribute("aria-expanded") == "true"
        row.click()
        assert row.get_attribute("aria-expanded") == "false"
        page.goto(base + "/lang/ku#paid")
        assert page.locator("#toast").is_visible()
        page.goto(base + "/#fr")
        page.wait_for_url(base + "/lang/fr")
        page.goto(base + "/#paid")
        page.wait_for_url(base + "/lang/fr#paid")
        assert page.locator("#toast").is_visible()
        page.locator("#lang").select_option("en")
        page.wait_for_url(base + "/#paid")
        page.reload(wait_until="domcontentloaded")
        assert page.locator("#lang").input_value() == "en"
        assert not errors, errors
        print(f"{device}: 20 routes and language, modal, free details, payment fragment checks passed")
        page.close()
    no_js = browser.new_page(java_script_enabled=False)
    no_js.goto(base + "/")
    assert no_js.locator("#list a[href='" + seo.path("en", match_id) + "']").is_visible()
    no_js.goto(base + seo.path("en", match_id))
    assert no_js.locator(".intel h1").is_visible()
    assert no_js.locator(".intel time").first.is_visible()
    print("JavaScript disabled: homepage links and fixture content visible")
    browser.close()
