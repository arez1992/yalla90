// AI writer: captions in Kurdish (Sorani), Arabic and English, plus news selection.
import type { Env } from "../env";
import type { Captions, NewsItem } from "../types";
import { geminiJson } from "./gemini";

const CAPTION_SYSTEM = `You write social media captions for "Yalla 90", a football news page (Facebook, Instagram, TikTok).
Write three captions from the same facts:
- ku: Kurdish Sorani in Arabic script. Natural, energetic sports tone.
- ar: Modern Standard Arabic with a light sports tone.
- en: English.
Rules: use ONLY the facts given. Never invent scores, minutes, quotes, transfers or stats.
Keep each caption under 280 characters, except news (below). Use 1-3 fitting emoji at most.
For Post type news: tell the whole story with every important detail in the facts (who, what, when, where, fee,
contract length, injury and how long out, what was said, what happens next) in 3-5 short sentences,
up to 600 characters for each language. Fans must not need to look anywhere else for the details.
Write player and club names the way fans in Iraq and Kurdistan usually write them in each language.
hashtags: exactly 4 tags for the whole post (not per language), without spaces, in English. The first is always #Yalla90.
Do not put any hashtags inside the ku, ar or en texts.
End each of the three captions with ONE short question to the fans that is easy to answer in a comment
(for example: who wins and the score, rate the player out of 10, best goal of the day, which match will you watch).
The question must fit the facts and must never give away a quiz answer.
Hook (owner, 7 Dec): the FIRST line of each caption is a short hook on its own line (at most 60 characters, one emoji at
the start), the one thing a fan must see, followed by an empty line and then the rest. Examples: "🚨 OFFICIAL: Mbappé
extends until 2030", "⚽ Salah scores again in the 89th minute", "🔥 Barcelona top the table". For news with "Label: OFFICIAL"
start the hook with OFFICIAL (in that language), with "Label: BREAKING" start it with 🚨 BREAKING; with no label never write
official, breaking, confirmed or exclusive.
Source (news): name the source once, in the last sentence before the question, the way the facts give it after "Source name"
(for example "via Real Madrid" or "according to ESPN"). Never write a link.`;

const CAPTION_SCHEMA = {
  type: "OBJECT",
  properties: {
    ku: { type: "STRING" },
    ar: { type: "STRING" },
    en: { type: "STRING" },
    hashtags: { type: "ARRAY", items: { type: "STRING" } },
  },
  required: ["ku", "ar", "en", "hashtags"],
};

export async function writeCaptions(env: Env, kind: string, context: string): Promise<Captions> {
  const style = await styleGuide(env, kind, context).catch((e) => { console.warn("style guide skipped:", String(e)); return ""; });
  return geminiJson<Captions>(env, CAPTION_SYSTEM + style, [{ text: `Post type: ${kind}\nFacts:\n${context}${shareLine(kind)}` }], CAPTION_SCHEMA);
}

/**
 * "Send it to a friend": shares by direct message are the strongest signal on Instagram and TikTok for reaching
 * people who do not follow yet. Always on quizzes, on about every third post of the other kinds that people share.
 */
const SHARE_KINDS = new Set(["quiz", "compare", "goal", "fulltime", "potm", "preview", "results_roundup", "news_roundup", "fixtures"]);
function shareLine(kind: string): string {
  if (!SHARE_KINDS.has(kind) || (kind !== "quiz" && kind !== "compare" && Math.random() > 0.35)) return "";
  return `\n\nExtra for this post: after the question, add one short line asking fans to SEND this post to a friend or TAG a friend
who would care (for example a friend who supports one of the clubs named, or a friend to challenge on the quiz). Natural and fun, in each language.`;
}

/**
 * The page's own style, learned in the dashboard: captions the owner edited (best) or approved, and the name list.
 * Sent with every request, so Gemini or OpenAI write like the page. Nothing is trained; it works with any AI.
 */
async function styleGuide(env: Env, kind: string, context: string): Promise<string> {
  const { results: ex } = await env.DB.prepare(
    "SELECT ku, ar, en, hashtags FROM style_examples WHERE kind = ? ORDER BY (source = 'edited') DESC, id DESC LIMIT 4",
  ).bind(kind).all<{ ku: string; ar: string; en: string; hashtags: string }>();
  const { results: more } = ex.length >= 2 ? { results: [] as typeof ex } : await env.DB.prepare(
    "SELECT ku, ar, en, hashtags FROM style_examples WHERE kind <> ? ORDER BY (source = 'edited') DESC, id DESC LIMIT 3",
  ).bind(kind).all<{ ku: string; ar: string; en: string; hashtags: string }>();
  // Only the names that appear in this post's facts (the list can grow large).
  const { results: words } = await env.DB.prepare("SELECT en, ku, ar FROM glossary ORDER BY length(en) DESC LIMIT 2000").all<{ en: string; ku: string | null; ar: string | null }>();
  const facts = context.toLowerCase();
  const used = words.filter((w) => facts.includes(w.en.toLowerCase())).slice(0, 60);
  let out = "";
  const all = [...ex, ...more];
  if (all.length) {
    out += "\n\nThe page owner wrote or approved these captions. Copy their style, tone, length, emoji use and word choice closely (not their facts):\n"
      + all.map((e, i) => `Example ${i + 1}:\nku: ${e.ku}\nar: ${e.ar}\nen: ${e.en}\nhashtags: ${e.hashtags}`).join("\n\n");
  }
  if (used.length) {
    out += "\n\nAlways write these names exactly like this:\n" + used.map((w) => `${w.en} = ku: ${w.ku ?? "-"} | ar: ${w.ar ?? "-"}`).join("\n");
  }
  return out;
}

/** Exactly 4 hashtags for the whole post, #Yalla90 first (TikTok allows only 5); none inside the texts. */
export function hashtagsOf(c: Captions): string[] {
  const inText = [c.ku, c.ar, c.en].join(" ").match(/#[\p{L}\p{N}_]+/gu) ?? [];
  const tags = [...c.hashtags, ...inText].map((h) => "#" + String(h).replace(/^#+/, "").replace(/\s+/g, ""))
    .filter((h) => h.length > 1 && h.toLowerCase() !== "#yalla90");
  const unique = tags.filter((h, i) => tags.findIndex((x) => x.toLowerCase() === h.toLowerCase()) === i);
  return ["#Yalla90", ...unique].slice(0, 4);
}

/** English only (the second TikTok account): the English caption and the hashtags. */
export function englishCaption(c: Captions): string {
  const t = (c.en ?? "").replace(/yalla ?90/gi, "Footvora").replace(/(^|\s)#[\p{L}\p{N}_]+/gu, "").replace(/[ \t]+\n/g, "\n").trim();
  return [t, hashtagsOf(c).map((h) => (/^#yalla90$/i.test(h) ? "#Footvora" : h)).join(" ")].join("\n\n");
}

/** Yalla 90 Instagram and TikTok (owner, 7 Dec): English only. FOOTVORA uses englishCaption. */
export function instagramCaption(c: Captions): string {
  const t = (c.en ?? "").replace(/(^|\s)#[\p{L}\p{N}_]+/gu, "").replace(/[ \t]+\n/g, "\n").trim();
  return t ? [t, hashtagsOf(c).join(" ")].filter(Boolean).join("\n\n") : "";
}

export function joinCaption(c: Captions): string {
  const strip = (t: string) => (t ?? "").replace(/(^|\s)#[\p{L}\p{N}_]+/gu, "").replace(/[ \t]+\n/g, "\n").trim();
  return [strip(c.ku), strip(c.ar), strip(c.en), hashtagsOf(c).join(" ")].join("\n\n");
}

const NEWS_SYSTEM = `You are the news editor of "Yalla 90", a football page for fans in Kurdistan and Iraq.
The items come from the official Instagram accounts of clubs (and official news feeds).
Pick the items worth posting: confirmed news about clubs, players and transfers (signings, contract extensions,
injuries and team news of important players, coach changes and what coaches said at press conferences, records and
milestones, awards, suspensions, official announcements). We are a news page: when an item is real football news, post it.
Skip: goals, live scores, line-ups, half-time and full-time results (these are posted separately from match data),
rumours, betting, sponsors, merchandise, tickets, birthdays, opinion and non-football.
Skip any item that tells the same story as another item in the list (keep only one) or as an "Already posted" headline.
For each pick, give a short English headline (max 8 words) for the image, a one-line English summary of the facts,
and the club the story is about. In "player" give the full name of the main person the story is about, whoever it is:
a player, a coach or manager (also when the story is what he said), a club owner, president or director. Their photo goes
on the post (owner's rule), so fill it whenever a person is named in the story; empty string only when no person is.
Prefer stories about a named person.
In "tier" label each pick (owner's rule: labels must mean something, like a big sports outlet):
- OFFICIAL: the club itself announces a done deal in its own post (signing, contract extension, departure, new coach,
  confirmed injury). Never for anything that is not announced by the club itself.
- BREAKING: only a really big story of the day (a top star or a top club, a coach sacked, a record transfer). Rare.
- NEWS: everything else (most items).
List the picks from the most important to the least important (big clubs, big transfers and big names first).
Our page is about the big clubs: prefer stories about them. For \"club\", use the club's usual English name.`;

const NEWS_SCHEMA = {
  type: "OBJECT",
  properties: {
    picks: {
      type: "ARRAY",
      items: {
        type: "OBJECT",
        properties: { id: { type: "STRING" }, headline: { type: "STRING" }, summary: { type: "STRING" }, player: { type: "STRING" }, club: { type: "STRING" }, tier: { type: "STRING", enum: ["OFFICIAL", "BREAKING", "NEWS"] } },
        required: ["id", "headline", "summary", "player", "club", "tier"],
      },
    },
  },
  required: ["picks"],
};

export async function pickNews(env: Env, items: NewsItem[], alreadyPosted: string[] = []) {
  if (items.length === 0) return [];
  // Short numbers instead of the real ids: models often change long ids (17-digit Instagram ids, URLs),
  // and a pick whose id matches no item was silently dropped.
  const list = items.map((n, i) => `id=${i + 1}\nsource=${n.source}\ntitle=${n.title}\nsummary=${n.summary.slice(0, 400)}`).join("\n---\n");
  const posted = alreadyPosted.length ? `Already posted:\n${alreadyPosted.map((h) => `- ${h}`).join("\n")}\n\n` : "";
  const r = await geminiJson<{ picks: { id: string; headline: string; summary: string; player: string; club: string; tier?: string }[] }>(env, NEWS_SYSTEM, [{ text: posted + "Items:\n" + list }], NEWS_SCHEMA);
  const picks = (r.picks ?? []).flatMap((p) => {
    const item = items[Number(String(p.id).replace(/\D/g, "")) - 1] ?? items.find((n) => n.id === p.id);
    return item ? [{ ...p, id: item.id }] : [];
  });
  console.log(`news: ${items.length} new items, ${r.picks?.length ?? 0} picked, ${picks.length} matched`);
  for (const n of items) console.log(`  ${picks.some((p) => p.id === n.id) ? "+" : "-"} ${n.source}: ${n.title.replace(/\s+/g, " ").slice(0, 110)}`);
  return picks;
}
