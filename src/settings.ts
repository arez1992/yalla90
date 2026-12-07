// Settings changed in the admin dashboard (table "state", name "settings", JSON) override the GitHub variables.
import type { Env } from "./env";
import { getState, setState } from "./state";
import { findLeague } from "./sources/football";

interface LeagueItem { name: string; af?: string; sp?: string; note?: string }

/** Dashboard name -> Env field. Only these can be changed from the dashboard. */
const FIELDS = {
  leagues: "LEAGUES",
  sportapi_leagues: "SPORTAPI_LEAGUES",
  club_accounts: "CLUB_ACCOUNTS",
  big_clubs: "BIG_CLUBS",
  big_clubs2: "BIG_CLUBS2",
  platforms: "PLATFORMS",
  live_poll_minutes: "LIVE_POLL_MINUTES",
  news_feeds: "NEWS_FEEDS",
  gemini_model: "GEMINI_MODEL",
  min_photo_width: "MIN_PHOTO_WIDTH",
  news_minutes: "NEWS_MINUTES",
  news_per_day: "NEWS_PER_DAY",
  news_per_hour: "NEWS_PER_HOUR",
  news_small_per_day: "NEWS_SMALL_PER_DAY",
  ig_per_day: "IG_PER_DAY",
  fb_per_day: "FB_PER_DAY",
  polls_per_day: "POLLS_PER_DAY",
  bigmatch: "BIGMATCH",
  bigmatch_before: "BIGMATCH_BEFORE",
  poll_before: "POLL_BEFORE",
  goal_source: "GOAL_SOURCE",
  fixtures_hour: "FIXTURES_HOUR",
  tables_day: "TABLES_DAY",
  tables_hour: "TABLES_HOUR",
  lineups_before: "LINEUPS_BEFORE",
  lineups_every: "LINEUPS_EVERY",
  results_roundup_hour: "RESULTS_ROUNDUP_HOUR",
  news_roundup_hour: "NEWS_ROUNDUP_HOUR",
  quiz_hour: "QUIZ_HOUR",
  tt2_question_hour: "TT2_QUESTION_HOUR",
  quiz2_hour: "QUIZ2_HOUR",
  news_start_hour: "NEWS_START_HOUR",
  news_videos: "NEWS_VIDEOS",
  player_names: "PLAYER_NAMES",
  quiz_rounds: "QUIZ_ROUNDS",
  compare: "COMPARE",
  compare_hour: "COMPARE_HOUR",
  tt2_compare_hour: "TT2_COMPARE_HOUR",
  tt2_quiz_hour: "TT2_QUIZ_HOUR",
  preview_before: "PREVIEW_BEFORE",
  previews_per_day: "PREVIEWS_PER_DAY",
  potm_per_day: "POTM_PER_DAY",
  tiktok_per_day: "TIKTOK_PER_DAY",
  tiktok2_channel: "TIKTOK2_CHANNEL",
  tiktok2_per_day: "TIKTOK2_PER_DAY",
  tiktok2_delay_hours: "TIKTOK2_DELAY_HOURS",
  tiktok2_template: "TIKTOK2_TEMPLATE",
  video_music: "VIDEO_MUSIC",
  report_day: "REPORT_DAY",
  report_hour: "REPORT_HOUR",
} as const;


/** Which keys this run has (true/false only, never the keys), for the dashboard's API page. */
const KEYS = ["DATABASE_URL", "API_FOOTBALL_KEY", "SPORTAPI_KEY", "GEMINI_API_KEY", "FACEBOOK_PAGE_ACCESS_TOKEN", "BUFFER_API_KEY", "OPENAI_API_KEY", "NEON_API_KEY"];

let baseline: Record<string, string | undefined> | null = null;
/** Runs at the start of every cycle: the dashboard's saved settings always win, with no re-save or deploy needed.
 * A setting taken out of the dashboard goes back to its GitHub value (or the default) instead of keeping the old one. */
export async function applySettings(env: Env) {
  const e = env as unknown as Record<string, string | undefined>;
  const own = [...Object.values(FIELDS), "ACCOUNT_PLAN", "TIKTOK_PER_DAY", "TIKTOK2_PER_DAY", "AF_ONLY_LEAGUES"];
  if (!baseline) baseline = Object.fromEntries(own.map((k) => [k, e[k]]));
  for (const k of own) { if (baseline[k] === undefined) delete e[k]; else e[k] = baseline[k]; }
  const raw = await getState(env, "settings");
  if (raw) {
    try {
      const s = JSON.parse(raw) as Record<string, unknown>;
      for (const [k, field] of Object.entries(FIELDS)) {
        const v = s[k];
        // An empty dashboard field means "not set": the GitHub value (or the default) stays (7 Dec: an empty news_feeds
        // left the pages with no news at all).
        if ((typeof v === "string" && v.trim()) || typeof v === "number") (env as unknown as Record<string, string>)[field] = String(v).trim();
      }
      if (Array.isArray(s.league_list)) await applyLeagues(env, s, s.league_list as LeagueItem[]);
      // Accounts page: one JSON for what each account gets; the TikTok numbers and FOOTVORA hours come from it.
      if (s.account_plan && typeof s.account_plan === "object") {
        env.ACCOUNT_PLAN = JSON.stringify(s.account_plan);
        const { accountPlan } = await import("./plan");
        const p = accountPlan(env);
        // Instagram: reels + posts + stories a day (the dashboard's three numbers) is the account's whole number.
        env.IG_PER_DAY = String((p.instagram.reels ?? 3) + (p.instagram.posts ?? 5) + (p.instagram.stories ?? 10));
        if (p.tiktok.perDay !== undefined) env.TIKTOK_PER_DAY = String(p.tiktok.perDay);
        if (p.tiktok2.perDay !== undefined) env.TIKTOK2_PER_DAY = String(p.tiktok2.perDay);
      }
    } catch (e) { console.warn("settings ignored:", String(e)); }
  }
  const keys = Object.fromEntries(KEYS.map((k) => [k, Boolean(process.env[k])]));
  await setState(env, "keys", JSON.stringify({ ...keys, checked: new Date().toISOString() }));
}

/** Leagues chosen in the dashboard. A league added by name only gets its API-Football id looked up once and saved back. */
async function applyLeagues(env: Env, s: Record<string, unknown>, list: LeagueItem[]) {
  let changed = false;
  for (const l of list) {
    if (l.af || l.note) continue;
    try {
      const found = await findLeague(env, l.name);
      if (found) { l.af = found.id; l.note = `${found.name}${found.country ? " (" + found.country + ")" : ""}`; }
      else l.note = "not found";
    } catch (e) { console.warn(`league lookup "${l.name}" failed:`, String(e)); continue; }
    changed = true;
  }
  if (changed) await setState(env, "settings", JSON.stringify({ ...s, league_list: list }));
  const ok = list.filter((l) => l.af || l.sp);
  if (!ok.length) return;
  env.LEAGUES = ok.filter((l) => l.af).map((l) => String(l.af)).join(",");
  env.SPORTAPI_LEAGUES = ok.filter((l) => l.sp).map((l) => String(l.sp)).join(",");
  env.AF_ONLY_LEAGUES = ok.filter((l) => l.af && !l.sp).map((l) => String(l.af)).join(",");
}
