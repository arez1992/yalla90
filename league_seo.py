"""Read-only league and match intelligence from the existing public snapshot and provider cache."""
from collections import defaultdict
from datetime import datetime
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
.intel{color:var(--ink);min-width:0;overflow-wrap:anywhere}
.intel h1,.intel h2,.intel h3,.intel p{margin:0}
.intel h1{font-size:clamp(19px,3vw,27px);line-height:1.22;letter-spacing:-.025em}
.intel h2{font-size:16px;font-weight:800;line-height:1.3}
.intel h3{font-size:14px;font-weight:800}
.intel a{color:inherit;text-underline-offset:3px}
.intel a:hover{color:var(--acc)}
.intel .intel-crumb{display:flex;align-items:center;flex-wrap:wrap;gap:5px;margin-block:0 10px;color:var(--mute);font-size:12px;line-height:1.4}
.intel .intel-crumb a,.intel .intel-crumb>bdi{display:inline-flex;align-items:center;gap:5px;max-width:100%;min-width:0;padding:6px 9px;border-radius:9px;font-weight:650;overflow-wrap:anywhere}
.intel .intel-crumb a{min-height:32px;box-sizing:border-box;background:var(--sf);border:1px solid var(--line);color:var(--acc);text-decoration:none}
.intel .intel-crumb a:hover{background:var(--accbg)}
.intel .intel-crumb a:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.intel .intel-crumb>bdi{background:var(--accbg);color:var(--ink)}
.intel .intel-crumb>span{font-size:14px;color:var(--mute)}
.intel .intel-crumb a:first-child:before{content:"";width:12px;height:12px;flex:none;background:currentColor;clip-path:polygon(50% 0,100% 42%,88% 42%,88% 100%,60% 100%,60% 65%,40% 65%,40% 100%,12% 100%,12% 42%,0 42%)}
.intel .intel-crumb a:nth-of-type(2):before{content:"";width:12px;height:12px;flex:none;background:currentColor;clip-path:polygon(20% 0,80% 0,80% 15%,100% 15%,100% 48%,70% 65%,60% 70%,60% 85%,80% 85%,80% 100%,20% 100%,20% 85%,40% 85%,40% 70%,30% 65%,0 48%,0 15%,20% 15%)}
[dir="rtl"] .intel .intel-crumb>span{transform:scaleX(-1)}
.intel .intel-hero,.intel .intel-card{border:1px solid var(--line);border-radius:var(--r);background:var(--sf);box-shadow:0 3px 12px #10131708;overflow:hidden}
.intel .intel-hero{background:var(--sf);border-block-start:3px solid var(--acc);padding:clamp(12px,3vw,24px)}
.intel .intel-versus{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:9px;align-items:center;margin-block:12px 0;text-align:center}
.intel .intel-team{display:grid;justify-items:center;align-content:center;gap:6px;min-width:0;font-size:clamp(12px,2vw,15px);line-height:1.3;font-weight:750}
.intel img{object-fit:contain;flex:none}
.intel .intel-score{display:grid;gap:4px;justify-items:center;align-items:center;background:var(--sf2);padding:8px 10px;border-radius:12px;font-variant-numeric:tabular-nums}
.intel .intel-score strong{font-size:clamp(22px,4.5vw,38px);line-height:1.12}
.intel .intel-status{font-size:10px;font-weight:800;padding:2px 6px;border-radius:6px;color:var(--ink);background:var(--accbg)}
.intel .intel-time{display:inline-flex;gap:4px 8px;flex-wrap:wrap;justify-content:center;color:var(--mute);font-size:12px;line-height:1.35;font-variant-numeric:tabular-nums}
.intel .intel-time bdi:last-child{font-weight:700}
.intel .intel-match-name{text-align:center;margin-block-end:4px}
.intel .intel-league-hero{display:flex;gap:12px;align-items:center}
.intel .intel-league-hero p{color:var(--mute);font-size:13px;margin-block-start:4px}
.intel .intel-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-block:12px;align-items:start}
.intel .intel-wide{grid-column:1/-1}
.intel .intel-card h2{padding:10px 13px;border-block-end:1px solid var(--line)}
.intel .intel-form{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}
.intel .intel-form-team{min-width:0;padding:10px 12px}
.intel .intel-form-team+.intel-form-team{border-inline-start:1px solid var(--line)}
.intel .intel-form-title{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.intel .intel-chips{display:flex;gap:4px;flex-wrap:wrap;margin-block:7px}
.intel .intel-chip{display:inline-grid;place-items:center;min-width:22px;min-height:22px;padding-inline:3px;border-radius:5px;font-size:11px;font-weight:900;color:#fff}
.intel .intel-win{background:#057451}.intel .intel-draw{background:#586270}.intel .intel-loss{background:#ad303f}
.intel .intel-totals{color:var(--mute);font-size:12px;display:flex;gap:4px 12px;flex-wrap:wrap}
.intel .intel-result{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:2px 9px;padding:7px 12px;min-height:44px;font-size:13px}
.intel .intel-result+.intel-result{border-block-start:1px solid var(--line)}
.intel .intel-result a{font-weight:650}
.intel .intel-result .intel-time{grid-column:1;justify-content:flex-start}
.intel .intel-result-score{grid-row:1;grid-column:2;border-radius:6px;background:var(--sf2);padding:3px 6px;font-weight:800;white-space:nowrap}
.intel .intel-card table{width:100%;table-layout:fixed;border-collapse:collapse;font-size:13px}
.intel .intel-card th,.intel .intel-card td{padding:8px 6px;text-align:start;border-block-end:1px solid var(--line)}
.intel .intel-card th:first-child{width:46%}
.intel .intel-card thead{background:var(--sf2)}
.intel .intel-card tbody tr:nth-child(even){background:var(--sf2)}
.intel .intel-lang{display:flex;flex-wrap:wrap;gap:6px;margin-block-start:12px}
.intel .intel-lang a{padding:5px 8px;background:var(--sf2);border-radius:6px;font-weight:700;font-size:12px}
.intel .intel-statline{display:flex;gap:10px 18px;flex-wrap:wrap;font-size:13px;margin-block-start:11px}
.match-details .layout{display:block;max-width:920px}
.match-details #supB{position:relative;inset:auto;margin:0 16px 16px}
.match-details #list{margin-block:12px}
.match-details #list .mr{scroll-margin-top:12px}
.league-details main{padding-block:16px 32px}
.league-details .intel-hero{background:linear-gradient(135deg,var(--sf),var(--accbg));padding:20px}
.league-details .intel-league-hero img{width:58px;height:58px;background:var(--sf);border-radius:12px;padding:6px;box-sizing:border-box}
.league-details .intel-statline{gap:8px;margin-block-start:16px}
.league-details .intel-statline span{flex:1;background:var(--sf);border:1px solid var(--line);border-radius:10px;padding:10px 12px;color:var(--mute)}
.league-details .intel-statline strong{display:block;color:var(--acc);font-size:22px}
.league-details .intel-card h2{padding:14px 16px;background:var(--sf2);border-inline-start:3px solid var(--acc)}
.league-details .intel-result{padding:12px 14px;gap:7px 12px}
.league-details .league-fixture{display:grid;gap:6px;text-decoration:none;font-weight:700;min-width:0}
.league-details .league-fixture span,.league-details .league-team-cell{display:flex;align-items:center;gap:7px;min-width:0}
.league-details .league-fixture:hover{color:var(--acc)}
.league-details .intel-result-score{grid-row:1 / span 2;background:var(--accbg);color:var(--acc);padding:8px 10px;border-radius:9px;font-size:15px}
.league-details .intel-result .intel-time{padding-inline-start:0}
.league-details .league-team-cell small{min-width:15px;color:var(--mute);font-weight:600}
.league-details .intel-card th:first-child{width:49%}
.league-details .intel-card td:nth-child(3){font-weight:800;color:var(--acc)}
.league-details .intel-card td,.league-details .intel-card th{padding:10px 5px;overflow-wrap:anywhere}
.league-details .intel-card tbody tr:nth-child(even){background:var(--sf)}
@media(max-width:380px){.league-details .league-team-cell{gap:4px}.league-details .league-team-cell img{width:16px;height:16px}.league-details .intel-card table{font-size:11px}}
@media(max-width:620px){.intel .intel-grid{grid-template-columns:minmax(0,1fr)}
.intel .intel-form-team{padding:8px}.intel .intel-result{padding-inline:7px;font-size:12px}
.intel .intel-result .intel-time{font-size:11px}}
</style>"""

FINAL_LABEL = dict(zip(LABELS, ("Final", "انتهت", "تەواو", "Finalizado", "Finalizado", "Terminé",
                               "Bitti", "پایان‌یافته", "Selesai", "समाप्त")))
KICKOFF_LABEL = dict(zip(LABELS, ("Kickoff", "انطلاق المباراة", "دەستپێک", "Inicio", "Início", "Coup d’envoi",
                                 "Başlama", "شروع", "Sepak mula", "किकऑफ़")))
FORM_LABEL = dict(zip(LABELS, (
    ("Win", "Draw", "Loss"), ("فوز", "تعادل", "خسارة"), ("بردنەوە", "یەکسان", "دۆڕان"),
    ("Victoria", "Empate", "Derrota"), ("Vitória", "Empate", "Derrota"), ("Victoire", "Nul", "Défaite"),
    ("Galibiyet", "Beraberlik", "Mağlubiyet"), ("برد", "مساوی", "باخت"),
    ("Menang", "Seri", "Kalah"), ("जीत", "ड्रॉ", "हार")
)))


LOGO = re.compile(r"^https://media\.api-sports\.io/football/(teams|leagues)/(\d{1,9})\.png$")


def small(url):
    """Our cached small WebP copy of an API-Football crest (see /logo/ in server.py)."""
    m = LOGO.match(url or "")
    return f"/logo/{m.group(1)}/{m.group(2)}.webp" if m else url


def image(url, size):
    if not isinstance(url, str) or urlsplit(url).scheme != "https":
        return ""
    lazy = ' loading="lazy"' if size < 40 else ""
    return (f'<img src="{escape(small(url))}" alt="" width="{size}" height="{size}" decoding="async"{lazy} '
            f'referrerpolicy="no-referrer" onerror="this.hidden=true">')


def team_image(data, key, size):
    fields = data.get("teams", {}).get(key, [])
    return image(fields[4], size) if len(fields) > 4 else ""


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


def cache_observed(endpoint, **params):
    """Read only the existing provider cache. No cache miss initiates a request."""
    key = sha1(f"{endpoint}?{urlencode(sorted(params.items()))}".encode()).hexdigest()[:20]
    file = Path(sources.CACHE) / f"{key}.json"
    try:
        stat = file.stat()
        if time() - stat.st_mtime > 7 * 86400:
            return [], None
        rows = _cache_file(file, (stat.st_ino, stat.st_mtime_ns, stat.st_size))
        return ([row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else [],
                int(stat.st_mtime))
    except (OSError, ValueError, KeyError, TypeError):
        return [], None


def cache_response(endpoint, **params):
    return cache_observed(endpoint, **params)[0]


def season_history(lid, meta):
    """Use normalized full-time scores only."""
    if not lid.isdecimal() or not (meta or {}).get("name"):   # a league no longer covered (e.g. removed from config)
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


def time_tag(value, language):
    stamp = datetime.fromisoformat(value)
    date = stamp.strftime("%d %b %Y" if language == "en" else "%d/%m/%Y")
    return f'<time datetime="{escape(value)}" class="intel-time"><bdi>{date}</bdi><bdi>{stamp:%H:%M} UTC</bdi></time>'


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
    # Home is already in the top navigation bar; do not repeat it here.
    items = items[1:]
    if len(items) < 2:
        return ""
    return '<nav class="intel-crumb">' + ' <span aria-hidden="true">›</span> '.join(
        f'<a href="{url}"><bdi>{escape(name)}</bdi></a>' for name, url in items[:-1]
    ) + f' <span aria-hidden="true">›</span> <bdi>{escape(items[-1][0])}</bdi></nav>'


def result_line(data, language, row, linked=True):
    score = (f'<bdi class="intel-result-score">{row["hg"]}–{row["ag"]}</bdi>'
             if row.get("hg") is not None else "")
    label = (fixture_link(data, language, row) if linked else
             f'<bdi>{escape(seo.LANGUAGES[language][2].format(home=row["home"], away=row["away"]))}</bdi>')
    return f'<div class="intel-result">{label}{score}{time_tag(row["kickoff"], language)}</div>'


def league_fixture_link(data, language, row):
    home, away, _ = seo.match_names(data, row, language)
    return (f'<a class="league-fixture" href="{seo.path(language, str(row["id"]))}">'
            f'<span>{team_image(data, row["hk"], 24)}<bdi>{escape(home)}</bdi></span>'
            f'<span>{team_image(data, row["ak"], 24)}<bdi>{escape(away)}</bdi></span></a>')


def league_result_line(data, language, row):
    score = (f'<bdi class="intel-result-score">{row["hg"]}–{row["ag"]}</bdi>'
             if row.get("hg") is not None else "")
    return f'<div class="intel-result">{league_fixture_link(data, language, row)}{score}{time_tag(row["kickoff"], language)}</div>'


def block(label, rows, extra=""):
    if not rows:
        return ""
    return f'<section class="intel-card {extra}"><h2>{escape(label)}</h2>{"".join(rows)}</section>'


def form_chip(language, gf, ga):
    index = 0 if gf > ga else 1 if gf == ga else 2
    label = FORM_LABEL[language][index]
    css = ("win", "draw", "loss")[index]
    return f'<span class="intel-chip intel-{css}" role="img" aria-label="{escape(label)}" title="{escape(label)}">{"WDL"[index]}</span>'



SHARE = {"en": ("Share card", "Image saved — share it in your group"), "ku": ("شەیرکردنی کارت", "وێنەکە دابەزی — لە گروپەکەت شەیری بکە"),
         "ar": ("مشاركة البطاقة", "تم حفظ الصورة — شاركها في مجموعتك"), "es": ("Compartir tarjeta", "Imagen guardada — compártela en tu grupo"),
         "pt": ("Compartilhar cartão", "Imagem salva — compartilhe no seu grupo"), "fr": ("Partager la carte", "Image enregistrée — partagez-la dans votre groupe"),
         "tr": ("Kartı paylaş", "Görsel kaydedildi — grubunda paylaş"), "fa": ("اشتراک کارت", "تصویر ذخیره شد — در گروهت به اشتراک بگذار"),
         "id": ("Bagikan kartu", "Gambar tersimpan — bagikan di grupmu"), "hi": ("कार्ड शेयर करें", "इमेज सेव हुई — अपने ग्रुप में शेयर करें")}


def analysis_link(data, language, match):
    """Link to the daily analysis when this fixture is one of the 5 analysed matches (internal linking)."""
    try:
        import auto_analysis, analysis_release
        if not analysis_release.enabled():
            return ""
        ident = str(match["id"])
        if match.get("hg") is not None or str(match.get("id", "")).startswith("p"):
            if not match.get("tip"):
                return ""
            kind = "review"
        elif ident in auto_analysis.picked_ids(data):
            kind = "match"
        else:
            return ""
        href = analysis_release.path(language) + f"/{kind}/{ident.lstrip('p')}"
        label = auto_analysis.LINK_BACK.get(language, auto_analysis.LINK_BACK["en"])
        return (f'<p style="text-align:center;margin:10px 0 0"><a href="{escape(href, quote=True)}" '
                f'style="font-weight:700;color:var(--acc)">📊 {escape(label)}</a></p>')
    except Exception:
        return ""


def share_button(language, match, base="/share/"):
    label, saved = SHARE.get(language, SHARE["en"])
    mid = escape(str(match["id"]).lstrip("p"), quote=True)
    return (f'<div class="intel-share"><button type="button" class="share-card-btn" data-share-card="{mid}" data-lang="{language}" data-base="{escape(base, quote=True)}" '
            f'data-saved="{escape(saved, quote=True)}"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" '
            f'stroke-width="2.2" aria-hidden="true"><path d="M4 12v7a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-7M16 6l-4-4-4 4M12 2v13"/></svg>'
            f'<span>{escape(label)}</span></button></div>'
            '<style>.intel-share{display:flex;justify-content:center;margin-top:14px}.share-card-btn{display:inline-flex;align-items:center;gap:8px;'
            'background:var(--acc,#00875a);color:#fff;border:0;border-radius:999px;padding:10px 20px;font:inherit;font-weight:700;cursor:pointer;'
            'box-shadow:0 4px 14px rgba(0,135,90,.25)}.share-card-btn[aria-busy=true]{opacity:.6}</style>'
            '<script>(()=>{const b=document.currentScript.previousElementSibling.previousElementSibling.querySelector("[data-share-card]");'
            'if(!b||b.dataset.ready)return;b.dataset.ready=1;b.addEventListener("click",async()=>{'
            'const id=b.dataset.shareCard,url=location.origin+location.pathname,name="yalla90-"+id+".png";b.setAttribute("aria-busy","true");'
            'try{navigator.sendBeacon("/api/m",new Blob([JSON.stringify({k:"share_card"})],{type:"application/json"}))}catch(e){}'
            ''
            'try{const r=await fetch((b.dataset.base||"/share/")+encodeURIComponent(id)+".png?lang="+b.dataset.lang);if(!r.ok)throw 0;'
            'const blob=await r.blob(),file=new File([blob],name,{type:"image/png"}),text=document.title+" "+url;'
            'if(navigator.canShare&&navigator.canShare({files:[file]})){await navigator.share({files:[file],text}).catch(()=>{})}'
            'else{const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=name;a.click();'
            'setTimeout(()=>URL.revokeObjectURL(a.href),4000);b.querySelector("span").textContent=b.dataset.saved}'
            '}catch(e){if(navigator.share)navigator.share({text:document.title,url}).catch(()=>{})}finally{b.removeAttribute("aria-busy")}})})()</script>')


def match_panel(origin, data, language, match, live=None):
    home, _, _, form, h2h, home_form, away_form, _, _, played, _, goals, _, _, _ = LABELS[language]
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
                scores = [(row["hg"], row["ag"]) if row["hk"] == team else
                          (row["ag"], row["hg"]) for row in recent]
                gf, ga = map(sum, zip(*scores))
                chips = "".join(form_chip(language, a, b) for a, b in scores)
                summaries.append(
                    f'<div class="intel-form-team"><div class="intel-form-title">{team_image(data, team, 20)}'
                    f'<h3><bdi>{escape(names(data, team))}</bdi></h3></div><div class="intel-chips">{chips}</div>'
                    f'<p class="intel-totals"><span>{escape(played)} {len(recent)}</span>'
                    f'<span>{escape(goals)} <bdi>{gf}–{ga}</bdi></span></p>'
                    f'{"".join(line(row) for row in recent)}</div>')
        sections.append(block(label, [f'<div class="intel-form">{"".join(summaries)}</div>'] if summaries else [],
                              "intel-wide" if side is None else ""))
    meetings = [row for row in prior if {row["hk"], row["ak"]} == set(team_ids)][:5]
    sections.append(block(h2h, [line(r) for r in meetings]))
    kickoff = time_tag((live or {}).get("ko") or match["kickoff"], language)
    score = (f'<strong><bdi>{match["hg"]}–{match["ag"]}</bdi></strong>'
             if match.get("hg") is not None else "")
    live = live or {}
    if live and not live.get("stale"):
        h, a = live.get("hg"), live.get("ag")
        if all(type(n) is int and n >= 0 for n in (h, a)):
            score = f'<strong><bdi>{h}–{a}</bdi></strong>'
    state = live.get("st") if not live.get("stale") else None
    minute = live.get("el")
    live_minute = f" {minute}′" if type(minute) is int and state in {"1H","2H","ET","LIVE"} else ""
    if state in {"FT","AET","PEN"} or (score and not state):
        status = FINAL_LABEL[language]
    elif state == "HT":
        from match_center import copy
        status = copy(language)[12]
    else:
        status = state if state and state not in {"NS","TBD"} else KICKOFF_LABEL[language]
    if live.get("stale"):
        from match_center import copy
        status = copy(language)[8]
    observed = live.get("observed")
    updated = (f'<time data-mc-fresh datetime="{escape(observed)}"><bdi>{escape(observed[11:16])} UTC</bdi></time>'
               if observed else '<time data-mc-fresh hidden></time>')
    badge = (f'<a class="mc-team-label" href="{path(language, lid)}">{image(league.get("logo"), 20)}'
             f'<bdi>{escape(league["name"])}</bdi></a>' if matches else "")
    import club_pages
    sides = [f'<a class="intel-team" href="{escape(club_pages.team_path(language, key, names(data, key)), quote=True)}" '
             f'style="color:inherit;text-decoration:none">{team_image(data, key, 46)}<bdi>{escape(names(data, key))}</bdi></a>'
             if str(key).isdecimal() else f'<div class="intel-team">{team_image(data, key, 46)}<bdi>{escape(names(data, key))}</bdi></div>'
             for key in team_ids]
    panel = (f'<article class="intel">{visible_crumb(items)}<div class="intel-hero">'
             f'{badge}<h1 class="intel-match-name"><bdi>{escape(name)}</bdi></h1>'
             f'<div class="intel-versus">{sides[0]}<div class="intel-score">'
             f'<span class="intel-status" data-mc-status data-phase="{escape(state or "")}">{escape(status + live_minute)}</span><div data-mc-score>{score}</div>{kickoff}{updated}</div>{sides[1]}</div>'
             f'{share_button(language, match)}{analysis_link(data, language, match)}</div></article>')
    return panel, f'<div class="intel"><div class="intel-grid">{"".join(sections)}</div></div>', breadcrumb(origin, items)


def result_table(language, rows, data=None):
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
    body = "".join(f'<tr><th scope="row"><span class="league-team-cell"><small>{order.index(k)+1}</small>{team_image(data or {}, k, 20)}<a href="{__import__("club_pages").team_path(language, k, names_by_id[k])}" style="color:inherit;text-decoration:none"><bdi>{escape(names_by_id[k])}</bdi></a></span></th><td>{n}</td>'
                   f'<td>{p}</td><td><bdi>{gf}–{ga}</bdi></td></tr>'
                   for k in order for p, n, gf, ga in [totals[k]])
    return f'<section class="intel-card intel-wide"><h2>{escape(title)}</h2><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></section>'


_COUNTRIES = None


def local_country(name, language):
    """The league's country in the page language (API names are English); unchanged when unknown."""
    global _COUNTRIES
    if not name:
        return name
    if _COUNTRIES is None:
        import json
        from pathlib import Path
        try:
            _COUNTRIES = json.loads((Path(__file__).parent / "country-names.json").read_text())
        except Exception:
            _COUNTRIES = {}
    lang = "ku" if language in ("ku", "ckb") else language
    en = {v.lower(): k for k, v in (_COUNTRIES.get("en") or {}).items()}
    en.update({"england": "GB", "scotland": "GB", "usa": "US", "south-korea": "KR", "saudi-arabia": "SA", "world": None})
    code = en.get(str(name).lower().replace("-", " ")) or en.get(str(name).lower())
    if str(name).lower() in ("england", "scotland", "wales", "world"):
        return name
    return (_COUNTRIES.get(lang) or {}).get(code) or name


def render(origin, data, language, lid, matches):
    meta = data["leagues"][lid]
    home, upcoming, results, _, _, _, _, _, _, played, _, goals, season_label, pick, competition = LABELS[language]
    name = meta["name"]
    season, history = season_history(lid, meta)
    country = local_country(meta.get("country"), language)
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
    navigation = "".join(f'<a lang="{seo.language_tag(k)}" href="{url}">{seo.language_tag(k).upper()}</a>'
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
    img = image(meta.get("logo"), 48)
    public_picks = [
        f'<div class="intel-result">{league_fixture_link(data, language, m)}'
        f'<bdi class="intel-result-score">{escape(m["tip"]["k"])} · {m["tip"]["p"]:.0%}</bdi></div>'
        for m in pending if m.get("free") is True and m.get("tip")]
    table = result_table(language, history, data) if history and meta.get("kind") == "league" else ""
    try:
        import home_slides
        table += home_slides.leaders_html(language, lid, home_slides.season(lid))
    except Exception:
        pass
    available = history or finished
    stats = (f'<div class="intel-statline"><span>{escape(played)} <strong>{len(available)}</strong></span>'
             f'<span>{escape(goals)} <strong>{sum(m["hg"] + m["ag"] for m in available)}</strong></span></div>'
             if available else "")
    return f"""<!doctype html>
<html lang="{tag}" dir="{direction}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)}</title><meta name="description" content="{escape(desc)}">
<link rel="canonical" href="{escape(canonical)}">{links}
<link rel="icon" href="/favicon.ico" sizes="any"><link rel="icon" href="/pwa/favicon-48.png" sizes="48x48" type="image/png"><link rel="icon" href="/pwa/favicon-192.png" sizes="192x192" type="image/png">
<script type="application/ld+json">{seo.script_json(schema)}</script>{DESIGN}{STYLE}</head>
<body class="league-details"><main class="w"><article class="intel">{visible_crumb(items)}
<header class="intel-hero"><div class="intel-league-hero">{img}<div><h1><bdi>{escape(name)}</bdi></h1>
<p>{escape(overview or competition)}</p></div></div>{stats}</header>
<div class="intel-grid">
{block(upcoming, [league_result_line(data, language, m) for m in pending])}
{block(results, [league_result_line(data, language, m) for m in finished])}
{block(pick, public_picks, "intel-wide")}{table}
</div></article></main>
<script>document.querySelector('.intel-crumb a').addEventListener('click',()=>{{
  try{{localStorage.setItem('kp_lang',document.documentElement.lang)}}catch(e){{}}
}});</script></body></html>"""
