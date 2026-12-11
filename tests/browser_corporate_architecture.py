"""Read-only tests and browser captures for the architectural approval preview."""
import argparse
import asyncio
import json
from pathlib import Path
from time import perf_counter

from playwright.async_api import async_playwright

FLOORS = {
    "1": {"CTO", "CDO", "CPO", "EDITOR", "CMO", "BD"},
    "2": {"CFO", "CRO", "COO", "CCO", "CEO", "QA"},
}


async def verify(browser, options, origin, name, output):
    context = await browser.new_context(**options, reduced_motion="reduce")
    page = await context.new_page()
    errors = []
    requests = []
    page.on("pageerror", lambda error: errors.append(str(error)))

    async def isolate(route):
        if route.request.url.startswith(origin + "/"):
            requests.append((route.request.method, route.request.url))
            await route.continue_()
        else:
            await route.abort()

    await page.route("**/*", isolate)
    await page.goto(origin + "/admin", wait_until="domcontentloaded")
    await page.locator("#lem").fill("owner@example.test")
    await page.locator("#lpw").fill("test-browser-only-password")
    await page.locator("#loginF button").click()
    start = perf_counter()
    await page.locator('#tabs [data-v="corp"]').click()
    surface = page.locator(".hq-surface")
    await surface.locator("canvas").wait_for(timeout=25000)
    await page.wait_for_selector(".hq-surface[data-rendered=true]", timeout=25000)
    initial_ms = round((perf_counter() - start) * 1000)
    await page.locator("[data-corporate-language]").select_option("en")
    await page.wait_for_selector(".hq-surface[data-rendered=true]", timeout=25000)
    assert await surface.get_attribute("data-level") == "both"
    assert await page.locator("[data-office]").count() == 12
    assert await page.locator(".hq-brain-caption").count() == 1
    await page.screenshot(path=output / f"{name}-both.png", animations="disabled")
    for floor, expected in FLOORS.items():
        await page.locator(f'[data-level-choice="{floor}"]').click()
        assert await surface.get_attribute("data-level") == floor
        assert await page.locator(f'[data-level-choice="{floor}"]').get_attribute("aria-pressed") == "true"
        labels = await surface.locator("[data-office]:not([hidden])").evaluate_all(
            "nodes => nodes.map(node => node.dataset.office)"
        )
        assert set(labels) == expected
        await page.screenshot(path=output / f"{name}-level-{floor}.png", animations="disabled")
        for role in expected:
            await surface.locator(f'[data-office="{role}"]').press("Enter")
            assert role in await page.locator(".hq-details h3").inner_text()
        role = "CTO" if floor == "1" else "CEO"
        button = surface.locator(f'[data-office="{role}"]')
        await (button.tap() if options.get("has_touch") else button.click())
        assert role in await page.locator(".hq-details h3").inner_text()
        await page.locator(".hq-details").scroll_into_view_if_needed()
        await page.screenshot(path=output / f"{name}-{role.lower()}.png", animations="disabled")
        await page.locator(".hq-close").click()
        # Route a pointer to the mesh beneath the role plaque and verify the real ray hit.
        await page.locator(f'[data-level-choice="{floor}"]').click()
        await button.scroll_into_view_if_needed()
        bounds = await button.bounding_box()
        await button.evaluate("node => node.style.pointerEvents = 'none'")
        await page.mouse.click(bounds["x"] + bounds["width"] / 2, bounds["y"] + bounds["height"] / 2)
        await button.evaluate("node => node.style.removeProperty('pointer-events')")
        assert role in await page.locator(".hq-details h3").inner_text()
        await page.locator(".hq-close").click()
    await page.locator('[data-level-choice="both"]').click()
    await page.get_by_role("button", name="Roof", exact=True).click()
    assert await surface.get_attribute("data-roof") == "true"
    await page.get_by_role("button", name="Roof", exact=True).click()
    await page.locator(".hq-camera summary").click()
    before = await surface.locator('[data-office="CEO"]').get_attribute("style")
    start = perf_counter()
    await page.get_by_role("button", name="Rotate", exact=True).click()
    await page.wait_for_function("before => document.querySelector('[data-office=CEO]').getAttribute('style') !== before",
                                 arg=before)
    rotate_ms = round((perf_counter() - start) * 1000)
    await page.get_by_role("button", name="List / Office", exact=True).click()
    assert await page.locator(".hq-list button").count() == 12
    assert not await surface.is_visible()
    await page.locator(".hq-list [data-department=CRO]").click()
    assert "CRO" in await page.locator(".hq-details h3").inner_text()
    for language in ("ku", "ar"):
        await page.locator("[data-corporate-language]").select_option(language)
        assert await page.locator(".cc-shell").get_attribute("dir") == "rtl"
        assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors, errors
    assert all(method == "GET" for method, url in requests if "/corporate" in url)
    print(json.dumps({"profile": name, "initial_ms": initial_ms, "rotation_ms": rotate_ms,
                      "draw_calls": await surface.get_attribute("data-draw-calls"),
                      "triangles": await surface.get_attribute("data-triangles"),
                      "roles": 12, "floor_views": 3, "provider_requests": 0}), flush=True)
    await context.close()


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("origin")
    parser.add_argument("output", type=Path)
    parser.add_argument("--webkit", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    async with async_playwright() as pw:
        if args.webkit:
            browser = await pw.webkit.launch()
            await verify(browser, dict(pw.devices["iPhone 13"]), args.origin, "iphone", args.output)
        else:
            browser = await pw.chromium.launch(executable_path="/usr/bin/chromium",
                                              args=["--no-sandbox", "--enable-unsafe-swiftshader"])
            await verify(browser, {"viewport": {"width": 1440, "height": 1000}},
                         args.origin, "desktop", args.output)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
