"""YALLA90 Wonderkids Center: young players (16-23) ranked by the YALLA90 Talent Index, from stored API-Football data only.

Data: season statistics + age + nationality from cached API-Football `players` responses (compare.data()), and the
per-match ratings the site tracks (club_pages.index()). The Talent Index is deterministic: every component is a 0-1 value
from real numbers; a component without data is left out and the remaining weights are rescaled, and the share of the
weight that had data is shown as "data confidence". Nothing is estimated, and market value is never part of the index.
Official rankings need 450 season minutes; younger players with less evidence go on the watchlist.
"""
from datetime import datetime, timezone
from html import escape
import json
import wk_follow
from pathlib import Path
import statistics
import threading
import time
from zoneinfo import ZoneInfo

COPY = json.loads((Path(__file__).parent / "langpacks" / "wonderkids.json").read_text(encoding="utf-8"))
ZONE = ZoneInfo("Asia/Baghdad")
MIN_AGE, MAX_AGE = 16, 23
MIN_MINUTES = 450
REF_MINUTES = 450          # the comparison cohort (all ages) for position percentiles
WEIGHTS = {"performance": 25, "position": 20, "development": 20, "age": 15, "consistency": 10, "competition": 5, "minutes": 5}
CATEGORIES = (("u17", 16, 17), ("u19", 18, 19), ("u21", 20, 21), ("u23", 22, 23))      # Emerging, Rising, Wonderkids, Prospects
CLASSES = ((95, "c_gen"), (90, "c_elite"), (85, "c_high"), (80, "c_rising"), (70, "c_prom"), (0, "c_dev"))
TOP_LEAGUES = {"39", "140", "135", "78", "61"}                                          # Premier League, LaLiga, Serie A, Bundesliga, Ligue 1
TIER2 = {"2", "3", "848", "94", "88", "144", "203", "179", "71", "128", "262", "253", "40", "141", "136", "79", "62"}
POSITIONS = {"F": "forwards", "M": "midfielders", "D": "defenders", "G": "goalkeepers"}
LISTS = ("top-100", "u17", "u19", "u21", "u23", "rising", "hidden-gems", "forwards", "midfielders", "defenders", "goalkeepers")
TTL = 900
_CACHE = {"at": 0.0, "data": None}
_LOCK = threading.Lock()

SCHEMA = """CREATE TABLE IF NOT EXISTS talent_snapshots(week TEXT NOT NULL, player INT NOT NULL, idx REAL NOT NULL,
  data TEXT NOT NULL, PRIMARY KEY(week, player));"""


def tr(lang, key, **kw):
    s = (COPY.get(lang) or {}).get(key) or COPY["en"].get(key) or key
    return s.format(**kw) if kw else s


def prefix(lang):
    return "" if lang == "en" else f"/lang/{lang}"


def path(lang, sub=None):
    return prefix(lang) + "/wonderkids" + (f"/{sub}" if sub else "")


def _slug(s):
    import compare
    return compare.slug(s)


# ---------------------------------------------------------------- metrics
def _clamp(x):
    return max(0.0, min(1.0, x))


def per90(v, m):
    return None if v is None or not m else v * 90 / m


def position_metrics(s):
    """Per-90 numbers that matter for the position (None when the provider gave nothing)."""
    m, pos = s.get("min") or 0, s.get("pos")
    duel = (s["duelw"] / s["duels"]) if s.get("duels") and s.get("duelw") is not None else None
    if pos == "G":
        return {"saves": per90(s.get("saves"), m), "conc": None if s.get("conceded") is None else -per90(s["conceded"], m)}
    if pos == "D":
        defn = None if s.get("tkl") is None and s.get("int") is None else per90((s.get("tkl") or 0) + (s.get("int") or 0), m)
        return {"def": defn, "duel": duel, "pacc": s.get("pacc")}
    if pos == "M":
        return {"kp": per90(s.get("kp"), m), "ga": per90((s.get("g") or 0) + (s.get("a") or 0), m), "pacc": s.get("pacc"),
                "drb": per90(s.get("drb"), m)}
    if pos == "F":
        return {"g": per90(s.get("g"), m), "a": per90(s.get("a"), m), "on": per90(s.get("on"), m), "drb": per90(s.get("drb"), m)}
    return {}


def _pct(values, v):
    """Share of the cohort at or below v (0-1)."""
    if v is None or not values:
        return None
    return sum(1 for x in values if x <= v) / len(values)


def league_strength(lid):
    lid = str(lid or "")
    return 1.0 if lid in TOP_LEAGUES else 0.8 if lid in TIER2 else 0.6


def classify(idx):
    return next(k for t, k in CLASSES if idx >= t)


def category(age):
    return next((k for k, lo, hi in CATEGORIES if lo <= age <= hi), None)


# ---------------------------------------------------------------- the Talent Index
def build(profiles, tracked, previous=None):
    """All eligible young players with their Talent Index. previous: {player_id: idx} from the last weekly snapshot."""
    previous = previous or {}
    ref = [p["season"] for p in profiles.values() if p.get("season") and (p["season"].get("min") or 0) >= REF_MINUTES
           and p["season"].get("pos") in POSITIONS]
    cohort = {pos: {} for pos in POSITIONS}
    for s in ref:
        for k, v in position_metrics(s).items():
            if v is not None:
                cohort[s["pos"]].setdefault(k, []).append(v)
    young = []
    for p in profiles.values():
        s, age = p.get("season"), p.get("age")
        if not s or not isinstance(age, int) or not MIN_AGE <= age <= MAX_AGE or s.get("pos") not in POSITIONS or not s.get("min"):
            continue
        young.append(p)
    age_ratings = {}
    for p in young:
        if p["season"].get("rating") is not None and p["season"]["min"] >= MIN_MINUTES:
            age_ratings.setdefault(category(p["age"]), []).append(p["season"]["rating"])
    out = []
    for p in young:
        s = p["season"]
        comps = {}
        if s.get("rating") is not None:
            comps["performance"] = _clamp((s["rating"] - 6.0) / 2.0)
        pm = [(_pct(cohort[s["pos"]].get(k), v)) for k, v in position_metrics(s).items()]
        pm = [x for x in pm if x is not None]
        if pm:
            comps["position"] = sum(pm) / len(pm)
        form = [r for _, r in (tracked.get(p["id"]) or {}).get("form") or []]
        if len(form) >= 4:
            half = len(form) // 2
            comps["development"] = _clamp(0.5 + (sum(form[half:]) / len(form[half:]) - sum(form[:half]) / half) / 1.0)
            comps["consistency"] = _clamp(1 - statistics.pstdev(form) / 1.2)
        if p["id"] in previous and "development" not in comps:
            pass   # a change against an earlier snapshot is shown, but never invented into the score
        ar = age_ratings.get(category(p["age"]))
        if s.get("rating") is not None and ar and len(ar) >= 5:
            comps["age"] = _pct(ar, s["rating"])
        comps["competition"] = league_strength(s.get("league_id"))
        comps["minutes"] = _clamp(s["min"] / 2000)
        have = sum(WEIGHTS[k] for k in comps)
        if have < 40:
            continue
        idx = round(sum(WEIGHTS[k] * v for k, v in comps.items()) / have * 100, 1)
        prev = previous.get(p["id"])
        out.append({"id": p["id"], "name": p["name"], "age": p["age"], "nat": p.get("nationality") or "", "pos": s["pos"],
                    "team": s.get("team"), "team_name": s.get("team_name") or "", "league": s.get("league") or "",
                    "league_id": str(s.get("league_id") or ""), "min": s["min"], "apps": s.get("apps") or 0, "g": s.get("g") or 0,
                    "a": s.get("a") or 0, "rating": s.get("rating"), "idx": idx, "cls": classify(idx),
                    "conf": round(have), "comps": {k: round(v * 100) for k, v in comps.items()}, "cat": category(p["age"]),
                    "official": s["min"] >= MIN_MINUTES, "delta": round(idx - prev, 1) if prev is not None else None,
                    "gem": s["min"] >= MIN_MINUTES and idx >= 80 and str(s.get("league_id") or "") not in TOP_LEAGUES})
    out.sort(key=lambda r: (-r["idx"], -r["min"], r["name"]))
    rank = 0
    for r in out:
        if r["official"]:
            rank += 1
            r["rank"] = rank
    return out


def data(c=None, force=False):
    """The current Talent Index list (cached 15 minutes)."""
    with _LOCK:
        if not force and _CACHE["data"] is not None and time.time() - _CACHE["at"] < TTL:
            return _CACHE["data"]
    import club_pages, compare
    profiles, _ = compare.data()
    tracked, _ = club_pages.index()
    previous = {}
    if c is not None:
        try:
            c.execute(SCHEMA)
            row = c.execute("SELECT MAX(week) FROM talent_snapshots WHERE week<?", (week_now(),)).fetchone()
            if row and row[0]:
                previous = {r[0]: r[1] for r in c.execute("SELECT player, idx FROM talent_snapshots WHERE week=?", (row[0],))}
        except Exception:
            previous = {}
    rows = build(profiles, tracked, previous)
    with _LOCK:
        _CACHE.update(at=time.time(), data=rows)
    return rows


def week_now(now=None):
    y, w, _ = (now or datetime.now(timezone.utc)).astimezone(ZONE).isocalendar()
    return f"{y}-W{w:02d}"


def snapshot(c, rows, now=None):
    """Weekly development tracker: keep this week's official indexes (replaced during the week, frozen afterwards)."""
    c.execute(SCHEMA)
    w = week_now(now)
    c.executemany("INSERT OR REPLACE INTO talent_snapshots(week,player,idx,data) VALUES(?,?,?,?)",
                  [(w, r["id"], r["idx"], json.dumps({"comps": r["comps"], "min": r["min"]})) for r in rows if r["official"]])
    return w


def history(c, pid):
    c.execute(SCHEMA)
    return [(w, i) for w, i in c.execute("SELECT week, idx FROM talent_snapshots WHERE player=? ORDER BY week", (int(pid),))]


def select(rows, key):
    """The players of one list (official rankings only)."""
    off = [r for r in rows if r["official"]]
    if key == "top-100":
        return off[:100]
    if key in ("u17", "u19", "u21", "u23"):
        lim = {"u17": 17, "u19": 19, "u21": 21, "u23": 23}[key]
        return [r for r in off if r["age"] <= lim][:100]
    if key == "rising":
        return sorted([r for r in off if r["delta"] is not None and r["delta"] > 0], key=lambda r: -r["delta"])[:50]
    if key == "hidden-gems":
        return [r for r in off if r["gem"]][:50]
    for pos, name in POSITIONS.items():
        if key == name:
            return [r for r in off if r["pos"] == pos][:50]
    if key.startswith("league-"):
        return [r for r in off if r["league_id"] == key[7:]][:50]
    if key.startswith("country-"):
        return [r for r in off if _slug(r["nat"]) == key[8:]][:50]
    return []


def groups(rows, kind, minimum=10):
    """Leagues or countries with enough ranked players for a page of their own (no thin pages)."""
    out = {}
    for r in rows:
        if r["official"]:
            k = (f"league-{r['league_id']}", r["league"]) if kind == "league" else (f"country-{_slug(r['nat'])}", r["nat"])
            if k[1]:
                out[k] = out.get(k, 0) + 1
    return sorted([(k, name, n) for (k, name), n in out.items() if n >= minimum], key=lambda x: -x[2])


def stats(rows):
    off = [r for r in rows if r["official"]]
    return {"tracked": len(rows), "ranked": len(off), "countries": len({r["nat"] for r in rows if r["nat"]}),
            "competitions": len({r["league_id"] for r in rows if r["league_id"]}), "elite": sum(1 for r in off if r["idx"] >= 90),
            "gems": sum(1 for r in off if r["gem"]), "rising": sum(1 for r in off if (r["delta"] or 0) > 0),
            "watch": len(rows) - len(off), "conf": round(sum(r["conf"] for r in off) / len(off), 1) if off else None}


# ---------------------------------------------------------------- html
CSS = """
.wk{display:grid;gap:16px;margin-top:6px}
.wk-hero{background:radial-gradient(110% 90% at 0 0,#24401a 0,#0c100d 58%);color:#fff;border-radius:26px;padding:24px 18px 18px;position:relative;overflow:hidden;isolation:isolate}
.wk-hero:after{content:"";position:absolute;right:-70px;top:-70px;width:240px;height:240px;border-radius:50%;border:34px solid #c6ff3d12;z-index:-1}
.wk-badge{display:inline-flex;align-items:center;gap:8px;background:#c6ff3d;color:#0c100d;border-radius:999px;padding:6px 12px;font-weight:900;font-size:12px;letter-spacing:.08em}
.wk-badge svg{width:15px;height:15px}
.wk-hero h1{margin:12px 0 4px;font-size:clamp(28px,8vw,40px);line-height:1.05;color:#fff;letter-spacing:-.01em}.wk-hero h1 b{color:#c6ff3d}
.wk-hero .pw{color:#c6ff3d;font-weight:800;font-size:13px}.wk-hero p{color:#ffffffb0;font-size:14px;margin:8px 0 0;line-height:1.5}
.wk-kpi{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-top:16px}
.wk-kpi div{background:#ffffff10;border:1px solid #ffffff1a;border-radius:14px;padding:10px 4px;text-align:center}
.wk-kpi b{display:block;color:#c6ff3d;font-size:20px;font-weight:900;font-variant-numeric:tabular-nums}.wk-kpi span{font-size:10.5px;color:#ffffffa8;font-weight:700}
.wk-search{position:relative;margin-top:14px}.wk-search input{width:100%;box-sizing:border-box;min-height:48px;border-radius:14px;border:0;padding:0 14px 0 40px;font:inherit;font-size:15px;background:#fff;color:#111}
[dir=rtl] .wk-search input{padding:0 40px 0 14px}.wk-search svg{position:absolute;inset-inline-start:13px;top:14px;width:20px;height:20px;color:#1f7a4c}
.wk-card{background:var(--sf);border:1px solid var(--line);border-radius:22px;padding:16px}
.wk-card h2{margin:0 0 12px;font-size:17px;display:flex;align-items:center;gap:8px}.wk-card h2 svg{width:20px;height:20px;color:var(--acc,#1f7a4c)}
.wk-card h2 a{margin-inline-start:auto;font-size:13px;font-weight:800;color:var(--acc,#1f7a4c);text-decoration:none}
.wk-lists{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none}.wk-lists::-webkit-scrollbar{display:none}
.wk-lists a{flex:none;padding:8px 13px;border-radius:999px;border:1px solid var(--line);text-decoration:none;color:var(--ink);font-size:13px;font-weight:800;background:var(--sf)}
.wk-lists a[aria-current]{background:#0c100d;color:#c6ff3d;border-color:#0c100d}
.wk-tbl{list-style:none;margin:0;padding:0;display:grid;gap:6px}
.wk-tbl li{display:grid;grid-template-columns:26px 44px minmax(0,1fr) auto 36px;gap:10px;align-items:center;padding:10px 12px;border-radius:14px;background:var(--sf2)}
.wk-tbl li>i{font-style:normal;font-weight:900;text-align:center;color:var(--mute);font-variant-numeric:tabular-nums}
.wk-tbl li:nth-child(1)>i{color:#c99a1e}.wk-tbl li:nth-child(2)>i{color:#8a94a6}.wk-tbl li:nth-child(3)>i{color:#b7791f}
.wk-tbl a{color:inherit;text-decoration:none;font-weight:800;display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.wk-tbl small{display:block;color:var(--mute);font-size:11.5px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.wk-ix{display:grid;justify-items:end;gap:2px}.wk-ix b{font-size:18px;font-weight:900;font-variant-numeric:tabular-nums}
.wk-ix em{font-style:normal;font-size:10px;font-weight:900;border-radius:999px;padding:2px 7px;background:var(--cc);color:#0c100d;white-space:nowrap}
.wk-ix u{text-decoration:none;font-size:11px;font-weight:800}.wk-ix u.up{color:#1f9d55}.wk-ix u.dn{color:#c0392b}
.c_gen{--cc:#c6ff3d}.c_elite{--cc:#86efac}.c_high{--cc:#93c5fd}.c_rising{--cc:#fde68a}.c_prom{--cc:#e5e7eb}.c_dev{--cc:#f3f4f6}
.wk-cats{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}@media(min-width:760px){.wk-cats{grid-template-columns:repeat(4,1fr)}}
.wk-cats a{display:grid;gap:4px;padding:14px;border-radius:18px;text-decoration:none;color:#fff;background:linear-gradient(135deg,#0c100d,#1f3415)}
.wk-cats b{font-size:15px}.wk-cats small{color:#c6ff3d;font-weight:800;font-size:12px}.wk-cats span{color:#ffffffa0;font-size:12px}
.wk-feat{display:grid;gap:12px;padding:16px;border-radius:22px;background:linear-gradient(135deg,#0c100d,#1f3415);color:#fff;text-decoration:none}
.wk-feat small{color:#c6ff3d;font-weight:900;font-size:11.5px;letter-spacing:.06em;text-transform:uppercase}
.wk-feat strong{font-size:22px}.wk-feat .r{display:flex;align-items:center;justify-content:space-between;gap:10px}
.wk-feat .ix{font-size:40px;font-weight:900;color:#c6ff3d;line-height:1}.wk-feat span{color:#ffffffb0;font-size:13px}
.wk-bars{display:grid;gap:8px}.wk-bar{display:grid;grid-template-columns:minmax(0,1fr) 40px;gap:4px 10px;font-size:13px;align-items:center}
.wk-bar i{grid-column:1/-1;height:7px;border-radius:9px;background:var(--sf2);overflow:hidden}.wk-bar i:before{content:"";display:block;height:100%;width:var(--w);background:linear-gradient(90deg,#1f7a4c,#c6ff3d);border-radius:9px}
.wk-bar b{text-align:end;font-variant-numeric:tabular-nums}.wk-bar.na{opacity:.5}
.wk-note{color:var(--mute);font-size:12.5px;line-height:1.55;margin:8px 0 0}
.wk-cls{display:grid;gap:6px}.wk-cls div{display:flex;justify-content:space-between;align-items:center;padding:8px 12px;border-radius:12px;background:var(--sf2);font-size:13.5px}
.wk-cls em{font-style:normal;font-weight:900;font-size:11px;border-radius:999px;padding:3px 9px;background:var(--cc);color:#0c100d}
.wk-groups{display:flex;gap:6px;flex-wrap:wrap}.wk-groups a{padding:8px 12px;border-radius:12px;border:1px solid var(--line);text-decoration:none;color:var(--ink);font-size:13px;font-weight:700}
.wk-groups a small{color:var(--mute)}
.wk-lock{text-align:center}.wk-lock b{display:block;font-size:18px;margin:6px 0}.wk-lock p{color:var(--mute);margin:0 0 12px;line-height:1.5;font-size:14px}
.wk-go{display:block;width:100%;min-height:50px;border-radius:14px;background:var(--acc,#1f7a4c);color:#fff;font-weight:800;font-size:16px;border:0}
.wk-load{text-align:center;color:var(--mute);padding:30px}.wk-empty{text-align:center;color:var(--mute);padding:20px;line-height:1.6}
.wk-res{position:absolute;inset-inline:0;top:100%;margin-top:6px;background:var(--sf);color:var(--ink);border:1px solid var(--line);border-radius:16px;box-shadow:0 18px 40px #0004;max-height:320px;overflow:auto;z-index:5;padding:6px}
.wk-res a{display:flex;justify-content:space-between;gap:10px;padding:10px 12px;border-radius:12px;text-decoration:none;color:inherit;font-size:14px}.wk-res a:hover{background:var(--sf2)}
.wk-res small{color:var(--mute)}
.wk-pro{display:grid;gap:12px}.wk-pro .top{display:flex;align-items:center;justify-content:space-between;gap:10px}
.wk-pro .top b{font-size:38px;font-weight:900;color:var(--acc,#1f7a4c);line-height:1}.wk-pro .top em{font-style:normal;font-weight:900;font-size:12px;border-radius:999px;padding:4px 10px;background:var(--cc);color:#0c100d}
.wk-pro ul{margin:0;padding-inline-start:18px;display:grid;gap:4px;font-size:13.5px;line-height:1.5}
.wk-spark{width:100%;height:60px}
.wk-ph{position:relative;width:44px;height:44px;flex:none}.wk-ph>img:first-child,.wk-ph>span{width:44px;height:44px;border-radius:50%;object-fit:cover;display:block;background:#e8eee9;box-shadow:0 0 0 2px var(--cc,#c6ff3d)}
.wk-ph>span{display:grid;place-items:center;font-weight:900;color:#1f7a4c}
.wk-ph .cr{position:absolute;inset-inline-start:-3px;bottom:-3px;width:19px;height:19px;border-radius:50%;background:#fff;padding:1px;object-fit:contain;box-shadow:0 1px 3px #0005}
.wk-feat .who{display:flex;align-items:center;gap:14px;min-width:0}.wk-feat .wk-ph,.wk-feat .wk-ph>img:first-child,.wk-feat .wk-ph>span{width:76px;height:76px}
.wk-feat .wk-ph .cr{width:28px;height:28px}
.wk-rise{display:flex;gap:10px;overflow-x:auto;scrollbar-width:none;padding-bottom:2px}.wk-rise::-webkit-scrollbar{display:none}
.wk-rise a,.wk-rise div{flex:none;width:132px;display:grid;justify-items:center;gap:6px;padding:12px 8px;border-radius:18px;background:var(--sf2);text-decoration:none;color:var(--ink);text-align:center}
.wk-rise .wk-ph,.wk-rise .wk-ph>img:first-child,.wk-rise .wk-ph>span{width:58px;height:58px}
.wk-rise b{font-size:13px;line-height:1.2;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.wk-rise small{color:var(--mute);font-size:11px}
.wk-rise u{text-decoration:none;font-weight:900;color:#1f9d55;font-size:13px}
"""
_SV = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
STAR = _SV + '<path d="m12 3 2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.4l-5.2 2.7 1-5.8L3.5 9.2l5.9-.9L12 3Z"/></svg>'
SEARCH = _SV + '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>'
LIST = _SV + '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/></svg>'
GEAR = _SV + '<path d="M12 20V10M18 20V4M6 20v-4"/></svg>'


def _player_href(lang, r):
    try:
        import club_pages
        if club_pages.has_player(r["id"]):
            return club_pages.player_path(lang, r["id"], r["name"])
    except Exception:
        pass
    return None


PHOTO = "https://media.api-sports.io/football/players/%s.png"
CREST = "https://media.api-sports.io/football/teams/%s.png"


def _photo(r):
    """API-Football player photo with the club crest as a small badge (initial if the photo fails)."""
    crest = ""
    if r.get("team"):
        import league_seo
        crest = (f'<img class="cr" src="{escape(league_seo.small(CREST % r["team"]), quote=True)}" alt="" width="19" height="19" '
                 f'loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.remove()">')
    init = escape((r["name"] or "?")[:1])
    return (f'<span class="wk-ph {r.get("cls", "")}"><img src="{PHOTO % int(r["id"])}" alt="" width="44" height="44" loading="lazy" decoding="async" '
            f'referrerpolicy="no-referrer" onerror="this.outerHTML=\'<span>{init}</span>\'">{crest}</span>')


def _row(lang, r, i=None):
    href = _player_href(lang, r)
    name = (f'<a href="{escape(href, quote=True)}" data-ln="hub"><bdi>{escape(r["name"])}</bdi></a>' if href
            else f'<span style="font-weight:800"><bdi>{escape(r["name"])}</bdi></span>')
    delta = ""
    if r.get("delta"):
        delta = f'<u class="{"up" if r["delta"] > 0 else "dn"}" dir="ltr">{"▲" if r["delta"] > 0 else "▼"} {abs(r["delta"]):.1f}</u>'
    sub = " · ".join(x for x in (tr(lang, "age_n", n=r["age"]), tr(lang, "pos_" + r["pos"]), r["team_name"], r["nat"]) if x)
    return (f'<li><i>{i if i is not None else r.get("rank", "–")}</i>{_photo(r)}<span>{name}<small><bdi>{escape(sub)}</bdi></small></span>'
            f'<span class="wk-ix {r["cls"]}"><b>{r["idx"]:.1f}</b><em>{escape(tr(lang, r["cls"]))}</em>{delta}</span>{wk_follow.button(lang, r["id"])}</li>')


def table(lang, rows, start=1):
    if not rows:
        return f'<p class="wk-empty">{escape(tr(lang, "empty"))}</p>'
    return '<ol class="wk-tbl">' + "".join(_row(lang, r, i) for i, r in enumerate(rows, start)) + "</ol>"


def nav(lang, current=None, rows=None):
    # "rising" has a page only once some player has moved (the server answers 404 otherwise)
    keys = [k for k in LISTS if not (k == "rising" and rows is not None and not any(r.get("delta") for r in rows))]
    items = [("", tr(lang, "hub"))] + [(k, tr(lang, "l_" + k.replace("-", "_"))) for k in keys]
    return '<nav class="wk-lists" aria-label="Wonderkids">' + "".join(
        f'<a href="{escape(path(lang, k or None), quote=True)}"{" aria-current=page" if (k or None) == current else ""}>{escape(t)}</a>'
        for k, t in items) + "</nav>"


def hero(lang, st, title=None, search=True):
    kpis = "".join(f'<div><b>{v}</b><span>{escape(tr(lang, k))}</span></div>' for k, v in
                   (("k_tracked", st["tracked"]), ("k_ranked", st["ranked"]), ("k_countries", st["countries"]), ("k_comps", st["competitions"])))
    box = (f'<div class="wk-search">{SEARCH}<input id="wkQ" type="text" autocomplete="off" enterkeyhint="search" placeholder="{escape(tr(lang, "search"), quote=True)}" '
           f'aria-label="{escape(tr(lang, "search"), quote=True)}"><div class="wk-res" id="wkRes" hidden></div></div>') if search else ""
    h1 = escape(title) if title else f'YALLA90 <b>WONDERKIDS</b>'
    return (f'<section class="wk-hero"><span class="wk-badge">{STAR} YALLA90 TALENT INDEX</span><h1>{h1}</h1>'
            f'<div class="pw">{escape(tr(lang, "tagline"))}</div><p>{escape(tr(lang, "sub"))}</p><div class="wk-kpi">{kpis}</div>{box}</section>')


def method(lang):
    bars = "".join(f'<div class="wk-bar"><span>{escape(tr(lang, "w_" + k))}</span><b>{v}%</b><i style="--w:{v}%"></i></div>' for k, v in WEIGHTS.items())
    cls = "".join(f'<div class="{k}"><span>{escape(tr(lang, k))}</span><em>{t}{"–100" if t == 95 else "+" if t else ""}</em></div>'
                  for t, k in CLASSES)
    return (f'<section class="wk-card"><h2>{GEAR}{escape(tr(lang, "method"))}</h2><div class="wk-bars">{bars}</div>'
            f'<p class="wk-note">{escape(tr(lang, "method_note", m=MIN_MINUTES))}</p></section>'
            f'<section class="wk-card"><h2>{STAR}{escape(tr(lang, "classes"))}</h2><div class="wk-cls">{cls}</div>'
            f'<p class="wk-note">{escape(tr(lang, "classes_note"))}</p></section>')


def search_index(rows):
    return [[r["name"], r["team_name"], r["idx"], r["id"]] for r in rows if r["official"]][:1500]


SCRIPT = """<script>(()=>{const P=__P__,I=__I__,HREF=__H__;const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const nm=s=>s.normalize('NFKD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase();const q=document.getElementById('wkQ'),r=document.getElementById('wkRes');
if(q){q.addEventListener('input',()=>{const v=nm(q.value.trim());if(v.length<2){r.hidden=true;return}const m=I.filter(x=>nm(x[0]+' '+x[1]).includes(v)).slice(0,10);
r.innerHTML=m.length?m.map(x=>`<a href="${HREF[x[3]]||'#'}"><span><b>${esc(x[0])}</b><br><small>${esc(x[1])}</small></span><b>${x[2].toFixed(1)}</b></a>`).join(''):'<a>—</a>';r.hidden=false});
document.addEventListener('click',e=>{if(!e.target.closest('.wk-search'))r.hidden=true})}
const F=document.getElementById('wkFull');if(!F)return;let t=null;try{t=localStorage.getItem('kp_tok')}catch(e){}const lock=F.querySelector('.wk-lock');
F.querySelector('[data-login]')?.addEventListener('click',()=>{try{localStorage.setItem('y90_return',location.pathname)}catch(e){}location.href=P+'/#login'});
if(!t)return;lock&&(lock.hidden=true);F.insertAdjacentHTML('beforeend','<div class=wk-load>…</div>');
fetch('/api/wonderkids/full?'+new URLSearchParams({l:F.dataset.list,lang:F.dataset.l}),{headers:{Authorization:'Bearer '+t}}).then(x=>x.ok?x.json():Promise.reject(x.status))
.then(j=>{F.innerHTML=j.html;if(window.wkfPaint)wkfPaint()}).catch(s=>{if(window.y90fail)return y90fail(F,lock,s);const l=F.querySelector('.wk-load');if(l)l.remove();lock&&(lock.hidden=false)})})()</script>"""


def _script(lang, rows):
    idx = search_index(rows)
    hrefs = {x[3]: _player_href(lang, {"id": x[3], "name": x[0]}) for x in idx}
    return (SCRIPT.replace("__P__", json.dumps(prefix(lang))).replace("__I__", json.dumps(idx, ensure_ascii=False))
            .replace("__H__", json.dumps({k: v for k, v in hrefs.items() if v}, ensure_ascii=False)))


def gate(lang, key):
    import compare
    return (f'<div id="wkFull" data-list="{escape(key)}" data-l="{escape(lang)}"><section class="wk-card wk-lock"><span style="font-size:30px">🔒</span>'
            f'<b>{escape(compare.tr(lang, "lock_title"))}</b><p>{escape(tr(lang, "lock"))}</p>'
            f'<button class="wk-go" type="button" data-login>{escape(compare.tr(lang, "lock_btn"))}</button></section></div>')


def featured(lang, r, label):
    if not r:
        return ""
    href = _player_href(lang, r)
    tag, attr = ("a", f' href="{escape(href, quote=True)}" data-ln="hub"') if href else ("div", "")
    return (f'<{tag} class="wk-feat"{attr}><small>{escape(label)}</small><div class="r"><span class="who">{_photo(r)}<span><strong><bdi>{escape(r["name"])}</bdi></strong><br>'
            f'<span><bdi>{escape(" · ".join(x for x in (tr(lang, "age_n", n=r["age"]), tr(lang, "pos_" + r["pos"]), r["team_name"]) if x))}</bdi></span></span></span>'
            f'<span class="ix">{r["idx"]:.1f}</span></div><span class="r"><span>{escape(tr(lang, r["cls"]))} · {escape(tr(lang, "conf", n=r["conf"]))}</span>{wk_follow.button(lang, r["id"], big=True)}</span></{tag}>')


def rising_strip(lang, off, n=8):
    """The biggest risers since last week's snapshot (real Talent Index change; hidden when there is none yet)."""
    up = sorted([r for r in off if (r.get("delta") or 0) > 0], key=lambda r: -r["delta"])[:n]
    if not up:
        return ""
    cards = []
    for r in up:
        href = _player_href(lang, r)
        tag, attr = ("a", f' href="{escape(href, quote=True)}" data-ln="hub"') if href else ("div", "")
        cards.append(f'<{tag}{attr}>{_photo(r)}<b><bdi>{escape(r["name"])}</bdi></b><small><bdi>{escape(r["team_name"])}</bdi></small>'
                     f'<u dir="ltr">▲ {r["delta"]:.1f} · {r["idx"]:.1f}</u></{tag}>')
    return (f'<section class="wk-card"><h2>{STAR}{escape(tr(lang, "l_rising"))}<a href="{escape(path(lang, "rising"), quote=True)}">'
            f'{escape(tr(lang, "see_all"))} →</a></h2><div class="wk-rise">{"".join(cards)}</div></section>')


def hub(lang, rows, young_of_week=None):
    """Public hub: counts, the top 10, categories and the method; the full lists need a free account."""
    import internal_links, sharecards
    st = stats(rows)
    off = [r for r in rows if r["official"]]
    cats = "".join(f'<a href="{escape(path(lang, k), quote=True)}"><b>{escape(tr(lang, "cat_" + k))}</b><small>{escape(tr(lang, "l_" + k))}</small>'
                   f'<span>{escape(tr(lang, "n_players", n=len(select(rows, k))))}</span></a>' for k, _, _ in CATEGORIES)
    yw = ""
    if young_of_week:
        yw = featured(lang, young_of_week, tr(lang, "young_week"))
    body = (f"<style>{CSS}</style><div class='wk'>{hero(lang, st)}{nav(lang, None, rows)}"
            + (featured(lang, off[0], tr(lang, "top_talent")) if off else "") + '<div id="wkMine"></div>' + yw +
            f'<section class="wk-card"><h2>{LIST}{escape(tr(lang, "l_top_100"))}<a href="{escape(path(lang, "top-100"), quote=True)}">{escape(tr(lang, "see_all"))} →</a></h2>'
            f'{table(lang, off[:10])}</section>' + rising_strip(lang, off) + (sharecards.widget(lang, f"/share/pillar/wonderkids.png?lang={lang}", "yalla90-wonderkids") if off else "") +
            f'<section class="wk-card"><h2>{STAR}{escape(tr(lang, "categories"))}</h2><div class="wk-cats">{cats}</div></section>'
            + gate(lang, "hub") + method(lang) + "</div>")
    return body + _script(lang, rows) + wk_follow.assets(lang) + internal_links.BEACON


def list_page(lang, rows, key, title):
    st = stats(rows)
    picked = select(rows, key)
    preview = table(lang, picked[:5])
    note = ""
    if key == "hidden-gems":
        note = f'<p class="wk-note">{escape(tr(lang, "gems_note"))}</p>'
    if key == "rising":
        note = f'<p class="wk-note">{escape(tr(lang, "rising_note"))}</p>'
    return (f"<style>{CSS}</style><div class='wk'>{hero(lang, st, title, search=False)}{nav(lang, key, rows)}"
            f'<section class="wk-card"><h2>{LIST}{escape(title)}</h2>{preview}{note}</section>{gate(lang, key)}{method(lang)}</div>'
            + _script(lang, []) + wk_follow.assets(lang))


def full(lang, rows, key):
    """Everything for signed-in visitors: the complete list, or on the hub every list and the leagues/countries pages."""
    if key == "hub":
        off = [r for r in rows if r["official"]]
        parts = [f'<section class="wk-card"><h2>{LIST}{escape(tr(lang, "l_top_100"))}</h2>{table(lang, off[:100])}</section>']
        for k in ("hidden-gems", "rising"):
            sel = select(rows, k)
            if sel:
                parts.append(f'<section class="wk-card"><h2>{STAR}{escape(tr(lang, "l_" + k.replace("-", "_")))}</h2>{table(lang, sel[:10])}</section>')
        for kind in ("league", "country"):
            g = groups(rows, kind)
            if g:
                parts.append(f'<section class="wk-card"><h2>{LIST}{escape(tr(lang, "by_" + kind))}</h2><div class="wk-groups">' + "".join(
                    f'<a href="{escape(path(lang, k), quote=True)}"><bdi>{escape(name)}</bdi> <small>{n}</small></a>' for k, name, n in g) + "</div></section>")
        watch = [r for r in rows if not r["official"]][:20]
        if watch:
            parts.append(f'<section class="wk-card"><h2>{LIST}{escape(tr(lang, "watchlist"))}</h2>{table(lang, watch)}'
                         f'<p class="wk-note">{escape(tr(lang, "watch_note", m=MIN_MINUTES))}</p></section>')
        return "".join(parts)
    return f'<section class="wk-card">{table(lang, select(rows, key))}</section>'


def list_title(lang, key, rows):
    if key in LISTS:
        return tr(lang, "l_" + key.replace("-", "_"))
    for kind in ("league", "country"):
        for k, name, _ in groups(rows, kind):
            if k == key:
                return tr(lang, "t_" + kind, x=name)
    return None


def profile_card(lang, r, hist=()):
    """Talent Index card for an existing player profile (no duplicate profile pages)."""
    bars = "".join(f'<div class="wk-bar"><span>{escape(tr(lang, "w_" + k))}</span><b>{r["comps"][k]}</b><i style="--w:{r["comps"][k]}%"></i></div>'
                   if k in r["comps"] else f'<div class="wk-bar na"><span>{escape(tr(lang, "w_" + k))}</span><b>—</b><i style="--w:0"></i></div>'
                   for k in WEIGHTS)
    have = {k: v for k, v in r["comps"].items() if k not in ("competition", "minutes")}
    strong = [tr(lang, "w_" + k) for k, v in sorted(have.items(), key=lambda kv: -kv[1])[:2] if v >= 60]
    weak = [tr(lang, "w_" + k) for k, v in sorted(have.items(), key=lambda kv: kv[1])[:2] if v < 50]
    report = ""
    if strong or weak:
        report = "<ul>" + (f'<li>{escape(tr(lang, "strengths"))}: {escape(", ".join(strong))}</li>' if strong else "") + \
                 (f'<li>{escape(tr(lang, "improve"))}: {escape(", ".join(weak))}</li>' if weak else "") + "</ul>"
    spark = ""
    if len(hist) >= 2:
        vals = [v for _, v in hist][-12:]
        lo, hi = min(vals) - 2, max(vals) + 2
        pts = " ".join(f"{i * 100 / (len(vals) - 1):.1f},{60 - (v - lo) / (hi - lo) * 56:.1f}" for i, v in enumerate(vals))
        spark = f'<svg class="wk-spark" viewBox="0 0 100 60" preserveAspectRatio="none"><polyline points="{pts}" fill="none" stroke="#1f7a4c" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>'
    status = tr(lang, "ranked_n", n=r["rank"]) if r.get("rank") else tr(lang, "watch_short", m=MIN_MINUTES)
    return (f'<section class="cp-card wk-pro"><style>{CSS}</style><h2>{escape(tr(lang, "talent_index"))}</h2>'
            f'<div class="top {r["cls"]}"><b>{r["idx"]:.1f}</b><span><em>{escape(tr(lang, r["cls"]))}</em><br><small>{escape(status)} · {escape(tr(lang, "conf", n=r["conf"]))}</small></span></div>'
            f'{wk_follow.button(lang, r["id"], big=True)}<p class="wk-note">{escape(tr(lang, "follow_hint"))}</p>'
            f'{spark}<div class="wk-bars">{bars}</div>{report}<p class="wk-note">{escape(tr(lang, "classes_note"))}</p>'
            f'<a class="cp-more" href="{escape(path(lang), quote=True)}" data-ln="hub">YALLA90 Wonderkids →</a></section>' + wk_follow.assets(lang))


def by_id(rows, pid):
    return next((r for r in rows if str(r["id"]) == str(pid)), None)


def sitemap_urls(origin, langs, rows):
    keys = [None] + list(LISTS) + [k for kind in ("league", "country") for k, _, _ in groups(rows, kind)]
    if not any(r["delta"] for r in rows):
        keys.remove("rising")
    out = []
    for k in keys:
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{"ckb" if l == "ku" else l}" href="{escape(origin + path(l, k))}"/>' for l in langs)
        out.append(f"<url><loc>{escape(origin + path('en', k))}</loc>{alts}<changefreq>weekly</changefreq></url>")
    return out
