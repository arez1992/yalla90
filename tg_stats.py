"""Telegram numbers for the admin dashboard and the managers — real counts only.

* Channel subscribers: the Bot API's getChatMemberCount, saved once a day (so growth can be shown).
* Mini App: every launch signs in (/api/tg/auth); the first launch of a Telegram user on a day is counted once:
  daily unique users, where the launch came from (the start parameter: channel post, Fantasy, league invite,
  or the bot's own button) and the country of the connection (IP lookup; unknown stays unknown).
* Only totals leave this module. The per-day user list exists to count unique users and is kept 90 days.
"""
import datetime as dt
from urllib.parse import parse_qs

SCHEMA = """
CREATE TABLE IF NOT EXISTS tg_opens(day TEXT NOT NULL, tg_id INTEGER NOT NULL, PRIMARY KEY(day, tg_id));
CREATE TABLE IF NOT EXISTS tg_open_stats(day TEXT NOT NULL, kind TEXT NOT NULL, key TEXT NOT NULL, n INTEGER NOT NULL,
 PRIMARY KEY(day, kind, key));
CREATE TABLE IF NOT EXISTS tg_channel(day TEXT PRIMARY KEY, members INTEGER NOT NULL);
"""
KEEP_DAYS = 90


def ensure(c):
    c.executescript(SCHEMA)


def source_of(init_data):
    """Where a launch came from, from the Mini App start parameter (never personal)."""
    sp = ((parse_qs(init_data or "").get("start_param") or [""])[0] or "").lower()
    if not sp:
        return "bot"
    if sp == "fy" or sp == "fantasy":
        return "fantasy"
    if sp.startswith("lg_"):
        return "league_invite"
    return "channel"


def _bump(c, day, kind, key):
    c.execute("""INSERT INTO tg_open_stats VALUES(?,?,?,1)
                 ON CONFLICT(day,kind,key) DO UPDATE SET n=n+1""", (day, kind, str(key)[:20]))


def record_open(c, tg_id, country, init_data, now):
    """Count a Mini App launch: once per Telegram user per day for unique users, source and country."""
    ensure(c)
    day = now.date().isoformat()
    first = c.execute("INSERT OR IGNORE INTO tg_opens VALUES(?,?)", (day, int(tg_id))).rowcount
    _bump(c, day, "launch", "all")
    if first:
        _bump(c, day, "source", source_of(init_data))
        _bump(c, day, "country", (country or "??").upper()[:2])
    c.execute("DELETE FROM tg_opens WHERE day<?", ((now - dt.timedelta(days=KEEP_DAYS)).date().isoformat(),))
    return bool(first)


def channel_snapshot(c, now, call, chat_id):
    """Once a day: the channel's subscriber count from the Bot API."""
    ensure(c)
    day = now.date().isoformat()
    if not chat_id or c.execute("SELECT 1 FROM tg_channel WHERE day=?", (day,)).fetchone():
        return None
    n = call("getChatMemberCount", {"chat_id": chat_id})
    if isinstance(n, int):
        c.execute("INSERT OR REPLACE INTO tg_channel VALUES(?,?)", (day, n))
        return n
    return None


def _q(c, sql, args=()):
    try:
        r = c.execute(sql, args).fetchone()
        return r[0] if r and r[0] is not None else 0
    except Exception:
        return 0


def summary(c, now):
    ensure(c)
    today = now.date()
    d = lambda n: (today - dt.timedelta(days=n)).isoformat()
    ch = c.execute("SELECT day, members FROM tg_channel ORDER BY day DESC LIMIT 1").fetchone()
    at = lambda n: c.execute("SELECT members FROM tg_channel WHERE day<=? ORDER BY day DESC LIMIT 1", (d(n),)).fetchone()
    members = ch[1] if ch else None
    w, m = at(7), at(30)
    series_ch = [{"day": a, "n": b} for a, b in c.execute("SELECT day, members FROM tg_channel WHERE day>=? ORDER BY day", (d(30),))]
    posts7 = _q(c, "SELECT COUNT(*) FROM tg_posts WHERE sent>=?", (d(7),))
    by_kind = [(k or "—", n) for k, n in c.execute("SELECT kind, COUNT(*) FROM tg_posts WHERE sent>=? GROUP BY kind ORDER BY 2 DESC", (d(30),))] \
        if _q(c, "SELECT COUNT(*) FROM sqlite_master WHERE name='tg_posts'") else []
    uniq = lambda n: _q(c, "SELECT COUNT(DISTINCT tg_id) FROM tg_opens WHERE day>=?", (d(n - 1),))
    series_app = [{"day": a, "n": b} for a, b in c.execute("SELECT day, COUNT(*) FROM tg_opens WHERE day>=? GROUP BY day ORDER BY day", (d(29),))]
    group = lambda kind, n=30, limit=20: [(k, v) for k, v in c.execute(
        "SELECT key, SUM(n) FROM tg_open_stats WHERE kind=? AND day>=? GROUP BY key ORDER BY 2 DESC LIMIT ?", (kind, d(n - 1), limit))]
    accounts = _q(c, "SELECT COUNT(*) FROM tg_accounts")
    try:
        langs = [(k or "—", n) for k, n in c.execute("SELECT lang, COUNT(*) FROM tg_accounts GROUP BY lang ORDER BY 2 DESC LIMIT 12")]
        acc_countries = [(k, n) for k, n in c.execute("""SELECT u.account_country, COUNT(*) FROM tg_accounts a JOIN users u ON u.id=a.user_id
                                                         WHERE u.account_country IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 12""")]
        notify = _q(c, "SELECT COUNT(*) FROM tg_accounts WHERE notify=1")
        premium = _q(c, "SELECT COUNT(*) FROM tg_accounts a JOIN users u ON u.id=a.user_id WHERE u.premium_until>?", (now.isoformat(),))
    except Exception:
        langs, acc_countries, notify, premium = [], [], 0, 0
    metric = lambda kind, key, n: _q(c, "SELECT COALESCE(SUM(n),0) FROM metric_counts WHERE kind=? AND key=? AND day>=?", (kind, key, d(n - 1)))
    # weekly report: every kind of channel post with the visits, accounts and Premium purchases it brought (7 days)
    def per(kind):
        return dict(c.execute("SELECT key, SUM(n) FROM metric_counts WHERE kind=? AND day>=? GROUP BY key", (kind, d(6))).fetchall())
    posts_k = dict(c.execute("SELECT kind, COUNT(*) FROM tg_posts WHERE sent>=? GROUP BY kind", (d(7),)).fetchall()) \
        if _q(c, "SELECT COUNT(*) FROM sqlite_master WHERE name='tg_posts'") else {}
    clicks, signups, prem = per("tg_click"), per("tg_signup"), per("tg_premium")
    kinds = sorted(set(posts_k) | set(clicks) | set(signups) | set(prem),
                   key=lambda k: (-(prem.get(k) or 0), -(signups.get(k) or 0), -(clicks.get(k) or 0)))
    report = [{"kind": k, "posts": posts_k.get(k, 0), "visits": clicks.get(k, 0), "signups": signups.get(k, 0),
               "premium": prem.get(k, 0), "per_post": round(clicks.get(k, 0) / posts_k[k], 2) if posts_k.get(k) else None}
              for k in kinds]
    hours = sorted(per("tg_click_hour").items())
    try:
        import telegram_channel
        gaps = [{"kind": k, "label": label, "posts": posts_k.get(k, 0), "need": need}
                for k, (label, need) in telegram_channel.CONTENT_PLAN.items() if posts_k.get(k, 0) < need]
    except Exception:
        gaps = []
    return {
        "report": {"rows": report, "hours": hours, "gaps": gaps,
                   "best": max(report, key=lambda r: (r["premium"], r["signups"], r["per_post"] or 0))["kind"] if report else None},
        "channel": {"members": members, "at": ch[0] if ch else None, "week": (members - w[0]) if (ch and w) else None,
                    "month": (members - m[0]) if (ch and m) else None, "series": series_ch, "posts7": posts7, "by_kind": by_kind},
        "app": {"dau": uniq(1), "wau": uniq(7), "mau": uniq(30), "launches7": sum(v for _, v in group("launch", 7)),
                "series": series_app, "accounts": accounts, "signups7": metric("tg_app", "signup", 7),
                "signups30": metric("tg_app", "signup", 30), "notify": notify, "premium": premium,
                "handoffs7": _q(c, "SELECT COALESCE(SUM(n),0) FROM metric_counts WHERE kind='tg_handoff' AND day>=?", (d(6),)),
                "site_visits7": metric("source", "telegram", 7), "site_visits30": metric("source", "telegram", 30)},
        "sources": group("source"), "countries": group("country", 30, 25), "account_countries": acc_countries, "langs": langs,
    }
