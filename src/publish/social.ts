// Publishing through the Meta Graph API with your FACEBOOK_PAGE_ACCESS_TOKEN
// (one Page token works for both the Facebook Page and its linked Instagram account).
// The program runs on a home computer with no public address, so:
//   1. the image file is uploaded directly to the Facebook Page,
//   2. Instagram and Buffer (TikTok) get the public link of that Facebook photo.
import type { Env } from "../env";
import { postToTikTok } from "./buffer";

export type Platform = "facebook" | "instagram" | "tiktok";
export interface PublishResult { platform: Platform; ok: boolean; id?: string; error?: string; skipped?: boolean }

const GRAPH = "https://graph.facebook.com/v27.0";

async function graph(env: Env, path: string, params: Record<string, string> | FormData, method: "GET" | "POST" = "POST") {
  const isForm = params instanceof FormData;
  const url = method === "GET" ? `${GRAPH}${path}?${new URLSearchParams(params as Record<string, string>)}` : `${GRAPH}${path}`;
  const res = await fetch(url, {
    method,
    headers: { Authorization: `Bearer ${env.FACEBOOK_PAGE_ACCESS_TOKEN}` },
    body: method === "POST" ? (isForm ? params : new URLSearchParams(params as Record<string, string>)) : undefined,
  });
  const json = (await res.json()) as any;
  if (!res.ok || json.error) throw new Error(`Graph ${path}: ${json.error?.message ?? res.status}`);
  return json;
}

async function pageId(env: Env): Promise<string> {
  if (env.FACEBOOK_PAGE_ID) return env.FACEBOOK_PAGE_ID;
  return (await graph(env, "/me", { fields: "id" }, "GET")).id;
}

/** Uploads the image to the Page. Returns the post id and a public link to the photo. */
async function facebook(env: Env, image: Buffer, caption: string, publish: boolean) {
  const form = new FormData();
  form.append("source", new Blob([new Uint8Array(image)], { type: "image/jpeg" }), "post.jpg");
  form.append("message", caption);
  form.append("published", publish ? "true" : "false");
  const r = await graph(env, `/${await pageId(env)}/photos`, form);
  const info = await graph(env, `/${r.id}`, { fields: "images" }, "GET");
  const best = (info.images as { source: string; width: number }[]).sort((a, b) => b.width - a.width)[0];
  return { id: (r.post_id ?? r.id) as string, url: best.source };
}

async function instagram(env: Env, imageUrl: string, caption: string): Promise<string> {
  const ig = env.INSTAGRAM_ACCOUNT_ID;
  const container = await graph(env, `/${ig}/media`, { image_url: imageUrl, caption });
  for (let i = 0; i < 10; i++) {
    const s = await graph(env, `/${container.id}`, { fields: "status_code" }, "GET");
    if (s.status_code === "FINISHED") break;
    if (s.status_code === "ERROR" || s.status_code === "EXPIRED") throw new Error(`Instagram container ${s.status_code}`);
    await new Promise((r) => setTimeout(r, 2000));
  }
  return (await graph(env, `/${ig}/media_publish`, { creation_id: container.id })).id;
}

export async function publish(env: Env, image: Buffer, caption: string): Promise<PublishResult[]> {
  if (!env.FACEBOOK_PAGE_ACCESS_TOKEN) throw new Error("FACEBOOK_PAGE_ACCESS_TOKEN is not set");
  const platforms = env.PLATFORMS.split(",").map((s) => s.trim());
  const out: PublishResult[] = [];

  // Facebook first: it also gives the public image link the others need.
  // If Facebook is switched off, the photo is uploaded unpublished just to get the link.
  let url: string;
  try {
    const fb = await facebook(env, image, caption, platforms.includes("facebook"));
    url = fb.url;
    if (platforms.includes("facebook")) out.push({ platform: "facebook", ok: true, id: fb.id });
  } catch (e) {
    return [{ platform: "facebook", ok: false, error: String(e).slice(0, 300) }];
  }

  if (platforms.includes("instagram")) {
    try { out.push({ platform: "instagram", ok: true, id: await instagram(env, url, caption) }); }
    catch (e) { out.push({ platform: "instagram", ok: false, error: String(e).slice(0, 300) }); }
  }
  if (platforms.includes("tiktok")) {
    if (!env.BUFFER_API_KEY || !env.BUFFER_TIKTOK_CHANNEL_ID) out.push({ platform: "tiktok", ok: false, skipped: true, error: "Buffer is not configured" });
    else {
      try { out.push({ platform: "tiktok", ok: true, id: await postToTikTok(env, url, caption) }); }
      catch (e) { out.push({ platform: "tiktok", ok: false, error: String(e).slice(0, 300) }); }
    }
  }
  return out;
}
