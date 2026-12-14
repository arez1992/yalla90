"""Home sidebar slider: league tables and top scorers of the big leagues (official API-Football data, crests and
player photos). The 'Latest predictions' list stays the first slide; these slides are added after it."""
import time
from html import escape

BIG = ("39", "140", "135", "78", "61", "253")   # Premier League, La Liga, Serie A, Bundesliga, Ligue 1, MLS
# competitions shown first for visitors from these countries
LOCAL = {"US": ("253",), "CA": ("253",), "ES": ("140",), "IT": ("135",), "DE": ("78",), "AT": ("78",), "FR": ("61",),
         "GB": ("39",), "MX": ("253",)}

L = {
 "en": ("Table", "Top scorers", "Predictions", "Full table", "P", "GD", "Pts", "Goals", "Assists", "Top assists"),
 "ku": ("خشتە", "باشترین گۆڵکاران", "پێشبینییەکان", "خشتەی تەواو", "ی", "+/-", "خاڵ", "گۆڵ", "ئەسیست", "زۆرترین ئەسیست"),
 "ar": ("الترتيب", "الهدافون", "التوقعات", "الترتيب الكامل", "لعب", "+/-", "نقاط", "أهداف", "صناعة", "صناع الأهداف"),
 "es": ("Clasificación", "Goleadores", "Predicciones", "Tabla completa", "PJ", "DG", "Pts", "Goles", "Asist.", "Máximos asistentes"),
 "pt": ("Classificação", "Artilheiros", "Previsões", "Tabela completa", "J", "SG", "Pts", "Gols", "Assist.", "Líderes em assistências"),
 "fr": ("Classement", "Buteurs", "Pronostics", "Classement complet", "J", "Diff", "Pts", "Buts", "Passes", "Meilleurs passeurs"),
 "tr": ("Puan durumu", "Gol krallığı", "Tahminler", "Tüm tablo", "O", "AV", "P", "Gol", "Asist", "Asist krallığı"),
 "fa": ("جدول", "گلزنان برتر", "پیش‌بینی‌ها", "جدول کامل", "ب", "+/-", "امتیاز", "گل", "پاس گل", "بیشترین پاس گل"),
 "id": ("Klasemen", "Top skor", "Prediksi", "Klasemen lengkap", "M", "SG", "Poin", "Gol", "Assist", "Top assist"),
 "hi": ("तालिका", "टॉप स्कोरर", "भविष्यवाणियाँ", "पूरी तालिका", "मै", "+/-", "अंक", "गोल", "असिस्ट", "सबसे ज़्यादा असिस्ट"),
}
_CACHE = {}


def labels(lang):
    return L.get(lang, L["en"])


def season(lid):
    import league_seo
    for record in league_seo.cache_response("leagues", id=lid) or []:
        if (record.get("league") or {}).get("id") == int(lid):
            years = [s.get("year") for s in record.get("seasons", []) if s.get("current")]
            if len(years) == 1 and type(years[0]) is int:
                return years[0]
    return None


def seasons(data=None):
    """Big leagues (home slider) plus every competition on the site (league pages' scorer and assist lists)."""
    ids = list(BIG) + [k for k in ((data or {}).get("leagues") or {}) if str(k).isdecimal() and k not in BIG]
    return {lid: s for lid in ids if (s := season(lid))}


def _img(url, size, cls=""):
    import league_seo
    if not isinstance(url, str) or not url.startswith("https://media.api-sports.io/"):
        return f'<span class="hs-ph {cls}" style="width:{size}px;height:{size}px"></span>'
    return (f'<img class="{cls}" src="{escape(league_seo.small(url), quote=True)}" alt="" width="{size}" height="{size}" loading="lazy" '
            f'decoding="async" referrerpolicy="no-referrer" onerror="this.style.visibility=\'hidden\'">')


def table_slide(lang, lid, s, data):
    import club_pages
    import league_seo
    import match_data
    rows = match_data.read("standings", {"league": lid, "season": s}) or []
    groups = [g for r in rows if str((r.get("league") or {}).get("id")) == lid for g in ((r.get("league") or {}).get("standings") or [])]
    if not groups or not groups[0]:
        return ""
    lg = rows[0]["league"]
    t = labels(lang)
    if len(groups) > 1:            # conferences (MLS): one table per conference on the same slide
        return "".join(_table_slide_group(lang, lid, lg, g, t) for g in groups[:2] if g)
    return _table_slide_group(lang, lid, lg, groups[0], t)


def _table_slide_group(lang, lid, lg, group, t):
    import club_pages
    import league_seo
    sub = (group[0].get("group") or "") if group else ""
    sub = sub.replace(lg.get("name") or "", "").strip(" -:") if sub and sub != lg.get("name") else ""
    body = "".join(
        f'<tr><td class="r">{x.get("rank")}</td><td class="n">{club_pages.team_link(lang, (x.get("team") or {}).get("id"), (x.get("team") or {}).get("name"), _img((x.get("team") or {}).get("logo"), 20) + "<bdi>" + escape((x.get("team") or {}).get("name") or "") + "</bdi>")}</td>'
        f'<td>{(x.get("all") or {}).get("played", "")}</td><td dir="ltr">{x.get("goalsDiff", 0):+d}</td><td><b>{x.get("points")}</b></td></tr>'
        for x in group[:10] if isinstance(x.get("goalsDiff"), int))
    return (f'<div class="hs-s" data-g="t"><h2>{_img(lg.get("logo"), 24, "hs-lg")}<span><bdi>{escape(lg.get("name") or "")}</bdi><small>{escape(t[0])}'
            + (f' · <bdi>{escape(sub)}</bdi>' if sub else "") + '</small></span></h2>'
            f'<table class="hs-t"><thead><tr><th>#</th><th></th><th>{escape(t[4])}</th><th>{escape(t[5])}</th><th>{escape(t[6])}</th></tr></thead><tbody>{body}</tbody></table>'
            f'<a class="hs-more" href="{escape(league_seo.path(lang, lid), quote=True)}">{escape(t[3])} ›</a></div>')


def scorers_slide(lang, lid, s):
    import club_pages
    import match_data
    rows = match_data.read("players/topscorers", {"league": lid, "season": s}) or []
    if not rows:
        return ""
    t = labels(lang)
    name = ((rows[0].get("statistics") or [{}])[0].get("league") or {}).get("name") or ""
    logo = ((rows[0].get("statistics") or [{}])[0].get("league") or {}).get("logo")
    items = []
    for i, r in enumerate(rows[:10]):
        pl, st = r.get("player") or {}, (r.get("statistics") or [{}])[0]
        team, goals = st.get("team") or {}, st.get("goals") or {}
        if not pl.get("id") or goals.get("total") is None:
            continue
        who = (f'<span class="hs-face">{_img(pl.get("photo"), 40)}</span><span class="hs-who"><b><bdi>{escape(pl.get("name") or "")}</bdi></b>'
               f'<small>{_img(team.get("logo"), 16)}<bdi>{escape(team.get("name") or "")}</bdi></small></span>')
        items.append(f'<li class="{"top" if i == 0 else ""}"><i>{i + 1}</i>{club_pages.player_link(lang, pl["id"], who)}'
                     f'<span class="hs-g"><b>{goals.get("total")}</b><small>{escape(t[7])}{" · " + str(goals["assists"]) + " " + escape(t[8]) if goals.get("assists") else ""}</small></span></li>')
    if not items:
        return ""
    return (f'<div class="hs-s" data-g="s"><h2>{_img(logo, 24, "hs-lg")}<span><bdi>{escape(name)}</bdi><small>{escape(t[1])}</small></span></h2>'
            f'<ol class="hs-sc">{"".join(items)}</ol></div>')


def slides(lang, data, country=""):
    first = LOCAL.get((country or "").upper(), ())
    key = lang + "|" + ",".join(first)
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    tables, scorers = [], []
    order = sorted(BIG, key=lambda lid: (lid not in first, BIG.index(lid)))
    for lid in order:
        s = season(lid)
        if not s:
            continue
        tables.append(table_slide(lang, lid, s, data))
        scorers.append(scorers_slide(lang, lid, s))
    html = "".join(x for x in tables if x) + "".join(x for x in scorers if x)
    _CACHE[key] = (time.time(), html)
    return html


LEAD_CSS = """<style>.ld{display:grid;gap:14px}@media(min-width:760px){.ld{grid-template-columns:1fr 1fr}}
.ld h2{display:flex;align-items:center;gap:8px;font-size:17px;margin:0 0 10px}.ld ol{list-style:none;margin:10px 12px 12px;padding:0;display:grid;gap:6px}
.ld li{display:flex;align-items:center;gap:10px;padding:8px 10px;border-radius:14px;background:var(--sf2,#f6f7f9)}
.ld li.top{background:linear-gradient(135deg,var(--accbg,#e3f5ec),var(--sf2,#f6f7f9))}.ld li>i{font-style:normal;font-weight:900;color:var(--mute,#647);width:18px;text-align:center}
.ld li>a,.ld li>span.p{display:flex;align-items:center;gap:10px;flex:1;min-width:0;color:inherit;text-decoration:none}
.ld .f{width:42px;height:42px;border-radius:50%;overflow:hidden;flex:none;background:var(--sf,#fff);border:2px solid var(--line,#e6e9ed)}.ld .f img{width:100%;height:100%;object-fit:cover}
.ld .w{display:grid;min-width:0}.ld .w b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:14px}
.ld .w small{display:flex;align-items:center;gap:5px;color:var(--mute,#647);font-size:12px}.ld .w small img{width:16px;height:16px;object-fit:contain}
.ld .n{display:grid;justify-items:end;flex:none}.ld .n b{font-size:21px;font-weight:900;color:var(--acc,#00875a);line-height:1}.ld .n small{font-size:10.5px;color:var(--mute,#647)}</style>"""


def _leader_list(lang, rows, key, title):
    import club_pages
    t = labels(lang)
    items = []
    for r in rows[:10]:
        pl, st = r.get("player") or {}, (r.get("statistics") or [{}])[0]
        team, goals = st.get("team") or {}, st.get("goals") or {}
        value = goals.get("total" if key == "g" else "assists")
        if not pl.get("id") or not value:
            continue
        other = goals.get("assists") if key == "g" else goals.get("total")
        who = (f'<span class="f">{_img(pl.get("photo"), 42)}</span><span class="w"><b><bdi>{escape(pl.get("name") or "")}</bdi></b>'
               f'<small>{_img(team.get("logo"), 16)}<bdi>{escape(team.get("name") or "")}</bdi></small></span>')
        sub = (t[8] if key == "g" else t[7]) + (f" {other}" if other else "")
        link = club_pages.player_link(lang, pl["id"], who)
        items.append(f'<li class="{"top" if not items else ""}"><i>{len(items) + 1}</i>{link if link != who else "<span class=p>" + who + "</span>"}'
                     f'<span class="n"><b>{value}</b><small>{escape(t[7] if key == "g" else t[8])}{" · " + escape(sub) if other else ""}</small></span></li>')
    return f'<section><h2>{"⚽" if key == "g" else "🅰️"} {escape(title)}</h2><ol>{"".join(items)}</ol></section>' if items else ""


def leaders_html(lang, lid, s):
    """Top scorers and top assists of a competition (league page, under the results table)."""
    import match_data
    if not s:
        return ""
    t = labels(lang)
    scorers = _leader_list(lang, match_data.read("players/topscorers", {"league": str(lid), "season": s}) or [], "g", t[1])
    assists = _leader_list(lang, match_data.read("players/topassists", {"league": str(lid), "season": s}) or [], "a", t[9])
    if not (scorers or assists):
        return ""
    return f'{LEAD_CSS}<section class="intel-card intel-wide"><div class="ld">{scorers}{assists}</div></section>'
