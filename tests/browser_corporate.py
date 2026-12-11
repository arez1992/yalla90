"""Browser acceptance using an isolated admin account and no provider access."""
import argparse
from uuid import uuid4
import asyncio
import json
from pathlib import Path

from playwright.async_api import async_playwright


async def test(browser,name,options,origin,screens):
    context=await browser.new_context(**options)
    page=await context.new_page()
    async def assets(route):
        if route.request.url.startswith(origin+"/"):
            await route.continue_()
        else:
            await route.abort()
    await page.route("**/*",assets)
    errors=[]
    page.on("pageerror",lambda error:errors.append(str(error)))
    await page.goto(origin+"/admin",wait_until="domcontentloaded")
    await page.locator("#lem").fill("owner@example.test")
    await page.locator("#lpw").fill("test-browser-only-password")
    await page.locator("#loginF button[type=submit]").click()
    await page.locator('#tabs [data-v="corp"]').click()
    await page.locator('[data-view="management"]').click()
    await page.locator(".cc-toolbar button").last.wait_for()
    language=page.locator('#v-corp select[aria-label="Corporate language"]')
    for code,direction in (("ku","rtl"),("ar","rtl"),("en","ltr")):
        await language.select_option(code)
        assert await page.locator("#v-corp .cc-shell").get_attribute("dir")==direction
        assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    await page.screenshot(path=screens/f"{name}-overview.png",full_page=True)
    await page.locator(".cc-toolbar button").nth(1).click()
    await page.get_by_role("button",name="View department").last.wait_for()
    assert await page.get_by_role("button",name="View department").count()==12
    await page.get_by_role("button",name="View department").first.click()
    await page.get_by_text("Department tasks and verified reports",exact=True).wait_for()
    await page.screenshot(path=screens/f"{name}-department.png",full_page=True)
    for i,title in ((2,"Task queue"),(3,"Verified payments"),(4,"Model registry"),
                    (5,"Exact owner approvals"),(6,"Reports"),(7,"Shared memory"),(8,"Owner to CEO")):
        await page.locator(".cc-toolbar button").nth(i).click()
        await page.get_by_role("heading",name=title,exact=True).wait_for()
        assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    command=page.locator("#v-corp form").first
    title=f"Browser verification {name} {uuid4().hex[:8]}"
    await command.locator('[name="title"]').fill(title)
    await command.locator('[name="objective"]').fill("ڕاپۆرتی کۆمپانیا")
    await command.get_by_role("button",name="Create scoped command").click()
    item=page.locator("#v-corp details").filter(has_text=title).first
    await item.locator("summary").click()
    await item.get_by_role("button",name="Run locally").click()
    await page.locator("#v-corp details summary").filter(has_text=f"{title} · completed").wait_for()
    await page.locator('#tabs [data-v="se"]').click()
    await page.locator("#corporate-provider-settings").get_by_role("heading",name="Google Gemini",exact=True).wait_for()
    settings=page.locator("#corporate-provider-settings")
    for provider in ("OpenAI", "Google Gemini"):
        card=settings.get_by_role("heading",name=provider,exact=True).locator("..")
        assert await card.locator('input[type="password"]').count()==1
    await page.screenshot(path=screens/f"{name}-providers.png",full_page=True)
    assert not errors,errors
    print(json.dumps({"profile":name,"views":9,"departments":12,"languages":3,"worked_task":True}),flush=True)
    await context.close()


async def main():
    p=argparse.ArgumentParser()
    p.add_argument("origin")
    p.add_argument("screens",type=Path)
    p.add_argument("--webkit",action="store_true")
    args=p.parse_args()
    args.screens.mkdir(parents=True,exist_ok=True)
    async with async_playwright() as pw:
        if args.webkit:
            browser=await pw.webkit.launch()
            await test(browser,"iphone-webkit",dict(pw.devices["iPhone 13"]),args.origin,args.screens)
        else:
            browser=await pw.chromium.launch(executable_path="/usr/bin/chromium",args=["--no-sandbox"])
            await asyncio.gather(test(browser,"desktop",{"viewport":{"width":1440,"height":900}},args.origin,args.screens),
                                 test(browser,"android",dict(pw.devices["Pixel 7"]),args.origin,args.screens))
        await browser.close()


if __name__=="__main__":
    asyncio.run(main())
