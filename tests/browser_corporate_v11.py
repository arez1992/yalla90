"""Private test account, persisted task transfers, no social credential or provider calls."""
import argparse
import asyncio
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from time import perf_counter

from playwright.async_api import async_playwright


async def check(engine, name, options, origin, output, index):
    context=await engine.new_context(**options)
    # Render on a browser that cannot provide WebGL, without damaging SVG functionality.
    await context.add_init_script("""const original=HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext=function(kind,...args){
      return String(kind).startsWith('webgl')?null:original.call(this,kind,...args);
    }""")
    page=await context.new_page()
    errors=[]
    page.on("pageerror",lambda err:errors.append(str(err)))
    response_sizes={}
    async def assets(route):
        if route.request.url.startswith(origin+"/"):
            await route.continue_()
        else:
            await route.abort()
    async def bytelen(response):
        length=response.headers.get("content-length")
        if length and length.isdecimal():
            response_sizes[response.url]=int(length)
    page.on("response",bytelen)
    await page.route("**/*",assets)
    await page.goto(origin+"/admin",wait_until="domcontentloaded")
    await page.locator("#lem").fill("owner@example.test")
    await page.locator("#lpw").fill("test-browser-only-password")
    await page.locator("#loginF button[type=submit]").click()
    started=perf_counter()
    await page.locator('#tabs [data-v="corp"]').click()
    await page.locator('[data-office]').last.wait_for()
    elapsed=(perf_counter()-started)*1000
    viewport=page.locator("#v-corp")
    assert await viewport.locator('[data-office]').count()==12
    assert await viewport.locator('[data-view="hq"]').get_attribute("aria-pressed")=="true"
    for lang,direction in (("ku","rtl"),("ar","rtl"),("en","ltr")):
        await viewport.locator('select[data-corporate-language]').select_option(lang)
        await viewport.locator('[data-office]').last.wait_for()
        assert await viewport.locator(".cc-shell").get_attribute("dir")==direction
        assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    for role in ("CEO","COO","CFO","CTO","CMO","CDO","CCO","CPO","CRO","EDITOR","QA","BD"):
        office=viewport.locator(f'[data-office="{role}"]')
        target=office.locator(f'[data-executive="{role}"]')
        await (target.click() if name=="desktop" else target.tap())
        assert role in await viewport.locator(".hq-details h3").inner_text()
    await viewport.get_by_role("button",name="Open department",exact=True).click()
    await viewport.get_by_text("Department tasks and verified reports",exact=True).wait_for()
    await viewport.locator('[data-view="hq"]').click()
    await viewport.locator('[data-office]').last.wait_for()
    await viewport.locator(".hq-camera summary").click()
    controls=viewport.locator(".hq-controls")
    for text in ("Rotate","Zoom in","→","Reset view","List / Office"):
        await controls.get_by_role("button",name=text,exact=True).click()
    assert await viewport.locator(".hq-list").is_visible()
    assert await viewport.locator(".hq-stage svg").is_hidden()
    await controls.get_by_role("button",name="List / Office",exact=True).click()
    assert await viewport.locator(".hq-stage svg").is_visible()
    await page.screenshot(path=output/f"{name}-headquarters.png",full_page=True,animations="disabled")
    await viewport.locator('[data-view="social"]').click()
    await viewport.get_by_text("Verified-result content draft",exact=True).wait_for()
    public=await (await context.request.get(origin+"/data.json")).json()
    fixtures=[str(r["id"]) for r in public["past"] if r.get("settlement")]
    form=viewport.locator("form").filter(has_text="Published settled match ID")
    await form.locator('[name="fixture"]').fill(fixtures[index])
    await form.locator('[name="due"]').fill((datetime.now(timezone.utc)+timedelta(minutes=20)).isoformat())
    await form.get_by_role("button",name="Create evidence-bound draft").click()
    await viewport.get_by_text("draft-created",exact=True).first.wait_for()
    await viewport.locator("details").filter(has_text="Facebook · draft").first.locator("summary").click()
    page.once("dialog",lambda dialog:dialog.accept())
    await viewport.get_by_role("button",name="Confirm QA review").click()
    await viewport.locator("details summary").filter(has_text="Facebook · validated").first.wait_for()
    await page.screenshot(path=output/f"{name}-social.png",full_page=True,animations="disabled")
    await viewport.locator('[data-view="hq"]').click()
    await viewport.locator('[data-office]').last.wait_for()
    await viewport.locator("[data-transfer]").first.wait_for(state="attached")
    await page.emulate_media(reduced_motion="reduce")
    await viewport.get_by_role("button",name="Refresh",exact=True).click()
    await viewport.locator('[data-office]').last.wait_for()
    await viewport.locator("[data-transfer]").first.wait_for(state="detached")
    await page.locator('#tabs [data-v="se"]').click()
    settings=page.locator('#corporate-provider-settings')
    await settings.get_by_role("heading",name="Buffer / TikTok",exact=True).wait_for()
    assert await settings.locator('input[type="password"]').count()==5
    await settings.screenshot(path=output/f"{name}-settings.png",animations="disabled")
    await page.route("**/api/admin/corporate/office",lambda route:route.abort())
    await page.locator('#tabs [data-v="corp"]').click()
    await viewport.get_by_text("Connection unavailable",exact=True).wait_for()
    assert not errors,errors
    print(json.dumps({"profile":name,"offices":12,"open_ms":round(elapsed),"transfer":True,
                      "documented_response_bytes":sum(response_sizes.values())}),flush=True)
    await context.close()


async def main():
    p=argparse.ArgumentParser()
    p.add_argument("origin")
    p.add_argument("output",type=Path)
    p.add_argument("--webkit",action="store_true")
    p.add_argument("--fixture-offset",type=int,default=0)
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    async with async_playwright() as pw:
        if args.webkit:
            browser=await pw.webkit.launch()
            await check(browser,"iphone",dict(pw.devices["iPhone 13"]),args.origin,args.output,args.fixture_offset+1)
        else:
            browser=await pw.chromium.launch(executable_path="/usr/bin/chromium",args=["--no-sandbox"])
            await check(browser,"desktop",{"viewport":{"width":1440,"height":1000}},args.origin,args.output,args.fixture_offset)
        await browser.close()


if __name__=="__main__":
    asyncio.run(main())
