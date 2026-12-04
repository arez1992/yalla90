export interface Env {
  DB: D1Database;
  MEDIA: R2Bucket;
  BROWSER: Fetcher;
  TIMEZONE: string;
  GEMINI_MODEL: string;
  GEMINI_BASE_URL: string;
  GEMINI_API_KEY: string;
  FOOTBALL_API_URL: string;
  FOOTBALL_API_KEY: string;
  POSTING_API_URL: string;
  POSTING_API_KEY: string;
  NEWS_FEEDS: string;
  LEAGUES: string;
  AUTO_PUBLISH: string;
  MIN_PHOTO_WIDTH: string;
  PUBLIC_URL: string;
  DEV_NO_AUTH?: string;
}
