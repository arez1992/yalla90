"""Home "Discover YALLA90" slider: one slide per Explore section, each showing a real example from that section's data.

Replaces the old "How it works" card. A slide is shown only when its section has real data right now; nothing is invented.
Built server-side and cached for 10 minutes per language, so the home page makes one small request.
"""
from html import escape
import threading
import time

TTL = 600
_CACHE = {}
_LOCK = threading.Lock()
HEAD = {"en": ("Discover YALLA90", "Open"), "ku": ("YALLA90 بناسە", "بیکەرەوە"), "ar": ("اكتشف YALLA90", "افتح"),
        "es": ("Descubre YALLA90", "Abrir"), "pt": ("Descubra o YALLA90", "Abrir"), "fr": ("Découvrez YALLA90", "Ouvrir"),
        "tr": ("YALLA90'ı keşfet", "Aç"), "fa": ("YALLA90 را کشف کنید", "باز کردن"), "id": ("Jelajahi YALLA90", "Buka"),
        "hi": ("YALLA90 को जानें", "खोलें"), "de": ("Entdecke YALLA90", "Öffnen"), "it": ("Scopri YALLA90", "Apri"),
        "nl": ("Ontdek YALLA90", "Openen"), "ja": ("YALLA90 を発見", "開く"), "ko": ("YALLA90 둘러보기", "열기"),
        "pl": ("Odkryj YALLA90", "Otwórz"), "sv": ("Upptäck YALLA90", "Öppna"), "vi": ("Khám phá YALLA90", "Mở"),
        "th": ("สำรวจ YALLA90", "เปิด"), "no": ("Oppdag YALLA90", "Åpne")}
_SV = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
ICON = {"awards": '<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0V4Z"/><path d="M17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3"/>',
        "players": '<circle cx="9" cy="7" r="4"/><path d="M3 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2"/><path d="M16 3.13a4 4 0 0 1 0 7.75M21 21v-2a4 4 0 0 0-3-3.85"/>',
        "teams": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>', "stats": '<path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/>',
        "analysis": '<path d="M3 3v18h18"/><path d="M8 17V9M13 17V5M18 17v-6"/>', "market": '<path d="M3 17l6-6 4 4 8-8"/><path d="M14 7h7v7"/>'}
COLOR = {"awards": "#c6ff3d", "players": "#4ade80", "teams": "#60a5fa", "stats": "#fbbf24", "analysis": "#a78bfa", "market": "#f472b6"}


def _logo(url):
    if not isinstance(url, str) or not url.startswith("https://media.api-sports.io/"):
        return ""
    return f'<img src="{escape(url, quote=True)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.remove()">'


def _slide(kind, label, title, lines, href, cta, logos=()):
    rows = "".join(f'<li><span>{escape(k)}</span><b><bdi>{escape(str(v))}</bdi></b></li>' for k, v in lines)
    imgs = "".join(_logo(u) for u in logos if u)
    return (f'<a class="sc-s" href="{escape(href, quote=True)}" data-ln="hub" style="--c:{COLOR[kind]}">'
            f'<span class="sc-top"><i>{_SV}{ICON[kind]}</svg></i><small>{escape(label)}</small>{f"<span class=sc-lg>{imgs}</span>" if imgs else ""}</span>'
            f'<strong><bdi>{escape(title)}</bdi></strong><ul>{rows}</ul><span class="sc-go">{escape(cta)} <em>→</em></span></a>')


def _awards(lang, c, cta):
    import awards
    d = awards.load(c)
    if not d:
        return None
    g = d["scopes"]["global"]
    p, co = g.get("player"), g.get("coach")
    if not p:
        return None
    lines = [(awards.tr(lang, "player"), f'{p["name"]} · {p["score"]:.1f}')]
    if co:
        lines.append((awards.tr(lang, "coach"), f'{co["name"]} · {co["score"]:.1f}'))
    if g.get("xi"):
        lines.append((awards.tr(lang, "totw"), awards.tr(lang, "formation", f="\u2066" + g["xi"]["formation"] + "\u2069")))
    return _slide("awards", awards.tr(lang, "short"), f'{awards.tr(lang, "week", n=int(d["week"][-2:]))} · {d["week"][:4]}',
                  lines, awards.path(lang), cta, [p.get("logo"), (co or {}).get("logo")])


def _players(lang, views, cta):
    import compare
    pop = compare.popular(views, limit=1)
    if not pop:
        return None
    a, b = pop[0]
    sa, sb = (a.get("season") or {}), (b.get("season") or {})
    lines = []
    for key in ("g", "a", "rating"):
        if sa.get(key) is not None and sb.get(key) is not None:
            lines.append((compare.tr(lang, key), f'{sa[key]:g} – {sb[key]:g}' if isinstance(sa[key], (int, float)) else f"{sa[key]} – {sb[key]}"))
    if not lines:
        lines.append((compare.tr(lang, "club"), f'{a.get("team_name") or "—"} · {b.get("team_name") or "—"}'))
    return _slide("players", compare.tr(lang, "title"), f'{a["name"]} {compare.tr(lang, "vs")} {b["name"]}', lines,
                  compare.pair_path(lang, a, b), cta)


def _teams(lang, site, views, cta):
    import compare, team_compare
    pairs, _ = team_compare.popular(site, views)
    if not pairs:
        return None
    x, y, label = pairs[0]
    lines = [(compare.tr(lang, "league"), x.get("league") or "—")] if x.get("league") else []
    if x.get("position") and y.get("position"):
        lines.append((compare.tr(lang, "position"), f'#{x["position"]} – #{y["position"]}'))
    lines.append((compare.tr(lang, "h2h"), compare.tr(lang, "t_compare_btn")))
    return _slide("teams", compare.tr(lang, "t_title"), label or f'{x["name"]} {compare.tr(lang, "vs")} {y["name"]}', lines,
                  team_compare.team_path(lang, x, y), cta, [x.get("logo"), y.get("logo")])


def _stats(lang, site, cta):
    import compare, stats_centre
    season, _ = stats_centre._players(site)
    rows = sorted((r for r in season if r.get("g")), key=lambda r: (-r["g"], -(r.get("a") or 0)))
    if not rows:
        return None
    top = rows[0]
    lines = [(compare.tr(lang, "g"), top["g"])]
    if top.get("a") is not None:
        lines.append((compare.tr(lang, "a"), top["a"]))
    if top.get("league"):
        lines.append((compare.tr(lang, "league"), top["league"]))
    return _slide("stats", stats_centre.tr(lang, "title"), f'{compare.tr(lang, "top_scorer")}: {top["name"]}', lines,
                  stats_centre.path(lang), cta)


def _analysis(lang, site, cta):
    import analysis_center
    for lid in ("39", "140", "135", "78", "61"):
        meta, table, _ = analysis_center._table(site, lid)
        if meta and len(table) >= 2:
            lead, second = table[0], table[1]
            name = (meta.get("name") if isinstance(meta, dict) else None) or ""
            lines = [(analysis_center.tr(lang, "leader"), f'{lead.get("name") or "—"} · {lead["pts"]} {analysis_center.tr(lang, "pts")}'),
                     (analysis_center.tr(lang, "gap"), f'{lead["pts"] - second["pts"]} {analysis_center.tr(lang, "pts")}')]
            return _slide("analysis", analysis_center.tr(lang, "hub_title"), f'{analysis_center.tr(lang, "title_race")} · {name}'.strip(" ·"),
                          lines, analysis_center.path(lang, "competition", lid), cta)
    return None


def _market(lang, c, site, now, cta):
    import market
    d = market.data(c, site, now)
    rows = d.get("index") or []
    if rows:
        top = rows[0]
        lines = [(market.tr(lang, "t_index"), top["idx"])]
        if top.get("team_name"):
            lines.append(("", top["team_name"]))
        if d.get("moves"):
            mv = d["moves"][0]
            lines.append((market.tr(lang, "latest"), f'{mv["player"]} → {mv["to"]}'))
        return _slide("market", market.tr(lang, "title"), f'{market.tr(lang, "idx_title")}: {top["name"]}', lines, market.path(lang), cta)
    if d.get("moves"):
        mv = d["moves"][0]
        return _slide("market", market.tr(lang, "title"), market.tr(lang, "latest"), [(mv["player"], f'{mv["from"]} → {mv["to"]}')],
                      market.path(lang), cta)
    return None


def build(lang, c, site, now, compare_views=(), team_views=()):
    head, cta = HEAD.get(lang) or HEAD["en"]
    slides = []
    for fn in (lambda: _awards(lang, c, cta), lambda: _players(lang, compare_views, cta), lambda: _teams(lang, site, team_views, cta),
               lambda: _stats(lang, site, cta), lambda: _analysis(lang, site, cta), lambda: _market(lang, c, site, now, cta)):
        try:
            s = fn()
        except Exception:
            s = None
        if s:
            slides.append(s)
    if not slides:
        return ""
    dots = "".join(f"<i{' class=on' if i == 0 else ''}></i>" for i in range(len(slides)))
    return (f'<h2 class="sc-h">{escape(head)}</h2><div class="sc-tr" id="scTr">{"".join(slides)}</div>'
            f'<div class="sc-dots" id="scDots">{dots}</div>')


def cached(lang, c, site, now, compare_views=(), team_views=()):
    with _LOCK:
        hit = _CACHE.get(lang)
        if hit and time.time() - hit[0] < TTL:
            return hit[1]
    html = build(lang, c, site, now, compare_views, team_views)
    with _LOCK:
        _CACHE[lang] = (time.time(), html)
    return html
