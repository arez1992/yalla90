"""Capture the Corporate WebGL build without provider egress."""
import argparse
import asyncio
import json
from pathlib import Path
from time import perf_counter

from playwright.async_api import async_playwright


async def check(browser, profile, device, url, output):
    context = await browser.new_context(**device, reduced_motion="reduce")
    page = await context.new_page()
    browser_errors, corporate_requests, timings = [], [], {}

    async def isolate(route):
        if route.request.url.startswith(url + "/"):
            await route.continue_()
        else:
            await route.abort()

    page.on("pageerror", lambda error: browser_errors.append(str(error)))
    page.on("request", lambda request: corporate_requests.append((request.method, request.url))
            if "/api/admin/corporate" in request.url else None)
    await page.route("**/*", isolate)
    await page.goto(url + "/admin", wait_until="domcontentloaded")
    await page.locator("#lem").fill("owner@example.test")
    await page.locator("#lpw").fill("test-browser-only-password")
    await page.locator("#loginF button[type=submit]").click()
    viewport = page.locator("#v-corp")
    started = perf_counter()
    await page.locator('#tabs [data-v="corp"]').click()
    await viewport.locator("[data-renderer=webgl] [data-rendered=true]").wait_for(timeout=25000)
    timings["first_office_ms"] = round((perf_counter() - started) * 1000)
    await viewport.locator("[data-corporate-language]").select_option("en")
    await viewport.locator("[data-renderer=webgl] [data-rendered=true]").wait_for(timeout=25000)

    async def capture(name):
        assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        await page.screenshot(path=output / f"{profile}-{name}.png", animations="disabled")

    assert await viewport.locator("[data-office]").count() == 12
    await capture("headquarters")
    if profile == "desktop":
        for item in await viewport.locator("[data-office]").all():
            await item.press("Enter")
            assert await viewport.locator(".hq-details h3").is_visible()
    cro=viewport.locator('[data-office="CRO"]')
    await (cro.tap() if profile=="iphone" else cro.click())
    assert "CRO" in await viewport.locator(".hq-details h3").inner_text()
    surface = viewport.locator(".hq-surface")
    timings["draw_calls"] = int(await surface.get_attribute("data-draw-calls"))
    timings["triangles"] = int(await surface.get_attribute("data-triangles"))
    assert timings["draw_calls"] < 110, timings
    await viewport.locator(".hq-details").scroll_into_view_if_needed()
    await capture("office-detail")
    await viewport.locator(".hq-camera summary").click()
    controls = viewport.locator(".hq-controls")
    old = await cro.get_attribute("style")
    rotation_started = perf_counter()
    await controls.get_by_role("button", name="Rotate", exact=True).click()
    await page.wait_for_function(
        "old => document.querySelector('[data-office=CRO]').getAttribute('style') !== old", arg=old)
    timings["rotation_action_ms"] = round((perf_counter() - rotation_started) * 1000)
    await controls.get_by_role("button", name="Reset view", exact=True).click()
    await controls.get_by_role("button", name="List / Office", exact=True).click()
    assert await viewport.locator(".hq-list button").count() == 12
    assert not await viewport.locator(".hq-webgl").is_visible()
    await controls.get_by_role("button", name="List / Office", exact=True).click()

    await viewport.locator('[data-view="management"]').click()
    await viewport.get_by_role("heading", name="Monthly AI spend", exact=True).wait_for()
    assert await viewport.locator(".cc-directory-row").count() == 12
    if profile == "iphone":
        await viewport.locator("[data-corporate-language]").select_option("ar")
        await viewport.get_by_text("لا توجد مهام في قائمة الانتظار", exact=True).wait_for()
        assert await viewport.locator(".cc-shell").get_attribute("dir") == "rtl"
    await capture("management")
    await viewport.locator("[data-corporate-language]").select_option("en")
    await viewport.locator('[data-view="social"]').click()
    await viewport.get_by_text("Live dispatch disabled. Reviews and drafts remain private.", exact=True).wait_for()
    await capture("social")

    await page.locator('#tabs [data-v="se"]').click()
    settings = page.locator("#corporate-provider-settings")
    for provider in ("OpenAI", "Google Gemini", "Facebook", "Instagram", "Buffer / TikTok"):
        await settings.get_by_role("heading", name=provider, exact=True).wait_for()
    assert await settings.locator('input[type="password"]').count() == 5
    if profile == "iphone":
        await settings.locator("[data-corporate-language]").select_option("ar")
        await settings.get_by_role("heading", name="الإعدادات وواجهات API", exact=True).wait_for()
    await settings.locator(".cc-hero").evaluate("el => el.scrollIntoView({block: 'start'})")
    await capture("settings")

    await page.locator('#tabs [data-v="corp"]').click()
    await viewport.locator('[data-view="management"]').click()
    await viewport.locator(".cc-toolbar button").nth(4).click()
    await viewport.locator("[data-corporate-language]").select_option("ku")
    budget = viewport.get_by_role("heading", name="ڕێکخستنی بودجە", exact=True).locator("..")
    await budget.wait_for()
    assert await budget.locator('[name="monthly"]').input_value() == "15.00"
    await budget.evaluate("el => el.previousElementSibling.scrollIntoView({block: 'start'})")
    await capture("sorani-budget")
    await viewport.locator(".cc-toolbar button").nth(5).click()
    await viewport.get_by_text("هیچ داواکارییەک چاوەڕوانی پەسەندکردن نییە", exact=True).wait_for()
    await viewport.get_by_role("heading",name="پەسەندکردنە وردەکانی خاوەن",exact=True).evaluate(
        "el => el.scrollIntoView({block: 'center'})")
    assert await viewport.locator('select[name="category"] option:checked').inner_text() == "خەرجکردن"
    await capture("sorani-approvals")
    assert await viewport.locator("pre").count() == 0
    assert not browser_errors, browser_errors
    assert all(method == "GET" for method, _ in corporate_requests)
    results = await page.evaluate("""() => {
      const rows=performance.getEntriesByType('resource').filter(row=>row.name.includes('/corporate-assets/'));
      return {resource_count:rows.length,encoded_bytes:rows.reduce((sum,row)=>sum+row.encodedBodySize,0)};
    }""")
    print(json.dumps({"profile": profile, **timings, **results,
                      "corporate_get_requests": len(corporate_requests)}), flush=True)
    await context.close()


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("output", type=Path)
    parser.add_argument("--webkit", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as pw:
        if args.webkit:
            browser = await pw.webkit.launch()
            await check(browser, "iphone", dict(pw.devices["iPhone 13"]), args.url, args.output)
        else:
            browser = await pw.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox", "--enable-unsafe-swiftshader"])
            await check(browser, "desktop", {"viewport": {"width": 1440, "height": 1000}}, args.url, args.output)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
