"""Friends leagues: private fan-prediction leagues with an invite code.

Points come only from the official, settled fan_points (same scoring as the public ranking) for matches
that kicked off after the league was created. Nothing is invented: a member with no settled pick has 0 points
and "—" accuracy. Names follow the member's own privacy choice (public username, otherwise "Fan #TAG").
"""
import hashlib
import re
import secrets
import sqlite3
from fractions import Fraction

SCHEMA = """
CREATE TABLE IF NOT EXISTS fan_leagues (
 code TEXT PRIMARY KEY, name TEXT NOT NULL, owner_id INT NOT NULL, owner_created TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS fan_league_members (
 code TEXT NOT NULL, user_id INT NOT NULL, account_created TEXT NOT NULL, joined TEXT NOT NULL,
 PRIMARY KEY(code, user_id, account_created));
CREATE INDEX IF NOT EXISTS fan_league_members_user ON fan_league_members(user_id, account_created);
"""

FREE_OWNED, FREE_JOINED, MAX_OWNED, MAX_JOINED, MAX_MEMBERS = 1, 2, 5, 20, 50   # free: create 1, be in 2; more with Premium
CODE = re.compile(r"^[A-Z0-9]{8}$")
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # no 0/O/1/I: easy to read aloud
_NAME_BAD = re.compile(r"(https?:|www\.|t\.me|@|<|>|\.com|\.net)", re.I)


class LeagueError(Exception):
    def __init__(self, status, key):
        super().__init__(key)
        self.status, self.key = status, key


def ensure(c):
    c.executescript(SCHEMA)
    cols = {r[1] for r in c.execute("PRAGMA table_info(fan_leagues)")}
    if "public" not in cols:
        c.execute("ALTER TABLE fan_leagues ADD COLUMN public INT NOT NULL DEFAULT 0")


def clean_name(name):
    name = re.sub(r"\s+", " ", str(name or "")).strip()
    if not 3 <= len(name) <= 30 or _NAME_BAD.search(name) or not re.search(r"\w", name):
        raise LeagueError(400, "bad_name")
    return name


def valid_code(code):
    code = str(code or "").strip().upper()
    if not CODE.fullmatch(code):
        raise LeagueError(404, "not_found")
    return code


def _new_code(c):
    for _ in range(20):
        code = "".join(secrets.choice(_ALPHABET) for _ in range(8))
        if not c.execute("SELECT 1 FROM fan_leagues WHERE code=?", (code,)).fetchone():
            return code
    raise LeagueError(503, "busy")


def _key(user):
    return user["id"], user["created"]


def create(c, user, name, now, premium=False, public=False):
    ensure(c)
    name = clean_name(name)
    check_name(c, name)
    owned = c.execute("SELECT COUNT(*) FROM fan_leagues WHERE owner_id=? AND owner_created=?", _key(user)).fetchone()[0]
    if owned >= MAX_OWNED:
        raise LeagueError(409, "too_many_owned")
    if owned >= FREE_OWNED and not premium:
        raise LeagueError(402, "premium_required")
    if _joined_count(c, user) >= MAX_JOINED:
        raise LeagueError(409, "too_many_joined")
    if _joined_count(c, user) >= FREE_JOINED and not premium:
        raise LeagueError(402, "premium_join")
    code = _new_code(c)
    t = now.isoformat()
    c.execute("INSERT INTO fan_leagues(code,name,owner_id,owner_created,created,public) VALUES(?,?,?,?,?,?)",
              (code, name, *_key(user), t, int(bool(public))))
    c.execute("INSERT INTO fan_league_members(code,user_id,account_created,joined) VALUES(?,?,?,?)", (code, *_key(user), t))
    return code


def _joined_count(c, user):
    return c.execute("SELECT COUNT(*) FROM fan_league_members WHERE user_id=? AND account_created=?", _key(user)).fetchone()[0]


def _league(c, code):
    row = c.execute("SELECT code,name,owner_id,owner_created,created,public FROM fan_leagues WHERE code=?", (code,)).fetchone()
    if not row:
        raise LeagueError(404, "not_found")
    return row


def _members(c, code):
    return c.execute("SELECT COUNT(*) FROM fan_league_members WHERE code=?", (code,)).fetchone()[0]


def is_member(c, code, user):
    return bool(c.execute("SELECT 1 FROM fan_league_members WHERE code=? AND user_id=? AND account_created=?",
                          (code, *_key(user))).fetchone())


def preview(c, code, user=None):
    """What an invite shows before joining: the league's name and member count only."""
    ensure(c)
    code = valid_code(code)
    row = _league(c, code)
    return {"code": code, "name": row[1], "members": _members(c, code), "public": bool(row[5]),
            "member": bool(user) and is_member(c, code, user), "full": _members(c, code) >= MAX_MEMBERS}


def join(c, code, user, now, premium=False):
    ensure(c)
    code = valid_code(code)
    _league(c, code)
    if is_member(c, code, user):
        return code
    if _members(c, code) >= MAX_MEMBERS:
        raise LeagueError(409, "full")
    if _joined_count(c, user) >= MAX_JOINED:
        raise LeagueError(409, "too_many_joined")
    if _joined_count(c, user) >= FREE_JOINED and not premium:
        raise LeagueError(402, "premium_join")
    c.execute("INSERT INTO fan_league_members(code,user_id,account_created,joined) VALUES(?,?,?,?)", (code, *_key(user), now.isoformat()))
    return code


def leave(c, code, user):
    """A member leaves; when the owner leaves, the league is closed for everyone."""
    ensure(c)
    code = valid_code(code)
    row = _league(c, code)
    if (row[2], row[3]) == _key(user):
        c.execute("DELETE FROM fan_league_members WHERE code=?", (code,))
        c.execute("DELETE FROM fan_leagues WHERE code=?", (code,))
        return "deleted"
    c.execute("DELETE FROM fan_league_members WHERE code=? AND user_id=? AND account_created=?", (code, *_key(user)))
    return "left"


def mine(c, user):
    ensure(c)
    rows = c.execute("""SELECT l.code,l.name,l.owner_id,l.owner_created,(SELECT COUNT(*) FROM fan_league_members m2 WHERE m2.code=l.code)
                        FROM fan_leagues l JOIN fan_league_members m ON m.code=l.code
                        WHERE m.user_id=? AND m.account_created=? ORDER BY l.created DESC""", _key(user)).fetchall()
    out = []
    for code, name, oid, ocr, n in rows:
        table = standings(c, code, user)
        me = next((r for r in table if r["is_me"]), None)
        out.append({"code": code, "name": name, "members": n, "owner": (oid, ocr) == _key(user),
                    "position": me["position"] if me else None, "points": me["points"] if me else 0})
    return out


def _names(c, keys):
    names = {}
    try:
        for uid, created, name, public in c.execute(
                f"""SELECT user_id,account_created,username,public FROM fan_profile_identity
                    WHERE (user_id,account_created) IN (VALUES {",".join("(?,?)" for _ in keys)})""",
                [x for k in keys for x in k]):
            if public and name:
                names[(uid, created)] = name
    except sqlite3.Error:
        pass
    return names


def standings(c, code, user):
    """The league table. Ties share a place (points, then exact scores, then accuracy), like the public ranking."""
    ensure(c)
    code = valid_code(code)
    row = _league(c, code)
    if not is_member(c, code, user):
        raise LeagueError(403, "not_member")
    members = [tuple(r) for r in c.execute("SELECT user_id,account_created FROM fan_league_members WHERE code=?", (code,))]
    stats = {k: (0, 0, 0, 0) for k in members}
    try:
        for uid, created, pts, exact, correct, total in c.execute(
                f"""SELECT p.user_id,p.account_created,SUM(p.points),SUM(p.points=5),SUM(p.points>0),SUM(r.rule NOT LIKE 'void-%')
                    FROM fan_points p JOIN fan_results r USING(fixture,revision)
                    WHERE r.kickoff>=? AND r.revision=(SELECT MAX(rr.revision) FROM fan_results rr WHERE rr.fixture=r.fixture)
                      AND (p.user_id,p.account_created) IN (VALUES {",".join("(?,?)" for _ in members)})
                    GROUP BY p.user_id,p.account_created""", [row[4], *[x for k in members for x in k]]):
            stats[(uid, created)] = (pts or 0, exact or 0, correct or 0, total or 0)
    except sqlite3.OperationalError:
        pass   # fan prediction tables not created yet: everyone has 0
    names = _names(c, members)
    ranked = sorted(members, key=lambda k: (stats[k][0], stats[k][1], Fraction(stats[k][2], stats[k][3] or 1)), reverse=True)
    out, last, place = [], None, 0
    for i, k in enumerate(ranked, 1):
        pts, exact, correct, total = stats[k]
        sig = (pts, exact, Fraction(correct, total or 1))
        if sig != last:
            place, last = i, sig
        tag = hashlib.sha256(f"{k[0]}:{k[1]}".encode()).hexdigest()[:4].upper()
        out.append({"position": place, "points": pts, "exact": exact,
                    "accuracy": round(correct * 100 / total) if total else None,
                    "name": names.get(k), "tag": None if names.get(k) else tag,
                    "is_me": k == _key(user), "owner": k == (row[2], row[3])})
    return out


def detail(c, code, user):
    p = preview(c, code, user)
    table = standings(c, p["code"], user)
    row = _league(c, p["code"])
    return {**p, "owner": (row[2], row[3]) == _key(user), "since": row[4], "table": table}


def set_public(c, code, user, on):
    """Only the owner decides whether the league is listed for everyone."""
    ensure(c)
    code = valid_code(code)
    row = _league(c, code)
    if (row[2], row[3]) != _key(user):
        raise LeagueError(403, "not_owner")
    c.execute("UPDATE fan_leagues SET public=? WHERE code=?", (int(bool(on)), code))
    return bool(on)


def public_list(c, user=None, limit=30):
    """Public leagues with room left, the biggest first (name and member count only)."""
    ensure(c)
    rows = c.execute("""SELECT l.code,l.name,(SELECT COUNT(*) FROM fan_league_members m WHERE m.code=l.code) n FROM fan_leagues l
                        WHERE l.public=1 ORDER BY n DESC, l.created DESC LIMIT ?""", (limit * 2,)).fetchall()
    out = []
    for code, name, n in rows:
        if n >= MAX_MEMBERS:
            continue
        out.append({"code": code, "name": name, "members": n, "member": bool(user) and is_member(c, code, user)})
    return out[:limit]


# ---------------------------------------------------------------- inside a league: chat, vote, ranking
import re as _re

CHAT_SCHEMA = """
CREATE TABLE IF NOT EXISTS fan_league_messages (
 id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL, user_id INT NOT NULL, account_created TEXT NOT NULL,
 body TEXT NOT NULL, sent TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS fan_league_messages_code ON fan_league_messages(code, id);
"""
CHAT_MAX, CHAT_GAP_SECONDS, CHAT_PER_DAY, CHAT_KEEP_DAYS = 300, 5, 200, 30
# our own pages only: yalla90.app/... (any scheme or none) or a bare site path
_OWN = _re.compile(r"(?:https?://)?(?:www\.)?yalla90\.app(?:/[^\s<>\"']*)?", _re.I)


def _policy(c):
    import match_discussion as discussion
    import bad_words
    base = bad_words.policy()
    for fn in (lambda: discussion.effective_policy(c), discussion.reviewed_policy):
        try:
            reviewed = fn()
        except Exception:
            continue
        # the reviewed dictionary plus the built-in base list
        langs = {l: list(dict.fromkeys(reviewed.get("languages", {}).get(l, []) + base["languages"].get(l, []))) for l in base["languages"]}
        return {**reviewed, "languages": langs, "transliterations": list(reviewed.get("transliterations", [])) + base["transliterations"]}
    return base


def check_text(c, body):
    """Same word filter as the match discussion; YALLA90 links are allowed, every other link is refused."""
    import match_discussion as discussion
    from fastapi import HTTPException
    body = _re.sub(r"\s+", " ", str(body or "")).strip()
    if not 1 <= len(body) <= CHAT_MAX:
        raise LeagueError(400, "bad_length")
    rest = _OWN.sub(" ", body).strip() or "ok"
    try:
        _, decision = discussion.moderation_decision(rest, _policy(c))
    except HTTPException as e:
        raise LeagueError(400, "external_link" if "link" in str(e.detail).lower() else "policy")
    if decision != "safe":
        raise LeagueError(400, "policy")
    return body


def post(c, code, user, body, now):
    ensure(c)
    c.executescript(CHAT_SCHEMA)
    code = valid_code(code)
    _league(c, code)
    if not is_member(c, code, user):
        raise LeagueError(403, "not_member")
    body = check_text(c, body)
    last = c.execute("SELECT sent FROM fan_league_messages WHERE user_id=? AND account_created=? ORDER BY id DESC LIMIT 1",
                     _key(user)).fetchone()
    from datetime import datetime, timedelta
    if last and datetime.fromisoformat(last[0]) > now - timedelta(seconds=CHAT_GAP_SECONDS):
        raise LeagueError(429, "too_fast")
    day = now.date().isoformat()
    n = c.execute("SELECT COUNT(*) FROM fan_league_messages WHERE user_id=? AND account_created=? AND substr(sent,1,10)=?",
                  (*_key(user), day)).fetchone()[0]
    if n >= CHAT_PER_DAY:
        raise LeagueError(429, "too_fast")
    c.execute("DELETE FROM fan_league_messages WHERE sent<?", ((now - timedelta(days=CHAT_KEEP_DAYS)).isoformat(),))
    cur = c.execute("INSERT INTO fan_league_messages(code,user_id,account_created,body,sent) VALUES(?,?,?,?,?)",
                    (code, *_key(user), body, now.isoformat()))
    return cur.lastrowid


def chat(c, code, user, now, after=0):
    ensure(c)
    c.executescript(CHAT_SCHEMA)
    code = valid_code(code)
    row = _league(c, code)
    if not is_member(c, code, user):
        raise LeagueError(403, "not_member")
    rows = c.execute("SELECT id,user_id,account_created,body,sent FROM fan_league_messages WHERE code=? AND id>? ORDER BY id DESC LIMIT 60",
                     (code, max(int(after or 0), 0))).fetchall()[::-1]
    keys = list({(r[1], r[2]) for r in rows})
    names = _names(c, keys) if keys else {}
    vip = set()
    stamp = now.isoformat()
    for k in keys:
        try:
            hit = c.execute("SELECT premium_until FROM users WHERE id=? AND created=?", k).fetchone()
            if hit and hit[0] and hit[0] > stamp:
                vip.add(k)
        except sqlite3.Error:
            pass
    owner = (row[2], row[3]) == _key(user)
    show_act = activity_on(c, code)
    day_counts = {}

    def act(k, day):
        # that member's fan predictions and player votes on the day of the message (only when the owner allows it)
        if (k, day) not in day_counts:
            n_p = n_v = 0
            try:
                n_p = c.execute("SELECT COUNT(*) FROM fan_picks WHERE user_id=? AND account_created=? AND substr(submitted,1,10)=?", (*k, day)).fetchone()[0]
            except sqlite3.OperationalError:
                pass
            try:
                n_v = c.execute("SELECT COUNT(*) FROM potw_votes WHERE user_id=? AND account_created=? AND substr(created,1,10)=?", (*k, day)).fetchone()[0]
            except sqlite3.OperationalError:
                pass
            day_counts[(k, day)] = {"p": n_p, "v": n_v}
        return day_counts[(k, day)]
    out = []
    for mid, uid, created, body, sent in rows:
        k = (uid, created)
        extra = {"act": act(k, str(sent)[:10])} if show_act else {}
        out.append({**extra, "id": mid, "body": body, "sent": sent, "name": names.get(k),
                    "tag": None if names.get(k) else hashlib.sha256(f"{uid}:{created}".encode()).hexdigest()[:4].upper(),
                    "mine": k == _key(user), "vip": k in vip, "can_delete": owner or k == _key(user)})
    return out


def delete_message(c, code, user, mid):
    ensure(c)
    c.executescript(CHAT_SCHEMA)
    code = valid_code(code)
    row = _league(c, code)
    m = c.execute("SELECT user_id,account_created FROM fan_league_messages WHERE id=? AND code=?", (int(mid), code)).fetchone()
    if not m:
        raise LeagueError(404, "not_found")
    if tuple(m) != _key(user) and (row[2], row[3]) != _key(user):
        raise LeagueError(403, "not_owner")
    c.execute("DELETE FROM fan_league_messages WHERE id=?", (int(mid),))


def vote_tally(c, code, user, week):
    """How this league's members voted for the Fans' Player of the Week (shown once the viewer has voted)."""
    code = valid_code(code)
    if not is_member(c, code, user):
        raise LeagueError(403, "not_member")
    try:
        rows = c.execute("""SELECT v.player,COUNT(*) FROM potw_votes v JOIN fan_league_members m
                            ON m.user_id=v.user_id AND m.account_created=v.account_created
                            WHERE m.code=? AND v.week=? GROUP BY v.player""", (code, week)).fetchall()
    except sqlite3.OperationalError:
        rows = []
    return dict(rows)


def ranking(c, since, user=None, limit=20, min_members=3):
    """Public leagues ranked by average points per member (not by size), then by exact scores per member.
    Only matches after `since` count; a league needs at least `min_members` members to be ranked."""
    ensure(c)
    leagues = c.execute("""SELECT l.code,l.name,l.created FROM fan_leagues l WHERE l.public=1
                           AND (SELECT COUNT(*) FROM fan_league_members m WHERE m.code=l.code)>=?""", (min_members,)).fetchall()
    out = []
    for code, name, created in leagues:
        members = [tuple(r) for r in c.execute("SELECT user_id,account_created FROM fan_league_members WHERE code=?", (code,))]
        start = max(since, created)
        pts = exact = 0
        try:
            r = c.execute(f"""SELECT COALESCE(SUM(p.points),0),COALESCE(SUM(p.points=5),0) FROM fan_points p JOIN fan_results r USING(fixture,revision)
                              WHERE r.kickoff>=? AND r.revision=(SELECT MAX(rr.revision) FROM fan_results rr WHERE rr.fixture=r.fixture)
                              AND (p.user_id,p.account_created) IN (VALUES {",".join("(?,?)" for _ in members)})""",
                          [start, *[x for k in members for x in k]]).fetchone()
            pts, exact = r[0] or 0, r[1] or 0
        except sqlite3.OperationalError:
            pass
        n = len(members)
        out.append({"code": code, "name": name, "members": n, "points": pts, "avg": round(pts / n, 1),
                    "exact_avg": round(exact / n, 2), "member": bool(user) and (user["id"], user["created"]) in members})
    out.sort(key=lambda r: (-r["avg"], -r["exact_avg"], -r["points"], r["name"]))
    last, place = None, 0
    for i, r in enumerate(out, 1):
        sig = (r["avg"], r["exact_avg"])
        if sig != last:
            place, last = i, sig
        r["position"] = place
    return out[:limit]


def check_name(c, name):
    """League names are public in lists and rankings: the same word filter as the chat."""
    import match_discussion as discussion
    from fastapi import HTTPException
    try:
        _, decision = discussion.moderation_decision(name, _policy(c))
    except HTTPException:
        raise LeagueError(400, "bad_name")
    if decision != "safe":
        raise LeagueError(400, "bad_name")


def count_for(c, user_id, created):
    ensure(c)
    return c.execute("SELECT COUNT(*) FROM fan_league_members WHERE user_id=? AND account_created=?", (user_id, created)).fetchone()[0]


# ---------------------------------------------------------------- members' activity as tidy chat summaries (owner opt-in)
def _ensure_activity_col(c):
    ensure(c)
    cols = {r[1] for r in c.execute("PRAGMA table_info(fan_leagues)")}
    if "activity" not in cols:
        c.execute("ALTER TABLE fan_leagues ADD COLUMN activity INT NOT NULL DEFAULT 0")


def activity_on(c, code):
    _ensure_activity_col(c)
    r = c.execute("SELECT activity FROM fan_leagues WHERE code=?", (valid_code(code),)).fetchone()
    return bool(r and r[0])


def set_activity(c, code, user, on):
    """Only the owner decides whether members' predictions and votes appear in the chat."""
    _ensure_activity_col(c)
    code = valid_code(code)
    row = _league(c, code)
    if (row[2], row[3]) != _key(user):
        raise LeagueError(403, "not_owner")
    c.execute("UPDATE fan_leagues SET activity=? WHERE code=?", (int(bool(on)), code))
    return bool(on)


def _pick_text(home, away, kind):
    if kind == "outcome":
        return "1" if home > away else "X" if home == away else "2"
    return f"{home}–{away}"


def activity(c, code, user, now, resolve, days=7):
    """One summary per match (who predicted; the picks only once the match has kicked off) and one per vote week.
    `resolve(fixture)` returns {"home","away","kickoff"} or None. Nothing is shown unless the owner turned it on."""
    from datetime import datetime, timedelta
    _ensure_activity_col(c)
    code = valid_code(code)
    row = _league(c, code)
    if not is_member(c, code, user):
        raise LeagueError(403, "not_member")
    if not activity_on(c, code):
        return []
    members = [tuple(r) for r in c.execute("SELECT user_id,account_created FROM fan_league_members WHERE code=?", (code,))]
    names = _names(c, members)
    me = _key(user)
    label = lambda k: {"me": k == me, "name": names.get(k),
                       "tag": None if names.get(k) else hashlib.sha256(f"{k[0]}:{k[1]}".encode()).hexdigest()[:4].upper()}
    since = max(row[4], (now - timedelta(days=days)).isoformat())
    inlist = ",".join("(?,?)" for _ in members)
    flat = [x for k in members for x in k]
    out = []
    try:
        picks = c.execute(f"""SELECT fixture,user_id,account_created,home,away,kind,submitted FROM fan_picks
                              WHERE submitted>=? AND (user_id,account_created) IN (VALUES {inlist}) ORDER BY submitted""",
                          [since, *flat]).fetchall()
    except sqlite3.OperationalError:
        picks = []
    by = {}
    for fx, uid, created, h, a, kind, sent in picks:
        by.setdefault(str(fx), []).append(((uid, created), h, a, kind, sent))
    for fx, rows in by.items():
        info = resolve(fx)
        if not info:
            continue
        try:
            started = datetime.fromisoformat(str(info["kickoff"]).replace("Z", "+00:00")) <= now
        except (KeyError, ValueError):
            started = False
        out.append({"type": "pred", "fixture": fx, "home": info["home"], "away": info["away"], "kickoff": info["kickoff"],
                    "started": started, "sent": max(r[4] for r in rows),
                    "members": [{**label(k), "pick": _pick_text(h, a, kind) if started else None} for k, h, a, kind, _ in rows]})
    try:
        votes = c.execute(f"""SELECT week,user_id,account_created,created FROM potw_votes
                              WHERE created>=? AND (user_id,account_created) IN (VALUES {inlist}) ORDER BY created""",
                          [since, *flat]).fetchall()
    except sqlite3.OperationalError:
        votes = []
    weeks = {}
    for week, uid, created, sent in votes:
        weeks.setdefault(week, []).append(((uid, created), sent))
    for week, rows in weeks.items():
        out.append({"type": "vote", "week": week, "sent": max(r[1] for r in rows), "members": [label(k) for k, _ in rows]})
    return out
