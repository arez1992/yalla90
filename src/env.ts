import type { Db } from "./platform/db";
import type { Storage } from "./platform/storage";

export interface Env {
  DB: Db;
  MEDIA: Storage;
  TIMEZONE: string;
  GEMINI_MODEL: string;
  GEMINI_BASE_URL: string;
  GEMINI_API_KEY: string;
  API_FOOTBALL_KEY: string;
  SPORTAPI_KEY: string;
  SPORTAPI_HOST: string;
  SPORTAPI_LEAGUES: string;
  FACEBOOK_PAGE_ACCESS_TOKEN: string;
  FACEBOOK_PAGE_ID: string;
  INSTAGRAM_ACCOUNT_ID: string;
  PLATFORMS: string;
  BUFFER_API_KEY: string;
  BUFFER_ORG_ID: string;
  BUFFER_TIKTOK_CHANNEL_ID: string;
  CLUB_ACCOUNTS: string;
  LIVE_POLL_MINUTES: string;
  NEWS_FEEDS: string;
  LEAGUES: string;
  /** API-Football leagues that have no SportAPI id (their fixtures and tables come from API-Football). */
  AF_ONLY_LEAGUES?: string;
  AUTO_PUBLISH: string;
  MIN_PHOTO_WIDTH: string;
  ADMIN_PASSWORD: string;
}
