// Adapter for your posting API (Facebook Page, Instagram, TikTok).
// PLACEHOLDER request shape until we see your API's real format.
import type { Env } from "../env";

export type Platform = "facebook" | "instagram" | "tiktok";
export const PLATFORMS: Platform[] = ["facebook", "instagram", "tiktok"];

export interface PublishResult { platform: Platform; ok: boolean; id?: string; error?: string }

export async function publish(env: Env, imageUrl: string, caption: string): Promise<PublishResult[]> {
  if (!env.POSTING_API_URL) throw new Error("POSTING_API_URL is not set");
  const results: PublishResult[] = [];
  for (const platform of PLATFORMS) {
    try {
      const res = await fetch(`${env.POSTING_API_URL.replace(/\/$/, "")}/${platform}`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${env.POSTING_API_KEY}` },
        body: JSON.stringify({ image_url: imageUrl, caption }),
      });
      const body = await res.text();
      results.push(res.ok ? { platform, ok: true, id: safeId(body) } : { platform, ok: false, error: `${res.status} ${body.slice(0, 300)}` });
    } catch (e) {
      results.push({ platform, ok: false, error: String(e) });
    }
  }
  return results;
}

function safeId(body: string): string | undefined {
  try { return String(JSON.parse(body).id ?? ""); } catch { return undefined; }
}
