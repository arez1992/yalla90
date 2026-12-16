"""Team Comparison Center: two clubs (or national teams) side by side, from real data only.

Sources (all cached; a page view never calls the provider directly):
  * API-Football teams?id (country, founded, stadium, capacity), coachs?team, players/squads?team,
    teams/statistics?league&season&team (season record, home/away, clean sheets, formations, cards),
    fixtures?team&last=10 (recent form), fixtures/headtohead (meetings), standings (league position).
    Missing records are queued for the background collector (match_data), capped by DEMAND_CAP.
  * YALLA90's own tracked matches (match statistics, player index) for advanced numbers and key players.
Nothing is estimated: a missing value is shown as missing. Trophies and market values are not shown because we have
no licensed source for them.
"""
import math
from html import escape

import compare
from compare import tr, prefix, slug, _num, _img

DEMAND = {}
DEMAND_CAP = 80
RIVALRIES = ((50, 33, "Manchester Derby"), (529, 541, "El Clásico"), (165, 157, "Der Klassiker"),
             (489, 505, "Derby della Madonnina"), (611, 645, "Istanbul Derby"), (40, 42, "Liverpool – Arsenal"))
NATIONAL = ((2, 9), (26, 6), (27, 10), (25, 768))
KNOWN = {50: "Manchester City", 33: "Manchester United", 529: "Barcelona", 541: "Real Madrid", 165: "Borussia Dortmund",
         157: "Bayern München", 489: "AC Milan", 505: "Inter", 611: "Fenerbahçe", 645: "Galatasaray", 40: "Liverpool",
         42: "Arsenal", 2: "France", 9: "Spain", 26: "Argentina", 6: "Brazil", 27: "Portugal", 10: "England",
         25: "Germany", 768: "Italy"}
LOGO = "https://media.api-sports.io/football/teams/%s.png"


def read(endpoint, params):
    import match_data
    try:
        return match_data.read(endpoint, params) or []
    except Exception:
        return []


def want(endpoint, params, ttl):
    key = endpoint + "?" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))
    if key not in DEMAND and len(DEMAND) < DEMAND_CAP:
        DEMAND[key] = (endpoint, params, ttl)


def team_path(lang, a, b):
    return f"{prefix(lang)}/compare/teams/{a['id']}-{slug(a['name'])}-vs-{b['id']}-{slug(b['name'])}"


def basic(tid, site):
    """Name and logo without any provider call (site data, cached teams?id, well-known ids)."""
    row = ((site or {}).get("teams") or {}).get(str(tid)) or []
    info = (read("teams", {"id": str(tid)}) or [{}])[0]
    name = (row[0] if row else None) or ((info.get("team") or {}).get("name")) or KNOWN.get(int(tid))
    if not name:
        return None
    logo = (row[4] if len(row) > 4 and row[4] else None) or (info.get("team") or {}).get("logo") or LOGO % tid
    return {"id": int(tid), "name": name, "logo": logo}


def _season_stats(st):
    if not isinstance(st, dict) or not st.get("fixtures"):
        return None
    fx, gl = st.get("fixtures") or {}, st.get("goals") or {}
    g = lambda d, *ks: _dig(d, *ks)
    out = {"played": g(fx, "played", "total"), "wins": g(fx, "wins", "total"), "draws": g(fx, "draws", "total"),
           "losses": g(fx, "loses", "total"), "gf": g(gl, "for", "total", "total"), "ga": g(gl, "against", "total", "total"),
           "cs": g(st, "clean_sheet", "total"), "fts": g(st, "failed_to_score", "total"),
           "home_p": g(fx, "played", "home"), "home_w": g(fx, "wins", "home"), "away_p": g(fx, "played", "away"),
           "away_w": g(fx, "wins", "away"), "pen": g(st, "penalty", "scored", "total"), "form": st.get("form") or "",
           "league": (st.get("league") or {}).get("name") or "", "season": (st.get("league") or {}).get("season"),
           "lineups": [(x.get("formation"), x.get("played")) for x in st.get("lineups") or [] if x.get("formation")]}
    yc = sum((v or {}).get("total") or 0 for v in ((st.get("cards") or {}).get("yellow") or {}).values())
    out["yc"] = yc if (st.get("cards") or {}).get("yellow") else None
    if not out["played"]:
        return None
    return _derive(out)


def _dig(d, *ks):
    for k in ks:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d if isinstance(d, (int, float)) else None


def _derive(s):
    p = s.get("played") or 0
    if p:
        if s.get("wins") is not None and s.get("draws") is not None:
            s["pts"] = s["wins"] * 3 + s["draws"]
            s["winrate"] = round(s["wins"] * 100 / p)
        s["gf_pm"] = round(s["gf"] / p, 2) if s.get("gf") is not None else None
        s["ga_pm"] = round(s["ga"] / p, 2) if s.get("ga") is not None else None
    s["home_wr"] = round(s["home_w"] * 100 / s["home_p"]) if s.get("home_p") else None
    s["away_wr"] = round(s["away_w"] * 100 / s["away_p"]) if s.get("away_p") else None
    return s


def _recent(tid, site):
    """Last finished matches, newest last: from fixtures?team&last=10, else from YALLA90's own results."""
    rows = []
    for f in read("fixtures", {"team": str(tid), "last": "10"}):
        try:
            fx, tm, gl = f["fixture"], f["teams"], f["goals"]
            if fx["status"]["short"] not in ("FT", "AET", "PEN") or type(gl["home"]) is not int or type(gl["away"]) is not int:
                continue
            home = tm["home"]["id"] == int(tid)
            rows.append({"id": str(fx["id"]), "date": fx["date"], "home": home, "gf": gl["home"] if home else gl["away"],
                         "ga": gl["away"] if home else gl["home"], "opp": tm["away" if home else "home"]["name"]})
        except (KeyError, TypeError):
            continue
    if not rows:
        for m in (site or {}).get("past", []):
            if m.get("hg") is None or str(tid) not in (str(m.get("hk")), str(m.get("ak"))):
                continue
            home = str(m["hk"]) == str(tid)
            other = m["ak"] if home else m["hk"]
            rows.append({"id": str(m["id"]).lstrip("p"), "date": m["kickoff"], "home": home, "gf": m["hg"] if home else m["ag"],
                         "ga": m["ag"] if home else m["hg"], "opp": (((site.get("teams") or {}).get(str(other)) or [""])[0])})
    rows.sort(key=lambda r: r["date"])
    return rows[-10:]


def _from_recent(rec):
    if not rec:
        return None
    res = lambda r: "W" if r["gf"] > r["ga"] else "D" if r["gf"] == r["ga"] else "L"
    s = {"played": len(rec), "wins": sum(res(r) == "W" for r in rec), "draws": sum(res(r) == "D" for r in rec),
         "losses": sum(res(r) == "L" for r in rec), "gf": sum(r["gf"] for r in rec), "ga": sum(r["ga"] for r in rec),
         "cs": sum(r["ga"] == 0 for r in rec), "fts": sum(r["gf"] == 0 for r in rec),
         "home_p": sum(r["home"] for r in rec), "home_w": sum(r["home"] and res(r) == "W" for r in rec),
         "away_p": sum(not r["home"] for r in rec), "away_w": sum((not r["home"]) and res(r) == "W" for r in rec),
         "pen": None, "yc": None, "form": "".join(res(r) for r in rec), "lineups": [], "league": "", "season": None}
    return _derive(s)


def _advanced(tid, site):
    import analysis_v2
    games = [{"id": str(m["id"]).lstrip("p")} for m in sorted((site or {}).get("past", []), key=lambda m: m.get("kickoff", ""))
             if m.get("hg") is not None and str(tid) in (str(m.get("hk")), str(m.get("ak")))][-10:]
    if not games:
        return None
    try:
        _, stats, forms, _ = analysis_v2.team_pack(str(tid), games)
        av = analysis_v2.averages(stats)
    except Exception:
        return None
    return av if av.get("n", 0) >= 3 else None


def team(tid, site, season=None):
    """Everything known about one team for the comparison (no invented values)."""
    import club_pages, home_slides
    b = basic(tid, site)
    if not b:
        return None
    info = (read("teams", {"id": str(tid)}) or [{}])[0]
    if not info:
        want("teams", {"id": str(tid)}, 5 * 86400)
    t, venue = info.get("team") or {}, info.get("venue") or {}
    lid = club_pages.team_league(site or {}, str(tid))[0]
    current = home_slides.season(lid) if lid else None
    season = season if isinstance(season, int) and current and current - 2 <= season <= current else current
    out = {**b, "country": t.get("country"), "founded": t.get("founded"), "national": bool(t.get("national")),
           "stadium": venue.get("name"), "capacity": venue.get("capacity"), "city": venue.get("city"), "league_id": lid,
           "league": (((site or {}).get("leagues") or {}).get(str(lid)) or {}).get("name") if lid else None,
           "season": season, "seasons": [current - i for i in range(3)] if current else []}
    # coach
    coaches = read("coachs", {"team": str(tid)})
    if not coaches:
        want("coachs", {"team": str(tid)}, 5 * 86400)
    for c in coaches:
        if any((j.get("team") or {}).get("id") == int(tid) and not j.get("end") for j in c.get("career") or []):
            out["coach"] = c.get("name")
            break
    # squad
    squad = (read("players/squads", {"team": str(tid)}) or [{}])[0].get("players") or []
    if not squad:
        want("players/squads", {"team": str(tid)}, 5 * 86400)
    if squad:
        ages = [p["age"] for p in squad if isinstance(p.get("age"), int)]
        pos = lambda k: sum(1 for p in squad if (p.get("position") or "").startswith(k))
        out["squad"] = {"size": len(squad), "avg_age": round(sum(ages) / len(ages), 1) if ages else None,
                        "u21": sum(1 for a in ages if a < 21), "gks": pos("Goal"), "dfs": pos("Def"), "mfs": pos("Mid"), "fws": pos("Att")}
    # season statistics, previous seasons for the history table
    out["stats"], out["history"] = None, []
    if lid and season:
        raw = (read("teams/statistics", {"league": lid, "season": season, "team": str(tid)}) or [None])[0]
        out["stats"] = _season_stats(raw)
        if raw is None:
            want("teams/statistics", {"league": lid, "season": season, "team": str(tid)}, 12 * 3600)
        for s in out["seasons"]:
            st = _season_stats((read("teams/statistics", {"league": lid, "season": s, "team": str(tid)}) or [None])[0])
            if st:
                out["history"].append((s, st))
            elif s != season:
                want("teams/statistics", {"league": lid, "season": s, "team": str(tid)}, 5 * 86400)
        # league position
        for r in read("standings", {"league": lid, "season": season}):
            for group in ((r.get("league") or {}).get("standings") or []):
                for row in group:
                    if (row.get("team") or {}).get("id") == int(tid):
                        out["position"] = row.get("rank")
    out["recent"] = _recent(tid, site)
    if not read("fixtures", {"team": str(tid), "last": "10"}):
        want("fixtures", {"team": str(tid), "last": "10"}, 12 * 3600)
    out["recent_stats"] = _from_recent(out["recent"])
    out["advanced"] = _advanced(tid, site)
    # key players from YALLA90's tracked matches
    try:
        players, by_team = club_pages.index()
        mine = [players[p] for p in by_team.get(str(tid), ()) if players[p].get("apps")]
        out["injured"] = sum(1 for p in (players[x] for x in by_team.get(str(tid), ())) if p.get("injury"))
        def pick(key):
            best = max(mine, key=lambda p: (p.get(key) or 0, p.get("min") or 0), default=None)
            return best if best and best.get(key) else None
        out["key"] = {"top_scorer": pick("g"), "top_assist": pick("a"), "top_rated": pick("rating")}
    except Exception:
        out["key"], out["injured"] = {}, None
    return out


def h2h(a, b, site):
    x, y = sorted((int(a), int(b)))
    rows = []
    for f in read("fixtures/headtohead", {"h2h": f"{x}-{y}", "last": "10"}):
        try:
            fx, tm, gl = f["fixture"], f["teams"], f["goals"]
            if fx["status"]["short"] in ("FT", "AET", "PEN") and type(gl["home"]) is int:
                rows.append({"id": str(fx["id"]), "date": fx["date"], "h": tm["home"]["id"], "hn": tm["home"]["name"],
                             "a": tm["away"]["id"], "an": tm["away"]["name"], "hg": gl["home"], "ag": gl["away"]})
        except (KeyError, TypeError):
            continue
    if not rows:
        want("fixtures/headtohead", {"h2h": f"{x}-{y}", "last": "10"}, 2 * 86400)
        names = (site or {}).get("teams") or {}
        for m in (site or {}).get("past", []):
            if m.get("hg") is not None and {str(m.get("hk")), str(m.get("ak"))} == {str(a), str(b)}:
                rows.append({"id": str(m["id"]).lstrip("p"), "date": m["kickoff"], "h": int(m["hk"]), "hn": (names.get(str(m["hk"])) or [""])[0],
                             "a": int(m["ak"]), "an": (names.get(str(m["ak"])) or [""])[0], "hg": m["hg"], "ag": m["ag"]})
    rows.sort(key=lambda r: r["date"], reverse=True)
    return rows[:10]


def basis(a, b):
    if a.get("stats") and b.get("stats"):
        return "season"
    if a.get("recent_stats") and b.get("recent_stats"):
        return "recent"
    return None


# ---------------------------------------------------------------- analysis (rules on the numbers shown)
def analysis(lang, a, b, sa, sb, meet):
    out = []

    def edge(key, va, vb, rel=0.1, lower=False, fmt="{:g}", **kw):
        if va is None or vb is None or va == vb:
            return
        big, small = max(va, vb), min(va, vb)
        if big and (big - small) / big < rel:
            return
        better_a = (va < vb) if lower else (va > vb)
        who = a if better_a else b
        x, y = (va, vb) if better_a else (vb, va)
        out.append(tr(lang, key, t=who["name"], x=fmt.format(x), y=fmt.format(y), **kw))
    edge("ta_attack", sa.get("gf_pm"), sb.get("gf_pm"))
    edge("ta_defense", sa.get("ga_pm"), sb.get("ga_pm"), lower=True)
    fa, fb = (a.get("recent_stats") or {}), (b.get("recent_stats") or {})
    if fa.get("pts") is not None and fb.get("pts") is not None and fa["played"] == fb["played"] >= 5:
        edge("ta_form", fa["pts"], fb["pts"], rel=0.15, n=fa["played"])
    edge("ta_home", sa.get("home_wr"), sb.get("home_wr"), rel=0.12)
    edge("ta_away", sa.get("away_wr"), sb.get("away_wr"), rel=0.12)
    pa, pb = (a.get("advanced") or {}).get("pos"), (b.get("advanced") or {}).get("pos")
    edge("ta_poss", pa, pb, rel=0.06)
    if len(meet) >= 3:
        wa = sum(1 for m in meet if (m["h"] == a["id"] and m["hg"] > m["ag"]) or (m["a"] == a["id"] and m["ag"] > m["hg"]))
        wb = sum(1 for m in meet if (m["h"] == b["id"] and m["hg"] > m["ag"]) or (m["a"] == b["id"] and m["ag"] > m["hg"]))
        if wa != wb:
            who, x, y = (a, wa, wb) if wa > wb else (b, wb, wa)
            out.append(tr(lang, "ta_h2h", t=who["name"], x=x, y=y, n=len(meet)))
    if a.get("league_id") and b.get("league_id") and a["league_id"] != b["league_id"]:
        out.append(tr(lang, "ta_level"))
    if not [x for x in out if x != tr(lang, "ta_level")]:
        out.append(tr(lang, "ta_even"))
    return out


# ---------------------------------------------------------------- HTML
CSS = """
.tc-chips{display:flex;gap:4px;flex-wrap:wrap;justify-content:flex-end}.tc-chips i{width:26px;height:26px;border-radius:7px;display:grid;place-items:center;font-style:normal;font-weight:800;font-size:12px;color:#fff}
.tc-W{background:#2f8f5b}.tc-D{background:#8a8f98}.tc-L{background:#d1453b}
.tc-fr{display:grid;gap:6px;margin-bottom:12px}.tc-fr b{font-size:14px}
.tc-nav{display:flex;gap:6px;overflow-x:auto;padding:2px 0 8px;scrollbar-width:none;position:sticky;top:0;z-index:5;background:var(--bg,transparent)}
.tc-nav a{flex:none;padding:8px 14px;border-radius:999px;border:1px solid var(--line);background:var(--sf);text-decoration:none;color:var(--ink);font-weight:700;font-size:13px}
.tc-h2h{display:grid;grid-template-columns:1fr 1fr 1fr;text-align:center;margin-bottom:10px}.tc-h2h b{display:block;font-size:30px}
.tc-h2h small{color:var(--mute);font-size:12px}.tc-h2h .a b{color:var(--pa)}.tc-h2h .b b{color:var(--pb)}
.tc-m{display:grid;grid-template-columns:1fr auto 1fr;gap:8px;align-items:center;padding:9px 0;border-top:1px solid var(--line);font-size:13.5px;text-decoration:none;color:inherit}
.tc-m span:last-child{text-align:end}.tc-m b{font-variant-numeric:tabular-nums;padding:2px 8px;border-radius:8px;background:var(--sf2)}
.tc-m small{grid-column:1/-1;color:var(--mute);font-size:11px;text-align:center;margin-top:-4px}
.tc-pitches{display:grid;grid-template-columns:1fr 1fr;gap:10px}.tc-pitch{text-align:center}.tc-pitch svg{width:100%;max-width:200px;border-radius:14px}
.tc-pitch b{display:block}.tc-pitch small{display:block;color:var(--mute);font-size:12px;margin:2px 0 6px}
.tc-forms{font-size:12px;color:var(--mute);margin-top:6px;line-height:1.6}
.tc-keys{display:grid;gap:8px}.tc-key{display:grid;grid-template-columns:1fr auto 1fr;gap:8px;align-items:center}
.tc-key a{display:flex;align-items:center;gap:8px;text-decoration:none;color:inherit;font-size:13px;min-width:0}
.tc-key a:last-child{flex-direction:row-reverse;text-align:end}.tc-key img{width:34px;height:34px;border-radius:50%;object-fit:cover;background:var(--sf2);flex:none}
.tc-key a span{overflow:hidden;text-overflow:ellipsis}.tc-key em{font-style:normal;color:var(--mute);font-size:11px;text-align:center}
.tc-season{display:flex;gap:6px;justify-content:center;margin-top:12px;flex-wrap:wrap}
.tc-season a{padding:6px 12px;border-radius:999px;border:1px solid var(--line);text-decoration:none;color:var(--ink);font-size:13px}
.tc-season a[aria-current]{background:var(--acc,#1f7a4c);color:#fff;border-color:transparent}
.pc-lock{text-align:center}.pc-lock b{display:block;font-size:18px;margin:6px 0}.pc-lock p{color:var(--mute);margin:0 0 12px;line-height:1.5;font-size:14px}
.tc-lg{background:#fff!important}.tc-lg img{object-fit:contain!important;padding:12px;box-sizing:border-box}
.pc-sug img[src*="/teams/"]{object-fit:contain;background:#fff;padding:2px;box-sizing:border-box;border-radius:8px}
.pc-free{display:inline-block;background:color-mix(in srgb,var(--acc,#1f7a4c) 15%,transparent);color:var(--acc,#1f7a4c);border-radius:999px;padding:3px 10px;font-size:12px;font-weight:800}
.pc-load{text-align:center;color:var(--mute);padding:30px}
"""


def _logo(url, alt=""):
    return _img(url, alt)


def preview(lang, a, b):
    head = []
    for cls, t in (("a", a), ("b", b)):
        sub = " · ".join(x for x in (t.get("country"), t.get("league")) if x)
        head.append(f'<a class="{cls}" href="{escape(prefix(lang) + "/team/" + str(t["id"]) + "-" + slug(t["name"]), quote=True)}">'
                    f'<div class="pc-ph tc-lg">{_logo(t.get("logo"), t["name"])}</div>'
                    f'<strong><bdi>{escape(t["name"])}</bdi></strong><small><bdi>{escape(sub)}</bdi></small></a>')
    out = [f'<section class="pc-card" id="tc-ov"><div class="pc-vs">{head[0]}<span class="pc-vsl">{escape(tr(lang, "vs").upper())}</span>{head[1]}</div>']
    seasons = [s for s in a.get("seasons") or [] if s in (b.get("seasons") or [])]
    if seasons:
        out.append(f'<nav class="tc-season" aria-label="{escape(tr(lang, "season"), quote=True)}">' + "".join(
            f'<a href="?season={s}"{" aria-current=page" if s == a.get("season") else ""}>{s}/{str(s + 1)[-2:]}</a>' for s in seasons) + "</nav>")
    out.append("</section>")
    rows = []
    sq = lambda t, k: (t.get("squad") or {}).get(k)
    for key, f in (("country", lambda t: t.get("country")), ("founded", lambda t: t.get("founded")),
                   ("stadium", lambda t: t.get("stadium")), ("capacity", lambda t: f'{t["capacity"]:,}' if t.get("capacity") else None),
                   ("coach", lambda t: t.get("coach")), ("league", lambda t: t.get("league")),
                   ("position", lambda t: f'#{t["position"]}' if t.get("position") else None),
                   ("squad_size", lambda t: sq(t, "size")), ("avg_age", lambda t: sq(t, "avg_age"))):
        va, vb = f(a), f(b)
        if va is None and vb is None:
            continue
        rows.append(f'<div><span><bdi>{escape(str(va if va is not None else "—"))}</bdi></span><span>{escape(tr(lang, key))}</span>'
                    f'<span><bdi>{escape(str(vb if vb is not None else "—"))}</bdi></span></div>')
    if rows:
        out.append(f'<section class="pc-card"><h2>{escape(tr(lang, "t_profile"))}</h2><div class="pc-bio">{"".join(rows)}</div></section>')
    else:
        out.append(f'<section class="pc-card"><p class="pc-none">{escape(tr(lang, "preparing"))}</p></section>')
    return "".join(out)


def _bars(lang, rows):
    out = []
    for label, va, vb, lower, unit in rows:
        if va is None and vb is None:
            continue
        top = max(abs(va or 0), abs(vb or 0)) or 1
        best = None if va is None or vb is None or va == vb else ((va < vb) if lower else (va > vb))
        out.append(f'<div class="pc-row"><div class="pc-top"><b class="{"w" if best is True else ""}">{_num(va)}{unit if va is not None else ""}</b>'
                   f'<span>{escape(tr(lang, label))}</span><b class="{"wb" if best is False else ""}">{_num(vb)}{unit if vb is not None else ""}</b></div>'
                   f'<div class="pc-bars"><i style="--w:{(va or 0) / top * 100:.0f}%"></i><i style="--w:{(vb or 0) / top * 100:.0f}%"></i></div></div>')
    return "".join(out)


def _pitch(formation):
    try:
        lines = [int(x) for x in formation.split("-")]
    except (ValueError, AttributeError):
        return ""
    if not 3 <= sum(lines) + 1 <= 11 or not lines:
        return ""
    W, H = 200, 260
    dots = [f'<circle cx="{W / 2}" cy="{H - 22}" r="9" fill="#f2c94c" stroke="#0003"/>']
    for i, n in enumerate(lines):
        y = H - 22 - (i + 1) * (H - 50) / len(lines)
        for j in range(n):
            dots.append(f'<circle cx="{W * (j + 1) / (n + 1):.1f}" cy="{y:.1f}" r="9" fill="#fff" stroke="#0003"/>')
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{escape(formation)}"><rect width="{W}" height="{H}" fill="#2f6b46"/>'
            f'<g fill="none" stroke="#ffffff88" stroke-width="1.5"><rect x="8" y="8" width="{W - 16}" height="{H - 16}"/>'
            f'<line x1="8" y1="{H / 2}" x2="{W - 8}" y2="{H / 2}"/><circle cx="{W / 2}" cy="{H / 2}" r="26"/>'
            f'<rect x="50" y="{H - 48}" width="100" height="40"/><rect x="50" y="8" width="100" height="40"/></g>{"".join(dots)}</svg>')


def _line(series_a, series_b, label_max=None):
    if len(series_a) < 3 or len(series_b) < 3:
        return ""
    W, H, L, T = 320, 140, 26, 10
    n = max(len(series_a), len(series_b))
    hi = max(max(series_a), max(series_b), 1)
    X = lambda i, k: L + (W - L - 10) * ((n - k + i) / max(1, n - 1))
    Y = lambda v: T + (H - T - 18) * (1 - v / hi)
    line = lambda s, cls: (f'<polyline class="{cls}" points="{" ".join(f"{X(i, len(s)):.1f},{Y(v):.1f}" for i, v in enumerate(s))}"/>'
                           + "".join(f'<circle class="{cls}" cx="{X(i, len(s)):.1f}" cy="{Y(v):.1f}" r="3"/>' for i, v in enumerate(s)))
    ticks = "".join(f'<line x1="{L}" x2="{W - 6}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="pc-grid"/><text x="{L - 6}" y="{Y(v) + 4:.1f}" text-anchor="end" class="pc-ax">{v:g}</text>'
                    for v in sorted({0, hi}))
    return f'<svg viewBox="0 0 {W} {H}" class="pc-form" role="img">{ticks}{line(series_a, "pc-la")}{line(series_b, "pc-lb")}</svg>'


RADAR = (("ax_attack", lambda s, v: _cap(s.get("gf_pm"), 2.5)),
         ("ax_defense", lambda s, v: None if s.get("ga_pm") is None else max(0, round(100 - s["ga_pm"] / 2.0 * 100))),
         ("ax_poss", lambda s, v: _cap((v or {}).get("pos"), 65)), ("ax_pas", lambda s, v: _cap((v or {}).get("acc"), 90)),
         ("ax_gk", lambda s, v: _cap(s["cs"] * 100 / s["played"], 50) if s.get("cs") is not None and s.get("played") else None),
         ("ax_cons", lambda s, v: _cap(s["pts"] / s["played"], 2.5) if s.get("pts") is not None and s.get("played") else None))


def _cap(v, top):
    return None if v is None else round(min(1.0, max(0.0, v / top)) * 100)


def body(lang, a, b, site, premium=True):
    """The full comparison (signed-in visitors; the deep parts need Premium)."""
    kind = basis(a, b)
    out = [f"<style>{CSS}</style>"]
    out.append('<nav class="tc-nav">' + "".join(f'<a href="#{i}">{escape(tr(lang, k))}</a>' for i, k in
                                                (("tc-st", "stats_tab"), ("tc-h2h", "h2h"), ("tc-fm", "t_form"), ("tc-tc", "t_tactics"), ("tc-sq", "t_squad"))
                                                if premium or i not in ("tc-fm", "tc-tc"))
               + ("" if premium else '<a href="#tc-pm">★ Premium</a>') + "</nav>")
    sa = (a.get("stats") if kind == "season" else a.get("recent_stats")) or {}
    sb = (b.get("stats") if kind == "season" else b.get("recent_stats")) or {}
    if kind:
        lab = (lambda t: tr(lang, "basis_season", s=f'{t["stats"]["season"]}/{str(t["stats"]["season"] + 1)[-2:]}', c=t["stats"]["league"])) \
            if kind == "season" else (lambda t: tr(lang, "basis_last", n=t["recent_stats"]["played"]))
        rows = [("played", sa.get("played"), sb.get("played"), False, ""), ("wins", sa.get("wins"), sb.get("wins"), False, ""),
                ("draws", sa.get("draws"), sb.get("draws"), False, ""), ("losses", sa.get("losses"), sb.get("losses"), True, ""),
                ("gf", sa.get("gf"), sb.get("gf"), False, ""), ("ga", sa.get("ga"), sb.get("ga"), True, ""),
                ("cs", sa.get("cs"), sb.get("cs"), False, ""), ("fts", sa.get("fts"), sb.get("fts"), True, ""),
                ("pts", sa.get("pts"), sb.get("pts"), False, ""), ("winrate", sa.get("winrate"), sb.get("winrate"), False, "%"),
                ("gf_pm", sa.get("gf_pm"), sb.get("gf_pm"), False, ""), ("ga_pm", sa.get("ga_pm"), sb.get("ga_pm"), True, ""),
                ("yc", sa.get("yc"), sb.get("yc"), True, "")]
        out.append(f'<section class="pc-card" id="tc-st"><h2>{escape(tr(lang, "t_stats"))}</h2>'
                   f'<div class="pc-basis"><span>{escape(lab(a))}</span><span>{escape(lab(b))}</span></div>{_bars(lang, rows)}</section>')
    va, vb = a.get("advanced"), b.get("advanced")
    if va and vb and premium:
        rows = [("poss", va.get("pos"), vb.get("pos"), False, "%"), ("pacc", va.get("acc"), vb.get("acc"), False, "%"),
                ("shots_pm", va.get("sh"), vb.get("sh"), False, ""), ("sot_pm", va.get("on"), vb.get("on"), False, ""),
                ("xg_pm", va.get("xg"), vb.get("xg"), False, ""), ("corners_pm", va.get("cor"), vb.get("cor"), False, ""),
                ("fouls_pm", va.get("fou"), vb.get("fou"), True, "")]
        out.append(f'<section class="pc-card"><h2>{escape(tr(lang, "t_adv"))}</h2>{_bars(lang, rows)}<p class="pc-note">{escape(tr(lang, "adv_note"))}</p></section>')
    if kind and premium:
        rad = [(k, fa, fb) for k, fn in RADAR for fa, fb in [(fn(sa, va), fn(sb, vb))] if fa is not None and fb is not None]
        if len(rad) >= 3:
            out.append(f'<section class="pc-card"><h2>{escape(tr(lang, "t_radar"))}</h2>{compare.radar_svg(lang, rad)}'
                       f'<div class="pc-leg"><span><i style="background:var(--pa)"></i><bdi>{escape(a["name"])}</bdi></span>'
                       f'<span><i style="background:var(--pb)"></i><bdi>{escape(b["name"])}</bdi></span></div>'
                       '</section>')
    # head to head
    meet = h2h(a["id"], b["id"], site)
    if meet:
        wa = sum(1 for m in meet if (m["h"] == a["id"] and m["hg"] > m["ag"]) or (m["a"] == a["id"] and m["ag"] > m["hg"]))
        wb = sum(1 for m in meet if (m["h"] == b["id"] and m["hg"] > m["ag"]) or (m["a"] == b["id"] and m["ag"] > m["hg"]))
        import seo
        known = set(seo.fixtures(site or {}))
        items = []
        for m in meet:
            inner = (f'<span><bdi>{escape(m["hn"])}</bdi></span><b dir="ltr">{m["hg"]} – {m["ag"]}</b><span><bdi>{escape(m["an"])}</bdi></span>'
                     f'<small>{escape(m["date"][:10])}</small>')
            items.append(f'<a class="tc-m" href="{escape(seo.path(lang, m["id"]), quote=True)}">{inner}</a>' if m["id"] in known else f'<div class="tc-m">{inner}</div>')
        out.append(f'<section class="pc-card" id="tc-h2h"><h2>{escape(tr(lang, "h2h"))} · <small>{escape(tr(lang, "h2h_last", n=len(meet)))}</small></h2>'
                   f'<div class="tc-h2h"><div class="a"><b>{wa}</b><small>{escape(tr(lang, "wins_of", t=a["name"]))}</small></div>'
                   f'<div><b>{len(meet) - wa - wb}</b><small>{escape(tr(lang, "draws"))}</small></div>'
                   f'<div class="b"><b>{wb}</b><small>{escape(tr(lang, "wins_of", t=b["name"]))}</small></div></div>{"".join(items)}</section>')
    # recent form
    ra, rb = a.get("recent") or [], b.get("recent") or []
    if ra and rb and premium:
        res = lambda r: "W" if r["gf"] > r["ga"] else "D" if r["gf"] == r["ga"] else "L"
        chips = lambda t, rec: (f'<div class="tc-fr"><b><bdi>{escape(t["name"])}</bdi></b><div class="tc-chips" dir="ltr">'
                                + "".join(f'<i class="tc-{res(r)}" title="{escape(r["opp"] or "")} {r["gf"]}-{r["ga"]}">{res(r)}</i>' for r in rec) + "</div></div>")
        out.append(f'<section class="pc-card" id="tc-fm"><h2>{escape(tr(lang, "t_form"))}</h2>{chips(a, ra)}{chips(b, rb)}'
                   + (f'<h2 style="margin-top:6px">{escape(tr(lang, "g"))}</h2>{gl}'
                      f'<div class="pc-leg"><span><i style="background:var(--pa)"></i><bdi>{escape(a["name"])}</bdi></span>'
                      f'<span><i style="background:var(--pb)"></i><bdi>{escape(b["name"])}</bdi></span></div>' if (gl := _line([r["gf"] for r in ra], [r["gf"] for r in rb])) else "")
                   + f'<p class="pc-note">{escape(tr(lang, "basis_last", n=max(len(ra), len(rb))))}</p></section>')
    # home and away
    if premium and kind and any(x is not None for x in (sa.get("home_wr"), sb.get("home_wr"), sa.get("away_wr"), sb.get("away_wr"))):
        rows = [("home", sa.get("home_wr"), sb.get("home_wr"), False, "%"), ("away", sa.get("away_wr"), sb.get("away_wr"), False, "%")]
        out.append(f'<section class="pc-card"><h2>{escape(tr(lang, "home_away"))} · {escape(tr(lang, "winrate"))}</h2>{_bars(lang, rows)}</section>')
    # tactics
    la, lb = (a.get("stats") or {}).get("lineups") or [], (b.get("stats") or {}).get("lineups") or []
    if (la or lb) and premium:
        def side(t, ln):
            if not ln:
                return f'<div class="tc-pitch"><b><bdi>{escape(t["name"])}</bdi></b><small>—</small></div>'
            top = sorted(ln, key=lambda x: -(x[1] or 0))
            return (f'<div class="tc-pitch"><b><bdi>{escape(t["name"])}</bdi></b><small dir="ltr">{escape(top[0][0])}</small>{_pitch(top[0][0])}'
                    f'<div class="tc-forms" dir="ltr">' + " · ".join(f"{escape(f)} ({n})" for f, n in top[:3]) + "</div></div>")
        out.append(f'<section class="pc-card" id="tc-tc"><h2>{escape(tr(lang, "t_tactics"))} · <small>{escape(tr(lang, "most_used"))}</small></h2>'
                   f'<div class="tc-pitches">{side(a, la)}{side(b, lb)}</div></section>')
    # squad
    qa, qb = a.get("squad") or {}, b.get("squad") or {}
    rows = [(k, qa.get(k), qb.get(k), False, "") for k in ("size", "avg_age", "u21", "gks", "dfs", "mfs", "fws")] if qa and qb else []
    labels = {"size": "squad_size", "avg_age": "avg_age", "u21": "under21"}
    rows = [(labels.get(k, k), x, y, lo, u) for k, x, y, lo, u in rows]
    if a.get("injured") is not None and b.get("injured") is not None and (a["injured"] or b["injured"]):
        rows.append(("injured", a.get("injured"), b.get("injured"), True, ""))
    keys = ""
    import club_pages
    for k in ("top_scorer", "top_assist", "top_rated"):
        pa, pb = (a.get("key") or {}).get(k), (b.get("key") or {}).get(k)
        if not pa and not pb:
            continue
        val = lambda p: "" if not p else (f'{p["g"]}' if k == "top_scorer" else f'{p["a"]}' if k == "top_assist" else f'{p["rating"]}' if p.get("rating") else "")
        cell = lambda p: ("<span></span>" if not p else f'<a href="{escape(club_pages.player_path(lang, p["id"], p["name"]), quote=True)}">'
                          f'{_img(p.get("photo"))}<span><bdi>{escape(p["name"])}</bdi> <b>{val(p)}</b></span></a>')
        keys += f'<div class="tc-key">{cell(pa)}<em>{escape(tr(lang, k))}</em>{cell(pb)}</div>'
    if any(x is not None or y is not None for _, x, y, _, _ in rows) or keys:
        out.append(f'<section class="pc-card" id="tc-sq"><h2>{escape(tr(lang, "t_squad"))}</h2>{_bars(lang, rows)}'
                   + (f'<div class="tc-keys" style="margin-top:12px">{keys}</div>' if keys else "") + "</section>")
    # season by season (only seasons we actually have)
    ha, hb = dict(a.get("history") or []), dict(b.get("history") or [])
    both = sorted(set(ha) & set(hb))
    if len(both) >= 2 and premium:
        out.append(f'<section class="pc-card"><h2>{escape(tr(lang, "t_history"))} · {escape(tr(lang, "winrate"))}</h2>'
                   + _bars_seasons(both, ha, hb) + "</section>")
    if not premium:
        import premium_gate
        out.append('<div id="tc-pm">' + premium_gate.lock(lang, "teams") + "</div>")
        return "".join(out)
    lines = analysis(lang, a, b, sa, sb, meet)
    out.append(f'<section class="pc-card"><h2>🧠 {escape(tr(lang, "analysis"))}</h2><ul class="pc-an">'
               + "".join(f"<li>{escape(x)}</li>" for x in lines) + f'</ul><p class="pc-note">{escape(tr(lang, "s_based"))}</p></section>')
    return "".join(out)


def _bars_seasons(seasons, ha, hb):
    out = []
    for s in seasons:
        va, vb = ha[s].get("winrate"), hb[s].get("winrate")
        top = max(va or 0, vb or 0) or 1
        out.append(f'<div class="pc-row"><div class="pc-top"><b>{_num(va)}%</b><span>{s}/{str(s + 1)[-2:]}</span><b>{_num(vb)}%</b></div>'
                   f'<div class="pc-bars"><i style="--w:{(va or 0) / top * 100:.0f}%"></i><i style="--w:{(vb or 0) / top * 100:.0f}%"></i></div></div>')
    return "".join(out)


def picker(lang, a=None, b=None):
    def slot(cls, n, t):
        return (f'<div class="pc-slot {cls}" data-slot="{cls}" data-id="{t["id"] if t else ""}" data-slug="{escape(slug(t["name"])) if t else ""}">'
                f'<div class="pc-ph tc-lg">{_logo(t.get("logo"), t["name"]) if t else compare.SHIELD}</div>'
                f'<strong data-name>{escape(t["name"]) if t else escape(tr(lang, "team_n", n=n))}</strong>'
                f'<label class="pc-sw">{compare.SEARCH}<input class="pc-in" type="text" autocomplete="off" enterkeyhint="search" placeholder="{escape(tr(lang, "t_select"), quote=True)}" '
                f'aria-label="{escape(tr(lang, "team_n", n=n), quote=True)}"></label><div class="pc-sug" hidden></div></div>')
    return (f'<section class="pc-card" id="pcPick" data-kind="teams"><h2>{escape(tr(lang, "t_title"))}</h2><div class="pc-pick">{slot("a", 1, a)}<span class="pc-vsb">VS</span>{slot("b", 2, b)}</div>'
            f'<button class="pc-go" type="button" id="pcGo" {"" if a and b else "disabled"}>{escape(tr(lang, "t_compare_btn"))}</button>'
            f'<p class="pc-msg" id="pcMsg" hidden>{escape(tr(lang, "none_selected"))}</p></section>')


def popular(site, views=()):
    pairs, seen = [], set()

    def add(x, y, label=None):
        k = tuple(sorted((int(x), int(y))))
        if x == y or k in seen:
            return
        ta, tb = basic(x, site), basic(y, site)
        if ta and tb:
            seen.add(k)
            pairs.append((ta, tb, label))
    for x, y, label in RIVALRIES:
        add(x, y, label)
    for key in views:
        ab = compare.parse_pair(key)
        if ab:
            add(*ab)
    nat = []
    for x, y in NATIONAL:
        ta, tb = basic(x, site), basic(y, site)
        if ta and tb:
            nat.append((ta, tb, None))
    return pairs, nat


def grid(lang, title, pairs):
    if not pairs:
        return ""
    items = "".join(f'<a href="{escape(team_path(lang, x, y), quote=True)}">' + (f'<span class="lbl">{escape(label)}</span>' if label else "")
                    + compare.duel(lang, x, y, x.get("logo"), y.get("logo"), logo=True) + "</a>" for x, y, label in pairs)
    return f'<section class="pc-card"><h2>{escape(title)}</h2><div class="pc-pop">{items}</div></section>'


def hero(lang):
    return compare.hero_html(lang, tr(lang, "t_center"), tr(lang, "t_tagline"),
                             [tr(lang, k) for k in ("h2h", "t_radar", "t_tactics", "t_form")], compare.SHIELD, free=True)


def landing(lang, site, views=()):
    pairs, nat = popular(site, views)
    return (f"<style>{compare.CSS}{CSS}</style><div class='pc'>{hero(lang)}{picker(lang)}"
            f"{grid(lang, tr(lang, 'rivalries'), pairs)}{grid(lang, tr(lang, 'national'), nat)}</div>{compare.script(lang)}")


def page(lang, a, b, site, views=()):
    pairs, nat = popular(site, views)
    others = [p for p in pairs + nat if {p[0]["id"], p[1]["id"]} != {a["id"], b["id"]}][:8]
    power_html = ""
    if POWER_COMPARE:
        try:
            power_html = POWER_COMPARE(lang, a["id"], b["id"]) or ""
        except Exception:
            power_html = ""
    return (f"<style>{compare.CSS}{CSS}</style><div class='pc'>{preview(lang, a, b)}{power_html}"
            f"{compare.gate(lang, 'team', a['id'], b['id'], a.get('season') or '')}"
            f'<button class="pc-share" id="pcShare" type="button" data-done="{escape(tr(lang, "copied"), quote=True)}">↗ {escape(tr(lang, "share"))}</button>'
            f"{picker(lang, a, b)}{grid(lang, tr(lang, 'popular'), others)}</div>{compare.script(lang)}")


POWER_COMPARE = None   # set by the server: Power Index comparison from the Power Rankings (same data and model)


def indexable(a, b, site, views=()):
    pairs, nat = popular(site, views)
    k = {a, b}
    return any({x["id"], y["id"]} == k for x, y, _ in pairs + nat)


def search(q, site, limit=12):
    q = compare.fold(q).strip()
    if len(q) < 2:
        return []
    names = {int(k): (v[0], v[4] if len(v) > 4 else None) for k, v in ((site or {}).get("teams") or {}).items() if str(k).isdigit() and v}
    for k, v in KNOWN.items():
        names.setdefault(k, (v, None))
    hits = []
    for tid, (name, logo) in names.items():
        f = compare.fold(name)
        if q in f:
            hits.append((not f.startswith(q), len(name), {"id": tid, "name": name, "logo": logo or LOGO % tid, "slug": slug(name)}))
    hits.sort(key=lambda h: (h[0], h[1]))
    return [h[2] for h in hits[:limit]]


def sitemap_urls(origin, langs, site, views=()):
    pairs, nat = popular(site, views)
    urls = []
    for x, y, _ in pairs + nat:
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{"ckb" if l == "ku" else l}" href="{escape(origin + team_path(l, x, y))}"/>' for l in langs)
        urls.append(f"<url><loc>{escape(origin + team_path('en', x, y))}</loc>{alts}<changefreq>weekly</changefreq></url>")
    alts = "".join(f'<xhtml:link rel="alternate" hreflang="{"ckb" if l == "ku" else l}" href="{escape(origin + prefix(l) + "/compare/teams")}"/>' for l in langs)
    urls.insert(0, f"<url><loc>{escape(origin + '/compare/teams')}</loc>{alts}<changefreq>daily</changefreq></url>")
    return "".join(urls)


def prewarm(site):
    """Queue the data for the famous pairs so their pages are complete (runs with the collector, capped)."""
    for x, y, _ in RIVALRIES:
        for t in (x, y):
            team(t, site)
        h2h(x, y, site)
