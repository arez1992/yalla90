// Watches official club Instagram accounts through Meta's Business Discovery API
// (same method as the yalla90-automation Worker). Only captions and links are read; photos are never reused.
import type { Env } from "../env";
import type { NewsItem } from "../types";

export async function clubPosts(env: Env): Promise<NewsItem[]> {
  const users = env.CLUB_ACCOUNTS.split(",").map((s) => s.trim()).filter((u) => /^[a-z0-9._]{1,30}$/i.test(u));
  const out: NewsItem[] = [];
  for (const user of users) {
    try {
      const u = new URL(`https://graph.facebook.com/v27.0/${env.INSTAGRAM_ACCOUNT_ID}`);
      u.searchParams.set("fields", `business_discovery.username(${user}){username,media.limit(5){id,caption,timestamp,permalink}}`);
      const res = await fetch(u, { headers: { Authorization: `Bearer ${env.FACEBOOK_PAGE_ACCESS_TOKEN}` } });
      if (!res.ok) continue;
      const media: any[] = (await res.json<any>())?.business_discovery?.media?.data ?? [];
      for (const m of media) {
        if (!m.caption) continue;
        // Only fairly recent posts (last 3 hours).
        if (Date.now() - Date.parse(m.timestamp) > 3 * 3600e3) continue;
        out.push({ id: `ig:${m.id}`, source: `@${user} (official Instagram)`, title: m.caption.split("\n")[0].slice(0, 200), summary: m.caption.slice(0, 1000), url: m.permalink, publishedAt: m.timestamp });
      }
    } catch (e) {
      console.warn("club account failed", user, e);
    }
  }
  return out;
}
