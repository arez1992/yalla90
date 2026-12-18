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
MAX_AGE = 12 * 3600          # a stolen launch string is useless after 12 h; Telegram gives a fresh one each launch
FUTURE_SKEW = 300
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
    t = now or time.time()
    if t - auth > max_age or auth - t > FUTURE_SKEW or not isinstance(user.get("id"), int):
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
                    "hl": logo(m["hk"]), "al": logo(m["ak"]), "hk": str(m["hk"]), "ak": str(m["ak"]), "kickoff": m["kickoff"], "big": big,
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


# ---------------------------------------------------------------- bot notifications (opt-in in the Mini App)
NOTIFY_SCHEMA = "CREATE TABLE IF NOT EXISTS tg_notified(key TEXT PRIMARY KEY, tg_id INTEGER NOT NULL, sent TEXT NOT NULL)"
DAILY_MAX = 4


def ensure_notify(c):
    ensure(c)
    cols = {r[1] for r in c.execute("PRAGMA table_info(tg_accounts)")}
    if "notify" not in cols:
        c.execute("ALTER TABLE tg_accounts ADD COLUMN notify INTEGER NOT NULL DEFAULT 0")
    c.execute(NOTIFY_SCHEMA)


def set_notify(c, user_id, on):
    ensure_notify(c)
    return c.execute("UPDATE tg_accounts SET notify=? WHERE user_id=?", (1 if on else 0, user_id)).rowcount


def notify_on(c, user_id):
    ensure_notify(c)
    row = c.execute("SELECT notify FROM tg_accounts WHERE user_id=?", (user_id,)).fetchone()
    return bool(row and row[0])


def _texts(lang):
    import tgapp_page
    return tgapp_page.T.get(lang) or tgapp_page.T["en"]


def due_notifications(c, data, now):
    """[(key, tg_id, text, button)] owed now: settled predictions (first result) and the evening streak reminder."""
    import auto_analysis
    import quiz
    ensure_notify(c)
    out = []
    since = (now - timedelta(hours=24)).isoformat()
    try:
        rows = c.execute("""SELECT a.tg_id, a.lang, p.fixture, p.points, k.home, k.away, k.kind, r.home, r.away
                            FROM fan_points p JOIN fan_results r ON r.fixture=p.fixture AND r.revision=p.revision
                            JOIN fan_picks k ON k.fixture=p.fixture AND k.user_id=p.user_id AND k.account_created=p.account_created
                            JOIN tg_accounts a ON a.user_id=p.user_id
                            JOIN users u ON u.id=p.user_id AND u.created=p.account_created
                            WHERE p.revision=1 AND a.notify=1 AND r.observed>=?""", (since,)).fetchall()
    except Exception:
        rows = []
    fixtures = {}
    for m in (data.get("matches") or []) + (data.get("past") or []):
        fixtures[str(m.get("id"))] = m
    for tg_id, lang, fixture, points, ph, pa, kind, rh, ra in rows:
        t = _texts(lang or "en")
        m = fixtures.get(str(fixture))
        h, a = (auto_analysis.team(data, m["hk"])[0], auto_analysis.team(data, m["ak"])[0]) if m else ("", "")
        if kind == "outcome":
            o = "1" if ph > pa else "2" if ph < pa else "X"
            pick = o + " · " + (t["to_win"].replace("{t}", h) if o == "1" else t["to_win"].replace("{t}", a) if o == "2" else t["draw2"])
        else:
            pick = f"{ph}–{pa}"
        icon = "✅" if points > 0 else "❌"
        text = (f"{icon} <b>{_esc(h)} {rh}–{ra} {_esc(a)}</b>\n{_esc(t['your_pick'])}: {_esc(pick)}\n"
                f"<b>+{points} {_esc(t['pts'])}</b>")
        out.append((f"res:{fixture}:{tg_id}", tg_id, text, "🏆 " + t["rank"]))
    try:   # YALLA90 Fantasy: one reminder in the last 24 hours before a deadline, when no transfer was made for that week
        import fantasy, fantasy_page
        fantasy.ensure(c)
        soon = (now + timedelta(hours=24)).isoformat()
        for tg_id, lang, uid, created, tid, tname, lg, gw, dl in c.execute(
                """SELECT a.tg_id, a.lang, u.id, u.created, t.id, t.name, t.league, g.gw, g.deadline
                   FROM tg_accounts a JOIN users u ON u.id=a.user_id JOIN fantasy_teams t ON t.user_id=u.id AND t.account_created=u.created
                   JOIN fantasy_gws g ON g.league=t.league AND g.locked=0 AND g.deadline>? AND g.deadline<=?
                   WHERE a.notify=1""", (now.isoformat(), soon)).fetchall():
            if tid not in fantasy._active_ids(c, uid, created, now):
                continue
            if c.execute("SELECT 1 FROM fantasy_transfers WHERE team_id=? AND gw=? LIMIT 1", (tid, gw)).fetchone():
                continue
            g = fantasy_page.strings(lang or "en")
            left = max(1, int((fantasy._parse(dl) - now).total_seconds() // 3600))
            out.append((f"fy:{tid}:{gw}", tg_id, f"⏱ <b>{_esc(g['deadline'])} · {_esc(fantasy.LEAGUE_NAMES[lg])}</b>\n🛡 {_esc(tname)} · {left}{_esc(g['h'])}",
                        "🛡 " + g["t_team"]))
    except Exception:
        pass
    local = now.astimezone(quiz.ZONE)
    if 20 <= local.hour < 22:
        day = local.strftime("%Y-%m-%d")
        for tg_id, lang, uid, created in c.execute("""SELECT a.tg_id,a.lang,u.id,u.created FROM tg_accounts a JOIN users u ON u.id=a.user_id
                                                      WHERE a.notify=1""").fetchall():
            account = (uid, created)
            try:
                if c.execute("SELECT 1 FROM quiz_results WHERE user_id=? AND account_created=? AND day=? AND mode='daily'", (*account, day)).fetchone():
                    continue
                n = quiz.streak(c, account, day)
            except Exception:
                continue
            if n < 1:
                continue
            t = _texts(lang or "en")
            out.append((f"streak:{day}:{tg_id}", tg_id, f"🔥 <b>{n} {_esc(t['streak'])}</b>\n{_esc(t['m_quiz'])} 🧠", "🧠 " + t["quiz"]))
    return out


def _esc(s):
    from html import escape
    return escape(str(s or ""), quote=False)


def notify_tick(c, data, now, origin, call):
    """Send what is owed (each once; at most DAILY_MAX a day per person). call(method, payload) is the Bot API."""
    ensure_notify(c)
    day = now.strftime("%Y-%m-%d")
    sent = 0
    for key, tg_id, text, label in due_notifications(c, data, now):
        if c.execute("SELECT 1 FROM tg_notified WHERE key=?", (key,)).fetchone():
            continue
        if c.execute("SELECT COUNT(*) FROM tg_notified WHERE tg_id=? AND substr(sent,1,10)=?", (tg_id, day)).fetchone()[0] >= DAILY_MAX:
            continue
        try:
            call("sendMessage", {"chat_id": tg_id, "text": text, "parse_mode": "HTML",
                                 "reply_markup": {"inline_keyboard": [[{"text": label, "web_app": {"url": origin + "/tg"}}]]}})
        except Exception as e:
            if "403" in str(e) or "blocked" in str(e).lower() or "deactivated" in str(e).lower():
                c.execute("UPDATE tg_accounts SET notify=0 WHERE tg_id=?", (tg_id,))
            c.execute("INSERT OR IGNORE INTO tg_notified(key,tg_id,sent) VALUES(?,?,?)", (key, tg_id, now.isoformat()))
            c.commit()
            continue
        c.execute("INSERT OR IGNORE INTO tg_notified(key,tg_id,sent) VALUES(?,?,?)", (key, tg_id, now.isoformat()))
        c.commit()
        sent += 1
    return sent


def results(data, now, lang="en", hours=36, limit=40):
    """Finished matches of the last hours with their real final scores (settled results only), big matches first."""
    import auto_analysis
    import tiers
    leagues = data.get("leagues") or {}
    teams = data.get("teams") or {}
    logo = lambda k: ((teams.get(str(k)) or [None] * 5) + [None] * 5)[4]
    lo = now - timedelta(hours=hours)
    out = []
    for m in data.get("past") or []:
        if m.get("hg") is None or m.get("ag") is None:
            continue
        try:
            ko = datetime.fromisoformat(m["kickoff"].replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue
        if not lo <= ko <= now:
            continue
        try:
            big = tiers.match(data, m) == 1
        except Exception:
            big = False
        out.append({"id": str(m.get("id")), "league": (leagues.get(str(m.get("league"))) or {}).get("name") or "",
                    "home": auto_analysis.team(data, m["hk"])[0], "away": auto_analysis.team(data, m["ak"])[0],
                    "hl": logo(m["hk"]), "al": logo(m["ak"]), "hg": m["hg"], "ag": m["ag"], "kickoff": m["kickoff"], "big": big})
    out.sort(key=lambda r: (not r["big"], r["kickoff"]), reverse=False)
    out.sort(key=lambda r: r["kickoff"], reverse=True)
    out.sort(key=lambda r: not r["big"])
    return out[:limit]
