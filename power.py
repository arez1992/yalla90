"""YALLA90 Global Power Rankings: independent club strength ratings from finished match results only.

Engine (model v1, deterministic):
  * Elo over every finished match of the covered competitions (current + two previous seasons, cached API-Football
    fixtures; no new API calls). Home advantage 65, K 20, goal-difference multiplier (World Football Elo convention).
    A club first seen mid-history starts at its league's current average.
  * Comparison groups: leagues linked by enough matches between their clubs (UEFA competitions, domestic cups) form one
    group and are ranked together; a league with no such links is ranked only inside itself - never forced into a
    worldwide table.
  * Power Index 0-100 from seven components (window: last 365 days), each a percentile inside the group, a component
    without data is left out and the remaining weights rescaled. Missing data is never zero.
Weekly snapshots (Monday) keep the movement and the history; the model version is stored with each snapshot.
"""
from datetime import datetime, timedelta, timezone
from html import escape
import json
import math
from pathlib import Path
import statistics
import threading
from zoneinfo import ZoneInfo

MODEL = "v1"
COPY = json.loads((Path(__file__).parent / "langpacks" / "power.json").read_text(encoding="utf-8"))
ZONE = ZoneInfo("Asia/Baghdad")
HOME_ADV, K, START = 65.0, 20.0, 1500.0
WINDOW_DAYS = 365
MIN_MATCHES = 10
ACTIVE_DAYS = 150
LINK_MIN = 8               # matches between a league's clubs and other leagues' clubs to join the comparison group
WEIGHTS = {"results": 25, "form": 20, "attack": 15, "defense": 15, "opponent": 10, "consistency": 10, "competition": 5}
LOGO = "https://media.api-sports.io/football/teams/%s.png"
CONTINENT = {
    "England": "europe", "Spain": "europe", "Italy": "europe", "Germany": "europe", "France": "europe", "Netherlands": "europe",
    "Portugal": "europe", "Belgium": "europe", "Turkey": "europe", "Scotland": "europe", "Greece": "europe", "Austria": "europe",
    "Switzerland": "europe", "Denmark": "europe", "Saudi-Arabia": "asia", "United-Arab-Emirates": "asia", "Qatar": "asia",
    "Iraq": "asia", "Japan": "asia", "South-Korea": "asia", "Australia": "asia", "Egypt": "africa", "Morocco": "africa",
    "Brazil": "americas", "Argentina": "americas", "USA": "americas", "Mexico": "americas",
    "Sweden": "europe", "Norway": "europe", "Poland": "europe", "Colombia": "americas"}
REGIONS = ("europe", "asia", "americas", "africa")
LISTS = ("top-100", "europe", "asia", "americas", "africa", "leagues", "risers", "form", "attack", "defense", "home", "away", "history")
_LOCK = threading.Lock()
_MEM = {"data": None}

SCHEMA = """
CREATE TABLE IF NOT EXISTS power_latest(id INTEGER PRIMARY KEY CHECK(id=1), data TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS power_snapshots(week TEXT NOT NULL, team TEXT NOT NULL, grp TEXT NOT NULL, idx REAL NOT NULL,
  rank INTEGER NOT NULL, model TEXT NOT NULL, PRIMARY KEY(week, team));
"""


def migrate(c):
    c.executescript(SCHEMA)


def tr(lang, key, **kw):
    s = (COPY.get(lang) or {}).get(key) or COPY["en"].get(key) or key
    return s.format(**kw) if kw else s


def prefix(lang):
    return "" if lang == "en" else f"/lang/{lang}"


def path(lang, sub=None):
    return prefix(lang) + "/power-rankings" + (f"/{sub}" if sub else "")


def _parse(s):
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def week_of(now):
    y, w, _ = now.astimezone(ZONE).isocalendar()
    return f"{y}-W{w:02d}"


# ---------------------------------------------------------------- reading cached results
def load_matches(site):
    """Finished matches of every covered competition, three seasons, from the fixtures cache (no API calls)."""
    import league_seo, sources
    leagues = site.get("leagues") or {}
    out, seen = [], set()
    for lid, meta in leagues.items():
        if not str(lid).isdecimal():
            continue
        try:
            recs = league_seo.cache_response("leagues", id=lid)
            cur = [s.get("year") for r in recs if (r.get("league") or {}).get("id") == int(lid)
                   for s in r.get("seasons", []) if s.get("current")]
        except Exception:
            cur = []
        if not cur or not isinstance(cur[0], int):
            continue
        for season in (cur[0] - 2, cur[0] - 1, cur[0]):
            try:
                rows = league_seo.cache_response("fixtures", league=lid, season=season)
            except Exception:
                rows = []
            for f in rows or []:
                try:
                    m = sources._norm_fixture(f, str(lid), season)
                except Exception:
                    m = None
                if not m or m["hg"] is None or m["id"] in seen:
                    continue
                seen.add(m["id"])
                m["logo_h"] = ((f.get("teams") or {}).get("home") or {}).get("logo")
                m["logo_a"] = ((f.get("teams") or {}).get("away") or {}).get("logo")
                out.append(m)
    out.sort(key=lambda m: m["kickoff"])
    return out


# ---------------------------------------------------------------- Elo
def _gmult(gd):
    gd = abs(gd)
    return 1.0 if gd <= 1 else 1.5 if gd == 2 else (11 + gd) / 8


def elo(matches, kinds):
    """Final Elo per team and the opponent rating each team faced in every match (for opponent-adjusted measures)."""
    rating, league_of, faced = {}, {}, {}
    lsum, lcnt = {}, {}

    def add(t, v):
        l = league_of.get(t)
        if l:
            lsum[l] = lsum.get(l, 0.0) + v
    for m in matches:
        lg = str(m["league"])
        for t in (m["hk"], m["ak"]):
            if kinds.get(lg) == "league" and league_of.get(t) != lg:
                if t in rating and league_of.get(t):                 # moved league (promotion/relegation)
                    lsum[league_of[t]] -= rating[t]; lcnt[league_of[t]] -= 1
                league_of[t] = lg
                if t in rating:
                    lsum[lg] = lsum.get(lg, 0.0) + rating[t]; lcnt[lg] = lcnt.get(lg, 0) + 1
            if t not in rating:
                l = league_of.get(t)
                rating[t] = (lsum[l] / lcnt[l]) if l and lcnt.get(l) else START
                if l:
                    lsum[l] = lsum.get(l, 0.0) + rating[t]; lcnt[l] = lcnt.get(l, 0) + 1
        rh, ra = rating[m["hk"]], rating[m["ak"]]
        faced.setdefault(m["hk"], []).append((m["id"], ra))
        faced.setdefault(m["ak"], []).append((m["id"], rh))
        exp = 1 / (1 + 10 ** ((ra - rh - HOME_ADV) / 400))
        res = 1.0 if m["hg"] > m["ag"] else 0.5 if m["hg"] == m["ag"] else 0.0
        d = K * _gmult(m["hg"] - m["ag"]) * (res - exp)
        rating[m["hk"]] = rh + d; add(m["hk"], d)
        rating[m["ak"]] = ra - d; add(m["ak"], -d)
    return rating, faced, league_of


def groups(matches, league_of, kinds, since):
    """Comparison groups: leagues joined when their clubs met clubs of another league at least LINK_MIN times."""
    links = {}
    for m in matches:
        if m["kickoff"] < since:
            continue
        a, b = league_of.get(m["hk"]), league_of.get(m["ak"])
        if a and b and a != b:
            links[(a, b)] = links.get((a, b), 0) + 1
            links[(b, a)] = links.get((b, a), 0) + 1
    parent = {l: l for l in set(league_of.values())}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for (a, b), n in links.items():
        if n >= LINK_MIN and a in parent and b in parent:
            parent[find(a)] = find(b)
    comp = {}
    for l in parent:
        comp.setdefault(find(l), []).append(l)
    out = {}
    for root, members in comp.items():
        gid = "main" if len(members) > 1 and len(members) == max(len(v) for v in comp.values()) else ("L" + sorted(members)[0] if len(members) == 1 else "G" + root)
        for l in members:
            out[l] = gid
    return out


def _pct(values, v, lower=False):
    if v is None or not values:
        return None
    if lower:
        return sum(1 for x in values if x >= v) / len(values)
    return sum(1 for x in values if x <= v) / len(values)


# ---------------------------------------------------------------- the Power Index
def compute(site, matches=None, now=None, previous=None):
    """The full ranking: clubs with components, groups, leagues; previous = {team: (rank, grp)} from the last snapshot."""
    now = now or datetime.now(timezone.utc)
    matches = load_matches(site) if matches is None else matches
    leagues = site.get("leagues") or {}
    kinds = {str(k): v.get("kind") for k, v in leagues.items()}
    rating, faced, league_of = elo(matches, kinds)
    since = (now - timedelta(days=WINDOW_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    active = (now - timedelta(days=ACTIVE_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    grp_of_league = groups(matches, league_of, kinds, since)
    opp_rating = {t: dict(v) for t, v in faced.items()}
    per = {}
    names, logos = {}, {}
    for m in matches:
        names[m["hk"]], names[m["ak"]] = m["home"], m["away"]
        logos[m["hk"]] = m.get("logo_h") or logos.get(m["hk"])
        logos[m["ak"]] = m.get("logo_a") or logos.get(m["ak"])
        if m["kickoff"] < since:
            continue
        for t, gf, ga, home in ((m["hk"], m["hg"], m["ag"], True), (m["ak"], m["ag"], m["hg"], False)):
            pts = 3 if gf > ga else 1 if gf == ga else 0
            per.setdefault(t, []).append({"gf": gf, "ga": ga, "pts": pts, "home": home, "opp": opp_rating[t].get(m["id"]), "at": m["kickoff"]})
    rows = []
    for t, ms in per.items():
        lg = league_of.get(t)
        if not lg or len(ms) < MIN_MATCHES or ms[-1]["at"] < active:
            continue
        opp = [x["opp"] for x in ms if x["opp"] is not None]
        home = [x["pts"] for x in ms if x["home"]]
        away = [x["pts"] for x in ms if not x["home"]]
        meta = leagues.get(lg) or {}
        rows.append({"id": t, "name": names.get(t) or t, "logo": logos.get(t) or LOGO % t, "league": lg, "league_name": meta.get("name") or "",
                     "country": meta.get("country") or "", "cc": meta.get("cc") or "", "region": CONTINENT.get(meta.get("country") or ""),
                     "grp": grp_of_league.get(lg, "L" + lg), "elo": round(rating[t], 1), "n": len(ms),
                     "gf": sum(x["gf"] for x in ms) / len(ms), "ga": sum(x["ga"] for x in ms) / len(ms),
                     "opp": sum(opp) / len(opp) if opp else None, "form_pts": sum(x["pts"] for x in ms[-6:]),
                     "form": "".join("W" if x["pts"] == 3 else "D" if x["pts"] == 1 else "L" for x in ms[-6:]),
                     "cons_raw": statistics.pstdev([x["pts"] for x in ms[-20:]]) if len(ms) >= 5 else None,
                     "home_ppg": sum(home) / len(home) if len(home) >= 5 else None, "away_ppg": sum(away) / len(away) if len(away) >= 5 else None})
    # league strength inside each group: mean Elo of its clubs
    lg_elo = {}
    for r in rows:
        lg_elo.setdefault(r["league"], []).append(r["elo"])
    lg_mean = {l: sum(v) / len(v) for l, v in lg_elo.items()}
    by_grp = {}
    for r in rows:
        by_grp.setdefault(r["grp"], []).append(r)
    for g, rs in by_grp.items():
        gmean = sum(r["elo"] for r in rs) / len(rs)
        for r in rs:
            f = (r["opp"] / gmean) if r["opp"] else None
            r["att_raw"] = r["gf"] * f if f else None
            r["def_raw"] = r["ga"] / f if f else None
        col = lambda k: [r[k] for r in rs if r[k] is not None]
        elos, atts, defs, opps, cons = col("elo"), col("att_raw"), col("def_raw"), col("opp"), col("cons_raw")
        leagues_in = sorted({r["league"] for r in rs})
        lmeans = [lg_mean[l] for l in leagues_in]
        for r in rs:
            comps = {"results": _pct(elos, r["elo"]), "form": r["form_pts"] / 18, "attack": _pct(atts, r["att_raw"]),
                     "defense": _pct(defs, r["def_raw"], lower=True), "opponent": _pct(opps, r["opp"]),
                     "consistency": _pct(cons, r["cons_raw"], lower=True),
                     "competition": _pct(lmeans, lg_mean[r["league"]]) if len(leagues_in) > 1 else None}
            comps = {k: v for k, v in comps.items() if v is not None}
            have = sum(WEIGHTS[k] for k in comps)
            r["idx"] = round(sum(WEIGHTS[k] * v for k, v in comps.items()) / have * 100, 1)
            r["comps"] = {k: round(v * 100) for k, v in comps.items()}
            r["conf"] = have
        rs.sort(key=lambda r: (-r["idx"], -r["elo"], r["name"]))
        for i, r in enumerate(rs, 1):
            r["rank"] = i
    previous = previous or {}
    for r in rows:
        p = previous.get(r["id"])
        r["move"] = (p[0] - r["rank"]) if p and p[1] == r["grp"] else None
        for k in ("att_raw", "def_raw", "cons_raw"):
            r.pop(k, None)
    main = by_grp.get("main", [])
    for reg in REGIONS:
        rr = sorted([r for r in main if r["region"] == reg], key=lambda r: r["rank"])
        for i, r in enumerate(rr, 1):
            r["reg_rank"] = i
    rows.sort(key=lambda r: (r["grp"] != "main", r["grp"], r["rank"]))
    league_table = []
    for l in sorted({r["league"] for r in main}):
        clubs = sorted([r for r in main if r["league"] == l], key=lambda r: -r["idx"])
        meta = leagues.get(l) or {}
        top = clubs[: max(1, len(clubs) // 2)]
        league_table.append({"id": l, "name": meta.get("name") or l, "country": meta.get("country") or "", "clubs": len(clubs),
                             "idx": round(sum(c["idx"] for c in top) / len(top), 1), "best": clubs[0]["name"] if clubs else ""})
    league_table.sort(key=lambda x: -x["idx"])
    isolated = sorted({(r["grp"], r["league_name"], r["country"]) for r in rows if r["grp"] != "main"}, key=lambda x: x[2])
    return {"model": MODEL, "at": now.isoformat(), "matches": len(matches), "clubs": rows, "leagues": league_table,
            "isolated": [{"grp": g, "league": n, "country": c} for g, n, c in isolated],
            "main_leagues": sorted({r["league_name"] for r in main})}


# ---------------------------------------------------------------- storage and snapshots
def save(c, data):
    migrate(c)
    c.execute("INSERT OR REPLACE INTO power_latest(id,data,at) VALUES(1,?,?)", (json.dumps(data, separators=(",", ":")), data["at"]))
    with _LOCK:
        _MEM["data"] = data


def load(c):
    with _LOCK:
        if _MEM["data"] is not None:
            return _MEM["data"]
    migrate(c)
    row = c.execute("SELECT data FROM power_latest WHERE id=1").fetchone()
    data = json.loads(row[0]) if row else None
    with _LOCK:
        _MEM["data"] = data
    return data


def previous_ranks(c, now):
    migrate(c)
    row = c.execute("SELECT MAX(week) FROM power_snapshots WHERE week<?", (week_of(now),)).fetchone()
    if not row or not row[0]:
        return {}
    return {t: (r, g) for t, r, g in c.execute("SELECT team, rank, grp FROM power_snapshots WHERE week=?", (row[0],))}


def snapshot(c, data, now):
    """The weekly snapshot (one per week; replaced until the week ends, kept afterwards)."""
    migrate(c)
    w = week_of(now)
    c.executemany("INSERT OR REPLACE INTO power_snapshots(week,team,grp,idx,rank,model) VALUES(?,?,?,?,?,?)",
                  [(w, r["id"], r["grp"], r["idx"], r["rank"], data["model"]) for r in data["clubs"]])
    return w


def history(c, team=None, limit=12):
    migrate(c)
    if team:
        return [(w, i, r) for w, i, r in c.execute("SELECT week, idx, rank FROM power_snapshots WHERE team=? ORDER BY week", (str(team),))][-limit:]
    weeks = [r[0] for r in c.execute("SELECT DISTINCT week FROM power_snapshots ORDER BY week DESC LIMIT ?", (limit,))]
    return {w: [(t, i, r) for t, i, r in c.execute("SELECT team, idx, rank FROM power_snapshots WHERE week=? AND grp='main' ORDER BY rank LIMIT 10", (w,))]
            for w in weeks}


def refresh(c, site, now):
    data = compute(site, now=now, previous=previous_ranks(c, now))
    if data["clubs"]:
        save(c, data)
        snapshot(c, data, now)
    return data


# ---------------------------------------------------------------- selections
def main_rows(data):
    return sorted([r for r in data["clubs"] if r["grp"] == "main"], key=lambda r: r["rank"])


def select(data, key):
    rows = main_rows(data)
    if key == "top-100":
        return rows[:100]
    if key in REGIONS:
        return sorted([r for r in rows if r["region"] == key], key=lambda r: r["rank"])[:100]
    if key == "risers":
        return sorted([r for r in rows if (r["move"] or 0) > 0], key=lambda r: -r["move"])[:30]
    if key == "fallers":
        return sorted([r for r in rows if (r["move"] or 0) < 0], key=lambda r: r["move"])[:30]
    if key == "form":
        return sorted(rows, key=lambda r: (-r["form_pts"], -r["idx"]))[:30]
    if key == "attack":
        return sorted([r for r in rows if "attack" in r["comps"]], key=lambda r: (-r["comps"]["attack"], -r["idx"]))[:30]
    if key == "defense":
        return sorted([r for r in rows if "defense" in r["comps"]], key=lambda r: (-r["comps"]["defense"], -r["idx"]))[:30]
    if key == "home":
        return sorted([r for r in rows if r["home_ppg"] is not None], key=lambda r: -r["home_ppg"])[:30]
    if key == "away":
        return sorted([r for r in rows if r["away_ppg"] is not None], key=lambda r: -r["away_ppg"])[:30]
    return []


def isolated_groups(data, region):
    out = []
    for g in data["isolated"]:
        rows = [r for r in data["clubs"] if r["grp"] == g["grp"]]
        if rows and rows[0]["region"] == region:
            out.append((g, sorted(rows, key=lambda r: r["rank"])))
    return out


def by_team(data, tid):
    return next((r for r in (data or {}).get("clubs", []) if str(r["id"]) == str(tid)), None)


def stats(data):
    rows = (data or {}).get("clubs") or []
    main = main_rows(data) if data else []
    return {"clubs": len(rows), "ranked": len(main), "leagues": len({r["league"] for r in rows}),
            "countries": len({r["country"] for r in rows}), "risers": sum(1 for r in main if (r["move"] or 0) > 0),
            "fallers": sum(1 for r in main if (r["move"] or 0) < 0)}


# ---------------------------------------------------------------- html
CSS = """
.pw{display:grid;gap:16px;margin-top:6px}
.pw-hero{background:#0b0f0c;color:#fff;border-radius:26px;padding:24px 18px 18px;position:relative;overflow:hidden;isolation:isolate}
.pw-hero:before{content:"";position:absolute;inset:0;background:repeating-linear-gradient(115deg,#c6ff3d08 0 2px,transparent 2px 22px);z-index:-1}
.pw-hero:after{content:"";position:absolute;right:-90px;bottom:-110px;width:300px;height:300px;border-radius:50%;background:radial-gradient(closest-side,#c6ff3d38,transparent);z-index:-1}
.pw-tag{display:inline-flex;align-items:center;gap:8px;color:#c6ff3d;font-weight:900;font-size:12px;letter-spacing:.14em}
.pw-tag i{width:8px;height:8px;border-radius:50%;background:#c6ff3d;box-shadow:0 0 0 4px #c6ff3d30}
.pw-hero h1{margin:10px 0 6px;font-size:clamp(28px,8.4vw,44px);line-height:1;letter-spacing:-.02em;color:#fff;text-transform:uppercase}
.pw-hero h1 b{display:block;color:#c6ff3d}
.pw-hero .pw-by{font-weight:800;font-size:13px;color:#fff}.pw-hero .pw-mt{color:#ffffff90;font-size:13px;font-style:italic;margin-top:2px}
.pw-meta{display:flex;flex-wrap:wrap;gap:6px;margin-top:14px}.pw-meta span{background:#ffffff10;border:1px solid #ffffff1c;border-radius:999px;padding:6px 11px;font-size:12px;font-weight:700;color:#ffffffd0}
.pw-meta b{color:#c6ff3d}
.pw-nav{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none}.pw-nav::-webkit-scrollbar{display:none}
.pw-nav a{flex:none;padding:8px 14px;border-radius:999px;border:1px solid var(--line);text-decoration:none;color:var(--ink);font-size:13px;font-weight:800;background:var(--sf)}
.pw-nav a[aria-current]{background:#0b0f0c;color:#c6ff3d;border-color:#0b0f0c}
.pw-pod{display:grid;grid-template-columns:1fr 1.15fr 1fr;gap:8px;align-items:end}
.pw-pod a{display:grid;justify-items:center;gap:6px;text-decoration:none;color:#fff;background:linear-gradient(180deg,#1a2614,#0b0f0c);border-radius:20px;padding:14px 6px;position:relative;min-width:0}
.pw-pod a:nth-child(2){padding:20px 6px;border:2px solid #c6ff3d;box-shadow:0 12px 30px #c6ff3d26}
.pw-pod .n{position:absolute;top:8px;inset-inline-start:10px;font-weight:900;color:#c6ff3d;font-size:13px}
.pw-pod .c{width:52px;height:52px;border-radius:50%;background:#fff;display:grid;place-items:center}.pw-pod a:nth-child(2) .c{width:62px;height:62px}
.pw-pod .c img{width:74%;height:74%;object-fit:contain}
.pw-pod b{font-size:13px;text-align:center;line-height:1.2;overflow:hidden;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.pw-pod strong{font-size:22px;font-weight:900;color:#c6ff3d;line-height:1}.pw-pod small{color:#ffffff90;font-size:11px}
.pw-card{background:var(--sf);border:1px solid var(--line);border-radius:22px;padding:16px}
.pw-card h2{margin:0 0 12px;font-size:17px;display:flex;align-items:center;gap:8px}.pw-card h2:before{content:"";width:4px;height:18px;border-radius:4px;background:#c6ff3d;box-shadow:0 0 0 1px #0b0f0c22}
.pw-card h2 a{margin-inline-start:auto;font-size:13px;font-weight:800;color:var(--acc,#1f7a4c);text-decoration:none}
.pw-tbl{list-style:none;margin:0;padding:0;display:grid;gap:6px}
.pw-tbl li{display:grid;grid-template-columns:30px 34px minmax(0,1fr) auto;gap:10px;align-items:center;padding:9px 10px;border-radius:14px;background:var(--sf2)}
.pw-tbl li>i{font-style:normal;font-weight:900;text-align:center;font-variant-numeric:tabular-nums}
.pw-tbl .cr{width:32px;height:32px;display:grid;place-items:center}.pw-tbl img{width:30px;height:30px;object-fit:contain}
.pw-tbl a{color:inherit;text-decoration:none;font-weight:800;display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pw-tbl small{display:block;color:var(--mute);font-size:11.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pw-tbl .bar{display:block;height:5px;border-radius:9px;background:var(--line);margin-top:5px;overflow:hidden}.pw-tbl .bar u{display:block;height:100%;width:var(--w);background:linear-gradient(90deg,#1f7a4c,#c6ff3d)}
.pw-ix{display:grid;justify-items:end;gap:2px}.pw-ix b{font-size:18px;font-weight:900;font-variant-numeric:tabular-nums}
.pw-mv{font-size:11.5px;font-weight:900;font-variant-numeric:tabular-nums}.pw-mv.up{color:#1f9d55}.pw-mv.dn{color:#d14343}.pw-mv.eq{color:var(--mute)}
.pw-ins{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}@media(min-width:760px){.pw-ins{grid-template-columns:repeat(4,1fr)}}
.pw-ins a{display:grid;gap:6px;padding:12px;border-radius:18px;border:1px solid var(--line);text-decoration:none;color:inherit;background:var(--sf)}
.pw-ins small{color:var(--acc,#1f7a4c);font-weight:900;font-size:11px;text-transform:uppercase;letter-spacing:.04em}
.pw-ins b{font-size:14.5px;line-height:1.25}.pw-ins span{color:var(--mute);font-size:12px}.pw-ins img{width:30px;height:30px;object-fit:contain}.pw-ins{align-items:stretch}
.pw-form{display:inline-flex;gap:3px}.pw-form i{width:16px;height:16px;border-radius:5px;font-style:normal;font-size:9.5px;font-weight:900;color:#fff;display:grid;place-items:center}
.pw-form .W{background:#2f8f5b}.pw-form .D{background:#8a8f98}.pw-form .L{background:#d1453b}
.pw-w{display:grid;grid-template-columns:minmax(0,1fr) 44px;gap:4px 10px;align-items:center;font-size:13.5px;margin-bottom:8px}
.pw-w i{grid-column:1/-1;height:6px;border-radius:9px;background:var(--sf2);overflow:hidden}.pw-w i:before{content:"";display:block;height:100%;width:var(--w);background:linear-gradient(90deg,#1f7a4c,#c6ff3d);border-radius:9px}
.pw-w b{text-align:end;font-variant-numeric:tabular-nums}.pw-w.na{opacity:.5}
.pw-note{color:var(--mute);font-size:12.5px;line-height:1.55;margin:8px 0 0}
.pw-iso{display:grid;gap:10px}.pw-iso h3{margin:4px 0 6px;font-size:14px}
.pw-lock{text-align:center}.pw-lock b{display:block;font-size:18px;margin:6px 0}.pw-lock p{color:var(--mute);margin:0 0 12px;line-height:1.5;font-size:14px}
.pw-go{display:block;width:100%;min-height:50px;border-radius:14px;background:var(--acc,#1f7a4c);color:#fff;font-weight:800;font-size:16px;border:0}
.pw-load{text-align:center;color:var(--mute);padding:30px}.pw-empty{text-align:center;color:var(--mute);padding:20px;line-height:1.6}
.pw-hist{display:grid;gap:10px}.pw-hist details{border:1px solid var(--line);border-radius:14px;padding:10px 12px}.pw-hist summary{font-weight:800;cursor:pointer}
.pw-pro{display:grid;gap:12px}.pw-pro .top{display:flex;align-items:center;justify-content:space-between;gap:10px}
.pw-pro .top b{font-size:40px;font-weight:900;color:var(--acc,#1f7a4c);line-height:1}.pw-pro .rk{display:flex;gap:6px;flex-wrap:wrap}
.pw-pro .rk span{background:var(--sf2);border-radius:999px;padding:5px 10px;font-size:12px;font-weight:800}
.pw-spark{width:100%;height:60px}
.pw-cmp{display:grid;gap:8px}.pw-cmp .r{display:grid;grid-template-columns:44px minmax(0,1fr) 44px;gap:8px;align-items:center;font-size:13px}
.pw-cmp .r b{font-variant-numeric:tabular-nums;text-align:center}.pw-cmp .r span{text-align:center;color:var(--mute);font-weight:700}
.pw-cmp .bars{grid-column:1/-1;display:grid;grid-template-columns:1fr 1fr;gap:4px}.pw-cmp .bars i{height:7px;border-radius:9px;background:var(--sf2);position:relative;overflow:hidden}
.pw-cmp .bars i:before{content:"";position:absolute;inset-block:0;width:var(--w);border-radius:9px}.pw-cmp .bars i:first-child:before{inset-inline-end:0;background:#22a05a}
.pw-cmp .bars i:last-child:before{inset-inline-start:0;background:#3b82f6}
"""


def _logo(url):
    if not isinstance(url, str) or not url.startswith("https://media.api-sports.io/"):
        return ""
    return f'<img src="{escape(url, quote=True)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.remove()">'


def _team_href(lang, r):
    try:
        import club_pages
        return club_pages.team_path(lang, str(r["id"]), r["name"])
    except Exception:
        return None


def _mv(r):
    m = r.get("move")
    if m is None:
        return '<span class="pw-mv eq">–</span>'
    if m == 0:
        return '<span class="pw-mv eq">=</span>'
    return f'<span class="pw-mv {"up" if m > 0 else "dn"}" dir="ltr">{"▲" if m > 0 else "▼"} {abs(m)}</span>'


def _form(s):
    return '<span class="pw-form" dir="ltr">' + "".join(f'<i class="{x}">{x}</i>' for x in s) + "</span>"


def _row(lang, r, i, value=None):
    href = _team_href(lang, r)
    name = f'<a href="{escape(href, quote=True)}" data-ln="hub"><bdi>{escape(r["name"])}</bdi></a>' if href else f'<b><bdi>{escape(r["name"])}</bdi></b>'
    v = value if value is not None else f'{r["idx"]:.1f}'
    return (f'<li><i>{i}</i><span class="cr">{_logo(r["logo"])}</span><span>{name}<small><bdi>{escape(r["country"])} · {escape(r["league_name"])}</bdi></small>'
            f'<span class="bar"><u style="--w:{r["idx"]:.0f}%"></u></span></span><span class="pw-ix"><b>{escape(str(v))}</b>{_mv(r)}</span></li>')


def table(lang, rows, value=None):
    if not rows:
        return f'<p class="pw-empty">{escape(tr(lang, "empty"))}</p>'
    return '<ol class="pw-tbl">' + "".join(_row(lang, r, r.get("rank") if value is None else i, value(r) if value else None)
                                           for i, r in enumerate(rows, 1)) + "</ol>"


def hero(lang, data, title=None):
    st = stats(data)
    day = (data or {}).get("at", "")[:10]
    meta = (f'<div class="pw-meta"><span><b>{st["ranked"]}</b> {escape(tr(lang, "k_ranked"))}</span><span><b>{st["leagues"]}</b> {escape(tr(lang, "k_leagues"))}</span>'
            f'<span><b>{st["countries"]}</b> {escape(tr(lang, "k_countries"))}</span>'
            + (f'<span>{escape(tr(lang, "updated"))} <b dir="ltr">{day[8:10]}.{day[5:7]}.{day[:4]}</b></span>' if day else "") + "</div>")
    h1 = escape(title) if title else f'YALLA90 <b>{escape(tr(lang, "h1b"))}</b>'
    return (f'<section class="pw-hero"><span class="pw-tag"><i></i>POWER INDEX · {MODEL.upper()}</span><h1>{h1}</h1>'
            f'<div class="pw-by">{escape(tr(lang, "by"))}</div><div class="pw-mt">{escape(tr(lang, "motto"))}</div>{meta}</section>')


def nav(lang, current=None, data=None):
    # only lists that have a page right now (an empty list answers 404)
    keys = [k for k in LISTS if data is None or list_title(lang, k, data)]
    items = [("", tr(lang, "global"))] + [(k, tr(lang, "l_" + k.replace("-", "_"))) for k in keys]
    return '<nav class="pw-nav">' + "".join(f'<a href="{escape(path(lang, k or None), quote=True)}"{" aria-current=page" if (k or None) == current else ""}>'
                                            f'{escape(t)}</a>' for k, t in items) + "</nav>"


def podium(lang, rows):
    if len(rows) < 3:
        return ""
    order = [rows[1], rows[0], rows[2]]
    cells = []
    for r in order:
        href = _team_href(lang, r) or "#"
        cells.append(f'<a href="{escape(href, quote=True)}" data-ln="hub"><span class="n">#{r["rank"]}</span><span class="c">{_logo(r["logo"])}</span>'
                     f'<b><bdi>{escape(r["name"])}</bdi></b><strong>{r["idx"]:.1f}</strong><small><bdi>{escape(r["country"])}</bdi></small></a>')
    return f'<div class="pw-pod">{"".join(cells)}</div>'


def insights(lang, data):
    def card(label, r, sub):
        if not r:
            return ""
        href = _team_href(lang, r) or "#"
        return (f'<a href="{escape(href, quote=True)}" data-ln="hub"><small>{escape(label)}</small>{_logo(r["logo"])}'
                f'<b><bdi>{escape(r["name"])}</bdi></b><span>{sub}</span></a>')
    form = select(data, "form")[:1]
    att = select(data, "attack")[:1]
    dfn = select(data, "defense")[:1]
    rise = select(data, "risers")[:1]
    cells = [card(tr(lang, "best_form"), form[0] if form else None, _form(form[0]["form"]) if form else ""),
             card(tr(lang, "best_attack"), att[0] if att else None, escape(tr(lang, "gpm", x=f'{att[0]["gf"]:.2f}')) if att else ""),
             card(tr(lang, "best_defense"), dfn[0] if dfn else None, escape(tr(lang, "gapm", x=f'{dfn[0]["ga"]:.2f}')) if dfn else ""),
             card(tr(lang, "top_riser"), rise[0] if rise else None, _mv(rise[0]) if rise else "")]
    cells = [c for c in cells if c]
    return f'<div class="pw-ins">{"".join(cells)}</div>' if cells else ""


def method(lang, data):
    bars = "".join(f'<div class="pw-w"><span>{escape(tr(lang, "w_" + k))}</span><b>{v}%</b><i style="--w:{v}%"></i></div>' for k, v in WEIGHTS.items())
    cover = ", ".join(data.get("main_leagues") or []) if data else ""
    iso = ", ".join(f'{g["league"]} ({g["country"]})' for g in (data or {}).get("isolated", []))
    return (f'<section class="pw-card"><h2>{escape(tr(lang, "method"))}</h2>{bars}<p class="pw-note">{escape(tr(lang, "method_note", n=MIN_MATCHES))}</p>'
            + (f'<p class="pw-note"><b>{escape(tr(lang, "coverage"))}:</b> {escape(cover)}</p>' if cover else "")
            + (f'<p class="pw-note"><b>{escape(tr(lang, "separate"))}:</b> {escape(iso)}</p>' if iso else "")
            + f'<p class="pw-note">{escape(tr(lang, "independent"))}</p></section>')


SCRIPT = """<script>(()=>{const P=__P__;const F=document.getElementById('pwFull');if(!F)return;let t=null;try{t=localStorage.getItem('kp_tok')}catch(e){}
const lock=F.querySelector('.pw-lock');F.querySelector('[data-login]')?.addEventListener('click',()=>{try{localStorage.setItem('y90_return',location.pathname)}catch(e){}location.href=P+'/#login'});
if(!t)return;lock&&(lock.hidden=true);F.insertAdjacentHTML('beforeend','<div class=pw-load>…</div>');
fetch('/api/power/full?'+new URLSearchParams({l:F.dataset.list,lang:F.dataset.l}),{headers:{Authorization:'Bearer '+t}}).then(x=>x.ok?x.json():Promise.reject(x.status))
.then(j=>{F.innerHTML=j.html;document.querySelectorAll('[data-pwpub]').forEach(x=>x.remove())}).catch(s=>{if(window.y90fail)return y90fail(F,lock,s);const l=F.querySelector('.pw-load');if(l)l.remove();lock&&(lock.hidden=false)})})()</script>"""


def gate(lang, key):
    import compare
    return (f'<div id="pwFull" data-list="{escape(key)}" data-l="{escape(lang)}"><section class="pw-card pw-lock"><span style="font-size:30px">🔒</span>'
            f'<b>{escape(compare.tr(lang, "lock_title"))}</b><p>{escape(tr(lang, "lock"))}</p>'
            f'<button class="pw-go" type="button" data-login>{escape(compare.tr(lang, "lock_btn"))}</button></section></div>')


def _value_for(key):
    return {"form": lambda r: f'{r["form_pts"]}/18', "attack": lambda r: f'{r["gf"]:.2f}', "defense": lambda r: f'{r["ga"]:.2f}',
            "home": lambda r: f'{r["home_ppg"]:.2f}', "away": lambda r: f'{r["away_ppg"]:.2f}'}.get(key)


def hub(lang, data):
    import internal_links
    out = [f"<style>{CSS}</style><div class='pw'>", hero(lang, data), nav(lang, None, data)]
    if not data or not main_rows(data):
        out.append(f'<section class="pw-card pw-empty">{escape(tr(lang, "preparing"))}</section>{method(lang, data)}</div>')
        return "".join(out) + SCRIPT.replace("__P__", json.dumps(prefix(lang)))
    rows = main_rows(data)
    out.append(podium(lang, rows))
    out.append(insights(lang, data))
    out.append(f'<section class="pw-card" data-pwpub><h2>{escape(tr(lang, "top10"))}<a href="{escape(path(lang, "top-100"), quote=True)}">{escape(tr(lang, "see_all"))} →</a></h2>'
               f'{table(lang, rows[:10])}</section>')
    import sharecards
    out.append(sharecards.widget(lang, f"/share/pillar/power.png?lang={lang}", "yalla90-power-rankings"))
    out.append(gate(lang, "hub"))
    out.append(method(lang, data) + "</div>")
    return "".join(out) + SCRIPT.replace("__P__", json.dumps(prefix(lang))) + internal_links.BEACON


def list_title(lang, key, data):
    if key not in LISTS or not data:
        return None
    if key in REGIONS and not select(data, key) and not isolated_groups(data, key):
        return None
    if key in ("risers",) and not select(data, "risers") and not select(data, "fallers"):
        return None
    return tr(lang, "l_" + key.replace("-", "_"))


def list_page(lang, data, key, title):
    import internal_links
    rows = select(data, key) if key not in ("leagues", "history") else []
    preview = ""
    if key == "leagues":
        preview = leagues_html(lang, data, 5)
    elif key == "history":
        preview = f'<p class="pw-note">{escape(tr(lang, "history_note"))}</p>'
    else:
        preview = table(lang, rows[:5], _value_for(key))
    note = f'<p class="pw-note">{escape(tr(lang, "region_note"))}</p>' if key in REGIONS else ""
    return (f"<style>{CSS}</style><div class='pw'>{hero(lang, data, title)}{nav(lang, key, data)}"
            f'<section class="pw-card" data-pwpub><h2>{escape(title)}</h2>{preview}{note}</section>{gate(lang, key)}{method(lang, data)}</div>'
            + SCRIPT.replace("__P__", json.dumps(prefix(lang))) + internal_links.BEACON)


def leagues_html(lang, data, limit=None):
    rows = data.get("leagues") or []
    if not rows:
        return f'<p class="pw-empty">{escape(tr(lang, "empty"))}</p>'
    items = "".join(f'<li><i>{i}</i><span></span><span><b><bdi>{escape(l["name"])}</bdi></b><small><bdi>{escape(l["country"])} · {escape(tr(lang, "n_clubs", n=l["clubs"]))} · '
                    f'{escape(l["best"])}</bdi></small><span class="bar"><u style="--w:{l["idx"]:.0f}%"></u></span></span><span class="pw-ix"><b>{l["idx"]:.1f}</b></span></li>'
                    for i, l in enumerate(rows[:limit] if limit else rows, 1))
    return f'<ol class="pw-tbl">{items}</ol><p class="pw-note">{escape(tr(lang, "leagues_note"))}</p>'


def full(lang, data, key, hist=None):
    if key == "hub":
        rows = main_rows(data)
        parts = [f'<section class="pw-card"><h2>{escape(tr(lang, "l_top_100"))}</h2>{table(lang, rows[:100])}</section>',
                 f'<section class="pw-card"><h2>{escape(tr(lang, "l_leagues"))}</h2>{leagues_html(lang, data)}</section>']
        for k in ("risers", "fallers"):
            sel = select(data, k)
            if sel:
                parts.append(f'<section class="pw-card"><h2>{escape(tr(lang, "l_" + k))}</h2>{table(lang, sel[:10])}</section>')
        return "".join(parts)
    if key == "leagues":
        return f'<section class="pw-card"><h2>{escape(tr(lang, "l_leagues"))}</h2>{leagues_html(lang, data)}</section>'
    if key == "history":
        if not hist:
            return f'<section class="pw-card pw-empty">{escape(tr(lang, "history_note"))}</section>'
        names = {r["id"]: r for r in data["clubs"]}
        blocks = "".join(f'<details{" open" if i == 0 else ""}><summary>{escape(w)}</summary><ol class="pw-tbl" style="margin-top:8px">' + "".join(
            f'<li><i>{rk}</i><span class="cr">{_logo((names.get(t) or {}).get("logo"))}</span><span><b><bdi>{escape((names.get(t) or {}).get("name") or t)}</bdi></b></span>'
            f'<span class="pw-ix"><b>{ix:.1f}</b></span></li>' for t, ix, rk in rows) + "</ol></details>" for i, (w, rows) in enumerate(hist.items()))
        return f'<section class="pw-card pw-hist">{blocks}</section>'
    if key == "risers":
        parts = []
        for k in ("risers", "fallers"):
            sel = select(data, k)
            parts.append(f'<section class="pw-card"><h2>{escape(tr(lang, "l_" + k))}</h2>{table(lang, sel)}</section>')
        return "".join(parts)
    parts = [f'<section class="pw-card">{table(lang, select(data, key), _value_for(key))}</section>']
    if key in REGIONS:
        for g, rows in isolated_groups(data, key):
            parts.append(f'<section class="pw-card"><h2><bdi>{escape(g["league"])}</bdi> · <bdi>{escape(g["country"])}</bdi></h2>{table(lang, rows)}'
                         f'<p class="pw-note">{escape(tr(lang, "isolated_note"))}</p></section>')
    return "".join(parts)


def club_card(lang, r, hist=()):
    """Power card on the existing club page (no duplicate club profile)."""
    ranks = [tr(lang, "rank_global", n=r["rank"]) if r["grp"] == "main" else tr(lang, "rank_league", n=r["rank"])]
    if r.get("reg_rank"):
        ranks.append(tr(lang, "rank_" + r["region"], n=r["reg_rank"]))
    if hist:
        rk = [x[2] for x in hist]
        ranks.append(tr(lang, "best_worst", hi=min(rk), lo=max(rk)))
    spark = ""
    if len(hist) >= 2:
        vals = [x[1] for x in hist]
        lo, hi = min(vals) - 2, max(vals) + 2
        pts = " ".join(f"{i * 100 / (len(vals) - 1):.1f},{58 - (v - lo) / (hi - lo) * 54:.1f}" for i, v in enumerate(vals))
        spark = f'<svg class="pw-spark" viewBox="0 0 100 60" preserveAspectRatio="none"><polyline points="{pts}" fill="none" stroke="#1f7a4c" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>'
    bars = "".join(f'<div class="pw-w"><span>{escape(tr(lang, "w_" + k))}</span><b>{r["comps"][k]}</b><i style="--w:{r["comps"][k]}%"></i></div>' if k in r["comps"]
                   else f'<div class="pw-w na"><span>{escape(tr(lang, "w_" + k))}</span><b>—</b><i style="--w:0"></i></div>' for k in WEIGHTS)
    return (f'<section class="cp-card pw-pro"><style>{CSS}</style><h2>{escape(tr(lang, "power_index"))}</h2><div class="top"><b>{r["idx"]:.1f}</b>{_mv(r)}</div>'
            f'<div class="rk">{"".join(f"<span>{escape(x)}</span>" for x in ranks)}</div>{_form(r["form"])}{spark}{bars}'
            f'<a class="cp-more" href="{escape(path(lang), quote=True)}" data-ln="hub">YALLA90 Power Rankings →</a></section>')


def compare_card(lang, a, b):
    """Power Index comparison for Team Comparison (same data and model version as the rankings)."""
    if not a or not b:
        return ""
    rows = []
    for k in ("attack", "defense", "form", "consistency", "opponent", "results"):
        va, vb = a["comps"].get(k), b["comps"].get(k)
        if va is None and vb is None:
            continue
        rows.append(f'<div class="r"><b>{"—" if va is None else va}</b><span>{escape(tr(lang, "w_" + k))}</span><b>{"—" if vb is None else vb}</b>'
                    f'<div class="bars"><i style="--w:{va or 0}%"></i><i style="--w:{vb or 0}%"></i></div></div>')
    rows.append(f'<div class="r"><b>{a["idx"]:.1f}</b><span>{escape(tr(lang, "overall"))}</span><b>{b["idx"]:.1f}</b>'
                f'<div class="bars"><i style="--w:{a["idx"]:.0f}%"></i><i style="--w:{b["idx"]:.0f}%"></i></div></div>')
    note = "" if a["grp"] == b["grp"] else f'<p class="pw-note">{escape(tr(lang, "cmp_note"))}</p>'
    return (f'<section class="pc-card"><style>{CSS}</style><h2>{escape(tr(lang, "power_index"))} · {MODEL}</h2><div class="pw-cmp">{"".join(rows)}</div>{note}'
            f'<a class="pw-note" style="display:block" href="{escape(path(lang), quote=True)}" data-ln="hub">YALLA90 Power Rankings →</a></section>')


def sitemap_urls(origin, langs, data):
    keys = [None] + [k for k in LISTS if data and list_title("en", k, data)]
    out = []
    for k in keys:
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{"ckb" if l == "ku" else l}" href="{escape(origin + path(l, k))}"/>' for l in langs)
        out.append(f"<url><loc>{escape(origin + path('en', k))}</loc>{alts}<changefreq>weekly</changefreq></url>")
    return out
