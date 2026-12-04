// Publishing through the Meta Graph API with your existing FACEBOOK_PAGE_ACCESS_TOKEN
// (one Page token works for both the Facebook Page and its linked Instagram account).
// TikTok goes through Buffer (src/publish/buffer.ts).
import type { Env } from "../env";
import { postToTikTok } from "./buffer";

export type Platform = "facebook" | "instagram" | "tiktok";
export interface PublishResult { platform: Platform; ok: boolean; id?: string; error?: string; skipped?: boolean }

const GRAPH = "https://graph.facebook.com/v27.0";

async function graph(env: Env, path: string, params: Record<string, string>, method: "GET" | "POST" = "POST") {
  const body = new URLSearchParams(params);
  const url = method === "GET" ? `${GRAPH}${path}?${body}` : `${GRAPH}${path}`;
  const res = await fetch(url, {
    method,
    headers: { Authorization: `Bearer ${env.FACEBOOK_PAGE_ACCESS_TOKEN}`, ...(method === "POST" ? { "Content-Type": "application/x-www-form-urlencoded" } : {}) },
    body: method === "POST" ? body : undefined,
  });
  const json = ((await res.json()) as any);
  if (!res.ok || json.error) throw new Error(`Graph ${path}: ${json.error?.message ?? res.status}`);
  return json;
}

async function pageId(env: Env): Promise<string> {
  if (env.FACEBOOK_PAGE_ID) return env.FACEBOOK_PAGE_ID;
  return (await graph(env, "/me", { fields: "id" }, "GET")).id;
}

async function facebook(env: Env, imageUrl: string, caption: string): Promise<PublishResult> {
  const r = await graph(env, `/${await pageId(env)}/photos`, { url: imageUrl, message: caption, published: "true" });
  return { platform: "facebook", ok: true, id: r.post_id ?? r.id };
}

async function instagram(env: Env, imageUrl: string, caption: string): Promise<PublishResult> {
  const ig = env.INSTAGRAM_ACCOUNT_ID;
  const container = await graph(env, `/${ig}/media`, { image_url: imageUrl, caption });
  // Wait until Instagram has fetched the image.
  for (let i = 0; i < 10; i++) {
    const s = await graph(env, `/${container.id}`, { fields: "status_code" }, "GET");
    if (s.status_code === "FINISHED") break;
    if (s.status_code === "ERROR" || s.status_code === "EXPIRED") throw new Error(`Instagram container ${s.status_code}`);
    await new Promise((r) => setTimeout(r, 2000));
  }
  const r = await graph(env, `/${ig}/media_publish`, { creation_id: container.id });
  return { platform: "instagram", ok: true, id: r.id };
}

export async function publish(env: Env, imageUrl: string, caption: string): Promise<PublishResult[]> {
  if (!env.FACEBOOK_PAGE_ACCESS_TOKEN) throw new Error("FACEBOOK_PAGE_ACCESS_TOKEN is not set");
  const out: PublishResult[] = [];
  const platforms = env.PLATFORMS.split(",").map((s) => s.trim());
  for (const [name, fn] of [["facebook", facebook], ["instagram", instagram]] as const) {
    if (!platforms.includes(name)) continue;
    try { out.push(await fn(env, imageUrl, caption)); }
    catch (e) { out.push({ platform: name, ok: false, error: String(e).slice(0, 300) }); }
  }
  if (platforms.includes("tiktok")) {
    if (!env.BUFFER_API_KEY || !env.BUFFER_TIKTOK_CHANNEL_ID) out.push({ platform: "tiktok", ok: false, skipped: true, error: "Buffer is not configured" });
    else {
      try { out.push({ platform: "tiktok", ok: true, id: await postToTikTok(env, imageUrl, caption) }); }
      catch (e) { out.push({ platform: "tiktok", ok: false, error: String(e).slice(0, 300) }); }
    }
  }
  return out;
}
