"""Run with two local servers sharing the same public snapshot and isolated DBs."""
import asyncio
import io
import json
import os
import sys
from urllib.request import urlopen

from PIL import Image, ImageChops
from playwright.async_api import async_playwright

LANGUAGES = ("en","ar","ku","es","pt","fr","tr","fa","id","hi")
TABS = ("prematch","summary","predictions","power","success-rate","lineups","h2h","table")


async def profile(browser, width, before, after, snapshot):
    context = await browser.new_context(viewport={"width":width,"height":900},
        has_touch=width<500, timezone_id="UTC", reduced_motion="reduce", color_scheme="light")
    page = await context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    await page.clock.set_fixed_time(snapshot["generated"])

    async def route(request):
        if request.request.url.startswith((before+"/",after+"/")):
            if request.request.url.endswith("/api/live"):
                return await request.fulfill(json={"live":{},"done":[]})
            return await request.continue_()
        await request.abort()
    await page.route("**/*",route)
    parity = misses = tabs = 0
    for index, language in enumerate(LANGUAGES):
        home = "/" if language=="en" else "/lang/"+language
        match = ("" if language=="en" else home)+"/match/1635749"
        photos = []
        for host in (before,after):
            assert (await page.goto(host+home,wait_until="networkidle")).status==200
            assert await page.locator("main .mc").count()==0
            await page.evaluate("""async () => {
                await document.fonts.ready;
                for (const id of ['days','lgs']) document.getElementById(id).scrollTo({left:0,behavior:'instant'});
                window.scrollTo({top:0,behavior:'instant'});
                await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
            }""")
            photos.append(Image.open(io.BytesIO(await page.screenshot(animations="disabled", full_page=True))).convert("RGB"))
        if ImageChops.difference(*photos).getbbox():
            misses += 1
            for i,image in enumerate(photos):
                image.save(f"/workspace/v5-qa/parity-{width}-{language}-{i}.png")
        else:
            parity += 1
        assert (await page.goto(after+match,wait_until="domcontentloaded")).status==200
        title=await page.locator("h1").inner_text()
        for tab in TABS:
            if tab != "prematch":
                link=page.locator(f'.mc-nav a[href="{match}?tab={tab}"]')
                await (link.tap() if width<500 else link.click())
                await page.wait_for_url(after+match+"?tab="+tab)
            assert await page.locator("[data-match-tab]").get_attribute("data-match-tab")==tab
            assert await page.locator('.mc-nav a').count()==8
            assert await page.locator('h1').inner_text()==title
            assert await page.locator("#days,#lgs,#feat,#acc,#recent").count()==0
            assert await page.locator('link[rel="canonical"]').get_attribute('href')==after+match
            assert await page.locator('link[rel="alternate"]').count()==11
            assert await page.locator("html").get_attribute("dir")==("rtl" if language in ("ar","ku","fa") else "ltr")
            assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if tab=="lineups":
                assert await page.locator(".mc-pitch .mc-player").count()==22
            elif tab=="summary":
                assert await page.locator(".mc-timeline li").count()==1
                assert await page.locator(".mc-compare").count()==1
            elif tab=="power":
                assert await page.locator("#mc-power").count()==1
                assert "Elo " not in await page.locator("#mc-power").inner_text()
            elif tab=="table":
                assert await page.locator("tr[data-playing]").count()==2
            elif tab=="h2h":
                assert await page.locator(".mc-body details").count()==3
            elif tab=="predictions":
                assert await page.locator(".mc-body #list").count()==1
            tabs += 1
            if language=="en" and width in (390,1440) and os.environ.get("CAPTURE_V5")=="1":
                await page.screenshot(path=f"/workspace/v5-qa/tab-{width}-{tab}.png",animations="disabled")
        await page.reload(wait_until="domcontentloaded")
        assert await page.locator('[data-match-tab="table"]').count()==1
        await page.go_back(wait_until="domcontentloaded")
        assert await page.locator('[data-match-tab="h2h"]').count()==1
        await page.go_forward(wait_until="domcontentloaded")
        assert await page.locator('[data-match-tab="table"]').count()==1
        next_language=LANGUAGES[(index+1)%len(LANGUAGES)]
        translated = ("" if next_language=="en" else "/lang/"+next_language)+"/match/1635749"
        await page.locator("#lang").select_option("ckb" if next_language=="ku" else next_language)
        await page.wait_for_url(after+translated+"?tab=table")
        assert await page.locator('[data-match-tab="table"]').count()==1
    assert not errors,errors
    print(json.dumps({"width":width,"tabs":tabs,"homepage_pixel_equal":parity,"homepage_pixel_mismatch":misses}),flush=True)
    await context.close()


async def main(before,after):
    with urlopen(after+"/data.json") as response:
        snapshot=json.load(response)
    async with async_playwright() as p:
        browser=await p.chromium.launch(executable_path="/usr/bin/chromium",args=["--no-sandbox","--disable-gpu","--run-all-compositor-stages-before-draw"])
        await asyncio.gather(*(profile(browser,width,before,after,snapshot) for width in (320,375,390,1440)))
        await browser.close()

if __name__=="__main__":
    asyncio.run(main(*sys.argv[1:]))
