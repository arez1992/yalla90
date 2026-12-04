// Builds the runtime environment from .env (loaded by `node --env-file=.env`).
import { mkdirSync } from "node:fs";
import type { Env } from "./env";
import { Db } from "./platform/db";
import { Storage } from "./platform/storage";
import { ensureSchema } from "./schema";

const e = process.env;
const DATA = e.DATA_DIR ?? "./data";
mkdirSync(`${DATA}/media`, { recursive: true });

export const env: Env = {
  DB: new Db(`${DATA}/yalla90.db`),
  MEDIA: new Storage(`${DATA}/media`),
  TIMEZONE: e.TIMEZONE ?? "Asia/Baghdad",
  GEMINI_MODEL: e.GEMINI_MODEL ?? "gemini-flash-latest",
  GEMINI_BASE_URL: e.GEMINI_BASE_URL ?? "https://generativelanguage.googleapis.com/v1beta",
  GEMINI_API_KEY: e.GEMINI_API_KEY ?? "",
  API_FOOTBALL_KEY: e.API_FOOTBALL_KEY ?? "",
  FACEBOOK_PAGE_ACCESS_TOKEN: e.FACEBOOK_PAGE_ACCESS_TOKEN ?? "",
  FACEBOOK_PAGE_ID: e.FACEBOOK_PAGE_ID ?? "",
  INSTAGRAM_ACCOUNT_ID: e.INSTAGRAM_ACCOUNT_ID ?? "17841475730669870",
  PLATFORMS: e.PLATFORMS ?? "facebook,instagram,tiktok",
  BUFFER_API_KEY: e.BUFFER_API_KEY ?? "",
  BUFFER_ORG_ID: e.BUFFER_ORG_ID ?? "",
  BUFFER_TIKTOK_CHANNEL_ID: e.BUFFER_TIKTOK_CHANNEL_ID ?? "",
  CLUB_ACCOUNTS: e.CLUB_ACCOUNTS ?? "fcbarcelona,realmadrid,manchesterunited,liverpoolfc,chelseafc,arsenal,mancity,fcbayern,juventus,psg",
  LIVE_POLL_MINUTES: e.LIVE_POLL_MINUTES ?? "2",
  NEWS_FEEDS: e.NEWS_FEEDS ?? "",
  LEAGUES: e.LEAGUES ?? "39,140,135,78,61,2",
  AUTO_PUBLISH: e.AUTO_PUBLISH ?? "true",
  MIN_PHOTO_WIDTH: e.MIN_PHOTO_WIDTH ?? "1080",
  PUBLIC_URL: e.PUBLIC_URL ?? "",
  ADMIN_PASSWORD: e.ADMIN_PASSWORD ?? "",
};

await ensureSchema(env);
