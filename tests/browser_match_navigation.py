"""Real clicks/taps and pixel comparison against the exact production revision."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import sys
from urllib.request import urlopen

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import league_seo
import seo


def fetch(origin, path):
    with urlopen(origin + path, timeout=10) as response:
        return response.read()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before")
    parser.add_argument("after")
    args = parser.parse_args()
    data = json.loads(fetch(args.before, "/data.json"))
    assert data == json.loads(fetch(args.after, "/data.json"))
    for path in ("/sitemap.xml", "/robots.txt"):
        assert (fetch(args.before, path).replace(args.before.encode(), b"ORIGIN") ==
                fetch(args.after, path).replace(args.after.encode(), b"ORIGIN"))
    free = next(m for m in data["matches"] if m.get("free"))
    day = free["kickoff"][:10]
    locked = next(m for m in data["matches"] if not m.get("free") and m["kickoff"][:10] == day)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
        for device, options in (("desktop", {"viewport": {"width": 1440, "height": 900}}),
                                ("mobile", p.devices["Pixel 7"])):
            page = browser.new_page(**options, timezone_id="UTC", color_scheme="light", reduced_motion="reduce")
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(
                (args.before + "/", args.after + "/")) else r.abort())
            page.clock.set_fixed_time(day + "T12:00:00Z")
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))

            def activate(locator):
                if device == "mobile":
                    locator.tap()
                else:
                    locator.click()

            for lang in seo.LANGUAGES:
                home = seo.path(lang)
                frames = []
                for origin in (args.before, args.after):
                    assert page.goto(origin + home, wait_until="networkidle").status == 200
                    page.evaluate("""async () => {
                        await document.fonts.ready;
                        for (const id of ['days', 'lgs']) {
                            document.getElementById(id).scrollTo({left: 0, behavior: 'instant'});
                        }
                        window.scrollTo({top: 0, behavior: 'instant'});
                        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
                    }""")
                    frames.append(Image.open(BytesIO(page.screenshot(
                        full_page=True, animations="disabled"))).convert("RGB"))
                assert frames[0].size == frames[1].size
                assert ImageChops.difference(*frames).getbbox() is None, (device, lang)

                activate(page.locator("#feat [data-see]"))
                assert page.url == args.after + home
                assert page.locator('#list a[aria-expanded="true"]').count() == 1
                activate(page.locator("#cta button[data-open]"))
                page.locator("#ov").wait_for(state="visible")
                activate(page.locator("#mdX"))

                for fixture in (free, locked):
                    path = seo.path(lang, str(fixture["id"]))
                    league = league_seo.path(lang, fixture["league"])
                    activate(page.locator(f'#list a[href="{path}"]'))
                    page.wait_for_url(args.after + path)
                    assert page.locator('link[rel="canonical"]').get_attribute("href") == args.after + path
                    assert page.locator('link[rel="alternate"][hreflang]').count() == 11
                    assert page.locator("html").get_attribute("lang") == seo.language_tag(lang)
                    assert not page.locator("#ov").is_visible()
                    row = page.locator(f'#list a[href="{path}"]')
                    if fixture.get("free"):
                        assert row.get_attribute("aria-expanded") == "true"
                        activate(row)
                        assert row.get_attribute("aria-expanded") == "false"
                    else:
                        assert row.locator(".od.lock").count() == 1
                        activate(row)
                        page.locator("#ov").wait_for(state="visible")
                        activate(page.locator("#mdX"))
                    assert page.url == args.after + path
                    activate(page.locator(f'article.intel nav a[href="{league}"]'))
                    page.wait_for_url(args.after + league)
                    assert page.locator("html").get_attribute("lang") == seo.language_tag(lang)
                    page.go_back(wait_until="domcontentloaded")
                    assert page.url == args.after + path
                    page.go_back(wait_until="domcontentloaded")
                    assert page.url == args.after + home
                print(f"{device} {lang}: free and locked navigation, league, back, controls, pixels", flush=True)
            assert not errors, errors
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
