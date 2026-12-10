"""Read-only league and match intelligence from the existing public snapshot and provider cache."""
from collections import defaultdict
from functools import lru_cache
from hashlib import sha1
from html import escape
import json
from pathlib import Path
from time import time
import re
from urllib.parse import urlencode, urlsplit

import seo
import sources

# Home, fixtures, results, recent form, head to head, home form, away form,
# results table, teams, played, points, goals, season, public pick, competition.
LABELS = {
    "en": ("Home", "Upcoming fixtures", "Latest results", "Recent form", "Head to head", "Home form", "Away form", "Results table", "Team", "Played", "Points", "Goals", "Season", "Public prediction", "Competition"),
    "ar": ("الرئيسية", "المباريات القادمة", "أحدث النتائج", "الأداء الأخير", "المواجهات المباشرة", "الأداء على الأرض", "الأداء خارج الأرض", "جدول النتائج", "الفريق", "لعب", "النقاط", "الأهداف", "الموسم", "توقع عام", "البطولة"),
    "ku": ("سەرەکی", "یارییە داهاتووەکان", "نوێترین ئەنجامەکان", "ئاستی دوایی", "یارییە ڕووبەڕووەکان", "ئاست لە ماڵەوە", "ئاست لە دەرەوە", "خشتەی ئەنجامەکان", "تیم", "یاری", "خاڵ", "گۆڵ", "وەرز", "پێشبینی گشتی", "پاڵەوانێتی"),
    "es": ("Inicio", "Próximos partidos", "Últimos resultados", "Forma reciente", "Enfrentamientos directos", "Forma en casa", "Forma fuera", "Tabla de resultados", "Equipo", "Jugados", "Puntos", "Goles", "Temporada", "Pronóstico público", "Competición"),
    "pt": ("Início", "Próximos jogos", "Últimos resultados", "Forma recente", "Confrontos diretos", "Desempenho em casa", "Desempenho fora", "Tabela de resultados", "Equipa", "Jogos", "Pontos", "Golos", "Época", "Previsão pública", "Competição"),
    "fr": ("Accueil", "Prochains matchs", "Derniers résultats", "Forme récente", "Confrontations directes", "Forme à domicile", "Forme à l’extérieur", "Tableau des résultats", "Équipe", "Joués", "Points", "Buts", "Saison", "Pronostic public", "Compétition"),
    "tr": ("Ana sayfa", "Yaklaşan maçlar", "Son sonuçlar", "Son form", "İkili karşılaşmalar", "İç saha formu", "Deplasman formu", "Sonuç tablosu", "Takım", "Maç", "Puan", "Gol", "Sezon", "Herkese açık tahmin", "Turnuva"),
    "fa": ("خانه", "مسابقات آینده", "آخرین نتایج", "عملکرد اخیر", "رویارویی‌های مستقیم", "عملکرد خانگی", "عملکرد خارج از خانه", "جدول نتایج", "تیم", "بازی", "امتیاز", "گل", "فصل", "پیش‌بینی عمومی", "رقابت"),
    "id": ("Beranda", "Jadwal mendatang", "Hasil terbaru", "Performa terkini", "Rekor pertemuan", "Performa kandang", "Performa tandang", "Tabel hasil", "Tim", "Bermain", "Poin", "Gol", "Musim", "Prediksi publik", "Kompetisi"),
    "hi": ("मुखपृष्ठ", "आगामी मैच", "नवीनतम परिणाम", "हालिया प्रदर्शन", "आमने-सामने के मैच", "घरेलू प्रदर्शन", "बाहर का प्रदर्शन", "परिणाम तालिका", "टीम", "मैच", "अंक", "गोल", "सीज़न", "सार्वजनिक पूर्वानुमान", "प्रतियोगिता"),
}
LEAGUE_ID = re.compile(r"[a-zA-Z0-9]+(?:[.-][a-zA-Z0-9]+)*")
RTL = {"ar", "ku", "fa"}
DESIGN = seo.TEMPLATE[seo.TEMPLATE.index('<link rel="preconnect"'):seo.TEMPLATE.index("</head>")]
STYLE = """<style>
.intel {padding:16px;overflow-wrap:anywhere}.intel h1,.intel h2 {margin: 12px 0}
.intel a {color:var(--acc);text-decoration:underline}.intel li {margin-block:6px}
.intel table {width:100%;border-collapse:collapse}.intel td,.intel th
{padding:6px;text-align:start;border-block-end:1px solid var(--line)}
.intel nav {margin-block-end:12px}.intel nav a {margin-inline-end:8px}
.intel img {vertical-align:middle;margin-inline-end:8px;object-fit:contain}
</style>"""


def path(language, lid):
    return ("" if language == "en" else f"/lang/{language}") + f"/league/{lid}"


def alternates(lid):
    return [(lang, path(lang, lid)) for lang in seo.LANGUAGES] + [("x-default", path("en", lid))]


def grouped(data):
    leagues = data.get("leagues", {}) if data else {}
    output = defaultdict(list)
    for match in seo.fixtures(data).values():
        lid = match["league"]
        if lid in leagues and LEAGUE_ID.fullmatch(lid) and leagues[lid].get("name"):
            output[lid].append(match)
    return output


@lru_cache(maxsize=64)
def _cache_file(file, revision):
    with file.open(encoding="utf-8") as stream:
        return json.load(stream)["response"]


def cache_response(endpoint, **params):
    """Read only the existing provider cache. No cache miss initiates a request."""
    key = sha1(f"{endpoint}?{urlencode(sorted(params.items()))}".encode()).hexdigest()[:20]
    file = Path(sources.CACHE) / f"{key}.json"
    try:
        stat = file.stat()
        if time() - stat.st_mtime > 7 * 86400:
            return []
        rows = _cache_file(file, (stat.st_ino, stat.st_mtime_ns, stat.st_size))
        return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
    except (OSError, ValueError, KeyError, TypeError):
        return []


def season_history(lid, meta):
    """Use normalized full-time scores only."""
    if not lid.isdecimal():
        return None, []
    records = cache_response("leagues", id=lid)
    seasons = [s.get("year") for record in records if record.get("league", {}).get("id") == int(lid)
               and record.get("league", {}).get("name") == meta["name"]
               for s in record.get("seasons", []) if s.get("current")]
    if len(seasons) != 1 or type(seasons[0]) is not int:
        return None, []
    season = seasons[0]
    results = {}
    for record in cache_response("fixtures", league=lid, season=season):
        try:
            if record["fixture"]["status"]["short"] != "FT":
                continue
            if record["league"]["id"] != int(lid) or record["league"]["season"] != season:
                continue
            row = sources._norm_fixture(record, lid, season)
            if row and all(type(row[k]) is int and row[k] >= 0 for k in ("hg", "ag")):
                results[str(row["id"])] = row
        except (KeyError, ValueError, TypeError, AttributeError):
            continue
    return season, list(results.values())


def time_tag(value):
    return f'<time datetime="{escape(value)}"><bdi>{escape(value[:16].replace("T", " "))} UTC</bdi></time>'


def fixture_link(data, language, row):
    return (f'<a href="{seo.path(language, str(row["id"]))}">'
            f'<bdi>{escape(seo.match_names(data, row, language)[2])}</bdi></a>')


def names(data, team):
    return data.get("teams", {}).get(team, [team])[0]


def breadcrumb(origin, items):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": index, "name": name, "item": origin + url}
        for index, (name, url) in enumerate(items, 1)]}


def visible_crumb(items):
    return '<nav>' + ' <span aria-hidden="true">›</span> '.join(
        f'<a href="{url}"><bdi>{escape(name)}</bdi></a>' for name, url in items[:-1]
    ) + f' <span aria-hidden="true">›</span> <bdi>{escape(items[-1][0])}</bdi></nav>'


def result_line(data, language, row, linked=True):
    score = f' · <bdi>{row["hg"]}–{row["ag"]}</bdi>' if row.get("hg") is not None else ""
    label = (fixture_link(data, language, row) if linked else
             f'<bdi>{escape(seo.LANGUAGES[language][2].format(home=row["home"], away=row["away"]))}</bdi>')
    return f'<li>{label} · {time_tag(row["kickoff"])}{score}</li>'


def block(label, rows):
    if not rows:
        return ""
    return f'<section><h2>{escape(label)}</h2><ul>{"".join(rows)}</ul></section>'


def match_panel(origin, data, language, match):
    home, upcoming, results, form, h2h, home_form, away_form, _, _, played, _, goals, _, _, _ = LABELS[language]
    lid = match["league"]
    name = seo.match_names(data, match, language)[2]
    items = [(home, seo.path(language))]
    league = data.get("leagues", {}).get(lid, {})
    matches = grouped(data).get(lid, [])
    if matches:
        items.append((league["name"], path(language, lid)))
    items.append((name, seo.path(language, str(match["id"]))))
    team_ids = (match["hk"], match["ak"])
    _, cached = season_history(lid, league) if matches else (None, [])
    rows_by_id = {str(row["id"]): row for row in cached}
    route_ids = {str(row["id"]) for row in matches}
    rows_by_id.update({str(row["id"]): row for row in matches if row.get("hg") is not None})
    prior = sorted((row for row in rows_by_id.values() if row["kickoff"] < match["kickoff"]),
                   key=lambda row: row["kickoff"], reverse=True)

    def line(row):
        return result_line(data, language, row, str(row["id"]) in route_ids)
    sections = []
    for label, side in ((form, None), (home_form, "hk"), (away_form, "ak")):
        summaries = []
        for team in team_ids:
            recent = [row for row in prior if (row[side] == team if side else team in (row["hk"], row["ak"]))][:5]
            if recent:
                totals = [sum(row["hg"] if row["hk"] == team else row["ag"] for row in recent),
                          sum(row["ag"] if row["hk"] == team else row["hg"] for row in recent)]
                summaries.append(f'<li><bdi>{escape(names(data, team))}</bdi> · {escape(played)} {len(recent)}'
                                 f' · {escape(goals)} <bdi>{totals[0]}–{totals[1]}</bdi><ul>' +
                                 "".join(line(row) for row in recent) + '</ul></li>')
        sections.append(block(label, summaries))
    meetings = [row for row in prior if {row["hk"], row["ak"]} == set(team_ids)][:5]
    sections.append(block(h2h, [line(r) for r in meetings]))
    upcoming_rows = [r for r in matches if r.get("hg") is None and str(r["id"]) != str(match["id"])]
    upcoming_rows.sort(key=lambda row: (not set(team_ids).intersection((row["hk"], row["ak"])), row["kickoff"]))
    sections.append(block(upcoming, [result_line(data, language, r) for r in upcoming_rows[:6]]))
    sections.append(block(results, [line(r) for r in prior[:4]]))
    time = time_tag(match["kickoff"])
    score = f' · <bdi>{match["hg"]}–{match["ag"]}</bdi>' if match.get("hg") is not None else ""
    panel = (f'<article class="grp intel">{visible_crumb(items)}'
             f'<h1><bdi>{escape(name)}</bdi></h1><p>{time}{score}</p>{"".join(sections)}</article>')
    return panel, breadcrumb(origin, items)


def result_table(language, rows):
    _, _, _, _, _, _, _, title, team, played, points, goals, *_ = LABELS[language]
    totals = defaultdict(lambda: [0, 0, 0, 0])
    names_by_id = {}
    for row in rows:
        names_by_id.update({row["hk"]: row["home"], row["ak"]: row["away"]})
        for key, scored, conceded in ((row["hk"], row["hg"], row["ag"]), (row["ak"], row["ag"], row["hg"])):
            t = totals[key]
            t[0] += 3 if scored > conceded else int(scored == conceded)
            t[1] += 1
            t[2] += scored
            t[3] += conceded
    order = sorted(totals, key=lambda k: (-totals[k][0], totals[k][3] - totals[k][2], -totals[k][2], names_by_id[k]))
    head = "".join(f'<th scope="col">{escape(label)}</th>' for label in (team, played, points, goals))
    body = "".join(f'<tr><th scope="row"><bdi>{escape(names_by_id[k])}</bdi></th><td>{n}</td>'
                   f'<td>{p}</td><td><bdi>{gf}–{ga}</bdi></td></tr>'
                   for k in order for p, n, gf, ga in [totals[k]])
    return f'<section><h2>{escape(title)}</h2><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></section>'


def render(origin, data, language, lid, matches):
    meta = data["leagues"][lid]
    home, upcoming, results, _, _, _, _, _, _, played, _, goals, season_label, pick, competition = LABELS[language]
    name = meta["name"]
    season, history = season_history(lid, meta)
    country = meta.get("country")
    items = [(home, seo.path(language)), (name, path(language, lid))]
    pending = sorted((m for m in matches if m.get("hg") is None), key=lambda m: m["kickoff"])
    finished = sorted((m for m in matches if m.get("hg") is not None), key=lambda m: m["kickoff"], reverse=True)
    overview = ' · '.join(str(x) for x in (country, f'{season_label} {season}' if season else None) if x)
    topics = ' · '.join(label for label, rows in ((upcoming, pending), (results, finished)) if rows)
    title = f'{name} – {topics} | YALLA90'
    latest = max(m["kickoff"] for m in matches)[:10]
    desc = f'{name} · {overview + " · " if overview else ""}{topics} · {latest}'
    canonical = origin + path(language, lid)
    tag = seo.language_tag(language)
    direction = "rtl" if language in RTL else "ltr"
    links = "".join(f'<link rel="alternate" hreflang="{seo.language_tag(code)}" href="{escape(origin + url)}">'
                    for code, url in alternates(lid))
    navigation = " · ".join(f'<a lang="{seo.language_tag(k)}" href="{url}">{seo.language_tag(k).upper()}</a>'
                            for k, url in alternates(lid)[:-1])
    event_links = [{"@type": "ListItem", "position": i,
                    "url": origin + seo.path(language, str(m["id"])),
                    "name": seo.match_names(data, m, language)[2]}
                   for i, m in enumerate([*pending, *finished], 1)]
    schema = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "url": canonical, "name": title, "inLanguage": tag,
         "description": desc, "about": {"@type": "Thing", "name": name},
         "mainEntity": {"@type": "ItemList", "itemListElement": event_links}},
        breadcrumb(origin, items)]}
    logo = meta.get("logo") or ""
    img = (f'<img src="{escape(logo)}" alt="" width="40" height="40">'
           if urlsplit(logo).scheme == "https" else "")
    public_picks = [
        f'<li>{fixture_link(data, language, m)} · <bdi>{m["tip"]["p"]:.0%}</bdi> · '
        f'<bdi>{escape(m["tip"]["k"])}</bdi></li>'
        for m in pending if m.get("free") is True and m.get("tip")]
    table = result_table(language, history) if history and meta.get("kind") == "league" else ""
    available = history or finished
    stats = (f'<p>{escape(played)} {len(available)} · {escape(goals)} '
             f'{sum(m["hg"] + m["ag"] for m in available)}</p>') if available else ""
    return f"""<!doctype html>
<html lang="{tag}" dir="{direction}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)}</title><meta name="description" content="{escape(desc)}">
<link rel="canonical" href="{escape(canonical)}">{links}
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<script type="application/ld+json">{seo.script_json(schema)}</script>{DESIGN}{STYLE}</head>
<body><main class="w"><article class="grp intel">{visible_crumb(items)}
<h1>{img}<bdi>{escape(name)}</bdi></h1><p>{escape(overview or competition)}</p>
<nav>{navigation}</nav>{stats}
{block(upcoming, [result_line(data, language, m) for m in pending])}
{block(results, [result_line(data, language, m) for m in finished])}
{block(pick, public_picks)}{table}
</article></main></body></html>"""
