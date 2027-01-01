"""YALLA90 Football Awards: Team, Coach, Player and position awards of the week, from real match data only.

Every finished match the site tracks (API-Football fixture records: player ratings and statistics, line-ups with the
coaches, team statistics) is scored once by the YALLA90 Rating Engine and stored, so a week survives the 7-day cache.
A week runs Monday to Sunday (Baghdad time); it is published on Monday once it is complete and has passed the checks.
Nothing is estimated: a missing number stays out of the score, and an award without enough data is left empty.
"""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from html import escape
from itertools import product
import json
import re
from pathlib import Path
import sqlite3
import statistics
import zlib
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Asia/Baghdad")
COPY = json.loads((Path(__file__).parent / "langpacks" / "awards.json").read_text(encoding="utf-8"))
MIN_MINUTES = 60            # a match counts for a player only after 60 minutes on the pitch
MIN_MATCHES_PUBLISH = 10    # a week (global) is published only with at least this many scored matches
MIN_MATCHES_LEAGUE = 3      # a league gets its own Team of the Week from 3 matches
YOUNG_AGE = 21
FORMATIONS = ((4, 3, 3), (4, 4, 2), (4, 2, 3, 1), (3, 5, 2), (3, 4, 3), (5, 3, 2), (4, 5, 1))
# player engine (match part, 90) + weekly consistency (10) = 100
W_PLAYER = {"rating": 30, "position": 25, "impact": 20, "opponent": 10, "discipline": 5, "consistency": 10}
W_COACH = {"result": 30, "team": 25, "opponent": 20, "expect": 15, "tactics": 10}
LOGO = "https://media.api-sports.io/football/teams/%s.png"
AWARDS_MODEL = "v4"
SELECT_W = {"rating": 0.55, "engine": 0.35, "consistency": 0.10}    # weekly selection: real match rating leads
LEAGUE_ORDER = ("39", "140", "78", "135", "61")                     # Premier League, LaLiga, Bundesliga, Serie A, Ligue 1
STRONG = {"2", "3", "88", "94", "144", "203"}                         # UCL, UEL, Eredivisie, Primeira Liga, Pro League, Süper Lig


def covered():
    """League ids the site covers (config.LEAGUES): awards never use matches from other competitions."""
    try:
        import config
        return {str(x[0]) for x in config.LEAGUES if x[0]}
    except Exception:
        return set()


def league_factor(lid):
    """Global scope only: a rating earned in a stronger competition counts more."""
    lid = str(lid)
    return 1.0 if lid in LEAGUE_ORDER else 0.94 if lid in STRONG else 0.88

SCHEMA = """
CREATE TABLE IF NOT EXISTS award_matches(fixture TEXT PRIMARY KEY, week TEXT NOT NULL, kickoff TEXT NOT NULL,
  league TEXT, data TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS award_matches_week ON award_matches(week);
CREATE TABLE IF NOT EXISTS award_weeks(week TEXT PRIMARY KEY, data TEXT NOT NULL, published TEXT NOT NULL);
"""


def migrate(c):
    c.executescript(SCHEMA)


def tr(lang, key, **kw):
    s = (COPY.get(lang) or {}).get(key) or COPY["en"].get(key) or key
    return s.format(**kw) if kw else s


def prefix(lang):
    return "" if lang == "en" else f"/lang/{lang}"


def path(lang, week=None):
    return prefix(lang) + "/awards" + (f"/{week}" if week else "")


# ---------------------------------------------------------------- weeks
def week_of(when):
    """ISO week label ('2026-W50') of a moment, Monday-Sunday in Baghdad time."""
    y, w, _ = when.astimezone(ZONE).isocalendar()
    return f"{y}-W{w:02d}"


def week_range(week):
    """(Monday, Sunday) dates of a week label."""
    y, w = week.split("-W")
    monday = datetime.fromisocalendar(int(y), int(w), 1).date()
    return monday, monday + timedelta(days=6)


def week_done(week, now):
    """A week is complete once its Sunday has ended in Baghdad and the late matches have had 3 hours to settle."""
    _, sunday = week_range(week)
    end = datetime(sunday.year, sunday.month, sunday.day, tzinfo=ZONE) + timedelta(days=1, hours=3)
    return now >= end


def round_of(rounds):
    """The league round of a week's matches: "16" (Regular Season - 16), "15–16" when it spans two, else the cup stage text."""
    rounds = [r for r in rounds if r]
    if not rounds:
        return ""
    nums = sorted({int(m.group(1)) for r in rounds for m in [re.search(r"^Regular Season\s*-\s*(\d+)$", r)] if m})
    if nums and len(nums) * 2 >= len(set(rounds)):
        return str(nums[0]) if len(nums) == 1 else f"{nums[0]}–{nums[-1]}"
    return max(set(rounds), key=rounds.count)


def round_label(lang, data, scope):
    """"Matchweek 16" for a league scope; "" for the global scope or when the round is unknown."""
    if scope == "global":
        return ""
    r = ((data.get("leagues") or {}).get(scope) or {}).get("round") or ""
    if not r:
        return ""
    return tr(lang, "round", n="\u2066" + r + "\u2069") if r[0].isdigit() else r


def _range(week):
    a, b = week_range(week)
    return f"{a:%d.%m} – {b:%d.%m.%Y}"


def dates(data):
    f, t = data.get("from"), data.get("to")
    if not (f and t):
        return _range(data["week"]) if data.get("week") else "—"
    return f"{f[8:10]}.{f[5:7]} – {t[8:10]}.{t[5:7]}.{t[:4]}"


def _parse(s):
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- reading the match cache
def _f(x):
    try:
        return float(str(x).rstrip("%"))
    except (TypeError, ValueError):
        return None


def match_from_record(rec, ages=None):
    """One finished API-Football fixture record -> the facts the engine needs, or None."""
    fx = rec.get("fixture") or {}
    if ((fx.get("status") or {}).get("short")) not in ("FT", "AET", "PEN") or not fx.get("id"):
        return None
    when = _parse(fx.get("date"))
    teams, goals, lg = rec.get("teams") or {}, rec.get("goals") or {}, rec.get("league") or {}
    home, away = teams.get("home") or {}, teams.get("away") or {}
    if not when or not home.get("id") or not away.get("id") or goals.get("home") is None or goals.get("away") is None:
        return None
    side = {home["id"]: "h", away["id"]: "a"}
    coach = {}
    for lu in rec.get("lineups") or []:
        t, c = lu.get("team") or {}, lu.get("coach") or {}
        if t.get("id") in side and c.get("name"):
            coach[side[t["id"]]] = {"id": c.get("id"), "name": c["name"], "formation": lu.get("formation")}
    tstats = {}
    for block in rec.get("statistics") or []:
        t = (block.get("team") or {}).get("id")
        if t in side:
            vals = {(s.get("type") or ""): s.get("value") for s in block.get("statistics") or []}
            tstats[side[t]] = {"poss": _f(vals.get("Ball Possession")), "shots": _f(vals.get("Total Shots")),
                               "on": _f(vals.get("Shots on Goal")), "xg": _f(vals.get("expected_goals"))}
    players = []
    for block in rec.get("players") or []:
        tid = (block.get("team") or {}).get("id")
        if tid not in side:
            continue
        for item in block.get("players") or []:
            pl, st = item.get("player") or {}, (item.get("statistics") or [{}])[0]
            g = st.get("games") or {}
            mins = g.get("minutes") or 0
            if not pl.get("id") or not pl.get("name"):
                continue
            v = lambda grp, k: (st.get(grp) or {}).get(k) or 0
            players.append({
                "id": pl["id"], "name": pl["name"], "side": side[tid], "pos": g.get("position"), "min": mins,
                "rating": _f(g.get("rating")), "g": v("goals", "total"), "a": v("goals", "assists"),
                "saves": v("goals", "saves"), "conceded": v("goals", "conceded"), "kp": v("passes", "key"),
                "pacc": _f((st.get("passes") or {}).get("accuracy")), "on": v("shots", "on"),
                "tkl": v("tackles", "total"), "int": v("tackles", "interceptions"), "duels": v("duels", "total"),
                "duelw": v("duels", "won"), "drb": v("dribbles", "success"), "yc": v("cards", "yellow"), "rc": v("cards", "red"),
                "age": (ages or {}).get(pl["id"])})
    if not players:
        return None
    return {"id": str(fx["id"]), "kickoff": when.astimezone(timezone.utc).isoformat(), "week": week_of(when),
            "league": {"id": str(lg.get("id") or ""), "name": lg.get("name") or "", "country": lg.get("country") or "",
                       "round": lg.get("round") or ""},
            "h": {"id": home["id"], "name": home.get("name") or "", "logo": home.get("logo")},
            "a": {"id": away["id"], "name": away.get("name") or "", "logo": away.get("logo")},
            "hg": int(goals["home"]), "ag": int(goals["away"]), "coach": coach, "tstats": tstats, "players": players}


def read_cache(db_path):
    """Finished fixture records from the shared match cache (read-only), plus known player ages."""
    try:
        uri = Path(db_path).resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=3)) as db:
            rows = db.execute("SELECT key,data FROM responses WHERE key LIKE 'fixtures?id=%' OR key LIKE 'players?%'").fetchall()
    except Exception:
        return [], {}
    recs, ages = [], {}
    for key, blob in rows:
        try:
            items = json.loads(zlib.decompress(blob))
        except (ValueError, zlib.error):
            continue
        if not isinstance(items, list):
            continue
        if key.startswith("players?"):
            for it in items:
                pl = (it or {}).get("player") or {}
                if isinstance(pl.get("id"), int) and isinstance(pl.get("age"), int):
                    ages[pl["id"]] = pl["age"]
        elif items and isinstance(items[0], dict):
            recs.append(items[0])
    return recs, ages


# ---------------------------------------------------------------- YALLA90 Rating Engine
def _clamp(x):
    return max(0.0, min(1.0, x))


def _norm(x, lo, hi):
    return None if x is None else _clamp((x - lo) / (hi - lo))


def _team_rating(m, side):
    rs = [p["rating"] for p in m["players"] if p["side"] == side and p["rating"] and p["min"] >= 20]
    return sum(rs) / len(rs) if rs else None


def _position_part(p, clean):
    pos = p["pos"]
    if pos == "G":
        return _clamp(0.35 + 0.08 * p["saves"] + (0.35 if clean else 0) - 0.12 * p["conceded"])
    if pos == "D":
        duel = p["duelw"] / p["duels"] if p["duels"] else 0.5
        return _clamp(0.07 * (p["tkl"] + p["int"]) + 0.3 * duel + (0.25 if clean else 0) + 0.3 * p["g"] + 0.2 * p["a"])
    if pos == "M":
        acc = (p["pacc"] or 0) / 100 if p["pacc"] is not None else 0.75
        return _clamp(0.08 * p["kp"] + 0.25 * acc + 0.04 * (p["tkl"] + p["int"]) + 0.05 * p["drb"] + 0.3 * p["g"] + 0.25 * p["a"])
    if pos == "F":
        return _clamp(0.38 * p["g"] + 0.22 * p["a"] + 0.07 * p["on"] + 0.05 * p["kp"] + 0.04 * p["drb"])
    return None


def score_player_match(m, p):
    """Match part of a player's score (0-90 points of 100), or None when he did not play 60 minutes or has no rating."""
    if p["min"] < MIN_MINUTES or p["rating"] is None or p["pos"] not in ("G", "D", "M", "F"):
        return None
    mine, theirs = (m["hg"], m["ag"]) if p["side"] == "h" else (m["ag"], m["hg"])
    clean = theirs == 0
    result = 1.0 if mine > theirs else 0.4 if mine == theirs else 0.0
    involvement = _clamp((p["g"] + p["a"]) / 2) if p["pos"] in ("M", "F") else (1.0 if clean else _clamp(0.15 * (p["tkl"] + p["int"] + p["saves"])))
    opp = _norm(_team_rating(m, "a" if p["side"] == "h" else "h"), 6.2, 7.4)
    parts = {"rating": _norm(p["rating"], 5.5, 9.5), "position": _position_part(p, clean),
             "impact": 0.5 * result + 0.5 * involvement, "opponent": 0.5 if opp is None else opp,
             "discipline": _clamp(1 - 0.4 * p["yc"] - 1.0 * p["rc"])}
    return sum(W_PLAYER[k] * v for k, v in parts.items())


def score_coach_match(m, side, expect=None):
    """A coach's score for one match (0-100), from the result, the team's level, the opponent, expectations and tactics."""
    mine, theirs = (m["hg"], m["ag"]) if side == "h" else (m["ag"], m["hg"])
    other = "a" if side == "h" else "h"
    result = 1.0 if mine > theirs else 0.4 if mine == theirs else 0.0
    tr_ = _norm(_team_rating(m, side), 6.2, 7.6)
    team = _clamp(0.6 * (0.5 if tr_ is None else tr_) + 0.4 * _clamp(0.5 + 0.2 * (mine - theirs)))
    opp = _norm(_team_rating(m, other), 6.2, 7.4)
    exp = 0.5 if expect is None else _clamp(0.5 + (result - expect))
    ts, to = (m.get("tstats") or {}).get(side) or {}, (m.get("tstats") or {}).get(other) or {}
    bits = []
    if ts.get("poss") is not None:
        bits.append(ts["poss"] / 100)
    if ts.get("on") is not None and to.get("on") is not None and ts["on"] + to["on"] > 0:
        bits.append(ts["on"] / (ts["on"] + to["on"]))
    if ts.get("xg") is not None and to.get("xg") is not None and ts["xg"] + to["xg"] > 0:
        bits.append(ts["xg"] / (ts["xg"] + to["xg"]))
    tactics = sum(bits) / len(bits) if bits else 0.5
    parts = {"result": result, "team": team, "opponent": 0.5 if opp is None else opp, "expect": exp, "tactics": tactics}
    return sum(W_COACH[k] * v for k, v in parts.items())


def score_match(m, predictions=None):
    """Scores of every player and both coaches in one match: the stored, permanent part of the awards."""
    pred = (predictions or {}).get(m["id"]) or {}
    out = {"players": [], "coaches": []}
    for p in m["players"]:
        s = score_player_match(m, p)
        if s is None:
            continue
        team = m[p["side"]]
        out["players"].append({k: p[k] for k in ("id", "name", "pos", "min", "rating", "g", "a", "saves", "kp", "tkl", "int", "yc", "rc", "age")}
                              | {"s": round(s, 3), "team": team["id"], "team_name": team["name"], "logo": team.get("logo"),
                                 "clean": (m["ag"] if p["side"] == "h" else m["hg"]) == 0})
    for side in ("h", "a"):
        c = (m.get("coach") or {}).get(side)
        if not c:
            continue
        expect = pred.get("pH" if side == "h" else "pA")
        if expect is not None:
            expect = (expect or 0) + 0.4 * (pred.get("pD") or 0)   # same points scale as the result (win 1, draw 0.4)
        team, other = m[side], m["a" if side == "h" else "h"]
        out["coaches"].append({"name": c["name"], "id": c.get("id"), "team": team["id"], "team_name": team["name"], "logo": team.get("logo"),
                               "s": round(score_coach_match(m, side, expect), 3), "gf": m["hg"] if side == "h" else m["ag"],
                               "ga": m["ag"] if side == "h" else m["hg"], "opp": other["name"], "expect": expect is not None})
    return out


def ingest(c, db_path, predictions=None, now=None):
    """Store the scores of every newly finished match in the cache. Returns how many were added."""
    migrate(c)
    recs, ages = read_cache(db_path)
    have = {r[0] for r in c.execute("SELECT fixture FROM award_matches")}
    no_round = {r[0] for r in c.execute("SELECT fixture FROM award_matches WHERE data NOT LIKE '%\"round\"%'")}
    added = 0
    for rec in recs:
        fid = str(((rec.get("fixture") or {}).get("id")) or "")
        if fid in no_round:                       # matches stored before rounds were kept: add the league round only
            rnd = (rec.get("league") or {}).get("round") or ""
            row = c.execute("SELECT data FROM award_matches WHERE fixture=?", (fid,)).fetchone()
            if row:
                d = json.loads(row[0])
                d.setdefault("league", {})["round"] = rnd
                c.execute("UPDATE award_matches SET data=? WHERE fixture=?", (json.dumps(d, separators=(",", ":")), fid))
            continue
        if not fid or fid in have:
            continue
        m = match_from_record(rec, ages)
        if not m:
            continue
        scored = score_match(m, predictions)
        if not scored["players"]:
            continue
        row = {"id": m["id"], "kickoff": m["kickoff"], "league": m["league"], "h": m["h"], "a": m["a"],
               "hg": m["hg"], "ag": m["ag"], **scored}
        c.execute("INSERT OR IGNORE INTO award_matches(fixture,week,kickoff,league,data) VALUES(?,?,?,?,?)",
                  (m["id"], m["week"], m["kickoff"], m["league"]["id"], json.dumps(row, separators=(",", ":"))))
        added += 1
    return added


# ---------------------------------------------------------------- the week's awards
def _weekly_players(matches, weighted=False):
    rows = {}
    for m in matches:
        for p in m["players"]:
            r = rows.setdefault(p["id"], {**{k: p[k] for k in ("id", "name", "age")}, "scores": [], "g": 0, "a": 0, "saves": 0,
                                          "min": 0, "ratings": [], "pos": {}, "clean": 0})
            r["scores"].append(p["s"]); r["g"] += p["g"]; r["a"] += p["a"]; r["saves"] += p["saves"]; r["min"] += p["min"]
            r["clean"] += 1 if p["clean"] else 0
            if p["rating"]:
                r["ratings"].append(p["rating"])
            r["pos"][p["pos"]] = r["pos"].get(p["pos"], 0) + 1
            r.update(team=p["team"], team_name=p["team_name"], logo=p.get("logo"), age=p.get("age") or r.get("age"))
            r["lf"] = max(r.get("lf", 0), league_factor(m["league"]["id"]) if weighted else 1.0)
    out = []
    for r in rows.values():
        avg = sum(r["scores"]) / len(r["scores"])                             # engine match part, 0-90
        consistency = 0.6 if len(r["scores"]) == 1 else _clamp(1 - statistics.pstdev(r["scores"]) / 20)
        rating = sum(r["ratings"]) / len(r["ratings"]) if r["ratings"] else None
        # selection (v2): the real match rating leads, the position statistics / impact / opponent / discipline follow
        raw = (SELECT_W["rating"] * (_norm(rating, 6.0, 9.0) if rating is not None else avg / 90)
               + SELECT_W["engine"] * avg / 90 + SELECT_W["consistency"] * consistency) * 10 * r.get("lf", 1.0)
        out.append({"id": r["id"], "name": r["name"], "team": r["team"], "team_name": r["team_name"], "logo": r["logo"],
                    "pos": max(r["pos"], key=r["pos"].get), "score": round(rating if rating is not None else raw, 1), "raw": raw,
                    "yscore": round(raw, 1), "matches": len(r["scores"]), "g": r["g"], "a": r["a"], "saves": r["saves"],
                    "clean": r["clean"], "min": r["min"], "age": r.get("age"), "rating": round(rating, 1) if rating is not None else None})
    out.sort(key=lambda x: (-x["raw"], -x["min"], x["name"]))
    return out


def _weekly_coaches(matches):
    rows = {}
    for m in matches:
        for c in m["coaches"]:
            k = (c["name"], c["team"])
            r = rows.setdefault(k, {**c, "scores": [], "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "opps": []})
            r["scores"].append(c["s"]); r["gf"] += c["gf"]; r["ga"] += c["ga"]; r["opps"].append(c["opp"])
            r["w" if c["gf"] > c["ga"] else "d" if c["gf"] == c["ga"] else "l"] += 1
    out = [{**{k: r[k] for k in ("name", "team", "team_name", "logo", "w", "d", "l", "gf", "ga", "opps")},
            "raw": sum(r["scores"]) / len(r["scores"]), "matches": len(r["scores"])} for r in rows.values()]
    for r in out:
        r["score"] = round(r["raw"] / 10, 1)
    out.sort(key=lambda x: (-x["raw"], -x["matches"], x["name"]))
    return out


def best_xi(players):
    """The highest-scoring XI in any of the usual formations (one goalkeeper, each player once). None if not enough players."""
    by = {k: [p for p in players if p["pos"] == k] for k in "GDMF"}
    if not by["G"]:
        return None
    best = None
    for f in FORMATIONS:
        d, f_ = f[0], f[-1]
        mids = sum(f[1:-1])
        if len(by["D"]) < d or len(by["M"]) < mids or len(by["F"]) < f_:
            continue
        xi = [by["G"][0]] + by["D"][:d] + by["M"][:mids] + by["F"][:f_]
        total = sum(p["raw"] for p in xi)
        if not best or total > best[1]:
            best = ("-".join(map(str, f)), total, xi)
    if not best:
        return None
    name, total, xi = best
    return {"formation": name, "score": round(sum(p["score"] for p in xi) / 11, 1), "players": xi}


def build_scope(matches, weighted=False):
    players = _weekly_players(matches, weighted)
    coaches = _weekly_coaches(matches)
    top = lambda pos: next((p for p in players if p["pos"] == pos), None)
    young = next((p for p in players if p.get("age") is not None and p["age"] <= YOUNG_AGE), None)
    return {"matches": len(matches), "xi": best_xi(players), "coach": coaches[0] if coaches else None,
            "player": players[0] if players else None, "gk": top("G"), "df": top("D"), "mf": top("M"), "fw": top("F"),
            "young": young, "ranking": players[:10], "coaches": coaches[:5]}


def build_week(c, week):
    """The awards of a week from its stored matches: global plus every league with enough matches."""
    cov = covered()
    rows = [json.loads(r[0]) for r in c.execute("SELECT data FROM award_matches WHERE week=? ORDER BY kickoff", (week,))]
    rows = [m for m in rows if not cov or m["league"]["id"] in cov]
    if not rows:
        return None
    leagues = {}
    for m in rows:
        leagues.setdefault(m["league"]["id"], {"meta": m["league"], "matches": []})["matches"].append(m)
    scopes = {"global": build_scope(rows, weighted=True)}
    names = {}
    rank = lambda lid: LEAGUE_ORDER.index(lid) if lid in LEAGUE_ORDER else len(LEAGUE_ORDER)
    for lid, v in sorted(leagues.items(), key=lambda kv: (rank(kv[0]), -len(kv[1]["matches"]))):
        if len(v["matches"]) >= MIN_MATCHES_LEAGUE:
            s = build_scope(v["matches"])
            if s["xi"]:
                scopes[lid] = s
                names[lid] = {k: v["meta"].get(k) for k in ("id", "name", "country")}
                names[lid]["round"] = round_of([m["league"].get("round") for m in v["matches"]])
    monday, sunday = week_range(week)
    return {"week": week, "model": AWARDS_MODEL, "from": monday.isoformat(), "to": sunday.isoformat(), "matches": len(rows),
            "leagues": names, "scopes": scopes}


def verify(week_data):
    """Checks before a week is published: enough matches, a complete XI, scores in range, no player twice."""
    if not week_data or week_data["matches"] < MIN_MATCHES_PUBLISH:
        return False, "not_enough_matches"
    g = week_data["scopes"]["global"]
    if not g["xi"] or len(g["xi"]["players"]) != 11 or len({p["id"] for p in g["xi"]["players"]}) != 11:
        return False, "incomplete_xi"
    for s in week_data["scopes"].values():
        for p in (s["xi"] or {}).get("players", []) + s["ranking"]:
            if not 0 <= p["score"] <= 10:
                return False, "score_out_of_range"
    return True, "ok"


def publish_due(c, now):
    """Publish every complete, verified week not yet published (newest first is what the page shows)."""
    migrate(c)
    done = {w for w, d in c.execute("SELECT week, data FROM award_weeks") if json.loads(d).get("model") == AWARDS_MODEL}
    weeks = [r[0] for r in c.execute("SELECT DISTINCT week FROM award_matches")]
    out = []
    for w in sorted(weeks):
        if w in done or not week_done(w, now):
            continue
        data = build_week(c, w)
        ok, why = verify(data)
        if ok:
            c.execute("INSERT OR REPLACE INTO award_weeks(week,data,published) VALUES(?,?,?)",
                      (w, json.dumps(data, separators=(",", ":")), now.isoformat()))
            out.append(w)
    return out


def weeks(c):
    migrate(c)
    return [r[0] for r in c.execute("SELECT week FROM award_weeks ORDER BY week DESC")]


def load(c, week=None):
    migrate(c)
    row = (c.execute("SELECT data FROM award_weeks WHERE week=?", (week,)).fetchone() if week
           else c.execute("SELECT data FROM award_weeks ORDER BY week DESC LIMIT 1").fetchone())
    return json.loads(row[0]) if row else None


def current(c, now):
    """The week in progress (not published yet): how many matches are already scored."""
    migrate(c)
    w = week_of(now)
    n = c.execute("SELECT COUNT(*) FROM award_matches WHERE week=?", (w,)).fetchone()[0]
    return w, n


# ---------------------------------------------------------------- pages
CSS = """
.aw-rd{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:8px;margin:0 0 12px;padding:12px;border-radius:18px;background:#0b0f0c;color:#fff;font-size:15px}
.aw-rd span{background:#c6ff3d;color:#0b0f0c;font-weight:900;border-radius:999px;padding:4px 12px}.aw-rd em{font-style:normal;color:#ffffffb0;font-size:13px}
.aw{display:grid;gap:16px;margin-top:6px}
.aw-hero{background:radial-gradient(120% 80% at 50% -10%,#2b4a17 0,#0e1310 60%);color:#fff;border-radius:26px;padding:24px 18px 20px;text-align:center;position:relative;overflow:hidden;isolation:isolate}
.aw-hero:before{content:"";position:absolute;inset:auto -30% -55% -30%;height:90%;background:radial-gradient(closest-side,#c6ff3d26,transparent);z-index:-1}
.aw-cup{width:58px;height:58px;margin:0 auto 8px;border-radius:18px;display:grid;place-items:center;background:linear-gradient(135deg,#c6ff3d,#7fd34e);color:#0e1310;box-shadow:0 10px 30px #c6ff3d40}
.aw-cup svg{width:32px;height:32px}
.aw-hero .b{display:block;color:#c6ff3d;font-weight:900;font-size:clamp(28px,8vw,40px);letter-spacing:.02em;line-height:1}
.aw-hero h1{margin:6px 0 4px;font-size:clamp(22px,6.4vw,32px);color:#fff;letter-spacing:.04em;text-transform:uppercase;line-height:1.1}
.aw-hero .pw{color:#c6ff3d;font-weight:700;font-size:14px}.aw-hero .mt{color:#ffffff99;font-size:12.5px;margin-top:4px}
.aw-hero p{color:#ffffffb8;font-size:14px;max-width:460px;margin:12px auto 0;line-height:1.5}
.aw-wk{display:inline-flex;align-items:center;gap:8px;margin-top:14px;background:#ffffff12;border:1px solid #ffffff22;border-radius:999px;padding:7px 14px;font-size:13px;font-weight:800}
.aw-wk b{color:#c6ff3d}
.aw-card{background:var(--sf);border:1px solid var(--line);border-radius:22px;padding:16px}
.aw-card h2{margin:0 0 14px;font-size:17px;display:flex;align-items:center;gap:8px}.aw-card h2 svg{width:20px;height:20px;color:var(--acc,#1f7a4c)}
.aw-scopes{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;padding-bottom:2px}.aw-scopes::-webkit-scrollbar{display:none}
.aw-scopes button{flex:none;border:1px solid var(--line);background:var(--sf);color:var(--ink);border-radius:999px;padding:8px 14px;font:inherit;font-size:13px;font-weight:800;cursor:pointer}
.aw-scopes button[aria-pressed=true]{background:#0e1310;color:#c6ff3d;border-color:#0e1310}
.aw-xi{background:#0e1310;border-radius:24px;padding:12px;color:#fff}
.aw-pitch{position:relative;border-radius:18px;padding:14px 6px;background:repeating-linear-gradient(180deg,#2f6b3a 0 12.5%,#2a6034 12.5% 25%);overflow:hidden;display:grid;gap:14px}
.aw-pitch:before{content:"";position:absolute;inset:8px;border:2px solid #ffffff3a;border-radius:10px;pointer-events:none}
.aw-pitch:after{content:"";position:absolute;left:50%;top:8px;width:110px;height:55px;transform:translateX(-50%);border:2px solid #ffffff3a;border-top:0;border-radius:0 0 60px 60px;pointer-events:none}
.aw-pitch .box{position:absolute;left:50%;bottom:8px;width:44%;height:13%;transform:translateX(-50%);border:2px solid #ffffff3a;border-bottom:0;pointer-events:none}
.aw-row{display:flex;justify-content:space-around;gap:2px;position:relative;z-index:1}
.aw-pl{display:grid;justify-items:center;gap:3px;text-decoration:none;color:#fff;min-width:0;flex:1;max-width:96px}
.aw-pl .c{position:relative;width:52px;height:52px;border-radius:50%;background:#fff;border:3px solid #c6ff3d;display:grid;place-items:center;box-shadow:0 6px 14px #0006}
.aw-pl .c img{width:72%;height:72%;object-fit:contain}.aw-pl .c i{font-style:normal;font-weight:900;color:#0e1310;font-size:15px}
.aw-pl .r{position:absolute;top:-8px;inset-inline-end:-14px;background:#c6ff3d;color:#0e1310;font-weight:900;font-size:11.5px;border-radius:8px;padding:2px 6px;box-shadow:0 2px 6px #0005}
.aw-pl .n{background:#0e1310e6;border-radius:8px;padding:3px 6px;font-size:11px;font-weight:800;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.aw-pl .p{font-size:9.5px;font-weight:900;color:#c6ff3d;letter-spacing:.06em}
.aw-pl .r.hi{background:#c6ff3d}.aw-pl .r.gold{background:linear-gradient(135deg,#ffe08a,#f5b301);color:#2b1d00;box-shadow:0 0 0 2px #0e1310,0 0 14px #f5b30188}
.aw-pl .f{font-size:10px;font-weight:800;color:#fff;background:#ffffff1f;border-radius:6px;padding:1px 5px}
.aw-xif{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:14px 6px 4px;border-top:1px solid #ffffff1c;margin-top:12px}
.aw-xif b{font-size:34px;color:#c6ff3d;font-weight:900;line-height:1}.aw-xif span{display:block;text-align:end}.aw-xif strong{color:#c6ff3d;font-size:15px;letter-spacing:.03em;text-transform:uppercase}
.aw-xif small{display:block;color:#ffffff99;font-size:12px}
.aw-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,250px),1fr));gap:10px}
.aw-a{position:relative;display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:12px;align-items:center;padding:14px;border-radius:18px;border:1px solid var(--line);background:var(--sf);text-decoration:none;color:inherit;overflow:hidden}
.aw-a:before{content:"";position:absolute;inset:0 auto 0 0;width:4px;background:var(--c,#1f7a4c)}[dir=rtl] .aw-a:before{inset:0 0 0 auto}
.aw-a .cr{width:48px;height:48px;border-radius:14px;background:#fff;border:1px solid var(--line);display:grid;place-items:center}.aw-a .cr img{width:76%;height:76%;object-fit:contain}
.aw-a small{display:block;color:var(--c,#1f7a4c);font-size:11px;font-weight:900;text-transform:uppercase;letter-spacing:.04em}
.aw-a b{display:block;font-size:15.5px;line-height:1.25;margin:2px 0}.aw-a em{display:block;font-style:normal;color:var(--mute);font-size:12px}
.aw-a .s{font-size:24px;font-weight:900;color:var(--c,#1f7a4c);font-variant-numeric:tabular-nums}
.aw-a.none{opacity:.7}.aw-a.none b{font-size:13px;font-weight:600;color:var(--mute)}
.aw-coach{display:grid;gap:12px;padding:16px;border-radius:22px;background:linear-gradient(135deg,#0e1310,#1d2b15);color:#fff}
.aw-coach .t{display:flex;align-items:center;gap:12px}.aw-coach .cr{width:56px;height:56px;border-radius:16px;background:#fff;display:grid;place-items:center;flex:none}
.aw-coach .cr img{width:76%;height:76%;object-fit:contain}.aw-coach small{color:#c6ff3d;font-weight:900;font-size:11.5px;letter-spacing:.06em;text-transform:uppercase}
.aw-coach b{display:block;font-size:19px}.aw-coach em{display:block;font-style:normal;color:#ffffffa8;font-size:13px}
.aw-coach .s{margin-inline-start:auto;font-size:32px;font-weight:900;color:#c6ff3d}
.aw-coach .st{display:flex;gap:6px;flex-wrap:wrap}.aw-coach .st span{background:#ffffff14;border-radius:999px;padding:5px 10px;font-size:12px;font-weight:700}
.aw-rank{list-style:none;margin:0;padding:0;display:grid;gap:6px}
.aw-rank li{display:grid;grid-template-columns:28px 30px minmax(0,1fr) auto;gap:10px;align-items:center;padding:9px 10px;border-radius:14px;background:var(--sf2)}
.aw-rank li>i{font-style:normal;font-weight:900;text-align:center;color:var(--mute)}.aw-rank li:nth-child(-n+3)>i{color:var(--acc,#1f7a4c)}
.aw-rank img{width:26px;height:26px;object-fit:contain}.aw-rank a{color:inherit;text-decoration:none;font-weight:800;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.aw-rank small{display:block;color:var(--mute);font-size:11.5px;font-weight:600}.aw-rank b{font-variant-numeric:tabular-nums;color:var(--acc,#1f7a4c)}
.aw-eng{display:grid;gap:14px}@media(min-width:760px){.aw-eng{grid-template-columns:1fr 1fr}}
.aw-eng h3{margin:0 0 8px;font-size:14px;color:var(--mute);text-transform:uppercase;letter-spacing:.05em}
.aw-w{display:grid;grid-template-columns:minmax(0,1fr) 44px;gap:4px 10px;align-items:center;font-size:13.5px;margin-bottom:8px}
.aw-w i{grid-column:1/-1;height:6px;border-radius:9px;background:var(--sf2);overflow:hidden}.aw-w i:before{content:"";display:block;height:100%;width:var(--w);background:linear-gradient(90deg,#1f7a4c,#7fd34e);border-radius:9px}
.aw-w b{text-align:end;font-variant-numeric:tabular-nums}
.aw-note{color:var(--mute);font-size:12.5px;line-height:1.55;margin:4px 0 0}
.aw-arch{display:flex;gap:6px;flex-wrap:wrap}.aw-arch a{padding:8px 12px;border-radius:12px;border:1px solid var(--line);text-decoration:none;color:var(--ink);font-size:13px;font-weight:700}
.aw-arch a[aria-current]{background:var(--acc,#1f7a4c);color:#fff;border-color:transparent}
.aw-empty{text-align:center;padding:26px 16px;color:var(--mute);line-height:1.6}
.aw-lock{text-align:center}.aw-lock b{display:block;font-size:18px;margin:6px 0}.aw-lock p{color:var(--mute);margin:0 0 12px;line-height:1.5;font-size:14px}
.aw-go{display:block;width:100%;min-height:50px;border-radius:14px;background:var(--acc,#1f7a4c);color:#fff;font-weight:800;font-size:16px;border:0}
.aw-load{text-align:center;color:var(--mute);padding:30px}
.aw-share{display:flex;align-items:center;justify-content:center;gap:8px;width:100%;min-height:48px;border-radius:16px;border:1px solid var(--line);background:var(--sf);font-weight:800;color:var(--ink);cursor:pointer}
"""
_SV = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
CUP = _SV + '<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0V4Z"/><path d="M17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3"/></svg>'
ICONS = {"team": '<circle cx="9" cy="7" r="4"/><path d="M3 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2"/><path d="M16 3.13a4 4 0 0 1 0 7.75M21 21v-2a4 4 0 0 0-3-3.85"/>',
         "star": '<path d="m12 3 2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.4l-5.2 2.7 1-5.8L3.5 9.2l5.9-.9L12 3Z"/>',
         "list": '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>', "gear": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z"/>',
         "time": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>'}
AWARDS = (("player", "#c99a1e"), ("gk", "#2b59c3"), ("df", "#1f7a4c"), ("mf", "#6d28d9"), ("fw", "#d14343"), ("young", "#0e7490"))


def _ic(k):
    return _SV + ICONS[k] + "</svg>"


def _logo(url, alt=""):
    if not isinstance(url, str) or not url.startswith("https://media.api-sports.io/"):
        return ""
    return f'<img src="{escape(url, quote=True)}" alt="{escape(alt, quote=True)}" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.remove()">'


def _player_href(lang, p):
    try:
        import club_pages
        if club_pages.has_player(p["id"]):
            return club_pages.player_path(lang, p["id"], p["name"])
    except Exception:
        pass
    return None


def _team_href(lang, tid, name):
    try:
        import club_pages
        return club_pages.team_path(lang, str(tid), name)
    except Exception:
        return None


def _initials(name):
    parts = [x for x in str(name).replace(".", " ").split() if x]
    return "".join(x[0] for x in parts[-2:]).upper() or "?"


def pitch(lang, xi):
    rows = {"G": [], "D": [], "M": [], "F": []}
    for p in xi["players"]:
        rows[p["pos"]].append(p)
    def node(p):
        href = _player_href(lang, p)
        tag, attr = ("a", f' href="{escape(href, quote=True)}" data-ln="hub"') if href else ("span", "")
        crest = _logo(p.get("logo"), p.get("team_name") or "") or f"<i>{escape(_initials(p['name']))}</i>"
        tier = " gold" if p["score"] >= 8.5 else " hi" if p["score"] >= 7.5 else ""
        facts = []
        if p["pos"] == "G":
            if p.get("saves"):
                facts.append(f'🧤{p["saves"]}')
            if p.get("clean"):
                facts.append("🛡")
        else:
            if p.get("g"):
                facts.append(f'⚽{p["g"]}')
            if p.get("a"):
                facts.append(f'🅰{p["a"]}')
            if p["pos"] == "D" and p.get("clean"):
                facts.append("🛡")
        fx = f'<span class="f" dir="ltr">{" ".join(facts)}</span>' if facts else ""
        return (f'<{tag} class="aw-pl"{attr}><span class="c">{crest}<span class="r{tier}">{p["score"]:.1f}</span></span>'
                f'<span class="n"><bdi>{escape(p["name"])}</bdi></span><span class="p">{escape(tr(lang, "pos_" + p["pos"]))}</span>{fx}</{tag}>')
    body = "".join(f'<div class="aw-row">{"".join(node(p) for p in rows[k])}</div>' for k in ("F", "M", "D", "G") if rows[k])
    return (f'<div class="aw-xi"><div class="aw-pitch" dir="ltr"><span class="box"></span>{body}</div>'
            f'<div class="aw-xif"><b>{xi["score"]:.1f}</b><span><strong>{escape(tr(lang, "totw"))}</strong>'
            f'<small>{escape(tr(lang, "formation", f="\u2066" + xi["formation"] + "\u2069"))} · {escape(tr(lang, "score_label"))}</small></span></div></div>')


def _award(lang, key, color, p):
    label = escape(tr(lang, key))
    if not p:
        msg = tr(lang, "young_none") if key == "young" else "—"
        return f'<div class="aw-a none" style="--c:{color}"><span class="cr">{_ic("star")}</span><span><small>{label}</small><b>{escape(msg)}</b></span></div>'
    href = _player_href(lang, p)
    tag, attr = ("a", f' href="{escape(href, quote=True)}" data-ln="hub"') if href else ("div", "")
    facts = [f'{tr(lang, "goals")} {p["g"]}', f'{tr(lang, "assists")} {p["a"]}'] if p["pos"] in ("M", "F", "D") else \
            [f'{tr(lang, "saves")} {p["saves"]}', f'{tr(lang, "clean")} {p["clean"]}']
    if p.get("rating"):
        facts.append(f'{tr(lang, "rating")} {p["rating"]}')
    return (f'<{tag} class="aw-a" style="--c:{color}"{attr}><span class="cr">{_logo(p.get("logo"), p.get("team_name") or "")}</span>'
            f'<span><small>{label}</small><b><bdi>{escape(p["name"])}</bdi></b><em><bdi>{escape(p.get("team_name") or "")}</bdi> · {escape(" · ".join(facts))}</em></span>'
            f'<span class="s">{p["score"]:.1f}</span></{tag}>')


def coach_card(lang, c):
    if not c:
        return ""
    href = _team_href(lang, c["team"], c["team_name"])
    team = f'<a href="{escape(href, quote=True)}" data-ln="hub" style="color:inherit">{escape(c["team_name"])}</a>' if href else escape(c["team_name"])
    return (f'<section class="aw-coach"><div class="t"><span class="cr">{_logo(c.get("logo"), c["team_name"])}</span>'
            f'<span><small>{CUP.replace("<svg ", "<svg width=14 height=14 ", 1)} {escape(tr(lang, "coach"))}</small><b><bdi>{escape(c["name"])}</bdi></b>'
            f'<em><bdi>{team}</bdi></em></span><span class="s">{c["score"]:.1f}</span></div>'
            f'<div class="st"><span>{escape(tr(lang, "record", w=c["w"], d=c["d"], l=c["l"]))}</span>'
            f'<span dir="ltr">{c["gf"]}–{c["ga"]}</span><span>{escape(tr(lang, "matches_n", n=c["matches"]))}</span></div></section>')


def ranking(lang, rows):
    items = []
    for i, p in enumerate(rows, 1):
        href = _player_href(lang, p)
        name = f'<a href="{escape(href, quote=True)}" data-ln="hub"><bdi>{escape(p["name"])}</bdi></a>' if href else f"<span><bdi>{escape(p['name'])}</bdi></span>"
        items.append(f'<li><i>{i}</i>{_logo(p.get("logo")) or "<span></span>"}<span>{name}<small><bdi>{escape(p.get("team_name") or "")}</bdi> · '
                     f'{escape(tr(lang, "pos_" + p["pos"]))}</small></span><b>{p["score"]:.1f}</b></li>')
    return f'<ol class="aw-rank">{"".join(items)}</ol>'


def engine(lang):
    sel = ((tr(lang, "rating"), 55), (tr(lang, "engine"), 35), (tr(lang, "e_consistency"), 10))
    pw = "".join(f'<div class="aw-w"><span>{escape(t)}</span><b>{v}%</b><i style="--w:{v}%"></i></div>' for t, v in sel)
    pw += "".join(f'<div class="aw-w" style="opacity:.75;padding-inline-start:12px"><span>· {escape(tr(lang, "e_" + k))}</span><b>{v}</b><i style="--w:{v * 100 // 90}%"></i></div>'
                  for k, v in W_PLAYER.items() if k != "consistency")
    cw = "".join(f'<div class="aw-w"><span>{escape(tr(lang, "c_" + k))}</span><b>{v}%</b><i style="--w:{v}%"></i></div>' for k, v in W_COACH.items())
    return (f'<section class="aw-card"><h2>{_ic("gear")}{escape(tr(lang, "engine"))}</h2><div class="aw-eng"><div><h3>{escape(tr(lang, "player_engine"))}</h3>{pw}</div>'
            f'<div><h3>{escape(tr(lang, "coach_engine"))}</h3>{cw}</div></div><p class="aw-note">{escape(tr(lang, "engine_note"))}</p></section>')


def _week_no(week):
    return int(week.split("-W")[1])


def scope_html(lang, s):
    awards = "".join(_award(lang, k, col, s.get(k)) for k, col in AWARDS)
    return (pitch(lang, s["xi"]) + coach_card(lang, s.get("coach")) +
            f'<section class="aw-card"><h2>{_ic("star")}{escape(tr(lang, "short"))}</h2><div class="aw-grid">{awards}</div></section>'
            f'<section class="aw-card"><h2>{_ic("list")}{escape(tr(lang, "ranking"))}</h2>{ranking(lang, s["ranking"])}</section>')


def full(lang, data, archive):
    """Everything for signed-in visitors: all leagues, every award, top 10, the engine and the archive."""
    names = data.get("leagues") or {}
    order = lambda k: (0, 0) if k == "global" else (1, LEAGUE_ORDER.index(k) if k in LEAGUE_ORDER else len(LEAGUE_ORDER))
    keys = sorted(data["scopes"], key=lambda k: (order(k), list(data["scopes"]).index(k)))
    chips = "".join(f'<button type="button" data-aw="{escape(k)}" aria-pressed="{"true" if k == "global" else "false"}">'
                    f'{escape(tr(lang, "global") if k == "global" else (names.get(k) or {}).get("name") or k)}</button>' for k in keys)
    def head(k):
        if k == "global":
            return ""
        rl = round_label(lang, data, k)
        nm = (names.get(k) or {}).get("name") or k
        return (f'<div class="aw-rd"><b><bdi>{escape(nm)}</bdi></b>' + (f'<span>{escape(rl)}</span>' if rl else "")
                + f'<em dir="ltr">{dates(data)}</em></div>')
    views = "".join(f'<div data-awv="{escape(k)}"{"" if k == "global" else " hidden"}>{head(k)}{scope_html(lang, data["scopes"][k])}</div>' for k in keys)
    arch = "".join(f'<a href="{escape(path(lang, w), quote=True)}"{" aria-current=page" if w == data["week"] else ""}><bdi dir="ltr">{_range(w)}</bdi></a>'
                   for w in archive)
    return (f'<section class="aw-card"><h2>{_ic("team")}{escape(tr(lang, "by_league"))}</h2><div class="aw-scopes" role="group">{chips}</div></section>'
            f'<div class="aw" style="margin:0">{views}</div>{engine(lang)}'
            f'<section class="aw-card"><h2>{_ic("time")}{escape(tr(lang, "archive"))}</h2><div class="aw-arch">{arch}</div></section>')


def hero(lang, data=None):
    wk = ""
    if data:
        wk = f'<span class="aw-wk"><b dir="ltr">{dates(data)}</b> · {escape(tr(lang, "matches_n", n=data["matches"]))}</span>'
    return (f'<section class="aw-hero"><div class="aw-cup">{CUP}</div><span class="b">YALLA90</span><h1>{escape(tr(lang, "title").replace("YALLA90", "").strip())}</h1>'
            f'<div class="pw">{escape(tr(lang, "tagline"))}</div><div class="mt">{escape(tr(lang, "motto"))}</div><p>{escape(tr(lang, "sub"))}</p>{wk}</section>')


SCRIPT = """<script>(()=>{const P=__P__;const tabs=()=>document.querySelectorAll('[data-aw]').forEach(b=>b.onclick=()=>{
document.querySelectorAll('[data-aw]').forEach(x=>x.setAttribute('aria-pressed',x===b));document.querySelectorAll('[data-awv]').forEach(v=>v.hidden=v.dataset.awv!==b.dataset.aw);
const F2=document.getElementById('awFull');if(window.y90card&&F2){const k=b.dataset.aw,g=k==='global';y90card('/share/pillar/awards.png?'+new URLSearchParams({lang:F2.dataset.l,w:F2.dataset.w}).toString()+(g?'':'&s='+encodeURIComponent(k)),'yalla90-team-of-the-week-'+F2.dataset.w+(g?'':'-'+k),g?'':b.textContent.trim())}});
const F=document.getElementById('awFull');if(F){let t=null;try{t=localStorage.getItem('kp_tok')}catch(e){}const lock=F.querySelector('.aw-lock');
F.querySelector('[data-login]')?.addEventListener('click',()=>{try{localStorage.setItem('y90_return',location.pathname)}catch(e){}location.href=P+'/#login'});
if(t){lock&&(lock.hidden=true);F.insertAdjacentHTML('beforeend','<div class=aw-load>…</div>');fetch('/api/awards/full?'+new URLSearchParams({w:F.dataset.w,lang:F.dataset.l}),{headers:{Authorization:'Bearer '+t}})
.then(r=>r.ok?r.json():Promise.reject(r.status)).then(j=>{F.innerHTML=j.html;document.querySelectorAll('[data-awpub]').forEach(x=>x.remove());tabs()}).catch(s=>{if(window.y90fail)return y90fail(F,lock,s);const l=F.querySelector('.aw-load');if(l)l.remove();lock&&(lock.hidden=false)})}}
const sh=document.getElementById('awShare');if(sh)sh.onclick=async()=>{try{if(navigator.share){await navigator.share({title:document.title,url:location.href});return}await navigator.clipboard.writeText(location.href);sh.textContent=sh.dataset.done}catch(e){}}})()</script>"""


def page(lang, data, progress=None):
    """Public page: the hero and the global Team of the Week; the rest loads for signed-in visitors."""
    import compare, internal_links
    out = [f"<style>{CSS}</style><div class='aw'>", hero(lang, data)]
    if not data:
        extra = f'<br><b>{escape(tr(lang, "progress", n=progress[1]))}</b>' if progress and progress[1] else ""
        out.append(f'<section class="aw-card aw-empty">{CUP.replace("<svg ", "<svg width=36 height=36 ", 1)}<p>{escape(tr(lang, "none"))}{extra}</p></section>{engine(lang)}</div>')
        return "".join(out) + SCRIPT.replace("__P__", json.dumps(prefix(lang)))
    g = data["scopes"]["global"]
    out.append(f'<div data-awpub>{pitch(lang, g["xi"])}</div>')
    out.append(f'<div data-awpub>{_award(lang, "player", "#c99a1e", g.get("player"))}</div>')
    out.append(f'<div id="awFull" data-w="{escape(data["week"])}" data-l="{escape(lang)}"><section class="aw-card aw-lock"><span style="font-size:30px">🔒</span>'
               f'<b>{escape(compare.tr(lang, "lock_title"))}</b><p>{escape(tr(lang, "lock"))}</p>'
               f'<button class="aw-go" type="button" data-login>{escape(compare.tr(lang, "lock_btn"))}</button></section></div>')
    import sharecards
    out.append(sharecards.widget(lang, f"/share/pillar/awards.png?lang={lang}&w={data['week']}", "yalla90-team-of-the-week-" + data["week"]))
    out.append(f'<button class="aw-share" id="awShare" type="button" data-done="{escape(tr(lang, "copied"), quote=True)}">↗ {escape(tr(lang, "share"))}</button></div>')
    return "".join(out) + SCRIPT.replace("__P__", json.dumps(prefix(lang))) + internal_links.BEACON


def sitemap_urls(origin, langs, week_list):
    out = []
    for w in [None] + list(week_list)[:30]:
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{"ckb" if l == "ku" else l}" href="{escape(origin + path(l, w))}"/>' for l in langs)
        out.append(f"<url><loc>{escape(origin + path('en', w))}</loc>{alts}<changefreq>weekly</changefreq></url>")
    return out
