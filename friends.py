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

FREE_OWNED, MAX_OWNED, MAX_JOINED, MAX_MEMBERS = 1, 5, 20, 50   # one league free; more with Premium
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
    owned = c.execute("SELECT COUNT(*) FROM fan_leagues WHERE owner_id=? AND owner_created=?", _key(user)).fetchone()[0]
    if owned >= MAX_OWNED:
        raise LeagueError(409, "too_many_owned")
    if owned >= FREE_OWNED and not premium:
        raise LeagueError(402, "premium_required")
    if _joined_count(c, user) >= MAX_JOINED:
        raise LeagueError(409, "too_many_joined")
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


def join(c, code, user, now):
    ensure(c)
    code = valid_code(code)
    _league(c, code)
    if is_member(c, code, user):
        return code
    if _members(c, code) >= MAX_MEMBERS:
        raise LeagueError(409, "full")
    if _joined_count(c, user) >= MAX_JOINED:
        raise LeagueError(409, "too_many_joined")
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
