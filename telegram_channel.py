"""YALLA90 Telegram channel: automatic, one-way posts that bring fans to the website (English).

What is posted (all from the site's own published data; nothing invented, premium analysis stays on the site):
  morning digest   10:00 Baghdad  today's analysed matches, free ones marked, link to /analysis
  free analysis    ~3h before kick-off, each FREE analysis: card image, win probabilities, our pick, "read the full analysis"
  final result     each analysed match when it ends: card image with score and scorers, our pick ✅/❌, link to the review
  results digest   23:30 Baghdad  every prediction of the day that finished, ✅/❌ and the real hit rate, link to /latest
  weekly           Mon Awards · Tue Power Rankings · Fri Wonderkids share card at 15:00 Baghdad
Every post has a button to the matching page. At most MAX_PER_DAY posts a day; each post is sent once (tg_posts).

Turned on only when TELEGRAM_CHANNEL_POSTS=1, TELEGRAM_CHANNEL_BOT_TOKEN and TELEGRAM_CHANNEL_ID are set
(the token is set by the owner in Railway; it is never written in code or chat).
"""
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from html import escape
from zoneinfo import ZoneInfo

BAGHDAD = ZoneInfo("Asia/Baghdad")
MAX_PER_DAY = 28          # owner: informative, never tiring — the channel follows only the big competitions
KIND_CAP = {"goal": 12, "halftime": 4, "kickoff": 4, "lineups": 4, "transfer": 3, "news": 4}   # per day, so live posts never crowd out the rest
BIG = {"39", "140", "135", "78", "61", "2", "3", "848"}   # Premier League, La Liga, Serie A, Bundesliga, Ligue 1, UCL, UEL, UECL
HOURLY_EXTRA = 3          # non-live posts per hour at most (no bursts)
SILENT_KINDS = {"goal", "halftime", "kickoff", "lineups"}   # delivered without a notification sound
UTM = "utm_source=telegram&utm_medium=channel"
SCHEMA = "CREATE TABLE IF NOT EXISTS tg_posts(key TEXT PRIMARY KEY, sent TEXT NOT NULL, kind TEXT, message_id INTEGER)"
TIPS = {"H": "{h} to win", "D": "Draw", "A": "{a} to win", "1X": "{h} or draw", "X2": "{a} or draw", "BTTS": "Both teams to score"}
DONE_ST = {"FT", "AET", "PEN"}


def stopped(c):
    """Emergency stop from the admin (Telegram tab): no automatic post leaves while it is on. Instant, no redeploy."""
    try:
        row = c.execute("SELECT value FROM settings WHERE key='tg_channel_stop'").fetchone()
        return bool(row and row[0] == "1")
    except Exception:
        return False


def enabled():
    return (os.environ.get("TELEGRAM_CHANNEL_POSTS") == "1" and bool(os.environ.get("TELEGRAM_CHANNEL_BOT_TOKEN"))
            and bool(os.environ.get("TELEGRAM_CHANNEL_ID")))


def tip_text(k, h, a):
    if not k:
        return None
    if k in TIPS:
        return TIPS[k].format(h=h, a=a)
    if len(k) == 3 and k[0] in "OU" and k[1:].isdigit():
        return f'{"Over" if k[0] == "O" else "Under"} {k[1]}.{k[2]} goals'
    return None


def tip_hit(k, h, a):
    if h is None or a is None:
        return None
    rules = {"H": h > a, "D": h == a, "A": h < a, "1X": h >= a, "X2": h <= a, "BTTS": h > 0 and a > 0}
    if k in rules:
        return rules[k]
    if k and len(k) == 3 and k[0] in "OU" and k[1:].isdigit():
        line = int(k[1]) + int(k[2]) / 10
        return (h + a > line) if k[0] == "O" else (h + a < line)
    return None


def pct(x):
    return f"{round((x or 0) * 100)}%"


def url(origin, path, kind=None):
    return origin + path + ("&" if "?" in path else "?") + UTM + (f"&utm_content={kind}" if kind else "")


# ---------------------------------------------------------------- Telegram API
def _call(method, payload):
    token = os.environ.get("TELEGRAM_CHANNEL_BOT_TOKEN", "")
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        out = json.loads(r.read().decode())
    if not out.get("ok"):
        raise RuntimeError(out.get("description") or "telegram error")
    return out["result"]


def _upload(fields, path):
    """sendPhoto with the card file attached (multipart), for cards drawn here rather than served by URL."""
    import uuid
    token = os.environ.get("TELEGRAM_CHANNEL_BOT_TOKEN", "")
    b = uuid.uuid4().hex
    body = b""
    for k, v in fields.items():
        v = json.dumps(v) if isinstance(v, dict) else str(v)
        body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    body += f'--{b}\r\nContent-Disposition: form-data; name="photo"; filename="card.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode()
    body += open(path, "rb").read() + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendPhoto", data=body, method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.loads(r.read().decode())
    if not out.get("ok"):
        raise RuntimeError(out.get("description") or "telegram error")
    return out["result"]


BOT = {}


def app_link(kind=None):
    """t.me link that opens the YALLA90 Mini App (needs the bot's Main Mini App set in @BotFather; TELEGRAM_MINIAPP=1)."""
    if os.environ.get("TELEGRAM_MINIAPP") != "1":
        return None
    if "username" not in BOT:
        try:
            BOT["username"] = _call("getMe", {}).get("username")
        except Exception:
            return None
    u = BOT.get("username")
    start = {"fantasy": "fy"}.get(kind or "", (kind or "ch")[:20])      # fy opens Fantasy inside the Mini App
    return f"https://t.me/{u}?startapp={start}" if u else None


def startapp_link(start):
    """t.me link that opens the Mini App with a start parameter (A-Z a-z 0-9 _ -, at most 64), or None."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", start or ""):
        return None
    base = app_link("x")
    return base.rsplit("=", 1)[0] + "=" + start if base else None


def bot_link():
    """t.me link of the bot itself: its chat has the YALLA90 menu button (works even without a Main Mini App)."""
    if "username" not in BOT:
        try:
            BOT["username"] = _call("getMe", {}).get("username")
        except Exception:
            BOT["username"] = None          # not again in this process (the next deploy tries again)
    return f"https://t.me/{BOT['username']}" if BOT.get("username") else None


def app_intro(origin):
    """One post (once) that presents the Mini App, to be pinned by the channel owner: its button opens the app."""
    link = app_link("app") or bot_link()
    if not link:
        return None
    return {"key": "app-intro:v1", "kind": "app",
            "text": ("📱 <b>YALLA90 — the app inside Telegram</b>\n\n"
                     "🎯 Fan Predictions on every match\n🛡 YALLA90 Fantasy — five big leagues, live points\n"
                     "🧠 Daily Football Quiz · 🎮 Higher or Lower\n👥 Friends leagues with chat\n⚽ Live scores and match centre\n\n"
                     "Free. No download. Tap the button below 👇"),
            "photo": f"{origin}/og-image.png?v=2", "button": ("📱 Open YALLA90", link)}


FANTASY_ADS_FROM = "2026-12-18"     # the owner saw the preview first; daily from the next day


REWARD_MIN_GWS = 2                  # same rule as fantasy.REWARD_MIN_GWS


def fantasy_daily(now, origin, facts):
    """One YALLA90 Fantasy ad a day (from 13:00 Baghdad), built on one real fact: the next deadline, the latest
    Team of the Week, or what the game is."""
    local = now.astimezone(BAGHDAD)
    if local.hour < 13 or facts is None or local.date().isoformat() < FANTASY_ADS_FROM:
        return None
    dl, tw = facts.get("deadline"), facts.get("totw")
    if dl and dl["hours"] <= 36:
        variant = "deadline"
        head = f'⏱ <b>FANTASY DEADLINE IN {dl["hours"]}H</b>\n<b>{escape(dl["league"])} · Gameweek {dl["gw_no"]}</b>\n\n' \
               "Pick your captain, make your transfers and lock in your team before the first match kicks off."
    elif tw and local.weekday() in (1, 2, 3):
        variant = "totw"
        names = " · ".join(f'<b>{escape(p["name"])}</b> {p["pts"]} pts' for p in tw["top"])
        head = f'⭐ <b>FANTASY TEAM OF THE WEEK</b>\n{escape(tw["league"])} · Gameweek {tw["gw_no"]}\n\n{names}\n\n' \
               "Did you have them? Build your team for the next gameweek."
    else:
        variant = "join"
        lines = ["🛡 <b>Build your team from real players of Europe's top five leagues.</b>",
                 "⚽ <b>Real matches, real points</b> — goals, assists, clean sheets, saves and match ratings",
                 "⚡ <b>Live points</b> every 5 minutes while the matches are played",
                 "©️ Captain, Wildcard, Triple Captain and Bench Boost",
                 "👥 Play against your friends in your own league"]
        head = "🛡 <b>YALLA90 FANTASY</b>\n\n" + "\n".join(lines)
    prize = ""
    if facts.get("reward_days"):
        prize = (f'🏆 <b>Monthly winner of each league: {facts["reward_days"]} days of Premium</b> '
                 f"(account 14+ days old · {REWARD_MIN_GWS}+ gameweeks played · no prize on a tie)\n")
    text = (head + "\n\n💰 <b>100M budget · 15 players · max 3 per club</b>\n" + prize +
            "🆓 <b>Free to play</b> — one team free, all five leagues with Premium")
    return {"key": f"fyday:{local.strftime('%Y-%m-%d')}", "kind": "fantasy", "text": text,
            "card": lambda cache, f=facts, v=variant: __import__("sharecards").fantasy_promo_card(f, v, cache),
            "button": ("🛡 Play Fantasy", url(origin, "/fantasy"))}


def app_intro_v2(origin):
    """The full presentation of YALLA90 (every part of the site and the Mini App), image above the text."""
    link = app_link("app") or bot_link()
    if not link:
        return None
    text = (
        "📱 <b>YALLA90 — Football Intelligence, built on real data</b>\n"
        "<i>Everything below is free to open, right here inside Telegram.</i>\n\n"
        "⚽ <b>Matches</b>\n"
        "• <b>Live scores & Match Centre</b> — line-ups, events, statistics and player ratings\n"
        "• <b>Match predictions</b> from our own model, with win chances and likely scores\n"
        "• <b>Match analysis</b>, form, head-to-head and injury news\n\n"
        "🎯 <b>Play</b>\n"
        "• <b>Fan Predictions</b> — predict before kick-off and climb the weekly and monthly tables\n"
        "• <b>YALLA90 Fantasy</b> — build a team from the five big leagues, live points every 5 minutes\n"
        "• <b>Football Quiz</b> daily and <b>Higher or Lower</b>\n"
        "• <b>Friends leagues</b> with their own chat, and the <b>Fans' Player of the Week</b> vote\n\n"
        "📊 <b>Football intelligence</b>\n"
        "• <b>Football Awards</b> — Team, Player and Coach of the Week\n"
        "• <b>Global Power Rankings</b> — the strongest clubs in the world, every week\n"
        "• <b>Wonderkids</b> — the best young talents, ranked\n"
        "• <b>Transfer Market</b> with the Value Index, and <b>Transfer news</b>\n"
        "• <b>Advanced Statistics</b>, <b>player and team comparisons</b> and <b>Football History</b>\n\n"
        "🏆 <b>Rewards</b>\n"
        "Top fan predictors, quiz champions and each league's best Fantasy manager of the month can win <b>free YALLA90 Premium</b>.\n\n"
        "🌍 <b>20 languages</b> · free account · daily updates\n\n"
        "👇 <b>Tap “Open YALLA90”</b> — no download needed.\n"
        f'🔗 <a href="{escape(url(origin, "/"), quote=True)}">yalla90.app</a>'
    )
    return {"key": "app-intro:v2", "kind": "app", "text": text, "preview": f"{origin}/og-image.png?v=2",
            "button": ("📱 Open YALLA90", link)}


def setup_menu(origin):
    """The bot chat's menu button opens the Mini App (done once per process)."""
    if BOT.get("menu"):
        return
    _call("setChatMenuButton", {"menu_button": {"type": "web_app", "text": "YALLA90", "web_app": {"url": origin + "/tg"}}})
    BOT["menu"] = True


def send(post):
    """post: {"text", "button": (label, url), "photo": url, "photo_file": path}. Falls back to text when the image fails."""
    chat = os.environ.get("TELEGRAM_CHANNEL_ID", "")
    rows = [[{"text": post["button"][0], "url": post["button"][1]}]] if post.get("button") else []
    app = None if post.get("kind") in ("app", "premium_ad", "preview") else app_link(post.get("kind"))   # Premium is bought in the browser
    if app:
        rows.append([{"text": "🛡 Play Fantasy in Telegram" if post.get("kind") == "fantasy" else "📱 Open the YALLA90 App", "url": app}])
    markup = {"inline_keyboard": rows} if rows else None
    base = {"chat_id": chat, "parse_mode": "HTML"}
    if post.get("silent"):
        base["disable_notification"] = True
    if markup:
        base["reply_markup"] = markup
    if post.get("poll"):
        q = post["poll"]
        return _call("sendPoll", dict({k: v for k, v in base.items() if k != "parse_mode"}, question=q["question"][:300],
                                       options=[o[:100] for o in q["options"]], type="quiz", correct_option_id=q["correct"],
                                       is_anonymous=True))
    if post.get("preview"):
        return _call("sendMessage", dict(base, text=post["text"][:4096],
                                         link_preview_options={"url": post["preview"], "prefer_large_media": True, "show_above_text": True}))
    if post.get("photo_file") or post.get("photo"):
        caption = fit_caption(post["text"])
        last = None
        for attempt in range(3):                 # a dropped connection is retried; every post goes out with its image
            try:
                if post.get("photo_file"):
                    return _upload(dict(base, caption=caption), post["photo_file"])
                return _call("sendPhoto", dict(base, photo=post["photo"], caption=caption))
            except Exception as e:
                last = e
                if "400" in str(e) or "Bad Request" in str(e):
                    break                        # Telegram refused the content itself: retrying will not help
                time.sleep(2 + attempt * 3)
        key = post.get("key") or ""
        FAILS[key] = FAILS.get(key, 0) + 1
        if post.get("kind") not in LIVE_KINDS and FAILS[key] < 4:
            raise RuntimeError(f"image not sent ({last}); the post waits for the next run")
        print(f"telegram channel: image failed ({last}); sending text", file=sys.stderr)
    return _call("sendMessage", dict(base, text=post["text"][:4096], disable_web_page_preview=True))


FAILS = {}
LIVE_KINDS = ("goal", "halftime")          # stale after a few minutes: text rather than nothing
CAPTION_MAX = 1024


def _visible(html):
    import re
    from html import unescape
    return len(unescape(re.sub(r"<[^>]+>", "", html)))


def fit_caption(text):
    """Telegram captions hold 1024 visible characters. Drop the optional lines (app hint, hashtags, calls) first,
    then whole lines from the end — never cut inside an HTML tag."""
    if _visible(text) <= CAPTION_MAX:
        return text
    lines = text.split("\n")
    optional = ("📱 Predictions, Fantasy", "#YALLA90", PRIZE)
    for mark in optional:
        lines = [ln for ln in lines if mark not in ln]
        if _visible("\n".join(lines)) <= CAPTION_MAX:
            return "\n".join(lines).strip()
    while lines and _visible("\n".join(lines)) > CAPTION_MAX - 1:
        lines.pop()
    return ("\n".join(lines) + "…").strip()


# ---------------------------------------------------------------- posts
def names(data, m):
    import auto_analysis
    return auto_analysis.team(data, m["hk"])[0], auto_analysis.team(data, m["ak"])[0]


_names = names


def _league(data, m):
    return ((data.get("leagues") or {}).get(str(m.get("league"))) or {}).get("name") or ""


def _time(iso):
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return d.strftime("%H:%M GMT")
    except Exception:
        return ""


def _big(data, m):
    try:
        import tiers
        return tiers.match(data, m) == 1
    except Exception:
        return False


PRIORITY = {"39": "PREMIER LEAGUE", "140": "LA LIGA", "135": "SERIE A", "78": "BUNDESLIGA", "61": "LIGUE 1",
            "2": "CHAMPIONS LEAGUE"}          # owner's rule: days these play are never ordinary days
BIG_DAY_CAP = {"goal": 30, "halftime": 10, "kickoff": 10, "lineups": 10, "transfer": 2, "news": 3}
BIG_DAY_MAX = 60


def _prio(m):
    return str(m.get("league")) in PRIORITY


def _cover(data, m):
    """Live coverage (line-ups, kick-off, goals, half-time): big clubs anywhere, and every match of the big five + UCL."""
    return _prio(m) or _big(data, m)


def _baghdad_day(iso_ko):
    try:
        return datetime.fromisoformat(iso_ko.replace("Z", "+00:00")).astimezone(BAGHDAD).date()
    except Exception:
        return None


def big_day(data, now):
    """Leagues of the big five / UCL that play on this Baghdad day: {league id: [matches]}."""
    day = now.astimezone(BAGHDAD).date()
    out = {}
    seen = set()
    for m in (data or {}).get("matches", []) + (data or {}).get("past", []):
        ident = str(m.get("id"))
        if ident in seen or not _prio(m) or _baghdad_day(m.get("kickoff", "")) != day:
            continue
        seen.add(ident)
        out.setdefault(str(m["league"]), []).append(m)
    return out


def matchday_previews(data, now, origin):
    """From 10:00 Baghdad on a big day: one MATCHDAY post per big league with every fixture and kick-off time."""
    import auto_analysis
    local = now.astimezone(BAGHDAD)
    if local.hour < 10:
        return []
    free = auto_analysis.free_ids(data)
    out = []
    for lid, ms in big_day(data, now).items():
        ms = sorted((m for m in ms if m.get("hg") is None), key=lambda m: m["kickoff"])
        if not ms:
            continue
        name = PRIORITY[lid]
        lines = [f"🔥 <b>{name} MATCHDAY</b>", f"{local.strftime('%A %d %B')} · {len(ms)} {'match' if len(ms) == 1 else 'matches'}", ""]
        for m in ms:
            h, a = _names(data, m)
            tag = "🆓" if str(m["id"]) in free else "⭐"
            lines.append(f"{tag} {_time(m['kickoff'])} · <b>{escape(h)} – {escape(a)}</b>")
        lines += ["", "🆓 free prediction · ⭐ full prediction with Premium",
                  "Line-ups, live goals and full-time results for every match here today 👇"]
        rows = [{"hk": m["hk"], "ak": m["ak"], "mid": _time(m["kickoff"]).replace(" GMT", ""),
                 "tag": "FREE" if str(m["id"]) in free else "PREMIUM"} for m in ms]
        sub = f"{local.strftime('%A %d %B')} · kick-off times GMT"
        out.append({"key": f"md:{lid}:{local.strftime('%Y-%m-%d')}", "kind": "matchday", "text": "\n".join(lines),
                    "card": lambda cache, name=name, sub=sub, rows=rows, lid=lid: __import__("sharecards").match_list_card(
                        data, f"{name} MATCHDAY", sub, rows, "Predictions for every match on YALLA90", cache, lid=lid),
                    "button": ("📊 Today's predictions", url(origin, "/"))})
    return out


def matchday_results(data, now, origin):
    """When every big-league match of the day has finished: one results post per league, our picks checked ✓/✗."""
    local = now.astimezone(BAGHDAD)
    done = {str(m["id"]): m for m in _finished(now)}
    out = []
    for lid, ms in big_day(data, now).items():
        if len(ms) < 2 or any(str(m["id"]) not in done for m in ms):
            continue
        ms = sorted((done[str(m["id"])] for m in ms), key=lambda m: m["kickoff"])
        name = PRIORITY[lid]
        lines, rows, hits, counted = [f"📋 <b>{name} · ALL RESULTS</b>", local.strftime("%A %d %B"), ""], [], 0, 0
        for m in ms:
            h, a = _names(data, m)
            hit = tip_hit((m.get("tip") or {}).get("k"), m["hg"], m["ag"])
            mark = "" if hit is None else (" ✅" if hit else " ❌")
            if hit is not None:
                counted += 1
                hits += hit
            lines.append(f"{escape(h)} <b>{m['hg']}–{m['ag']}</b> {escape(a)}{mark}")
            rows.append({"hk": m["hk"], "ak": m["ak"], "mid": f"{m['hg']}–{m['ag']}", **({"hit": bool(hit)} if hit is not None else {})})
        summary = None
        if counted:
            lines += ["", f"🎯 <b>YALLA90 picks: {hits}/{counted} correct</b>"]
            summary = f"PICKS {hits}/{counted} CORRECT"
        out.append({"key": f"mdres:{lid}:{local.strftime('%Y-%m-%d')}", "kind": "results", "text": "\n".join(lines),
                    "card": lambda cache, name=name, rows=rows, summary=summary, sub=local.strftime("%A %d %B"), lid=lid: __import__("sharecards").match_list_card(
                        data, f"{name} RESULTS", sub, rows, "Every pick checked against the official result", cache, summary, lid=lid),
                    "button": ("✅ Results and table", url(origin, f"/league/{lid}"))})
    return out


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def premium_teasers(data, now, origin):
    """Big Premium analyses 1–4 h before kick-off: a teaser only (the pick and probabilities stay on the site)."""
    import auto_analysis
    free, picked = auto_analysis.free_ids(data), auto_analysis.picked_ids(data)
    lo, hi = _iso(now + timedelta(hours=1)), _iso(now + timedelta(hours=4))
    out = []
    for m in data.get("matches", []):
        ident = str(m["id"])
        if ident in free or ident not in picked or not (lo <= m["kickoff"] <= hi) or not _big(data, m):
            continue
        h, a = _names(data, m)
        lines = [f"⭐ <b>PREMIUM ANALYSIS</b> · {escape(_league(data, m))}", f"<b>{escape(h)} vs {escape(a)}</b>",
                 f"🕒 Kick-off {_time(m['kickoff'])}", "",
                 "Our win probabilities, the pick, expected goals and the key players for this big match are ready for Premium members. 🔒"]
        out.append({"key": f"prem:{ident}", "kind": "premium", "text": "\n".join(lines),
                    "photo": f"{origin}/share/{ident}.png?lang=en",
                    "button": ("⭐ Unlock the analysis", url(origin, f"/analysis/match/{ident}"))})
    return out


def _lineups(record):
    """[(team id, team name, formation, coach, [11 names])] from the API-Football fixture record."""
    out = []
    for l in (record or {}).get("lineups") or []:
        xi = [(p.get("player") or {}).get("name") for p in l.get("startXI") or []]
        xi = [n for n in xi if n]
        if len(xi) >= 11:
            out.append((str((l.get("team") or {}).get("id")), (l.get("team") or {}).get("name") or "", l.get("formation") or "",
                        (l.get("coach") or {}).get("name") or "", xi[:11]))
    return out


def lineups(data, now, origin, record=None):
    """Confirmed line-ups of big matches (published about an hour before kick-off)."""
    if not record:
        return []
    import auto_analysis
    picked = auto_analysis.picked_ids(data)
    lo, hi = _iso(now), _iso(now + timedelta(minutes=80))
    out = []
    for m in data.get("matches", []):
        ident = str(m["id"])
        if not (lo <= m["kickoff"] <= hi) or not _cover(data, m):
            continue
        teams = _lineups(record(ident))
        if len(teams) != 2:
            continue
        h, a = _names(data, m)
        lines = [f"📋 <b>CONFIRMED LINE-UPS</b> · {escape(_league(data, m))}", f"<b>{escape(h)} vs {escape(a)}</b> · {_time(m['kickoff'])}"]
        for _, name, formation, coach, xi in teams:
            lines += ["", f"<b>{escape(name)}</b>" + (f" ({escape(formation)})" if formation else ""), escape(", ".join(xi))]
            if coach:
                lines.append(f"Coach: {escape(coach)}")
        path = f"/analysis/match/{ident}" if ident in picked else f"/match/{ident}"
        league = f"{_league(data, m)} · {_time(m['kickoff'])}"
        out.append({"key": f"xi:{ident}", "kind": "lineups", "text": "\n".join(lines),
                    "card": lambda cache, m=m, teams=teams, league=league: __import__("sharecards").lineups_card(data, m, teams, league, cache),
                    "button": ("📊 Match centre", url(origin, path))})
    return out


def kickoffs(data, now, origin, record=None):
    """Big matches as they kick off, with the venue, and a link to follow them live."""
    import auto_analysis
    picked = auto_analysis.picked_ids(data)
    lo, hi = _iso(now - timedelta(minutes=15)), _iso(now)
    out = []
    for m in data.get("matches", []) + data.get("past", []):
        ident = str(m.get("id", ""))
        if not (lo <= m.get("kickoff", "") <= hi) or not _cover(data, m):
            continue
        h, a = _names(data, m)
        fx = ((record(ident) if record else None) or {}).get("fixture") or {}
        venue = " · ".join(x for x in ((fx.get("venue") or {}).get("name"), (fx.get("venue") or {}).get("city")) if x)
        lines = [f"🟢 <b>KICK-OFF</b> · {escape(_league(data, m))}", f"<b>{escape(h)} vs {escape(a)}</b>"]
        if venue:
            lines.append(f"🏟 {escape(venue)}")
        if fx.get("referee"):
            lines.append(f"🧑‍⚖️ {escape(fx['referee'])}")
        lines += ["", "Live score, events and statistics on YALLA90 👇"]
        path = f"/analysis/match/{ident}" if ident in picked else f"/match/{ident}"
        out.append({"key": f"ko:{ident}", "kind": "kickoff", "text": "\n".join(lines),
                    "card": lambda cache, m=m, lg=_league(data, m), v=venue: __import__("sharecards").kickoff_card(data, m, lg, v, cache),
                    "button": ("🔴 Follow live", url(origin, path))})
    return out


def news_reports(data, now, origin, reports=None):
    """Published match reports of big matches (skipped when the full-time post already went out)."""
    import news
    out = []
    recent = _iso(now - timedelta(hours=30))
    for f in (reports() if reports else []):
        if f.get("kickoff", "") < recent:
            continue
        m = {"hk": f["home"]["id"], "ak": f["away"]["id"], "league": (f.get("league") or {}).get("id")}
        if not _big(data, m):
            continue
        try:
            lead = next((t for k, t in news.story_parts(f, "en") if k == "lead"), "")
            title = news.headline(f, "en")
        except Exception:
            continue
        lines = [f"📰 <b>MATCH REPORT</b> · {escape((f.get('league') or {}).get('name') or '')}", f"<b>{escape(title)}</b>"]
        if lead:
            lines += ["", escape(lead[:600])]
        out.append({"key": f"news:{f['fixture']}", "skip_if": f"ft:{f['fixture']}", "kind": "news", "text": "\n".join(lines),
                    "photo": f"{origin}/share/analysis/{f['fixture']}.png?lang=en",
                    "button": ("📰 Read the report", url(origin, news.path("en", f)))})
    return out


def weekly_record(data, now, origin):
    """Sunday 22:30: the real hit rate of the last 7 days."""
    local = now.astimezone(BAGHDAD)
    if local.weekday() != 6 or (local.hour, local.minute) < (22, 30):
        return None
    since = _iso(now - timedelta(days=7))
    n = hits = 0
    for m in _finished(now, days=8):
        if m["kickoff"] < since:
            continue
        hit = tip_hit((m.get("tip") or {}).get("k"), m["hg"], m["ag"])
        if hit is not None:
            n += 1
            hits += hit
    if n < 5:
        return None
    text = ("📈 <b>OUR WEEK IN NUMBERS</b>", "",
            f"🎯 <b>{hits}/{n} predictions correct ({round(hits * 100 / n)}%)</b> in the last 7 days.",
            "Every pick is published before kick-off and checked against the official result — wins and misses.")
    return {"key": f"record:{local.strftime('%G-W%V')}", "kind": "record", "text": "\n".join(text),
            "card": lambda cache: __import__("sharecards").number_card("OUR WEEK IN NUMBERS", f"{round(hits * 100 / n)}%",
                                                                       f"{hits} of {n} predictions correct", "Last 7 days", cache),
            "button": ("✅ See every result", url(origin, "/latest"))}


def weekly_fans(now, origin, top=None):
    """Sunday 21:00: the week's top 3 fan predictors (public profile names only)."""
    local = now.astimezone(BAGHDAD)
    if local.weekday() != 6 or local.hour < 21 or not top:
        return None
    rows = [r for r in (top() or []) if r.get("name")][:3]
    if len(rows) < 3:
        return None
    medals = ("🥇", "🥈", "🥉")
    lines = ["🏆 <b>FAN LEADERBOARD · THIS WEEK</b>", ""]
    lines += [f"{medals[i]} <b>{escape(r['name'])}</b> — {r['points']} pts" for i, r in enumerate(rows)]
    lines += ["", "Predict the scores, climb the table and win Premium days. The week resets on Monday 👇"]
    return {"key": f"fans:{local.strftime('%G-W%V')}", "kind": "fans", "text": "\n".join(lines),
            "card": lambda cache: __import__("sharecards").fans_card(rows, "This week's top predictors", cache),
            "button": ("🏆 Leaderboard", url(origin, "/leaderboard"))}


def morning_digest(data, now, origin):
    import auto_analysis, tiers
    today = now.strftime("%Y-%m-%d")
    ids = auto_analysis.daily_picks(data).get(today) or []
    rows = {str(m["id"]): m for m in data.get("matches", [])}
    free = auto_analysis.free_ids(data)
    ms = sorted((rows[i] for i in ids if i in rows), key=lambda m: m["kickoff"])
    if not ms:
        return None
    lines = ["⚽ <b>TODAY ON YALLA90</b>", f"{now.strftime('%A %d %B')} · {len(ms)} match {'analysis' if len(ms) == 1 else 'analyses'}", ""]
    for m in ms:
        h, a = _names(data, m)
        tag = "🆓" if str(m["id"]) in free else "⭐"
        fire = "🔥 " if tiers.match(data, m) == 1 else ""
        lines.append(f"{tag} {_time(m['kickoff'])} · {fire}<b>{escape(h)} – {escape(a)}</b>")
    lines += ["", "🆓 free analysis · ⭐ Premium", "Win probabilities, form, key players and our pick for every match 👇"]
    rows = [{"hk": m["hk"], "ak": m["ak"], "mid": _time(m["kickoff"]).replace(" GMT", ""),
             "tag": "FREE" if str(m["id"]) in free else "PREMIUM"} for m in ms]
    sub = f"{now.strftime('%A %d %B')} · kick-off times GMT"
    return {"key": f"digest:{today}", "kind": "digest", "text": "\n".join(lines),
            "card": lambda cache: __import__("sharecards").match_list_card(data, "TODAY'S ANALYSES", sub, rows,
                                                                            "Free analyses and fan predictions every day", cache),
            "button": ("📊 Open today's analyses", url(origin, "/analysis"))}


def free_analyses(data, now, origin):
    """FREE analyses whose kick-off is 1–4 hours away."""
    import auto_analysis
    free = auto_analysis.free_ids(data)
    lo = (now + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    hi = (now + timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = []
    for m in data.get("matches", []):
        ident = str(m["id"])
        if ident not in free or not (lo <= m["kickoff"] <= hi):
            continue
        h, a = _names(data, m)
        lines = [f"🔥 <b>FREE ANALYSIS</b> · {escape(_league(data, m))}", f"<b>{escape(h)} vs {escape(a)}</b>",
                 f"🕒 Kick-off {_time(m['kickoff'])}"]
        if m.get("pH") is not None:
            lines.append(f"📊 {escape(h)} {pct(m['pH'])} · Draw {pct(m['pD'])} · {escape(a)} {pct(m['pA'])}")
        tip = tip_text((m.get("tip") or {}).get("k"), h, a)
        if tip:
            lines.append(f"🎯 Our pick: <b>{escape(tip)}</b>")
        lines += ["", "Form, expected goals, key players and line-ups in the full analysis 👇"]
        out.append({"key": f"free:{ident}", "kind": "free", "text": "\n".join(lines),
                    "photo": f"{origin}/share/analysis/{ident}.png?lang=en",
                    "button": ("📈 Read the full analysis", url(origin, f"/analysis/match/{ident}"))})
    return out


def _finished(now, days=1.5):
    """Predictions finished recently (the same archive the site's results list uses)."""
    import archive_policy, predict, sources
    evidence = archive_policy.live_evidence(sources.LIVE_FILE)
    recent = (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = []
    for mid, a in predict.load_archive().items():
        if a["kickoff"] >= recent and a.get("hg") is not None and archive_policy.eligible(a, now, evidence.get(mid)):
            out.append(dict(a, id=mid))
    return out


def final_results(data, now, origin, report=None):
    """Each analysed match once it has a final score. It waits (up to 3 h after kick-off) for the published match report,
    so the card and the text carry every scorer; report(fixture) returns those facts or None."""
    import auto_analysis
    picked = auto_analysis.picked_ids(data)
    fresh = (now - timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%SZ")   # live results only, no backlog
    out = []
    for m in _finished(now):
        ident = str(m["id"])
        if (ident not in picked and not _prio(m)) or m["kickoff"] < fresh:
            continue
        facts = report(ident) if report else None
        late = m["kickoff"] < (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
        if report and not facts and not late:
            continue
        h, a = _names(data, m)
        lines = [f"🏁 <b>FULL TIME</b> · {escape(_league(data, m))}", f"<b>{escape(h)} {m['hg']}–{m['ag']} {escape(a)}</b>"]
        goals = {}
        for e in (facts or {}).get("events") or []:
            if e.get("code") in ("goal", "pen", "own"):
                mark = f'{e["min"]}\'' + (" pen" if e["code"] == "pen" else " og" if e["code"] == "own" else "")
                goals.setdefault(e.get("player") or "?", []).append(mark)
        if goals:
            lines.append("⚽ " + escape(" · ".join(f'{p} {", ".join(v)}' for p, v in goals.items()), quote=False))
        k = (m.get("tip") or {}).get("k")
        tip, hit = tip_text(k, h, a), tip_hit(k, m["hg"], m["ag"])
        if tip and hit is not None:
            lines.append(f"🎯 YALLA90 pick: {escape(tip)} {'✅' if hit else '❌'}")
        lines += ["", "Scorers, statistics and the match review 👇"]
        out.append({"key": f"ft:{ident}", "kind": "result", "text": "\n".join(lines),
                    "photo": f"{origin}/share/ft/{ident}.png?v=1",
                    "button": ("📰 Match review", url(origin, f"/analysis/review/{ident}")) if ident in picked
                    else ("📊 Match centre", url(origin, f"/match/{ident}"))})
    return out


def results_digest(data, now, origin):
    """Every prediction that finished on this Baghdad day, with the real hit rate."""
    local = now.astimezone(BAGHDAD)
    start = datetime(local.year, local.month, local.day, tzinfo=BAGHDAD).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = [m for m in _finished(now) if m["kickoff"] >= start and (m.get("tip") or {}).get("k")]
    if not rows:
        return None
    rows.sort(key=lambda m: m["kickoff"])
    lines, hits, counted, card_rows = [f"📋 <b>PREDICTION RESULTS</b> · {local.strftime('%d %B')}", ""], 0, 0, []
    for m in rows[:25]:
        h, a = _names(data, m)
        hit = tip_hit(m["tip"]["k"], m["hg"], m["ag"])
        if hit is None:
            continue
        counted += 1
        hits += hit
        lines.append(f"{'✅' if hit else '❌'} {escape(h)} {m['hg']}–{m['ag']} {escape(a)}")
        card_rows.append({"hk": m["hk"], "ak": m["ak"], "mid": f"{m['hg']}–{m['ag']}", "hit": bool(hit)})
    if not counted:
        return None
    if len(rows) > 25:
        lines.append(f"… and {len(rows) - 25} more on the site")
    lines += ["", f"🎯 <b>{hits}/{counted} correct ({round(hits * 100 / counted)}%)</b>",
              "Every pick is published before kick-off and checked against the official result."]
    summary = f"{hits}/{counted} CORRECT · {round(hits * 100 / counted)}%"
    sub = local.strftime("%A %d %B") + ("" if len(card_rows) <= 12 else f" · first 12 of {len(card_rows)}")
    return {"key": f"results:{local.strftime('%Y-%m-%d')}", "kind": "results", "text": "\n".join(lines),
            "card": lambda cache: __import__("sharecards").match_list_card(data, "PREDICTION RESULTS", sub, card_rows,
                                                                            "Every pick checked against the official result", cache, summary),
            "button": ("✅ All results", url(origin, "/latest"))}


WEEKLY = {0: ("awards", "🏆 <b>TEAM OF THE WEEK</b>\nThe best XI, Player and Coach of the Week — chosen from real match ratings.",
              "🏆 See the Awards", "/awards"),
          1: ("power", "⚡ <b>GLOBAL POWER RANKINGS</b>\nThe strongest clubs in the world this week, rated by the YALLA90 Power Index.",
              "⚡ Full Top 100", "/power-rankings"),
          4: ("wonderkids", "⭐ <b>WONDERKIDS</b>\nThe best young talents (16–23), ranked by the YALLA90 Talent Index.",
              "⭐ See all young talents", "/wonderkids")}


def weekly(now, origin):
    local = now.astimezone(BAGHDAD)
    if local.weekday() not in WEEKLY or local.hour < 15:
        return None
    kind, text, label, path = WEEKLY[local.weekday()]
    post = {"key": f"{kind}:{local.strftime('%G-W%V')}", "kind": kind, "text": text + "\n\nNew every week 👇",
            "photo": f"{origin}/share/pillar/{kind}.png?lang=en&f=post", "button": (label, url(origin, path))}
    if kind == "fantasy":
        post.pop("photo")
    return post


PRIZE = "🏆 Top Fan Predictors win free YALLA90 Premium!"
CTA = {"free": "🎯 Fan Predictions: predict the exact score before kick-off\n💬 Live Discussion opens on the match page",
       "premium": "🎯 Post your Fan Prediction before kick-off and climb the leaderboard",
       "digest": "🎯 Fan Predictions on every match today · 💬 Live Discussion with fans worldwide",
       "lineups": "🎯 Last chance for your Fan Prediction · 💬 Live Discussion is open",
       "kickoff": "💬 Join the Live Discussion now — talk the match with fans in 20 languages",
       "result": "💬 Talk about the result in the Live Discussion · 🎯 Fan Predictions for the next match",
       "news": "💬 Live Discussion and 🎯 Fan Predictions on every match at YALLA90",
       "results": "🎯 Think you can beat us? Make your Fan Predictions and climb the leaderboard",
       "record": "🎯 Think you can beat us? Make your Fan Predictions and climb the leaderboard",
       "fans": "🎯 The Fan Predictions table resets every Monday · 💬 Live Discussion on every match",
       "goal": "💬 React in the Live Discussion now",
       "halftime": "💬 Second half coming — join the Live Discussion",
       "quiz": "🧠 Play the full quiz on YALLA90 · 🎯 Fan Predictions on every match",
       "fantasy": "🛡 One free team · Premium: all five leagues · ⚡ Live points",
       "premium_ad": "📊 Our full public track record: yalla90.app/accuracy",
       "matchday": "🎯 Post your Fan Predictions before kick-off · 💬 Live Discussion on every match",
       "round": "🔮 Predictions for the next round are already on YALLA90",
       "compare": "⚖️ Compare any two players or clubs — free on YALLA90",
       "preview": "📊 Our full public track record: yalla90.app/accuracy"}
CTA_DEFAULT = "🎯 Fan Predictions · 💬 Live Discussion on every match"


def with_link(post):
    """Every post also carries the community call (Fan Predictions, Live Discussion) and the website link as visible text."""
    if not post.get("button") or post.get("kind") == "app":
        return post
    post["text"] = post["text"] + "\n\n" + CTA.get(post.get("kind"), CTA_DEFAULT) + "\n" + PRIZE
    if "utm_content=" not in post["button"][1] and post.get("kind"):
        post["button"] = (post["button"][0], post["button"][1] + "&utm_content=" + post["kind"])
    full = post["button"][1]
    shown = full.split("?")[0].replace("https://", "").replace("http://", "").rstrip("/")
    tags = "#YALLA90 #Football #Predictions"
    post["text"] = f'{post["text"]}\n\n🔗 <a href="{escape(full, quote=True)}">{escape(shown)}</a>\n{tags}'
    try:      # the Mini App button sits under the post: say so in the text too
        if post.get("kind") not in ("premium_ad", "preview") and app_link(post.get("kind")):
            label = "Play Fantasy in Telegram" if post.get("kind") == "fantasy" else "Open the YALLA90 App"
            post["text"] += f"\n\n📱 Predictions, Fantasy & Quiz inside Telegram — tap <b>{label}</b> 👇"
    except Exception:
        pass
    return post


# ---------------------------------------------------------------- live alerts, transfers, quiz, history, comparison, statistics
LIVE_ST = {"1H", "2H", "HT", "ET", "BT", "P", "LIVE"}


def _live():
    try:
        import archive_policy, sources
        return archive_policy.live_evidence(sources.LIVE_FILE)
    except Exception:
        return {}


def _last_scorer(record, hg, ag):
    """The scorer of the latest goal, when the match record's events already match the live score."""
    goals = [e for e in (record or {}).get("events") or [] if (e.get("type") or "").lower() == "goal"
             and (e.get("detail") or "").lower() != "missed penalty"]
    if not goals or len(goals) != (hg or 0) + (ag or 0):
        return None
    e = goals[-1]
    name = (e.get("player") or {}).get("name")
    detail = (e.get("detail") or "").lower()
    return name and (name + (" (pen)" if "penalty" in detail else " (og)" if "own" in detail else ""))


def live_alerts(data, now, origin, record=None, live=None):
    """Big matches only: a GOAL! card at every new score and a HALF-TIME card."""
    import auto_analysis
    live = live if live is not None else _live()
    picked = auto_analysis.picked_ids(data)
    recent = _iso(now - timedelta(hours=3))
    out = []
    for m in data.get("matches", []) + data.get("past", []):
        ident = str(m.get("id", ""))
        ev = live.get(ident) or {}
        if m.get("kickoff", "") < recent or m.get("kickoff", "") > _iso(now) or ev.get("st") not in LIVE_ST or not _cover(data, m):
            continue
        hg, ag, el = ev.get("hg"), ev.get("ag"), ev.get("el")
        if hg is None or ag is None:
            continue
        h, a = _names(data, m)
        league = _league(data, m)
        path = f"/analysis/match/{ident}" if ident in picked else f"/match/{ident}"
        if ev["st"] == "HT":
            out.append({"key": f"ht:{ident}", "kind": "halftime",
                        "text": f"⏸ <b>HALF-TIME</b> · {escape(league)}\n<b>{escape(h)} {hg}–{ag} {escape(a)}</b>\n\nStatistics and the live discussion 👇",
                        "card": lambda cache, m=m, hg=hg, ag=ag, lg=league: __import__("sharecards").live_card(data, m, "HALF-TIME", hg, ag, None, None, lg, cache),
                        "button": ("🔴 Follow live", url(origin, path))})
            continue
        if hg + ag == 0:
            continue
        scorer = _last_scorer(record(ident) if record else None, hg, ag)
        lines = [f"⚽ <b>GOAL!</b> · {escape(league)}", f"<b>{escape(h)} {hg}–{ag} {escape(a)}</b>" + (f" · {el}'" if el else "")]
        if scorer:
            lines.append(f"🎯 {escape(scorer)}")
        out.append({"key": f"goal:{ident}:{hg}-{ag}", "kind": "goal", "text": "\n".join(lines),
                     "card": lambda cache, m=m, hg=hg, ag=ag, el=el, sc=scorer, lg=league: __import__("sharecards").live_card(data, m, "GOAL!", hg, ag, el, sc, lg, cache),
                     "button": ("🔴 Follow live", url(origin, path))})
    return out


def transfer_posts(now, origin, stories=None):
    """Official transfers confirmed in the last day (the clubs' own announcements, as on the Transfers page)."""
    import transfers
    out = []
    since = _iso(now - timedelta(hours=24))
    for st in (stories() if stories else []):
        if st.get("status") != "official" or (st.get("created") or "") < since:
            continue
        head = transfers.text(st, "en")
        lines = [f"✅ <b>OFFICIAL TRANSFER</b>", f"<b>{escape(st.get('player') or head.get('headline') or '')}</b>"]
        if st.get("from_name") or st.get("to_name"):
            lines.append(f"{escape(st.get('from_name') or '—')} ➡️ {escape(st.get('to_name') or '—')}")
        if st.get("fee"):
            lines.append(f"💰 {escape(st['fee'])}")
        if head.get("headline"):
            lines += ["", escape(head["headline"])]
        pid = st.get("player_id")
        photo = f"https://media.api-sports.io/football/players/{pid}.png" if pid and str(pid).isdecimal() else None
        out.append({"key": f"tr:{st['id']}", "kind": "transfer", "text": "\n".join(lines),
                    "card": lambda cache, st=st, photo=photo: __import__("sharecards").transfer_card(
                        st.get("player") or "", st.get("from_name"), st.get("from_logo"), st.get("to_name"), st.get("to_logo"),
                        st.get("fee"), cache, photo),
                    "button": ("🔄 Transfer centre", url(origin, transfers.path("en", st)))})
    return out[:6]


def daily_quiz(now, origin):
    """16:00 Baghdad: one question from the YALLA90 quiz bank as a Telegram quiz poll."""
    local = now.astimezone(BAGHDAD)
    if local.hour < 16:
        return None
    import random
    import quiz
    rng = random.Random("tgquiz" + local.strftime("%Y-%m-%d"))
    pool = sorted(q for q, d in quiz.BANK.items() if d["diff"] in ("easy", "medium"))
    qd = quiz.BANK[rng.choice(pool)]
    opts = [quiz.show("en", qd, v) for v in quiz.options(qd, rng)]
    question = quiz.text("en", qd)
    if len(question) > 280 or any(len(o) > 100 for o in opts):
        return None
    return {"key": f"quiz:{local.strftime('%Y-%m-%d')}", "kind": "quiz", "text": "🧠 Daily Football Quiz",
            "poll": {"question": "🧠 " + question, "options": opts, "correct": opts.index(quiz.show("en", qd, qd["ans"]))},
            "button": ("🧠 Play the full quiz", url(origin, "/quiz"))}


COMP = {"world-cup": "World Cup", "euro": "EURO", "champions-league": "Champions League", "premier-league": "Premier League"}


def history_post(now, origin):
    """13:00 Baghdad: a World Cup/EURO final on its anniversary, otherwise a final picked for the day."""
    local = now.astimezone(BAGHDAD)
    if local.hour < 13:
        return None
    import random
    import history
    today, items = history.on_this_day(now)
    if today and items:
        slug, f = items[0]
    else:
        rng = random.Random("tghist" + local.strftime("%Y-%m-%d"))
        slug = rng.choice(("world-cup", "euro", "champions-league"))
        finals = [f for f in history.finals(slug) if f.get("score")]
        if not finals:
            return None
        f = rng.choice(finals)
    comp = COMP.get(slug, slug)
    year = f.get("year")
    lines = [("📅 <b>ON THIS DAY</b>" if today else "📜 <b>FOOTBALL HISTORY</b>"), f"<b>{comp} final {year}</b>",
             f"🏆 {escape(f['winner'])} {escape(f.get('score') or '')} {escape(f.get('runner') or '')}"]
    if f.get("host"):
        lines.append(f"📍 {escape(f['host'])}")
    lines += ["", "Every final and every champion in the YALLA90 history centre 👇"]
    return {"key": f"hist:{local.strftime('%Y-%m-%d')}", "kind": "history", "text": "\n".join(lines),
            "card": lambda cache: __import__("sharecards").history_card(comp, year, f["winner"], f.get("score"), f.get("runner") or "",
                                                                        f.get("host"), f.get("note"), cache, today),
            "button": ("📜 History centre", url(origin, history.path("en", slug)))}


ROTATION = ("39", "140", "135", "78", "61")


def _season_players(lid):
    import compare
    profiles, _ = compare.data()
    out = []
    for p in profiles.values():
        st = p.get("season") or {}
        if str(st.get("league_id")) == lid and st.get("min"):
            out.append((p, st))
    return out


def comparison_post(data, now, origin):
    """18:00 Baghdad: two players of the same position in one big league, both regulars this season, side by side
    (season totals from API-Football). The position and the league rotate every day."""
    local = now.astimezone(BAGHDAD)
    if local.hour < 18:
        return None
    import compare
    lid = ROTATION[local.toordinal() % len(ROTATION)]
    pos = ("F", "M", "D")[(local.toordinal() // len(ROTATION)) % 3]
    score = {"F": lambda st: ((st.get("g") or 0) + (st.get("a") or 0) * .7, st.get("rating") or 0),
             "M": lambda st: ((st.get("g") or 0) + (st.get("a") or 0), st.get("rating") or 0),
             "D": lambda st: (st.get("rating") or 0, (st.get("g") or 0) + (st.get("a") or 0))}[pos]
    pool = [(p, st) for p, st in _season_players(lid) if (st.get("pos") or p.get("pos")) == pos and (st.get("min") or 0) >= 450]
    pool.sort(key=lambda x: score(x[1]), reverse=True)
    if len(pool) < 2:
        return None
    first = pool[0]
    second = next((x for x in pool[1:] if (x[1].get("min") or 0) >= .6 * (first[1].get("min") or 0)), None)
    if not second:
        return None
    rows = [first, second]
    league = ((data.get("leagues") or {}).get(lid) or {}).get("name") or rows[0][1].get("league") or ""
    def side(p, st):
        return {"name": p["name"], "photo": p.get("photo") or PHOTO % p["id"], "team_logo": f"https://media.api-sports.io/football/teams/{st.get('team')}.png" if st.get("team") else None,
                "rows": []}
    (pa, sa), (pb, sb) = rows
    a, b = side(pa, sa), side(pb, sb)
    rating = lambda st: round(st["rating"], 2) if st.get("rating") else None
    stat = [("Goals", sa.get("g"), sb.get("g")), ("Assists", sa.get("a"), sb.get("a")),
            ("Rating", rating(sa), rating(sb)), ("Minutes", int(sa.get("min") or 0), int(sb.get("min") or 0))]
    if pos == "D":
        stat = [stat[2], stat[0], stat[1], stat[3]]
    a["rows"] = stat
    title, plural = POS[pos]
    lines = [f"⚖️ <b>{title} FACE-OFF</b> · {escape(league)}", f"<b>{escape(pa['name'])} vs {escape(pb['name'])}</b>", ""]
    for label, va, vb in stat:
        show = lambda v: "—" if v is None else (f"{v:g}" if isinstance(v, float) else str(v))
        lines.append(f"{label}: <b>{show(va)}</b> – <b>{show(vb)}</b>")
    lines += ["", f"Two of the season's best {plural.lower()} in {escape(league)}. Who would you pick?",
              "Compare any two players or clubs on YALLA90 👇"]
    return {"key": f"cmp:{local.strftime('%Y-%m-%d')}", "kind": "compare", "text": "\n".join(lines),
            "card": lambda cache: __import__("sharecards").compare_card(a, b, f"{league} · {plural} · season", cache),
            "button": ("⚖️ Full comparison", url(origin, compare.pair_path("en", pa, pb)))}


PHOTO = "https://media.api-sports.io/football/players/%s.png"


def stats_post(data, now, origin):
    """Wednesday and Saturday 20:00 Baghdad: the top 5 scorers of a big league."""
    local = now.astimezone(BAGHDAD)
    if local.weekday() not in (2, 5) or local.hour < 20:
        return None
    import stats_centre
    lid = ROTATION[(local.toordinal() // 3) % len(ROTATION)]
    rows = sorted(_season_players(lid), key=lambda x: (-(x[1].get("g") or 0), x[1].get("min") or 0))[:5]
    rows = [(p, st) for p, st in rows if st.get("g")]
    if len(rows) < 5:
        return None
    league = ((data.get("leagues") or {}).get(lid) or {}).get("name") or rows[0][1].get("league") or ""
    card_rows = [{"name": p["name"], "photo": p.get("photo") or PHOTO % p["id"], "team": st.get("team_name"),
                  "team_logo": f"https://media.api-sports.io/football/teams/{st.get('team')}.png" if st.get("team") else None,
                  "value": int(st["g"]), "unit": "goals"} for p, st in rows]
    lines = [f"📊 <b>TOP SCORERS</b> · {escape(league)}", ""]
    lines += [f"{i + 1}. {escape(r['name'])} ({escape(r['team'] or '')}) — {r['value']}" for i, r in enumerate(card_rows)]
    lines += ["", "Goals per 90, assists, key passes and more in the statistics centre 👇"]
    return {"key": f"stats:{local.strftime('%Y-%m-%d')}", "kind": "stats", "text": "\n".join(lines),
            "card": lambda cache: __import__("sharecards").leaders_card("TOP SCORERS", f"{league} · season", card_rows, cache),
            "button": ("📊 Statistics centre", url(origin, stats_centre.path("en", lid)))}

def fantasy_prices(now, origin, facts):
    """The day's real YALLA90 Fantasy price moves (risers and fallers), once a day from 11:00 Baghdad, only when
    prices actually moved."""
    ch = (facts or {}).get("prices")
    local = now.astimezone(BAGHDAD)
    if not ch or not (ch.get("up") or ch.get("down")) or local.hour < 11:
        return None
    pos = {"G": "GK", "D": "DEF", "M": "MID", "F": "FWD"}

    def line(r, rising):
        arrow = "🟢 ▲" if rising else "🔴 ▼"
        own = f' · {r["owned"]:g}% owned' if r.get("owned") is not None else ""
        return (f'{arrow} <b>{escape(r["name"])}</b> ({escape(r["team_name"])}, {pos.get(r["pos"], r["pos"])}) '
                f'{r["old"] / 10:.1f}M → <b>{r["new"] / 10:.1f}M</b>{own}')
    parts = ["💹 <b>FANTASY PRICE CHANGES</b>"]
    if ch.get("up"):
        parts.append("\n📈 <b>Rising</b>\n" + "\n".join(line(r, True) for r in ch["up"]))
    if ch.get("down"):
        parts.append("\n📉 <b>Falling</b>\n" + "\n".join(line(r, False) for r in ch["down"]))
    more = (ch.get("n_up") or 0) + (ch.get("n_down") or 0) - len(ch.get("up") or []) - len(ch.get("down") or [])
    if more > 0:
        parts.append(f"\n➕ {more} more price changes in the app")
    parts.append("\nPrices move with what managers buy and sell. <b>Buy before they rise, sell before they fall.</b>")
    return {"key": f"fyprice:{ch['day']}", "kind": "fantasy", "text": "\n".join(parts),
            "card": lambda cache, c=ch: __import__("sharecards").fantasy_prices_card(c, cache),
            "button": ("💹 Make your transfers", url(origin, "/fantasy"))}


def premium_daily(now, origin, data, facts):
    """One Premium ad a day from 17:00 Baghdad: our real 30-day record, today's matches, or what Premium gives."""
    import premium_ads
    local = now.astimezone(BAGHDAD)
    if local.hour < 17 or not facts:
        return None
    v = premium_ads.variant(facts, now)
    price, plan = premium_ads.per_day(facts["plans"])
    feats = ("🔓 <b>Full predictions for every match</b> — win chances, the pick, expected goals and match power\n"
             "📊 Deep stats, the full Value Index and team analysis\n"
             "🛡 Fantasy in all five big leagues, with expected points\n"
             "🚫 No ads on the whole site")
    if v == "proof":
        t = facts["track"]
        head = (f"✅ <b>{t['pct']}% OF OUR MAIN PREDICTIONS CAME TRUE</b>\n"
                f"<b>{t['hits']} of {t['n']} matches in the last 30 days</b> — every one published before kick-off and checked "
                f"against the final score on our public track record.")
    elif v == "today":
        n, fr = facts["today"]["n"], facts["today"]["free"]
        big = [m for m in facts["today"]["matches"] if _big(data, m)][:3]
        lines = "".join(f"\n⚽ {escape(' vs '.join(_names(data, m)))} · {_time(m['kickoff'])}" for m in big)
        head = (f"🔒 <b>{n} MATCHES TODAY · {fr} FREE</b>\n"
                f"<b>Premium unlocks the full prediction for all {n}.</b>{lines}")
    else:
        head = (f"⭐ <b>YALLA90 PREMIUM</b>\n<b>From {price} a day</b> with the {plan}ly plan — "
                "the full YALLA90 football intelligence, for every match.")
    text = head + "\n\n" + feats + f"\n\n💳 Paid securely in USDT · from <b>{price}/day</b>"
    key = f"premad:{local.strftime('%Y-%m-%d')}"
    return {"key": key, "kind": "premium_ad", "text": text,
            "card": lambda cache, f=facts, v=v, data=data: __import__("sharecards").premium_promo_card(f, v, data, cache),
            "button": ("⭐ Get Premium", url(origin, "/", "premium_ad") + "#premium")}




CONTENT_PLAN = {"digest": ("پێشبینییەکانی ئەمڕۆ", 4), "quiz": ("کوییزی ڕۆژانە", 5), "fantasy": ("Fantasy", 5),
                "premium_ad": ("ڕیکلامی Premium", 5), "preview": ("Premium ی بەخۆڕایی هەفتە", 1),
                "compare": ("بەراوردی یاریزان و یانە", 6), "awards": ("Awards", 1), "power": ("Global Power Rankings", 1),
                "wonderkids": ("Wonderkids", 2)}       # posts expected every 7 days: nothing on the site is forgotten

WRAP = {"39": "PREMIER LEAGUE", "140": "LA LIGA", "135": "SERIE A", "78": "BUNDESLIGA", "61": "LIGUE 1",
        "2": "CHAMPIONS LEAGUE", "3": "EUROPA LEAGUE", "848": "CONFERENCE LEAGUE"}


def round_wraps(now, origin, rounds=None):
    """A round of the big five or a UEFA league phase is complete: the table after it, the season's top scorers and
    assist makers (when the statistics are there), with links to the round report, the table and the stats centre."""
    import round_reports, stats_centre
    local = now.astimezone(BAGHDAD)
    if not (10 <= local.hour < 23):
        return []
    out = []
    since = (now - timedelta(hours=36)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for r in (rounds() if rounds else []):
        lid = str(r["league"])
        if lid not in WRAP or r["published"] < since:
            continue
        f = r["facts"]
        rnd = round_reports.round_name(r["round"], "en")
        name = WRAP[lid]
        table = f.get("table") or []
        players = _season_players(lid)
        top = lambda key: [{"name": p["name"], "team": st.get("team_name") or "", "value": int(st.get(key) or 0)}
                           for p, st in sorted(players, key=lambda x: (-(x[1].get(key) or 0), x[1].get("min") or 0))[:3]
                           if st.get(key)]
        scorers, assists = top("g"), top("a")
        lines = [f"🏁 <b>{name} · {escape(rnd.upper())} COMPLETE</b>", ""]
        st = f.get("stats") or {}
        if st.get("goals") is not None:
            lines.append(f"⚽ {st['goals']} goals · {st.get('gpm')} per match · {st.get('hw')} home wins · {st.get('d')} draws · {st.get('aw')} away wins")
        if table:
            lines += ["", "📊 <b>Table after the round</b>"]
            for t in table[:5]:
                mv = t.get("move") or 0
                arrow = f" ▲{mv}" if mv > 0 else f" ▼{-mv}" if mv < 0 else ""
                lines.append(f"{t['rank']}. {escape(t['name'])} — <b>{t['pts']} pts</b>{arrow}")
        if scorers:
            lines += ["", "🥇 <b>Top scorers:</b> " + " · ".join(f"{escape(p['name'])} {p['value']}" for p in scorers)]
        if assists:
            lines.append("🅰️ <b>Top assists:</b> " + " · ".join(f"{escape(p['name'])} {p['value']}" for p in assists))
        rep = url(origin, round_reports.path("en", r), "round")
        lines += ["", f'📰 <a href="{escape(rep, quote=True)}">Every result and the next round</a>',
                  f'📈 <a href="{escape(url(origin, stats_centre.path("en", lid), "round"), quote=True)}">Goals, assists and player stats</a>']
        out.append({"key": f"wrap:{r['key']}", "kind": "round", "text": "\n".join(lines),
                    "card": lambda cache, name=name, rnd=rnd, lid=lid, table=table, sc=scorers, asg=assists: __import__("sharecards").round_wrap_card(
                        f"{name}", f"{rnd} complete", lid, table, sc, asg, cache),
                    "button": ("📊 Full table and results", url(origin, f"/league/{lid}", "round"))})
    return out


POS = {"F": ("STRIKERS", "Attackers"), "M": ("MIDFIELDERS", "Midfielders"), "D": ("DEFENDERS", "Defenders")}



def premium_proof(data, now, origin):
    """Tue, Thu and Sat from 20:30 Baghdad: a Premium prediction that came true, shown exactly as members saw it
    before kick-off (win chances, expected goals, the pick) next to the final score. Only settled, pre-kick-off
    predictions of big matches that were NOT free; nothing upcoming is given away."""
    import auto_analysis, predict
    local = now.astimezone(BAGHDAD)
    if local.weekday() not in (1, 3, 5) or (local.hour, local.minute) < (20, 30):
        return None
    free = auto_analysis.free_ids(data)
    since = _iso(now - timedelta(days=4))
    best = None
    for mid, a in predict.load_archive().items():
        if a.get("free") or mid in free or a.get("bf") or a.get("hg") is None or a.get("kickoff", "") < since:
            continue
        k = (a.get("tip") or {}).get("k")
        if not k or not tip_hit(k, a["hg"], a["ag"]):
            continue
        m = dict(a, id=mid)
        rank = (0 if _prio(m) else 1, 0 if _big(data, m) else 1, -(a["tip"].get("p") or 0))
        if best is None or rank < best[0]:
            best = (rank, m)
    if not best:
        return None
    m = best[1]
    h, a_ = _names(data, m)
    k, p = m["tip"]["k"], m["tip"].get("p")
    league = _league(data, m)
    lines = [f"⭐ <b>PREMIUM PICK · IT CAME TRUE</b> · {escape(league)}", f"<b>{escape(h)} {m['hg']}–{m['ag']} {escape(a_)}</b>", "",
             "What Premium members saw <b>before kick-off</b>:",
             f"📊 Win chances: {escape(h)} <b>{pct(m['pH'])}</b> · Draw <b>{pct(m['pD'])}</b> · {escape(a_)} <b>{pct(m['pA'])}</b>"]
    if m.get("xh") is not None and m.get("xa") is not None:
        lines.append(f"⚽ Expected goals: <b>{m['xh']:.1f} – {m['xa']:.1f}</b>")
    lines.append(f"🎯 Our pick: <b>{escape(tip_text(k, h, a_) or k)}</b>" + (f" ({pct(p)})" if p else "") + " ✅")
    lines += ["", "Every match gets this before kick-off with Premium. Our full record is public 👇"]
    return {"key": f"proof:{local.strftime('%Y-%m-%d')}", "kind": "premium_ad", "text": "\n".join(lines),
            "card": lambda cache, m=m, lg=league, tip=tip_text(k, h, a_) or k: __import__("sharecards").premium_proof_card(data, m, lg, tip, cache),
            "button": ("⭐ Get Premium", url(origin, "/", "premium_proof") + "#premium")}


def team_faceoff(now, origin, rounds=None):
    """Wed and Sun 19:00 Baghdad: the top two of a big league after its latest round, side by side."""
    import team_compare
    local = now.astimezone(BAGHDAD)
    if local.weekday() not in (2, 6) or local.hour < 19:
        return None
    lid = ROTATION[(local.toordinal() // 7 + local.weekday()) % len(ROTATION)]
    rep = next((r for r in (rounds() if rounds else []) if str(r["league"]) == lid and len(r["facts"].get("table") or []) >= 2), None)
    if not rep:
        return None
    t1, t2 = rep["facts"]["table"][:2]
    league = WRAP[lid].title()
    logo = "https://media.api-sports.io/football/teams/%s.png"
    a = {"name": t1["name"], "photo": logo % t1["id"], "team_logo": None,
         "rows": [("Position", t1["rank"], t2["rank"]), ("Points", t1["pts"], t2["pts"]), ("Goal difference", t1["gd"], t2["gd"]),
                  ("Played", t1["p"], t2["p"])]}
    b = {"name": t2["name"], "photo": logo % t2["id"], "team_logo": None}
    gap = t1["pts"] - t2["pts"]
    lines = [f"🆚 <b>TITLE RACE</b> · {escape(league)}", f"<b>{escape(t1['name'])} vs {escape(t2['name'])}</b>", "",
             f"🥇 {escape(t1['name'])} — <b>{t1['pts']} pts</b> (GD {t1['gd']:+d})",
             f"🥈 {escape(t2['name'])} — <b>{t2['pts']} pts</b> (GD {t2['gd']:+d})",
             f"Gap: <b>{gap} {'point' if gap == 1 else 'points'}</b> after {t1['p']} games", "",
             "Form, goals, xG, home and away, line-ups and head-to-head in the full club comparison 👇"]
    return {"key": f"tcmp:{local.strftime('%Y-%m-%d')}", "kind": "compare", "text": "\n".join(lines),
            "card": lambda cache: __import__("sharecards").compare_card(a, b, f"{league} · title race", cache, title="CLUB COMPARISON"),
            "button": ("🆚 Full club comparison", url(origin, team_compare.team_path("en", {"id": t1["id"], "name": t1["name"]},
                                                                                   {"id": t2["id"], "name": t2["name"]})))}


def wonderkids_top(now, origin, kids=None):
    """Tuesday 21:00 Baghdad: the five highest-rated young talents (16–23) by the YALLA90 Talent Index."""
    import wonderkids
    local = now.astimezone(BAGHDAD)
    if local.weekday() != 1 or local.hour < 21:
        return None
    rows = [r for r in (kids() if kids else []) if r.get("official")][:5]
    if len(rows) < 5:
        return None
    card_rows = [{"name": r["name"], "photo": PHOTO % r["id"], "team": f"{r['team_name']} · {r['age']}",
                  "team_logo": f"https://media.api-sports.io/football/teams/{r['team']}.png" if r.get("team") else None,
                  "value": f"{r['idx']:.1f}", "unit": "Talent Index"} for r in rows]
    lines = ["⭐ <b>TOP 5 WONDERKIDS</b> · this week", ""]
    lines += [f"{i + 1}. <b>{escape(r['name'])}</b> ({r['age']}) · {escape(r['team_name'])} — {r['idx']:.1f}" for i, r in enumerate(rows)]
    lines += ["", "Rated from real minutes, goals, assists and match ratings against players of the same age. Follow a talent to get alerts 👇"]
    return {"key": f"wk5:{local.strftime('%G-W%V')}", "kind": "wonderkids", "text": "\n".join(lines),
            "card": lambda cache: __import__("sharecards").leaders_card("TOP 5 WONDERKIDS", "YALLA90 Talent Index · ages 16–23", card_rows, cache),
            "button": ("⭐ All young talents", url(origin, wonderkids.path("en")))}



def premium_preview(data, now, origin, full=None):
    """Friday 18:00 Baghdad: the complete Premium prediction of the weekend's biggest match, free for everyone —
    win chances, expected goals, likely scores, goals markets, form and our pick. The real numbers, before kick-off."""
    import auto_analysis, tiers
    local = now.astimezone(BAGHDAD)
    if local.weekday() != 4 or local.hour < 18:
        return None
    full = full if full is not None else auto_analysis.premium_loader(os.path.join(os.path.dirname(os.path.abspath(__file__)), "private", "premium.json"))()
    free = auto_analysis.free_ids(data)
    lo, hi = _iso(now + timedelta(hours=6)), _iso(now + timedelta(days=3))
    best = None
    for m in data.get("matches", []):
        ident = str(m["id"])
        p = full.get(ident)
        if not p or ident in free or not (lo <= m["kickoff"] <= hi) or p.get("pH") is None:
            continue
        rank = (0 if _prio(m) else 1, tiers.match(data, m, p.get("det")), m["kickoff"])
        if best is None or rank < best[0]:
            best = (rank, m, p)
    if not best:
        return None
    _, m, p = best
    h, a = _names(data, m)
    league = _league(data, m)
    tip = p.get("tip") or {}
    lines = [f"🎁 <b>FREE PREMIUM PREVIEW</b> · {escape(league)}", f"<b>{escape(h)} vs {escape(a)}</b> · {_time(m['kickoff'])} · {datetime.fromisoformat(m['kickoff'].replace('Z', '+00:00')).strftime('%A')}", "",
             "This week's full Premium prediction, free for everyone:", "",
             f"📊 Win chances: {escape(h)} <b>{pct(p['pH'])}</b> · Draw <b>{pct(p['pD'])}</b> · {escape(a)} <b>{pct(p['pA'])}</b>"]
    if p.get("xh") is not None:
        lines.append(f"⚽ Expected goals: <b>{p['xh']:.1f} – {p['xa']:.1f}</b>")
    if p.get("top"):
        lines.append("🔢 Most likely scores: " + " · ".join(f"<b>{s}</b> {pct(v)}" for s, v in p["top"][:3]))
    if p.get("o25") is not None:
        lines.append(f"📈 Over 2.5 goals <b>{pct(p['o25'])}</b> · Both teams score <b>{pct(p.get('btts'))}</b>")
    form = (p.get("det") or {}).get("form") or []
    if len(form) == 2 and all(form):
        lines.append(f"📋 Form: {escape(h)} <b>{escape(form[0])}</b> · {escape(a)} <b>{escape(form[1])}</b>")
    if tip.get("k"):
        lines.append(f"🎯 Our pick: <b>{escape(tip_text(tip['k'], h, a) or tip['k'])}</b>" + (f" ({pct(tip.get('p'))})" if tip.get("p") else ""))
    lines += ["", "Premium members get this for <b>every match, every day</b>. Football predictions are never certain — "
              "our full public record shows how often we are right 👇"]
    card = {"pH": p["pH"], "pD": p["pD"], "pA": p["pA"], "xh": p.get("xh"), "xa": p.get("xa"), "top": (p.get("top") or [])[:3],
            "o25": p.get("o25"), "btts": p.get("btts"), "tip": tip_text(tip.get("k"), h, a) if tip.get("k") else None, "tp": tip.get("p")}
    return {"key": f"preview:{local.strftime('%G-W%V')}", "kind": "preview", "text": "\n".join(lines),
            "card": lambda cache, m=m, card=card, lg=league: __import__("sharecards").premium_preview_card(data, m, card, lg, cache),
            "button": ("⭐ Every match like this: Premium", url(origin, "/", "preview") + "#premium")}


FREE = False      # set by server.py from the admin's "free site" switch


def due(data, now, origin, report=None, record=None, reports=None, top=None, stories=None, fantasy=None, premium=None, rounds=None, kids=None):
    local = now.astimezone(BAGHDAD)
    posts = []
    try:
        posts.append(app_intro_v2(origin))      # once; first in line so the daily cap never holds it back
    except Exception as e:
        print(f"telegram channel: app_intro_v2: {e}", file=sys.stderr)
    try:      # big five + UCL days come first: one MATCHDAY post per league
        posts += matchday_previews(data, now, origin)
    except Exception as e:
        print(f"telegram channel: matchday: {e}", file=sys.stderr)
    if local.hour >= 10:
        posts.append(morning_digest(data, now, origin))
    posts += free_analyses(data, now, origin)
    posts += premium_teasers(data, now, origin)
    posts += lineups(data, now, origin, record)
    posts += kickoffs(data, now, origin, record)
    posts += live_alerts(data, now, origin, record)
    posts += transfer_posts(now, origin, stories)
    for extra in (daily_quiz, history_post):
        try:
            posts.append(extra(now, origin))
        except Exception as e:
            print(f"telegram channel: {extra.__name__}: {e}", file=sys.stderr)
    for extra in (comparison_post, stats_post):
        try:
            posts.append(extra(data, now, origin))
        except Exception as e:
            print(f"telegram channel: {extra.__name__}: {e}", file=sys.stderr)
    posts += final_results(data, now, origin, report)
    for extra in ((() if FREE else (lambda: premium_proof(data, now, origin), lambda: premium_preview(data, now, origin)))
                  + (lambda: team_faceoff(now, origin, rounds), lambda: wonderkids_top(now, origin, kids))):
        try:
            posts.append(extra())
        except Exception as e:
            print(f"telegram channel: weekly extra: {e}", file=sys.stderr)
    try:
        posts += round_wraps(now, origin, rounds)
    except Exception as e:
        print(f"telegram channel: round wraps: {e}", file=sys.stderr)
    try:
        posts += matchday_results(data, now, origin)
    except Exception as e:
        print(f"telegram channel: matchday results: {e}", file=sys.stderr)
    posts += news_reports(data, now, origin, reports)
    if local.hour == 23 and local.minute >= 30:
        posts.append(results_digest(data, now, origin))
    posts.append(weekly(now, origin))
    if FREE:
        try:
            posts.append(free_home(now, origin))
        except Exception as e:
            print(f"telegram channel: free_home: {e}", file=sys.stderr)
    facts = None
    try:
        facts = fantasy() if fantasy else None
        posts.append(fantasy_daily(now, origin, facts))
    except Exception as e:
        print(f"telegram channel: fantasy_daily: {e}", file=sys.stderr)
    try:
        posts.append(fantasy_prices(now, origin, facts))
    except Exception as e:
        print(f"telegram channel: fantasy_prices: {e}", file=sys.stderr)
    try:
        if not FREE:                     # free site: no Premium ads in the channel
            posts.append(premium_daily(now, origin, data, premium() if premium else None))
    except Exception as e:
        print(f"telegram channel: premium_daily: {e}", file=sys.stderr)
    try:
        posts.append(app_intro(origin))
    except Exception as e:
        print(f"telegram channel: app_intro: {e}", file=sys.stderr)
    posts.append(weekly_fans(now, origin, top))
    posts.append(weekly_record(data, now, origin))
    return [with_link(p) for p in posts if p]


def only_big(data):
    """The channel's data: matches and results of the big five leagues and the three UEFA club competitions only."""
    out = dict(data or {})
    for k in ("matches", "past", "live"):
        if isinstance(out.get(k), list):
            out[k] = [m for m in out[k] if not isinstance(m, dict) or "league" not in m or str(m.get("league")) in BIG]
    return out


FREE_HOME = (
    "🆓 <b>YALLA90 is 100% free</b>\n\nEvery prediction, every analysis, live scores, statistics, Fantasy and quizzes — "
    "no subscription, no payment, no account needed.\n\n📲 <b>Add it to your home screen</b> and open it like an app:\n"
    "• <b>iPhone:</b> open yalla90.app in Safari → Share ⬆️ → <b>Add to Home Screen</b>\n"
    "• <b>Android:</b> open yalla90.app in Chrome → menu ⋮ → <b>Add to Home screen</b> / <b>Install app</b>",
    "📲 <b>Your football app, one tap away</b>\n\nYALLA90 is completely free. Save it on your phone in 10 seconds:\n"
    "• <b>iPhone (Safari):</b> Share ⬆️ → <b>Add to Home Screen</b>\n• <b>Android (Chrome):</b> ⋮ → <b>Install app</b>\n\n"
    "Predictions for the big leagues and the Champions League, live scores and analysis — always free.",
    "⚽ <b>Big match today?</b> Everything is free on YALLA90: predictions, likely scores, line-ups, live stats and analysis.\n\n"
    "💡 Tip: add yalla90.app to your home screen (iPhone: Share → Add to Home Screen · Android: ⋮ → Install app) — "
    "it opens instantly, like an app. No download, no account.",
    "🔓 <b>No paywall. No subscription.</b>\n\nYALLA90 is free for everyone — the whole site and the Mini App here in Telegram.\n\n"
    "📲 Keep it on your phone: <b>iPhone</b> Safari → Share → <b>Add to Home Screen</b> · <b>Android</b> Chrome → ⋮ → <b>Install app</b>.",
)


def free_home(now, origin):
    """Once a day (12:00 Baghdad): the site is free, and how to add it to the home screen. Four wordings in rotation."""
    local = now.astimezone(BAGHDAD)
    if local.hour < 12:
        return None
    text = FREE_HOME[local.toordinal() % len(FREE_HOME)] + f'\n\n🔗 <a href="{escape(url(origin, "/", "free"), quote=True)}">yalla90.app</a>'
    return {"key": f"free-site:{local:%Y-%m-%d}", "kind": "free_site", "text": text,
            "preview": f"{origin}/og-image.png?v=2", "button": ("🌐 Open yalla90.app — free", url(origin, "/", "free"))}


def tick(c, data, now, origin, cache=None):
    """Send what is due and not sent yet (at most MAX_PER_DAY a day). Returns the number sent."""
    if not enabled() or not data or stopped(c):
        return 0
    data = only_big(data)
    c.execute(SCHEMA)
    day = now.strftime("%Y-%m-%d")
    sent_today = c.execute("SELECT COUNT(*) FROM tg_posts WHERE substr(sent,1,10)=?", (day,)).fetchone()[0]
    n = 0
    def report(fixture):
        try:
            import news
            return news.report(c, fixture)
        except Exception:
            return None

    def record(fixture):
        try:
            import intel
            return intel.record(fixture)
        except Exception:
            return None

    def reports():
        try:
            import news
            return [r for r in news.reports(c, limit=60) if str(r.get("league") or "") in BIG][:40]
        except Exception:
            return []

    def top():
        try:
            import championships, community
            return community.rankings(c, championships.window_start(now, "week"), {"id": None, "created": None}, "week")[:10]
        except Exception:
            return []

    def stories():
        try:
            import transfers
            return transfers.stories(c, limit=30, status="official")
        except Exception:
            return []

    def fantasy():
        try:
            import fantasy as fy
            return fy.promo_facts(c, now)
        except Exception:
            return None

    def premium():
        try:
            import premium_ads
            return premium_ads.facts(c, data, now)
        except Exception:
            return None

    big = bool(big_day(data, now))          # big five / UCL day: more room for live coverage, less for side stories
    caps, limit = (BIG_DAY_CAP, BIG_DAY_MAX) if big else (KIND_CAP, MAX_PER_DAY)
    def rounds():
        try:
            import round_reports
            return round_reports.recent(c, 20)
        except Exception:
            return []

    def kids():
        try:
            import wonderkids
            return wonderkids.data(c)
        except Exception:
            return []

    for post in due(data, now, origin, report, record, reports, top, stories, fantasy, premium, rounds, kids):
        if sent_today + n >= limit:
            break
        if c.execute("SELECT 1 FROM tg_posts WHERE key=?", (post["key"],)).fetchone():
            continue
        if post.get("kind") not in SILENT_KINDS and c.execute(
                "SELECT COUNT(*) FROM tg_posts WHERE sent>=? AND COALESCE(kind,'') NOT IN ('goal','halftime','kickoff','lineups')",
                ((now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),)).fetchone()[0] >= HOURLY_EXTRA:
            continue                              # spread the rest over the day: no bursts
        local_h = now.astimezone(BAGHDAD).hour
        post["silent"] = post.get("kind") in SILENT_KINDS or local_h < 9    # no buzzing for live updates or at night
        cap = caps.get(post.get("kind"))
        if cap and c.execute("SELECT COUNT(*) FROM tg_posts WHERE kind=? AND substr(sent,1,10)=?", (post["kind"], day)).fetchone()[0] >= cap:
            continue
        if post.get("skip_if") and c.execute("SELECT 1 FROM tg_posts WHERE key=?", (post["skip_if"],)).fetchone():
            continue
        if post.get("card") and cache:
            try:
                post["photo_file"] = str(post["card"](cache))
            except Exception as e:
                print(f"telegram channel: card for {post['key']} failed: {e}", file=sys.stderr)
        try:
            res = send(post)
        except Exception as e:
            print(f"telegram channel: {post['key']} not sent: {e}", file=sys.stderr)
            continue
        c.execute("INSERT OR IGNORE INTO tg_posts(key,sent,kind,message_id) VALUES(?,?,?,?)",
                  (post["key"], now.strftime("%Y-%m-%dT%H:%M:%SZ"), post["kind"], (res or {}).get("message_id")))
        c.commit()
        n += 1
    return n


# ---------------------------------------------------------------- Telegram Intelligence (Corporate Centre)
STATS = "CREATE TABLE IF NOT EXISTS tg_stats(day TEXT PRIMARY KEY, members INTEGER NOT NULL, checked TEXT NOT NULL)"


def record_members(c, now):
    """Channel member count, read from Telegram at most once an hour and kept per day (the last reading of the day)."""
    if not enabled():
        return None
    c.execute(STATS)
    day = now.strftime("%Y-%m-%d")
    row = c.execute("SELECT checked FROM tg_stats WHERE day=?", (day,)).fetchone()
    if row and row[0] > _iso(now - timedelta(hours=1)):
        return None
    n = _call("getChatMemberCount", {"chat_id": os.environ.get("TELEGRAM_CHANNEL_ID", "")})
    c.execute("INSERT INTO tg_stats(day,members,checked) VALUES(?,?,?) ON CONFLICT(day) DO UPDATE SET members=excluded.members,"
              "checked=excluded.checked", (day, int(n), _iso(now)))
    c.commit()
    return n


def intelligence(c, now, days=7):
    """Real numbers only: members per day, posts per kind, site visits and new accounts that came from Telegram."""
    import metrics
    metrics.ensure(c)
    c.execute(STATS)
    c.execute(SCHEMA)
    since = (now - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    members = [{"day": d, "members": n} for d, n in c.execute("SELECT day,members FROM tg_stats WHERE day>=? ORDER BY day", (since,))]
    posts = dict(c.execute("SELECT kind,COUNT(*) FROM tg_posts WHERE substr(sent,1,10)>=? GROUP BY kind ORDER BY 2 DESC", (since,)).fetchall())
    count = lambda kind: dict(c.execute("SELECT key,SUM(n) FROM metric_counts WHERE kind=? AND day>=? GROUP BY key ORDER BY 2 DESC",
                                        (kind, since)).fetchall())
    visits = (count("source").get("telegram") or 0)
    clicks = count("tg_click")
    signups = count("signup_source").get("telegram") or 0
    out = {"enabled": enabled(), "channel": os.environ.get("TELEGRAM_CHANNEL_ID", ""), "members": members,
           "members_now": members[-1]["members"] if members else None,
           "growth": (members[-1]["members"] - members[0]["members"]) if len(members) > 1 else None,
           "posts_by_kind": posts, "posts": sum(posts.values()), "site_visits": visits, "clicks_by_kind": clicks,
           "signups": signups, "visits_per_post": round(visits / sum(posts.values()), 2) if posts and visits else None}
    best = [(k, round(clicks.get(k, 0) / n, 2)) for k, n in posts.items() if n]
    best.sort(key=lambda x: -x[1])
    out["best_kinds"] = [{"kind": k, "clicks_per_post": v} for k, v in best[:5] if v]
    out["signups_by_kind"] = count("tg_signup")
    out["premium_by_kind"] = count("tg_premium")
    out["app"] = count("tg_app")                  # Mini App: open, signin, signup, link, tab_*, match, pick, quiz, premium, out
    out["app_handoffs"] = count("tg_handoff")     # pages opened in the browser from the Mini App, by section
    try:
        out["app_accounts"] = c.execute("SELECT COUNT(*) FROM tg_accounts").fetchone()[0]
    except Exception:
        out["app_accounts"] = 0
    return out


def signals(tg):
    """Findings for the managers from the channel's real numbers."""
    out = []
    if not tg or not tg.get("enabled"):
        return out
    if tg.get("best_kinds"):
        b = tg["best_kinds"][0]
        out.append({"roles": ["CMO", "CDO"], "level": "normal",
                    "text": f"Telegram: '{b['kind']}' posts bring the most website visits per post ({b['clicks_per_post']}). Post more of them.",
                    "ku": f"تەلەگرام: پۆستی جۆری «{b['kind']}» زۆرترین سەردانی سایت بۆ هەر پۆستێک دەهێنێت ({b['clicks_per_post']}). زیاتر لەم جۆرە بڵاو بکەنەوە."})
    if tg.get("premium_by_kind"):
        k, n = next(iter(tg["premium_by_kind"].items()))
        out.append({"roles": ["CFO", "CMO"], "level": "normal",
                    "text": f"Telegram: '{k}' posts led to {n} Premium purchase(s) this week. Keep them in the plan.",
                    "ku": f"تەلەگرام: پۆستی جۆری «{k}» ئەم هەفتەیە {n} کڕینی Premium ی هێناوە. لە پلاندا بیهێڵنەوە و باشتری بکەن."})
    if tg.get("posts") and tg.get("site_visits") == 0:
        out.append({"roles": ["CMO", "CEO"], "level": "high",
                    "text": "Telegram: posts went out this week but no visitor reached the site from the channel yet.",
                    "ku": "تەلەگرام: ئەم هەفتەیە پۆست بڵاوکرایەوە بەڵام هێشتا هیچ سەردانکەرێک لە چەناڵەکەوە نەگەیشتووەتە سایتەکە."})
    if tg.get("growth") is not None and tg["growth"] < 0:
        out.append({"roles": ["CMO", "CEO"], "level": "high",
                    "text": f"Telegram: the channel lost {-tg['growth']} members in 7 days — check posting volume.",
                    "ku": f"تەلەگرام: چەناڵەکە لە ٧ ڕۆژدا {-tg['growth']} ئەندامی لەدەستدا — ژمارەی پۆستەکان بپشکنن."})
    return out
