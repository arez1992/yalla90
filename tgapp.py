"""YALLA90 Telegram Mini App (phase 1): sign-in with Telegram, today's matches, fan predictions, quiz, ranking, profile.

The Mini App is a page of yalla90.app (/tg) opened inside Telegram. It uses the site's own APIs and database:
- sign-in: Telegram's signed launch data (initData) is checked with the bot token (HMAC), then mapped to a YALLA90
  account (tg_accounts). A new account still needs the policy consent and the country, exactly like the site.
- deep pages (full analysis, Premium, news ...) open in the phone's browser through a one-time, 3-minute hand-off code,
  so the visitor arrives signed in. No ads and no payments inside the Mini App.
"""
import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl

SCHEMA = """
CREATE TABLE IF NOT EXISTS tg_accounts(tg_id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL UNIQUE, linked TEXT NOT NULL, lang TEXT);
CREATE TABLE IF NOT EXISTS tg_handoff(code TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires INTEGER NOT NULL, used INTEGER NOT NULL DEFAULT 0);
"""
MAX_AGE = 24 * 3600
HANDOFF_SECONDS = 180


def token():
    return os.environ.get("TELEGRAM_CHANNEL_BOT_TOKEN", "")


def ensure(c):
    c.executescript(SCHEMA)


def check_init_data(raw, bot_token, now=None, max_age=MAX_AGE):
    """The Telegram user of a Mini App launch, or None when the data is not signed by our bot (or too old)."""
    if not raw or not bot_token or len(raw) > 4096:
        return None
    fields = dict(parse_qsl(raw, keep_blank_values=True))
    got = fields.pop("hash", None)
    if not got:
        return None
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(hmac.new(secret, check.encode(), hashlib.sha256).hexdigest(), got):
        return None
    try:
        auth = int(fields.get("auth_date", "0"))
        user = json.loads(fields.get("user") or "{}")
    except ValueError:
        return None
    if (now or time.time()) - auth > max_age or not isinstance(user.get("id"), int):
        return None
    return user


def linked_user(c, tg_id):
    ensure(c)
    row = c.execute("SELECT user_id FROM tg_accounts WHERE tg_id=?", (tg_id,)).fetchone()
    return row[0] if row else None


def link(c, tg_id, user_id, lang, now):
    """Point this Telegram user at a YALLA90 account (one Telegram user <-> one account)."""
    ensure(c)
    other = c.execute("SELECT tg_id FROM tg_accounts WHERE user_id=?", (user_id,)).fetchone()
    if other and other[0] != tg_id:
        return False
    c.execute("INSERT INTO tg_accounts(tg_id,user_id,linked,lang) VALUES(?,?,?,?) ON CONFLICT(tg_id) DO UPDATE SET "
              "user_id=excluded.user_id,linked=excluded.linked,lang=excluded.lang", (tg_id, user_id, now, lang))
    return True


def new_handoff(c, user_id):
    ensure(c)
    now = int(time.time())
    c.execute("DELETE FROM tg_handoff WHERE expires<?", (now - 3600,))
    code = secrets.token_urlsafe(24)
    c.execute("INSERT INTO tg_handoff(code,user_id,expires) VALUES(?,?,?)", (code, user_id, now + HANDOFF_SECONDS))
    return code


def use_handoff(c, code):
    """The account of an unused, unexpired hand-off code (the code is spent)."""
    ensure(c)
    if not code or len(code) > 64:
        return None
    row = c.execute("SELECT user_id FROM tg_handoff WHERE code=? AND used=0 AND expires>=?", (code, int(time.time()))).fetchone()
    if not row:
        return None
    if not c.execute("UPDATE tg_handoff SET used=1 WHERE code=? AND used=0", (code,)).rowcount:
        return None
    return row[0]


def safe_target(path):
    """Only our own pages (no scheme, no host, no protocol-relative paths)."""
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//") or "\\" in path or len(path) > 300:
        return "/"
    return path


def today(data, live, picked, free, now, lang="en"):
    """Matches for the app: live now, then the next 30 hours (big matches first within each day)."""
    import auto_analysis
    import seo
    import tiers
    out = []
    lo, hi = now - timedelta(hours=3), now + timedelta(hours=30)
    leagues = data.get("leagues") or {}
    teams = data.get("teams") or {}
    for mid, m in seo.fixtures(data).items():
        try:
            ko = datetime.fromisoformat(m["kickoff"].replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue
        if not lo <= ko <= hi:
            continue
        ev = live.get(str(mid)) or {}
        st = ev.get("st")
        if ko < now - timedelta(minutes=110) and st in (None, "NS", "FT", "AET", "PEN"):
            continue
        logo = lambda k: ((teams.get(str(k)) or [None] * 5) + [None] * 5)[4]
        try:
            big = tiers.match(data, m) == 1
        except Exception:
            big = False
        pick = None
        if str(mid) in free and m.get("pH") is not None:            # the free analysis' public numbers, as on the site
            home, away = auto_analysis.team(data, m["hk"])[0], auto_analysis.team(data, m["ak"])[0]
            k = (m.get("tip") or {}).get("k")
            try:
                label = auto_analysis.tip_label(lang, k, home, away) if k else None
            except Exception:
                label = None
            pick = {"pH": m.get("pH"), "pD": m.get("pD"), "pA": m.get("pA"), "tip": label,
                    "p": (m.get("tip") or {}).get("p")}
        out.append({"id": str(mid), "league": (leagues.get(str(m.get("league"))) or {}).get("name") or "", "pick": pick,
                    "home": auto_analysis.team(data, m["hk"])[0], "away": auto_analysis.team(data, m["ak"])[0],
                    "hl": logo(m["hk"]), "al": logo(m["ak"]), "kickoff": m["kickoff"], "big": big,
                    "st": st, "el": ev.get("el"), "hg": ev.get("hg"), "ag": ev.get("ag"),
                    "analysis": str(mid) in picked, "free": str(mid) in free})
    live_now = lambda r: r["st"] not in (None, "NS", "TBD", "FT", "AET", "PEN")
    out.sort(key=lambda r: (not live_now(r), r["kickoff"][:10], not r["big"], r["kickoff"]))
    return out[:60]


def prefix(lang):
    return "" if lang == "en" else f"/lang/{lang}"


def explore(c, lang):
    """In-app previews of the site's sections; each opens the full page in the browser."""
    import news
    import transfers
    nl = lang if lang in news.T else "en"
    items = []
    for f in news.reports(c, 8):
        try:
            items.append({"title": news.headline(f, nl), "path": news.path(nl, f), "league": (f.get("league") or {}).get("name") or "",
                          "hl": (f.get("home") or {}).get("logo"), "al": (f.get("away") or {}).get("logo"), "kickoff": f.get("kickoff")})
        except Exception:
            continue
    moves = []
    for st in transfers.stories(c, 6, status="official"):
        head = transfers.text(st, lang).get("headline") or st.get("player") or ""
        moves.append({"title": head, "player": st.get("player"), "path": transfers.path(lang if lang in news.T else "en", st),
                      "from": st.get("from_name"), "to": st.get("to_name"), "fl": st.get("from_logo"), "tl": st.get("to_logo"),
                      "fee": st.get("fee")})
    pre = prefix(lang)
    pillars = [{"key": k, "path": pre + p, "img": f"/share/pillar/{k}.png?lang={lang}&f=post"}
               for k, p in (("awards", "/awards"), ("power", "/power-rankings"), ("wonderkids", "/wonderkids"))]
    return {"pillars": pillars, "news": items, "transfers": moves, "news_path": news.path(nl), "transfers_path": transfers.path(lang if lang in news.T else "en")}
