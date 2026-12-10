"""Check the legal UI in isolated Chromium against a local test server."""
import os

from playwright.sync_api import expect, sync_playwright

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import legal
import seo

base = os.environ.get("TEST_BASE", "http://127.0.0.1:8765")
version = os.environ.get("TEST_POLICY_VERSION", "1.1")

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM", "/usr/bin/chromium"),
                                         args=["--no-sandbox"])
    for device in ("desktop", "mobile"):
        options = {"viewport": {"width": 1440, "height": 900}} if device == "desktop" else playwright.devices["Pixel 7"]
        page = browser.new_page(**options)
        events, errors = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))

        def requests(route):
            url = route.request.url
            if not url.startswith(base + "/"):
                route.abort()
            elif url.endswith("/api/register") or url.endswith("/api/pay"):
                events.append((url.rsplit("/", 1)[-1], route.request.post_data_json))
                if events[-1][0] == "register":
                    route.fulfill(json={"token": "synthetic", "me": {"email": "test@example.test", "premium": False}})
                else:
                    route.fulfill(status=502, json={"detail": "mock payment provider unavailable"})
            else:
                route.continue_()

        page.route("**/*", requests)
        for language, copy in legal.COPY.items():
            for key, doc in copy["pages"].items():
                url = legal.url(language, key)
                assert page.goto(base + url, wait_until="domcontentloaded").status == 200
                expect(page.locator("h1")).to_have_text(doc["title"])
                expect(page.locator("html")).to_have_attribute("lang", seo.language_tag(language))
                expect(page.locator("html")).to_have_attribute("dir", "rtl" if language in {"ar", "ku", "fa"} else "ltr")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), url
                assert page.locator("select").count() == 0
            page.evaluate("localStorage.clear()")
            page.goto(base + seo.path(language), wait_until="domcontentloaded")
            expect(page.locator("footer nav a")).to_have_count(6)
            page.locator("#accBtn").click()
            expect(page.locator("#policyAccept")).to_have_count(0)
            page.locator("#swap").click()
            check = page.locator("#policyAccept")
            expect(check).not_to_be_checked()
            expect(page.locator(".consent a")).to_have_count(3)
            page.locator("#auth button[type=submit]").click()
            expect(page.locator("#policyError")).to_have_text(copy["ui"]["register_error"])
            assert not events
            page.locator("#em").fill("test@example.test")
            page.locator("#pw").fill("synthetic-password")
            check.check()
            page.locator("#auth button[type=submit]").click()
            expect(page.locator("#ov")).to_be_hidden()
            assert events.pop()[1]["consent"] == {"accepted": True, "version": version, "language": language}
            page.locator("#premBtn").click()
            expect(check).not_to_be_checked()
            expect(page.locator(".refundNotice")).to_contain_text(copy["ui"]["notice"])
            page.locator("#payB").click()
            expect(page.locator("#policyError")).to_have_text(copy["ui"]["purchase_error"])
            assert not events
            check.check()
            with page.expect_response(lambda r: r.url.endswith("/api/pay")):
                page.locator("#payB").click()
            kind, body = events.pop()
            assert kind == "pay" and body["consent"] == {"accepted": True, "version": version, "language": language}
            expect(page.locator("#payB")).to_be_enabled()
        page.evaluate("localStorage.clear()")
        page.goto(base + "/lang/ar", wait_until="domcontentloaded")
        page.locator("#lang").select_option("ckb")
        page.wait_for_url(base + "/lang/ku")
        page.goto(base + "/", wait_until="domcontentloaded")
        page.wait_for_url(base + "/lang/ku")
        page.goto(base + legal.url("ku", "contact"))
        page.locator("article a[href$='#support']").click()
        page.wait_for_url(base + "/lang/ku#support")
        expect(page.locator("#supW")).to_be_visible()
        assert not errors, errors
        print(f"{device}: 60 legal pages, 10 registration and purchase interfaces, saved language and support passed", flush=True)
        page.close()
    browser.close()
