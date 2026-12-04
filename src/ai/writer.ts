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
Keep each caption under 280 characters. Use 1-3 fitting emoji at most.
Write player and club names the way fans in Iraq and Kurdistan usually write them in each language.
hashtags: 3-6 tags without spaces, in English, always include #Yalla90.`;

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
  return geminiJson<Captions>(env, CAPTION_SYSTEM, [{ text: `Post type: ${kind}\nFacts:\n${context}` }], CAPTION_SCHEMA);
}

export function joinCaption(c: Captions): string {
  return [c.ku, c.ar, c.en, c.hashtags.map((h) => (h.startsWith("#") ? h : `#${h}`)).join(" ")].join("\n\n");
}

const NEWS_SYSTEM = `You are the news editor of "Yalla 90", a football page for fans in Kurdistan and Iraq.
The items come from the official Instagram accounts of clubs (and official news feeds).
Pick the items worth posting: confirmed news about clubs, players and transfers (signings, contract extensions,
injuries of important players, coach changes, official announcements).
Skip: goals, live scores, line-ups, half-time and full-time results (these are posted separately from match data),
rumours, betting, sponsors, merchandise, tickets, birthdays, opinion and non-football.
Skip any item that tells the same story as another item in the list (keep only one) or as an "Already posted" headline.
For each pick, give a short English headline (max 8 words) for the image, a one-line English summary of the facts,
and the main player and/or club the story is about (empty string if none).`;

const NEWS_SCHEMA = {
  type: "OBJECT",
  properties: {
    picks: {
      type: "ARRAY",
      items: {
        type: "OBJECT",
        properties: { id: { type: "STRING" }, headline: { type: "STRING" }, summary: { type: "STRING" }, player: { type: "STRING" }, club: { type: "STRING" } },
        required: ["id", "headline", "summary", "player", "club"],
      },
    },
  },
  required: ["picks"],
};

export async function pickNews(env: Env, items: NewsItem[], alreadyPosted: string[] = []) {
  if (items.length === 0) return [];
  const list = items.map((n) => `id=${n.id}\nsource=${n.source}\ntitle=${n.title}\nsummary=${n.summary.slice(0, 400)}`).join("\n---\n");
  const posted = alreadyPosted.length ? `Already posted:\n${alreadyPosted.map((h) => `- ${h}`).join("\n")}\n\n` : "";
  const r = await geminiJson<{ picks: { id: string; headline: string; summary: string; player: string; club: string }[] }>(env, NEWS_SYSTEM, [{ text: posted + "Items:\n" + list }], NEWS_SCHEMA);
  return r.picks;
}
