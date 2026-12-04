# Yalla 90

Automatic football news posting for the Yalla 90 Facebook Page, Instagram and TikTok.
Runs as one Node.js process on your own computer (Windows, Mac or Linux). No server, no public address needed: images are uploaded to Facebook first and the Facebook copy is reused for Instagram and TikTok.

- **Data**: daily fixtures, live goals and results, standings, top scorers and assists from API-Football; news from official sources' RSS feeds and the official club Instagram accounts (captions only, never their photos).
- **AI writer (Gemini)**: captions in Kurdish (Sorani), Arabic and English from the facts only; picks which news is worth posting.
- **AI designer**: fills fixed, designed templates (English text) with team logos and licensed player photos, renders them to JPEG with headless Chromium, and has Gemini reject any image that looks wrong before it is posted.
- **Publishing**: Facebook Page + Instagram through the Meta Graph API (one Page token), TikTok through Buffer.
- **Fully automatic**. The dashboard (password protected) is for watching and stopping posts.

## Schedule (Baghdad time)

| When | Job |
| --- | --- |
| every minute | finish queued posts; check live scores every `LIVE_POLL_MINUTES` while a match is on |
| 09:00 daily | today's matches post |
| Monday 12:00 | league table, top scorers, top assists |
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
src/server.ts           HTTP server + scheduler
src/server-env.ts       settings from .env, SQLite, file storage
src/cli.ts              run one job by hand: npm run job -- fixtures|tables|news|live|queue
src/jobs.ts             fixtures, tables, news jobs
src/live/watcher.ts     live goals / full time
src/pipeline.ts         render -> check -> captions -> publish
src/sources/            API-Football, RSS, official club Instagram accounts
src/publish/            Facebook + Instagram (Graph API), TikTok (Buffer)
src/ai/                 Gemini: writer (captions, news) and designer (image check)
src/graphics/           templates, image library, renderer
src/dashboard/          dashboard page + API
src/platform/           SQLite and disk storage
windows/                setup, start and update scripts
```

## Install on your computer (Windows)

1. Install **Node.js 22 LTS** (https://nodejs.org) and **Git** (https://git-scm.com).
2. Open Command Prompt:
   ```bat
   git clone https://github.com/arez1992/yalla90.git
   cd yalla90
   windows\setup.bat
   notepad .env
   ```
   Fill in the keys in `.env` and save. `setup.bat` also stops the computer sleeping (when plugged in) and makes Yalla 90 start when you sign in.
3. Double-click `windows\start.bat`. Keep its window open (minimised is fine).
4. Dashboard: http://localhost:8080 (user any, password = `ADMIN_PASSWORD`).
5. Open http://localhost:8080/api/buffer/channels to find `BUFFER_ORG_ID` and `BUFFER_TIKTOK_CHANNEL_ID`, put them in `.env`, close and reopen `start.bat`.

Update: close the window, run `windows\update.bat`, start again. Data lives in `data/` (SQLite + images).

Mac/Linux: `npm install && npx playwright-core install chromium && cp .env.example .env && npm start`.

The computer must stay on and online; while it is off nothing is posted, and it catches up on queued posts when it is back.

## Still to do

- AI chat in the dashboard for controlling posts by message.
- 9:16 versions for TikTok and Stories.
