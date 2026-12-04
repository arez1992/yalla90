// Renders a template to JPEG with a headless Chromium (Playwright) on the server.
import { chromium, type Browser } from "playwright-core";
import type { Env } from "../env";

let browser: Browser | null = null;

async function getBrowser() {
  if (!browser || !browser.isConnected()) browser = await chromium.launch({ args: ["--no-sandbox"], executablePath: process.env.CHROME_PATH || undefined });
  return browser;
}

export async function renderPng(_env: Env, html: string, height = 1350): Promise<ArrayBuffer> {
  const page = await (await getBrowser()).newPage({ viewport: { width: 1080, height }, deviceScaleFactor: 1 });
  try {
    await page.setContent(html, { waitUntil: "networkidle", timeout: 30000 });
    // Wait for the web fonts so text never renders in a fallback font.
    await page.evaluate("document.fonts.ready");
    // JPEG: Instagram publishing only accepts JPEG images.
    const shot = await page.screenshot({ type: "jpeg", quality: 92 });
    return shot.buffer.slice(shot.byteOffset, shot.byteOffset + shot.byteLength) as ArrayBuffer;
  } finally {
    await page.close();
  }
}

export async function saveImage(env: Env, key: string, img: ArrayBuffer): Promise<string> {
  const r2Key = `posts/${key.replace(/[^a-zA-Z0-9_-]/g, "_")}.jpg`;
  await env.MEDIA.put(r2Key, img, { httpMetadata: { contentType: "image/jpeg" } });
  return r2Key;
}

/** Close the browser so a run can end. */
export async function closeBrowser() {
  if (browser) await browser.close().catch(() => {});
  browser = null;
}
