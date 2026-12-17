# YALLA90 checkpoint — 17 December 2026

Git branch: `checkpoint-2026-12-17-telegram` → commit `01c22c15d602778a2fdd23a556c88d079e3efa6e` (branch `master-v3-private`, live on Railway).

## Done and live at this checkpoint

- **Telegram channel @YALLA90Global** (telegram_channel.py): English cards with text, link, CTA (Fan Predictions / Live Discussion / "Top Fan Predictors win free Premium") and a 🎮 Mini App button.
  - Posts: morning digest, free analyses, Premium teasers, line-ups, kick-off, goals, half-time, full time, match reports, nightly results, transfers, quiz poll, history, comparison, top scorers, Awards, Power, Wonderkids, weekly record and fan top 3.
  - Limits: 70 posts a day (25 of them goals), no post is sent twice.
- **Telegram Intelligence** in Corporate company metrics: members, posts and clicks by kind, sign-ups by source, Mini App counters.
- **Mini App** at `/tg` (tgapp.py, tgapp_page.py, langpacks/tgapp.json):
  - Sign-in with Telegram, with consent and country.
  - Tabs: Today (missions, free predictions), Explore, the site's own quiz, Ranking podium, Profile.
  - Fan prediction works like the site (1·X·2 or exact score).
  - Premium and deep pages open in the browser through a one-time hand-off. There are no ads and no payments inside the app.
  - Light theme, Add to Home Screen promo, 20 languages, opt-in bot notifications.
- **Live matches**: the full record is refreshed every 2.5 minutes, even after the prediction quota reserve is reached (floor 500).
- **Managers**: BRIEF18 to BRIEF21 cover all of the above. The bug that kept BRIEF15 to BRIEF17 from reaching the managers is fixed.

## Where we stopped — next steps (in order)

1. Translate the quiz level titles (for example "Football Rookie") in all languages.
2. **Friends leagues and invites**: private leagues with an invite link (startapp), own ranking. This also grows the channel.
3. **Live discussion inside the Mini App** (today it opens the site).
4. Prediction **duel** with a friend; **Higher or Lower** game with real season stats; **vote for player of the week**.
5. **Older pending items**:
   - Disk alert for the CTO manager when usage is over 70%.
   - AdSense ad-unit IDs after approval.
   - Resubmit the news sitemap.
   - Power model backtest.
   - History alert.

## Settings to keep

- `CORPORATE_SOCIAL_PUBLISH=0`: Facebook, Instagram and TikTok auto-posting is stopped.
- `TELEGRAM_CHANNEL_POSTS=1`, `TELEGRAM_CHANNEL_ID=@YALLA90Global`, `TELEGRAM_MINIAPP=1`.
- The token is set by the owner and is never written in code or chat.
- BotFather: Menu Button and Main App both point to `https://yalla90.app/tg` (Fullsize). Same-Origin Restriction is on.

## How to go back to this checkpoint

Connect the Railway service to the checkpoint branch commit (`01c22c15d602778a2fdd23a556c88d079e3efa6e`) on branch `master-v3-private`.
