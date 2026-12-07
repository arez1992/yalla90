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
  /** Optional: our own proxy with a fixed IP (see proxy/af-proxy.mjs), e.g. http://1.2.3.4:8080 */
  API_FOOTBALL_PROXY?: string;
  PROXY_SECRET?: string;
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
  /** Club ranking (see clubs-rank.ts): tier 1 and tier 2 clubs, names separated by commas. Empty = the built-in lists. */
  BIG_CLUBS?: string;
  BIG_CLUBS2?: string;
  LIVE_POLL_MINUTES: string;
  NEWS_FEEDS: string;
  /** Schedule (dashboard "Schedule"): times are Baghdad time (TIMEZONE). */
  GOAL_SOURCE?: string;     // "clubs" (official accounts first) or "api" (API-Football first)
  NEWS_MINUTES?: string;    // check news sources every N minutes
  NEWS_PER_DAY?: string;    // news posts a local day at most (default 20)
  BREAKDOWN_PER_DAY?: string; // match breakdown videos a day for Yalla 90 (default 2)
  BIGMATCH?: string;        // "off" stops the daily big match video (FOOTVORA)
  BIGMATCH_BEFORE?: string; // minutes before kick-off (default 240)
  POLLS_PER_DAY?: string;   // pre-match poll images a day (default 4)
  POLL_BEFORE?: string;     // minutes before kick-off (default 300)
  FB_PER_DAY?: string;      // Facebook posts in 24 hours at most (default 40)
  IG_PER_DAY?: string;      // Instagram posts in 24 hours at most (default 40)
  NEWS_SMALL_PER_DAY?: string; // news about clubs outside the club ranking, a local day (default 3)
  NEWS_PER_HOUR?: string;   // news posts in one hour at most (default 2)
  FIXTURES_HOUR?: string;   // post today's matches at this hour
  TABLES_DAY?: string;      // 0 Sunday ... 6 Saturday
  TABLES_HOUR?: string;
  LINEUPS_BEFORE?: string;  // start looking for lineups N minutes before kick-off
  LINEUPS_EVERY?: string;
  RESULTS_ROUNDUP_HOUR?: string; // long video with all of the day's results
  QUIZ_HOUR?: string;
  QUESTION?: string; // "off": no FOOTVORA fan question
  TT2_QUESTION_HOUR?: string; // FOOTVORA fan question, default 18
  QUIZ2_HOUR?: string; // second daily quiz (default 12, "off" = none)
  NEWS_START_HOUR?: string; // local hour news starts (default 10)
  NEWS_VIDEOS?: string; // news videos a day (default 10; the rest are pictures)
  PLAYER_NAMES?: string; // "Full Name=Short; ..." names to show for players (see names.ts)
  QUIZ_ROUNDS?: string; // "off": the old one-player quiz
  COMPARE?: string; // "off": no daily player comparison
  COMPARE_HOUR?: string; // default 15
  TT2_COMPARE_HOUR?: string; // FOOTVORA comparison, default 12
  TT2_QUIZ_HOUR?: string; // FOOTVORA quiz, default 23
  PREVIEW_BEFORE?: string;     // match preview N minutes before kick-off (default 180)
  PREVIEWS_PER_DAY?: string;
  POTM_PER_DAY?: string;
  TIKTOK_PER_DAY?: string;
  ACCOUNT_PLAN?: string;        // JSON from the dashboard (src/plan.ts)
  TT2_COPIES?: string;          // "on": Yalla 90 posts are also copied to FOOTVORA (off since 6 Dec: FOOTVORA has its own 4 videos)
  TT2_TOPIC_HOUR?: string;      // FOOTVORA topic of the day (default 18)
  TT2_RESULTS_HOUR?: string;    // FOOTVORA results roundup (default 23)
  TIKTOK2_CHANNEL?: string;     // Buffer channel id of the second TikTok account (auto-detected)
  TIKTOK2_PER_DAY?: string;     // posts a day there (default 12, at most 12)
  TIKTOK2_DELAY_HOURS?: string; // roundups go there N hours after the main account (default 4)
  TIKTOK2_TEMPLATE?: string;    // dashboard template id for its design (else a built-in second design)     // TikTok posts a day through Buffer (default 10)       // "player of the match" posts a day (default 4)   // at most N previews a day (default 4)          // daily "who am I?" quiz video
  VIDEO_MUSIC?: string;
  REPORT_DAY?: string;          // weekly report: day of week, 0 = Sunday (default 5 = Friday)
  REPORT_HOUR?: string;         // weekly report: hour (default 21)         // "off" = silent videos (default: our own synthesised music)
  NEWS_ROUNDUP_HOUR?: string;    // long video with the day's top news   // look again every N minutes until they are out
  LEAGUES: string;
  /** API-Football leagues that have no SportAPI id (their fixtures and tables come from API-Football). */
  AF_ONLY_LEAGUES?: string;
  AUTO_PUBLISH: string;
  MIN_PHOTO_WIDTH: string;
  ADMIN_PASSWORD: string;
}
