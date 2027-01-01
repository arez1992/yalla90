"""Player Comparison Center: two players side by side with real statistics only.

Sources, best first (never invented; a missing number is shown as missing, never as zero):
  1. API-Football season statistics with the player's bio (age, nationality, height, weight), from the cached
     players/topscorers, players/topassists and players?id= / players?team= responses (match_data store).
  2. The matches YALLA90 tracks this season (club_pages player index), when either player has no season record.
Both players are always compared on the same basis. Pages for popular pairs are indexed; any other pair is noindex,
so we never publish thousands of thin pages.
"""
import json
import math
import re
import sqlite3
import threading
import time
import unicodedata
import zlib
from contextlib import closing
from html import escape
from pathlib import Path

COPY = json.loads(Path(__file__).with_name("langpacks").joinpath("compare.json").read_text(encoding="utf-8"))
MIN_MINUTES = 270          # below this a per-90 comparison is not fair
DEMAND = {}                # player id -> season wanted (fetched in the background by match_data, capped)
DEMAND_CAP = 60
_LOCK = threading.Lock()
_CACHE = {"at": 0, "profiles": {}, "leaders": {}}
TTL = 1800


def tr(lang, key, **kw):
    text = (COPY.get("ku" if lang == "ckb" else lang) or COPY["en"]).get(key) or COPY["en"][key]
    for k, v in kw.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def prefix(lang):
    return "" if lang == "en" else f"/lang/{lang}"


def slug(name):
    import news
    plain = "".join(ch for ch in unicodedata.normalize("NFKD", name or "") if not unicodedata.combining(ch))
    return news.slug(plain.replace("ø", "o").replace("Ø", "O").replace("ß", "ss")) or "player"


def pair_path(lang, a, b):
    return f"{prefix(lang)}/compare/{a['id']}-{slug(a['name'])}-vs-{b['id']}-{slug(b['name'])}"


def parse_pair(ident):
    m = re.fullmatch(r"(\d{1,9})(?:-[a-z0-9-]*?)?-vs-(\d{1,9})(?:-[a-z0-9-]*)?", ident or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def fold(text):
    text = unicodedata.normalize("NFKD", str(text or "")).casefold()
    return "".join(ch for ch in text if not unicodedata.combining(ch))


# ---------------------------------------------------------------- season records from the API-Football cache
def _f(x):
    try:
        if x in (None, ""):
            return None
        return float(str(x).rstrip("%"))
    except (TypeError, ValueError):
        return None


def _season_block(st):
    """One competition entry of API-Football's player statistics -> our fields (None when not provided)."""
    g = lambda grp, k: _f((st.get(grp) or {}).get(k))
    games = st.get("games") or {}
    minutes = _f(games.get("minutes")) or 0
    return {"league": (st.get("league") or {}).get("name") or "", "league_id": (st.get("league") or {}).get("id"),
            "season": (st.get("league") or {}).get("season"), "team": (st.get("team") or {}).get("id"),
            "team_name": (st.get("team") or {}).get("name") or "", "pos": (games.get("position") or "")[:1] or None,
            "no": games.get("number"), "apps": _f(games.get("appearences")) or 0, "min": minutes,
            "rating": g("games", "rating"), "g": g("goals", "total") or 0, "a": g("goals", "assists") or 0,
            "on": g("shots", "on"), "kp": g("passes", "key"), "pacc": g("passes", "accuracy"),
            "drb": g("dribbles", "success"), "duels": g("duels", "total"), "duelw": g("duels", "won"),
            "tkl": g("tackles", "total"), "int": g("tackles", "interceptions"), "yc": g("cards", "yellow") or 0,
            "rc": g("cards", "red") or 0, "saves": g("goals", "saves"), "conceded": g("goals", "conceded")}


def _age(pl):
    born = ((pl.get("birth") or {}).get("date") or "")[:10]
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", born):
        from datetime import date
        y, m, d = map(int, born.split("-"))
        today = date.today()
        return today.year - y - ((today.month, today.day) < (m, d))
    return pl.get("age") if isinstance(pl.get("age"), int) else None


def _build():
    import match_data
    profiles, leaders = {}, {}
    try:
        uri = match_data.path().resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=3)) as db:
            rows = db.execute("SELECT key,data FROM responses WHERE key LIKE 'players/topscorers?%' OR key LIKE "
                              "'players/topassists?%' OR key LIKE 'players?%'").fetchall()
    except Exception:
        rows = []
    for key, blob in rows:
        try:
            items = json.loads(zlib.decompress(blob))
        except (ValueError, zlib.error):
            continue
        lid = re.search(r"league=(\d+)", key)
        rank = []
        for item in items if isinstance(items, list) else []:
            pl = item.get("player") or {}
            if not pl.get("id"):
                continue
            blocks = [_season_block(st) for st in item.get("statistics") or [] if isinstance(st, dict)]
            blocks = [b for b in blocks if b["min"]]
            prof = profiles.setdefault(pl["id"], {"id": pl["id"], "name": pl.get("name") or "", "photo": pl.get("photo"),
                                                  "season": None})
            for k in ("age", "nationality", "height", "weight"):
                if k == "age":
                    prof["age"] = _age(pl) or prof.get("age")
                elif pl.get(k):
                    prof[k] = pl[k]
            if blocks:
                best = max(blocks, key=lambda b: b["min"])
                if not prof["season"] or best["min"] > prof["season"]["min"]:
                    prof["season"] = best
            rank.append(pl["id"])
        if lid and rank and key.startswith("players/top"):
            kind = "scorers" if "topscorers" in key else "assists"
            leaders.setdefault(lid.group(1), {})[kind] = rank
    return profiles, leaders


def data():
    """(profiles, leaders), rebuilt at most every TTL seconds."""
    with _LOCK:
        if time.time() - _CACHE["at"] > TTL:
            try:
                _CACHE["profiles"], _CACHE["leaders"] = _build()
            except Exception:
                pass
            _CACHE["at"] = time.time()
        return _CACHE["profiles"], _CACHE["leaders"]


# ---------------------------------------------------------------- one player, on a given basis
def player(pid, site=None):
    """Everything we know about a player: bio, season record and tracked record (no invented values)."""
    import club_pages
    profiles, _ = data()
    tracked, _ = club_pages.index()
    s, t = profiles.get(pid), tracked.get(pid)
    if not s and not t:
        return None
    sea = (s or {}).get("season")
    out = {"id": pid, "name": (s or t)["name"] or (t or s)["name"], "photo": (s or {}).get("photo") or (t or {}).get("photo"),
           "team": (t or {}).get("team") or (sea or {}).get("team"), "team_name": (t or {}).get("team_name") or (sea or {}).get("team_name"),
           "pos": ((t or {}).get("pos") or (sea or {}).get("pos") or "")[:1] or None, "no": (t or {}).get("no") or (sea or {}).get("no"),
           "age": (s or {}).get("age"), "nat": (s or {}).get("nationality"), "height": (s or {}).get("height"),
           "weight": (s or {}).get("weight"), "season": sea, "tracked": None, "form": (t or {}).get("form") or []}
    if t and t.get("apps"):
        pacc = round(t["pacc_n"] * 100 / t["pas"]) if t.get("pas") else None
        out["tracked"] = {"apps": t["apps"], "min": t["min"], "g": t["g"], "a": t["a"], "on": t["on"], "kp": t["kp"],
                          "pacc": pacc, "drb": t.get("drb"), "duels": t.get("duels"), "duelw": t.get("duelw"),
                          "tkl": t.get("tkl"), "int": t.get("int"), "yc": t["yc"], "rc": t["rc"], "rating": t["rating"],
                          "saves": t.get("saves"), "conceded": t.get("conceded")}
    if not sea and site is not None:
        want(pid, out["team"], site)
    return out


def want(pid, team, site):
    """Ask the background collector for this player's season record (API-Football players?id=&season=)."""
    if pid in DEMAND or len(DEMAND) >= DEMAND_CAP or not team:
        return
    try:
        import club_pages, home_slides
        lid = club_pages.team_league(site, str(team))[0]
        season = home_slides.season(lid) if lid else None
        if season:
            DEMAND[pid] = season
    except Exception:
        pass


def basis(a, b):
    """'season' when both have an API-Football season record, else 'tracked' when both played tracked matches."""
    if a.get("season") and b.get("season"):
        return "season"
    if a.get("tracked") and b.get("tracked"):
        return "tracked"
    return None


METRICS = (  # key, label, per-90 (count) or rate, lower is better
    ("apps", "apps", False, False), ("min", "min", False, False), ("g", "g", True, False), ("a", "a", True, False),
    ("on", "on", True, False), ("kp", "kp", True, False), ("pacc", "pacc", False, False), ("drb", "drb", True, False),
    ("duelw_pc", "duelw", False, False), ("def", "def", True, False), ("yc", "yc", True, True),
    ("rating", "rating", False, False))
GK = (("saves", "saves", True, False), ("conceded", "conceded", True, True))


def stats(p, kind):
    rec = p.get(kind) or {}
    if not rec:
        return {}
    out = dict(rec)
    out["def"] = (rec.get("tkl") or 0) + (rec.get("int") or 0) if (rec.get("tkl") is not None or rec.get("int") is not None) else None
    out["duelw_pc"] = round(rec["duelw"] * 100 / rec["duels"]) if rec.get("duels") and rec.get("duelw") is not None else None
    if out.get("rating") is not None:
        out["rating"] = round(float(out["rating"]), 2)
    return out


def per90(v, minutes):
    return round(v * 90 / minutes, 2) if v is not None and minutes else None


# ---------------------------------------------------------------- radar (0..100, 100 = elite level per 90)
AXES = (("ax_att", lambda s, m: _mix((per90(s.get("g"), m), 0.8, .6), (per90(s.get("on"), m), 1.8, .4))),
        ("ax_pas", lambda s, m: _mix((per90(s.get("kp"), m), 2.5, .5), (s.get("pacc"), 92, .5))),
        ("ax_drb", lambda s, m: _mix((per90(s.get("drb"), m), 2.5, 1),)),
        ("ax_def", lambda s, m: _mix((per90(s.get("def"), m), 3.5, 1),)),
        ("ax_duel", lambda s, m: _mix((s.get("duelw_pc"), 65, 1),)),
        ("ax_disc", lambda s, m: None if s.get("yc") is None else max(0, round(100 - (per90((s.get("yc") or 0) + 2 * (s.get("rc") or 0), m) or 0) / 0.5 * 100))))


def _mix(*parts):
    have = [(v, cap, w) for v, cap, w in parts if v is not None]
    if not have:
        return None
    total = sum(w for _, _, w in have)
    return round(min(100, sum(min(1.0, v / cap) * w for v, cap, w in have) / total * 100))


def radar_values(sa, sb):
    ma, mb = sa.get("min") or 0, sb.get("min") or 0
    if ma < MIN_MINUTES or mb < MIN_MINUTES:
        return []
    rows = []
    for key, fn in AXES:
        va, vb = fn(sa, ma), fn(sb, mb)
        if va is not None and vb is not None:
            rows.append((key, va, vb))
    return rows if len(rows) >= 3 else []


def radar_svg(lang, rows):
    n, cx, cy, R = len(rows), 160, 150, 105
    pt = lambda i, r: (cx + r * math.sin(2 * math.pi * i / n), cy - r * math.cos(2 * math.pi * i / n))
    grid = "".join(f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in (pt(i, R * k / 4) for i in range(n)))}" class="pc-grid"/>'
                   for k in (1, 2, 3, 4))
    spokes = "".join(f'<line x1="{cx}" y1="{cy}" x2="{pt(i, R)[0]:.1f}" y2="{pt(i, R)[1]:.1f}" class="pc-grid"/>' for i in range(n))
    shape = lambda col, cls: f'<polygon class="{cls}" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in (pt(i, R * row[col] / 100) for i, row in enumerate(rows)))}"/>'
    labels = ""
    for i, (key, va, vb) in enumerate(rows):
        x, y = pt(i, R + 26)
        anchor = "middle" if abs(x - cx) < 8 else ("start" if x > cx else "end")
        labels += (f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" class="pc-ax">{escape(tr(lang, key))}'
                   f'<tspan x="{x:.1f}" dy="15" class="pc-axv"><tspan class="pc-ca">{va}</tspan> · <tspan class="pc-cb">{vb}</tspan></tspan></text>')
    return (f'<svg viewBox="0 0 320 310" class="pc-radar" role="img" aria-label="{escape(tr(lang, "radar"), quote=True)}">'
            f'{grid}{spokes}{shape(1, "pc-pa")}{shape(2, "pc-pb")}{labels}</svg>')


def form_svg(fa, fb):
    if len(fa) < 3 or len(fb) < 3:
        return ""
    W, H, L, T = 320, 150, 30, 12
    n = max(len(fa), len(fb))
    lo = max(0, math.floor(min(r for _, r in fa + fb)) - 1)
    hi = min(10, math.ceil(max(r for _, r in fa + fb)) + 0.5)
    X = lambda i, k: L + (W - L - 10) * ((n - k + i) / max(1, n - 1))
    Y = lambda r: T + (H - T - 22) * (1 - (r - lo) / max(.5, hi - lo))
    line = lambda f, cls: (f'<polyline class="{cls}" points="{" ".join(f"{X(i, len(f)):.1f},{Y(r):.1f}" for i, (_, r) in enumerate(f))}"/>'
                           + "".join(f'<circle class="{cls}" cx="{X(i, len(f)):.1f}" cy="{Y(r):.1f}" r="3"/>' for i, (_, r) in enumerate(f)))
    ticks = "".join(f'<line x1="{L}" x2="{W - 6}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="pc-grid"/><text x="{L - 6}" y="{Y(v) + 4:.1f}" text-anchor="end" class="pc-ax">{v:g}</text>'
                    for v in sorted({lo, round((lo + hi) / 2, 1), hi}))
    return f'<svg viewBox="0 0 {W} {H}" class="pc-form" role="img">{ticks}{line(fa, "pc-la")}{line(fb, "pc-lb")}</svg>'


# ---------------------------------------------------------------- written analysis (rules on the numbers shown)
def analysis(lang, a, b, sa, sb):
    ma, mb = sa.get("min") or 0, sb.get("min") or 0
    if ma < MIN_MINUTES or mb < MIN_MINUTES:
        return [tr(lang, "s_few")]
    out = []

    def edge(key, va, vb, rel=0.15, absolute=0.0, fmt="{:g}"):
        if va is None or vb is None or va == vb:
            return
        big, small = max(va, vb), min(va, vb)
        if big - small <= absolute or (big and (big - small) / big < rel):
            return
        who = a if va > vb else b
        out.append(tr(lang, key, p=who["name"], x=fmt.format(big), y=fmt.format(small)))
    gk = "G" in (a.get("pos"), b.get("pos"))
    if gk:
        edge("s_saves", per90(sa.get("saves"), ma), per90(sb.get("saves"), mb))
    else:
        edge("s_goals", per90(sa.get("g"), ma), per90(sb.get("g"), mb), absolute=0.05)
        edge("s_create", per90(sa.get("kp"), ma), per90(sb.get("kp"), mb), absolute=0.1)
        edge("s_drb", per90(sa.get("drb"), ma), per90(sb.get("drb"), mb), absolute=0.1)
        edge("s_def", per90(sa.get("def"), ma), per90(sb.get("def"), mb), absolute=0.2)
    edge("s_pass", sa.get("pacc"), sb.get("pacc"), rel=0.03, fmt="{:.0f}")
    edge("s_duels", sa.get("duelw_pc"), sb.get("duelw_pc"), rel=0.06, fmt="{:.0f}")
    edge("s_rating", sa.get("rating"), sb.get("rating"), rel=0.015, fmt="{:.2f}")
    if a.get("pos") and b.get("pos") and a["pos"] != b["pos"]:
        out.append(tr(lang, "s_pos"))
    if not [x for x in out if x != tr(lang, "s_pos")]:
        out.append(tr(lang, "s_even"))
    return out


# ---------------------------------------------------------------- search, popular pairs
def search(q, limit=12):
    import club_pages
    q = fold(q).strip()
    if len(q) < 2:
        return []
    profiles, _ = data()
    tracked, _ = club_pages.index()
    seen, hits = set(), []
    for src in (profiles, tracked):
        for pid, r in src.items():
            if pid in seen or q not in fold(r.get("name")):
                continue
            minutes = ((r.get("season") or {}).get("min") if src is profiles else r.get("min")) or 0
            if not minutes:
                continue
            seen.add(pid)
            team = (r.get("season") or {}).get("team_name") if src is profiles else r.get("team_name")
            hits.append((fold(r["name"]).startswith(q), minutes, {"id": pid, "name": r["name"], "team": team or "",
                                                                  "photo": r.get("photo") or "", "slug": slug(r["name"])}))
    hits.sort(key=lambda h: (not h[0], -h[1]))
    return [h[2] for h in hits[:limit]]


def popular(views=(), limit=12):
    """Trending pairs from real page views first, then pairs built from the current scorer and assist leaders."""
    import home_slides
    profiles, leaders = data()
    pairs, seen = [], set()

    def add(x, y):
        if x == y or not (profiles.get(x) or {}).get("season") or not (profiles.get(y) or {}).get("season"):
            return
        k = tuple(sorted((x, y)))
        if k not in seen:
            seen.add(k)
            pairs.append((x, y))
    for key in views:
        ab = parse_pair(key)
        if ab:
            add(*ab)
    tops = []
    for lid in home_slides.BIG:
        ld = leaders.get(lid) or {}
        sc, asst = ld.get("scorers") or [], ld.get("assists") or []
        if len(sc) > 1:
            add(sc[0], sc[1])
        if sc and asst and asst[0] not in sc[:1]:
            add(sc[0], asst[0])
        if sc:
            tops.append(sc[0])
    for i in range(len(tops) - 1):
        add(tops[i], tops[i + 1])
    out = []
    for x, y in pairs[:limit]:
        a, b = profiles[x], profiles[y]
        out.append(({"id": x, "name": a["name"], "photo": a.get("photo")}, {"id": y, "name": b["name"], "photo": b.get("photo")}))
    return out


def indexable(a, b, pop):
    k = tuple(sorted((a, b)))
    return any(tuple(sorted((x["id"], y["id"]))) == k for x, y in pop)


# ---------------------------------------------------------------- HTML
CSS = """
.pc{--pa:#22a05a;--pb:#3b82f6;display:grid;gap:16px;margin-top:6px}
.pc-hero{background:#0f1411;color:#fff;border-radius:26px;padding:22px 18px 20px;position:relative;overflow:hidden;text-align:center;isolation:isolate}
.pc-hero:before{content:"";position:absolute;inset:-30% auto auto -25%;width:320px;height:320px;background:radial-gradient(closest-side,#22a05a55,transparent);z-index:-1}
.pc-hero:after{content:"";position:absolute;inset:auto -25% -40% auto;width:320px;height:320px;background:radial-gradient(closest-side,#3b82f655,transparent);z-index:-1}
.pc-vsart{display:flex;justify-content:center;align-items:center;margin:2px auto 12px}
.pc-vsart i{width:54px;height:54px;border-radius:50%;display:grid;place-items:center;font-style:normal;border:2px solid #ffffff30}
.pc-vsart i svg{width:26px;height:26px;color:#fff}.pc-vsart i:first-child{background:linear-gradient(135deg,#2fbf6c,#17804a);box-shadow:0 8px 24px #22a05a66}
.pc-vsart i:last-child{background:linear-gradient(135deg,#5b9bff,#2563eb);box-shadow:0 8px 24px #3b82f666}
.pc-vsart b{z-index:1;margin:0 -10px;background:#c6ff3d;color:#0f1411;border-radius:999px;padding:5px 9px;font-size:12px;font-weight:900;letter-spacing:.06em;box-shadow:0 0 0 4px #0f1411}
.pc-brand{display:block;color:#c6ff3d;font-weight:900;font-size:12px;letter-spacing:.14em}
.pc-hero h1{margin:6px 0 6px;font-size:clamp(24px,6.6vw,34px);color:#fff;line-height:1.12;letter-spacing:-.01em}.pc-hero p{margin:0 auto;color:#ffffffb3;font-size:14.5px;max-width:460px;line-height:1.45}
.pc-chips{display:flex;justify-content:center;flex-wrap:wrap;gap:6px;margin-top:14px}
.pc-chips span{background:#ffffff12;border:1px solid #ffffff1f;color:#ffffffd8;border-radius:999px;padding:6px 11px;font-size:12px;font-weight:700}
.pc-chips span.free{background:#c6ff3d;color:#0f1411;border-color:#c6ff3d}
.pc-card{background:var(--sf);border:1px solid var(--line);border-radius:22px;padding:16px}
.pc-card h2{margin:0 0 14px;font-size:17px;display:flex;align-items:center;gap:8px}
.pc-card h2:before{content:"";width:4px;height:18px;border-radius:4px;background:linear-gradient(var(--pa),var(--pb))}
.pc-pick{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10px;align-items:stretch;position:relative}
.pc-vsb{align-self:center;width:38px;height:38px;border-radius:50%;display:grid;place-items:center;background:#0f1411;color:#c6ff3d;font-weight:900;font-size:12px;letter-spacing:.04em;box-shadow:0 0 0 4px var(--sf),0 6px 16px #0000002a;position:absolute;left:50%;top:58px;transform:translateX(-50%);z-index:3}
.pc-slot{background:linear-gradient(180deg,color-mix(in srgb,var(--pa) 9%,var(--sf2)),var(--sf2) 60%);border:1px solid color-mix(in srgb,var(--pa) 25%,var(--line));border-radius:20px;padding:16px 10px 12px;text-align:center;position:relative;min-width:0}
.pc-slot.b{background:linear-gradient(180deg,color-mix(in srgb,var(--pb) 9%,var(--sf2)),var(--sf2) 60%);border-color:color-mix(in srgb,var(--pb) 25%,var(--line))}
.pc-slot .pc-ph{width:84px;height:84px;border-radius:50%;margin:0 auto 10px;background:var(--sf);display:grid;place-items:center;overflow:hidden;border:3px solid var(--pa);box-shadow:0 0 0 5px color-mix(in srgb,var(--pa) 15%,transparent)}
.pc-slot.b .pc-ph{border-color:var(--pb);box-shadow:0 0 0 5px color-mix(in srgb,var(--pb) 15%,transparent)}.pc-ph img{width:100%;height:100%;object-fit:cover}
.pc-slot .pc-ph svg{width:34px;height:34px;color:var(--mute);opacity:.7}
.pc-slot strong{display:block;font-size:15.5px;line-height:1.25;min-height:20px;overflow-wrap:anywhere}
.pc-sw{position:relative;display:block;margin-top:12px}.pc-sw svg{position:absolute;inset-inline-start:10px;top:50%;transform:translateY(-50%);width:16px;height:16px;color:var(--mute);pointer-events:none}
.pc-in{width:100%;box-sizing:border-box;min-height:44px;border:1px solid var(--line);border-radius:14px;padding:0 8px 0 30px;font:inherit;font-size:13px;text-overflow:ellipsis;background:var(--sf);color:var(--ink);transition:border-color .15s,box-shadow .15s}
[dir=rtl] .pc-in{padding:0 30px 0 8px}.pc-in:focus{outline:0;border-color:var(--pa);box-shadow:0 0 0 3px color-mix(in srgb,var(--pa) 20%,transparent)}
.pc-slot.b .pc-in:focus{border-color:var(--pb);box-shadow:0 0 0 3px color-mix(in srgb,var(--pb) 20%,transparent)}
.pc-sug{position:absolute;inset-inline:6px;top:calc(100% - 6px);z-index:20;background:var(--sf);border:1px solid var(--line);border-radius:16px;box-shadow:0 18px 40px #0003;max-height:300px;overflow:auto;text-align:start;padding:4px}
.pc-sug button{display:flex;gap:10px;align-items:center;width:100%;padding:8px;min-height:50px;border-radius:12px;text-align:start;background:none;border:0;color:inherit;font:inherit;cursor:pointer}
.pc-sug button:hover{background:var(--sf2)}.pc-sug b{font-size:13.5px}
.pc-sug img{width:34px;height:34px;border-radius:50%;object-fit:cover;background:var(--sf2);flex:none}.pc-sug small{display:block;color:var(--mute);font-size:11.5px}
.pc-go{display:block;width:100%;margin-top:14px;min-height:54px;border-radius:16px;background:linear-gradient(90deg,var(--pa),var(--pb));color:#fff;font-weight:900;font-size:16px;border:0;cursor:pointer;box-shadow:0 10px 24px #3b82f633;letter-spacing:.01em}
.pc-go[disabled]{background:var(--sf2);color:var(--mute);box-shadow:none;cursor:default}
.pc-msg{color:#d14343;font-size:13px;text-align:center;margin:8px 0 0;font-weight:700}
.pc-vs{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:8px;align-items:start;text-align:center;position:relative}
.pc-vs:before{content:"";position:absolute;inset:-16px -16px auto;height:110px;border-radius:22px 22px 0 0;background:linear-gradient(90deg,color-mix(in srgb,var(--pa) 16%,transparent),transparent 45%,transparent 55%,color-mix(in srgb,var(--pb) 16%,transparent));z-index:0}
.pc-vs>*{position:relative;z-index:1}
.pc-vs a{text-decoration:none;color:inherit;min-width:0}.pc-vs .pc-ph{width:92px;height:92px;border-radius:50%;margin:0 auto 10px;overflow:hidden;background:var(--sf2);border:3px solid var(--pa);box-shadow:0 0 0 5px color-mix(in srgb,var(--pa) 15%,transparent)}
.pc-vs .b .pc-ph{border-color:var(--pb);box-shadow:0 0 0 5px color-mix(in srgb,var(--pb) 15%,transparent)}.pc-vs strong{display:block;font-size:16.5px;overflow-wrap:anywhere}.pc-vs small{display:block;color:var(--mute);font-size:12px;margin-top:2px}
.pc-vsl{align-self:center;margin-top:-30px;width:42px;height:42px;border-radius:50%;display:grid;place-items:center;background:#0f1411;color:#c6ff3d;font-size:12px;font-weight:900;box-shadow:0 6px 16px #0000002a}
.pc-bio{display:grid;gap:6px}.pc-bio div{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;padding:10px 12px;border-radius:12px;background:var(--sf2);font-size:14px}
.pc-bio span:nth-child(2){color:var(--mute);font-size:11.5px;text-align:center;padding:0 6px;font-weight:700;text-transform:uppercase;letter-spacing:.03em}
.pc-bio span:first-child{text-align:start;font-weight:800;color:color-mix(in srgb,var(--pa) 70%,var(--ink))}.pc-bio span:last-child{text-align:end;font-weight:800;color:color-mix(in srgb,var(--pb) 70%,var(--ink))}
.pc-tabs{display:flex;gap:4px;background:var(--sf2);border-radius:999px;padding:4px;margin-bottom:12px}
.pc-tabs button{flex:1;min-height:40px;border-radius:999px;font-weight:800;font-size:13.5px;color:var(--mute);border:0;background:none;cursor:pointer}
.pc-tabs button[aria-pressed=true]{background:var(--sf);color:var(--ink);box-shadow:0 1px 4px #0002}
.pc-basis{display:flex;justify-content:space-between;gap:8px;color:var(--mute);font-size:12px;margin:-4px 0 10px}
.pc-row{padding:10px 0;border-bottom:1px solid var(--line)}.pc-row:last-child{border:0}
.pc-row .pc-top{display:grid;grid-template-columns:auto 1fr auto;align-items:baseline;gap:8px}
.pc-row b{font-size:17px;font-variant-numeric:tabular-nums;font-weight:900}.pc-row b.w{color:var(--pa)}.pc-row b.wb{color:var(--pb)}
.pc-row b.w:after,.pc-row b.wb:after{content:" ▲";font-size:10px;vertical-align:middle}
.pc-row span{text-align:center;color:var(--mute);font-size:13px;font-weight:600}
.pc-bars{display:grid;grid-template-columns:1fr 1fr;gap:4px;margin-top:7px}
.pc-bars i{display:block;height:9px;border-radius:9px;background:var(--sf2);position:relative;overflow:hidden}
.pc-bars i:before{content:"";position:absolute;inset-block:0;width:var(--w);border-radius:9px}
.pc-bars i:first-child:before{inset-inline-end:0;background:linear-gradient(270deg,var(--pa),color-mix(in srgb,var(--pa) 60%,#c6ff3d))}.pc-bars i:last-child:before{inset-inline-start:0;background:linear-gradient(90deg,var(--pb),color-mix(in srgb,var(--pb) 60%,#7dd3fc))}
.pc-radar,.pc-form{width:100%;max-width:420px;display:block;margin:0 auto}
.pc-grid{fill:none;stroke:var(--line);stroke-width:1}.pc-ax{font-size:11px;fill:var(--mute)}.pc-axv{font-size:11px;font-weight:700}
.pc-ca{fill:var(--pa)}.pc-cb{fill:var(--pb)}
.pc-pa{fill:#22a05a33;stroke:var(--pa);stroke-width:2}.pc-pb{fill:#3b82f633;stroke:var(--pb);stroke-width:2}
polyline.pc-la{fill:none;stroke:var(--pa);stroke-width:2.5}polyline.pc-lb{fill:none;stroke:var(--pb);stroke-width:2.5}
circle.pc-la{fill:var(--pa)}circle.pc-lb{fill:var(--pb)}
.pc-leg{display:flex;justify-content:center;gap:16px;font-size:13px;margin-top:6px;flex-wrap:wrap}.pc-leg i{display:inline-block;width:10px;height:10px;border-radius:50%;margin-inline-end:6px;vertical-align:middle}
.pc-note{color:var(--mute);font-size:12px;text-align:center;margin:10px 0 0;line-height:1.5}
.pc-an{margin:0;padding:0;list-style:none;display:grid;gap:8px;line-height:1.55;font-size:14.5px}
.pc-an li{background:var(--sf2);border-radius:14px;padding:10px 12px;border-inline-start:3px solid var(--pa)}.pc-an li:nth-child(even){border-inline-start-color:var(--pb)}
.pc-pop{display:grid;gap:8px}@media(min-width:760px){.pc-pop{grid-template-columns:1fr 1fr}}
.pc-pop a{display:grid;gap:6px;padding:12px;border:1px solid var(--line);border-radius:18px;background:var(--sf);text-decoration:none;color:inherit;transition:transform .15s,box-shadow .15s,border-color .15s}
.pc-pop a:hover{transform:translateY(-1px);box-shadow:0 8px 20px #0000000f;border-color:color-mix(in srgb,var(--pb) 35%,var(--line))}
.pc-pop .lbl{font-size:11.5px;font-weight:900;color:var(--mute);text-transform:uppercase;letter-spacing:.06em;text-align:center}
.pc-duel{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);align-items:center;gap:8px}
.pc-duel .x{display:flex;align-items:center;gap:8px;min-width:0}.pc-duel .x.b{flex-direction:row-reverse;text-align:end}
.pc-duel .x b{font-size:13.5px;line-height:1.25;overflow:hidden;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.pc-duel img{width:42px;height:42px;border-radius:50%;object-fit:cover;background:var(--sf2);flex:none;border:2px solid var(--pa)}.pc-duel .x.b img{border-color:var(--pb)}
.pc-duel img.lg{object-fit:contain;background:#fff;padding:3px;box-sizing:border-box}
.pc-duel em{font-style:normal;font-size:11px;font-weight:900;color:var(--mute);background:var(--sf2);border-radius:999px;padding:4px 8px}
.pc-share{display:flex;align-items:center;justify-content:center;gap:8px;width:100%;min-height:48px;border-radius:16px;border:1px solid var(--line);background:var(--sf);font-weight:800;color:var(--ink);cursor:pointer}
.pc-none{color:var(--mute);text-align:center;font-size:14px;margin:6px 0}
.pc-lock{text-align:center}.pc-lock b{display:block;font-size:18px;margin:6px 0}.pc-lock p{color:var(--mute);margin:0 0 12px;line-height:1.5;font-size:14px}
.pc-load{text-align:center;color:var(--mute);padding:30px}
"""

ICON = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<circle cx="9" cy="7" r="4"/><path d="M3 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/><path d="M21 21v-2a4 4 0 0 0-3-3.85"/></svg>')


def _img(url, alt=""):
    if not isinstance(url, str) or not url.startswith("https://media.api-sports.io/"):
        return ""
    return f'<img src="{escape(url, quote=True)}" alt="{escape(alt, quote=True)}" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.remove()">'


def _num(v):
    if v is None:
        return "—"
    return f"{v:g}" if isinstance(v, (int, float)) else str(v)


SEARCH = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true">'
          '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>')
PERSON = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
          '<circle cx="12" cy="8" r="4"/><path d="M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1"/></svg>')
SHIELD = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
          '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>')


def hero_html(lang, title, sub, chips, icon, free=False):
    chip = "".join(f"<span>{escape(c)}</span>" for c in chips) + (f'<span class="free">{escape(tr(lang, "free"))}</span>' if free else "")
    return (f'<section class="pc-hero"><div class="pc-vsart"><i>{icon}</i><b>VS</b><i>{icon}</i></div><span class="pc-brand">YALLA90</span>'
            f'<h1>{escape(title)}</h1><p>{escape(sub)}</p><div class="pc-chips">{chip}</div></section>')


def hero(lang):
    return hero_html(lang, tr(lang, "center"), tr(lang, "tagline") + " " + tr(lang, "sub"),
                     [tr(lang, k) for k in ("per90", "radar", "form", "analysis")], PERSON, free=True)


def picker(lang, a=None, b=None):
    def slot(cls, n, p):
        name = escape(p["name"]) if p else ""
        return (f'<div class="pc-slot {cls}" data-slot="{cls}" data-id="{p["id"] if p else ""}" data-slug="{escape(slug(p["name"])) if p else ""}">'
                f'<div class="pc-ph">{_img(p.get("photo"), p["name"]) if p else PERSON}</div>'
                f'<strong data-name>{name or escape(tr(lang, "player_n", n=n))}</strong>'
                f'<label class="pc-sw">{SEARCH}<input class="pc-in" type="text" autocomplete="off" enterkeyhint="search" placeholder="{escape(tr(lang, "select"), quote=True)}" '
                f'aria-label="{escape(tr(lang, "player_n", n=n) + " · " + tr(lang, "select"), quote=True)}"></label><div class="pc-sug" hidden></div></div>')
    return (f'<section class="pc-card" id="pcPick"><h2>{escape(tr(lang, "title"))}</h2><div class="pc-pick">{slot("a", 1, a)}<span class="pc-vsb">VS</span>{slot("b", 2, b)}</div>'
            f'<button class="pc-go" type="button" id="pcGo" {"" if a and b else "disabled"}>{escape(tr(lang, "compare_btn"))}</button>'
            f'<p class="pc-msg" id="pcMsg" hidden>{escape(tr(lang, "none_selected"))}</p></section>')


def duel(lang, x, y, ia, ib, logo=False):
    pic = lambda u: _img(u).replace("<img ", '<img class="lg" ', 1) if logo else _img(u)
    return (f'<span class="pc-duel"><span class="x a">{pic(ia)}<b><bdi>{escape(x["name"])}</bdi></b></span><em>VS</em>'
            f'<span class="x b">{pic(ib)}<b><bdi>{escape(y["name"])}</bdi></b></span></span>')


def popular_html(lang, pop):
    if not pop:
        return ""
    items = "".join(f'<a href="{escape(pair_path(lang, x, y), quote=True)}">{duel(lang, x, y, x.get("photo"), y.get("photo"))}</a>' for x, y in pop)
    return f'<section class="pc-card"><h2>{escape(tr(lang, "popular"))}</h2><div class="pc-pop">{items}</div></section>'


def script(lang):
    return ("<script>(()=>{const P=" + json.dumps(prefix(lang)) + ";"
            "const esc=s=>String(s).replace(/[&<>\"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
            "const tabs=()=>document.querySelectorAll('[data-pc-tab]').forEach(btn=>btn.onclick=()=>{"
            "document.querySelectorAll('[data-pc-tab]').forEach(x=>x.setAttribute('aria-pressed',x===btn));"
            "document.querySelectorAll('[data-pc-view]').forEach(v=>v.hidden=v.dataset.pcView!==btn.dataset.pcTab)});"
            "const F=document.getElementById('pcFull');if(F){let t=null;try{t=localStorage.getItem('kp_tok')}catch(e){}"
            "const lock=F.querySelector('.pc-lock');F.querySelector('[data-login]')?.addEventListener('click',()=>{"
            "try{localStorage.setItem('y90_return',location.pathname+location.search)}catch(e){}location.href=P+'/#login'});"
            "if(t){lock&&(lock.hidden=true);F.insertAdjacentHTML('beforeend','<div class=pc-load>…</div>');"
            "fetch('/api/compare/full?'+new URLSearchParams({k:F.dataset.k,a:F.dataset.a,b:F.dataset.b,s:F.dataset.s,lang:F.dataset.l}),"
            "{headers:{Authorization:'Bearer '+t}}).then(r=>r.ok?r.json():Promise.reject(r.status)).then(j=>{F.innerHTML=j.html;tabs()})"
            ".catch(s=>{if(window.y90fail)return y90fail(F,lock,s);const l=F.querySelector('.pc-load');if(l)l.remove();lock&&(lock.hidden=false)})}}"
            "const sh=document.getElementById('pcShare');if(sh)sh.addEventListener('click',async()=>{const u=location.href;"
            "try{if(navigator.share){await navigator.share({title:document.title,url:u});return}await navigator.clipboard.writeText(u);"
            "sh.textContent=sh.dataset.done}catch(e){}});"
            "const box=document.getElementById('pcPick');if(!box)return;const teams=box.dataset.kind==='teams';"
            "const go=document.getElementById('pcGo'),msg=document.getElementById('pcMsg');"
            "const ready=()=>{const a=box.querySelector('[data-slot=a]').dataset,b=box.querySelector('[data-slot=b]').dataset;"
            "go.disabled=!(a.id&&b.id)||a.id===b.id;msg.hidden=!(a.id&&b.id&&a.id===b.id)};"
            "box.querySelectorAll('.pc-slot').forEach(s=>{const inp=s.querySelector('input'),sug=s.querySelector('.pc-sug');let tm;"
            "inp.addEventListener('input',()=>{clearTimeout(tm);const q=inp.value.trim();if(q.length<2){sug.hidden=true;return}"
            "tm=setTimeout(async()=>{try{const r=await fetch((teams?'/api/compare/teams/search?q=':'/api/compare/search?q=')+encodeURIComponent(q));const j=await r.json();"
            "sug.innerHTML=j.map(p=>{const img=p.photo||p.logo||'';const sub=p.team||'';return `<button type=button data-id=${p.id} data-slug=${esc(p.slug)} data-name=\"${esc(p.name)}\" data-photo=\"${esc(img)}\">"
            "${img?`<img src=\"${esc(img)}\" alt=\"\" referrerpolicy=no-referrer>`:''}<span><b>${esc(p.name)}</b><small>${esc(sub)}</small></span></button>`}).join('');"
            "sug.hidden=!j.length}catch(e){sug.hidden=true}},220)});"
            "sug.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;s.dataset.id=b.dataset.id;s.dataset.slug=b.dataset.slug;"
            "s.querySelector('[data-name]').textContent=b.dataset.name;const ph=s.querySelector('.pc-ph');"
            "ph.innerHTML=b.dataset.photo?`<img src=\"${esc(b.dataset.photo)}\" alt=\"\" referrerpolicy=no-referrer>`:'';"
            "inp.value='';sug.hidden=true;ready()})});"
            "go.addEventListener('click',()=>{const a=box.querySelector('[data-slot=a]').dataset,b=box.querySelector('[data-slot=b]').dataset;"
            "if(a.id&&b.id&&a.id!==b.id)location.href=`${P}/compare/${teams?'teams/':''}${a.id}-${a.slug}-vs-${b.id}-${b.slug}`});"
            "ready()})()</script>")


def landing(lang, pop):
    return f"<style>{CSS}</style><div class='pc'>{hero(lang)}{picker(lang)}{popular_html(lang, pop)}</div>{script(lang)}"


def _bars(lang, sa, sb, ma, mb, use90, gk):
    rows = []
    for key, label, count, lower in METRICS + (GK if gk else ()):
        va, vb = sa.get(key), sb.get(key)
        if use90:
            if key in ("apps", "min"):
                continue
            if count:
                va, vb = per90(va, ma), per90(vb, mb)
        if va is None and vb is None:
            continue
        top = max(abs(va or 0), abs(vb or 0)) or 1
        wa, wb = (va or 0) / top * 100, (vb or 0) / top * 100
        best = None if va is None or vb is None or va == vb else ((va < vb) if lower else (va > vb))
        unit = "%" if key in ("pacc", "duelw_pc") else ""
        rows.append(f'<div class="pc-row"><div class="pc-top"><b class="{"w" if best is True else ""}">{_num(va)}{unit if va is not None else ""}</b>'
                    f'<span>{escape(tr(lang, label))}</span><b class="{"wb" if best is False else ""}">{_num(vb)}{unit if vb is not None else ""}</b></div>'
                    f'<div class="pc-bars"><i style="--w:{wa:.0f}%"></i><i style="--w:{wb:.0f}%"></i></div></div>')
    return "".join(rows)


def preview(lang, a, b):
    """Public part of a player comparison: who they are (the numbers need a free account)."""
    import club_pages
    vs = []
    for cls, p in (("a", a), ("b", b)):
        href = f' href="{escape(club_pages.player_path(lang, p["id"], p["name"]), quote=True)}"' if club_pages.has_player(p["id"]) else ""
        vs.append(f'<a class="{cls}"{href}><div class="pc-ph">{_img(p.get("photo"), p["name"])}</div>'
                  f'<strong><bdi>{escape(p["name"])}</bdi></strong><small><bdi>{escape(p.get("team_name") or "")}</bdi></small>'
                  + (f'<small>{escape(p["nat"])}</small>' if p.get("nat") else "") + "</a>")
    out = [f'<section class="pc-card"><div class="pc-vs">{vs[0]}<span class="pc-vsl">{escape(tr(lang, "vs").upper())}</span>{vs[1]}</div></section>']
    pos = lambda p: club_pages.t(lang, p["pos"]) if p.get("pos") in ("G", "D", "M", "F") else None
    bio = (("age", lambda p: tr(lang, "years", n=p["age"]) if p.get("age") else None), ("nat", lambda p: p.get("nat")),
           ("height", lambda p: p.get("height")), ("weight", lambda p: p.get("weight")), ("club", lambda p: p.get("team_name")),
           ("pos", pos), ("shirt", lambda p: f'#{p["no"]}' if p.get("no") else None))
    rows = "".join(f'<div><span><bdi>{escape(str(fa))}</bdi></span><span>{escape(tr(lang, k))}</span><span><bdi>{escape(str(fb))}</bdi></span></div>'
                   for k, f in bio for fa, fb in [(f(a) or "—", f(b) or "—")] if (fa, fb) != ("—", "—"))
    if rows:
        out.append(f'<section class="pc-card"><h2>{escape(tr(lang, "profile"))}</h2><div class="pc-bio">{rows}</div></section>')
    return "".join(out)


def body(lang, a, b):
    """The full player comparison (signed-in visitors only)."""
    kind = basis(a, b)
    out = []
    if kind:
        sa, sb = stats(a, kind), stats(b, kind)
        ma, mb = sa.get("min") or 0, sb.get("min") or 0
        gk = "G" in (a.get("pos"), b.get("pos"))
        if kind == "season":
            lab = lambda s: tr(lang, "basis_season", s=f'{s["season"]}/{str(s["season"] + 1)[-2:]}' if isinstance(s.get("season"), int) else s.get("season") or "", c=s.get("league") or "")
            basis_html = f'<div class="pc-basis"><span>{escape(lab(a["season"]))}</span><span>{escape(lab(b["season"]))}</span></div>'
        else:
            basis_html = f'<div class="pc-basis"><span>{escape(tr(lang, "basis_tracked"))}</span></div>'
        out.append(f'<section class="pc-card"><h2>{escape(tr(lang, "title"))}</h2>'
                   f'<div class="pc-tabs" role="group"><button type="button" data-pc-tab="tot" aria-pressed="true">{escape(tr(lang, "total"))}</button>'
                   f'<button type="button" data-pc-tab="p90" aria-pressed="false">{escape(tr(lang, "per90"))}</button></div>{basis_html}'
                   f'<div data-pc-view="tot">{_bars(lang, sa, sb, ma, mb, False, gk)}</div>'
                   f'<div data-pc-view="p90" hidden>{_bars(lang, sa, sb, ma, mb, True, gk)}</div></section>')
        rad = radar_values(sa, sb)
        if rad:
            out.append(f'<section class="pc-card"><h2>{escape(tr(lang, "radar"))}</h2>{radar_svg(lang, rad)}'
                       f'<div class="pc-leg"><span><i style="background:var(--pa)"></i><bdi>{escape(a["name"])}</bdi></span>'
                       f'<span><i style="background:var(--pb)"></i><bdi>{escape(b["name"])}</bdi></span></div>'
                       f'<p class="pc-note">{escape(tr(lang, "radar_note"))}</p></section>')
        fsvg = form_svg(a.get("form") or [], b.get("form") or [])
        if fsvg:
            last = lambda f: f[-1][1] if f else "—"
            out.append(f'<section class="pc-card"><h2>{escape(tr(lang, "form"))}</h2>'
                       f'<div class="pc-leg"><span><i style="background:var(--pa)"></i><bdi>{escape(a["name"])}</bdi> <b>{last(a["form"])}</b></span>'
                       f'<span><i style="background:var(--pb)"></i><bdi>{escape(b["name"])}</bdi> <b>{last(b["form"])}</b></span></div>{fsvg}'
                       f'<p class="pc-note">{escape(tr(lang, "form_note"))}</p></section>')
        lines = analysis(lang, a, b, sa, sb)
        out.append(f'<section class="pc-card"><h2>🧠 {escape(tr(lang, "analysis"))}</h2><ul class="pc-an">'
                   + "".join(f"<li>{escape(x)}</li>" for x in lines) + f'</ul><p class="pc-note">{escape(tr(lang, "s_based"))}</p></section>')
    else:
        missing = [p for p in (a, b) if not p.get("season") and not p.get("tracked")]
        out.append('<section class="pc-card">' + "".join(f'<p class="pc-none"><bdi>{escape(p["name"])}</bdi>: {escape(tr(lang, "no_stats"))}</p>' for p in missing or (a, b)) + "</section>")
    return "".join(out)


def gate(lang, kind, a, b, season=""):
    """Placeholder for the full comparison: loaded for signed-in visitors, otherwise a free sign-up invitation."""
    return (f'<div id="pcFull" data-k="{kind}" data-a="{a}" data-b="{b}" data-s="{escape(str(season))}" data-l="{escape(lang)}">'
            f'<section class="pc-card pc-lock"><span style="font-size:30px">🔒</span><b>{escape(tr(lang, "lock_title"))}</b>'
            f'<p>{escape(tr(lang, "lock_text"))}</p><button class="pc-go" type="button" data-login>{escape(tr(lang, "lock_btn"))}</button></section></div>')


def comparison(lang, a, b, pop):
    out = [f"<style>{CSS}</style><div class='pc'>", preview(lang, a, b), gate(lang, "player", a["id"], b["id"])]
    out.append(f'<button class="pc-share" id="pcShare" type="button" data-done="{escape(tr(lang, "copied"), quote=True)}">↗ {escape(tr(lang, "share"))}</button>')
    out.append(picker(lang, a, b))
    out.append(popular_html(lang, [p for p in pop if {p[0]["id"], p[1]["id"]} != {a["id"], b["id"]}][:8]))
    out.append("</div>" + script(lang))
    return "".join(out)


def sitemap(origin, langs, pop):
    urls = []
    for x, y in pop:
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{"ckb" if l == "ku" else l}" href="{escape(origin + pair_path(l, x, y))}"/>' for l in langs)
        urls.append(f"<url><loc>{escape(origin + pair_path('en', x, y))}</loc>{alts}<changefreq>weekly</changefreq></url>")
    alts = "".join(f'<xhtml:link rel="alternate" hreflang="{"ckb" if l == "ku" else l}" href="{escape(origin + prefix(l) + "/compare")}"/>' for l in langs)
    urls.insert(0, f"<url><loc>{escape(origin + '/compare')}</loc>{alts}<changefreq>daily</changefreq></url>")
    return ('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml">' + "".join(urls) + "</urlset>")
