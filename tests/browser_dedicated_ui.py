"""Dedicated-page presentation, viewport, and before/after evidence."""
import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.request import urlopen
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import league_seo
import seo


def fetch(url):
    with urlopen(url, timeout=10) as response:
        return response.read()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before")
    p.add_argument("after")
    p.add_argument("output", type=Path)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    data = json.loads(fetch(args.after + "/data.json"))
    assert data == json.loads(fetch(args.before + "/data.json"))
    final = max((m for m in data["past"] if m["league"] == "39"), key=lambda m: m["kickoff"])
    paths = {kind: fn("en") for kind, fn in (
        ("match", lambda lang: seo.path(lang, str(final["id"]))),
        ("league", lambda lang: league_seo.path(lang, final["league"])))}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
        for device, options in (
            ("desktop", {"viewport": {"width": 1440, "height": 960}}),
            ("iphone-390", {**pw.devices["iPhone 13"], "device_scale_factor": 1}),
            ("iphone-375", {**pw.devices["iPhone SE"], "device_scale_factor": 1}),
            ("iphone-320", {**pw.devices["iPhone SE"], "viewport": {"width": 320, "height": 568},
                             "device_scale_factor": 1}),
        ):
            page = browser.new_page(**options, color_scheme="light", timezone_id="UTC", ignore_https_errors=True)
            page.route("**/*", lambda r: r.continue_() if (
                r.request.url.startswith((args.before + "/", args.after + "/"))
                or r.request.url.startswith(("https://media.api-sports.io/", "https://fonts.googleapis.com/",
                                             "https://fonts.gstatic.com/"))) else r.abort())
            page.clock.set_fixed_time(data["generated"])
            for lang in seo.LANGUAGES:
                mp = seo.path(lang, str(final["id"]))
                lp = league_seo.path(lang, final["league"])
                for kind, path in (("match", mp), ("league", lp)):
                    assert page.goto(args.after + path, wait_until="domcontentloaded").status == 200
                    assert page.locator("html").get_attribute("dir") == ("rtl" if lang in league_seo.RTL else "ltr")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (device, lang, kind)
                    assert page.locator(".intel ul ul").count() == 0
                    assert page.locator(".intel-hero").count() == 1
                    assert page.locator('link[rel="canonical"]').get_attribute('href') == args.after + path
                    if kind == "match":
                        assert page.locator(".intel-score strong").inner_text() == f'{final["hg"]}–{final["ag"]}'
                        assert page.locator(".intel-status").inner_text() == league_seo.FINAL_LABEL[lang]
                        assert page.locator(f'article.intel nav a[href="{lp}"]').count() == 1
                        assert page.locator(".strip").evaluate("e => getComputedStyle(e).position") == "static"
                        assert page.locator("#supB").evaluate("e => getComputedStyle(e).position") == "relative"
                    else:
                        assert page.locator(".intel-result a").count() > 0
            if device in {"desktop", "iphone-390"}:
                for kind, path in paths.items():
                    for tag, origin in (("before", args.before),("after", args.after)):
                        page.goto(origin + path, wait_until="domcontentloaded")
                        try:
                            page.evaluate("Promise.race([document.fonts.ready, new Promise(r => setTimeout(r,1500))])")
                        except Exception:
                            pass
                        page.screenshot(path=args.output / f"{kind}-{device}-{tag}.jpg", type="jpeg",
                                        quality=70, animations="disabled")
            page.close()
            print(device, "20 localized pages passed layout, content and SEO checks", flush=True)
        browser.close()
    for kind, path in paths.items():
        timings = {label: [] for label in ("before", "after")}
        for i in range(26):
            for label in timings:
                t = perf_counter()
                raw = fetch(getattr(args, label) + path)
                if i >= 6:
                    timings[label].append((1000 * (perf_counter() - t), len(raw)))
        print(kind, {k: (round(median(v for v, _ in values), 2),
                         round(sorted(v for v, _ in values)[18], 2), values[-1][1])
                      for k, values in timings.items()})


if __name__ == "__main__":
    main()
