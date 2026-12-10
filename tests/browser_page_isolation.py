"""Exercise the actual Villarreal–Sabah FA fixture and localized page isolation."""
import argparse
import json
from pathlib import Path
import sys
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import league_seo
import seo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("screens", type=Path)
    args = parser.parse_args()
    args.screens.mkdir(parents=True, exist_ok=True)
    with urlopen(args.after + "/data.json", timeout=10) as response:
        data = json.load(response)
    fixture = next(m for m in data["past"] if str(m["id"]) == "1635749")
    assert seo.match_names(data, fixture, "en")[:2] == ("Villarreal", "Sabah FA")
    other = next(m for m in data["matches"] if m.get("free") and m["league"] != fixture["league"])
    controls = "#days, #lgs, #feat, #cta, #acc, #recent, .sum"
    locales = tuple(seo.LANGUAGES)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
        for profile, options in (("desktop", {"viewport":{"width":1440,"height":900}}),
                                 ("mobile", p.devices["iPhone 13"])):
            page = browser.new_page(**options, timezone_id="UTC", color_scheme="light",
                                    reduced_motion="reduce")
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(
                (args.before + "/", args.after + "/")) else r.abort())
            page.clock.set_fixed_time(data["generated"])
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))

            def act(target):
                target.tap() if profile == "mobile" else target.click()

            def isolated(lang, kind, route):
                assert page.url == args.after + route
                assert page.locator(controls).count() == 0
                assert page.locator("main .intel-hero").count() == 1
                assert page.locator('body.' + kind + '-details').count() == 1
                assert page.locator('link[rel="canonical"]').get_attribute("href") == args.after + route
                assert page.locator('link[rel="alternate"]').count() == 11
                assert page.locator("html").get_attribute("dir") == ("rtl" if lang in league_seo.RTL else "ltr")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

            page.goto(args.before + "/match/1635749", wait_until="networkidle")
            act(page.locator("#days button[aria-pressed=false]").first)
            assert page.locator("h1").inner_text() == "Villarreal vs Sabah FA"
            assert page.locator("#list a.mr").count() > 1
            page.screenshot(path=args.screens / f"{profile}-before.jpg", type="jpeg", quality=65)
            page.goto(args.after + "/match/1635749", wait_until="networkidle")
            isolated("en", "match", "/match/1635749")
            page.screenshot(path=args.screens / f"{profile}-after.jpg", type="jpeg", quality=65)
            for i, lang in enumerate(locales):
                changed = locales[(i + 1) % len(locales)]
                home = seo.path(lang)
                match = seo.path(lang, "1635749")
                league = league_seo.path(lang, fixture["league"])
                next_match = seo.path(changed, "1635749")
                next_league = league_seo.path(changed, fixture["league"])
                page.evaluate("localStorage.removeItem('kp_lang')")
                page.goto(args.after + home, wait_until="domcontentloaded")
                assert page.locator(".intel-hero").count() == 0
                act(page.locator(f'#days [data-d="{fixture["kickoff"][:10]}"]'))
                act(page.locator(f'#list a[href="{match}"]'))
                page.wait_for_url(args.after + match)
                isolated(lang, "match", match)
                assert page.locator("#list a.mr").count() == 1
                page.reload(wait_until="domcontentloaded")
                isolated(lang, "match", match)
                page.locator("#lang").select_option(seo.language_tag(changed))
                page.wait_for_url(args.after + next_match)
                isolated(changed, "match", next_match)
                page.go_back(wait_until="domcontentloaded")
                isolated(lang, "match", match)
                act(page.locator(f'article.intel nav a[href="{league}"]'))
                page.wait_for_url(args.after + league)
                isolated(lang, "league", league)
                page.reload(wait_until="domcontentloaded")
                isolated(lang, "league", league)
                valid = {seo.path(lang, str(m["id"])) for m in data["matches"] + data["past"] if m["league"] == fixture["league"]}
                assert set(page.locator(".intel-result a").evaluate_all("links=>links.map(a=>a.getAttribute('href'))")) <= valid
                act(page.locator(f'.intel-lang a[href="{next_league}"]'))
                page.wait_for_url(args.after + next_league)
                isolated(changed, "league", next_league)
                page.go_back(wait_until="domcontentloaded")
                isolated(lang, "league", league)
                page.go_back(wait_until="domcontentloaded")
                isolated(lang, "match", match)
                page.go_back(wait_until="domcontentloaded")
                assert page.url == args.after + home and page.locator(".intel-hero").count() == 0
                page.go_forward(wait_until="domcontentloaded")
                isolated(lang, "match", match)
                act(page.locator(f'.intel-crumb a[href="{home}"]'))
                page.wait_for_url(args.after + home)
                assert page.locator(".intel-hero").count() == 0
                other_path = seo.path(lang, str(other["id"]))
                page.goto(args.after + other_path, wait_until="domcontentloaded")
                isolated(lang, "match", other_path)
                assert "Villarreal" not in page.locator("main h1").inner_text()
                print(profile, lang, "isolation, back/forward, refresh, and language passed", flush=True)
            assert not errors, errors
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
