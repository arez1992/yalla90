"""Transfer Market: confirmed transfer fees (official API-Football transfer records) and the YALLA90 Value Index.

No market prices are invented or copied. Fees are shown exactly as reported; only euro fees are added to totals.
The Value Index is a transparent 0-100 rating computed from this season's official statistics, clearly labelled
as a YALLA90 rating and not a market value."""
import datetime as dt
import json
import re
import threading
import time
from html import escape
from pathlib import Path

HERE = Path(__file__).parent
COPY = json.loads((HERE / "langpacks" / "market.json").read_text(encoding="utf-8"))
TTL = 1800
MIN_MINUTES = 450
TOP = 15
_LOCK = threading.Lock()
_CACHE = {}
_TEAMS = set()          # clubs that have a team page on this site
FEE = re.compile(r"([€$£])\s*([\d.,]+)\s*([MKmk]?)")
TEAM_ID = re.compile(r"/teams/(\d+)\.png")
CREST = "https://media.api-sports.io/football/teams/%s.png"
PLAYER = "https://media.api-sports.io/football/players/%s.png"
SCHEMA = """CREATE TABLE IF NOT EXISTS market_index(day TEXT NOT NULL, player_id INT NOT NULL, idx INT NOT NULL,
PRIMARY KEY(day, player_id));"""


def tr(lang, key, **kw):
    pack = COPY.get("ku" if lang == "ckb" else lang) or COPY["en"]
    text = pack.get(key) or COPY["en"][key]
    for k, v in kw.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def prefix(lang):
    return "" if lang == "en" else f"/lang/{lang}"


def path(lang):
    return prefix(lang) + "/market"


# ---------------------------------------------------------------- fees
def parse_fee(kind):
    """'€ 70M' -> ('€', 70_000_000); 'Loan' -> ('loan', None); 'Free' -> ('free', None); unknown -> (None, None)."""
    k = (kind or "").strip()
    low = k.lower()
    if not k or low in ("n/a", "-", "?"):
        return None, None
    if "loan" in low:
        return "loan", None
    if "free" in low:
        return "free", None
    m = FEE.search(k)
    if not m:
        return None, None
    num = float(m.group(2).replace(",", "."))
    mult = {"m": 1_000_000, "k": 1_000}.get(m.group(3).lower(), 1)
    value = num * mult
    return (m.group(1), value) if value > 0 else (None, None)


def money(value, cur="€"):
    if value is None:
        return "—"
    if value >= 1_000_000_000:
        return f"{cur}{value / 1e9:.2f}B"
    if value >= 1_000_000:
        v = value / 1e6
        return f"{cur}{v:.1f}M".replace(".0M", "M")
    return f"{cur}{value / 1e3:.0f}K"


def season_start(now):
    """Start of the current football season (1 June)."""
    y = now.year if now.month >= 6 else now.year - 1
    return dt.date(y, 6, 1)


def window(day):
    m = int(day[5:7])
    return "summer" if 6 <= m <= 9 else "winter" if m in (1, 2) else None


def moves(site, now, read=None):
    """Confirmed moves of the season for every club we cover, deduplicated."""
    import match_data
    read = read or match_data.read
    start = season_start(now).isoformat()
    out = {}
    for team in (site.get("teams") or {}):
        try:
            rows = read("transfers", {"team": str(team)}) or []
        except Exception:
            rows = []
        for row in rows:
            p = row.get("player") or {}
            for mv in row.get("transfers") or []:
                day = str(mv.get("date") or "")[:10]
                if not (start <= day <= now.date().isoformat()) or not p.get("name"):
                    continue
                teams = mv.get("teams") or {}
                to, fr = teams.get("in") or {}, teams.get("out") or {}
                if not to.get("id") or str(to.get("id")) == str(fr.get("id")):
                    continue
                key = (p.get("id") or p["name"], str(to.get("id")), day)
                cur, value = parse_fee(mv.get("type"))
                out[key] = {"player": p["name"], "pid": p.get("id"), "day": day, "to": to.get("name") or "", "to_id": str(to.get("id")),
                            "from": fr.get("name") or "", "from_id": str(fr.get("id") or ""), "kind": mv.get("type") or "",
                            "cur": cur, "value": value}
    return sorted(out.values(), key=lambda m: m["day"], reverse=True)


def clubs(ms):
    """Spending / income per club from euro fees."""
    out = {}
    for m in ms:
        for tid, name, field in ((m["to_id"], m["to"], "spend"), (m["from_id"], m["from"], "income")):
            if not tid or tid == "0":
                continue
            r = out.setdefault(tid, {"id": tid, "name": name, "spend": 0.0, "income": 0.0, "in": 0, "out": 0})
            r["in" if field == "spend" else "out"] += 1
            if m["cur"] == "€":
                r[field] += m["value"]
    for r in out.values():
        r["net"] = r["spend"] - r["income"]
    return out


# ---------------------------------------------------------------- Value Index
LEAGUE_W = {"top5": 1.0, "other": 0.86}
BENCH = {"F": 0.75, "M": 0.45, "D": 0.15}


def _age_w(age):
    if not age:
        return 0.95
    return 1.08 if age <= 21 else 1.04 if age <= 24 else 1.0 if age <= 28 else 0.9 if age <= 30 else 0.8 if age <= 32 else 0.68


def value_index(season, age):
    """0-100 from this season's official numbers; None below MIN_MINUTES."""
    import tiers
    mins = season.get("min") or 0
    if mins < MIN_MINUTES:
        return None
    rating = season.get("rating")
    perf = min(1.0, max(0.0, (rating - 6.2) / 1.6)) if rating else 0.35
    play = min(1.0, mins / 1800)
    pos = season.get("pos") or "M"
    if pos == "G":
        base = 0.7 * perf + 0.3 * play
    else:
        contrib = ((season.get("g") or 0) + (season.get("a") or 0)) * 90 / mins
        base = 0.45 * perf + 0.30 * min(1.0, contrib / BENCH.get(pos, 0.45)) + 0.25 * play
    league = LEAGUE_W["top5"] if str(season.get("league_id")) in tiers.TOP5 else LEAGUE_W["other"]
    return max(1, min(99, round(100 * base * league * _age_w(age))))


def index_rows():
    import compare
    profiles, _ = compare.data()
    rows = []
    for p in profiles.values():
        s = p.get("season")
        if not s:
            continue
        v = value_index(s, p.get("age"))
        if v is None:
            continue
        rows.append({"id": p["id"], "name": p["name"], "photo": p.get("photo"), "age": p.get("age"), "pos": s.get("pos"),
                     "team": s.get("team"), "team_name": s.get("team_name"), "league": s.get("league"), "idx": v,
                     "rating": s.get("rating"), "g": s.get("g"), "a": s.get("a"), "min": s.get("min")})
    rows.sort(key=lambda r: (-r["idx"], -(r["min"] or 0)))
    return rows


def snapshot(c, rows, now):
    """Keep one Value Index per player per day (60 days) so risers and fallers come from real changes."""
    c.executescript(SCHEMA)
    day = now.date().isoformat()
    if not c.execute("SELECT 1 FROM market_index WHERE day=? LIMIT 1", (day,)).fetchone():
        c.executemany("INSERT OR IGNORE INTO market_index VALUES(?,?,?)", [(day, r["id"], r["idx"]) for r in rows])
        c.execute("DELETE FROM market_index WHERE day<?", ((now.date() - dt.timedelta(days=60)).isoformat(),))


def trends(c, rows, now):
    c.executescript(SCHEMA)
    then = (now.date() - dt.timedelta(days=7)).isoformat()
    day = c.execute("SELECT MAX(day) FROM market_index WHERE day<=?", (then,)).fetchone()[0]
    if not day:
        return None
    old = dict(c.execute("SELECT player_id, idx FROM market_index WHERE day=?", (day,)).fetchall())
    diff = [dict(r, change=r["idx"] - old[r["id"]]) for r in rows if r["id"] in old and r["idx"] != old[r["id"]]]
    up = sorted([d for d in diff if d["change"] > 0], key=lambda d: -d["change"])[:10]
    down = sorted([d for d in diff if d["change"] < 0], key=lambda d: d["change"])[:10]
    return up, down


def data(c, site, now):
    _TEAMS.clear()
    _TEAMS.update(str(k) for k in (site.get("teams") or {}))
    with _LOCK:
        hit = _CACHE.get("d")
        if hit and time.time() - hit[0] < TTL:
            return hit[1]
    ms = moves(site, now)
    rows = index_rows()
    try:
        snapshot(c, rows, now)
    except Exception:
        pass
    out = {"moves": ms, "clubs": clubs(ms), "index": rows}
    with _LOCK:
        _CACHE["d"] = (time.time(), out)
    return out


# ---------------------------------------------------------------- html
CSS = """
.mk{display:grid;gap:16px;margin-top:6px}
.mk-hero{background:#111512;color:#fff;border-radius:22px;padding:22px 18px;position:relative;overflow:hidden;text-align:center}
.mk-hero:after{content:"";position:absolute;inset:auto -30% -60% -30%;height:120%;background:radial-gradient(closest-side,#c6ff3d22,transparent);pointer-events:none}
.mk-hero svg{width:40px;height:40px;color:#c6ff3d}.mk-hero>b{display:block;color:#c6ff3d;font-size:26px;font-weight:900}
.mk-hero h1{margin:4px 0;font-size:clamp(22px,6vw,30px);color:#fff}.mk-hero p{margin:0;color:#ffffffb3;font-size:14px}
.mk-kpi{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:14px;position:relative;z-index:1}
.mk-kpi div{background:#ffffff12;border-radius:14px;padding:12px 10px;text-align:start}.mk-kpi b{display:block;font-size:20px;color:#fff;font-variant-numeric:tabular-nums}
.mk-kpi span{font-size:12px;color:#ffffffb3}.mk-kpi small{display:block;color:#c6ff3d;font-size:11.5px;margin-top:2px}
.mk-card{background:var(--sf);border:1px solid var(--line);border-radius:18px;padding:16px}
.mk-card h2{margin:0 0 12px;font-size:17px}.mk-card h3{margin:16px 0 8px;font-size:14.5px;color:var(--mute)}
.mk-tabs{display:flex;gap:6px;background:var(--sf2);border-radius:999px;padding:4px;overflow-x:auto;scrollbar-width:none;margin-bottom:12px}
.mk-tabs button{flex:1 0 auto;min-height:38px;padding:0 12px;border-radius:999px;font-weight:700;font-size:13.5px;color:var(--mute)}
.mk-tabs button[aria-pressed=true]{background:var(--sf);color:var(--ink);box-shadow:0 1px 4px #0002}
.mk-chips{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;margin-bottom:8px}
.mk-chips button{flex:0 0 auto;min-height:34px;padding:0 12px;border-radius:999px;border:1px solid var(--line);font-size:13px;font-weight:700;color:var(--ink);background:var(--sf)}
.mk-chips button[aria-pressed=true]{background:var(--ink);color:var(--sf);border-color:var(--ink)}
.mk-list{list-style:none;margin:0;padding:0}
.mk-list li{display:grid;grid-template-columns:24px 40px 1fr auto;gap:10px;align-items:center;padding:10px 0;border-bottom:1px solid var(--line)}
.mk-list li:last-child{border:0}.mk-list>li>i{font-style:normal;color:var(--mute);font-size:13px;text-align:center;font-weight:700}
.mk-list img{width:40px;height:40px;border-radius:50%;object-fit:cover;background:var(--sf2)}.mk-list img.cr{border-radius:10px;object-fit:contain;background:none}
.mk-list a{color:inherit;text-decoration:none}.mk-list strong{display:block;font-size:14.5px;line-height:1.25}
.mk-list small{display:block;color:var(--mute);font-size:12px;line-height:1.4}.mk-list b{font-size:16px;font-variant-numeric:tabular-nums;text-align:end}
.mk-list b small{font-weight:700;font-size:12px;color:var(--mute);max-width:84px;display:block;line-height:1.3}
.mk-move{display:flex;align-items:center;gap:4px;flex-wrap:wrap}.mk-move img{width:16px;height:16px;border-radius:0;background:none}
.mk-idx{display:inline-grid;place-items:center;min-width:44px;height:30px;border-radius:9px;font-weight:900;background:var(--sf2)}
.mk-idx.hi{background:#1f7a4c;color:#fff}.mk-idx.md{background:#c6ff3d;color:#111}
.up{color:#1f9d55}.down{color:#c0392b}
.mk-bar{height:6px;border-radius:9px;background:var(--sf2);margin-top:6px;overflow:hidden}.mk-bar i{display:block;height:100%;background:var(--acc,#1f7a4c)}
.mk-grid{display:grid;gap:12px}@media(min-width:760px){.mk-grid{grid-template-columns:1fr 1fr}}
.mk-box{border:1px solid var(--line);border-radius:16px;padding:12px 14px}
.mk-how{margin:0;padding-inline-start:20px;display:grid;gap:6px;font-size:14px;line-height:1.5}
.mk-note{color:var(--mute);font-size:12px;margin:10px 0 0;line-height:1.5}
.mk-lock{text-align:center}.mk-lock b{display:block;font-size:18px;margin:6px 0}.mk-lock p{color:var(--mute);margin:0 0 12px;line-height:1.5;font-size:14px}
.mk-go{display:block;width:100%;min-height:50px;border-radius:14px;background:var(--acc,#1f7a4c);color:#fff;font-weight:800;font-size:16px}
.mk-load{text-align:center;color:var(--mute);padding:30px}
"""
ICON = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M3 17l6-6 4 4 8-8"/><path d="M14 7h7v7"/></svg>')


def _img(url, cls=""):
    return f'<img src="{escape(url, quote=True)}" alt="" loading="lazy" referrerpolicy="no-referrer"{f" class={cls}" if cls else ""}>' if url else "<span></span>"


def _team_a(lang, tid, name, inner):
    import club_pages
    if str(tid) in _TEAMS:
        return f'<a href="{escape(club_pages.team_path(lang, tid, name), quote=True)}">{inner}</a>'
    return f"<div>{inner}</div>"


def _player_a(lang, pid, name, inner):
    import club_pages
    if club_pages.has_player(pid):
        return f'<a href="{escape(club_pages.player_path(lang, pid, name), quote=True)}">{inner}</a>'
    return inner


def _fee_text(lang, m):
    if m["cur"] and m["value"]:
        return money(m["value"], m["cur"])
    if m["cur"] == "free":
        return tr(lang, "free")
    if m["cur"] == "loan":
        return tr(lang, "loan")
    return "—"


def _move_li(lang, i, m):
    import club_pages
    name = _player_a(lang, m["pid"], m["player"], f'<strong><bdi>{escape(m["player"])}</bdi></strong>')
    route = (f'<small class="mk-move">{_img(CREST % m["from_id"]) if m["from_id"] else ""}<bdi>{escape(m["from"] or "—")}</bdi>'
             f'<span aria-hidden="true">→</span>{_img(CREST % m["to_id"])}<bdi>{escape(m["to"])}</bdi></small>'
             f'<small><bdi dir="ltr">{escape(m["day"])}</bdi></small>')
    inner = name + route
    title = "" if m["value"] or m["cur"] in ("free", "loan") else f' title="{escape(tr(lang, "undisclosed"), quote=True)}"'
    return (f'<li><i>{i}</i>{_img(PLAYER % m["pid"]) if m["pid"] else "<span></span>"}<div>{inner}</div>'
            + (f'<b{title}>{escape(_fee_text(lang, m))}</b></li>' if m["value"] else f'<b{title}><small>{escape(_fee_text(lang, m))}</small></b></li>'))


def _club_li(lang, i, r, key):
    import club_pages
    v = r[key]
    cls = "" if key != "net" else (" class=down" if v > 0 else " class=up")
    sign = "-" if key == "net" and v < 0 else ""
    return (f'<li><i>{i}</i>{_img(CREST % r["id"], "cr")}'
            + _team_a(lang, r["id"], r["name"], f'<strong><bdi>{escape(r["name"])}</bdi></strong><small>↓ {r["in"]} · ↑ {r["out"]}</small>') +
            f'<b{cls}><bdi dir="ltr">{sign}{escape(money(abs(v)))}</bdi></b></li>')


def _count_li(lang, i, r, key):
    import club_pages
    return (f'<li><i>{i}</i>{_img(CREST % r["id"], "cr")}'
            + _team_a(lang, r["id"], r["name"], f'<strong><bdi>{escape(r["name"])}</bdi></strong><small>↓ {r["in"]} · ↑ {r["out"]}</small>')
            + f'<b>{r[key]}</b></li>')


def _idx_badge(v):
    return f'<span class="mk-idx{" hi" if v >= 80 else " md" if v >= 65 else ""}">{v}</span>'


def _player_li(lang, i, r, extra=""):
    import club_pages
    pos = {"F": "F", "M": "M", "D": "D", "G": "G"}.get(r.get("pos") or "", "")
    meta = " · ".join(x for x in (r.get("team_name") or "", tr(lang, "age", n=r["age"]) if r.get("age") else "", pos) if x)
    return (f'<li data-pos="{pos}" data-age="{r.get("age") or 99}"><i>{i}</i>{_img(r.get("photo") or PLAYER % r["id"])}'
            + _wrap(_player_a(lang, r["id"], r["name"], f'<strong><bdi>{escape(r["name"])}</bdi></strong><small><bdi>{escape(meta)}</bdi></small>'))
            + f'<b>{_idx_badge(r["idx"])}{extra}</b></li>')


def _wrap(html):
    """Keep the grid cell a single element whether or not it is a link."""
    return html if html.startswith("<a ") else f"<span>{html}</span>"


def kpis(lang, d, now):
    ms = d["moves"]
    euro = [m for m in ms if m["cur"] == "€"]
    record = max(euro, key=lambda m: m["value"], default=None)
    cell = lambda v, k, sub="": f'<div><b>{escape(v)}</b><span>{escape(tr(lang, k))}</span>{f"<small>{escape(sub)}</small>" if sub else ""}</div>'
    middle = (cell(money(sum(m["value"] for m in euro)), "kpi_fees") + cell(money(record["value"]), "kpi_record", record["player"])) if euro else \
        (cell(f'{sum(m["cur"] == "loan" for m in ms):,}', "loan") + cell(f'{sum(m["cur"] == "free" for m in ms):,}', "free"))
    return ('<div class="mk-kpi">' + cell(f"{len(ms):,}", "kpi_moves", tr(lang, "since", d=season_start(now).isoformat()))
            + middle + cell(f"{len(d['index']):,}", "kpi_indexed") + "</div>")


def hero(lang, d, now):
    return (f'<section class="mk-hero">{ICON}<b>YALLA90</b><h1>{escape(tr(lang, "title"))}</h1><p>{escape(tr(lang, "sub"))}</p>'
            f'{kpis(lang, d, now)}</section>')


def _expensive(ms, n=TOP):
    return sorted([m for m in ms if m["cur"] and m["value"]], key=lambda m: -m["value"])[:n]


def teaser(lang, d):
    top = _expensive(d["moves"], 3)
    title = "teaser"
    if not top:
        top, title = d["moves"][:3], "latest"
    if not top:
        return ""
    return (f'<section class="mk-card"><h2>💶 {escape(tr(lang, title))}</h2><ol class="mk-list">'
            + "".join(_move_li(lang, i, m) for i, m in enumerate(top, 1)) + "</ol></section>")


def transfers_html(lang, d):
    ms = d["moves"]
    parts = []
    top, title = _expensive(ms), "expensive"
    if not top:
        top, title = ms[:TOP], "latest"
    if top:
        parts.append(f'<h3>💶 {escape(tr(lang, title))}</h3><ol class="mk-list">' + "".join(_move_li(lang, i, m) for i, m in enumerate(top, 1)) + "</ol>")
    boxes = []
    for key in ("summer", "winter"):
        w = [m for m in ms if window(m["day"]) == key]
        if w:
            best = _expensive(w, 8) or w[:8]
            boxes.append(f'<div class="mk-box"><h3>{"☀️" if key == "summer" else "❄️"} {escape(tr(lang, key))} · {escape(tr(lang, "moves", n=len(w)))}</h3>'
                         f'<ol class="mk-list">' + "".join(_move_li(lang, i, m) for i, m in enumerate(best, 1)) + "</ol></div>")
    for key in ("free", "loan"):
        w = [m for m in ms if m["cur"] == key][:8]
        if w:
            boxes.append(f'<div class="mk-box"><h3>{escape(tr(lang, key))} · {escape(tr(lang, "moves", n=len([m for m in ms if m["cur"] == key])))}</h3>'
                         f'<ol class="mk-list">' + "".join(_move_li(lang, i, m) for i, m in enumerate(w, 1)) + "</ol></div>")
    if boxes:
        parts.append(f'<div class="mk-grid">{"".join(boxes)}</div>')
    return "".join(parts) or f'<p class="mk-note">—</p>'


def clubs_html(lang, d):
    cl = list(d["clubs"].values())
    if not cl:
        return '<p class="mk-note">—</p>'
    boxes = []
    if not any(r["spend"] or r["income"] for r in cl):
        for key, label in (("in", "most_in"), ("out", "most_out")):
            top = sorted([r for r in cl if r[key]], key=lambda r: -r[key])[:10]
            boxes.append(f'<div class="mk-box"><h3>{escape(tr(lang, label))}</h3><ol class="mk-list">'
                         + "".join(_count_li(lang, i, r, key) for i, r in enumerate(top, 1)) + "</ol></div>")
        return f'<div class="mk-grid">{"".join(boxes)}</div>'
    for key, label, rev in (("spend", "clubs_spend", True), ("income", "clubs_income", True), ("net", "clubs_net", True)):
        top = sorted([r for r in cl if r[key]], key=lambda r: -r[key] if rev else r[key])[:10]
        if top:
            boxes.append(f'<div class="mk-box"><h3>{escape(tr(lang, label))}</h3><ol class="mk-list">'
                         + "".join(_club_li(lang, i, r, key) for i, r in enumerate(top, 1)) + "</ol></div>")
    return f'<div class="mk-grid">{"".join(boxes)}</div>'


def leagues_html(lang, d, site):
    import club_pages
    totals = {}
    for r in d["clubs"].values():
        try:
            lid = str(club_pages.team_league(site, str(r["id"]))[0])
        except Exception:
            continue
        meta = (site.get("leagues") or {}).get(lid)
        if not meta or meta.get("kind") != "league":
            continue
        t = totals.setdefault(lid, {"name": meta.get("name"), "spend": 0.0, "income": 0.0, "in": 0, "out": 0})
        for k in ("spend", "income", "in", "out"):
            t[k] += r[k]
    if not any(t["spend"] for t in totals.values()):
        rows = sorted(totals.items(), key=lambda x: -x[1]["in"])
        if not rows:
            return '<p class="mk-note">—</p>'
        top = rows[0][1]["in"] or 1
        items = "".join(f'<li style="grid-template-columns:24px 1fr auto"><i>{i}</i><div><strong><bdi>{escape(t["name"] or "")}</bdi></strong>'
                        f'<small>↓ {t["in"]} · ↑ {t["out"]}</small><div class="mk-bar"><i style="width:{t["in"] * 100 / top:.0f}%"></i></div></div>'
                        f'<b>{t["in"]}</b></li>' for i, (lid, t) in enumerate(rows, 1))
        return f'<h3>{escape(tr(lang, "league_moves"))}</h3><ol class="mk-list">{items}</ol>'
    rows = sorted(totals.items(), key=lambda x: -x[1]["spend"])
    top = rows[0][1]["spend"] or 1
    items = "".join(f'<li style="grid-template-columns:24px 1fr auto"><i>{i}</i><div><strong><bdi>{escape(t["name"] or "")}</bdi></strong>'
                    f'<small>↑ {escape(money(t["income"]))}</small><div class="mk-bar"><i style="width:{t["spend"] * 100 / top:.0f}%"></i></div></div>'
                    f'<b>{escape(money(t["spend"]))}</b></li>' for i, (lid, t) in enumerate(rows, 1))
    return f'<h3>{escape(tr(lang, "league_spend"))}</h3><ol class="mk-list">{items}</ol>'


def index_html(lang, d, premium=True):
    rows = d["index"]
    if not rows:
        return '<p class="mk-note">—</p>'
    if not premium:
        import premium_gate
        items = "".join(_player_li(lang, i, r) for i, r in enumerate(rows[:10], 1))
        how = "".join(f"<li>{escape(tr(lang, k))}</li>" for k in ("h1", "h2", "h3", "h4", "h5"))
        more = max(0, min(len(rows), 200) - 10)
        return (f'<p class="mk-note" style="margin:0 0 10px">ℹ️ {escape(tr(lang, "idx_note"))}</p><ol class="mk-list">{items}</ol>'
                + premium_gate.lock(lang, "market", premium_gate.tr(lang, "market_more", n=more) if more else "")
                + f'<h3>🧮 {escape(tr(lang, "how"))}</h3><ul class="mk-how">{how}</ul>')
    chips = "".join(f'<button type="button" data-f="{k}" aria-pressed="{"true" if k == "all" else "false"}">{escape(tr(lang, lab))}</button>'
                    for k, lab in (("all", "all_pos"), ("F", "pos_F"), ("M", "pos_M"), ("D", "pos_D"), ("G", "pos_G"),
                                   ("u23", "u23"), ("u21", "u21"), ("u18", "u18")))
    items = "".join(_player_li(lang, i, r) for i, r in enumerate(rows[:200], 1))
    by_club = {}
    for r in rows:
        if r.get("team"):
            by_club.setdefault(r["team"], {"name": r.get("team_name") or "", "v": []})["v"].append(r["idx"])
    club_rank = sorted(((tid, c["name"], sum(sorted(c["v"], reverse=True)[:11]) / min(11, len(c["v"])), len(c["v"]))
                        for tid, c in by_club.items() if len(c["v"]) >= 5), key=lambda x: -x[2])[:10]
    import club_pages
    clubs_l = "".join(f'<li><i>{i}</i>{_img(CREST % tid, "cr")}'
                      + _team_a(lang, tid, name, f'<strong><bdi>{escape(name)}</bdi></strong><small>{n}</small>')
                      + f'<b>{_idx_badge(round(v))}</b></li>'
                      for i, (tid, name, v, n) in enumerate(club_rank, 1))
    how = "".join(f"<li>{escape(tr(lang, k))}</li>" for k in ("h1", "h2", "h3", "h4", "h5"))
    return (f'<p class="mk-note" style="margin:0 0 10px">ℹ️ {escape(tr(lang, "idx_note"))}</p><div class="mk-chips" id="mkF">{chips}</div>'
            f'<ol class="mk-list" id="mkIdx">{items}</ol>'
            + (f'<h3>🏟️ {escape(tr(lang, "club_idx"))}</h3><p class="mk-note" style="margin:0 0 6px">{escape(tr(lang, "club_idx_note"))}</p>'
               f'<ol class="mk-list">{clubs_l}</ol>' if clubs_l else "")
            + f'<h3>🧮 {escape(tr(lang, "how"))}</h3><ul class="mk-how">{how}</ul>')


def trend_html(lang, c, d, now, premium=True):
    if not premium:
        import premium_gate
        return premium_gate.lock(lang, "market")
    try:
        t = trends(c, d["index"], now)
    except Exception:
        t = None
    if not t or not (t[0] or t[1]):
        return f'<p class="mk-note">{escape(tr(lang, "trend_wait"))}</p>'
    up, down = t
    box = lambda key, items, cls: (f'<div class="mk-box"><h3>{escape(tr(lang, key))}</h3><ol class="mk-list">'
                                   + "".join(_player_li(lang, i, r, f' <small class="{cls}">{"+" if r["change"] > 0 else ""}{r["change"]}</small>')
                                             for i, r in enumerate(items, 1)) + "</ol></div>")
    return f'<div class="mk-grid">{box("risers", up, "up")}{box("fallers", down, "down")}</div>'


def body(lang, c, site, now, premium=True):
    d = data(c, site, now)
    tabs = (("transfers", "t_transfers", lambda: transfers_html(lang, d)), ("clubs", "t_clubs", lambda: clubs_html(lang, d)),
            ("leagues", "t_leagues", lambda: leagues_html(lang, d, site)), ("index", "t_index", lambda: index_html(lang, d, premium)),
            ("trend", "t_trend", lambda: trend_html(lang, c, d, now, premium)))
    head = "".join(f'<button type="button" data-mk-tab="{k}" aria-pressed="{"true" if i == 0 else "false"}">{escape(tr(lang, lab))}</button>'
                   for i, (k, lab, _) in enumerate(tabs))
    views = "".join(f'<div data-mk-view="{k}"{" hidden" if i else ""}>{fn()}</div>' for i, (k, _, fn) in enumerate(tabs))
    return f'<section class="mk-card"><div class="mk-tabs" role="group">{head}</div>{views}<p class="mk-note">{escape(tr(lang, "src"))}</p></section>'


def script(lang):
    import compare
    return ("<script>(()=>{const P=" + json.dumps(prefix(lang)) + ";"
            "const wire=()=>{document.querySelectorAll('[data-mk-tab]').forEach(b=>b.onclick=()=>{document.querySelectorAll('[data-mk-tab]').forEach(x=>x.setAttribute('aria-pressed',x===b));"
            "document.querySelectorAll('[data-mk-view]').forEach(v=>v.hidden=v.dataset.mkView!==b.dataset.mkTab)});"
            "const F=document.getElementById('mkF');if(F)F.querySelectorAll('button').forEach(b=>b.onclick=()=>{F.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',x===b));"
            "const f=b.dataset.f;let n=0;document.querySelectorAll('#mkIdx li').forEach(li=>{const a=+li.dataset.age,p=li.dataset.pos;"
            "const ok=f==='all'||f===p||(f==='u23'&&a<23)||(f==='u21'&&a<21)||(f==='u18'&&a<18);li.hidden=!ok||n>=100;if(ok)n++;"
            "if(ok&&!li.hidden)li.querySelector('i').textContent=n})})};"
            "const G=document.getElementById('mkFull');if(!G)return;let t=null;try{t=localStorage.getItem('kp_tok')}catch(e){}"
            "const lock=G.querySelector('.mk-lock');G.querySelector('[data-login]')?.addEventListener('click',()=>{try{localStorage.setItem('y90_return',location.pathname)}catch(e){}location.href=P+'/#login'});"
            "if(!t)return;lock&&(lock.hidden=true);G.insertAdjacentHTML('beforeend','<div class=mk-load>…</div>');"
            "fetch('/api/market/full?lang='+encodeURIComponent(G.dataset.l),{headers:{Authorization:'Bearer '+t}}).then(r=>r.ok?r.json():Promise.reject(r.status))"
            ".then(j=>{G.innerHTML=j.html;wire()}).catch(s=>{if(window.y90fail)return y90fail(G,lock,s);const l=G.querySelector('.mk-load');if(l)l.remove();lock&&(lock.hidden=false)})})()</script>")


def page(lang, c, site, now):
    import compare
    d = data(c, site, now)
    gate = (f'<div id="mkFull" data-l="{escape(lang)}"><section class="mk-card mk-lock"><span style="font-size:30px">🔒</span>'
            f'<b>{escape(compare.tr(lang, "lock_title"))}</b><p>{escape(tr(lang, "lock"))}</p>'
            f'<button class="mk-go" type="button" data-login>{escape(compare.tr(lang, "lock_btn"))}</button></section></div>')
    return f"<style>{CSS}</style><div class='mk'>{hero(lang, d, now)}{teaser(lang, d)}{gate}</div>{script(lang)}"


def sitemap_urls(origin, langs):
    alts = "".join(f'<xhtml:link rel="alternate" hreflang="{"ckb" if l == "ku" else l}" href="{escape(origin + path(l))}"/>' for l in langs)
    return [f"<url><loc>{escape(origin + '/market')}</loc>{alts}<changefreq>daily</changefreq></url>"]
