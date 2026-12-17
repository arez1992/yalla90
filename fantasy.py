"""YALLA90 Fantasy — a fantasy game for the five big leagues, built only on real data.

* Players, clubs, positions and season numbers come from API-Football's players?team= answers the Match Center
  already keeps for whole squads; nothing is invented. A player we have no record for is not in the game.
* Points come from the real match record (fixtures?id= with its player statistics and events) once a match is
  finished; they are stored here, so the 7-day Match Center window never loses a score.
* Gameweeks are calendar weeks (Tuesday 00:00 UTC -> Monday 23:59 UTC). A league's deadline is one hour before its
  first match of the week; a week with two rounds is a double gameweek, a week with none is skipped.
* Free: one team in a league of the member's choice. Premium: one team in each of the five leagues. Extra teams of a
  member whose Premium ended are paused (kept, not edited, not scored) until Premium is back.
"""
import datetime as dt
import json
import math
import re
import sqlite3
from contextlib import closing

LEAGUES = ("39", "140", "135", "78", "61")
LEAGUE_NAMES = {"39": "Premier League", "140": "La Liga", "135": "Serie A", "78": "Bundesliga", "61": "Ligue 1"}
BUDGET = 1000                    # tenths of a million: 100.0M
SQUAD = {"G": 2, "D": 5, "M": 5, "F": 3}
PER_CLUB = 3
MIN_XI = {"G": 1, "D": 3, "M": 2, "F": 1}
MAX_XI = {"G": 1, "D": 5, "M": 5, "F": 3}
PRICE_RANGE = {"G": (40, 65), "D": (40, 75), "M": (45, 130), "F": (45, 145)}    # tenths
GOAL_PTS = {"G": 10, "D": 6, "M": 5, "F": 4}
CS_PTS = {"G": 4, "D": 4, "M": 1, "F": 0}
HIT, MAX_FT = 4, 5
CHIPS = {"wc": 2, "tc": 1, "bb": 1}          # uses per season
DEADLINE_BEFORE = dt.timedelta(hours=1)
NAME_RE = re.compile(r"^[\w .'\-]{2,30}$", re.U)
FINISHED = ("FT", "AET", "PEN")
IN_PLAY = ("1H", "HT", "2H", "ET", "BT", "P", "LIVE", "INT")
REWARD_DAYS, REWARD_MIN_AGE_DAYS, REWARD_MIN_GWS = 7, 14, 2
_POS = {"Goalkeeper": "G", "Defender": "D", "Midfielder": "M", "Attacker": "F"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS fantasy_players (
 league TEXT NOT NULL, pid INT NOT NULL, name TEXT NOT NULL, photo TEXT, team INT NOT NULL, team_name TEXT NOT NULL,
 pos TEXT NOT NULL, price INT NOT NULL, base INT NOT NULL, stats TEXT NOT NULL DEFAULT '{}', seen TEXT NOT NULL,
 PRIMARY KEY(league, pid));
CREATE INDEX IF NOT EXISTS fantasy_players_team ON fantasy_players(league, team);
CREATE TABLE IF NOT EXISTS fantasy_teams (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INT NOT NULL, account_created TEXT NOT NULL, league TEXT NOT NULL,
 name TEXT NOT NULL, bank INT NOT NULL, ft INT NOT NULL DEFAULT 1, first_gw TEXT, created TEXT NOT NULL,
 UNIQUE(user_id, account_created, league));
CREATE TABLE IF NOT EXISTS fantasy_squad (
 team_id INT NOT NULL, pid INT NOT NULL, slot INT NOT NULL, buy INT NOT NULL, captain INT NOT NULL DEFAULT 0,
 vice INT NOT NULL DEFAULT 0, PRIMARY KEY(team_id, pid));
CREATE TABLE IF NOT EXISTS fantasy_picks (
 team_id INT NOT NULL, gw TEXT NOT NULL, pid INT NOT NULL, slot INT NOT NULL, captain INT NOT NULL, vice INT NOT NULL,
 PRIMARY KEY(team_id, gw, pid));
CREATE TABLE IF NOT EXISTS fantasy_transfers (
 team_id INT NOT NULL, gw TEXT NOT NULL, out_pid INT, in_pid INT, out_price INT, in_price INT, at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS fantasy_transfers_at ON fantasy_transfers(at);
CREATE TABLE IF NOT EXISTS fantasy_chips (team_id INT NOT NULL, chip TEXT NOT NULL, gw TEXT NOT NULL, PRIMARY KEY(team_id, gw));
CREATE TABLE IF NOT EXISTS fantasy_gws (
 league TEXT NOT NULL, gw TEXT NOT NULL, deadline TEXT NOT NULL, locked INT NOT NULL DEFAULT 0, final INT NOT NULL DEFAULT 0,
 PRIMARY KEY(league, gw));
CREATE TABLE IF NOT EXISTS fantasy_points (
 league TEXT NOT NULL, gw TEXT NOT NULL, fixture TEXT NOT NULL, pid INT NOT NULL, team INT NOT NULL, minutes INT NOT NULL,
 pts INT NOT NULL, detail TEXT NOT NULL, PRIMARY KEY(fixture, pid));
CREATE INDEX IF NOT EXISTS fantasy_points_gw ON fantasy_points(league, gw);
CREATE TABLE IF NOT EXISTS fantasy_fixtures (
 fixture TEXT PRIMARY KEY, league TEXT NOT NULL, gw TEXT NOT NULL, home INT, away INT, kickoff TEXT NOT NULL,
 done INT NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS fantasy_scores (
 team_id INT NOT NULL, gw TEXT NOT NULL, pts INT NOT NULL, hits INT NOT NULL DEFAULT 0, chip TEXT, final INT NOT NULL DEFAULT 0,
 PRIMARY KEY(team_id, gw));
CREATE TABLE IF NOT EXISTS fantasy_prices (league TEXT NOT NULL, pid INT NOT NULL, day TEXT NOT NULL, price INT NOT NULL,
 PRIMARY KEY(league, pid, day));
CREATE TABLE IF NOT EXISTS fantasy_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class FantasyError(Exception):
    def __init__(self, status, key):
        super().__init__(key)
        self.status, self.key = status, key


def ensure(c):
    c.executescript(SCHEMA)
    cols = {r[1] for r in c.execute("PRAGMA table_info(fantasy_points)")}
    if "live" not in cols:             # 1 = provisional points of a match still being played
        c.execute("ALTER TABLE fantasy_points ADD COLUMN live INT NOT NULL DEFAULT 0")


def _iso(t):
    return t.astimezone(dt.timezone.utc).isoformat(timespec="seconds")


def _parse(s):
    try:
        t = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        return None


def _meta(c, key, value=None):
    if value is None:
        row = c.execute("SELECT value FROM fantasy_meta WHERE key=?", (key,)).fetchone()
        return row[0] if row else None
    c.execute("INSERT OR REPLACE INTO fantasy_meta VALUES(?,?)", (key, str(value)))


# ---------------------------------------------------------------- calendar
def gw_of(t):
    """The gameweek id (its Tuesday, UTC) of an instant."""
    t = t.astimezone(dt.timezone.utc)
    d = t.date() - dt.timedelta(days=(t.weekday() - 1) % 7)
    return d.isoformat()


def gw_range(gw):
    a = dt.datetime.fromisoformat(gw).replace(tzinfo=dt.timezone.utc)
    return a, a + dt.timedelta(days=7)


def season_of(t):
    return t.year if t.month >= 7 else t.year - 1


def gw_number(gw):
    """1 for the first gameweek of the season (the week holding 1 August), counting calendar weeks."""
    a = dt.date.fromisoformat(gw)
    start = dt.date.fromisoformat(gw_of(dt.datetime(season_of(dt.datetime.combine(a, dt.time())), 8, 1, tzinfo=dt.timezone.utc)))
    return (a - start).days // 7 + 1


# ---------------------------------------------------------------- the player pool (real squads + season numbers)
def _read_squads():
    """{league: {pid: row}} from the Match Center's players?team= answers (current season, big-five blocks only)."""
    import match_data
    out = {lg: {} for lg in LEAGUES}
    try:
        uri = match_data.path().resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=3)) as db:
            rows = db.execute("SELECT key,data FROM responses WHERE key LIKE 'players?%team=%'").fetchall()
    except Exception:
        return out
    import zlib
    for key, blob in rows:
        try:
            items = json.loads(zlib.decompress(blob))
        except (ValueError, zlib.error):
            continue
        for item in items if isinstance(items, list) else []:
            pl = item.get("player") or {}
            if not isinstance(pl.get("id"), int) or not pl.get("name"):
                continue
            for st in item.get("statistics") or []:
                lg, tm, games = st.get("league") or {}, st.get("team") or {}, st.get("games") or {}
                lid = str(lg.get("id"))
                pos = _POS.get(games.get("position") or "")
                if lid not in out or not tm.get("id") or not pos:
                    continue
                n = lambda grp, k: _num((st.get(grp) or {}).get(k))
                row = {"pid": pl["id"], "name": pl["name"], "photo": pl.get("photo"), "team": tm["id"],
                       "team_name": tm.get("name") or "", "pos": pos, "season": lg.get("season"),
                       "apps": n("games", "appearences"), "min": n("games", "minutes"), "g": n("goals", "total"),
                       "a": n("goals", "assists"), "rating": _flt(games.get("rating")), "saves": n("goals", "saves"),
                       "conceded": n("goals", "conceded"), "yc": n("cards", "yellow"), "rc": n("cards", "red")}
                old = out[lid].get(pl["id"])
                # the latest season wins; inside one season the block with more minutes (a player can move club)
                if old is None or (row["season"] or 0, row["min"]) > (old["season"] or 0, old["min"]):
                    out[lid][pl["id"]] = row
    for lid in out:
        if out[lid]:
            top = max(r["season"] or 0 for r in out[lid].values())
            out[lid] = {k: r for k, r in out[lid].items() if (r["season"] or 0) == top}
    return out


def _num(x):
    try:
        return int(float(x or 0))
    except (TypeError, ValueError):
        return 0


def _flt(x):
    try:
        return float(x) if x not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _value(r):
    """How much a player has produced per match this season (real numbers only), scaled by how much he plays."""
    if r["min"] < 90 or not r["apps"]:
        return None
    per90 = 90.0 / r["min"]
    attack = r["g"] * per90 * GOAL_PTS[r["pos"]] + r["a"] * per90 * 3
    form = max(0.0, min(2.5, (r["rating"] or 6.4) - 6.0))
    avail = min(1.0, r["min"] / (r["apps"] * 90.0)) * min(1.0, r["apps"] / 8.0)
    if r["pos"] == "G":
        attack += min(2.0, r["saves"] * per90 / 3.0)
    return (attack + form * 1.6) * (0.35 + 0.65 * avail)


def initial_prices(rows):
    """Position-by-position percentile of real production -> a price in the position's range (0.5M steps)."""
    out = {}
    for pos, (lo, hi) in PRICE_RANGE.items():
        group = [(r["pid"], _value(r)) for r in rows if r["pos"] == pos]
        scored = sorted(v for _, v in group if v is not None)
        for pid, v in group:
            if v is None or not scored:
                out[pid] = lo
                continue
            rank = sum(1 for x in scored if x <= v) / len(scored)
            price = lo + (hi - lo) * rank ** 1.6
            out[pid] = int(round(price / 5.0) * 5)
    return out


def refresh_pool(c, now, squads=None):
    """Add newly seen players (priced once from their real numbers), keep known prices, update clubs and numbers."""
    ensure(c)
    squads = squads if squads is not None else _read_squads()
    added = 0
    for lid, rows in squads.items():
        if not rows:
            continue
        known = {r[0] for r in c.execute("SELECT pid FROM fantasy_players WHERE league=?", (lid,))}
        prices = initial_prices(list(rows.values()))
        for pid, r in rows.items():
            stats = json.dumps({k: r[k] for k in ("apps", "min", "g", "a", "rating", "saves", "yc", "rc")})
            if pid in known:
                c.execute("UPDATE fantasy_players SET name=?, photo=?, team=?, team_name=?, pos=?, stats=?, seen=? WHERE league=? AND pid=?",
                          (r["name"], r["photo"], r["team"], r["team_name"], r["pos"], stats, _iso(now), lid, pid))
            else:
                p = prices.get(pid, PRICE_RANGE[r["pos"]][0])
                c.execute("INSERT INTO fantasy_players VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                          (lid, pid, r["name"], r["photo"], r["team"], r["team_name"], r["pos"], p, p, stats, _iso(now)))
                c.execute("INSERT OR IGNORE INTO fantasy_prices VALUES(?,?,?,?)", (lid, pid, now.date().isoformat(), p))
                added += 1
    return added


def players(c, league):
    ensure(c)
    if league not in LEAGUES:
        raise FantasyError(404, "league")
    rows = c.execute("SELECT pid,name,photo,team,team_name,pos,price,stats FROM fantasy_players WHERE league=? ORDER BY price DESC, name",
                     (league,)).fetchall()
    own = ownership(c, league)
    return [{"id": r[0], "name": r[1], "photo": r[2], "team": r[3], "team_name": r[4], "pos": r[5], "price": r[6],
             "stats": json.loads(r[7] or "{}"), "own": own.get(r[0], 0.0)} for r in rows]


# ---------------------------------------------------------------- fixtures and deadlines (from the site's match list)
def sync_fixtures(c, matches, now):
    """Record every big-five fixture with a numeric id and set each league gameweek's deadline (never moved once passed)."""
    ensure(c)
    first = {}
    for m in matches:
        lid, fid = str(m.get("league")), str(m.get("id", ""))
        k = _parse(m.get("kickoff"))
        if lid not in LEAGUES or not fid.isdecimal() or not k:
            continue
        gw = gw_of(k)
        home = int(m["hk"]) if str(m.get("hk", "")).isdecimal() else None
        away = int(m["ak"]) if str(m.get("ak", "")).isdecimal() else None
        c.execute("""INSERT INTO fantasy_fixtures(fixture,league,gw,home,away,kickoff) VALUES(?,?,?,?,?,?)
                     ON CONFLICT(fixture) DO UPDATE SET gw=excluded.gw, kickoff=excluded.kickoff, home=excluded.home, away=excluded.away
                     WHERE fantasy_fixtures.done=0""", (fid, lid, gw, home, away, _iso(k)))
    for lid, gw, k in c.execute("SELECT league, gw, MIN(kickoff) FROM fantasy_fixtures GROUP BY league, gw").fetchall():
        dl = _parse(k) - DEADLINE_BEFORE
        row = c.execute("SELECT deadline, locked FROM fantasy_gws WHERE league=? AND gw=?", (lid, gw)).fetchone()
        if row is None:
            c.execute("INSERT INTO fantasy_gws(league,gw,deadline) VALUES(?,?,?)", (lid, gw, _iso(dl)))
        elif not row[1] and _parse(row[0]) > now:
            c.execute("UPDATE fantasy_gws SET deadline=? WHERE league=? AND gw=?", (_iso(dl), lid, gw))


def open_gw(c, league, now):
    """(gw, deadline) of the next deadline still ahead, or (None, None) while no fixture is known."""
    row = c.execute("SELECT gw, deadline FROM fantasy_gws WHERE league=? AND deadline>? AND locked=0 ORDER BY deadline LIMIT 1",
                    (league, _iso(now))).fetchone()
    return (row[0], _parse(row[1])) if row else (None, None)


def live_gw(c, league):
    row = c.execute("SELECT gw FROM fantasy_gws WHERE league=? AND locked=1 ORDER BY gw DESC LIMIT 1", (league,)).fetchone()
    return row[0] if row else None


# ---------------------------------------------------------------- premium and team access
def _premium(c, user_id, created, now):
    row = c.execute("SELECT premium_until, is_admin FROM users WHERE id=? AND created=?", (user_id, created)).fetchone()
    if not row:
        return False
    until = _parse(row[0]) if row[0] else None
    return bool(row[1]) or bool(until and until > now)


def _active_ids(c, user_id, created, now):
    """The member's teams that play: all of them with Premium, otherwise only the first one created."""
    ids = [r[0] for r in c.execute("SELECT id FROM fantasy_teams WHERE user_id=? AND account_created=? ORDER BY id", (user_id, created))]
    return ids if _premium(c, user_id, created, now) else ids[:1]


def mine(c, user, now):
    ensure(c)
    active = set(_active_ids(c, user["id"], user["created"], now))
    out = []
    for tid, lid, name, bank, total in c.execute(
            """SELECT t.id, t.league, t.name, t.bank, COALESCE((SELECT SUM(pts-hits) FROM fantasy_scores s WHERE s.team_id=t.id),0)
               FROM fantasy_teams t WHERE user_id=? AND account_created=? ORDER BY id""", (user["id"], user["created"])):
        gw, dl = open_gw(c, lid, now)
        out.append({"id": tid, "league": lid, "league_name": LEAGUE_NAMES[lid], "name": name, "bank": bank, "total": total,
                    "active": tid in active, "rank": rank_of(c, lid, tid), "gw": gw, "gw_no": gw_number(gw) if gw else None,
                    "deadline": _iso(dl) if dl else None})
    return out


def can_create(c, user, now):
    n = c.execute("SELECT COUNT(*) FROM fantasy_teams WHERE user_id=? AND account_created=?", (user["id"], user["created"])).fetchone()[0]
    return n == 0 or (n < len(LEAGUES) and _premium(c, user["id"], user["created"], now))


def create(c, user, league, name, now):
    ensure(c)
    if league not in LEAGUES:
        raise FantasyError(400, "league")
    name = " ".join(str(name or "").split())[:30]
    if not NAME_RE.match(name):
        raise FantasyError(400, "name")
    import friends
    try:
        friends.check_name(c, name)
    except friends.LeagueError:
        raise FantasyError(400, "name_blocked")
    if c.execute("SELECT 1 FROM fantasy_teams WHERE user_id=? AND account_created=? AND league=?", (user["id"], user["created"], league)).fetchone():
        raise FantasyError(409, "exists")
    if not can_create(c, user, now):
        raise FantasyError(402, "premium_required")
    cur = c.execute("INSERT INTO fantasy_teams(user_id,account_created,league,name,bank,ft,created) VALUES(?,?,?,?,?,?,?)",
                    (user["id"], user["created"], league, name, BUDGET, 1, _iso(now)))
    return cur.lastrowid


def _team(c, team_id):
    row = c.execute("SELECT id,user_id,account_created,league,name,bank,ft,first_gw,created FROM fantasy_teams WHERE id=?", (team_id,)).fetchone()
    if not row:
        raise FantasyError(404, "team")
    return dict(zip(("id", "user_id", "created", "league", "name", "bank", "ft", "first_gw", "team_created"), row))


def _own(c, user, team_id, now):
    t = _team(c, team_id)
    if (t["user_id"], t["created"]) != (user["id"], user["created"]):
        raise FantasyError(404, "team")
    if t["id"] not in _active_ids(c, user["id"], user["created"], now):
        raise FantasyError(402, "paused")
    return t


# ---------------------------------------------------------------- squad rules
def _validate(squad_rows, xi, bench, captain, vice):
    """squad_rows: {pid: pos/team row}. Raises FantasyError when a rule is broken."""
    if len(squad_rows) != 15:
        raise FantasyError(400, "squad_size")
    count = {p: 0 for p in SQUAD}
    clubs = {}
    for r in squad_rows.values():
        count[r["pos"]] += 1
        clubs[r["team"]] = clubs.get(r["team"], 0) + 1
    if count != SQUAD:
        raise FantasyError(400, "squad_positions")
    if max(clubs.values()) > PER_CLUB:
        raise FantasyError(400, "per_club")
    if len(xi) != 11 or len(bench) != 4 or set(xi) | set(bench) != set(squad_rows) or set(xi) & set(bench):
        raise FantasyError(400, "lineup")
    form = {p: 0 for p in SQUAD}
    for pid in xi:
        form[squad_rows[pid]["pos"]] += 1
    if any(form[p] < MIN_XI[p] or form[p] > MAX_XI[p] for p in SQUAD):
        raise FantasyError(400, "formation")
    if squad_rows[bench[0]]["pos"] != "G":
        raise FantasyError(400, "bench_gk")
    if captain not in xi or vice not in xi or captain == vice:
        raise FantasyError(400, "captain")


def sell_price(buy, now_price):
    """Half of any rise (rounded down to 0.1M) goes to the manager; a fall is taken in full."""
    return now_price if now_price <= buy else buy + (now_price - buy) // 2


def squad(c, team_id):
    rows = c.execute("""SELECT s.pid, s.slot, s.buy, s.captain, s.vice, p.name, p.photo, p.team, p.team_name, p.pos, p.price
                        FROM fantasy_squad s JOIN fantasy_teams t ON t.id=s.team_id
                        JOIN fantasy_players p ON p.league=t.league AND p.pid=s.pid WHERE s.team_id=? ORDER BY s.slot""", (team_id,)).fetchall()
    return [{"id": r[0], "slot": r[1], "buy": r[2], "captain": bool(r[3]), "vice": bool(r[4]), "name": r[5], "photo": r[6],
             "team": r[7], "team_name": r[8], "pos": r[9], "price": r[10], "sell": sell_price(r[2], r[10])} for r in rows]


def chips_used(c, team_id, season_start):
    used = {k: 0 for k in CHIPS}
    for chip, in c.execute("SELECT chip FROM fantasy_chips WHERE team_id=? AND gw>=?", (team_id, season_start)):
        used[chip] = used.get(chip, 0) + 1
    return used


def _season_start(now):
    return gw_of(dt.datetime(season_of(now), 7, 1, tzinfo=dt.timezone.utc))


def save(c, user, team_id, body, now, dry=False):
    """Build or change the squad for the open gameweek: transfers (with their cost), line-up, captain, chip."""
    ensure(c)
    lock_due(c, now)
    t = _own(c, user, team_id, now)
    gw, deadline = open_gw(c, t["league"], now)
    try:
        xi = [int(x) for x in body.get("xi") or []]
        bench = [int(x) for x in body.get("bench") or []]
        captain, vice = int(body.get("captain") or 0), int(body.get("vice") or 0)
    except (TypeError, ValueError):
        raise FantasyError(400, "lineup")
    chip = body.get("chip") or None
    if chip is not None and chip not in CHIPS:
        raise FantasyError(400, "chip")
    wanted = xi + bench
    rows = {r[0]: {"pos": r[1], "team": r[2], "price": r[3]} for r in c.execute(
        f"SELECT pid,pos,team,price FROM fantasy_players WHERE league=? AND pid IN ({','.join('?' * len(wanted)) or 'NULL'})",
        (t["league"], *wanted))}
    if len(rows) != len(set(wanted)):
        raise FantasyError(400, "unknown_player")
    _validate(rows, xi, bench, captain, vice)
    current = {r["id"]: r for r in squad(c, t["id"])}
    outs = [p for p in current if p not in rows]
    ins = [p for p in rows if p not in current]
    bank = t["bank"] + sum(current[p]["sell"] for p in outs) - sum(rows[p]["price"] for p in ins)
    if bank < 0:
        raise FantasyError(400, "budget")
    first = not current or (t["first_gw"] in (None, gw))
    used = chips_used(c, t["id"], _season_start(now))
    this_chip = c.execute("SELECT chip FROM fantasy_chips WHERE team_id=? AND gw=?", (t["id"], gw or "")).fetchone()
    this_chip = this_chip[0] if this_chip else None
    if chip and chip != this_chip:
        if gw is None:
            raise FantasyError(409, "no_gameweek")
        if this_chip:
            raise FantasyError(409, "one_chip")
        if used.get(chip, 0) >= CHIPS[chip]:
            raise FantasyError(409, "chip_used")
    wildcard = (chip or this_chip) == "wc"
    made = c.execute("SELECT COUNT(*) FROM fantasy_transfers WHERE team_id=? AND gw=? AND out_pid IS NOT NULL", (t["id"], gw or "")).fetchone()[0]
    free = math.inf if first or wildcard else t["ft"]
    hits = 0 if free == math.inf else max(0, made + len(outs) - free) * HIT - max(0, made - free) * HIT
    preview = {"transfers": len(outs), "hits": hits, "bank": bank, "free": None if free == math.inf else max(0, free - made)}
    if dry:
        return preview
    stamp = _iso(now)
    if current:                                   # one row per player swapped (out -> in, same position first)
        pending = sorted(ins, key=lambda p: rows[p]["pos"])
        for o in sorted(outs, key=lambda p: current[p]["pos"]):
            i = next((p for p in pending if rows[p]["pos"] == current[o]["pos"]), pending[0])
            pending.remove(i)
            c.execute("INSERT INTO fantasy_transfers VALUES(?,?,?,?,?,?,?)",
                      (t["id"], gw or "", o, i, current[o]["sell"], rows[i]["price"], stamp))
    else:                                         # the first squad: purchases only
        for i in ins:
            c.execute("INSERT INTO fantasy_transfers VALUES(?,?,?,?,?,?,?)", (t["id"], gw or "", None, i, None, rows[i]["price"], stamp))
    buys = {p: current[p]["buy"] for p in current}
    c.execute("DELETE FROM fantasy_squad WHERE team_id=?", (t["id"],))
    for slot, pid in enumerate(wanted, 1):
        c.execute("INSERT INTO fantasy_squad VALUES(?,?,?,?,?,?)",
                  (t["id"], pid, slot, buys.get(pid, rows[pid]["price"]), int(pid == captain), int(pid == vice)))
    c.execute("UPDATE fantasy_teams SET bank=?, first_gw=COALESCE(first_gw, ?) WHERE id=?", (bank, gw, t["id"]))
    if hits and gw:
        c.execute("""INSERT INTO fantasy_scores(team_id,gw,pts,hits) VALUES(?,?,0,?)
                     ON CONFLICT(team_id,gw) DO UPDATE SET hits=hits+excluded.hits""", (t["id"], gw, hits))
    if chip and chip != this_chip and gw:
        c.execute("INSERT INTO fantasy_chips VALUES(?,?,?)", (t["id"], chip, gw))
    return preview


def cancel_chip(c, user, team_id, now):
    t = _own(c, user, team_id, now)
    gw, _ = open_gw(c, t["league"], now)
    row = c.execute("SELECT chip FROM fantasy_chips WHERE team_id=? AND gw=?", (t["id"], gw or "")).fetchone()
    if not row:
        return False
    if row[0] == "wc" and c.execute("SELECT 1 FROM fantasy_transfers WHERE team_id=? AND gw=? AND out_pid IS NOT NULL", (t["id"], gw)).fetchone():
        raise FantasyError(409, "wildcard_in_use")        # transfers were made free by it
    c.execute("DELETE FROM fantasy_chips WHERE team_id=? AND gw=?", (t["id"], gw))
    return True


# ---------------------------------------------------------------- deadline: freeze each playing team's squad
def lock_due(c, now):
    ensure(c)
    done = 0
    for lid, gw in c.execute("SELECT league, gw FROM fantasy_gws WHERE locked=0 AND deadline<=? ORDER BY deadline", (_iso(now),)).fetchall():
        for tid, uid, created, ft in c.execute("SELECT id, user_id, account_created, ft FROM fantasy_teams WHERE league=?", (lid,)).fetchall():
            if tid not in _active_ids(c, uid, created, now):
                continue
            rows = c.execute("SELECT pid, slot, captain, vice FROM fantasy_squad WHERE team_id=?", (tid,)).fetchall()
            if len(rows) != 15:
                continue
            c.executemany("INSERT OR IGNORE INTO fantasy_picks VALUES(?,?,?,?,?,?)", [(tid, gw, *r) for r in rows])
            c.execute("INSERT OR IGNORE INTO fantasy_scores(team_id,gw,pts,hits) VALUES(?,?,0,0)", (tid, gw))
            chip = c.execute("SELECT chip FROM fantasy_chips WHERE team_id=? AND gw=?", (tid, gw)).fetchone()
            c.execute("UPDATE fantasy_scores SET chip=? WHERE team_id=? AND gw=?", (chip[0] if chip else None, tid, gw))
            made = c.execute("SELECT COUNT(*) FROM fantasy_transfers WHERE team_id=? AND gw=? AND out_pid IS NOT NULL", (tid, gw)).fetchone()[0]
            first = c.execute("SELECT first_gw FROM fantasy_teams WHERE id=?", (tid,)).fetchone()[0]
            wild = bool(chip and chip[0] == "wc")
            left = ft if (first == gw or wild) else max(0, ft - made)
            c.execute("UPDATE fantasy_teams SET ft=?, first_gw=COALESCE(first_gw, ?) WHERE id=?", (min(MAX_FT, left + 1), gw, tid))
        c.execute("UPDATE fantasy_gws SET locked=1 WHERE league=? AND gw=?", (lid, gw))
        done += 1
    return done


# ---------------------------------------------------------------- scoring from the real match record
def player_points(pos, st, conceded, own_goals, bonus):
    """st: one API-Football player statistics block. Returns (points, detail) — detail lists each real event."""
    g = lambda grp, k: _num((st.get(grp) or {}).get(k))
    mins = g("games", "minutes")
    d = {}
    if mins <= 0:
        return 0, {"min": 0}
    d["min"] = 2 if mins >= 60 else 1
    goals, assists = g("goals", "total"), g("goals", "assists")
    if goals:
        d["g"] = goals * GOAL_PTS[pos]
    if assists:
        d["a"] = assists * 3
    if mins >= 60 and conceded == 0 and CS_PTS[pos]:
        d["cs"] = CS_PTS[pos]
    if pos in ("G", "D") and mins >= 60 and conceded >= 2:
        d["gc"] = -(conceded // 2)
    if pos == "G" and g("goals", "saves") >= 3:
        d["sv"] = g("goals", "saves") // 3
    if g("penalty", "saved"):
        d["ps"] = 5 * g("penalty", "saved")
    if g("penalty", "missed"):
        d["pm"] = -2 * g("penalty", "missed")
    if g("cards", "yellow"):
        d["yc"] = -1
    if g("cards", "red"):
        d["rc"] = -3
    if own_goals:
        d["og"] = -2 * own_goals
    if bonus:
        d["bp"] = bonus
    return sum(d.values()), {**d, "m": mins}


def _bonus(ratings):
    """Top three API-Football match ratings get 3, 2, 1 (equal ratings share the higher number)."""
    ordered = sorted({r for r in ratings.values() if r is not None}, reverse=True)
    out, given = {}, 0
    for value in ordered:
        if given >= 3:
            break
        who = [p for p, r in ratings.items() if r == value]
        for p in who:
            out[p] = 3 - given
        given += len(who)
    return out


def score_fixture(c, fixture, record, live=False):
    """Store every player's points for one fixture record. Finished: final points (the match is closed).
    live=True: provisional points of a match in play from the same real record (replaced at full time)."""
    fx = c.execute("SELECT league, gw FROM fantasy_fixtures WHERE fixture=?", (str(fixture),)).fetchone()
    status = ((record.get("fixture") or {}).get("status") or {}).get("short")
    if not fx or status not in (IN_PLAY if live else FINISHED):
        return 0
    lid, gw = fx
    goals = record.get("goals") or {}
    teams = record.get("teams") or {}
    hid, aid = (teams.get("home") or {}).get("id"), (teams.get("away") or {}).get("id")
    if goals.get("home") is None or goals.get("away") is None or not hid or not aid:
        return 0
    against = {hid: goals["away"], aid: goals["home"]}
    own = {}
    for ev in record.get("events") or []:
        if (ev.get("detail") or "") == "Own Goal" and (ev.get("player") or {}).get("id"):
            own[ev["player"]["id"]] = own.get(ev["player"]["id"], 0) + 1
    blocks = record.get("players") or []
    if not blocks:
        return 0
    pos = {r[0]: r[1] for r in c.execute("SELECT pid, pos FROM fantasy_players WHERE league=?", (lid,))}
    entries, ratings = [], {}
    for block in blocks:
        tid = (block.get("team") or {}).get("id")
        for item in block.get("players") or []:
            pid = (item.get("player") or {}).get("id")
            st = (item.get("statistics") or [{}])[0]
            if pid not in pos or tid not in against:
                continue
            entries.append((pid, tid, st))
            if _num((st.get("games") or {}).get("minutes")) > 0:
                ratings[pid] = _flt((st.get("games") or {}).get("rating"))
    bonus = _bonus(ratings)
    c.execute("DELETE FROM fantasy_points WHERE fixture=?", (str(fixture),))
    for pid, tid, st in entries:
        pts, detail = player_points(pos[pid], st, against[tid], own.get(pid, 0), bonus.get(pid, 0))
        c.execute("INSERT OR REPLACE INTO fantasy_points(league,gw,fixture,pid,team,minutes,pts,detail,live) VALUES(?,?,?,?,?,?,?,?,?)",
                  (lid, gw, str(fixture), pid, tid, detail.get("m", 0), pts, json.dumps(detail), int(live)))
    if not live:
        c.execute("UPDATE fantasy_fixtures SET done=1 WHERE fixture=?", (str(fixture),))
    return len(entries)


def live_pass(c, now, reader=None):
    """Matches of the last 4 hours: provisional points while in play, final points at full time; team scores follow."""
    ensure(c)
    if reader is None:
        import match_data
        reader = lambda fid: (match_data.read("fixtures", {"id": fid}) or [None])[0]
    n = 0
    for fid, in c.execute("SELECT fixture FROM fantasy_fixtures WHERE done=0 AND kickoff<=? AND kickoff>=?",
                          (_iso(now), _iso(now - dt.timedelta(hours=4)))).fetchall():
        rec = reader(fid)
        if not rec:
            continue
        status = ((rec.get("fixture") or {}).get("status") or {}).get("short")
        n += score_fixture(c, fid, rec, live=status in IN_PLAY)
    if n:
        lock_due(c, now)
        settle(c, now)
    return n


def score_pending(c, now, reader=None):
    """Score finished fixtures still open (kicked off more than two hours ago, within the Match Center window)."""
    ensure(c)
    if reader is None:
        import match_data
        reader = lambda fid: (match_data.read("fixtures", {"id": fid}) or [None])[0]
    n = 0
    for fid, in c.execute("SELECT fixture FROM fantasy_fixtures WHERE done=0 AND kickoff<=? AND kickoff>=?",
                          (_iso(now - dt.timedelta(hours=2)), _iso(now - dt.timedelta(days=7)))).fetchall():
        rec = reader(fid)
        if rec:
            n += score_fixture(c, fid, rec)
    return n


def _gw_player_points(c, league, gw):
    pts, mins = {}, {}
    for pid, p, m in c.execute("SELECT pid, SUM(pts), SUM(minutes) FROM fantasy_points WHERE league=? AND gw=? GROUP BY pid", (league, gw)):
        pts[pid], mins[pid] = p, m
    return pts, mins


def _gw_over(c, league, gw, now):
    _, end = gw_range(gw)
    if now >= end + dt.timedelta(hours=6):
        return True
    left = c.execute("SELECT COUNT(*) FROM fantasy_fixtures WHERE league=? AND gw=? AND done=0", (league, gw)).fetchone()[0]
    return left == 0


def team_gw_points(c, team_id, gw, pts, mins, final):
    """Points of a frozen squad: captain x2 (x3 with Triple Captain), Bench Boost, and — once the week is over —
    automatic substitutions in bench order that keep a valid formation, and the vice-captain if the captain did not play."""
    picks = c.execute("""SELECT k.pid, k.slot, k.captain, k.vice, p.pos FROM fantasy_picks k JOIN fantasy_teams t ON t.id=k.team_id
                         JOIN fantasy_players p ON p.league=t.league AND p.pid=k.pid WHERE k.team_id=? AND k.gw=? ORDER BY k.slot""",
                      (team_id, gw)).fetchall()
    if not picks:
        return 0, []
    chip = c.execute("SELECT chip FROM fantasy_scores WHERE team_id=? AND gw=?", (team_id, gw)).fetchone()
    chip = chip[0] if chip else None
    xi = [p for p in picks if p[1] <= 11]
    bench = [p for p in picks if p[1] > 11]
    played = lambda p: mins.get(p[0], 0) > 0
    if final and chip != "bb":
        for b in bench:
            out = [p for p in xi if not played(p)]
            if not out or not played(b):
                continue
            for o in out:
                trial = [p for p in xi if p is not o] + [b]
                count = {k: sum(1 for p in trial if p[4] == k) for k in SQUAD}
                if all(MIN_XI[k] <= count[k] <= MAX_XI[k] for k in SQUAD):
                    xi = trial
                    break
    counted = xi + (bench if chip == "bb" else [])
    cap = next((p for p in picks if p[2]), None)
    vice = next((p for p in picks if p[3]), None)
    mult_pid = cap[0] if cap and (played(cap) or not final) else vice[0] if vice and played(vice) else None
    factor = 3 if chip == "tc" else 2
    total, rows = 0, []
    for p in counted:
        v = pts.get(p[0], 0) * (factor if p[0] == mult_pid else 1)
        total += v
        rows.append((p[0], v))
    return total, rows


def settle(c, now):
    """Bring every locked gameweek's team scores up to date; mark a week final once its matches are all scored."""
    ensure(c)
    for lid, gw in c.execute("SELECT league, gw FROM fantasy_gws WHERE locked=1 AND final=0").fetchall():
        final = _gw_over(c, lid, gw, now)
        pts, mins = _gw_player_points(c, lid, gw)
        for tid, in c.execute("SELECT team_id FROM fantasy_scores s JOIN fantasy_teams t ON t.id=s.team_id WHERE t.league=? AND s.gw=?",
                              (lid, gw)).fetchall():
            total, _ = team_gw_points(c, tid, gw, pts, mins, final)
            c.execute("UPDATE fantasy_scores SET pts=?, final=? WHERE team_id=? AND gw=?", (total, int(final), tid, gw))
        if final:
            c.execute("UPDATE fantasy_gws SET final=1 WHERE league=? AND gw=?", (lid, gw))


# ---------------------------------------------------------------- prices move with YALLA90 managers' transfers
def update_prices(c, now):
    """Once a day: +0.1M for a player clearly bought by managers in the last 24 hours, -0.1M when clearly sold;
    at most 0.3M a week either way and never below the position's floor. Few managers -> prices hardly move."""
    ensure(c)
    day = now.date().isoformat()
    if _meta(c, "price_day") == day:
        return 0
    _meta(c, "price_day", day)
    since = _iso(now - dt.timedelta(hours=24))
    week = (now - dt.timedelta(days=7)).date().isoformat()
    moved = 0
    for lid in LEAGUES:
        teams = c.execute("SELECT COUNT(*) FROM fantasy_teams WHERE league=?", (lid,)).fetchone()[0]
        threshold = max(3, math.ceil(teams * 0.01))
        net = {}
        for o, i in c.execute("""SELECT x.out_pid, x.in_pid FROM fantasy_transfers x JOIN fantasy_teams t ON t.id=x.team_id
                                 WHERE t.league=? AND x.at>? AND x.out_pid IS NOT NULL""", (lid, since)):
            net[i] = net.get(i, 0) + 1
            net[o] = net.get(o, 0) - 1
        for pid, n in net.items():
            if abs(n) < threshold:
                continue
            row = c.execute("SELECT price, pos FROM fantasy_players WHERE league=? AND pid=?", (lid, pid)).fetchone()
            if not row:
                continue
            ref = c.execute("SELECT price FROM fantasy_prices WHERE league=? AND pid=? AND day<=? ORDER BY day DESC LIMIT 1",
                            (lid, pid, week)).fetchone()
            ref = ref[0] if ref else row[0]
            new = row[0] + (1 if n > 0 else -1)
            if abs(new - ref) > 3 or new < PRICE_RANGE[row[1]][0]:
                continue
            c.execute("UPDATE fantasy_players SET price=? WHERE league=? AND pid=?", (new, lid, pid))
            c.execute("INSERT OR REPLACE INTO fantasy_prices VALUES(?,?,?,?)", (lid, pid, day, new))
            moved += 1
    return moved


def price_changes(c, day, limit=5):
    """The real price moves of one day (UTC date, as update_prices writes them): risers and fallers with the
    price before and after and how many managers own them. Players new to the pool that day are not moves."""
    ensure(c)
    up, down = [], []
    for lid, pid, new in c.execute("SELECT league, pid, price FROM fantasy_prices WHERE day=?", (day,)).fetchall():
        prev = c.execute("SELECT price FROM fantasy_prices WHERE league=? AND pid=? AND day<? ORDER BY day DESC LIMIT 1",
                         (lid, pid, day)).fetchone()
        if not prev or prev[0] == new:
            continue
        p = c.execute("SELECT name, photo, team, team_name, pos FROM fantasy_players WHERE league=? AND pid=?", (lid, pid)).fetchone()
        if not p:
            continue
        own = ownership(c, lid).get(pid)
        row = {"pid": pid, "league": LEAGUE_NAMES.get(lid, lid), "name": p[0], "photo": p[1], "team": p[2],
               "team_name": p[3], "pos": p[4], "old": prev[0], "new": new, "owned": own}
        (up if new > prev[0] else down).append(row)
    key = lambda r: -(r["owned"] or 0)
    return {"day": day, "up": sorted(up, key=key)[:limit], "down": sorted(down, key=key)[:limit],
            "n_up": len(up), "n_down": len(down)}


# ---------------------------------------------------------------- tables, numbers and the week's best
def ownership(c, league):
    teams = c.execute("SELECT COUNT(DISTINCT s.team_id) FROM fantasy_squad s JOIN fantasy_teams t ON t.id=s.team_id WHERE t.league=?",
                      (league,)).fetchone()[0]
    if not teams:
        return {}
    return {pid: round(100.0 * n / teams, 1) for pid, n in c.execute(
        "SELECT s.pid, COUNT(*) FROM fantasy_squad s JOIN fantasy_teams t ON t.id=s.team_id WHERE t.league=? GROUP BY s.pid", (league,))}


def standings(c, league, limit=50, since_gw=None, until_gw=None):
    ensure(c)
    q = """SELECT t.id, t.name, t.user_id, t.account_created, COALESCE(SUM(s.pts - s.hits),0) total,
                  COALESCE(SUM(s.gw IS NOT NULL),0) weeks
           FROM fantasy_teams t LEFT JOIN fantasy_scores s ON s.team_id=t.id {w}
           WHERE t.league=? GROUP BY t.id HAVING weeks>0 ORDER BY total DESC, t.id LIMIT ?"""
    w, args = "", []
    if since_gw:
        w += " AND s.gw>=?"; args.append(since_gw)
    if until_gw:
        w += " AND s.gw<?"; args.append(until_gw)
    return [{"id": r[0], "name": r[1], "user_id": r[2], "account_created": r[3], "total": r[4], "weeks": r[5]}
            for r in c.execute(q.format(w=w), (*args, league, limit))]


def rank_of(c, league, team_id):
    me = c.execute("SELECT COALESCE(SUM(pts-hits),0), COUNT(*) FROM fantasy_scores WHERE team_id=?", (team_id,)).fetchone()
    if not me[1]:
        return None
    above = c.execute("""SELECT COUNT(*) FROM (SELECT t.id, SUM(s.pts-s.hits) tot FROM fantasy_teams t JOIN fantasy_scores s ON s.team_id=t.id
                         WHERE t.league=? GROUP BY t.id) WHERE tot>?""", (league, me[0])).fetchone()[0]
    return above + 1


def team_of_week(c, league, gw):
    """The best real XI of a finished week: 1 goalkeeper, 3-5 defenders, 2-5 midfielders, 1-3 forwards."""
    rows = c.execute("""SELECT f.pid, SUM(f.pts), p.pos, p.name, p.photo, p.team_name, p.team FROM fantasy_points f
                        JOIN fantasy_players p ON p.league=f.league AND p.pid=f.pid WHERE f.league=? AND f.gw=? AND f.minutes>0
                        GROUP BY f.pid ORDER BY SUM(f.pts) DESC""", (league, gw)).fetchall()
    best = {k: [r for r in rows if r[2] == k] for k in SQUAD}
    if not best["G"] or len(best["D"]) < 3 or len(best["M"]) < 2 or not best["F"]:
        return []
    xi = [best["G"][0]] + best["D"][:3] + best["M"][:2] + best["F"][:1]
    rest = sorted(best["D"][3:5] + best["M"][2:5] + best["F"][1:3], key=lambda r: -r[1])
    for r in rest:
        if len(xi) == 11:
            break
        if sum(1 for x in xi if x[2] == r[2]) < MAX_XI[r[2]]:
            xi.append(r)
    order = "GDMF"
    return [{"id": r[0], "pts": r[1], "pos": r[2], "name": r[3], "photo": r[4], "team_name": r[5], "team": r[6]} for r in sorted(xi, key=lambda r: (order.index(r[2]), -r[1]))]


def insights(c, league):
    """Real community numbers: most owned, most captained (last frozen week), most bought / sold in 7 days."""
    ensure(c)
    own = ownership(c, league)
    names = {r[0]: {"id": r[0], "name": r[1], "photo": r[2], "team_name": r[3], "pos": r[4], "price": r[5]} for r in c.execute(
        "SELECT pid,name,photo,team_name,pos,price FROM fantasy_players WHERE league=?", (league,))}
    top_own = [{**names[p], "v": v} for p, v in sorted(own.items(), key=lambda x: -x[1])[:5] if p in names]
    gw = live_gw(c, league)
    caps = []
    if gw:
        total = c.execute("""SELECT COUNT(*) FROM fantasy_picks k JOIN fantasy_teams t ON t.id=k.team_id
                             WHERE t.league=? AND k.gw=? AND k.captain=1""", (league, gw)).fetchone()[0]
        for pid, n in c.execute("""SELECT k.pid, COUNT(*) FROM fantasy_picks k JOIN fantasy_teams t ON t.id=k.team_id
                                   WHERE t.league=? AND k.gw=? AND k.captain=1 GROUP BY k.pid ORDER BY 2 DESC LIMIT 5""", (league, gw)):
            if pid in names and total:
                caps.append({**names[pid], "v": round(100.0 * n / total, 1)})
    since = _iso(dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7))
    moves = {}
    for o, i in c.execute("""SELECT x.out_pid, x.in_pid FROM fantasy_transfers x JOIN fantasy_teams t ON t.id=x.team_id
                             WHERE t.league=? AND x.at>? AND x.out_pid IS NOT NULL""", (league, since)):
        moves.setdefault(i, [0, 0])[0] += 1
        moves.setdefault(o, [0, 0])[1] += 1
    ins = [{**names[p], "v": v[0]} for p, v in sorted(moves.items(), key=lambda x: -x[1][0]) if p in names and v[0]][:5]
    outs = [{**names[p], "v": v[1]} for p, v in sorted(moves.items(), key=lambda x: -x[1][1]) if p in names and v[1]][:5]
    return {"own": top_own, "captain": caps, "in": ins, "out": outs, "gw": gw}


# ---------------------------------------------------------------- expected points (Premium; read-only use of the model)
def expected(c, league, gw, premium_predictions):
    """Expected points for the week, from YALLA90's own predictions (team goals and clean-sheet chance) and the
    player's real season share of his club's goals and minutes. The model is only read, never changed."""
    fx = c.execute("SELECT fixture, home, away FROM fantasy_fixtures WHERE league=? AND gw=?", (league, gw)).fetchall()
    if not fx:
        return {}
    team_games = {}
    for fid, h, a in fx:
        p = (premium_predictions or {}).get(str(fid)) or {}
        mk = p.get("mk") or {}
        cs = mk.get("cs") or [None, None]
        if p.get("xh") is None or p.get("xa") is None:
            continue
        team_games.setdefault(h, []).append((p["xh"], p["xa"], cs[0]))
        team_games.setdefault(a, []).append((p["xa"], p["xh"], cs[1]))
    rows = c.execute("SELECT pid, team, pos, stats FROM fantasy_players WHERE league=?", (league,)).fetchall()
    team_goals = {}
    for pid, team, pos, st in rows:
        s = json.loads(st or "{}")
        team_goals[team] = team_goals.get(team, 0) + (s.get("g") or 0)
    out = {}
    for pid, team, pos, st in rows:
        games = team_games.get(team)
        s = json.loads(st or "{}")
        if not games or not s.get("apps") or not s.get("min"):
            continue
        share_min = min(1.0, s["min"] / (s["apps"] * 90.0)) * min(1.0, s["apps"] / 5.0)
        g_share = (s.get("g") or 0) / team_goals[team] if team_goals.get(team) else 0
        a_share = (s.get("a") or 0) / max(1, team_goals.get(team) or 0)
        total = 0.0
        for xf, xa, cs in games:
            v = 2 * share_min + xf * share_min * (g_share * GOAL_PTS[pos] + a_share * 3)
            if cs is not None and CS_PTS[pos]:
                v += cs * CS_PTS[pos] * share_min
            if pos in ("G", "D"):
                v -= xa / 2 * share_min * 0.5
            total += v
        out[pid] = round(total, 1)
    return out


# ---------------------------------------------------------------- monthly Premium reward (one winner per league)
def rewards(c, now):
    """On the first day of a month: each league's best manager of the closed month gets Premium days, if the account
    is old enough and played enough weeks; a tie gets nothing. Owner switch and shared monthly cap apply."""
    import quiz, rewards_policy
    ensure(c)
    first = now.date().replace(day=1)
    if now - dt.datetime.combine(first, dt.time(), dt.timezone.utc) < dt.timedelta(hours=12):
        return 0
    prev_start = (first - dt.timedelta(days=1)).replace(day=1)
    given = 0
    for lid in LEAGUES:
        key = f"{prev_start:%Y-%m}-{lid}"
        if c.execute("SELECT 1 FROM quiz_reward_ledger WHERE kind='fantasy' AND key=?", (key,)).fetchone():
            continue
        if c.execute("SELECT 1 FROM fantasy_gws WHERE league=? AND gw>=? AND gw<? AND final=0 AND locked=1",
                     (lid, prev_start.isoformat(), first.isoformat())).fetchone():
            continue                                    # the month's last week is not settled yet
        rows = c.execute("""SELECT t.id, t.user_id, t.account_created, SUM(s.pts-s.hits) tot, COUNT(*) n FROM fantasy_scores s
                            JOIN fantasy_teams t ON t.id=s.team_id WHERE t.league=? AND s.gw>=? AND s.gw<? AND s.final=1
                            GROUP BY t.id ORDER BY tot DESC LIMIT 2""", (lid, prev_start.isoformat(), first.isoformat())).fetchall()
        if not rows or (len(rows) > 1 and rows[1][3] == rows[0][3]):
            continue
        tid, uid, created, tot, n = rows[0]
        age = now - (_parse(created) or now)
        if n < REWARD_MIN_GWS or age < dt.timedelta(days=REWARD_MIN_AGE_DAYS) or tot <= 0:
            continue
        if rewards_policy.allow(c, "fantasy", REWARD_DAYS, now) and quiz._grant(c, "fantasy", key, (uid, created), REWARD_DAYS, now):
            given += 1
    return given


# ---------------------------------------------------------------- one scheduler step
def tick(c, matches, now, reader=None):
    """Keep the game moving: fixtures/deadlines, frozen squads, points, team scores, daily prices, monthly rewards."""
    ensure(c)
    out = {}
    if _meta(c, "pool_day") != now.date().isoformat() or not c.execute("SELECT 1 FROM fantasy_players LIMIT 1").fetchone():
        out["added"] = refresh_pool(c, now)
        _meta(c, "pool_day", now.date().isoformat())
    sync_fixtures(c, matches, now)
    out["locked"] = lock_due(c, now)
    out["scored"] = score_pending(c, now, reader)
    settle(c, now)
    out["prices"] = update_prices(c, now)
    try:
        out["rewards"] = rewards(c, now)
    except Exception:
        out["rewards"] = 0
    return out


def counts(c):
    """Real totals for the managers' dashboard."""
    ensure(c)
    week = _iso(dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7))
    q = lambda sql, a=(): c.execute(sql, a).fetchone()[0] or 0
    return {"teams": q("SELECT COUNT(*) FROM fantasy_teams"),
            "teams_new": q("SELECT COUNT(*) FROM fantasy_teams WHERE created>=?", (week,)),
            "managers": q("SELECT COUNT(DISTINCT user_id||account_created) FROM fantasy_teams"),
            "multi": q("SELECT COUNT(*) FROM (SELECT user_id FROM fantasy_teams GROUP BY user_id, account_created HAVING COUNT(*)>1)"),
            "transfers": q("SELECT COUNT(*) FROM fantasy_transfers WHERE at>=? AND out_pid IS NOT NULL", (week,)),
            "players": q("SELECT COUNT(*) FROM fantasy_players")}


# ---------------------------------------------------------------- what pages show
def _manager_names(c, keys):
    import friends
    return friends._names(c, keys) if keys else {}


def _live_picks(c, team_id, league, gw):
    """The frozen squad of a week with each player's real points so far (captain multiplier applied)."""
    pts, mins = _gw_player_points(c, league, gw)
    final = bool((c.execute("SELECT final FROM fantasy_gws WHERE league=? AND gw=?", (league, gw)).fetchone() or [0])[0])
    total, counted = team_gw_points(c, team_id, gw, pts, mins, final)
    counted = dict(counted)
    rows = c.execute("""SELECT k.pid, k.slot, k.captain, k.vice, p.name, p.photo, p.team, p.team_name, p.pos FROM fantasy_picks k
                        JOIN fantasy_players p ON p.league=? AND p.pid=k.pid WHERE k.team_id=? AND k.gw=? ORDER BY k.slot""",
                     (league, team_id, gw)).fetchall()
    live = {r[0] for r in c.execute("SELECT pid FROM fantasy_points WHERE league=? AND gw=? AND live=1", (league, gw))}
    out = [{"id": r[0], "slot": r[1], "captain": bool(r[2]), "vice": bool(r[3]), "name": r[4], "photo": r[5], "team": r[6],
            "team_name": r[7], "pos": r[8], "pts": pts.get(r[0], 0), "counted": counted.get(r[0]), "played": mins.get(r[0], 0) > 0,
            "live": r[0] in live} for r in rows]
    hits = c.execute("SELECT hits, chip FROM fantasy_scores WHERE team_id=? AND gw=?", (team_id, gw)).fetchone() or (0, None)
    return {"gw": gw, "gw_no": gw_number(gw), "pts": total, "hits": hits[0], "chip": hits[1], "final": final, "picks": out,
            "live": bool(live)}


def view(c, team_id, viewer, now):
    ensure(c)
    t = _team(c, team_id)
    owner = bool(viewer) and (viewer["id"], viewer["created"]) == (t["user_id"], t["created"])
    names = _manager_names(c, [(t["user_id"], t["created"])])
    hist = [{"gw": g, "gw_no": gw_number(g), "pts": p, "hits": h, "chip": ch, "final": bool(f)} for g, p, h, ch, f in c.execute(
        "SELECT gw, pts, hits, chip, final FROM fantasy_scores WHERE team_id=? ORDER BY gw", (team_id,))]
    out = {"id": t["id"], "name": t["name"], "league": t["league"], "league_name": LEAGUE_NAMES[t["league"]],
           "manager": names.get((t["user_id"], t["created"])), "total": sum(h["pts"] - h["hits"] for h in hist),
           "rank": rank_of(c, t["league"], t["id"]), "teams": c.execute("SELECT COUNT(*) FROM fantasy_teams WHERE league=?",
                                                                       (t["league"],)).fetchone()[0],
           "history": hist, "owner": owner, "live": None}
    played = [h["gw"] for h in hist if c.execute("SELECT 1 FROM fantasy_picks WHERE team_id=? AND gw=? LIMIT 1", (team_id, h["gw"])).fetchone()]
    if played:
        out["live"] = _live_picks(c, team_id, t["league"], played[-1])
    else:          # before its first deadline the shared team shows its squad (line-up, captain, prices)
        gw, _ = open_gw(c, t["league"], now)
        out["preview"] = {"gw_no": gw_number(gw) if gw else None, "picks": [
            {k: r[k] for k in ("id", "slot", "captain", "vice", "name", "photo", "team", "team_name", "pos", "price")}
            for r in squad(c, team_id)]}
    if owner:
        gw, dl = open_gw(c, t["league"], now)
        active = t["id"] in _active_ids(c, t["user_id"], t["created"], now)
        used = chips_used(c, t["id"], _season_start(now))
        this = c.execute("SELECT chip FROM fantasy_chips WHERE team_id=? AND gw=?", (t["id"], gw or "")).fetchone()
        made = c.execute("SELECT COUNT(*) FROM fantasy_transfers WHERE team_id=? AND gw=? AND out_pid IS NOT NULL", (t["id"], gw or "")).fetchone()[0]
        first = t["first_gw"] in (None, gw)
        out.update({"squad": squad(c, t["id"]), "bank": t["bank"], "active": active, "gw": gw, "gw_no": gw_number(gw) if gw else None,
                    "deadline": _iso(dl) if dl else None, "free": None if first or (this and this[0] == "wc") else max(0, t["ft"] - made),
                    "made": made, "chip": this[0] if this else None,
                    "chips": {k: max(0, n - used.get(k, 0)) for k, n in CHIPS.items()}})
    return out


def summary(c, team_id):
    """A small public card: name, league, total, rank, last week's points (for chats and share cards)."""
    t = _team(c, team_id)
    last = c.execute("SELECT gw, pts, hits FROM fantasy_scores WHERE team_id=? ORDER BY gw DESC LIMIT 1", (team_id,)).fetchone()
    total = c.execute("SELECT COALESCE(SUM(pts-hits),0) FROM fantasy_scores WHERE team_id=?", (team_id,)).fetchone()[0]
    names = _manager_names(c, [(t["user_id"], t["created"])])
    return {"id": t["id"], "name": t["name"], "league": t["league"], "league_name": LEAGUE_NAMES[t["league"]], "total": total,
            "rank": rank_of(c, t["league"], t["id"]), "manager": names.get((t["user_id"], t["created"])),
            "gw_no": gw_number(last[0]) if last else None, "gw_pts": (last[1] - last[2]) if last else None}


def table(c, league, period="season", now=None, limit=50):
    """Public ranking: the whole season, this month, or the latest week."""
    now = now or dt.datetime.now(dt.timezone.utc)
    since = until = None
    if period == "month":
        since = gw_of(dt.datetime.combine(now.date().replace(day=1), dt.time(), dt.timezone.utc))
    elif period == "week":
        g = live_gw(c, league)
        if not g:
            return []
        since, until = g, (dt.date.fromisoformat(g) + dt.timedelta(days=1)).isoformat()
    rows = standings(c, league, limit, since, until)
    names = _manager_names(c, [(r["user_id"], r["account_created"]) for r in rows])
    out, last, place = [], None, 0
    for i, r in enumerate(rows, 1):
        if r["total"] != last:
            place, last = i, r["total"]
        out.append({"position": place, "id": r["id"], "name": r["name"], "total": r["total"],
                    "manager": names.get((r["user_id"], r["account_created"]))})
    return out


def for_members(c, members, league):
    """A friends league's members who have a team in this fantasy league, best first (real totals)."""
    if not members:
        return []
    rows = c.execute(f"""SELECT t.id, t.name, t.user_id, t.account_created, COALESCE((SELECT SUM(pts-hits) FROM fantasy_scores s WHERE s.team_id=t.id),0)
                         FROM fantasy_teams t WHERE t.league=? AND (t.user_id, t.account_created) IN (VALUES {",".join("(?,?)" for _ in members)})""",
                     (league, *[x for k in members for x in k])).fetchall()
    names = _manager_names(c, [(r[2], r[3]) for r in rows])
    rows.sort(key=lambda r: (-r[4], r[0]))
    return [{"position": i, "id": r[0], "name": r[1], "total": r[4], "manager": names.get((r[2], r[3]))} for i, r in enumerate(rows, 1)]


def promo_facts(c, now):
    """Real numbers for the daily Telegram ad: the next deadline, the latest Team of the Week's top three, totals."""
    ensure(c)
    nxt = c.execute("SELECT league, gw, deadline FROM fantasy_gws WHERE locked=0 AND deadline>? ORDER BY deadline LIMIT 1", (_iso(now),)).fetchone()
    out = {"teams": c.execute("SELECT COUNT(*) FROM fantasy_teams").fetchone()[0],
           "players": c.execute("SELECT COUNT(*) FROM fantasy_players").fetchone()[0], "deadline": None, "totw": None}
    if nxt:
        out["deadline"] = {"league": LEAGUE_NAMES[nxt[0]], "gw_no": gw_number(nxt[1]), "at": nxt[2],
                           "hours": max(0, int((_parse(nxt[2]) - now).total_seconds() // 3600))}
    best = None
    for lid in LEAGUES:
        g = c.execute("SELECT gw FROM fantasy_gws WHERE league=? AND final=1 ORDER BY gw DESC LIMIT 1", (lid,)).fetchone()
        if g:
            xi = team_of_week(c, lid, g[0])
            if xi and (best is None or g[0] > best["gw"] or (g[0] == best["gw"] and lid == "39")):
                best = {"gw": g[0], "gw_no": gw_number(g[0]), "league": LEAGUE_NAMES[lid], "top": sorted(xi, key=lambda r: -r["pts"])[:3]}
    out["totw"] = best
    out["prices"] = price_changes(c, now.date().isoformat())
    try:                                                # the ad names the monthly prize only while it can really be given
        import rewards_policy
        out["reward_days"] = REWARD_DAYS if rewards_policy.allow(c, "fantasy", REWARD_DAYS, now) else 0
    except Exception:
        out["reward_days"] = 0
    return out
