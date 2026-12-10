"""Compare two versions under the same browser URL and public inputs."""
import asyncio
from collections import Counter
import hashlib
import io
import json
import sys
from urllib.request import urlopen

from PIL import Image, ImageChops
from playwright.async_api import async_playwright

LANGUAGES = ("en", "ar", "ku", "es", "pt", "fr", "tr", "fa", "id", "hi")
WIDTHS = (320, 375, 390, 1440)


async def check(browser, width, before, after, generated, mode):
    context = await browser.new_context(viewport={"width": width, "height": 900},
                                        has_touch=width < 500, timezone_id="UTC",
                                        reduced_motion="reduce", color_scheme="light")
    if mode == "fixed-scroll":
        await context.add_init_script("""
            const original = Element.prototype.scrollIntoView;
            Element.prototype.scrollIntoView = function(...args) {
                if (!this.closest('#days, #lgs')) return original.apply(this, args);
            };
        """)
    page = await context.new_page()
    await page.clock.set_fixed_time(generated)
    document = b""
    async def serve(route):
        url = route.request.url
        if route.request.is_navigation_request():
            await route.fulfill(body=document, content_type="text/html; charset=utf-8")
        elif url.startswith(before+"/api/live"):
            await route.fulfill(json={"live": {}, "done": []})
        elif url.startswith(before+"/"):
            await route.continue_()
        else:
            await route.abort()
    await page.route("**/*", serve)
    results = []
    for language in LANGUAGES:
        path = "/" if language == "en" else "/lang/" + language
        docs = []
        for host in (before, after):
            with urlopen(host + path, timeout=15) as r:
                docs.append(r.read().replace(after.encode(), before.encode()))
        images = []
        for document in (*docs, docs[0]):
            await page.goto(before + path, wait_until="networkidle")
            await page.evaluate("""async () => {
                await document.fonts.ready;
                document.getElementById('days').scrollTo({left:0,behavior:'instant'});
                document.getElementById('lgs').scrollTo({left:0,behavior:'instant'});
                window.scrollTo({top:0,behavior:'instant'});
                await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
            }""")
            await page.wait_for_timeout(350)
            # Sample multiple full paints with the application and browser CSS intact.
            # Require a repeated modal frame so a compositor outlier cannot certify parity.
            frames = {}
            frequencies = Counter()
            for _ in range(5 if mode == "majority" else 1):
                shot = Image.open(io.BytesIO(await page.screenshot(
                    animations="disabled", full_page=True))).convert("RGB")
                signature = hashlib.sha256(shot.tobytes()).digest()
                frames[signature] = shot
                frequencies[signature] += 1
                if mode == "majority" and frequencies[signature] >= 3:
                    break
            top, frequency = frequencies.most_common(1)[0]
            if mode == "majority" and frequency < 3:
                print(json.dumps({"unsettled": language, "width": width}), flush=True)
            if mode == "fixed-scroll":
                assert await page.evaluate("""() => window.scrollY === 0 &&
                    ['days','lgs'].every(id => document.getElementById(id).scrollLeft === 0)""")
            images.append(frames[top])
        delta = ImageChops.difference(images[0], images[1]).getbbox()
        control = ImageChops.difference(images[0], images[2]).getbbox()
        result = {"width": width, "language": language, "same_document": docs[0]==docs[1],
                  "baseline_candidate_diff": delta, "baseline_repeat_diff": control}
        print(json.dumps(result), flush=True)
        results.append(result)
    await context.close()
    return results


async def main(before, after, mode="single"):
    with urlopen(before + "/data.json") as response:
        generated = json.load(response)["generated"]
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path="/usr/bin/chromium", args=[
            "--no-sandbox", "--disable-gpu", "--disable-threaded-scrolling",
            "--disable-threaded-animation", "--disable-lcd-text", "--hide-scrollbars",
            "--run-all-compositor-stages-before-draw"])
        results = sum(await asyncio.gather(*(check(browser, w, before, after, generated, mode)
                                             for w in WIDTHS)), [])
        await browser.close()
    summary = {"exact": sum(not r["baseline_candidate_diff"] for r in results),
               "repeat_exact": sum(not r["baseline_repeat_diff"] for r in results),
               "same_document": sum(r["same_document"] for r in results),
               "pairs": len(results)}
    print(json.dumps(summary))
    if mode == "fixed-scroll" and set(summary.values()) != {len(WIDTHS)*len(LANGUAGES)}:
        raise SystemExit("Controlled homepage parity did not pass")


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
