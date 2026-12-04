export interface Env {
  DB: D1Database;
  MEDIA: R2Bucket;
  BROWSER: Fetcher;
  TIMEZONE: string;
  GEMINI_MODEL: string;
  GEMINI_BASE_URL: string;
  GEMINI_API_KEY: string;
  API_FOOTBALL_KEY: string;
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
  AUTO_PUBLISH: string;
  MIN_PHOTO_WIDTH: string;
  PUBLIC_URL: string;
  DEV_NO_AUTH?: string;
}
