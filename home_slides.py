"""Home sidebar slider: league tables and top scorers of the big leagues (official API-Football data, crests and
player photos). The 'Latest predictions' list stays the first slide; these slides are added after it."""
import time
from html import escape

BIG = ("39", "140", "135", "78", "61")   # Premier League, La Liga, Serie A, Bundesliga, Ligue 1

L = {
 "en": ("Table", "Top scorers", "Predictions", "Full table", "P", "GD", "Pts", "Goals", "Assists"),
 "ku": ("خشتە", "باشترین گۆڵکاران", "پێشبینییەکان", "خشتەی تەواو", "ی", "+/-", "خاڵ", "گۆڵ", "ئەسیست"),
 "ar": ("الترتيب", "الهدافون", "التوقعات", "الترتيب الكامل", "لعب", "+/-", "نقاط", "أهداف", "صناعة"),
 "es": ("Clasificación", "Goleadores", "Predicciones", "Tabla completa", "PJ", "DG", "Pts", "Goles", "Asist."),
 "pt": ("Classificação", "Artilheiros", "Previsões", "Tabela completa", "J", "SG", "Pts", "Gols", "Assist."),
 "fr": ("Classement", "Buteurs", "Pronostics", "Classement complet", "J", "Diff", "Pts", "Buts", "Passes"),
 "tr": ("Puan durumu", "Gol krallığı", "Tahminler", "Tüm tablo", "O", "AV", "P", "Gol", "Asist"),
 "fa": ("جدول", "گلزنان برتر", "پیش‌بینی‌ها", "جدول کامل", "ب", "+/-", "امتیاز", "گل", "پاس گل"),
 "id": ("Klasemen", "Top skor", "Prediksi", "Klasemen lengkap", "M", "SG", "Poin", "Gol", "Assist"),
 "hi": ("तालिका", "टॉप स्कोरर", "भविष्यवाणियाँ", "पूरी तालिका", "मै", "+/-", "अंक", "गोल", "असिस्ट"),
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


def seasons():
    return {lid: s for lid in BIG if (s := season(lid))}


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
    body = "".join(
        f'<tr><td class="r">{x.get("rank")}</td><td class="n">{club_pages.team_link(lang, (x.get("team") or {}).get("id"), (x.get("team") or {}).get("name"), _img((x.get("team") or {}).get("logo"), 20) + "<bdi>" + escape((x.get("team") or {}).get("name") or "") + "</bdi>")}</td>'
        f'<td>{(x.get("all") or {}).get("played", "")}</td><td dir="ltr">{x.get("goalsDiff", 0):+d}</td><td><b>{x.get("points")}</b></td></tr>'
        for x in groups[0][:10] if isinstance(x.get("goalsDiff"), int))
    return (f'<div class="hs-s" data-g="t"><h2>{_img(lg.get("logo"), 24, "hs-lg")}<span><bdi>{escape(lg.get("name") or "")}</bdi><small>{escape(t[0])}</small></span></h2>'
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


def slides(lang, data):
    key = lang
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    tables, scorers = [], []
    for lid, s in seasons().items():
        tables.append(table_slide(lang, lid, s, data))
        scorers.append(scorers_slide(lang, lid, s))
    html = "".join(x for x in tables if x) + "".join(x for x in scorers if x)
    _CACHE[key] = (time.time(), html)
    return html
