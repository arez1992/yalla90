"""Follow clubs from the Telegram Mini App: kick-off, goal, full-time and new-analysis messages from the YALLA90 bot.
The same events the website already sends as browser notifications (webpush), delivered in Telegram instead."""
import sys

MAX_TEAMS = 30
DAY_MAX = 40          # messages a person can get from followed clubs in one UTC day


def ensure(c):
    c.execute("CREATE TABLE IF NOT EXISTS tg_follows(user_id INTEGER NOT NULL, team TEXT NOT NULL, added TEXT, PRIMARY KEY(user_id, team))")
    c.execute("CREATE TABLE IF NOT EXISTS tg_follow_sent(key TEXT NOT NULL, tg_id INTEGER NOT NULL, sent TEXT, PRIMARY KEY(key, tg_id))")


def ids(c, uid):
    ensure(c)
    return [r[0] for r in c.execute("SELECT team FROM tg_follows WHERE user_id=? ORDER BY added", (uid,))]


def set_follow(c, uid, team, on, now):
    ensure(c)
    team = str(team)
    if on:
        if team not in ids(c, uid) and len(ids(c, uid)) >= MAX_TEAMS:
            raise ValueError("limit")
        c.execute("INSERT OR IGNORE INTO tg_follows(user_id, team, added) VALUES(?,?,?)", (uid, team, now))
    else:
        c.execute("DELETE FROM tg_follows WHERE user_id=? AND team=?", (uid, team))
    return ids(c, uid)


def _esc(s):
    from html import escape
    return escape(str(s or ""), quote=False)


ICON = {"kickoff": "⏱", "goal": "⚽", "final": "🏁", "analysis": "📊"}


def dispatch(c, items, origin, now, call):
    """items: [(key, team_ids, build(lang) -> webpush message dict)]. Each follower gets each event once."""
    ensure(c)
    if not items:
        return 0
    day = now[:10]
    sent = 0
    for key, team_ids, build in items:
        teams = [str(x) for x in team_ids]
        q = ",".join("?" * len(teams))
        rows = c.execute(f"""SELECT DISTINCT a.tg_id, a.lang FROM tg_follows f JOIN tg_accounts a ON a.user_id=f.user_id
                             WHERE f.team IN ({q})""", teams).fetchall()
        for tg_id, lang in rows:
            if c.execute("SELECT 1 FROM tg_follow_sent WHERE key=? AND tg_id=?", (key, tg_id)).fetchone():
                continue
            if c.execute("SELECT COUNT(*) FROM tg_follow_sent WHERE tg_id=? AND substr(sent,1,10)=?", (tg_id, day)).fetchone()[0] >= DAY_MAX:
                continue
            c.execute("INSERT INTO tg_follow_sent(key, tg_id, sent) VALUES(?,?,?)", (key, tg_id, now))
            m = build(lang or "en")
            kind = key.split("|")[1] if "|" in key else ""
            text = f"{ICON.get(kind, '⭐')} <b>{_esc(m['title'])}</b>\n{_esc(m['body'])}"
            try:
                call("sendMessage", {"chat_id": tg_id, "text": text, "parse_mode": "HTML",
                                     "reply_markup": {"inline_keyboard": [[{"text": "📱 YALLA90", "web_app": {"url": origin + "/tg"}}]]}})
                sent += 1
            except Exception as e:
                if "403" in str(e) or "blocked" in str(e).lower() or "deactivated" in str(e).lower():
                    c.execute("DELETE FROM tg_follows WHERE user_id IN (SELECT user_id FROM tg_accounts WHERE tg_id=?)", (tg_id,))
    from datetime import datetime, timedelta
    try:
        c.execute("DELETE FROM tg_follow_sent WHERE sent < ?", ((datetime.fromisoformat(now) - timedelta(days=10)).isoformat(),))
    except ValueError:
        pass
    c.commit()
    if sent:
        print(f"tg follows: {sent} messages", file=sys.stderr)
    return sent
