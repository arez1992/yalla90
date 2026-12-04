// News from official sports news sources via their public RSS feeds (text and links only, never their photos).
import type { Env } from "../env";
import type { NewsItem } from "../types";

export async function latestNews(env: Env): Promise<NewsItem[]> {
  const feeds = env.NEWS_FEEDS.split(",").map((s) => s.trim()).filter(Boolean);
  const out: NewsItem[] = [];
  for (const url of feeds) {
    try {
      const res = await fetch(url, { headers: { "User-Agent": "yalla90-bot/1.0" } });
      if (!res.ok) continue;
      out.push(...parseRss(await res.text(), new URL(url).hostname));
    } catch (e) {
      console.warn("feed failed", url, e);
    }
  }
  return out;
}

function tag(xml: string, name: string): string {
  const m = xml.match(new RegExp(`<${name}[^>]*>([\\s\\S]*?)</${name}>`, "i"));
  if (!m) return "";
  return m[1].replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, "$1").replace(/<[^>]+>/g, "").trim();
}

export function parseRss(xml: string, source: string): NewsItem[] {
  const items = xml.match(/<item[\s\S]*?<\/item>/gi) ?? xml.match(/<entry[\s\S]*?<\/entry>/gi) ?? [];
  return items.slice(0, 20).map((it) => {
    const url = tag(it, "link") || (it.match(/<link[^>]*href="([^"]+)"/i)?.[1] ?? "");
    const guid = tag(it, "guid") || tag(it, "id") || url;
    return {
      id: `${source}:${guid}`,
      source,
      title: tag(it, "title"),
      summary: tag(it, "description") || tag(it, "summary"),
      url,
      publishedAt: tag(it, "pubDate") || tag(it, "updated") || new Date().toISOString(),
    };
  });
}
