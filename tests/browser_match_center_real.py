"""Exercise provider-backed Match Center tabs in desktop and mobile browser engines."""
import argparse
import asyncio
import json
from pathlib import Path

from playwright.async_api import async_playwright

LANGUAGES = ("en","ar","ku","es","pt","fr","tr","fa","id","hi")
TABS = ("prematch","summary","predictions","power","success-rate","lineups","h2h","table")


async def profile(browser, name, options, origin, fixture, output):
    context = await browser.new_context(**options)
    page = await context.new_page()
    errors = []
    page.on("pageerror",lambda error: errors.append(str(error)))
    async def filter_assets(route):
        if route.request.url.startswith(origin+"/"):
            await route.continue_()
        else:
            await route.abort()
    await page.route("**/*",filter_assets)
    count = 0
    for language in LANGUAGES:
        prefix = "" if language == "en" else "/lang/"+language
        base = f"{origin}{prefix}/match/{fixture}"
        assert (await page.goto(base,wait_until="domcontentloaded")).status == 200
        for key in TABS:
            url = base if key == "prematch" else base+"?tab="+key
            if key != "prematch":
                link = page.locator(f'.mc-nav a[href$="?tab={key}"]')
                await (link.tap() if name!="desktop" else link.click())
                await page.wait_for_url(url)
            assert await page.locator("[data-match-tab]").get_attribute("data-match-tab") == key
            assert await page.locator("#days,#lgs,#feat,#acc,#recent").count() == 0
            assert await page.locator('link[rel="canonical"]').get_attribute("href") == base
            assert await page.locator("html").get_attribute("dir") == ("rtl" if language in {"ar","ku","fa"} else "ltr")
            await page.wait_for_function("""() => {
              const nav=document.querySelector('.mc-nav'), tab=nav.querySelector('[aria-current]');
              const n=nav.getBoundingClientRect(),t=tab.getBoundingClientRect();
              return t.left>=n.left-2&&t.right<=n.right+2;
            }""")
            try:
                await page.wait_for_function("document.documentElement.scrollWidth <= innerWidth",timeout=3500)
            except Exception:
                dimensions = await page.evaluate("() => [innerWidth,document.documentElement.scrollWidth,scrollX]")
                raise AssertionError((name, language, key, "horizontal layout", dimensions)) from None
            scopes = {"prematch":".mc-side","summary":".mc-timeline li",
                      "predictions":".mc-body #list","power":"#mc-power",
                      "success-rate":".mc-body td[data-rate]","lineups":".mc-pitch .mc-player",
                      "h2h":".mc-body details","table":".mc-body tr[data-playing]"}
            assert await page.locator(scopes[key]).count() > 0,(name,language,key)
            if key == "lineups":
                assert await page.locator(".mc-pitch .mc-player").count() == 22
            if key == "h2h":
                assert await page.locator(".mc-body details .intel-result").count() > 0
            if language == "en" and name != "desktop":
                await page.screenshot(path=output/f"{name}-{key}.jpg",type="jpeg",quality=68,
                                      animations="disabled")
            count += 1
    assert not errors,(name,errors)
    print(json.dumps({"browser_profile":name,"real_provider_tabs":count}),flush=True)
    await context.close()


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("origin")
    parser.add_argument("fixture")
    parser.add_argument("output",type=Path)
    parser.add_argument("--engine",choices=("webkit","chromium"),required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    async with async_playwright() as p:
        if args.engine == "webkit":
            browser = await p.webkit.launch()
            await profile(browser,"iphone-webkit",dict(p.devices["iPhone 13"]),args.origin,args.fixture,args.output)
        else:
            browser = await p.chromium.launch(executable_path="/usr/bin/chromium",args=["--no-sandbox"])
            await asyncio.gather(profile(browser,"android",dict(p.devices["Pixel 7"]),args.origin,args.fixture,args.output),
                                 profile(browser,"desktop",{"viewport":{"width":1440,"height":900}},args.origin,args.fixture,args.output))
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
