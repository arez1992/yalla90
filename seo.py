import os
"""Localized public pages built exclusively from the site's public fixture data."""
import datetime as dt
import json
import re
from functools import lru_cache
from html import escape
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring

import legal
from match_client import isolate

LANGUAGES = {
    "en": ("Football Predictions", "Football match predictions, analysis and recent results", "{home} vs {away}", "Match details"),
    "ar": ("توقعات كرة القدم", "توقعات وتحليل مباريات كرة القدم وأحدث النتائج", "{home} ضد {away}", "تفاصيل المباراة"),
    "ku": ("پێشبینی تۆپی پێ", "پێشبینی و شیکردنەوەی یارییەکانی تۆپی پێ و نوێترین ئەنجامەکان", "{home} بەرامبەر {away}", "وردەکارییەکانی یاری"),
    "es": ("Pronósticos de fútbol", "Pronósticos, análisis y resultados recientes de fútbol", "{home} contra {away}", "Detalles del partido"),
    "pt": ("Previsões de futebol", "Previsões, análises e resultados recentes de futebol", "{home} contra {away}", "Detalhes do jogo"),
    "fr": ("Pronostics de football", "Pronostics, analyses et résultats récents de football", "{home} contre {away}", "Détails du match"),
    "tr": ("Futbol tahminleri", "Futbol tahminleri, maç analizleri ve son sonuçlar", "{home} - {away}", "Maç bilgileri"),
    "fa": ("پیش‌بینی فوتبال", "پیش‌بینی، تحلیل و نتایج اخیر مسابقات فوتبال", "{home} مقابل {away}", "جزئیات مسابقه"),
    "id": ("Prediksi sepak bola", "Prediksi, analisis, dan hasil terbaru pertandingan sepak bola", "{home} melawan {away}", "Detail pertandingan"),
    "hi": ("फ़ुटबॉल पूर्वानुमान", "फ़ुटबॉल मैचों के पूर्वानुमान, विश्लेषण और हाल के परिणाम", "{home} बनाम {away}", "मैच का विवरण"),
    "de": ("Fußball-Prognosen", "Fußball-Prognosen, Spielanalysen und aktuelle Ergebnisse", "{home} gegen {away}", "Spieldetails"),
    "it": ("Pronostici di calcio", "Pronostici, analisi delle partite e risultati recenti di calcio", "{home} contro {away}", "Dettagli partita"),
    "nl": ("Voetbalvoorspellingen", "Voetbalvoorspellingen, wedstrijdanalyses en recente uitslagen", "{home} tegen {away}", "Wedstrijddetails"),
    "ja": ("サッカー予想", "サッカーの試合予想、分析、最新結果", "{home} 対 {away}", "試合詳細"),
    "ko": ("축구 예측", "축구 경기 예측, 분석 및 최근 결과", "{home} 대 {away}", "경기 정보"),
    "pl": ("Typy piłkarskie", "Typy piłkarskie, analizy meczów i najnowsze wyniki", "{home} – {away}", "Szczegóły meczu"),
    "sv": ("Fotbollstips", "Fotbollstips, matchanalyser och senaste resultat", "{home} mot {away}", "Matchdetaljer"),
    "vi": ("Dự đoán bóng đá", "Dự đoán, phân tích trận đấu và kết quả bóng đá mới nhất", "{home} vs {away}", "Chi tiết trận đấu"),
    "th": ("ทีเด็ดฟุตบอล", "ทีเด็ดฟุตบอล วิเคราะห์บอล และผลบอลล่าสุด", "{home} พบ {away}", "รายละเอียดการแข่งขัน"),
    "no": ("Fotballtips", "Fotballtips, kampanalyser og siste resultater", "{home} mot {away}", "Kampdetaljer"),
}
# Search-shaped match titles and descriptions: what people type ("X vs Y prediction") and what the page offers.
MATCH_SEO = {
    "en": ("{name} Prediction – {league}, {date}", "{name} Result & Prediction Review – {league}, {date}",
           "{name} prediction for {league} on {date}: win probabilities, correct score, goals, both teams to score, form, head-to-head, injuries and line-ups. Free football predictions by YALLA90."),
    "ar": ("توقع مباراة {name} – {league}، {date}", "نتيجة مباراة {name} ومراجعة التوقع – {league}، {date}",
           "توقع مباراة {name} في {league} بتاريخ {date}: احتمالات الفوز، النتيجة المتوقعة، الأهداف، تسجيل الفريقين، المستوى، المواجهات المباشرة، الإصابات والتشكيلات. توقعات كرة قدم مجانية من YALLA90."),
    "ku": ("پێشبینیی {name} – {league}، {date}", "ئەنجامی {name} و هەڵسەنگاندنی پێشبینی – {league}، {date}",
           "پێشبینیی یاریی {name} لە {league} ـدا لە {date}: ئەگەری بردنەوە، ئەنجامی پێشبینیکراو، گۆڵەکان، گۆڵکردنی هەردوو تیم، ئاستی تیمەکان، ڕووبەڕووبوونەوەکان، پێکان و پێکهاتەکان. پێشبینیی بەخۆڕایی لە YALLA90."),
    "es": ("Pronóstico {name} – {league}, {date}", "Resultado {name} y revisión del pronóstico – {league}, {date}",
           "Pronóstico {name} de {league} el {date}: probabilidades, marcador exacto, goles, ambos marcan, forma, enfrentamientos, lesiones y alineaciones. Pronósticos de fútbol gratis en YALLA90."),
    "pt": ("Palpite {name} – {league}, {date}", "Resultado {name} e revisão do palpite – {league}, {date}",
           "Palpite {name} pela {league} em {date}: probabilidades, placar exato, gols, ambas marcam, forma, confronto direto, lesões e escalações. Previsões de futebol grátis no YALLA90."),
    "fr": ("Pronostic {name} – {league}, {date}", "Résultat {name} et bilan du pronostic – {league}, {date}",
           "Pronostic {name} en {league} le {date} : probabilités, score exact, buts, les deux équipes marquent, forme, confrontations, blessures et compositions. Pronostics foot gratuits sur YALLA90."),
    "tr": ("{name} Tahmini – {league}, {date}", "{name} Sonucu ve Tahmin Değerlendirmesi – {league}, {date}",
           "{league} {date} {name} maç tahmini: kazanma olasılıkları, skor tahmini, goller, karşılıklı gol, form, aralarındaki maçlar, sakatlıklar ve kadrolar. YALLA90'da ücretsiz futbol tahminleri."),
    "fa": ("پیش‌بینی {name} – {league}، {date}", "نتیجه {name} و بررسی پیش‌بینی – {league}، {date}",
           "پیش‌بینی بازی {name} در {league} در تاریخ {date}: احتمال برد، نتیجه دقیق، گل‌ها، گلزنی هر دو تیم، فرم، رویارویی‌ها، مصدومیت‌ها و ترکیب‌ها. پیش‌بینی رایگان فوتبال در YALLA90."),
    "id": ("Prediksi {name} – {league}, {date}", "Hasil {name} dan Ulasan Prediksi – {league}, {date}",
           "Prediksi {name} di {league} pada {date}: peluang menang, skor tepat, gol, kedua tim mencetak gol, performa, head-to-head, cedera, dan susunan pemain. Prediksi sepak bola gratis di YALLA90."),
    "hi": ("{name} भविष्यवाणी – {league}, {date}", "{name} परिणाम और भविष्यवाणी समीक्षा – {league}, {date}",
           "{league} में {date} को {name} की भविष्यवाणी: जीत की संभावना, सटीक स्कोर, गोल, दोनों टीमें गोल करेंगी, फॉर्म, आमने-सामने, चोटें और लाइन-अप। YALLA90 पर मुफ़्त फ़ुटबॉल भविष्यवाणियाँ।"),
}
MATCH_ID = re.compile(r"[0-9]+(?:-[0-9]+){0,2}")
TEMPLATE = Path(__file__).with_name("template.html").read_text(encoding="utf-8")
TEMPLATE = re.sub(r"<!--SEO_HEAD_START-->.*?<!--SEO_HEAD_END-->", "<!--SEO-->", TEMPLATE, flags=re.S)
HOME_SECTIONS = re.compile(r"<!--HOME_ONLY_START-->(.*?)<!--HOME_ONLY_END-->", re.S)
MATCH_TEMPLATE = isolate(HOME_SECTIONS.sub("", TEMPLATE))
TEMPLATE = HOME_SECTIONS.sub(r"\1", TEMPLATE)

SLOTS = re.compile(r"<!--SEO-->|<!--CRAWL-->|<!--LEGAL_LINKS-->|<!--ACC_LINK-->|/\*__LEGAL__\*/null|/\*__I18N__\*/|/\*__DATA__\*/null")
TRANSLATIONS = (Path(__file__).with_name("i18n.js").read_text(encoding="utf-8")
                + (Path(__file__).with_name("langpacks") / "i18n-extra.js").read_text(encoding="utf-8")).replace("</", "<\\/")
XHTML = "http://www.w3.org/1999/xhtml"


def language_tag(language):
    return "ckb" if language == "ku" else language


def path(language, match_id=None):
    prefix = "" if language == "en" else f"/lang/{language}"
    return f"{prefix}/match/{match_id}" if match_id else prefix or "/"


def _acc_link(language):
    import track_record
    from html import escape as _x
    pre = "" if language == "en" else f"/lang/{language}"
    return (f'<a class="more acc" href="{pre}/accuracy" style="display:block;text-align:center;text-decoration:none;margin-top:8px">'
            f'📊 {_x(track_record.strings(language)["link"])} ›</a>')


def alternates(match_id=None, legal_page=None):
    urls = {k: legal.url(k, legal_page) if legal_page else path(k, match_id) for k in LANGUAGES}
    return [*urls.items(), ("x-default", urls["en"])]


@lru_cache(maxsize=4)
def load_snapshot(filename, revision):
    data = filename.read_bytes()
    parsed = json.loads(data)
    if not isinstance(parsed, dict) or not isinstance(parsed.get("matches"), list):
        raise ValueError("Invalid public snapshot")
    # Keep locked upcoming rows on the same public allowlist used by the builder.
    identity = {"id", "league", "kickoff", "hk", "ak"}
    if any(set(row) - identity for row in parsed["matches"] if row.get("free") is not True):
        parsed["matches"] = [row if row.get("free") is True else {
            key: value for key, value in row.items() if key in identity
        } for row in parsed["matches"]]
        data = script_json(parsed).encode()
    # Every club gets its API-Football crest: the image service serves /football/teams/{id}.png for every team id.
    teams = parsed.get("teams") if isinstance(parsed.get("teams"), dict) else {}
    missing = [k for k, row in teams.items() if str(k).isdigit() and isinstance(row, list) and not (len(row) > 4 and row[4])]
    if missing:
        for k in missing:
            row = teams[k]
            row.extend([None] * (5 - len(row)))
            row[4] = f"https://media.api-sports.io/football/teams/{k}.png"
        data = script_json(parsed).encode()
    return parsed, data


def public_snapshot(public_dir, docs):
    for folder in dict.fromkeys((Path(public_dir), Path(docs))):
        filename = folder / "data.json"
        try:
            stat = filename.stat()
            return load_snapshot(filename, (stat.st_ino, stat.st_mtime_ns, stat.st_size))
        except (OSError, ValueError):
            continue
    return None, None


def fixtures(data):
    if not data:
        return {}
    return {
        str(match["id"]): match
        for match in (*data.get("past", []), *data.get("matches", []))
        if MATCH_ID.fullmatch(str(match.get("id", "")))
    }


def script_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def match_names(data, match, language):
    teams = data.get("teams", {})
    home = teams.get(match["hk"], [match["hk"]])[0]
    away = teams.get(match["ak"], [match["ak"]])[0]
    return home, away, LANGUAGES[language][2].format(home=home, away=away)


def metadata(origin, language, data, match_id, match, verification, legal_page=None, policy_copy=None):
    label, description, _, detail = LANGUAGES[language]
    if legal_page:
        document = (policy_copy or legal.COPY)[language]["pages"][legal_page]
        label, description = document["title"], document["paragraphs"][0]
    url = origin + (legal.url(language, legal_page) if legal_page else path(language, match_id))
    tag = language_tag(language)
    title = label
    site = {"@type": "WebSite", "@id": origin + "/#website", "name": "YALLA90", "url": origin + "/",
            "inLanguage": [language_tag(k) for k in LANGUAGES]}
    page = {"@type": "WebPage", "url": url, "inLanguage": tag, "isPartOf": {"@id": site["@id"]}}
    if match:
        home, away, name = match_names(data, match, language)
        league = data.get("leagues", {}).get(match["league"], {}).get("name", match["league"])
        date = match["kickoff"][:10]
        pattern = MATCH_SEO.get(language, MATCH_SEO["en"])
        finished = match.get("hg") is not None
        title = pattern[1 if finished else 0].format(name=name, league=league, date=date)
        description = pattern[2].format(name=name, league=league, date=date)
        page["mainEntity"] = {
            "@type": "SportsEvent", "name": name, "url": url, "startDate": match["kickoff"],
            "sport": "Soccer", "homeTeam": {"@type": "SportsTeam", "name": home},
            "awayTeam": {"@type": "SportsTeam", "name": away},
            "location": event_location(data, match, home),
        }
    title = f"{title} | YALLA90"
    page.update(name=title, description=description)
    elements = [
        f"<title>{escape(title)}</title>",
        f'<meta name="description" content="{escape(description)}">',
        f'<link rel="canonical" href="{escape(url)}">',
    ]
    elements.extend(f'<link rel="alternate" hreflang="{language_tag(code)}" href="{escape(origin + alternate)}">'
                    for code, alternate in alternates(match_id, legal_page))
    og = {"type": "website", "site_name": "YALLA90", "title": title, "description": description,
          "url": url, "image": origin + "/og-image.png?v=2", "image:width": "1200", "image:height": "630",
          "image:alt": "YALLA90"}
    if match:
        # The shareable match card doubles as the link preview in WhatsApp, Telegram and Facebook.
        og.update({"image": f"{origin}/share/{match['id']}.png?lang={language}", "image:width": "1080", "image:height": "1350"})
    elements.extend(f'<meta property="og:{key}" content="{escape(value)}">' for key, value in og.items())
    if verification:
        elements.append(f'<meta name="google-site-verification" content="{escape(verification)}">')
    schema = {"@context": "https://schema.org", "@graph": [site, page]}
    elements.append(f'<script type="application/ld+json">{script_json(schema)}</script>')
    return "\n".join(elements)


def crawl_content(data, language, matches, match_id):
    label = LANGUAGES[language][0]
    if match_id:
        match = matches[match_id]
        _, _, name = match_names(data, match, language)
        kickoff = escape(match["kickoff"])
        league = escape(data.get("leagues", {}).get(match["league"], {}).get("name", match["league"]))
        time = dt.datetime.fromisoformat(match["kickoff"]).strftime("%Y-%m-%d %H:%M UTC")
        score = f'<p>{int(match["hg"])} – {int(match["ag"])}</p>' if match.get("hg") is not None else ""
        return (f'<section class="grp"><h1 class="gh">{escape(name)}</h1><div class="mr">'
                f'<time datetime="{kickoff}">{time}</time><span>{league}</span>{score}</div>'
                f'<a class="gh" href="{path(language)}">{escape(label)}</a></section>')
    links = "".join(f'<li><a href="{path(language, key)}">{escape(match_names(data, match, language)[2])}</a></li>'
                    for key, match in matches.items())
    return f'<section class="grp"><h1 class="gh">{escape(label)}</h1><ul>{links}</ul></section>'


ABOUT = {"ar": "من نحن", "ku": "دەربارەی ئێمە", "es": "Quiénes somos", "pt": "Sobre nós", "fr": "À propos", "tr": "Hakkımızda",
         "fa": "درباره ما", "id": "Tentang kami", "hi": "हमारे बारे में", "de": "Über uns", "it": "Chi siamo",
         "nl": "Over ons", "ja": "私たちについて", "ko": "회사 소개", "pl": "O nas", "sv": "Om oss", "vi": "Giới thiệu", "th": "เกี่ยวกับเรา", "no": "Om oss"}


TELEGRAM_URL = os.environ.get("TELEGRAM_CHANNEL_URL", "https://t.me/YALLA90Global")
TELEGRAM_JOIN = {"en": "Join us on Telegram", "ar": "انضم إلينا على تيليجرام", "ku": "لە تەلەگرام بەشداربە", "es": "Únete en Telegram",
                 "pt": "Junte-se a nós no Telegram", "fr": "Rejoignez-nous sur Telegram", "tr": "Telegram'da bize katıl",
                 "fa": "در تلگرام به ما بپیوندید", "id": "Gabung di Telegram", "hi": "Telegram पर जुड़ें", "de": "Folge uns auf Telegram",
                 "it": "Unisciti su Telegram", "nl": "Volg ons op Telegram", "ja": "Telegramに参加", "ko": "텔레그램 참여하기",
                 "pl": "Dołącz na Telegramie", "sv": "Gå med på Telegram", "vi": "Tham gia Telegram", "th": "เข้าร่วมใน Telegram",
                 "no": "Bli med på Telegram"}
TELEGRAM_SUB = {"en": "Free predictions, live results and weekly awards", "ar": "توقعات مجانية ونتائج مباشرة وجوائز أسبوعية",
                "ku": "پێشبینیی فری، ئەنجامی ڕاستەوخۆ و خەڵاتی هەفتانە"}
TELEGRAM_ICON = ('<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" style="flex:none"><circle cx="12" cy="12" r="12" fill="#fff"/>'
                 '<path d="M5.4 11.8l11.3-4.4c.5-.2 1 .1.8.9l-1.9 9c-.1.6-.5.8-1 .5l-2.9-2.1-1.4 1.3c-.2.2-.3.3-.6.3l.2-3 5.4-4.9'
                 'c.2-.2 0-.3-.3-.1l-6.7 4.2-2.9-.9c-.6-.2-.6-.6.1-.9z" fill="#229ED9"/></svg>')


def telegram_join(language):
    """Footer button to the YALLA90 Telegram channel (inline styles: every page template gets the same look)."""
    label = escape(TELEGRAM_JOIN.get(language, TELEGRAM_JOIN["en"]))
    sub = escape(TELEGRAM_SUB.get(language, TELEGRAM_SUB["en"]))
    return (f'<div class="y90-tg" style="margin:14px 0 4px;display:flex;flex-direction:column;align-items:center;gap:6px">'
            f'<a href="{TELEGRAM_URL}" target="_blank" rel="noopener" data-tg-join '
            f'style="display:inline-flex;align-items:center;gap:8px;padding:9px 18px;border-radius:999px;background:#229ED9;'
            f'color:#fff;font-weight:700;font-size:14px;text-decoration:none;line-height:1.2">{TELEGRAM_ICON}<span>{label}</span></a>'
            f'<small style="opacity:.7;font-size:12px">{sub}</small></div>')


def legal_links(language):
    return " · ".join(
        f'<a href="{legal.url(language, key)}">{escape(document["title"])}</a>'
        for key, document in legal.COPY[language]["pages"].items()
    ) + f' · <a href="/about">{ABOUT.get(language, "About")}</a>' + telegram_join(language)


LEGAL_PAGE_FIELDS = {
    "terms": ("operator_type", "operator_name", "address", "country", "support_email", "registration", "licenses", "jurisdiction"),
    "privacy": ("controller_name", "address", "country", "support_email"),
    "refunds": ("operator_name", "support_email"),
    "disclaimer": ("operator_name", "licenses"),
    "cookies": ("controller_name", "support_email"),
    "contact": ("operator_name", "controller_name", "address", "country", "support_email", "registration"),
}


def render_legal(origin, language, key, published):
    bundle = published["copy"] if published else legal.COPY
    copy = bundle[language]
    document = copy["pages"][key]
    labels = copy["labels"]
    title = escape(document["title"])
    paragraphs = "".join(f"<p>{escape(p)}</p>" for p in document["paragraphs"])
    home = path(language)
    support = (f'<p><a href="{home}#support">{title}</a></p>' if key == "contact" else "")
    if published:
        fields = published["fields"]
        details = []
        for name in (*LEGAL_PAGE_FIELDS[key], "effective_date"):
            if not fields.get(name):
                continue
            value = escape(labels[fields[name]] if name == "operator_type" else fields[name])
            if name == "support_email":
                from urllib.parse import quote
                value = f'<a href="mailto:{quote(fields[name], safe="@")}"><bdi>{value}</bdi></a>'
            details.append(f'<dt>{escape(labels[name])}</dt><dd>{value}</dd>')
        status = f'<small>{escape(copy["version"])} {escape(published["version"])}</small>'
        information = "<dl>" + "".join(details) + "</dl>"
    else:
        status = f'<p><strong>{escape(labels["draft"])}</strong></p>'
        information = ""
    direction = "rtl" if language in {"ar", "ku", "fa"} else "ltr"
    # Use the site's font declarations, theme variables and responsive wrapper.
    design = TEMPLATE[TEMPLATE.index('<link rel="preconnect"'):TEMPLATE.index("</head>")]
    return f"""<!doctype html>
<html lang="{language_tag(language)}" dir="{direction}">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
{metadata(origin, language, None, None, None, "", legal_page=key, policy_copy=bundle)}
<link rel="icon" href="/favicon.ico" sizes="any"><link rel="icon" href="/pwa/favicon-48.png" sizes="48x48" type="image/png"><link rel="icon" href="/pwa/favicon-192.png" sizes="192x192" type="image/png">
{design}
<style>
main.w, footer.w {{max-width:820px; padding-block:18px}}
article {{background:var(--sf); border:1px solid var(--line); border-radius:var(--r); padding:clamp(16px,4vw,32px)}}
h1 {{line-height:1.2; margin-block-start:0}}
a {{color:var(--acc)}}
footer {{color:var(--mute); font-size:14px}}
dt {{font-weight:700}} dd {{margin:0 0 10px;white-space:pre-wrap;overflow-wrap:anywhere}}
</style>
</head>
<body>
<main class="w">
<p><a href="{home}">{escape(copy["back"])}</a></p>
<article><h1>{title}</h1>{status}{information}{paragraphs}{support}</article>
</main>
<footer class="w">{legal_links(language)}</footer>
</body>
</html>"""


def render(origin, language, data, match_id=None, verification="", published=None, tab="prematch", live=None):
    matches = fixtures(data)
    match = matches.get(match_id)
    if match_id and match is None:
        return None
    tag = language_tag(language)
    direction = "rtl" if language in {"ar", "ku", "fa"} else "ltr"
    template = (MATCH_TEMPLATE if match else TEMPLATE).replace('<html lang="en" dir="ltr">', f'<html lang="{tag}" dir="{direction}">', 1)
    policy_copy = (published["copy"] if published else legal.COPY)[language]
    values = {
        "<!--SEO-->": metadata(origin, language, data, match_id, match, verification)
        + '\n<link rel="icon" href="/favicon.ico" sizes="any"><link rel="icon" href="/pwa/favicon-48.png" sizes="48x48" type="image/png"><link rel="icon" href="/pwa/favicon-192.png" sizes="192x192" type="image/png">',
        "<!--CRAWL-->": crawl_content(data, language, matches, match_id),
        "/*__I18N__*/": TRANSLATIONS,
        "/*__DATA__*/null": script_json(data),
        "<!--LEGAL_LINKS-->": legal_links(language),
        "<!--ACC_LINK-->": _acc_link(language),
        "/*__LEGAL__*/null": script_json(policy_client(language, published, policy_copy)),
    }
    if match:
        import league_seo

        import match_center

        tab = tab if tab in match_center.TABS else "prematch"
        panel, detail_sections, crumbs = league_seo.match_panel(origin, data, language, match, live)
        center = match_center.render(data, language, match, tab, detail_sections)
        values["<!--SEO-->"] += league_seo.STYLE + match_center.STYLE + f'<script type="application/ld+json">{script_json({"@context": "https://schema.org", **crumbs})}</script>'
        template = template.replace("<body>", '<body class="match-details">', 1)
        template = template.replace('<div id="list"><!--CRAWL--></div>',
                                    panel + center, 1)
        values["<!--CRAWL-->"] = ""
        upcoming = match.get("hg") is None
        values["/*__DATA__*/null"] = script_json({
            **{key: data[key] for key in ("generated", "source", "plans") if key in data},
            "matches": [match] if upcoming else [],
            "past": [] if upcoming else [match],
            "teams": {key: data["teams"][key] for key in (match["hk"], match["ak"])
                      if key in data.get("teams", {})},
            "leagues": {match["league"]: data.get("leagues", {}).get(match["league"], {})},
        })
    page = SLOTS.sub(lambda hit: values[hit[0]], template)
    import ads
    if ads_disclosed(published) and ads.allowed(language):
        page = page.replace("window.ADS_LIVE=0", "window.ADS_LIVE=1", 1)
    return page


def policy_client(language, published, policy_copy):
    """What the browser needs for sign-up consent and terms renewal (also served at /api/legal/policies)."""
    return {
        "version": published["version"] if published else None,
        **policy_copy["ui"],
        **{k: policy_copy["labels"][k] for k in ("draft", "renew", "renew_notice", "reload")},
        "links": {
            key: [legal.url(language, key), doc["title"]]
            for key, doc in policy_copy["pages"].items()
        },
    }


def ads_disclosed(published):
    """Ads run only once the published privacy policy discloses Google AdSense (Google's consent message handles EEA/UK/CH)."""
    try:
        return "AdSense" in " ".join(published["copy"]["en"]["pages"]["privacy"]["paragraphs"])
    except (TypeError, KeyError):
        return False


@lru_cache(maxsize=4)
def sitemap_sections(origin, raw, day):
    """Second sitemap: Latest, Leaderboard, the analysis hub, the daily analyses and recent reviews (changes daily)."""
    return urlset(origin, extra_groups(json.loads(raw) if raw else None))


def event_location(data, match, home=""):
    """Schema.org Place with a postal address for a fixture: the stadium from API-Football when collected,
    otherwise the home club's ground in the competition's country (Google Events requires location.address)."""
    venue, city = "", ""
    try:
        import match_data
        for item in match_data.read("fixtures", {"id": str(match["id"]).lstrip("p")}) or []:
            v = (item.get("fixture") or {}).get("venue") or {}
            venue, city = v.get("name") or "", v.get("city") or ""
            break
    except Exception:
        pass
    country = ((data or {}).get("leagues", {}).get(match.get("league"), {}) or {}).get("country") or ""
    address = {"@type": "PostalAddress"}
    if city:
        address["addressLocality"] = city
    if country and country.lower() != "world":
        address["addressCountry"] = country
    if len(address) == 1:
        address["name"] = city or country or "Football ground"
    return {"@type": "Place", "name": venue or (f"{home} home ground" if home else "Football ground"), "address": address}


def extra_groups(data):
    """Community and daily-analysis pages: Latest, Leaderboard, the analysis hub and the 5 daily analyses + reviews."""
    if not data:
        return []
    import logging
    import analysis_release, auto_analysis, community
    same = lambda rest: [(lang, ("" if lang == "en" else f"/lang/{lang}") + rest) for lang in LANGUAGES] + [("x-default", rest)]
    out = [same("/latest"), same("/accuracy")]
    if community.release_enabled():
        out.append(same("/leaderboard"))
    if analysis_release.enabled():
        out.append(same("/analysis"))
        try:
            for ident in sorted(auto_analysis.picked_ids(data)):
                out.append(same(f"/analysis/match/{ident}"))
        except Exception:
            logging.getLogger(__name__).exception("sitemap: daily analyses skipped")
        past = sorted((m for m in data.get("past", []) if isinstance(m, dict) and m.get("hg") is not None and m.get("tip")),
                      key=lambda m: m.get("kickoff", ""), reverse=True)[:60]
        for m in past:
            out.append(same(f'/analysis/review/{str(m["id"]).lstrip("p")}'))
    return out


@lru_cache(maxsize=4)
def sitemap(origin, raw, published=False, analysis_groups=()):
    data = json.loads(raw) if raw else None
    groups = [alternates(match_id) for match_id in (None, *fixtures(data))]
    import league_seo

    groups.extend(league_seo.alternates(lid) for lid in league_seo.grouped(data))
    if published:
        groups.extend(alternates(legal_page=key) for key in legal.PAGES)
    groups.extend(analysis_groups)
    return urlset(origin, groups)


def urlset(origin, groups):
    root = Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9", attrib={"xmlns:xhtml": XHTML})
    for links in groups:
        for _, url in links[:-1]:
            entry = SubElement(root, "url")
            SubElement(entry, "loc").text = origin + url
            for code, alternate in links:
                SubElement(entry, "xhtml:link", rel="alternate", hreflang=language_tag(code), href=origin + alternate)
    return tostring(root, encoding="utf-8", xml_declaration=True)
