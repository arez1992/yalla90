# Yalla 90

Automatic football news posting for the Yalla 90 Facebook Page, Instagram and TikTok, running entirely on Cloudflare.

- **Data**: daily fixtures, live goals and results, standings, top scorers and assists from API-Football (same key as the existing `yalla90-automation` Worker); news from official sources' RSS feeds (text only).
- **AI writer (Gemini)**: captions in Kurdish (Sorani), Arabic and English; picks which news is worth posting.
- **AI designer**: fills fixed, designed templates (English text) with team logos and licensed player photos, renders them to PNG, and has Gemini reject any image that looks wrong before it is posted.
- **Fully automatic**: posts publish without approval. The dashboard is for watching and stopping posts.

## How it runs

| Cron (UTC) | Baghdad | Job |
| --- | --- | --- |
| `* * * * *` | every minute | live watcher (only while a match is on) + process the post queue |
| `0 6 * * *` | 09:00 | today's matches post; stores the matches for the live watcher |
| `0 9 * * MON` | Mon 12:00 | league table, top scorers, top assists |
| `*/15 * * * *` | every 15 min | news feeds + official club Instagram accounts (captions only) |

Pipeline for every post: `queued → rendering → ready → published` (or `failed` / `stopped`).
1. Build the template HTML (`src/graphics/templates.ts`) with logos and the player photo.
2. Render to 1080×1350 PNG with Cloudflare Browser Rendering.
3. Gemini checks the image. If the photo is the problem it re-renders without it; otherwise the post fails instead of publishing something ugly.
4. Gemini writes the three captions from the facts only.
5. Publishes to the Facebook Page and Instagram through the Meta Graph API (same Page token as `yalla90-automation`). TikTok goes through Buffer's API (`BUFFER_API_KEY`, `BUFFER_ORG_ID`, `BUFFER_TIKTOK_CHANNEL_ID`).

Player photos come only from Wikipedia/Wikimedia Commons with a free licence (CC0, CC BY, CC BY-SA, public domain) and only when at least `MIN_PHOTO_WIDTH` px wide. Without one, the template shows the club crest or the Yalla 90 logo instead. Photos are never taken from social media or news sites.

## Code map

```
src/index.ts            cron dispatcher + HTTP entry
src/jobs.ts             fixtures, tables, news jobs
src/live/watcher.ts     live goals / full time
src/pipeline.ts         render -> check -> captions -> publish
src/sources/football.ts API-Football v3
src/sources/news.ts     RSS reader
src/publish/social.ts   Facebook Page + Instagram (Graph API v27.0)
src/ai/                 Gemini: writer (captions, news) and designer (image check)
src/graphics/           templates, image library (logos/photos in R2), renderer
src/dashboard/          dashboard page + API
migrations/             D1 schema
```

## Setup (needs a Cloudflare Workers Paid plan for Browser Rendering)

```sh
npm install
npx wrangler d1 create yalla90            # put the id in wrangler.toml
npx wrangler r2 bucket create yalla90-media
npm run db:migrate:remote
npx wrangler r2 object put yalla90-media/brand/yalla90-logo.png --file assets/yalla90-logo.png --remote
npx wrangler secret put GEMINI_API_KEY
npx wrangler secret put API_FOOTBALL_KEY
npx wrangler secret put FACEBOOK_PAGE_ACCESS_TOKEN
npx wrangler secret put BUFFER_API_KEY
# fill NEWS_FEEDS, LEAGUES, PUBLIC_URL in wrangler.toml
npm run deploy
```

Then protect the Worker with **Cloudflare Access** (Zero Trust → Access → Applications → add the Worker's hostname, allow your email). Everything except `/media/posts/*` requires an Access login.
For local testing: `DEV_NO_AUTH=true` in `.dev.vars`, then `npm run dev`.

## Still to do

- Check the API-Football plan's daily request limit against the live watcher (1 request a minute while matches are on).
- AI chat in the dashboard for controlling posts by message.
- 9:16 versions for TikTok and Stories.
