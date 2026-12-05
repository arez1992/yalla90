// News from official sports news sources via their public RSS feeds (text and links only, never their photos).
import type { Env } from "../env";
import type { NewsItem } from "../types";

export async function latestNews(env: Env): Promise<NewsItem[]> {
  const feeds = env.NEWS_FEEDS.split(",").map((s) => s.trim()).filter(Boolean);
  const out: NewsItem[] = [];
  for (const url of feeds) {
    try {
      const res = await fetch(url, { headers: { "User-Agent": "yalla90-bot/1.0" } });
      if (!res.ok) { console.warn(`feed ${url}: ${res.status}`); continue; }
      let body = await res.text();
      // A normal web page instead of a feed: use the RSS feed the page links to, if it has one.
      if (!/<(rss|feed|rdf:RDF)[\s>]/i.test(body)) {
        const link = body.match(/<link[^>]+type="application\/(?:rss|atom)\+xml"[^>]*>/i)?.[0].match(/href="([^"]+)"/i)?.[1];
        if (!link) { console.warn(`feed ${url}: not an RSS feed and links to none`); continue; }
        const feed = await fetch(new URL(link.replace(/&amp;/g, "&"), url), { headers: { "User-Agent": "yalla90-bot/1.0" } });
        if (!feed.ok) continue;
        body = await feed.text();
      }
      out.push(...parseRss(body, new URL(url).hostname));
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

/** The text of a news article (its paragraphs), for full details in the caption. Empty when the page cannot be read. */
export async function articleText(url: string, max = 2500): Promise<string> {
  if (!/^https?:\/\//.test(url) || /instagram\.com/.test(url)) return "";
  try {
    const res = await fetch(url, { headers: { "User-Agent": "Mozilla/5.0 (compatible; yalla90-bot/1.0)" }, signal: AbortSignal.timeout(15_000) });
    if (!res.ok) return "";
    const html = (await res.text()).replace(/<(script|style|nav|footer|aside|figure)[\s\S]*?<\/\1>/gi, "");
    const text = [...html.matchAll(/<p[^>]*>([\s\S]*?)<\/p>/gi)]
      .map((m) => m[1].replace(/<[^>]+>/g, "").replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/&quot;/g, '"').replace(/&#x?27;|&#39;|&rsquo;|&lsquo;/g, "'").replace(/&[a-z]+;|&#\d+;/gi, " ").replace(/\s+/g, " ").trim())
      .filter((t) => t.length > 60).join("\n");
    return text.slice(0, max);
  } catch { return ""; }
}
