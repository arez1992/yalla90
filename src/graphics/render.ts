// Renders a template to PNG with Cloudflare Browser Rendering and stores it in R2.
import puppeteer from "@cloudflare/puppeteer";
import type { Env } from "../env";

export async function renderPng(env: Env, html: string, height = 1350): Promise<ArrayBuffer> {
  const browser = await puppeteer.launch(env.BROWSER);
  try {
    const page = await browser.newPage();
    await page.setViewport({ width: 1080, height, deviceScaleFactor: 1 });
    await page.setContent(html, { waitUntil: "load" });
    // Wait for the web fonts so text never renders in a fallback font.
    await page.evaluate("document.fonts.ready");
    // JPEG: Instagram publishing only accepts JPEG images.
    const shot = await page.screenshot({ type: "jpeg", quality: 92 });
    return (shot as Uint8Array).buffer.slice(0) as ArrayBuffer;
  } finally {
    await browser.close();
  }
}

export async function saveImage(env: Env, key: string, png: ArrayBuffer): Promise<string> {
  const r2Key = `posts/${key.replace(/[^a-zA-Z0-9_-]/g, "_")}.jpg`;
  await env.MEDIA.put(r2Key, png, { httpMetadata: { contentType: "image/jpeg" } });
  return r2Key;
}
