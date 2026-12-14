"""Fixture-scoped rendering from shared provider caches and the public snapshot."""
from collections import Counter

import archive_policy
from html import escape
import math
import re

import league_seo as league
import seo

TABS = ("prematch", "summary", "predictions", "power", "success-rate", "lineups", "h2h", "table")
COPY = {
    "en": "Prematch|Summary|Predictions|Power|Success Rate|Line-Ups|H2H|Table|Data unavailable|Premium members only|Stadium|Referee|Half-time|All|Home|Away",
    "ar": "قبل المباراة|الملخص|التوقعات|القوة|نسب الأداء|التشكيلات|المواجهات|الترتيب|البيانات غير متاحة|لأعضاء بريميوم فقط|الملعب|الحكم|الشوط الأول|الكل|داخل الأرض|خارج الأرض",
    "ku": "پێش یاری|پوختە|پێشبینییەکان|هێز|ڕێژەی سەرکەوتن|پێکهاتەکان|ڕووبەڕوو|خشتە|داتا بەردەست نییە|تەنها ئەندامانی پرێمیەم|یاریگا|ناوبژیوان|نیوەی یەکەم|هەموو|ماڵەوە|دەرەوە",
    "es": "Previa|Resumen|Pronósticos|Potencia|Rendimiento|Alineaciones|Cara a cara|Clasificación|Datos no disponibles|Solo para miembros Premium|Estadio|Árbitro|Descanso|Todos|Local|Visitante",
    "pt": "Pré-jogo|Resumo|Previsões|Força|Desempenho|Escalações|Confrontos|Classificação|Dados indisponíveis|Só para membros Premium|Estádio|Árbitro|Intervalo|Todos|Casa|Fora",
    "fr": "Avant-match|Résumé|Pronostics|Puissance|Performances|Compositions|Confrontations|Classement|Données indisponibles|Réservé aux membres Premium|Stade|Arbitre|Mi-temps|Tous|Domicile|Extérieur",
    "tr": "Maç önü|Özet|Tahminler|Güç|Başarı oranı|Kadrolar|Karşılaşmalar|Puan durumu|Veri mevcut değil|Yalnızca Premium üyeler|Stadyum|Hakem|Devre arası|Tümü|İç saha|Deplasman",
    "fa": "پیش‌مسابقه|خلاصه|پیش‌بینی‌ها|قدرت|نرخ عملکرد|ترکیب‌ها|رویارویی|جدول|داده در دسترس نیست|ویژه اعضای پریمیوم|ورزشگاه|داور|نیمه اول|همه|خانگی|خارج از خانه",
    "id": "Pralaga|Ringkasan|Prediksi|Kekuatan|Tingkat keberhasilan|Susunan pemain|Rekor pertemuan|Klasemen|Data tidak tersedia|Khusus anggota Premium|Stadion|Wasit|Babak pertama|Semua|Kandang|Tandang",
    "hi": "मैच से पहले|सारांश|पूर्वानुमान|ताकत|प्रदर्शन दर|टीम संयोजन|आमने-सामने|तालिका|डेटा उपलब्ध नहीं|केवल प्रीमियम सदस्यों के लिए|स्टेडियम|रेफ़री|मध्यांतर|सभी|घरेलू|बाहरी",
}
STYLE = """<style>
.mc{min-width:0;margin-block:14px;display:grid;grid-template-columns:minmax(0,1fr);gap:12px}
.mc-nav{display:flex;flex-wrap:nowrap;min-width:0;max-width:100%;box-sizing:border-box;gap:6px;overflow-x:auto;overflow-y:hidden;-webkit-overflow-scrolling:touch;padding:4px;background:var(--sf);border:1px solid var(--line);border-radius:var(--r);scrollbar-width:thin}
.mc-nav a{display:grid;place-items:center;flex:0 0 auto;min-width:max-content;white-space:nowrap;overflow-wrap:normal;word-break:normal;min-block-size:44px;padding-inline:12px;text-decoration:none;font-weight:700;border-radius:9px}
.mc-nav a[aria-current="page"]{color:var(--acc);background:var(--accbg);box-shadow:inset 0 -2px var(--acc)}
.mc-nav a:focus-visible{outline:2px solid var(--acc);outline-offset:-2px}
.mc .intel-card{padding:14px;min-width:0}
.mc .intel-card h2{margin-block-end:12px}
.mc .mc-body{min-width:0}
.mc-pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:10px}
.mc-scroll{overflow:auto}
.mc table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
.mc td,.mc th{padding:7px;border-block-end:1px solid var(--line);text-align:start}
.mc tr[data-playing]{background:var(--accbg)}
.mc-pitch{display:grid;gap:10px;background:repeating-linear-gradient(0deg,var(--accbg) 0%,var(--accbg) 16%,var(--sf) 16%,var(--sf) 32%);border:1px solid var(--acc);border-radius:12px;padding:12px;position:relative;isolation:isolate}
.mc-pitch:before{content:"";position:absolute;inset:8px;border:1px solid var(--acc);opacity:.35;border-radius:5px;z-index:-1}
.mc-player{background:var(--sf);padding:3px 4px;border-radius:6px}
.mc-side{padding:12px;background:var(--sf2);border:1px solid var(--line);border-radius:12px}
.mc-side h3{display:flex;align-items:center;gap:8px}
.mc td[data-rate]{font-weight:800;color:var(--acc)}
[data-mc-fresh]{font-size:11px;color:var(--mute)}
.mc-gridline{display:flex;justify-content:space-evenly;gap:4px;align-items:start}
.mc-player{min-width:0;text-align:center;font-size:12px;overflow-wrap:anywhere}
.mc-compare{display:grid;gap:4px;margin-block:10px}
.mc-compare meter{width:100%;accent-color:var(--acc)}
.mc-nums{display:flex;justify-content:space-between;gap:6px}
.mc-timeline{list-style:none;padding:0;margin:0;display:grid;gap:8px}
.mc-timeline li.mc-event{display:grid;grid-template-columns:42px 30px minmax(0,1fr);align-items:center;gap:8px;padding:10px 6px;background:transparent;border-radius:0;border-block-end:1px solid var(--line)}
.mc-timeline li.mc-away{grid-template-columns:minmax(0,1fr) 30px 42px}
.mc-away time{grid-column:3;grid-row:1}.mc-away .mc-event-icon{grid-column:2;grid-row:1}.mc-away .mc-event-body{grid-column:1;grid-row:1;text-align:end}
.mc-event time{font-weight:800;font-size:13px;color:var(--mute);text-align:center}
.mc-event-icon{display:grid;place-items:center;width:30px;height:30px;border-radius:50%;background:var(--sf2);font-weight:800;font-size:16px}
.mc-event-body{min-width:0;display:grid;gap:3px;overflow-wrap:anywhere}.mc-event-body strong{font-size:14px}.mc-event-body small{font-size:12px;color:var(--mute)}
.mc-event-icon.mc-goal,.mc-event-icon.mc-sub,.mc-in{color:var(--acc)}.mc-event-icon.mc-red,.mc-event-icon.mc-miss,.mc-out{color:#b83242}.mc-event-icon.mc-yellow{color:#c58b00}

.mc-period{text-align:center;background:var(--sf2);border-radius:8px;padding:8px;font-weight:700;font-size:13px;color:var(--mute)}
.mc-event-score{color:var(--acc);font-size:14px;font-variant-numeric:tabular-nums}
.mc-team-label{display:inline-flex;align-items:center;gap:6px}
.mc-compare-head{display:flex;justify-content:space-between;gap:10px;margin:16px 0 8px;font-weight:800;font-size:13px}
.mc-compare-head span{display:inline-flex;align-items:center;gap:6px;min-width:0}
.mc-face{position:relative;display:inline-grid;place-items:center;flex:none;border-radius:50%;overflow:hidden;background:var(--sf2,#eef1f4);border:2px solid var(--line,#e6e9ed)}
.mc-face:before{content:attr(data-i);font-size:11px;font-weight:800;color:var(--mute,#647)}.mc-face img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;background:var(--sf2,#eef1f4)}
.mc-absent-list{list-style:none;margin:8px 0 0;padding:0;display:grid;gap:8px}
.mc-absent{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.mc-absent>a,.mc-absent>.y9-pl{display:inline-flex;align-items:center;gap:10px;font-weight:700}
.mc-absent>small{color:var(--mute,#647);background:var(--sf,#fff);border:1px solid var(--line,#e6e9ed);border-radius:999px;padding:2px 9px;font-size:12px}
@media(max-width:460px){.match-details .top .lang{overflow:hidden;border-radius:999px}.match-details .top .lang select{max-width:min(130px,31vw);text-overflow:ellipsis}}
</style>"""


FULL_TIME = {"en": "Full-time", "ar": "نهاية المباراة", "ku": "کۆتایی یاری", "es": "Final", "pt": "Final", "fr": "Fin du match",
             "tr": "Maç sonu", "fa": "پایان بازی", "id": "Akhir laga", "hi": "फ़ुल टाइम"}
NO_LINEUPS = {"en": "The official line-ups for this match are not available from our data provider.",
              "ar": "التشكيلات الرسمية لهذه المباراة غير متوفرة لدى مزود البيانات.",
              "ku": "لاینئەپی فەرمیی ئەم یارییە لە دابینکەری داتاکانمان بەردەست نییە.",
              "es": "Las alineaciones oficiales de este partido no están disponibles en nuestro proveedor de datos.",
              "pt": "As escalações oficiais desta partida não estão disponíveis no nosso provedor de dados.",
              "fr": "Les compositions officielles de ce match ne sont pas disponibles chez notre fournisseur de données.",
              "tr": "Bu maçın resmi kadroları veri sağlayıcımızda mevcut değil.",
              "fa": "ترکیب رسمی این بازی در منبع داده ما موجود نیست.",
              "id": "Susunan pemain resmi laga ini tidak tersedia dari penyedia data kami.",
              "hi": "इस मैच की आधिकारिक लाइन-अप हमारे डेटा प्रदाता के पास उपलब्ध नहीं है।"}


def face(player, size):
    """Round player photo (API-Football image service) or initials."""
    pid = player.get("id")
    url = player.get("photo") or (f"https://media.api-sports.io/football/players/{pid}.png" if isinstance(pid, int) else "")
    initials = "".join(w[:1] for w in str(player.get("name") or "?").replace(".", " ").split()[:2]).upper()
    if isinstance(url, str) and url.startswith("https://media.api-sports.io/"):
        return (f'<span class="mc-face" style="width:{size}px;height:{size}px" data-i="{escape(initials, quote=True)}">'
                f'<img src="{escape(url, quote=True)}" alt="" width="{size}" height="{size}" loading="lazy" decoding="async" '
                f'referrerpolicy="no-referrer" onerror="this.remove()"></span>')
    return f'<span class="mc-face" style="width:{size}px;height:{size}px" data-i="{escape(initials, quote=True)}"></span>'


ABSENT = {"en": "Injuries and suspensions", "ar": "الإصابات والإيقافات", "ku": "برینداری و سزادراوەکان", "es": "Lesiones y sanciones",
          "pt": "Lesões e suspensões", "fr": "Blessures et suspensions", "tr": "Sakatlık ve cezalar", "fa": "مصدومیت و محرومیت",
          "id": "Cedera dan skorsing", "hi": "चोट और निलंबन"}
POWER = {"en": "Power rating", "ar": "تصنيف القوة", "ku": "پلەی هێز", "es": "Índice de fuerza", "pt": "Índice de força",
         "fr": "Indice de force", "tr": "Güç puanı", "fa": "شاخص قدرت", "id": "Peringkat kekuatan", "hi": "पावर रेटिंग"}


def copy(language):
    return COPY[language].split("|")


def text(value):
    return escape(str(value)) if value is not None else ""


def score(value):
    if not isinstance(value, dict):
        return ""
    pair = value.get("home"), value.get("away")
    return f"{pair[0]}–{pair[1]}" if all(type(n) is int and n >= 0 for n in pair) else ""


def source(endpoint, **params):
    from match_data import read
    cached = read(endpoint, params)
    return cached if cached is not None else league.cache_response(endpoint, **params)


def context(data, match):
    lid = match["league"]
    meta = data.get("leagues", {}).get(lid, {})
    published = league.grouped(data).get(lid, [])
    season, cached = league.season_history(lid, meta) if published else (None, [])
    from match_state import observed_fixture
    current, observed = observed_fixture(match)
    verified_season = (current.get("league") or {}).get("season")
    rows = {str(m["id"]): m for m in cached}
    if type(verified_season) is int:
        for item in source("fixtures", league=lid, season=verified_season):
            try:
                if (str(item["league"]["id"]) != lid or item["league"]["season"] != verified_season
                        or item["fixture"]["status"]["short"] not in {"FT","AET","PEN"}):
                    continue
                row = league.sources._norm_fixture(item, lid, verified_season)
                if row and all(type(row[key]) is int and row[key] >= 0 for key in ("hg","ag")):
                    rows[str(row["id"])] = row
            except (KeyError, TypeError, ValueError):
                continue
    rows.update({str(m["id"]): m for m in published
                 if type(m.get("hg")) is int and type(m.get("ag")) is int})
    cutoff = archive_policy.instant(match["kickoff"])
    prior = sorted((m for m in rows.values()
                    if cutoff and (k := archive_policy.instant(m["kickoff"])) and k < cutoff),
                   key=lambda row: row["kickoff"], reverse=True)
    return meta, prior, current, observed


def fixture_detail(record, observed, endpoint, params):
    from match_data import read_observed
    cached, received = read_observed(endpoint, params)
    if received is None:
        cached, received = league.cache_observed(endpoint, **params)
    # The fixture record (fixtures?id=) carries events/statistics/lineups inline; keep the fullest copy.
    options = [cached if isinstance(cached, list) else []]
    inline = record.get(endpoint.split("/")[-1])
    if isinstance(inline, list) and inline and observed and (received is None or observed.timestamp() >= received):
        return inline
    if isinstance(inline, list):
        options.append(inline)
    from match_data import read
    direct = read("fixtures", {"id": str(params.get("fixture"))}) or []
    for item in direct if isinstance(direct, list) else []:
        if isinstance(item, dict) and str((item.get("fixture") or {}).get("id")) == str(params.get("fixture")):
            extra = item.get(endpoint.split("/")[-1])
            if isinstance(extra, list):
                options.append(extra)
    return max(options, key=len)


def opponents(match, prior):
    home, away = match["hk"], match["ak"]
    previous = {str(row["id"]): row for row in prior
                if {home, away} == {row["hk"], row["ak"]}}
    cutoff = archive_policy.instant(match["kickoff"])
    if str(home).isdecimal() and str(away).isdecimal():
        for item in source("fixtures/headtohead", h2h=f"{home}-{away}", last=5):
            try:
                league_id = str(item["league"]["id"])
                row = league.sources._norm_fixture(item, league_id, item["league"]["season"])
                if (row and row.get("status") in {"FT", "AET", "PEN"}
                        and {row["hk"],row["ak"]} == {home,away}
                        and all(type(row[key]) is int for key in ("hg","ag"))
                        and archive_policy.instant(row["kickoff"]) < cutoff):
                    previous.setdefault(str(row["id"]), row)
            except (KeyError, TypeError, ValueError):
                continue
    # Older meetings in this competition (previous two seasons, cached permanently by the main build).
    seasons = {row.get("season") for row in prior if type(row.get("season")) is int}
    if seasons:
        current = max(seasons)
        for season in (current-1, current-2):
            for item in league.cache_response("fixtures", league=match["league"], season=season) or []:
                try:
                    row = league.sources._norm_fixture(item, match["league"], season)
                    if (row and {row["hk"], row["ak"]} == {home, away}
                            and all(type(row[key]) is int for key in ("hg", "ag"))):
                        previous.setdefault(str(row["id"]), row)
                except (KeyError, TypeError, ValueError):
                    continue
    return sorted(previous.values(), key=lambda row:row["kickoff"], reverse=True)


def scopes(match):
    if str(match["id"]).isdecimal() and match["league"].isdecimal():
        return {"fixture": match["id"]}
    return None


def labels(language):
    from i18n_match import WORDS
    return dict(zip(("wins", "draws", "losses", "btts", "o15", "o25", "u25", "clean",
                     "scored", "conceded", "subs", "coach", "lineups_pending",
                     "played", "points", "goal_diff"), WORDS[language].split("|")))


def metrics(rows, team, limit=10):
    sample = [row for row in rows if team in (row["hk"], row["ak"])][:limit]
    totals = Counter()
    for row in sample:
        gf, ga = (row["hg"], row["ag"]) if row["hk"] == team else (row["ag"], row["hg"])
        totals.update({"wins": gf > ga, "draws": gf == ga, "losses": gf < ga, "btts": min(gf, ga) > 0,
                       "o15": gf+ga > 1, "o25": gf+ga > 2, "u25": gf+ga < 3,
                       "clean": ga == 0, "scored": gf > 0, "conceded": ga > 0})
    return len(sample), totals


def success(data, match, prior, language):
    names = labels(language)
    sections = []
    for team in (match["hk"], match["ak"]):
        count, values = metrics(prior, team)
        if count:
            rows = "".join(f"<tr><th scope='row'>{text(names[key])}</th><td>{value}/{count}</td>"
                           f"<td data-rate>{value/count:.0%}</td></tr>" for key, value in values.items())
            title = f"{text(league.names(data, team))} · {text(names['played'])}: {count}/10"
            sections.append(f"<section class=mc-side><h3>{title}</h3><table>{rows}</table></section>")
    return f'<div class="mc-pair">{"".join(sections)}</div>' if sections else ""


def comparison(rows, match, data=None):
    index = {str(r.get("team", {}).get("id")): r.get("statistics", []) for r in rows}
    names = {str(r.get("team", {}).get("id")): (r.get("team") or {}).get("name") for r in rows}
    sides = []
    for team in (match["hk"], match["ak"]):
        sides.append({r["type"]: r["value"] for r in index.get(str(team), [])
                      if isinstance(r.get("type"), str) and r.get("value") is not None})
    a, b = sides
    out = []
    def numeric(value):
        try:
            return float(str(value).rstrip("%"))
        except (TypeError, ValueError):
            return math.nan
    for key in dict.fromkeys((*a, *b)):
        left, right = a.get(key), b.get(key)
        x, y = numeric(left), numeric(right)
        bar = (f'<meter value="{x}" max="{x+y}" aria-label="{text(key)}"></meter>'
               if math.isfinite(x) and math.isfinite(y) and min(x, y) >= 0 and x+y > 0 else "")
        out.append(f'<div class="mc-compare"><div class="mc-nums"><bdi>{text(left) or "—"}</bdi>'
                   f'<bdi>{text(key)}</bdi><bdi>{text(right) or "—"}</bdi></div>{bar}</div>')
    if not out:
        return ""
    head = "".join(f'<span>{league.team_image(data or {}, str(t), 20)}<bdi>{text(names.get(str(t)) or league.names(data or {}, str(t)))}</bdi></span>'
                   for t in (match["hk"], match["ak"]))
    return f'<div class="mc-compare-head">{head}</div>' + "".join(out)


def timeline(rows, match, half="", half_label="Half-time", final="", language="en"):
    import club_pages
    pl = lambda who, name: club_pages.player_link(language, (who or {}).get("id"), name) if name else name
    ids = {str(match["hk"]): "home", str(match["ak"]): "away"}
    out = []
    goals = {"home": 0, "away": 0}
    valid_goals = {"Normal Goal", "Own Goal", "Penalty"}
    for row in rows:
        clock = row.get("time") or {}
        minute, extra = clock.get("elapsed"), clock.get("extra")
        side = ids.get(str((row.get("team") or {}).get("id")))
        if type(minute) is not int or not side:
            continue
        suffix = f"+{extra}" if type(extra) is int and extra > 0 else ""
        kind, detail = row.get("type") or "", row.get("detail") or ""
        player = text((row.get("player") or {}).get("name"))
        assist = text((row.get("assist") or {}).get("name"))
        player, assist = pl(row.get("player"), player), pl(row.get("assist"), assist)
        icon, style = "•", "other"
        if kind == "Goal":
            icon, style = ("×", "miss") if detail == "Missed Penalty" else ("⚽", "goal")
        elif kind == "Card":
            icon, style = "■", "red" if "Red" in detail else "yellow"
        elif kind == "subst":
            icon, style = "⇄", "sub"
        elif kind == "Var":
            icon, style = "VAR", "other"
        if style == "sub":
            body = (f'<strong class="mc-out">↓ <bdi>{player}</bdi></strong>' if player else "")
            body += (f'<strong class="mc-in">↑ <bdi>{assist}</bdi></strong>' if assist else "")
        else:
            body = f'<strong><bdi>{player}</bdi></strong>' if player else ""
            if assist:
                body += f'<small><bdi>{assist}</bdi></small>'
        body += f'<small><bdi>{text(detail or kind)}</bdi></small>'
        if kind == "Goal" and detail in valid_goals:
            goals[side] += 1
        out.append((minute, extra if type(extra) is int else 0, side, kind, detail, f'<li class="mc-event mc-{side}"><time><bdi>{minute}{suffix}′</bdi></time>'
                   f'<span class="mc-event-icon mc-{style}" aria-hidden="true">{icon}</span>'
                   f'<div class="mc-event-body">{body}</div></li>'))
    if not out:
        return ""
    out.sort(key=lambda item: item[:2])
    # Only display reconstructed scores when ordinary regulation goals reconcile with both verified totals.
    first = {side: sum(1 for m, e, s, k, d, h in out if m <= 45 and s == side and k == "Goal" and d in valid_goals) for side in goals}
    reliable = bool(half and final and half == f"{first['home']}–{first['away']}" and final == f"{goals['home']}–{goals['away']}" and all(m <= 90 and d != "Own Goal" and k != "Var" for m,e,s,k,d,h in out))
    running = {"home": 0, "away": 0}
    rendered = []
    inserted = False
    for minute, extra, side, kind, detail, html in out:
        if minute > 45 and half and not inserted:
            rendered.append(f'<li class="mc-period">{text(half_label)} · <bdi>{text(half)}</bdi></li>')
            inserted = True
        if reliable and kind == "Goal" and detail in valid_goals:
            running[side] += 1
            html = html.replace("</div></li>", f'<b class="mc-event-score"><bdi>{running["home"]}–{running["away"]}</bdi></b></div></li>')
        rendered.append(html)
    if half and not inserted:
        rendered.append(f'<li class="mc-period">{text(half_label)} · <bdi>{text(half)}</bdi></li>')
    return f'<ol class="mc-timeline">{"".join(rendered)}</ol>'



def lineups(rows, match, language, player_rows=(), events=()):
    words = labels(language)
    clubs = {str(match[k]) for k in ("hk", "ak")}
    enriched = {}
    for team in player_rows:
        tid = str(team.get("team", {}).get("id"))
        for item in team.get("players", []):
            stats = item.get("statistics") or []
            player = item.get("player") or {}
            if player.get("id") is not None and len(stats) == 1:
                enriched[tid, player["id"]] = (player, stats[0])
    substitutions = {((event.get("team") or {}).get("id"), ((event.get("player") or {}).get("id")))
                     for event in events if event.get("type") == "subst"}

    def person(player, team):
        ident = player.get("id")
        meta, stats = enriched.get((str(team), ident), ({}, {}))
        shirt = player.get("number")
        goals, cards, games = (stats.get(k) or {} for k in ("goals", "cards", "games"))
        badges = [f"⚽ {goals['total']}"] if goals.get("total") else []
        for key, icon in (("assists", "↗"),):
            if goals.get(key):
                badges.append(f"{icon} {goals[key]}")
        for key, icon in (("yellow", "🟨"), ("red", "🟥")):
            if cards.get(key):
                badges.append(f"{icon} {cards[key]}")
        if (team, ident) in substitutions:
            badges.append("⇄")
        if games.get("rating") is not None:
            badges.append(str(games["rating"]))
        import club_pages
        return club_pages.player_link(language, ident, face({"id": ident, "photo": meta.get("photo"), "name": player.get("name")}, 26) + f'<bdi>{text(shirt)} {text(player.get("name"))}</bdi>'
                + (f'<small><bdi>{text(" · ".join(badges))}</bdi></small>' if badges else ""))

    output = []
    for row in rows:
        team = row.get("team") or {}
        starts = [item["player"] for item in row.get("startXI", []) if isinstance(item.get("player"), dict)]
        if str(team.get("id")) not in clubs or not starts:
            continue
        grids = [re.fullmatch(r"([1-9]):([1-9])", str(p.get("grid"))) for p in starts]
        if len(starts) == 11 and row.get("formation") and all(grids) and len({m[0] for m in grids}) == 11:
            groups = {}
            for p, pos in sorted(zip(starts, grids), key=lambda pair: pair[1][0]):
                groups.setdefault(pos[1], []).append(f'<div class="mc-player">{person(p, team.get("id"))}</div>')
            eleven = '<div class="mc-pitch" dir="ltr">' + "".join(
                f'<div class="mc-gridline">{"".join(players)}</div>' for players in groups.values()) + "</div>"
        else:
            eleven = "<ul>" + "".join(f'<li>{person(p, team.get("id"))}</li>' for p in starts) + "</ul>"
        bench = [person(x["player"], team.get("id")) for x in row.get("substitutes", []) if isinstance(x.get("player"), dict)]
        reserve = (f'<details><summary>{text(words["subs"])}</summary><ul>' +
                   "".join(f"<li>{name}</li>" for name in bench) + "</ul></details>") if bench else ""
        coach = (row.get("coach") or {}).get("name")
        import club_pages
        output.append(f'<section><h3>{club_pages.team_link(language, team.get("id"), team.get("name"), "<bdi>" + text(team.get("name")) + "</bdi>")} <bdi>{text(row.get("formation"))}</bdi></h3>'
                      + (f'<p>{text(words["coach"])} · <bdi>{text(coach)}</bdi></p>' if coach else "")
                      + eleven + reserve + "</section>")
    return f'<div class="mc-pair">{"".join(output)}</div>' if output else ""


def standings(rows, match, language, season):
    words = labels(language)
    tabs = copy(language)
    scoped = [r["league"] for r in rows if str(r.get("league", {}).get("id")) == match["league"]
              and r["league"].get("season") == season]
    if len(scoped) != 1:
        return ""
    output = []
    for group in scoped[0].get("standings", []):
        if not group:
            continue
        for index, side in enumerate(("all", "home", "away")):
            if not all(isinstance(r.get(side), dict) and any(v is not None for v in r[side].values()) for r in group):
                continue
            header = ("#", league.LABELS[language][8], words["played"], words["wins"], words["draws"],
                      words["losses"], "GF", "GA", words["goal_diff"], words["points"])
            body = []
            for item in group:
                team, totals = item.get("team") or {}, item[side]
                goals = totals.get("goals") or {}
                cols = (item.get("rank") if side == "all" else None,
                        __import__("club_pages").team_link(language, team.get("id"), team.get("name"), f'{league.image(team.get("logo"),21)} <bdi>{text(team.get("name"))}</bdi>'),
                        totals.get("played"), totals.get("win"), totals.get("draw"), totals.get("lose"),
                        goals.get("for"), goals.get("against"), item.get("goalsDiff") if side == "all" else None,
                        item.get("points") if side == "all" else None)
                cells = "".join(f'<td>{val if i == 1 else text(val) or "—"}</td>' for i,val in enumerate(cols))
                attr = " data-playing" if str(team.get("id")) in {str(match["hk"]),str(match["ak"])} else ""
                body.append(f"<tr{attr}>{cells}</tr>")
            output.append(f'<details {"open" if index==0 else ""}><summary><bdi>{text(group[0].get("group"))}</bdi> · '
                          f'{text(tabs[13+index])}</summary><div class="mc-scroll"><table><thead><tr>'
                          + "".join(f"<th scope='col'>{text(label)}</th>" for label in header)
                          + f'</tr></thead><tbody>{"".join(body)}</tbody></table></div></details>')
    return "".join(output)


def render(data, language, match, tab, existing_details):
    words = copy(language)
    root = seo.path(language, str(match["id"]))
    links = "".join(f'<a href="{root}{"?tab="+key if key!="prematch" else ""}"'
                    f'{" aria-current=page" if key==tab else ""}>{text(label)}</a>'
                    for key,label in zip(TABS,words))
    content = ""
    _, prior, record, observed = context(data, match)
    params = scopes(match)
    if tab == "prematch":
        info = record.get("fixture", {})
        values = ((words[10], (info.get("venue") or {}).get("name")), (words[11], info.get("referee")))
        content = "".join(f'<p>{text(label)} · <bdi>{text(value)}</bdi></p>' for label,value in values if value)
        params = scopes(match)
        if params:
            injuries = source("injuries", **params)
            groups = []
            for team in (match["hk"], match["ak"]):
                import club_pages
                entries = [f'<li class="mc-absent">{club_pages.player_link(language, (r.get("player") or {}).get("id"), face((r.get("player") or {}), 34) + "<bdi>" + text((r.get("player") or {}).get("name")) + "</bdi>")}'
                           f' <small>{text((r.get("player") or {}).get("reason") or (r.get("player") or {}).get("type"))}</small></li>'
                           for r in injuries if str((r.get("team") or {}).get("id")) == str(team)]
                if entries:
                    groups.append(f'<section class="mc-side"><h3>' + club_pages.team_link(language, team, league.names(data, team),
                                  f'{league.team_image(data,team,24)}<bdi>{text(league.names(data,team))}</bdi>') + '</h3><ul class="mc-absent-list">'
                                  + "".join(entries) + "</ul></section>")
            if groups:
                content += f'<h3 style="margin:14px 0 8px">🚑 {text(ABSENT.get(language, ABSENT["en"]))}</h3><div class="mc-pair">{"".join(groups)}</div>'
        totals = []
        for team in (match["hk"],match["ak"]):
            count, rates = metrics(prior,team)
            if count:
                totals.append(f'<section class="mc-side"><h3>{league.team_image(data,team,24)}'
                              f'<bdi>{text(league.names(data,team))}</bdi></h3>'
                              f'<p>{text(labels(language)["played"])} {count} · '
                              f'<bdi>{rates["wins"]}–{rates["draws"]}–{rates["losses"]}</bdi></p></section>')
        if totals:
            content += f'<div class="mc-pair">{"".join(totals)}</div>'
        content += existing_details
    elif tab == "summary":
        half = score((record.get("score") or {}).get("halftime"))
        content = f"<p>{text(words[12])} · <bdi>{half}</bdi></p>" if half else ""
        done = ((record.get("fixture") or {}).get("status") or {}).get("short") in ("FT", "AET", "PEN")
        full = score((record.get("score") or {}).get("fulltime"))
        if done and full:
            content += f"<p>{text(FULL_TIME.get(language, FULL_TIME['en']))} · <b><bdi>{full}</bdi></b></p>"
        if params:
            events = fixture_detail(record,observed,"fixtures/events",params)
            final = score((record.get("score") or {}).get("fulltime")) if (record.get("fixture") or {}).get("status", {}).get("short") == "FT" else ""
            if events:
                content = timeline(events, match, half, words[12], final, language) or content
            content += comparison(fixture_detail(record,observed,"fixtures/statistics",params), match, data)
    elif tab == "power":
        endpoint = f"/api/match-center/{match['id']}/power?language={language}"
        content = (f'<div id="mc-power"><p>{text(words[9])}</p></div>'
                   f'<script>(()=>{{let token;try{{token=localStorage.getItem("kp_tok")}}catch{{}}'
                   f'if(token)fetch("{endpoint}",{{headers:{{Authorization:"Bearer "+token}},cache:"no-store"}})'
                   '.then(async r=>{if(r.ok)document.getElementById("mc-power").innerHTML=await r.text()}).catch(()=>{})})()</script>')
    elif tab == "success-rate":
        content = success(data, match, prior, language)
    elif tab == "lineups" and params:
        # The fixture record (fixtures?id=) carries line-ups, players and events inline: use the fullest copy.
        content = lineups(fixture_detail(record, observed, "fixtures/lineups", params), match, language,
                          fixture_detail(record, observed, "fixtures/players", params),
                          fixture_detail(record, observed, "fixtures/events", params))
        if not content:
            finished = ((record.get("fixture") or {}).get("status") or {}).get("short") in ("FT", "AET", "PEN")
            content = (f'<p>{text(NO_LINEUPS.get(language, NO_LINEUPS["en"]))}</p>' if finished
                       else f'<p>{text(labels(language)["lineups_pending"])}</p>')
    elif tab == "h2h":
        home, away = match["hk"], match["ak"]
        published = seo.fixtures(data)
        selections = ((words[6], opponents(match, prior)),
                      (league.names(data, home), [r for r in prior if home in (r["hk"],r["ak"])]),
                      (league.names(data, away), [r for r in prior if away in (r["hk"],r["ak"])]))
        for index,(title,rows) in enumerate(selections):
            lines = "".join(league.result_line(data,language,r, str(r["id"]) in published) for r in rows[:10])
            content += (f'<details {"open" if index==0 else ""}><summary><bdi>{text(title)}</bdi></summary>'
                        f'{lines or text(words[8])}</details>')
    elif tab == "table":
        season = record.get("league", {}).get("season")
        if season is not None:
            content = standings(source("standings", league=match["league"], season=season),match,language,season)
    title = words[TABS.index(tab)]
    if tab == "predictions":
        content = '<div id="list"><!--CRAWL--></div>'
    shadow_list = '' if tab == "predictions" else '<div hidden id="list"><!--CRAWL--></div>'
    return (f'<div class="intel mc"><nav class="mc-nav" aria-label="{text(seo.LANGUAGES[language][3])}">{links}</nav>'
            f'<section class="intel-card mc-body" data-match-tab="{tab}"><h2>{text(title)}</h2>'
            f'{content or "<p>"+text(words[8])+"</p>"}</section>{shadow_list}</div>'
            '<script>(()=>{const tab=document.querySelector(".mc-nav [aria-current]");if(!tab)return;'
            'requestAnimationFrame(()=>{const n=tab.parentElement,a=tab.getBoundingClientRect(),'
            'b=n.getBoundingClientRect();if(a.left<b.left||a.right>b.right)'
            'n.scrollBy({left:(a.left+a.right-b.left-b.right)/2,behavior:"auto"})})})()</script>')


def power(data, match, language):
    """Calculated neutral-site Elo (initial 1500, K=20) from this competition's prior finals."""
    _, prior, _, _ = context(data, match)
    ratings = {}
    counts = Counter()
    for item in reversed(prior):
        home, away = item["hk"], item["ak"]
        h, a = ratings.get(home, 1500), ratings.get(away, 1500)
        expected = 1 / (1 + 10 ** ((a-h)/400))
        gh, ga = item["hg"], item["ag"]
        actual = 1 if gh > ga else .5 if gh == ga else 0
        delta = 20*(actual-expected)
        ratings[home], ratings[away] = h+delta, a-delta
        counts.update((home, away))
    output = []
    measures = []
    for team in (match["hk"], match["ak"]):
        if team not in ratings:
            continue
        count = counts[team]
        recent = [r for r in prior if team in (r["hk"], r["ak"])][:10]
        a = d = 0
        for row in recent:
            gf, ga = (row["hg"], row["ag"]) if row["hk"] == team else (row["ag"], row["hg"])
            a, d = a+gf, d+ga
        measures.append((team, ratings[team], a/len(recent), d/len(recent)))
        lab = labels(language)
        output.append(f'<section class="mc-side"><h3>{league.team_image(data,team,24)}<bdi>{text(league.names(data, team))}</bdi></h3>'
                      f'<p><b style="font-size:22px">{ratings[team]:.0f}</b> <small>{text(POWER.get(language,POWER["en"]))}</small></p>'
                      f'<p><small>{text(lab["played"])} {count}</small></p>'
                      f'<p>{text(lab["scored"])} <b>{a/len(recent):.1f}</b> · {text(lab["conceded"])} <b>{d/len(recent):.1f}</b></p></section>')
    if not output:
        return f'<p>{text(copy(language)[8])}</p>'
    lab = labels(language)
    stats = [{"team":{"id":team},"statistics":[{"type":name,"value":v}
              for name,v in zip((POWER.get(language,POWER["en"]),lab["scored"],lab["conceded"]),
                                (round(elo),round(gf,1),round(ga,1)))]} for team,elo,gf,ga in measures]
    return f'<div class="mc-pair">{"".join(output)}</div>' + comparison(stats,match)
