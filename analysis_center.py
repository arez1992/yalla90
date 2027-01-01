"""Analysis Center — phase two of the Smart Analysis Engine: six data-driven analysis types, 20 languages, no AI cost.

  /analysis/center                      hub (cards + the engine's discovered topics)
  /analysis/competition/{league}        title race, top four, relegation, form table
  /analysis/team/{team}                 strengths, weaknesses, home/away, form
  /analysis/tactics/{team}              formations and playing style (only what the data provider gave us)
  /analysis/player/{player}             output per 90 minutes and percentile against the same league
  /analysis/transfers/{league}          this season's arrivals, departures, loans, free moves
  /analysis/stats/{league}              goals, home advantage, BTTS and over 2.5 compared across leagues
Every page shows a public summary; the full analysis needs an account (site rule for Explore sections).
Every sentence is computed from verified data; anything missing is shown as "—" and never filled in."""
import json
import re
from html import escape
from pathlib import Path

PACK = json.loads((Path(__file__).parent / "langpacks" / "analysis_center.json").read_text(encoding="utf-8"))
KINDS = ("competition", "team", "tactics", "player", "transfers", "stats")
ICONS = {"competition": "🏆", "team": "🛡️", "tactics": "♟️", "player": "👤", "transfers": "🔁", "stats": "📊"}
_P = {
    "competition": '<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0V4Z"/><path d="M17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3"/>',
    "team": '<path d="M12 3 4 6v6c0 4.5 3.4 8.2 8 9 4.6-.8 8-4.5 8-9V6l-8-3Z"/><path d="m9 12 2 2 4-4"/>',
    "tactics": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M12 4v16M3 12h3M18 12h3"/><circle cx="12" cy="12" r="2.5"/>',
    "player": '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
    "transfers": '<path d="M4 8h13l-3-3M20 16H7l3 3"/>',
    "stats": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "hub": '<path d="M10 3.5 11.6 8a2 2 0 0 0 1.2 1.2L17.5 11l-4.7 1.7a2 2 0 0 0-1.2 1.2L10 18.5 8.4 14a2 2 0 0 0-1.2-1.2L2.5 11l4.7-1.7A2 2 0 0 0 8.4 8L10 3.5Z"/><path d="M19 3v4M17 5h4M19 16v4M17 18h4"/>',
}


def icon(kind, size=22):
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="currentColor" stroke-width="1.9" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{_P.get(kind, _P["hub"])}</svg>')
TOP5 = ("39", "140", "135", "78", "61")


def tr(lang, key, **kw):
    s = (PACK.get(lang) or {}).get(key) or PACK["en"][key]
    if kw:
        kw = {k: (_n(v) if isinstance(v, (int, float)) else v) for k, v in kw.items()}
        s = s.format(**kw)
        if lang == "en":
            s = re.sub(r"\b1 (point|match|win|goal|assist|loan|free transfer|clean sheet)(e?s)\b", r"1 \1", s)
        return s
    return s


def _n(v):
    if isinstance(v, float):
        v = round(v, 2)
        return str(int(v)) if v == int(v) else f"{v:g}"
    return str(v)


def prefix(lang):
    return "" if lang == "en" else "/lang/" + lang


def path(lang, kind=None, ident=None):
    return prefix(lang) + "/analysis/" + ("center" if not kind else f"{kind}/{ident}")


# ---------------------------------------------------------------- data helpers (all from existing verified sources)
def _league_meta(site, lid):
    import stats_centre
    return stats_centre.leagues(site).get(str(lid))


def _table(site, lid):
    import stats_centre
    meta = _league_meta(site, lid)
    if not meta:
        return None, [], []
    rows = stats_centre.results(str(lid), meta)
    t = sorted(stats_centre.team_rows(rows).values(), key=lambda r: (-r["pts"], -(r["gf"] - r["ga"]), -r["gf"]))
    for i, r in enumerate(t, 1):
        r["rank"] = i
        drought = 0
        for x in reversed(r["seq"]):
            if x == 3:
                break
            drought += 1
        r["winless"] = drought
    return meta, t, rows


def _ranked(table, key, reverse=True):
    order = sorted(table, key=lambda r: r[key], reverse=reverse)
    return {r["id"]: i for i, r in enumerate(order, 1)}


def _team_league(site, tid):
    import club_pages
    try:
        lid = club_pages.team_league(site, str(tid))[0]
        return str(lid) if lid else None
    except Exception:
        return None


def _team_leagues(site):
    """team id -> its domestic league, from the latest fixture (one pass over the data)."""
    leagues = site.get("leagues") or {}
    best = {}
    for m in [*(site.get("matches") or []), *(site.get("past") or [])]:
        key = ((leagues.get(str(m.get("league"))) or {}).get("kind") == "league", str(m.get("kickoff") or ""))
        for k in (m.get("hk"), m.get("ak")):
            k = str(k)
            if k not in best or key > best[k][0]:
                best[k] = (key, str(m.get("league")))
    return {k: v[1] for k, v in best.items()}


def _club_a(lang, tid, name):
    import club_pages
    return f'<a data-ln="text" href="{escape(club_pages.team_path(lang, tid, name), quote=True)}"><bdi>{escape(name)}</bdi></a>' if str(tid).isdigit() else f"<bdi>{escape(name)}</bdi>"


def _player_a(lang, m):
    import club_pages
    name = f'<bdi>{escape(m["player"])}</bdi>'
    if m.get("pid") and club_pages.has_player(m["pid"]):
        return f'<a data-ln="text" href="{escape(club_pages.player_path(lang, m["pid"], m["player"]), quote=True)}">{name}</a>'
    return name


def _move_sub(m):
    fr = (crest(m["from_id"]) if str(m.get("from_id") or "").isdigit() and m.get("from_id") != "0" else "") + (f'<bdi>{escape(m["from"])}</bdi>' if m.get("from") else "")
    to = crest(m["to_id"]) + f'<bdi>{escape(m["to"])}</bdi>'
    return f"{fr} <span>→</span> {to}" if fr else to


def _profiles():
    import compare
    profiles, _ = compare.data()
    return profiles


# ---------------------------------------------------------------- html primitives
CSS = """
.acx-lg{display:grid;gap:12px}@media(min-width:760px){.acx-lg{grid-template-columns:repeat(2,1fr)}}
.acx-l{border:1px solid var(--line);border-radius:18px;padding:14px;background:var(--sf2)}
.acx-lh{display:flex;align-items:center;gap:10px;margin-bottom:12px}.acx-lh b{font-size:17px}
.acx-li{width:38px;height:38px;border-radius:12px;display:grid;place-items:center;font-weight:900;color:#c6ff3d;background:linear-gradient(135deg,#16241b,#2b4a17);flex:none}
.acx-la{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.acx-la a{display:flex;flex-direction:column;align-items:center;gap:6px;padding:10px 6px;border-radius:14px;background:var(--sf);border:1px solid var(--line);color:inherit;text-decoration:none;font-size:12.5px;font-weight:800;text-align:center;line-height:1.2}
.acx-la a:hover{border-color:var(--acc)}.acx-la .ac-ic{margin:0}
.acx-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:8px}@media(max-width:420px){.acx-it em{display:none}.acx-it{padding:9px 10px;gap:9px}.acx-cr{width:36px;height:36px}.acx-cr img{width:26px;height:26px}.acx-it b{font-size:13.5px}}
.acx-it{display:flex;align-items:center;gap:12px;padding:10px 12px;border-radius:16px;border:1px solid var(--line);background:var(--sf2);color:inherit;text-decoration:none;min-width:0}
.acx-it:hover{border-color:var(--acc)}.acx-it>span:not(.acx-cr){flex:1;min-width:0}
.acx-it b{display:block;font-size:14.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.acx-it small{display:block;color:var(--mute);font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.acx-it em{font-style:normal;color:var(--mute);font-size:20px;flex:none}
.acx-cr{width:42px;height:42px;border-radius:50%;flex:none;display:grid;place-items:center;background:#fff;border:1px solid var(--line);overflow:hidden;font-size:12px;font-weight:900;color:#0a0d0b}
.acx-cr img{width:30px;height:30px;object-fit:contain}.acx-face img{width:100%;height:100%;object-fit:cover}
.acx-rt{font-style:normal!important;font-weight:900;font-size:13px!important;color:#0e1310!important;background:#c6ff3d;border-radius:999px;padding:4px 9px}

.ac{display:grid;gap:14px;margin-top:6px}
.ac-hero{background:#111512;color:#fff;border-radius:22px;padding:22px 18px;position:relative;overflow:hidden}
.ac-hero:after{content:"";position:absolute;inset:auto -30% -60% -30%;height:120%;background:radial-gradient(closest-side,#c6ff3d22,transparent);pointer-events:none}
.ac-hero small{color:#c6ff3d;font-weight:800;letter-spacing:.06em;font-size:12px}
.ac-hero h1{margin:6px 0;font-size:clamp(22px,6vw,30px);color:#fff;line-height:1.2}.ac-hero p{margin:0;color:#ffffffb3;font-size:14px;line-height:1.5}
.ac-kpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;margin-top:14px;position:relative;z-index:1}
.ac-kpi div{background:#ffffff12;border-radius:14px;padding:10px 12px}.ac-kpi b{display:block;font-size:20px;font-variant-numeric:tabular-nums}
.ac-kpi span{font-size:12px;color:#ffffffb3}
.ac-card{background:var(--sf);border:1px solid var(--line);border-radius:18px;padding:16px}
.ac-card h2{margin:0 0 10px;font-size:17px}
.ac-ins{margin:0;padding:0;list-style:none;display:grid;gap:8px}
.ac-ins li{background:var(--sf2);border-radius:12px;padding:10px 12px;font-size:14.5px;line-height:1.5;border-inline-start:4px solid var(--acc,#1f7a4c)}
.ac-tbl{width:100%;border-collapse:collapse;font-size:14px}.ac-tbl th,.ac-tbl td{padding:8px 6px;border-bottom:1px solid var(--line);text-align:start}
.ac-tbl th{color:var(--mute);font-weight:600;font-size:12px}.ac-tbl td.n,.ac-tbl th.n{text-align:end;font-variant-numeric:tabular-nums}
.ac-tbl a{color:inherit;text-decoration:none;font-weight:700}.ac-tbl a:hover{color:var(--acc,#1f7a4c)}
.ac-card a.il,.ac-ins a.il{color:inherit;text-decoration:underline;text-decoration-color:color-mix(in srgb,var(--acc,#1f7a4c) 55%,transparent);text-underline-offset:3px;text-decoration-thickness:2px}
.ac-ins li:first-child a.il{text-decoration-color:#c6ff3d}
[dir=rtl] .ac-rk small span{display:inline-block;transform:scaleX(-1)}
.ac-grid{display:grid;gap:10px;grid-template-columns:repeat(auto-fill,minmax(min(100%,240px),1fr))}
.ac-lab{display:inline-flex;align-items:center;gap:6px}
.ac-tile{position:relative;display:grid;grid-template-columns:auto minmax(0,1fr);gap:4px 12px;align-items:start;border:1px solid var(--line);border-radius:18px;
 padding:14px 14px 14px 14px;text-decoration:none;color:inherit;background:var(--sf);transition:border-color .15s,transform .15s,box-shadow .15s}
.ac-tile:hover{border-color:color-mix(in srgb,var(--acc,#1f7a4c) 55%,var(--line));transform:translateY(-1px);box-shadow:0 6px 18px #0000000f}
.ac-ic{grid-row:span 2;width:42px;height:42px;border-radius:12px;display:grid;place-items:center;color:var(--acc,#1f7a4c);
 background:color-mix(in srgb,var(--acc,#1f7a4c) 12%,transparent)}
.ac-tile b{font-size:15px;line-height:1.3;padding-inline-end:18px}.ac-tile .ac-d{color:var(--mute);font-size:12.5px;line-height:1.45}
.ac-tile em{position:absolute;inset-inline-end:12px;top:16px;font-style:normal;color:var(--mute);font-size:15px;line-height:1}
[dir=rtl] .ac-tile em,[dir=rtl] .ac-strip .arr{display:inline-block;transform:scaleX(-1)}
.ac-strip{border:1px solid var(--line);border-radius:22px;overflow:hidden;background:var(--sf);margin-bottom:14px}
.ac-strip-h{background:#111512;color:#fff;padding:16px 16px 14px;display:flex;align-items:center;gap:12px;position:relative;overflow:hidden}
.ac-strip-h:after{content:"";position:absolute;inset:-60% -20% auto auto;width:220px;height:220px;background:radial-gradient(closest-side,#c6ff3d33,transparent);pointer-events:none}
.ac-strip-h .ac-ic{width:44px;height:44px;color:#c6ff3d;background:#c6ff3d1f;grid-row:auto}
.ac-strip-h b{display:block;font-size:18px;font-weight:900}.ac-strip-h small{display:block;color:#ffffffa8;font-size:12.5px;line-height:1.4;margin-top:2px}
.ac-strip-h a.all{margin-inline-start:auto;flex:none;position:relative;z-index:1;background:#c6ff3d;color:#111512;font-weight:800;font-size:12.5px;
 border-radius:999px;padding:7px 12px;text-decoration:none;white-space:nowrap}
.ac-strip .ac-grid{padding:12px;grid-template-columns:repeat(auto-fill,minmax(min(100%,260px),1fr))}
@media(max-width:560px){.ac-strip .ac-grid{grid-template-columns:1fr 1fr;gap:8px}.ac-strip .ac-tile{grid-template-columns:1fr;padding:12px}
 .ac-strip .ac-tile .ac-d{display:none}.ac-strip .ac-ic{grid-row:auto;width:38px;height:38px;margin-bottom:6px}.ac-strip-h small{display:none}}
.ac-links{display:flex;flex-wrap:wrap;gap:6px}.ac-links a{border:1px solid var(--line);border-radius:999px;padding:6px 12px;font-size:13px;text-decoration:none;color:var(--ink)}
.ac-bar{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px 12px;align-items:center;font-size:14px;padding:10px 0;border-bottom:1px solid var(--line);margin:0}
.ac-bar:last-child{border-bottom:0}.ac-bar>u{grid-column:1/-1;grid-row:2}.ac-bar>b{font-variant-numeric:tabular-nums;font-size:15px}
.ac-bar>span{display:flex;align-items:center;gap:8px;min-width:0;font-weight:600}.ac-bar a{color:inherit;text-decoration:none;font-weight:700}
.ac-bar a:hover{color:var(--acc,#1f7a4c)}
.ac-rk{list-style:none;margin:0;padding:0;counter-reset:rk}
.ac-rk li{display:grid;grid-template-columns:24px 36px minmax(0,1fr) auto;gap:4px 10px;align-items:center;padding:11px 0;border-bottom:1px solid var(--line);counter-increment:rk}
.ac-rk li:last-child{border-bottom:0}.ac-rk li:before{content:counter(rk);color:var(--mute);font-weight:800;font-size:13px;text-align:center}
.ac-rk .cr{width:36px;height:36px;border-radius:10px;background:var(--sf2);display:grid;place-items:center}.ac-rk .cr img{width:26px;height:26px;object-fit:contain}
.ac-rk b{display:block;font-size:14.5px;line-height:1.3}.ac-rk b a{color:inherit;text-decoration:none}.ac-rk b a:hover{color:var(--acc,#1f7a4c)}
.ac-rk small{display:flex;align-items:center;gap:5px;color:var(--mute);font-size:12.5px;margin-top:2px}.ac-rk small img{width:16px;height:16px;object-fit:contain}
.ac-rk em{font-style:normal;font-weight:900;font-size:15px;min-width:42px;text-align:center;padding:5px 8px;border-radius:10px;background:var(--sf2);font-variant-numeric:tabular-nums}
.ac-rk li:first-child em{background:#111512;color:#c6ff3d}
.ac-rk u{grid-column:3/-1;display:block;height:5px;border-radius:3px;background:var(--sf2);overflow:hidden;text-decoration:none}
.ac-rk u::after{content:"";display:block;height:100%;width:var(--p);border-radius:3px;background:linear-gradient(90deg,var(--acc,#1f7a4c),#7fd34e)}
.ac-bar u{display:block;height:6px;border-radius:4px;background:var(--sf2);overflow:hidden;text-decoration:none}
.ac-bar u::after{content:"";display:block;height:100%;width:var(--p);background:var(--acc,#1f7a4c)}
.ac-form{display:inline-flex;gap:3px;direction:ltr}.ac-form i{width:20px;height:20px;border-radius:5px;display:grid;place-items:center;font-style:normal;font-size:11px;font-weight:800;color:#fff}
.ac-W{background:#2f8f5b}.ac-D{background:#8a8f98}.ac-L{background:#d1453b}
.ac-note{color:var(--mute);font-size:12px;margin:4px 0 0;line-height:1.5}
.ac-lock{text-align:center}.ac-lock b{display:block;font-size:18px;margin:6px 0}.ac-lock p{color:var(--mute);margin:0 0 12px;font-size:14px}
.ac-go{display:block;width:100%;min-height:50px;border-radius:14px;background:var(--acc,#1f7a4c);color:#fff;font-weight:800;font-size:16px;border:0}
.ac-load{text-align:center;color:var(--mute);padding:30px}
.ac-card h2{display:flex;align-items:center;gap:8px}.ac-card h2 svg{color:var(--acc,#1f7a4c)}
.ac-find .ac-ins{counter-reset:none}
.ac-ins li{display:grid;grid-template-columns:28px minmax(0,1fr);gap:10px;align-items:start;border-inline-start:0;padding:12px}
.ac-ins li i{font-style:normal;width:28px;height:28px;border-radius:9px;display:grid;place-items:center;font-weight:900;font-size:13px;
 background:color-mix(in srgb,var(--acc,#1f7a4c) 14%,transparent);color:var(--acc,#1f7a4c)}
.ac-ins li:first-child{background:#111512;color:#fff}.ac-ins li:first-child i{background:#c6ff3d;color:#111512}
.ac-hero h1{letter-spacing:-.01em}.ac-kpi div:first-child b{color:#c6ff3d}
.ac-kpi b{display:flex;align-items:center;gap:8px}.ac-kpi img{width:26px;height:26px;object-fit:contain}
.ac-tm{display:inline-flex;align-items:center;gap:8px}.ac-cr.ac-big{width:44px;height:44px;background:#fff;border-radius:12px;padding:5px}.ac-cr{width:22px;height:22px;object-fit:contain;flex:none}
.ac-tbl tr.z-top td.rk{box-shadow:inset 3px 0 0 #1f9d55}.ac-tbl tr.z-rel td.rk{box-shadow:inset 3px 0 0 #d1453b}
[dir=rtl] .ac-tbl tr.z-top td.rk{box-shadow:inset -3px 0 0 #1f9d55}[dir=rtl] .ac-tbl tr.z-rel td.rk{box-shadow:inset -3px 0 0 #d1453b}
.ac-tbl tr:hover td{background:var(--sf2)}
@media(max-width:520px){.ac-tbl .hs{display:none}.ac-tbl th,.ac-tbl td{padding:8px 4px}.ac-form i{width:16px;height:16px;font-size:9.5px;border-radius:4px}
 .ac-form{gap:2px}.ac-cr{width:18px;height:18px}.ac-tbl{font-size:13px}}
.ac-nav{margin-top:4px}
.ac-nav{display:grid;gap:8px}
.ac-seg{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;padding:2px}
.ac-seg a{flex:none;display:inline-flex;align-items:center;gap:6px;min-height:36px;padding:0 13px;border-radius:999px;border:1px solid var(--line);
 background:var(--sf);color:var(--ink);text-decoration:none;font-weight:700;font-size:13px}
.ac-seg a[aria-current]{background:var(--ink);color:var(--sf);border-color:var(--ink)}
.ac-seg a svg{flex:none}
.ac-tools{display:flex;gap:8px;justify-content:flex-end;margin-top:14px;position:relative;z-index:1}
.ac-tools button{display:inline-flex;align-items:center;gap:6px;background:#ffffff14;color:#fff;border:1px solid #ffffff26;border-radius:999px;
 min-height:34px;padding:0 12px;font-weight:700;font-size:12.5px}
.ac-lock{padding:20px;background:linear-gradient(180deg,var(--sf),color-mix(in srgb,var(--acc,#1f7a4c) 6%,var(--sf)))}
.ac-inside{list-style:none;margin:6px 0 16px;padding:0;display:grid;gap:6px;text-align:start}
.ac-inside li{display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:12px;background:var(--sf2);font-size:14px;font-weight:600}
.ac-inside li:before{content:"🔒";font-size:13px}
.ac-next{display:grid;gap:10px;grid-template-columns:repeat(auto-fill,minmax(min(100%,220px),1fr))}
.ac-next a{display:grid;grid-template-columns:auto minmax(0,1fr);gap:2px 10px;align-items:center;padding:12px;border:1px solid var(--line);border-radius:16px;
 text-decoration:none;color:inherit;background:var(--sf);transition:border-color .15s,transform .15s}
.ac-next a:hover{border-color:color-mix(in srgb,var(--acc,#1f7a4c) 55%,var(--line));transform:translateY(-1px)}
.ac-next .ac-ic{grid-row:span 2;width:38px;height:38px}
.ac-next b{font-size:14px;line-height:1.3}.ac-next small{color:var(--mute);font-size:12px}
@media(max-width:560px){.ac-cluster .ac-next{grid-template-columns:1fr 1fr;gap:8px}.ac-cluster .ac-next a{grid-template-columns:1fr;padding:10px}
 .ac-cluster .ac-next .ac-ic{grid-row:auto;width:34px;height:34px;margin-bottom:4px}.ac-cluster .ac-next b{font-size:13px}}
.ac-bar u::after{border-radius:4px;background:linear-gradient(90deg,var(--acc,#1f7a4c),#7fd34e)}
"""


def hero(lang, kind, title, sub, kpis=(), logo=None):
    def cell(x):
        lab, v = x[0], x[1]
        img = crest(x[2]) if len(x) > 2 and x[2] is not None else ""
        return f"<div><b>{img}<bdi>{escape(_n(v) if v is not None else '—')}</bdi></b><span>{escape(lab)}</span></div>"
    k = "".join(cell(x) for x in kpis)
    if logo is not None and crest(logo):
        title_html = f'<span class="ac-tm" style="gap:12px">{crest(logo).replace("ac-cr", "ac-cr ac-big")}<bdi>{escape(title)}</bdi></span>'
    else:
        title_html = escape(title)
    return (f'<section class="ac-hero"><small class="ac-lab">{icon(kind, 15)} {escape(tr(lang, "t_" + kind) if kind in KINDS else tr(lang, "hub_title"))}</small>'
            f'<h1>{title_html}</h1><p>{escape(sub)}</p>' + (f'<div class="ac-kpi">{k}</div>' if k else "") + "</section>")


def card(title, inner):
    return f'<section class="ac-card"><h2>{escape(title)}</h2>{inner}</section>'


def insights(lang, lines, pub=False, ents=None):
    if not lines:
        return ""
    import internal_links
    st = {"used": set(), "left": internal_links.MAX_PER_ARTICLE, "self": None}
    txt = (lambda x: internal_links.linkify(x, ents, st)) if ents else escape
    items = "".join(f'<li><i>{i}</i><span>{txt(x)}</span></li>' for i, x in enumerate(lines, 1))
    return (f'<section class="ac-card ac-find"{" id=acPubIns" if pub else ""}><h2>{icon("hub", 18)} {escape(tr(lang, "ins"))}</h2>'
            f'<ol class="ac-ins">{items}</ol></section>')


def form_html(seq):
    return '<span class="ac-form">' + "".join(f'<i class="ac-{"W" if x == 3 else "D" if x == 1 else "L"}">{"W" if x == 3 else "D" if x == 1 else "L"}</i>'
                                             for x in seq[-5:]) + "</span>"


def team_link(lang, tid, name):
    return f'<a href="{escape(path(lang, "team", tid), quote=True)}"><bdi>{escape(name)}</bdi></a>'


CREST = "https://media.api-sports.io/football/teams/%s.png"


def crest(tid):
    return f'<img class="ac-cr" src="{escape(CREST % tid, quote=True)}" alt="" loading="lazy" referrerpolicy="no-referrer">' if str(tid).isdigit() else ""


def table_html(lang, rows, extra=None, total=None):
    head = (f'<tr><th>#</th><th>{escape(tr(lang, "team"))}</th><th class="n hs">{escape(tr(lang, "played"))}</th>'
            f'<th class="n">{escape(tr(lang, "gd"))}</th><th class="n">{escape(tr(lang, "pts"))}</th>'
            + (f'<th>{escape(tr(lang, "form"))}</th>' if extra == "form" else "") + "</tr>")
    zone = lambda r: "z-top" if r["rank"] <= 4 else "z-rel" if total and r["rank"] > total - 3 else ""
    body = "".join(f'<tr class="{zone(r)}"><td class="n rk">{r["rank"]}</td><td><span class="ac-tm">{crest(r["id"])}{team_link(lang, r["id"], r["name"])}</span></td><td class="n hs">{r["p"]}</td>'
                   f'<td class="n">{r["gf"] - r["ga"]:+d}</td><td class="n"><b>{r["pts"]}</b></td>'
                   + (f"<td>{form_html(r['seq'])}</td>" if extra == "form" else "") + "</tr>" for r in rows)
    return f'<div style="overflow-x:auto"><table class="ac-tbl">{head}{body}</table></div>'


def rank_list(rows):
    """rows: (crest_id or None, title_html, sub_html, value_text, pct)."""
    return '<ol class="ac-rk">' + "".join(
        f'<li><span class="cr">{crest(cid) if cid else ""}</span><div><b>{title}</b>' + (f"<small>{sub}</small>" if sub else "") + "</div>"
        f'<em>{escape(str(val))}</em><u style="--p:{max(3, min(100, pct))}%"></u></li>' for cid, title, sub, val, pct in rows) + "</ol>"


def links(lang, items):
    return '<div class="ac-links">' + "".join(f'<a href="{escape(h, quote=True)}">{escape(t)}</a>' for t, h in items if h) + "</div>"


def note(lang):
    return f'<p class="ac-note">{escape(tr(lang, "src"))}</p>'


# ---------------------------------------------------------------- 1. competition
def competition(lang, site, lid):
    meta, t, rows = _table(site, lid)
    if not meta or len(t) < 4:
        return None
    name = meta.get("name") or lid
    lead, second = t[0], t[1]
    gap = lead["pts"] - second["pts"]
    lines = [tr(lang, "s_title_open", a=lead["name"], b=second["name"], n=gap) if gap <= 3 else tr(lang, "s_title_clear", a=lead["name"], n=gap)]
    if len(t) >= 8:
        fourth, fifth = t[3], t[4]
        lines.append(tr(lang, "s_top4", a=fourth["name"], b=fifth["name"], n=fourth["pts"] - fifth["pts"]))
    bottom = t[-4:]
    lines.append(tr(lang, "s_releg", n=bottom[0]["pts"] - bottom[-1]["pts"]))
    hot = max(t, key=lambda r: (r["wins_run"], r["last5"] or 0))
    if hot["wins_run"] >= 3:
        lines.append(tr(lang, "s_hot", t=hot["name"], n=hot["wins_run"]))
    cold = max(t, key=lambda r: r["winless"])
    if cold["winless"] >= 4:
        lines.append(tr(lang, "s_cold", t=cold["name"], n=cold["winless"]))
    form5 = sorted([r for r in t if r["last5"] is not None], key=lambda r: -r["last5"])[:6]
    kpis = [(tr(lang, "leader"), lead["name"], lead["id"]), (tr(lang, "gap"), gap), (tr(lang, "played"), lead["p"]), (tr(lang, "matches"), len(rows))]
    import club_pages
    ents = [(r["name"], club_pages.team_path(lang, r["id"], r["name"])) for r in t if str(r["id"]).isdigit()]
    public = hero(lang, "competition", tr(lang, "h_comp", l=name), tr(lang, "d_competition"), kpis) + insights(lang, lines[:2], pub=True, ents=ents)
    full = (insights(lang, lines, ents=ents)
            + card(tr(lang, "title_race"), table_html(lang, t[:6], "form", len(t)))
            + card(tr(lang, "releg"), table_html(lang, t[-5:], "form", len(t)))
            + card(tr(lang, "form_table"), rank_list([(r["id"], _club_a(lang, r["id"], r["name"]), form_html(r["seq"]), f'{r["last5"]}/15', r["last5"] * 100 // 15)
                                                     for r in form5]) if form5 else "—")
            + card(tr(lang, "more"), links(lang, [(tr(lang, "t_stats"), path(lang, "stats", lid)), (tr(lang, "t_transfers"), path(lang, "transfers", lid))]))
            + note(lang))
    return {"title": tr(lang, "h_comp", l=name), "public": public, "full": full, "desc": " ".join(lines[:2])}


# ---------------------------------------------------------------- 2. team
def _team_ctx(site, tid):
    lid = _team_league(site, tid)
    if not lid:
        return None
    meta, t, rows = _table(site, lid)
    row = next((r for r in t if str(r["id"]) == str(tid)), None)
    if not row or row["p"] < 3:
        return None
    return meta, t, row, lid


def team(lang, site, tid):
    ctx = _team_ctx(site, tid)
    if not ctx:
        return None
    meta, t, r, lid = ctx
    m = len(t)
    att, dfn = _ranked(t, "gfm"), _ranked(t, "gam", reverse=False)
    ra, rd = att[r["id"]], dfn[r["id"]]
    hppg = r["hp"] / r["hn"] if r["hn"] else None
    appg = r["ap"] / r["an"] if r["an"] else None
    strong, weak = [], []
    (strong if ra <= m // 3 else weak if ra > 2 * m // 3 else []).append(tr(lang, "s_att", g=round(r["gfm"], 2), r=ra, m=m))
    (strong if rd <= m // 3 else weak if rd > 2 * m // 3 else []).append(tr(lang, "s_def", g=round(r["gam"], 2), r=rd, m=m))
    if r["cs"]:
        (strong if r["cs"] * 3 >= r["p"] else []).append(tr(lang, "s_cs", n=r["cs"], p=r["p"]))
    if r["fts"] * 4 >= r["p"]:
        weak.append(tr(lang, "s_fts", n=r["fts"], p=r["p"]))
    lines = [tr(lang, "s_pos", t=r["name"], r=r["rank"], m=m, p=r["pts"])]
    if hppg is not None and appg is not None:
        lines.append(tr(lang, "s_home", h=round(hppg, 2), a=round(appg, 2)))
    if r["wins_run"] >= 3:
        lines.append(tr(lang, "s_hot", t=r["name"], n=r["wins_run"]))
    elif r["winless"] >= 3:
        lines.append(tr(lang, "s_cold", t=r["name"], n=r["winless"]))
    kpis = [(tr(lang, "rank"), r["rank"]), (tr(lang, "pts"), r["pts"]), (tr(lang, "gf_pm"), round(r["gfm"], 2)), (tr(lang, "ga_pm"), round(r["gam"], 2))]
    lst = lambda xs: '<ul class="ac-ins">' + "".join(f"<li>{escape(x)}</li>" for x in xs) + "</ul>" if xs else "<p>—</p>"
    import club_pages
    public = hero(lang, "team", tr(lang, "h_team", t=r["name"]), meta.get("name") or "", kpis, logo=r["id"]) + insights(lang, lines[:2], pub=True)
    full = (insights(lang, lines) + card(tr(lang, "strengths"), lst(strong)) + card(tr(lang, "weaknesses"), lst(weak))
            + card(tr(lang, "home_away"), f'<div class="ac-bar"><span>{escape(tr(lang, "home"))}</span><u style="--p:{(hppg or 0) * 100 / 3:.0f}%"></u><b>{_n(round(hppg, 2)) if hppg is not None else "—"}</b></div>'
                   f'<div class="ac-bar"><span>{escape(tr(lang, "away"))}</span><u style="--p:{(appg or 0) * 100 / 3:.0f}%"></u><b>{_n(round(appg, 2)) if appg is not None else "—"}</b></div>'
                   f'<p class="ac-note">{escape(tr(lang, "ppm"))}</p>')
            + card(tr(lang, "form"), form_html(r["seq"]))
            + card(tr(lang, "more"), links(lang, ([(tr(lang, "t_tactics"), path(lang, "tactics", tid))] if has_tactics(site, tid) else []) + [(tr(lang, "t_competition"), path(lang, "competition", lid)),
                                                  (tr(lang, "club_page"), club_pages.team_path(lang, tid, r["name"]))]))
            + note(lang))
    return {"title": tr(lang, "h_team", t=r["name"]), "public": public, "full": full, "desc": " ".join(lines[:2])}


# ---------------------------------------------------------------- 3. tactics
def tactics(lang, site, tid):
    import team_compare
    ctx = _team_ctx(site, tid)
    if not ctx:
        return None
    meta, t, r, lid = ctx
    try:
        info = team_compare.team(int(tid), site) or {}
    except Exception:
        info = {}
    st = info.get("stats") or {}
    adv = info.get("advanced") or {}
    lineups = sorted(st.get("lineups") or [], key=lambda x: -(x[1] or 0))
    lines = []
    if lineups:
        lines.append(tr(lang, "s_formation", f=lineups[0][0], n=lineups[0][1]))
    pos = adv.get("pos")
    if pos is not None:
        lines.append(tr(lang, "s_poss_high" if pos >= 55 else "s_poss_low" if pos <= 45 else "s_poss_mid", p=pos))
    if adv.get("sh") is not None and adv.get("on") is not None:
        lines.append(tr(lang, "s_shots", s=adv["sh"], o=adv["on"]))
    if adv.get("acc") is not None:
        lines.append(tr(lang, "s_pacc", p=adv["acc"]))
    if not lines:
        return None
    kpis = [(tr(lang, "formation"), lineups[0][0] if lineups else None), (tr(lang, "poss"), f"{pos}%" if pos is not None else None),
            (tr(lang, "pacc"), f'{adv["acc"]}%' if adv.get("acc") is not None else None), ("xG", adv.get("xg"))]
    rows = "".join(f'<div class="ac-bar"><span dir="ltr">{escape(str(f))}</span><u style="--p:{n * 100 // max(1, lineups[0][1])}%"></u><b>{n}</b></div>' for f, n in lineups[:4])
    style = "".join(f'<div class="ac-bar"><span>{escape(tr(lang, k))}</span><u style="--p:{min(100, (v or 0) * sc):.0f}%"></u><b>{_n(v) if v is not None else "—"}</b></div>'
                    for k, v, sc in (("poss", adv.get("pos"), 1), ("pacc", adv.get("acc"), 1), ("shots_pm", adv.get("sh"), 5),
                                     ("sot_pm", adv.get("on"), 12), ("corners_pm", adv.get("cor"), 10), ("xg_pm", adv.get("xg"), 40)))
    public = hero(lang, "tactics", tr(lang, "h_tact", t=r["name"]), meta.get("name") or "", kpis, logo=r["id"]) + insights(lang, lines[:2], pub=True)
    full = (insights(lang, lines) + (card(tr(lang, "formations"), rows) if rows else "") + card(tr(lang, "style"), style)
            + card(tr(lang, "more"), links(lang, [(tr(lang, "t_team"), path(lang, "team", tid))])) + f'<p class="ac-note">{escape(tr(lang, "tact_note"))}</p>' + note(lang))
    return {"title": tr(lang, "h_tact", t=r["name"]), "public": public, "full": full, "desc": " ".join(lines[:2])}


# ---------------------------------------------------------------- 4. player
def _pct(vals, v, lower=False):
    if v is None or not vals:
        return None
    better = sum(1 for x in vals if (x > v if lower else x < v))
    return round(100 * better / len(vals))


def player(lang, site, pid):
    import stats_centre
    profiles = _profiles()
    p = profiles.get(int(pid)) if str(pid).isdecimal() else None
    p = p or profiles.get(str(pid))
    s = (p or {}).get("season") or {}
    mins = s.get("min") or 0
    if not p or mins < stats_centre.MIN_MINUTES:
        return None
    peers = [q["season"] for q in profiles.values() if (q.get("season") or {}).get("league_id") == s.get("league_id")
             and (q["season"].get("min") or 0) >= stats_centre.MIN_MINUTES and q["season"].get("pos") == s.get("pos")]
    p90 = lambda x, k: (x.get(k) or 0) * 90 / x["min"] if x.get(k) is not None else None
    metrics = [("g90", "g", False), ("a90", "a", False), ("on90", "on", False), ("kp90", "kp", False), ("tkl90", "tkl", False),
               ("int90", "int", False), ("duelw90", "duelw", False)]
    rows, best = [], []
    for key, field, lower in metrics:
        v = p90(s, field)
        if v is None:
            continue
        pc = _pct([p90(x, field) for x in peers if p90(x, field) is not None], v, lower)
        rows.append((key, round(v, 2), pc))
        if pc is not None and pc >= 80 and len(peers) >= 5:
            best.append(tr(lang, "s_top", k=tr(lang, key), p=pc))
    rpc = _pct([x["rating"] for x in peers if x.get("rating")], s.get("rating")) if s.get("rating") else None
    lines = []
    if s.get("g"):
        lines.append(tr(lang, "s_scorer", n=int(s["g"]), m=int(mins), k=round(mins / s["g"])))
    if s.get("a") or s.get("kp"):
        lines.append(tr(lang, "s_creator", n=int(s.get("a") or 0), k=int(s.get("kp") or 0)))
    if rpc is not None and len(peers) >= 5:
        lines.append(tr(lang, "s_rating", r=s["rating"], p=rpc))
    lines += best[:3]
    if not lines:
        return None
    kpis = [(tr(lang, "minutes"), int(mins)), ("⚽", int(s.get("g") or 0)), ("🅰️", int(s.get("a") or 0)), (tr(lang, "rating"), s.get("rating"))]
    bars = "".join(f'<div class="ac-bar"><span>{escape(tr(lang, k))}</span><u style="--p:{pc or 0}%"></u><b>{_n(v)}{f" · {pc}%" if pc is not None else ""}</b></div>'
                   for k, v, pc in rows)
    import club_pages
    sub = f'{s.get("team_name") or ""} · {s.get("league") or ""}'
    public = hero(lang, "player", tr(lang, "h_player", t=p["name"]), sub, kpis) + insights(lang, lines[:2], pub=True)
    more = [(tr(lang, "player_page"), club_pages.player_path(lang, p["id"], p["name"]) if club_pages.has_player(p["id"]) else None)]
    if s.get("team"):
        more.append((tr(lang, "t_team"), path(lang, "team", s["team"])))
    full = (insights(lang, lines) + card(tr(lang, "per90"), bars + f'<p class="ac-note">{escape(tr(lang, "pct_note", n=len(peers)))}</p>')
            + card(tr(lang, "more"), links(lang, more)) + note(lang))
    return {"title": tr(lang, "h_player", t=p["name"]), "public": public, "full": full, "desc": " ".join(lines[:2])}


# ---------------------------------------------------------------- 5. transfers
def transfers(lang, site, lid, c=None, now=None):
    import market
    meta = _league_meta(site, lid)
    if not meta or c is None:
        return None
    d = market.data(c, site, now)
    teams = {t for t, l in _team_leagues(site).items() if l == str(lid)}
    if not teams:
        return None
    ms = [m for m in d["moves"] if m["to_id"] in teams or m["from_id"] in teams]
    if not ms:
        return None
    arr = [m for m in ms if m["to_id"] in teams]
    dep = [m for m in ms if m["from_id"] in teams]
    loans = sum(1 for m in ms if m["cur"] == "loan")
    frees = sum(1 for m in ms if m["cur"] == "free")
    fees = sum(m["value"] for m in arr if m["cur"] == "€" and m["value"])
    by = {}
    for m in arr:
        by.setdefault(m["to_id"], [m["to"], 0])[1] += 1
    busiest = sorted(by.items(), key=lambda x: -x[1][1])[:8]
    lines = [tr(lang, "s_moves", n=len(ms), a=len(arr), d=len(dep))]
    if busiest:
        lines.append(tr(lang, "s_busy", t=busiest[0][1][0], n=busiest[0][1][1]))
    lines.append(tr(lang, "s_loans", l=loans, f=frees))
    if fees:
        lines.append(tr(lang, "s_fees", v=market.money(fees)))
    idx = {r["id"]: r["idx"] for r in d["index"]}
    rated, seen_p = [], set()
    for v, m in sorted(((idx[m["pid"]], m) for m in arr if m.get("pid") in idx), key=lambda x: (-x[0], x[1]["day"])):
        if m["pid"] in seen_p:
            continue
        seen_p.add(m["pid"])
        rated.append((v, m))
    rated = rated[:6]
    kpis = [(tr(lang, "arrivals"), len(arr)), (tr(lang, "departures"), len(dep)), (tr(lang, "loans"), loans), (tr(lang, "frees"), frees)]
    name = meta.get("name") or lid
    public = hero(lang, "transfers", tr(lang, "h_trans", l=name), tr(lang, "d_transfers"), kpis) + insights(lang, lines[:2], pub=True)
    full = (insights(lang, lines)
            + card(tr(lang, "busiest"), rank_list([(tid, _club_a(lang, tid, nm), "", n, n * 100 // busiest[0][1][1]) for tid, (nm, n) in busiest]))
            + (card(tr(lang, "best_arrivals"), rank_list([(m["to_id"], _player_a(lang, m), _move_sub(m), v, v) for v, m in rated])
                    + f'<p class="ac-note">{escape(tr(lang, "idx_note"))}</p>') if rated else "")
            + card(tr(lang, "more"), links(lang, [(tr(lang, "market"), market.path(lang)), (tr(lang, "t_competition"), path(lang, "competition", lid))]))
            + note(lang))
    return {"title": tr(lang, "h_trans", l=name), "public": public, "full": full, "desc": " ".join(lines[:2])}


# ---------------------------------------------------------------- 6. statistics
def stats(lang, site, lid):
    import stats_centre
    meta = _league_meta(site, lid)
    if not meta:
        return None
    allsum = {}
    for l, m in stats_centre.leagues(site).items():
        sm = stats_centre.summary(stats_centre.results(l, m))
        if sm and sm["n"] >= 20:
            allsum[l] = (m.get("name") or l, sm)
    me = allsum.get(str(lid))
    if not me:
        return None
    name, s = me
    rank = lambda k: sorted(allsum, key=lambda l: -allsum[l][1][k]).index(str(lid)) + 1
    n = len(allsum)
    lines = [tr(lang, "s_gpm", g=round(s["gpm"], 2), r=rank("gpm"), m=n), tr(lang, "s_homeadv", h=s["home"], r=rank("home"), m=n),
             tr(lang, "s_o25", o=s["o25"], b=s["btts"])]
    top = max(allsum.values(), key=lambda x: x[1]["gpm"])
    lines.append(tr(lang, "s_most_goals", l=top[0], g=round(top[1]["gpm"], 2)))
    kpis = [(tr(lang, "matches"), s["n"]), (tr(lang, "gpm"), round(s["gpm"], 2)), (tr(lang, "homew"), f'{s["home"]}%'), ("BTTS", f'{s["btts"]}%')]
    comp_rows = "".join(f'<tr><td>{"<b>" if l == str(lid) else ""}<a href="{escape(path(lang, "stats", l), quote=True)}">{escape(nm)}</a>{"</b>" if l == str(lid) else ""}</td>'
                        f'<td class="n">{_n(round(x["gpm"], 2))}</td><td class="n">{x["home"]}%</td><td class="n">{x["draw"]}%</td>'
                        f'<td class="n">{x["o25"]}%</td><td class="n">{x["btts"]}%</td></tr>'
                        for l, (nm, x) in sorted(allsum.items(), key=lambda kv: -kv[1][1]["gpm"]))
    head = "".join(f'<th class="n">{escape(tr(lang, k))}</th>' for k in ("gpm", "homew", "draws", "o25", "btts"))
    public = hero(lang, "stats", tr(lang, "h_stats", l=name), tr(lang, "d_stats"), kpis) + insights(lang, lines[:2], pub=True)
    full = (insights(lang, lines)
            + card(tr(lang, "compare_leagues"), f'<div style="overflow-x:auto"><table class="ac-tbl"><tr><th>{escape(tr(lang, "league"))}</th>{head}</tr>{comp_rows}</table></div>')
            + card(tr(lang, "more"), links(lang, [(tr(lang, "adv_stats"), stats_centre.path(lang, lid)), (tr(lang, "t_competition"), path(lang, "competition", lid))]))
            + note(lang))
    return {"title": tr(lang, "h_stats", l=name), "public": public, "full": full, "desc": " ".join(lines[:2])}


BUILDERS = {"competition": competition, "team": team, "tactics": tactics, "player": player, "stats": stats}


def build(kind, lang, site, ident, c=None, now=None):
    if kind == "transfers":
        return transfers(lang, site, ident, c, now)
    fn = BUILDERS.get(kind)
    return fn(lang, site, ident) if fn else None


# ---------------------------------------------------------------- hub
def hub(lang, site, topics=()):
    import stats_centre
    leagues = stats_centre.leagues(site)
    main = [l for l in TOP5 if l in leagues] or list(leagues)[:5]
    nm = lambda l: (leagues.get(l) or {}).get("name") or l
    to = targets(lang, site)
    tiles = [(k, to[k]) for k in KINDS]
    cards = "".join(tile(lang, k, h) for k, h in tiles)
    per_league = '<section class="ac-card"><div class="acx-lg">' + "".join(
        f'<div class="acx-l"><div class="acx-lh"><span class="acx-li">{escape((nm(l) or "?")[0])}</span><b>{escape(nm(l))}</b></div><div class="acx-la">'
        + "".join(f'<a href="{escape(path(lang, k, l), quote=True)}"><span class="ac-ic">{icon(k, 18)}</span><span>{escape(tr(lang, "t_" + k))}</span></a>'
                  for k in ("competition", "stats", "transfers")) + '</div></div>' for l in main) + '</div></section>'
    # teams: leaders of each main league; players: best-rated regulars (real season numbers only)
    teams = []
    for l in main:
        try:
            _, t, _ = _table(site, l)
            teams += [(r["id"], r["name"], nm(l)) for r in t[:4]]
        except Exception:
            pass
    import club_pages
    def _crest(tid, name):
        u = club_pages.crest_url(tid, site)
        ok = u and str(u).startswith("https://media.api-sports.io/")
        return (f'<span class="acx-cr">' + (f'<img loading="lazy" src="{escape(u, quote=True)}" alt="">' if ok else escape(name[:3])) + '</span>')
    team_links = '<div class="acx-grid">' + "".join(
        f'<a class="acx-it" href="{escape(path(lang, "team", tid), quote=True)}">{_crest(tid, n)}<span><b>{escape(n)}</b><small>{escape(lg)}</small></span><em>›</em></a>'
        for tid, n, lg in teams) + '</div>'
    import stats_centre as sc
    profiles = _profiles()
    players = sorted((p for p in profiles.values() if (p.get("season") or {}).get("min", 0) >= sc.MIN_MINUTES and (p["season"].get("rating") or 0)),
                     key=lambda p: -p["season"]["rating"])[:16]
    def _face(p):
        u = p.get("photo")
        ok = u and str(u).startswith("https://media.api-sports.io/")
        return '<span class="acx-cr acx-face">' + (f'<img loading="lazy" src="{escape(u, quote=True)}" alt="">' if ok else escape((p["name"] or "?")[0])) + '</span>'
    player_links = '<div class="acx-grid">' + "".join(
        f'<a class="acx-it" href="{escape(path(lang, "player", p["id"]), quote=True)}">{_face(p)}<span><b>{escape(p["name"])}</b>'
        f'<small>{escape(p["season"].get("team_name") or "")}</small></span><em class="acx-rt">{p["season"]["rating"]:.1f}</em></a>'
        for p in players) + '</div>'
    tp = ""
    if topics:
        tp = card(tr(lang, "topics"), '<ul class="ac-ins">' + "".join(
            f'<li>{escape(tr(lang, "k_" + x["kind"]))}: <bdi>{escape(x["facts"])}</bdi></li>' for x in topics[:6]) + "</ul>")
    return (f"<style>{CSS}</style><div class='ac'>" + hero(lang, "hub", tr(lang, "hub_title"), tr(lang, "hub_sub"))
            + f'<div class="ac-grid">{cards}</div>' + tp + per_league
            + (f'<section class="ac-card" id="ac-teams"><h2>{escape(tr(lang, "t_team"))} · {escape(tr(lang, "t_tactics"))}</h2>{team_links}</section>' if teams else "")
            + (f'<section class="ac-card" id="ac-players"><h2>{escape(tr(lang, "t_player"))}</h2>{player_links}</section>' if players else "")
            + note(lang) + "</div>")


def tile(lang, kind, href):
    return (f'<a class="ac-tile" href="{escape(href, quote=True)}" id="ac-{kind}"><span class="ac-ic">{icon(kind)}</span>'
            f'<b>{escape(tr(lang, "t_" + kind))}</b><span class="ac-d">{escape(tr(lang, "d_" + kind))}</span><em aria-hidden="true">→</em></a>')


def targets(lang, site):
    """Where each analysis type opens: the first big league for league types, the hub lists for team/player types."""
    import stats_centre
    leagues = stats_centre.leagues(site or {})
    lid = next((l for l in TOP5 if l in leagues), next(iter(leagues), None))
    hub = path(lang)
    out = {}
    for k in KINDS:
        if k in ("competition", "stats", "transfers") and lid:
            out[k] = path(lang, k, lid)
        else:
            out[k] = hub + ("#ac-players" if k == "player" else "#ac-teams")
    return out


def strip(lang, site=None):
    """Analysis Center block for the top of the /analysis index."""
    to = targets(lang, site)
    items = "".join(tile(lang, k, to[k]) for k in KINDS)
    return (f"<style>{CSS}</style><section class='ac-strip'><div class='ac-strip-h'><span class='ac-ic'>{icon('hub', 24)}</span>"
            f"<div><b>{escape(tr(lang, 'hub_title'))}</b><small>{escape(tr(lang, 'hub_sub'))}</small></div>"
            f"<a class='all' href='{escape(path(lang), quote=True)}'>{escape(tr(lang, 'more'))} <span class='arr'>→</span></a></div>"
            f"<div class='ac-grid'>{items}</div></section>")


def _context_league(kind, ident, site):
    if kind in ("competition", "stats", "transfers"):
        return str(ident)
    if kind in ("team", "tactics"):
        return _team_league(site, ident)
    try:
        p = _profiles().get(int(ident)) if str(ident).isdecimal() else None
        return str(((p or {}).get("season") or {}).get("league_id") or "") or None
    except Exception:
        return None


def nav(lang, kind, ident, site):
    """League switcher + type switcher: one tap to the next analysis."""
    import stats_centre
    leagues = stats_centre.leagues(site or {})
    lid = _context_league(kind, ident, site)
    rows = []
    if kind in ("competition", "stats", "transfers"):
        main = [l for l in TOP5 if l in leagues] + ([lid] if lid and lid not in TOP5 and lid in leagues else [])
        rows.append('<div class="ac-seg">' + "".join(
            f'<a data-ln="nav" href="{escape(path(lang, kind, l), quote=True)}"{" aria-current=page" if l == lid else ""}>{escape((leagues.get(l) or {}).get("name") or l)}</a>'
            for l in main) + "</div>")
        rows.append('<div class="ac-seg">' + "".join(
            f'<a data-ln="nav" href="{escape(path(lang, k, lid), quote=True)}"{" aria-current=page" if k == kind else ""}>{icon(k, 15)}{escape(tr(lang, "t_" + k))}</a>'
            for k in ("competition", "stats", "transfers")) + "</div>")
    elif kind in ("team", "tactics"):
        rows.append('<div class="ac-seg">' + "".join(
            f'<a data-ln="nav" href="{escape(path(lang, k, ident), quote=True)}"{" aria-current=page" if k == kind else ""}>{icon(k, 15)}{escape(tr(lang, "t_" + k))}</a>'
            for k in (("team", "tactics") if kind == "tactics" or has_tactics(site, ident) else ("team",))) + (f'<a data-ln="nav" href="{escape(path(lang, "competition", lid), quote=True)}">{icon("competition", 15)}{escape(tr(lang, "t_competition"))}</a>' if lid and lid in leagues else "") + "</div>")
    return f'<nav class="ac-nav" aria-label="{escape(tr(lang, "hub_title"))}">{"".join(rows)}</nav>' if rows else ""


def related(lang, kind, ident, site):
    """Keep exploring: other analysis types for the same league plus the same type for other leagues."""
    import stats_centre
    leagues = stats_centre.leagues(site or {})
    lid = _context_league(kind, ident, site)
    nm = lambda l: (leagues.get(l) or {}).get("name") or l
    items = []
    if lid and lid in leagues:
        items += [(k, path(lang, k, lid), tr(lang, "t_" + k), nm(lid)) for k in ("competition", "stats", "transfers") if k != kind]
    if kind in ("competition", "stats", "transfers"):
        items += [(kind, path(lang, kind, l), tr(lang, "t_" + kind), nm(l)) for l in TOP5 if l in leagues and l != lid][:3]
    if kind in ("team", "tactics") and lid:
        try:
            _, t, _ = _table(site, lid)
            items += [("team", path(lang, "team", r["id"]), r["name"], tr(lang, "t_team")) for r in t[:4] if str(r["id"]) != str(ident)][:3]
        except Exception:
            pass
    import internal_links
    items = internal_links.order(items, lambda x: x[1])
    items.append(("hub", path(lang), tr(lang, "hub_title"), tr(lang, "hub_sub")[:60] + "…"))
    cards = "".join(f'<a data-ln="related" href="{escape(h, quote=True)}"><span class="ac-ic">{icon(k, 20)}</span><b>{escape(t)}</b><small>{escape(sub)}</small></a>'
                    for k, h, t, sub in items[:6])
    return f'<section class="ac-card"><h2>{icon("hub", 18)} {escape(tr(lang, "keep"))}</h2><div class="ac-next">{cards}</div></section>'


def page(lang, kind, ident, art, site=None):
    import compare
    inside = [re.sub(r"<[^>]+>", "", h).strip() for h in re.findall(r"<h2>(.*?)</h2>", art["full"])]
    inside = [x for x in dict.fromkeys(inside) if x and x not in (tr(lang, "more"), tr(lang, "ins"))][:6]
    gate = (f'<div id="acFull" data-l="{escape(lang)}" data-k="{escape(kind)}" data-i="{escape(str(ident))}">'
            f'<section class="ac-card ac-lock"><span style="font-size:30px">🔓</span><b>{escape(tr(lang, "inside"))}</b>'
            + (f'<ul class="ac-inside">{"".join(f"<li>{escape(x)}</li>" for x in inside)}</ul>' if inside else "")
            + f'<p>{escape(tr(lang, "lock"))}</p><button class="ac-go" type="button" data-login>{escape(compare.tr(lang, "lock_btn"))}</button></section></div>')
    tools = (f'<div class="ac-tools"><button type="button" data-share data-ok="{escape(tr(lang, "copied"))}">'
             f'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">'
             f'<path d="M4 12v7a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-7M12 3v13M7 8l5-5 5 5"/></svg>{escape(tr(lang, "share"))}</button></div>')
    public = art["public"].replace("</section>", tools + "</section>", 1)
    script = ("<script>(()=>{const P=" + json.dumps(prefix(lang)) + ";"
              "document.querySelectorAll('[data-share]').forEach(b=>b.onclick=async()=>{const u=location.href.split('#')[0];"
              "try{if(navigator.share){await navigator.share({title:document.title,url:u});return}await navigator.clipboard.writeText(u);b.lastChild.textContent=b.dataset.ok}catch(e){}});"
              "const G=document.getElementById('acFull');if(!G)return;let t=null;"
              "try{t=localStorage.getItem('kp_tok')}catch(e){}const lock=G.querySelector('.ac-lock');"
              "G.querySelector('[data-login]')?.addEventListener('click',()=>{try{localStorage.setItem('y90_return',location.pathname)}catch(e){}location.href=P+'/#login'});"
              "if(!t)return;lock&&(lock.hidden=true);G.insertAdjacentHTML('beforeend','<div class=ac-load>…</div>');"
              "fetch('/api/analysis-center/full?'+new URLSearchParams({k:G.dataset.k,i:G.dataset.i,lang:G.dataset.l}),{headers:{Authorization:'Bearer '+t}})"
              ".then(r=>r.ok?r.json():Promise.reject(r.status)).then(j=>{const pi=document.getElementById('acPubIns');if(pi)pi.remove();G.innerHTML=j.html})"
              ".catch(s=>{if(window.y90fail)return y90fail(G,lock,s);const l=G.querySelector('.ac-load');if(l)l.remove();lock&&(lock.hidden=false)})})()</script>")
    extra = ""
    try:
        extra = related(lang, kind, ident, site or {})
    except Exception:
        pass
    top = ""
    try:
        top = nav(lang, kind, ident, site or {})
    except Exception:
        pass
    import internal_links
    import ads
    return f"<style>{CSS}</style><div class='ac'>{top}{public}{gate}{ads.unit('end_of_page', lang)}{extra}</div>{script}{internal_links.BEACON}"


def has_tactics(site, tid):
    """Tactical analysis exists only when the provider's team statistics are already in our cache (no API call here)."""
    import team_compare, home_slides
    lid = _team_league(site, tid)
    if not lid:
        return False
    try:
        season = home_slides.season(lid)
        return bool(team_compare.read("teams/statistics", {"league": str(lid), "season": season, "team": str(tid)}))
    except Exception:
        return False


def _cmp_title(lang):
    try:
        import compare
        return compare.tr(lang, "t_title")
    except Exception:
        return ""


def history_club_items(lang, name):
    """Titles from Football History (only competitions with a full list there): '15× UEFA Champions League'."""
    try:
        import history
        return [(f"hist:{slug}", history.path(lang, slug), f"{n}× {history.NAMES[slug]}", f"{history.tr(lang, 'title')} · {last}")
                for slug, n, last in history.club_honours(name)]
    except Exception:
        return []


def history_player_items(lang, name, team_name=""):
    try:
        import history
        years = history.player_awards(name, team_name)
        if not years:
            return []
        span = years[0] if len(years) == 1 else f"{years[0]}–{years[-1]}"
        return [("hist:ballon-dor", history.path(lang, "ballon-dor"), f"{len(years)}× Ballon d'Or", f"{history.tr(lang, 'title')} · {span}")]
    except Exception:
        return []


def cluster_club(lang, site, tid, name):
    """Topic cluster: every YALLA90 page about this club, only pages that exist."""
    import internal_links, stats_centre, market, quiz
    tid = str(tid)
    lid = _team_league(site, tid)
    leagues = stats_centre.leagues(site or {})
    items = []
    if _team_ctx(site, tid):
        items.append(("team", path(lang, "team", tid), tr(lang, "t_team"), name))
    if has_tactics(site, tid):
        items.append(("tactics", path(lang, "tactics", tid), tr(lang, "t_tactics"), name))
    if lid and lid in leagues:
        ln = (leagues.get(lid) or {}).get("name") or ""
        items += [("competition", path(lang, "competition", lid), tr(lang, "t_competition"), ln),
                  ("stats", stats_centre.path(lang, lid), tr(lang, "adv_stats"), ln),
                  ("transfers", path(lang, "transfers", lid), tr(lang, "t_transfers"), ln)]
    try:
        import team_compare
        nxt = min((m for m in site.get("matches") or [] if tid in (str(m.get("hk")), str(m.get("ak")))), key=lambda m: m["kickoff"], default=None)
        if nxt:
            other = str(nxt["ak"]) if str(nxt["hk"]) == tid else str(nxt["hk"])
            a, b = team_compare.basic(tid, site), team_compare.basic(other, site)
            if a and b:
                items.append(("compare", team_compare.team_path(lang, a, b), tr(lang, "vs_next", t=b["name"]), _cmp_title(lang)))
    except Exception:
        pass
    items += history_club_items(lang, name)
    items.append(("market", market.path(lang), tr(lang, "market"), "Value Index"))
    items.append(("quiz", quiz.prefix(lang) + "/quiz", tr(lang, "quiz"), "XP"))
    items = internal_links.order(items, lambda x: x[1])
    return _cluster(lang, tr(lang, "hub_for", t=name), items)


def cluster_player(lang, site, pid, name, tid=None, team_name=""):
    import internal_links, market, compare as _cmp
    items = []
    try:
        if player(lang, site, pid):
            items.append(("player", path(lang, "player", pid), tr(lang, "t_player"), name))
    except Exception:
        pass
    if tid and _team_ctx(site, tid):
        items.append(("team", path(lang, "team", tid), tr(lang, "t_team"), team_name))
    items += history_player_items(lang, name, team_name)
    items.append(("compare", _cmp.prefix(lang) + "/compare", tr(lang, "cmp_players"), name))
    items.append(("market", market.path(lang), tr(lang, "market"), "Value Index"))
    items = internal_links.order(items, lambda x: x[1])
    return _cluster(lang, tr(lang, "hub_for", t=name), items)


_EXTRA_ICONS = {"compare": '<path d="M7 4v16M17 4v16M3 8h8M13 16h8"/>', "market": _P["transfers"],
                "quiz": '<rect x="3" y="7" width="18" height="11" rx="4"/><path d="M8 11v3M6.5 12.5h3M15 12h.01M17 14h.01"/>'}


def _cluster(lang, title, items):
    import internal_links
    if not items:
        return ""
    def ic(k):
        if k.startswith("hist:"):
            import history
            return history.svg(k[5:]).replace("<svg ", '<svg width="20" height="20" ', 1)
        if k in _EXTRA_ICONS:
            return (f'<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" '
                    f'stroke-linejoin="round" aria-hidden="true">{_EXTRA_ICONS[k]}</svg>')
        return icon(k, 20)
    cards = "".join(f'<a data-ln="hub" href="{escape(h, quote=True)}"><span class="ac-ic">{ic(k)}</span><b>{escape(t)}</b><small><bdi>{escape(sub)}</bdi></small></a>'
                    for k, h, t, sub in items)
    return (f"<style>{CSS}</style><section class='ac-card ac-cluster' style='margin-bottom:14px'><h2>{icon('hub', 18)} {escape(title)}</h2>"
            f"<div class='ac-next'>{cards}</div></section>{internal_links.BEACON}")


def sitemap_urls(origin, langs, site, has_transfers=None):
    import stats_centre
    leagues = [l for l in stats_centre.leagues(site)]
    out = []
    urls = [("center", None)] + [(k, l) for l in leagues for k in ("competition", "stats", "transfers")
                                 if k != "transfers" or has_transfers is None or has_transfers(l)]
    for kind, ident in urls:
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{"ckb" if l == "ku" else l}" href="{escape(origin + path(l, None if kind == "center" else kind, ident))}"/>'
                       for l in langs)
        out.append(f"<url><loc>{escape(origin + path('en', None if kind == 'center' else kind, ident))}</loc>{alts}<changefreq>daily</changefreq></url>")
    return out
