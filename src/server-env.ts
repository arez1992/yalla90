// Builds the runtime environment from environment variables
// (GitHub Actions secrets, or a local .env loaded by `node --env-file-if-exists=.env`).
import type { Env } from "./env";
import { Db } from "./platform/db";
import { Storage } from "./platform/storage";
import { ensureSchema } from "./schema";

const e = process.env;

// Every web request gives up after 60 s, so one slow service cannot hold up a whole run.
const realFetch = globalThis.fetch;
globalThis.fetch = ((input: RequestInfo | URL, init?: RequestInit) =>
  realFetch(input, { ...init, signal: init?.signal ?? AbortSignal.timeout(60_000) })) as typeof fetch;
if (!e.DATABASE_URL) { console.error("DATABASE_URL is missing (the Neon connection string)."); process.exit(1); }
const db = new Db(e.DATABASE_URL);

export const env: Env = {
  DB: db,
  MEDIA: new Storage(db),
  TIMEZONE: e.TIMEZONE || "Asia/Baghdad",
  GEMINI_MODEL: e.GEMINI_MODEL || "gemini-flash-latest",
  GEMINI_BASE_URL: e.GEMINI_BASE_URL || "https://generativelanguage.googleapis.com/v1beta",
  GEMINI_API_KEY: e.GEMINI_API_KEY || "",
  API_FOOTBALL_KEY: e.API_FOOTBALL_KEY || "",
  SPORTAPI_KEY: e.SPORTAPI_KEY || "",
  SPORTAPI_HOST: e.SPORTAPI_HOST || "",
  // SportAPI ids: 17 Premier League, 8 La Liga, 35 Bundesliga, 23 Serie A, 34 Ligue 1, 7 Champions League, 679 Europa League, 17015 Conference League
  SPORTAPI_LEAGUES: e.SPORTAPI_LEAGUES || "17,8,35,23,34,7,679,17015",
  FACEBOOK_PAGE_ACCESS_TOKEN: e.FACEBOOK_PAGE_ACCESS_TOKEN || "",
  FACEBOOK_PAGE_ID: e.FACEBOOK_PAGE_ID || "",
  INSTAGRAM_ACCOUNT_ID: e.INSTAGRAM_ACCOUNT_ID || "17841475730669870",
  PLATFORMS: e.PLATFORMS || "facebook,instagram,tiktok",
  BUFFER_API_KEY: e.BUFFER_API_KEY || "",
  BUFFER_ORG_ID: e.BUFFER_ORG_ID || "",
  BUFFER_TIKTOK_CHANNEL_ID: e.BUFFER_TIKTOK_CHANNEL_ID || "",
  CLUB_ACCOUNTS: e.CLUB_ACCOUNTS || "fcbarcelona,realmadrid,atleticodemadrid,manchesterunited,liverpoolfc,chelseafc,arsenal,mancity,spursofficial,fcbayern,bvb09,juventus,acmilan,inter,officialsscnapoli,psg",
  BIG_CLUBS: e.BIG_CLUBS || "",
  BIG_CLUBS2: e.BIG_CLUBS2 || "",
  LIVE_POLL_MINUTES: e.LIVE_POLL_MINUTES || "3",
  NEWS_FEEDS: e.NEWS_FEEDS || "",
  LEAGUES: e.LEAGUES || "39,140,78,135,61,2,3,848",
  AUTO_PUBLISH: e.AUTO_PUBLISH || "true",
  MIN_PHOTO_WIDTH: e.MIN_PHOTO_WIDTH || "1080",
  ADMIN_PASSWORD: e.ADMIN_PASSWORD || "",
};

await ensureSchema(env);
