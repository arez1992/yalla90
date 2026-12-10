"""Compare isolated production and candidate apps with identical snapshots."""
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


def read(base):
    with urlopen(base + "/data.json", timeout=10) as response:
        return json.load(response)


def main():
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument("production")
    arguments.add_argument("candidate")
    arguments.add_argument("screenshots", type=Path)
    args = arguments.parse_args()
    data = read(args.production)
    assert data == read(args.candidate)
    free = next(m for m in data["matches"] if m.get("free"))
    fixture = str(free["id"])
    league = free["league"]
    args.screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
        for size, options in (("desktop", {"viewport": {"width": 1440, "height": 900}}),
                              ("mobile", playwright.devices["Pixel 7"])):
            home = browser.new_page(**options, timezone_id="UTC", color_scheme="light")
            home.route("**/*", lambda r: r.continue_() if r.request.url.startswith(
                (args.production + "/", args.candidate + "/")) else r.abort())
            home.clock.set_fixed_time(data["generated"])
            errors = []
            home.on("pageerror", lambda error: errors.append(str(error)))
            for language in seo.LANGUAGES:
                frames = []
                for origin in (args.production, args.candidate):
                    assert home.goto(origin + seo.path(language), wait_until="networkidle").status == 200
                    home.evaluate("document.fonts.ready")
                    screen = home.screenshot(full_page=True, animations="disabled")
                    frames.append(Image.open(BytesIO(screen)).convert("RGB"))
                assert frames[0].size == frames[1].size, (size, language, frames[0].size, frames[1].size)
                assert ImageChops.difference(*frames).getbbox() is None, (size, language)
                match_path = seo.path(language, fixture)
                assert home.goto(args.candidate + match_path, wait_until="networkidle").status == 200
                assert home.evaluate("document.documentElement.scrollWidth <= innerWidth")
                link = home.locator("article.intel nav a").last
                expected_league = league_seo.path(language, league)
                assert link.get_attribute("href") == expected_league
                if size == "desktop" and language == "en":
                    home.screenshot(path=args.screenshots / "match-desktop.jpg", type="jpeg", quality=72)
                link.click()
                home.wait_for_url(args.candidate + expected_league)
                assert home.locator("h1").inner_text().strip() == data["leagues"][league]["name"]
                assert home.locator("html").get_attribute("dir") == ("rtl" if language in league_seo.RTL else "ltr")
                assert home.evaluate("document.documentElement.scrollWidth <= innerWidth")
                if size == "mobile" and language == "ar":
                    home.screenshot(path=args.screenshots / "league-mobile-ar.jpg", type="jpeg", quality=72)
                home.locator(f'main a[href="{match_path}"]').first.click()
                home.wait_for_url(args.candidate + match_path)
            assert not errors, errors
            print(f"{size}: 10 full-page exact pixel matches and 10 localized match → league → match round trips")
            home.close()
        browser.close()


if __name__ == "__main__":
    main()
