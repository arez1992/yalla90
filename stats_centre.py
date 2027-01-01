"""Advanced Statistics: rankings and insights for players, teams and leagues.

Built only from real data we already hold: finished matches of the current season (provider cache),
player season records (compare.data) and per-match player statistics of tracked games (club_pages.index).
Nothing is estimated; a missing value is shown as "—" and an empty ranking is not shown at all."""
import json
import threading
import time
from html import escape
from pathlib import Path

COPY = json.loads(Path(__file__).with_name("langpacks").joinpath("stats.json").read_text(encoding="utf-8"))
MIN_MINUTES = 270
MIN_MATCHES = 5
TOP = 10
TTL = 1800
_LOCK = threading.Lock()
_CACHE = {}


def tr(lang, key, **kw):
    import compare
    pack = COPY.get("ku" if lang == "ckb" else lang) or COPY["en"]
    if key in COPY["en"]:
        text = pack.get(key) or COPY["en"][key]
    else:
        text = compare.tr(lang, key)
    for k, v in kw.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def prefix(lang):
    return "" if lang == "en" else f"/lang/{lang}"


def path(lang, lid=None):
    return prefix(lang) + "/stats" + (f"/{lid}" if lid else "")


def _num(v, digits=2):
    if v is None:
        return "—"
    if isinstance(v, float) and not v.is_integer():
        return f"{v:.{digits}f}".rstrip("0").rstrip(".")
    return str(int(v))


# ---------------------------------------------------------------- data
def leagues(site):
    """Domestic leagues we cover (cups are excluded from tables and league comparisons)."""
    return {lid: m for lid, m in (site.get("leagues") or {}).items() if m.get("kind") == "league" and str(lid).isdecimal()}


def results(lid, meta):
    """Finished matches of the current season, cached for TTL seconds."""
    import league_seo
    key = ("res", lid)
    with _LOCK:
        hit = _CACHE.get(key)
        if hit and time.time() - hit[0] < TTL:
            return hit[1]
    try:
        _, rows = league_seo.season_history(str(lid), meta)
    except Exception:
        rows = []
    rows = sorted(rows, key=lambda m: m["kickoff"])
    with _LOCK:
        _CACHE[key] = (time.time(), rows)
    return rows


def team_rows(rows):
    """Per-team season figures from finished matches only."""
    out = {}
    for m in rows:
        for side, tid, name, gf, ga in (("h", m["hk"], m["home"], m["hg"], m["ag"]), ("a", m["ak"], m["away"], m["ag"], m["hg"])):
            r = out.setdefault(tid, {"id": tid, "name": name, "p": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "cs": 0, "fts": 0,
                                     "seq": [], "hp": 0, "hn": 0, "ap": 0, "an": 0})
            pts = 3 if gf > ga else 1 if gf == ga else 0
            r["p"] += 1; r["gf"] += gf; r["ga"] += ga
            r["w" if gf > ga else "d" if gf == ga else "l"] += 1
            r["cs"] += ga == 0; r["fts"] += gf == 0
            r["seq"].append(pts)
            if side == "h":
                r["hp"] += pts; r["hn"] += 1
            else:
                r["ap"] += pts; r["an"] += 1
    for r in out.values():
        r["pts"] = r["w"] * 3 + r["d"]
        r["ppg"] = r["pts"] / r["p"]
        r["gfm"], r["gam"] = r["gf"] / r["p"], r["ga"] / r["p"]
        r["last5"] = sum(r["seq"][-5:]) if r["p"] >= 5 else None
        unb = win = 0
        for x in reversed(r["seq"]):
            if x == 0:
                break
            unb += 1
        for x in reversed(r["seq"]):
            if x != 3:
                break
            win += 1
        r["unbeaten"], r["wins_run"] = unb, win
    return out


def summary(rows):
    n = len(rows)
    if not n:
        return None
    goals = sum(m["hg"] + m["ag"] for m in rows)
    pc = lambda k: round(100 * k / n)
    return {"n": n, "gpm": goals / n, "home": pc(sum(m["hg"] > m["ag"] for m in rows)), "draw": pc(sum(m["hg"] == m["ag"] for m in rows)),
            "away": pc(sum(m["hg"] < m["ag"] for m in rows)), "o25": pc(sum(m["hg"] + m["ag"] > 2 for m in rows)),
            "btts": pc(sum(m["hg"] > 0 and m["ag"] > 0 for m in rows)),
            "cs": pc(sum((m["hg"] == 0) + (m["ag"] == 0) for m in rows) / 2)}


def records(rows, teams):
    if not rows:
        return {}
    big = max(rows, key=lambda m: (abs(m["hg"] - m["ag"]), m["hg"] + m["ag"]))
    high = max(rows, key=lambda m: (m["hg"] + m["ag"], -abs(m["hg"] - m["ag"])))
    unb = max(teams.values(), key=lambda r: r["unbeaten"], default=None)
    win = max(teams.values(), key=lambda r: r["wins_run"], default=None)
    return {"big": big if big["hg"] != big["ag"] else None, "high": high if high["hg"] + high["ag"] else None,
            "unbeaten": unb if unb and unb["unbeaten"] >= 2 else None, "wins": win if win and win["wins_run"] >= 2 else None}


def _players(site, lid=None):
    """Season records (official totals) and tracked per-match records, optionally limited to one league."""
    import club_pages
    import compare
    profiles, _ = compare.data()
    tracked, _ = club_pages.index()
    season = []
    for p in profiles.values():
        s = p.get("season")
        if s and s.get("min") and (lid is None or str(s.get("league_id")) == str(lid)):
            season.append({**s, "id": p["id"], "name": p["name"], "photo": p.get("photo")})
    track = []
    for r in tracked.values():
        if not r.get("min"):
            continue
        if lid is not None:
            try:
                if str(club_pages.team_league(site, str(r.get("team")))[0]) != str(lid):
                    continue
            except Exception:
                continue
        track.append(r)
    return season, track


def per90(v, minutes):
    return None if v is None or not minutes or minutes < MIN_MINUTES else v * 90 / minutes


# key, label, source ("s" season / "t" tracked), value function, lower is better, decimals
BOARDS = (
    ("c_att", (("g", "g", "s", lambda r: r.get("g") or None, False),
               ("g90", None, "s", lambda r: per90(r.get("g"), r.get("min")), False),
               ("on", "on", "s", lambda r: r.get("on"), False))),
    ("c_create", (("a", "a", "s", lambda r: r.get("a") or None, False),
                  ("kp", "kp", "s", lambda r: r.get("kp"), False),
                  ("pacc", "pacc", "s", lambda r: r.get("pacc") if (r.get("min") or 0) >= MIN_MINUTES else None, False))),
    ("c_def", (("tkl", "tkl", "t", lambda r: per90(r.get("tkl"), r.get("min")), False),
               ("int", "int", "t", lambda r: per90(r.get("int"), r.get("min")), False),
               ("duelw", "duelw", "t", lambda r: per90(r.get("duelw"), r.get("min")), False))),
    ("c_gk", (("saves", "saves", "t", lambda r: per90(r.get("saves"), r.get("min")) if r.get("pos") == "G" else None, False),
              ("conceded", "conceded", "t", lambda r: per90(r.get("conceded"), r.get("min")) if r.get("pos") == "G" else None, True))),
    ("c_disc", (("yc", "yc", "s", lambda r: r.get("yc") or None, False),
                ("rc", "rc", "s", lambda r: r.get("rc") or None, False))),
    ("c_rating", (("rating", "rating", "s", lambda r: r.get("rating") if (r.get("min") or 0) >= MIN_MINUTES else None, False),)),
)
PER90_KEYS = {"g90", "tkl", "int", "duelw", "saves", "conceded"}


def board(rows, fn, lower):
    vals = [(fn(r), r) for r in rows]
    vals = [(v, r) for v, r in vals if v is not None]
    vals.sort(key=lambda x: (x[0] if lower else -x[0], -(x[1].get("min") or 0)))
    return vals[:TOP]


# ---------------------------------------------------------------- html
CSS = """
.st{display:grid;gap:16px;margin-top:6px}
.st-hero{background:#111512;color:#fff;border-radius:22px;padding:22px 18px;text-align:center;position:relative;overflow:hidden}
.st-hero:after{content:"";position:absolute;inset:auto -30% -60% -30%;height:120%;background:radial-gradient(closest-side,#c6ff3d22,transparent)}
.st-hero svg{width:40px;height:40px;color:#c6ff3d}.st-hero b{display:block;color:#c6ff3d;font-size:26px;font-weight:900}
.st-hero h1{margin:4px 0;font-size:clamp(20px,5vw,28px);color:#fff}.st-hero p{margin:0;color:#ffffffb3;font-size:14px}
.st-card{background:var(--sf);border:1px solid var(--line);border-radius:18px;padding:16px}
.st-card h2{margin:0 0 12px;font-size:17px}.st-card h3{margin:14px 0 8px;font-size:14.5px;color:var(--mute)}
.st-chips{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;padding-bottom:2px}
.st-chips a{flex:0 0 auto;display:flex;gap:6px;align-items:center;min-height:38px;padding:0 14px;border-radius:999px;border:1px solid var(--line);background:var(--sf);color:inherit;text-decoration:none;font-size:13.5px;font-weight:700}
.st-chips a[aria-current=page]{background:var(--ink);color:var(--sf);border-color:var(--ink)}
.st-chips img{width:18px;height:18px;object-fit:contain}
.st-tabs{display:flex;gap:6px;background:var(--sf2);border-radius:999px;padding:4px;overflow-x:auto;scrollbar-width:none}
.st-tabs button{flex:1 0 auto;min-height:38px;padding:0 12px;border-radius:999px;font-weight:700;font-size:13.5px;color:var(--mute)}
.st-tabs button[aria-pressed=true]{background:var(--sf);color:var(--ink);box-shadow:0 1px 4px #0002}
.st-kpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px}
.st-kpi div{background:var(--sf2);border-radius:14px;padding:12px 10px}.st-kpi b{display:block;font-size:22px;font-variant-numeric:tabular-nums}
.st-kpi span{color:var(--mute);font-size:12px}
.st-list{list-style:none;margin:0;padding:0}
.st-list li{display:grid;grid-template-columns:22px 36px 1fr auto;gap:10px;align-items:center;padding:8px 0;border-bottom:1px solid var(--line)}
.st-list li:last-child{border:0}.st-list i{font-style:normal;color:var(--mute);font-size:13px;text-align:center}
.st-list li:first-child i{color:#c99a06;font-weight:900}
.st-list img{width:36px;height:36px;border-radius:50%;object-fit:cover;background:var(--sf2)}.st-list .crest{border-radius:8px;object-fit:contain}
.st-list a{color:inherit;text-decoration:none}.st-list strong{display:block;font-size:14.5px;line-height:1.25}.st-list small{color:var(--mute);font-size:12px}
.st-list b{font-size:17px;font-variant-numeric:tabular-nums}
.st-grid{display:grid;gap:12px}@media(min-width:760px){.st-grid{grid-template-columns:1fr 1fr}}
.st-box{border:1px solid var(--line);border-radius:16px;padding:12px 14px;background:var(--sf)}
.st-box h4{margin:0 0 4px;font-size:14px}
.st-tbl{width:100%;border-collapse:collapse;font-size:13.5px}.st-tbl th,.st-tbl td{padding:8px 4px;border-bottom:1px solid var(--line);text-align:center}
.st-tbl th:first-child,.st-tbl td:first-child{text-align:start}.st-tbl th{color:var(--mute);font-size:11.5px;font-weight:700}
.st-wrap{overflow-x:auto}
.st-rec{display:grid;gap:10px}.st-rec div{background:var(--sf2);border-radius:14px;padding:12px}
.st-rec span{display:block;color:var(--mute);font-size:12px}.st-rec b{font-size:15px}
.st-an{margin:0;padding-inline-start:20px;display:grid;gap:8px;line-height:1.55;font-size:14.5px}
.st-note{color:var(--mute);font-size:12px;margin:10px 0 0;text-align:center}
.st-lock{text-align:center}.st-lock b{display:block;font-size:18px;margin:6px 0}.st-lock p{color:var(--mute);margin:0 0 12px;line-height:1.5;font-size:14px}
.st-go{display:block;width:100%;min-height:50px;border-radius:14px;background:var(--acc,#1f7a4c);color:#fff;font-weight:800;font-size:16px}
.st-load{text-align:center;color:var(--mute);padding:30px}
"""

ICON = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/></svg>')
LOGO = "https://media.api-sports.io/football/leagues/%s.png"
CREST = "https://media.api-sports.io/football/teams/%s.png"


def _img(url, cls=""):
    return (f'<img src="{escape(url, quote=True)}" alt="" loading="lazy" referrerpolicy="no-referrer"{f" class={cls}" if cls else ""}>'
            if url else "<span></span>")


def league_name(meta, lang):
    import league_seo
    try:
        country = league_seo.local_country(meta.get("country") or "", lang)
    except Exception:
        country = meta.get("country") or ""
    return f'{meta.get("name") or ""}' + (f" · {country}" if country and country != "World" else "")


def hero(lang, title):
    return (f'<section class="st-hero">{ICON}<b>YALLA90</b><h1>{escape(title)}</h1>'
            f'<p>{escape(tr(lang, "sub"))}</p></section>')


def chips(lang, site, current):
    items = [f'<a href="{escape(path(lang), quote=True)}"{" aria-current=page" if not current else ""}>🌍 {escape(tr(lang, "all"))}</a>']
    for lid, meta in leagues(site).items():
        items.append(f'<a href="{escape(path(lang, lid), quote=True)}"{" aria-current=page" if str(current) == str(lid) else ""}>'
                     f'{_img(meta.get("logo") or LOGO % lid)}{escape(meta.get("name") or "")}</a>')
    return f'<nav class="st-chips" aria-label="{escape(tr(lang, "t_leagues"), quote=True)}">{"".join(items)}</nav>'


def _player_li(lang, i, v, r, key):
    import club_pages
    unit = "%" if key == "pacc" else ""
    inner = f'<strong><bdi>{escape(r["name"])}</bdi></strong><small><bdi>{escape(r.get("team_name") or "")}</bdi></small>'
    link = (f'<a href="{escape(club_pages.player_path(lang, r["id"], r["name"]), quote=True)}">{inner}</a>'
            if club_pages.has_player(r["id"]) else f"<span>{inner}</span>")
    return f'<li><i>{i}</i>{_img(r.get("photo") or club_pages.PLAYER_IMG % r["id"])}{link}<b>{_num(v)}{unit}</b></li>'


def _team_li(lang, i, v, r, site, digits=2):
    import club_pages
    href = club_pages.team_path(lang, r["id"], r["name"])
    return (f'<li><i>{i}</i>{_img(CREST % r["id"], "crest")}<a href="{escape(href, quote=True)}"><strong><bdi>{escape(r["name"])}</bdi></strong>'
            f'<small>{escape(tr(lang, "n_m", n=r["p"]))}</small></a><b>{_num(v, digits)}</b></li>')


def players_html(lang, site, lid, premium=True):
    season, track = _players(site, lid)
    out = []
    locked = False
    for cat, items in BOARDS:
        boxes = []
        for key, label, src, fn, lower in items:
            if not premium and (key in PER90_KEYS or src != "s" or not label):
                locked = True
                continue
            top = board(season if src == "s" else track, fn, lower)
            if not top:
                continue
            title = tr(lang, label) if label else tr(lang, "g") + " · " + tr(lang, "per90")
            if key in PER90_KEYS and label:
                title += " · " + tr(lang, "per90")
            rows = "".join(_player_li(lang, i, v, r, key) for i, (v, r) in enumerate(top, 1))
            boxes.append(f'<div class="st-box"><h4>{escape(title)}</h4><ol class="st-list">{rows}</ol></div>')
        if boxes:
            out.append(f'<h3>{escape(tr(lang, cat))}</h3><div class="st-grid">{"".join(boxes)}</div>')
    if locked:
        import premium_gate
        out.append(premium_gate.lock(lang, "stats"))
    if not out:
        return f'<p class="st-note">{escape(tr(lang, "no_data"))}</p>'
    return "".join(out) + f'<p class="st-note">{escape(tr(lang, "min_note"))}</p>'


def _all_teams(site, lid):
    lgs = leagues(site)
    chosen = {lid: lgs[lid]} if lid else lgs
    teams = []
    for l, meta in chosen.items():
        teams += [r for r in team_rows(results(l, meta)).values() if r["p"] >= MIN_MATCHES]
    return teams


TEAM_BOARDS = (("best_att", lambda r: r["gfm"], False, 2), ("best_def", lambda r: r["gam"], True, 2), ("ppg", lambda r: r["ppg"], False, 2),
               ("most_cs", lambda r: r["cs"], False, 0), ("in_form", lambda r: r["last5"], False, 0))


def teams_html(lang, site, lid):
    teams = _all_teams(site, lid)
    if not teams:
        return f'<p class="st-note">{escape(tr(lang, "no_data"))}</p>'
    boxes = []
    for key, fn, lower, digits in TEAM_BOARDS:
        top = board(teams, fn, lower)
        if top:
            rows = "".join(_team_li(lang, i, v, r, site, digits) for i, (v, r) in enumerate(top, 1))
            boxes.append(f'<div class="st-box"><h4>{escape(tr(lang, key))}</h4><ol class="st-list">{rows}</ol></div>')
    return f'<div class="st-grid">{"".join(boxes)}</div><p class="st-note">{escape(tr(lang, "src"))}</p>'


def kpis(lang, s):
    cells = ((tr(lang, "matches"), _num(s["n"])), (tr(lang, "gpm"), _num(s["gpm"])), (tr(lang, "home_w"), f'{s["home"]}%'),
             (tr(lang, "draws_pc"), f'{s["draw"]}%'), (tr(lang, "away_w"), f'{s["away"]}%'), (tr(lang, "o25"), f'{s["o25"]}%'),
             (tr(lang, "btts"), f'{s["btts"]}%'), (tr(lang, "cs"), f'{s["cs"]}%'))
    return '<div class="st-kpi">' + "".join(f"<div><b>{escape(v)}</b><span>{escape(k)}</span></div>" for k, v in cells) + "</div>"


def league_summaries(site):
    out = []
    for lid, meta in leagues(site).items():
        s = summary(results(lid, meta))
        if s and s["n"] >= 10:
            out.append((lid, meta, s))
    return out


def leagues_html(lang, site, lid):
    parts = []
    if lid:
        s = summary(results(lid, leagues(site)[lid]))
        if s:
            parts.append(f'<h3>{escape(league_name(leagues(site)[lid], lang))}</h3>{kpis(lang, s)}')
    rows = sorted(league_summaries(site), key=lambda x: -x[2]["gpm"])
    if rows:
        head = "".join(f"<th>{escape(tr(lang, k))}</th>" for k in ("matches", "gpm", "home_w", "draws_pc", "o25", "btts"))
        body = "".join(f'<tr><td><a href="{escape(path(lang, l), quote=True)}" style="color:inherit"><bdi>{escape(m.get("name") or "")}</bdi></a></td>'
                       f'<td>{s["n"]}</td><td><b>{_num(s["gpm"])}</b></td><td>{s["home"]}%</td><td>{s["draw"]}%</td><td>{s["o25"]}%</td><td>{s["btts"]}%</td></tr>'
                       for l, m, s in rows)
        parts.append(f'<h3>{escape(tr(lang, "l_cmp"))}</h3><div class="st-wrap"><table class="st-tbl"><thead><tr><th></th>{head}</tr></thead>'
                     f"<tbody>{body}</tbody></table></div>")
    if not parts:
        return f'<p class="st-note">{escape(tr(lang, "no_data"))}</p>'
    return "".join(parts) + f'<p class="st-note">{escape(tr(lang, "src"))}</p>'


def _match_line(lang, m):
    import seo
    return (f'<a href="{escape(seo.path(lang, str(m["id"])), quote=True)}" style="color:inherit"><b><bdi>{escape(m["home"])}</bdi> {m["hg"]}–{m["ag"]} '
            f'<bdi>{escape(m["away"])}</bdi></b></a>')


def records_html(lang, site, lid):
    lgs = leagues(site)
    chosen = {lid: lgs[lid]} if lid else lgs
    rows, teams = [], {}
    for l, meta in chosen.items():
        r = results(l, meta)
        rows += r
        teams.update(team_rows(r))
    rec = records(rows, teams)
    cells = []
    if rec.get("big"):
        cells.append((tr(lang, "big_win"), _match_line(lang, rec["big"])))
    if rec.get("high"):
        cells.append((tr(lang, "high_score"), _match_line(lang, rec["high"])))
    for key, field, label in (("unbeaten", "unbeaten", "unbeaten"), ("wins", "wins_run", "win_streak")):
        t = rec.get(key)
        if t:
            cells.append((tr(lang, label), f'<b><bdi>{escape(t["name"])}</bdi> · {escape(tr(lang, "n_m", n=t[field]))}</b>'))
    if not cells:
        return f'<p class="st-note">{escape(tr(lang, "no_data"))}</p>'
    return '<div class="st-rec">' + "".join(f"<div><span>{escape(k)}</span>{v}</div>" for k, v in cells) + "</div>" + \
        f'<p class="st-note">{escape(tr(lang, "src"))}</p>'


def insights(lang, site, lid):
    lines = []
    sums = league_summaries(site)
    if sums:
        avg = sum(s["gpm"] for _, _, s in sums) / len(sums)
        for l, meta, s in sums:
            if lid and str(l) != str(lid):
                continue
            if lid or s is max((x[2] for x in sums), key=lambda x: x["gpm"]):
                key = "i_goals_hi" if s["gpm"] >= avg else "i_goals_lo"
                lines.append(tr(lang, key, league=meta.get("name"), v=_num(s["gpm"]), avg=_num(avg)))
                lines.append(tr(lang, "i_home", league=meta.get("name"), v=s["home"]))
    teams = _all_teams(site, lid)
    if teams:
        best = board(teams, lambda r: r["gfm"], False)[0][1]
        lines.append(tr(lang, "i_att", team=best["name"], v=_num(best["gfm"])))
        dfn = board(teams, lambda r: r["gam"], True)[0][1]
        lines.append(tr(lang, "i_def", team=dfn["name"], v=_num(dfn["gam"])))
        form = board(teams, lambda r: r["last5"], False)
        if form:
            lines.append(tr(lang, "i_form", team=form[0][1]["name"], v=form[0][0]))
    season, _ = _players(site, lid)
    for key, field in (("i_top", "g"), ("i_ast", "a")):
        top = board(season, lambda r, f=field: r.get(f) or None, False)
        if top:
            lines.append(tr(lang, key, p=top[0][1]["name"], v=_num(top[0][0])))
    if not lines:
        return f'<p class="st-note">{escape(tr(lang, "no_data"))}</p>'
    return '<ul class="st-an">' + "".join(f"<li>{escape(x)}</li>" for x in lines) + f'</ul><p class="st-note">{escape(tr(lang, "ai_note"))}</p>'


TABS = (("players", "t_players", players_html), ("teams", "t_teams", teams_html), ("leagues", "t_leagues", leagues_html),
        ("records", "t_records", records_html), ("ai", "t_ai", insights))


PREMIUM_TABS = ("leagues", "ai")


def body(lang, site, lid=None, premium=True):
    """Full statistics (needs a free account; league comparison, insights and per-90 boards need Premium)."""
    import premium_gate
    lid = str(lid) if lid else None
    if lid and lid not in leagues(site):
        lid = None

    def view(k, fn):
        if premium:
            return fn(lang, site, lid)
        if k in PREMIUM_TABS:
            return premium_gate.lock(lang, "stats")
        return players_html(lang, site, lid, False) if k == "players" else fn(lang, site, lid)
    star = lambda k: " ★" if not premium and k in PREMIUM_TABS else ""
    tabs = "".join(f'<button type="button" data-st-tab="{k}" aria-pressed="{"true" if i == 0 else "false"}">{escape(tr(lang, label))}{star(k)}</button>'
                   for i, (k, label, _) in enumerate(TABS))
    views = "".join(f'<div data-st-view="{k}"{" hidden" if i else ""}>{view(k, fn)}</div>' for i, (k, _, fn) in enumerate(TABS))
    return f'<section class="st-card"><div class="st-tabs" role="group">{tabs}</div><div style="margin-top:12px">{views}</div></section>'


def teaser(lang, site, lid):
    season, _ = _players(site, lid)
    top = board(season, lambda r: r.get("g") or None, False)[:3]
    if not top:
        return ""
    rows = "".join(_player_li(lang, i, v, r, "g") for i, (v, r) in enumerate(top, 1))
    return f'<section class="st-card"><h2>⚽ {escape(tr(lang, "teaser"))}</h2><ol class="st-list">{rows}</ol></section>'


def gate(lang, lid):
    import compare
    return (f'<div id="stFull" data-l="{escape(lang)}" data-league="{escape(str(lid or ""))}">'
            f'<section class="st-card st-lock"><span style="font-size:30px">🔒</span><b>{escape(compare.tr(lang, "lock_title"))}</b>'
            f'<p>{escape(tr(lang, "lock"))}</p><button class="st-go" type="button" data-login>{escape(compare.tr(lang, "lock_btn"))}</button></section></div>')


def script(lang):
    return ("<script>(()=>{const P=" + json.dumps(prefix(lang)) + ";"
            "const tabs=()=>document.querySelectorAll('[data-st-tab]').forEach(b=>b.onclick=()=>{"
            "document.querySelectorAll('[data-st-tab]').forEach(x=>x.setAttribute('aria-pressed',x===b));"
            "document.querySelectorAll('[data-st-view]').forEach(v=>v.hidden=v.dataset.stView!==b.dataset.stTab)});"
            "const F=document.getElementById('stFull');if(!F)return;let t=null;try{t=localStorage.getItem('kp_tok')}catch(e){}"
            "const lock=F.querySelector('.st-lock');F.querySelector('[data-login]')?.addEventListener('click',()=>{"
            "try{localStorage.setItem('y90_return',location.pathname)}catch(e){}location.href=P+'/#login'});"
            "if(!t)return;lock&&(lock.hidden=true);F.insertAdjacentHTML('beforeend','<div class=st-load>…</div>');"
            "fetch('/api/stats/full?'+new URLSearchParams({league:F.dataset.league,lang:F.dataset.l}),{headers:{Authorization:'Bearer '+t}})"
            ".then(r=>r.ok?r.json():Promise.reject(r.status)).then(j=>{F.innerHTML=j.html;tabs()})"
            ".catch(s=>{if(window.y90fail)return y90fail(F,lock,s);const l=F.querySelector('.st-load');if(l)l.remove();lock&&(lock.hidden=false)})})()</script>")


def page(lang, site, lid=None):
    lid = str(lid) if lid else None
    meta = leagues(site).get(lid) if lid else None
    title = tr(lang, "title") + (f" · {meta.get('name')}" if meta else "")
    return (f"<style>{CSS}</style><div class='st'>{hero(lang, title)}{chips(lang, site, lid)}{teaser(lang, site, lid)}"
            f"{gate(lang, lid)}</div>{script(lang)}")


def sitemap_urls(origin, langs, site):
    out = []
    for lid in [None] + list(leagues(site)):
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{"ckb" if l == "ku" else l}" href="{escape(origin + path(l, lid))}"/>' for l in langs)
        out.append(f"<url><loc>{escape(origin + path('en', lid))}</loc>{alts}<changefreq>daily</changefreq></url>")
    return out
