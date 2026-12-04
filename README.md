# Yalla 90

Automatic football news posting for the Yalla 90 Facebook Page, Instagram and TikTok.
Runs as one Node.js process on a free Oracle Cloud server.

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
deploy/                 install and update scripts
```

## Install on Oracle Cloud (Always Free)

1. Create an Always Free VM (Ubuntu 24.04, Ampere A1). In its VCN security list, allow TCP 80 and 443 from 0.0.0.0/0.
2. SSH in, then:
   ```sh
   git clone https://github.com/arez1992/yalla90.git && cd yalla90
   bash deploy/install.sh
   nano .env                      # fill in the keys
   sudo systemctl restart yalla90
   ```
3. Dashboard: the `https://<ip>.sslip.io` address the script prints. Password: `grep ADMIN_PASSWORD .env`.
4. Open `/api/buffer/channels` in the dashboard to find `BUFFER_ORG_ID` and `BUFFER_TIKTOK_CHANNEL_ID`, put them in `.env`, restart.

Logs: `journalctl -u yalla90 -f`. Update: `bash deploy/update.sh`. Data lives in `data/` (SQLite + images).

## Still to do

- AI chat in the dashboard for controlling posts by message.
- 9:16 versions for TikTok and Stories.
