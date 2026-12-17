"""Higher or Lower: guess whether the next player has more or fewer goals / assists / appearances this season.

Only real API-Football season records are used (compare.data()). The hidden value never leaves the server
before the guess, so the best-streak ranking can't be faked from the browser.
"""
import hashlib
import json
import random
import secrets

SCHEMA = """
CREATE TABLE IF NOT EXISTS hl_sessions (
 id TEXT PRIMARY KEY, user_id INT NOT NULL, account_created TEXT NOT NULL, stat TEXT NOT NULL,
 chain TEXT NOT NULL, idx INT NOT NULL DEFAULT 0, streak INT NOT NULL DEFAULT 0, done INT NOT NULL DEFAULT 0, created TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS hl_sessions_user ON hl_sessions(user_id, account_created, created);
CREATE TABLE IF NOT EXISTS hl_scores (
 user_id INT NOT NULL, account_created TEXT NOT NULL, streak INT NOT NULL, day TEXT NOT NULL, created TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS hl_scores_day ON hl_scores(day);
"""

STATS = {"g": ("goals", 1), "a": ("assists", 1), "apps": ("apps", 5)}   # key -> (label key, minimum value to be in the pool)
POOL_SIZE, CHAIN, STARTS_PER_DAY = 250, 60, 60


class HLError(Exception):
    def __init__(self, status, key):
        super().__init__(key)
        self.status, self.key = status, key


def ensure(c):
    c.executescript(SCHEMA)


def pool(profiles, stat):
    """The best-known players for a stat: real season totals, enough minutes, most first."""
    _, low = STATS[stat]
    rows = []
    for p in profiles.values():
        s = p.get("season") or {}
        v = s.get(stat)
        if v is None or (s.get("min") or 0) < 450 or v < low or not p.get("name"):
            continue
        rows.append({"id": str(p["id"]), "name": p["name"], "photo": p.get("photo"), "team": s.get("team_name") or "",
                     "league": s.get("league") or "", "v": int(v)})
    rows.sort(key=lambda r: -r["v"])
    return rows[:POOL_SIZE]


def _card(r, show):
    out = {"id": r["id"], "name": r["name"], "photo": r["photo"], "team": r["team"], "league": r["league"]}
    if show:
        out["v"] = r["v"]
    return out


def _lookup(profiles, stat):
    return {r["id"]: r for r in pool(profiles, stat)}


def start(c, user, profiles, now, rng=None):
    ensure(c)
    rng = rng or random.SystemRandom()
    day = now.date().isoformat()
    n = c.execute("SELECT COUNT(*) FROM hl_sessions WHERE user_id=? AND account_created=? AND substr(created,1,10)=?",
                  (user["id"], user["created"], day)).fetchone()[0]
    if n >= STARTS_PER_DAY:
        raise HLError(429, "limit")
    stats = [s for s in STATS if len(pool(profiles, s)) >= 20]
    if not stats:
        raise HLError(503, "no_data")
    stat = rng.choice(stats)
    rows = pool(profiles, stat)
    chain = [r["id"] for r in rng.sample(rows, min(CHAIN, len(rows)))]
    sid = secrets.token_urlsafe(12)
    c.execute("INSERT INTO hl_sessions(id,user_id,account_created,stat,chain,created) VALUES(?,?,?,?,?,?)",
              (sid, user["id"], user["created"], stat, json.dumps(chain), now.isoformat()))
    by = {r["id"]: r for r in rows}
    return {"id": sid, "stat": stat, "streak": 0, "a": _card(by[chain[0]], True), "b": _card(by[chain[1]], False)}


def guess(c, sid, user, pick, profiles, now):
    """pick is 'higher' or 'lower' (is B's value higher or lower than A's). A tie counts as right."""
    ensure(c)
    if pick not in ("higher", "lower"):
        raise HLError(400, "bad_pick")
    row = c.execute("SELECT stat,chain,idx,streak,done FROM hl_sessions WHERE id=? AND user_id=? AND account_created=?",
                    (str(sid), user["id"], user["created"])).fetchone()
    if not row:
        raise HLError(404, "not_found")
    stat, chain, idx, streak, done = row[0], json.loads(row[1]), row[2], row[3], row[4]
    if done:
        raise HLError(409, "over")
    by = _lookup(profiles, stat)
    a, b = by.get(chain[idx]), by.get(chain[idx + 1])
    if not a or not b:            # data refreshed under the game: end it fairly with the streak so far
        right = None
    else:
        right = b["v"] >= a["v"] if pick == "higher" else b["v"] <= a["v"]
    reveal = _card(b, True) if b else None
    if right:
        streak += 1
        idx += 1
        last = idx + 1 >= len(chain)
        c.execute("UPDATE hl_sessions SET idx=?,streak=?,done=? WHERE id=?", (idx, streak, int(last), sid))
        if last:
            _save(c, user, streak, now)
            return {"right": True, "revealed": reveal, "streak": streak, "over": True}
        nxt = by.get(chain[idx + 1])
        return {"right": True, "revealed": reveal, "streak": streak, "over": False,
                "a": _card(b, True), "b": _card(nxt, False) if nxt else None}
    c.execute("UPDATE hl_sessions SET done=1 WHERE id=?", (sid,))
    _save(c, user, streak, now)
    return {"right": False, "revealed": reveal, "streak": streak, "over": True, "best": best(c, user)}


def _save(c, user, streak, now):
    c.execute("INSERT INTO hl_scores(user_id,account_created,streak,day,created) VALUES(?,?,?,?,?)",
              (user["id"], user["created"], streak, now.date().isoformat(), now.isoformat()))


def best(c, user):
    ensure(c)
    return c.execute("SELECT COALESCE(MAX(streak),0) FROM hl_scores WHERE user_id=? AND account_created=?",
                     (user["id"], user["created"])).fetchone()[0]


def top(c, since=None, limit=20, user=None):
    """Best streak per player (since a day, or all time). Names only for public profiles."""
    ensure(c)
    where, args = ("WHERE s.day>=?", [since]) if since else ("", [])
    try:
        rows = c.execute(f"""SELECT s.user_id,s.account_created,MAX(s.streak) b,p.username,p.public FROM hl_scores s
                             LEFT JOIN fan_profile_identity p ON p.user_id=s.user_id AND p.account_created=s.account_created
                             {where} GROUP BY s.user_id,s.account_created HAVING b>0 ORDER BY b DESC, MIN(s.created) LIMIT ?""",
                         (*args, limit)).fetchall()
    except Exception:
        rows = c.execute(f"""SELECT s.user_id,s.account_created,MAX(s.streak) b,NULL,0 FROM hl_scores s {where}
                             GROUP BY s.user_id,s.account_created HAVING b>0 ORDER BY b DESC, MIN(s.created) LIMIT ?""",
                         (*args, limit)).fetchall()
    out, last, place = [], None, 0
    for i, (uid, created, b, name, public) in enumerate(rows, 1):
        if b != last:
            place, last = i, b
        named = bool(public) and name
        out.append({"position": place, "streak": b, "name": name if named else None,
                    "tag": None if named else hashlib.sha256(f"{uid}:{created}".encode()).hexdigest()[:4].upper(),
                    "is_me": bool(user) and (uid, created) == (user["id"], user["created"])})
    return out
