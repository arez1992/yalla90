// Watches Instagram accounts (official clubs, plus news accounts such as @fabriziorom and @transfermarkt_official) through Meta's Business Discovery API
// Only captions and links are read; photos are never reused.
import type { Env } from "../env";
import type { NewsItem } from "../types";
import { noteUsage, readingAllowed, metaUsage } from "../publish/social";

/** Recent posts of the official club accounts; with teams given, only the accounts of those clubs (fewer Meta calls). */
export async function clubPosts(env: Env, teams?: string[]): Promise<NewsItem[]> {
  let users = env.CLUB_ACCOUNTS.split(",").map((s) => s.trim()).filter((u) => /^[a-z0-9._]{1,30}$/i.test(u));
  if (teams) users = users.filter((u) => teams.some((t) => accountFits(u, t)));
  const out: NewsItem[] = [];
  for (const user of users) {
    // Publishing first: stop reading when Meta's hourly budget for the app is half used.
    if (!readingAllowed()) { console.log("instagram accounts: skipped, Meta budget for publishing"); break; }
    try {
      const u = new URL(`https://graph.facebook.com/v27.0/${env.INSTAGRAM_ACCOUNT_ID}`);
      u.searchParams.set("fields", `business_discovery.username(${user}){username,media.limit(5){id,caption,timestamp,permalink}}`);
      const res = await fetch(u, { headers: { Authorization: `Bearer ${env.FACEBOOK_PAGE_ACCESS_TOKEN}` } });
      noteUsage(res);
      if (!res.ok) continue;
      const media: any[] = (((await res.json()) as any))?.business_discovery?.media?.data ?? [];
      for (const m of media) {
        if (!m.caption) continue;
        // Only fairly recent posts (last 3 hours).
        if (Date.now() - Date.parse(m.timestamp) > 3 * 3600e3) continue;
        out.push({ id: `ig:${m.id}`, source: `@${user} (Instagram)`, title: m.caption.split("\n")[0].slice(0, 200), summary: m.caption.slice(0, 1000), url: m.permalink, publishedAt: m.timestamp });
      }
    } catch (e) {
      console.warn("club account failed", user, e);
    }
  }
  console.log(`instagram accounts: ${users.length} read, Meta app usage now ${metaUsage}%`);
  return out;
}

/** "manchesterunited" fits "Manchester United", "fcbayern" fits "Bayern München", "psg" fits "Paris Saint Germain". */
export function accountFits(user: string, team: string): boolean {
  const u = user.toLowerCase().replace(/[^a-z]/g, "");
  const plain = team.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const all = plain.split(/[^a-z]+/).filter(Boolean);
  // Generic words ("city", "united"…) alone never match: "Hull City" is not @mancity.
  const GENERIC = ["club", "football", "calcio", "city", "united", "town", "real", "sporting", "athletic", "atletico", "county", "rovers", "albion", "wanderers", "olympique", "manchester"];
  const words = all.filter((w) => w.length >= 4 && !GENERIC.includes(w));
  if (all[0] === "manchester" && all[1]) words.push("man" + all[1], "manchester" + all[1]); // @mancity, @manchesterunited
  const initials = all.map((w) => w[0]).join("");
  return words.some((w) => u.includes(w)) || (initials.length >= 3 && u.includes(initials));
}
