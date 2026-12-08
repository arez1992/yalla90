# Yalla 90

Automatic football news posting for the Yalla 90 Facebook Page, Instagram and TikTok.
Runs free on **GitHub Actions** (every 15 minutes, continuous while a match is on) with a free **Neon** Postgres database. Nothing to keep running at home. Images are uploaded straight to Facebook, and the Facebook copy is reused for Instagram and TikTok.

- **Data**:
  - today's matches and league tables: SportAPI (RapidAPI), Premier League, La Liga, Bundesliga, Serie A, Ligue 1, Champions League, Europa League, Conference League;
  - live goals and full-time results: API-Football. Checks are spread out so the daily requests last the whole match day; when they run out, goals and results are read from the official club Instagram accounts instead;
  - top scorers and assists: API-Football (weekly);
  - news about clubs, players and transfers: the official club Instagram accounts (captions only, never their photos).
- **No repeats**: every post has a unique key; goals from the two live sources are matched to the same game and only a higher score is posted; news that tells a story already posted in the last 2 days is skipped.
- **AI writer (Gemini)**: captions in Kurdish (Sorani), Arabic and English from the facts only; picks which news is worth posting.
- **AI designer**: fills fixed, designed templates (English text) with team logos and licensed player photos, renders them to JPEG with headless Chromium, and has Gemini reject any image that looks wrong before it is posted.
- **Publishing**: Facebook Page + Instagram through the Meta Graph API (one Page token), TikTok through Buffer.
- **Fully automatic**. Watch and control it from the GitHub Actions tab (see Control below).

## Schedule (Baghdad time)

GitHub starts a run every 15 minutes (GitHub can be a few minutes late). Each run does what is due. Every 15 minutes (not 5) keeps the free Neon database under its 100 CU-hours a month, because Neon sleeps after 5 idle minutes.

| When | Job |
| --- | --- |
| every run | finish queued posts |
| while a match is on | check live scores every `LIVE_POLL_MINUTES` or slower (to make the daily requests last); each run keeps watching for up to 13 minutes, so there is no gap |
| daily from 09:00 | today's matches post |
| Monday from 12:00 | league table, top scorers, top assists |
| every 15 min | news feeds + official club accounts |

Every post: `queued → rendering → ready → published` (or `failed` / `stopped`).
1. Build the template HTML (`src/graphics/templates.ts`) with logos and the player photo.
2. Render 1080×1350 JPEG.
3. Gemini checks the image. If the photo is the problem it re-renders without it; otherwise the post fails instead of publishing something ugly.
4. Gemini writes the three captions.
5. Publish to Facebook, Instagram and TikTok.

Player photos come only from Wikipedia/Wikimedia Commons with a free licence (CC0, CC BY, CC BY-SA, public domain) and at least `MIN_PHOTO_WIDTH` px wide. Without one, the template shows the club crest or the Yalla 90 logo.

## Code map

```
.github/workflows/      tick.yml (always on: each run ~5.5 h, then starts the next), control.yml (by hand)
src/tick.ts             the always-on loop (reacts to the dashboard)
src/cli.ts              control commands: status, pause, resume, stop, retry, fixtures, tables, news, buffer-channels
src/state.ts            last-run times, pause switch, status table
src/jobs.ts             fixtures, tables, news jobs
src/live/watcher.ts     live goals / full time
src/pipeline.ts         render -> check -> captions -> publish
src/sources/            API-Football, RSS, official club Instagram accounts
src/publish/            Facebook + Instagram (Graph API), TikTok (Buffer)
src/ai/                 Gemini: writer (captions, news) and designer (image check)
src/graphics/           templates, image library, renderer; narrated.ts + narrated-kinds.ts: the voiced long videos (results roundup, news roundup, player comparison)
src/platform/           Postgres (Neon) and file storage in Postgres
src/server.ts           optional local dashboard (npm run dashboard)
```

## Setup

1. **Neon**: create a free project at https://neon.tech and copy its connection string (`postgresql://...`). Tables are created automatically.
2. **GitHub** → repository **Settings → Secrets and variables → Actions**:
   - *Secrets* tab: `DATABASE_URL`, `API_FOOTBALL_KEY`, `SPORTAPI_KEY`, `GEMINI_API_KEY`, `FACEBOOK_PAGE_ACCESS_TOKEN`, `BUFFER_API_KEY`.
   - *Variables* tab (all optional, defaults in `.env.example`): `AUTO_PUBLISH`, `PLATFORMS`, `LEAGUES`, `SPORTAPI_LEAGUES`, `SPORTAPI_HOST`, `LIVE_POLL_MINUTES`, `NEWS_FEEDS`, `CLUB_ACCOUNTS`, `FACEBOOK_PAGE_ID`, `INSTAGRAM_ACCOUNT_ID`, `BUFFER_ORG_ID`, `BUFFER_TIKTOK_CHANNEL_ID`, `GEMINI_MODEL`, `MIN_PHOTO_WIDTH`.
3. **Actions** tab: enable workflows if asked. The Buffer TikTok channel is found automatically.
4. The **Yalla 90** workflow then runs by itself every 15 minutes.

## Control

Actions tab → **Control** → *Run workflow* → pick a command:
`status` (table of the latest posts on the run page), `pause`, `resume`, `publish-off` (make posts but do not publish), `publish-on`, `stop` / `retry` (with the post id), `fixtures`, `tables`, `news` (run now), `buffer-channels`.
Every run of **Yalla 90** also shows the latest posts on its run page.

GitHub pauses scheduled workflows after 60 days without commits; if that happens, press *Enable workflow* in the Actions tab.

Locally (optional): `npm install`, put `DATABASE_URL` and the keys in `.env`, then `npm run job -- status` or `npm run dashboard` (http://localhost:8080).

## Still to do

- AI chat in the dashboard for controlling posts by message.
- 9:16 versions for TikTok and Stories.
