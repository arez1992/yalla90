// Settings changed in the admin dashboard (table "state", name "settings", JSON) override the GitHub variables.
import type { Env } from "./env";
import { getState, setState } from "./state";

/** Dashboard name -> Env field. Only these can be changed from the dashboard. */
const FIELDS = {
  leagues: "LEAGUES",
  sportapi_leagues: "SPORTAPI_LEAGUES",
  club_accounts: "CLUB_ACCOUNTS",
  platforms: "PLATFORMS",
  live_poll_minutes: "LIVE_POLL_MINUTES",
  news_feeds: "NEWS_FEEDS",
  gemini_model: "GEMINI_MODEL",
  min_photo_width: "MIN_PHOTO_WIDTH",
} as const;

/** Which keys this run has (true/false only, never the keys), for the dashboard's API page. */
const KEYS = ["DATABASE_URL", "API_FOOTBALL_KEY", "SPORTAPI_KEY", "GEMINI_API_KEY", "FACEBOOK_PAGE_ACCESS_TOKEN", "BUFFER_API_KEY", "OPENAI_API_KEY"];

export async function applySettings(env: Env) {
  const raw = await getState(env, "settings");
  if (raw) {
    try {
      const s = JSON.parse(raw) as Record<string, unknown>;
      for (const [k, field] of Object.entries(FIELDS)) {
        const v = s[k];
        if (typeof v === "string" || typeof v === "number") (env as unknown as Record<string, string>)[field] = String(v).trim();
      }
    } catch (e) { console.warn("settings ignored:", String(e)); }
  }
  const keys = Object.fromEntries(KEYS.map((k) => [k, Boolean(process.env[k])]));
  await setState(env, "keys", JSON.stringify({ ...keys, checked: new Date().toISOString() }));
}
