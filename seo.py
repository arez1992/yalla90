"""Localized public pages built exclusively from the site's public fixture data."""
import datetime as dt
import json
import re
from functools import lru_cache
from html import escape
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring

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
}
MATCH_ID = re.compile(r"[0-9]+(?:-[0-9]+){0,2}")
TEMPLATE = Path(__file__).with_name("template.html").read_text(encoding="utf-8")
TEMPLATE = re.sub(r"<!--SEO_HEAD_START-->.*?<!--SEO_HEAD_END-->", "<!--SEO-->", TEMPLATE, flags=re.S)
SLOTS = re.compile(r"<!--SEO-->|<!--CRAWL-->|/\*__I18N__\*/|/\*__DATA__\*/null")
TRANSLATIONS = Path(__file__).with_name("i18n.js").read_text(encoding="utf-8").replace("</", "<\\/")
XHTML = "http://www.w3.org/1999/xhtml"


def language_tag(language):
    return "ckb" if language == "ku" else language


def path(language, match_id=None):
    prefix = "" if language == "en" else f"/lang/{language}"
    return f"{prefix}/match/{match_id}" if match_id else prefix or "/"


def alternates(match_id=None):
    return [(k, path(k, match_id)) for k in LANGUAGES] + [("x-default", path("en", match_id))]


@lru_cache(maxsize=4)
def load_snapshot(filename, revision):
    data = filename.read_bytes()
    parsed = json.loads(data)
    if not isinstance(parsed, dict) or not isinstance(parsed.get("matches"), list):
        raise ValueError("Invalid public snapshot")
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


def metadata(origin, language, data, match_id, match, verification):
    label, description, _, detail = LANGUAGES[language]
    url = origin + path(language, match_id)
    tag = language_tag(language)
    title = label
    site = {"@type": "WebSite", "@id": origin + "/#website", "name": "YALLA90", "url": origin + "/",
            "inLanguage": [language_tag(k) for k in LANGUAGES]}
    page = {"@type": "WebPage", "url": url, "inLanguage": tag, "isPartOf": {"@id": site["@id"]}}
    if match:
        home, away, name = match_names(data, match, language)
        league = data.get("leagues", {}).get(match["league"], {}).get("name", match["league"])
        title = f"{name} – {label}"
        description = f"{detail}: {name} · {league} · {match['kickoff'][:10]} UTC."
        page["mainEntity"] = {
            "@type": "SportsEvent", "name": name, "url": url, "startDate": match["kickoff"],
            "sport": "Soccer", "homeTeam": {"@type": "SportsTeam", "name": home},
            "awayTeam": {"@type": "SportsTeam", "name": away},
        }
    title = f"{title} | YALLA90"
    page.update(name=title, description=description)
    elements = [
        f"<title>{escape(title)}</title>",
        f'<meta name="description" content="{escape(description)}">',
        f'<link rel="canonical" href="{escape(url)}">',
    ]
    elements.extend(f'<link rel="alternate" hreflang="{code}" href="{escape(origin + alternate)}">'
                    for code, alternate in alternates(match_id))
    og = {"type": "website", "site_name": "YALLA90", "title": title, "description": description,
          "url": url, "image": origin + "/og-image.png", "image:width": "1200", "image:height": "630",
          "image:alt": "YALLA90"}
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


def render(origin, language, data, match_id=None, verification=""):
    matches = fixtures(data)
    match = matches.get(match_id)
    if match_id and match is None:
        return None
    tag = language_tag(language)
    direction = "rtl" if language in {"ar", "ku", "fa"} else "ltr"
    template = TEMPLATE.replace('<html lang="en" dir="ltr">', f'<html lang="{tag}" dir="{direction}">', 1)
    values = {
        "<!--SEO-->": metadata(origin, language, data, match_id, match, verification)
        + '\n<link rel="icon" href="/favicon.svg" type="image/svg+xml">',
        "<!--CRAWL-->": crawl_content(data, language, matches, match_id),
        "/*__I18N__*/": TRANSLATIONS,
        "/*__DATA__*/null": script_json(data),
    }
    return SLOTS.sub(lambda hit: values[hit[0]], template)


@lru_cache(maxsize=4)
def sitemap(origin, raw):
    data = json.loads(raw) if raw else None
    root = Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9", attrib={"xmlns:xhtml": XHTML})
    for match_id in (None, *fixtures(data)):
        links = alternates(match_id)
        for language in LANGUAGES:
            entry = SubElement(root, "url")
            SubElement(entry, "loc").text = origin + path(language, match_id)
            for code, alternate in links:
                SubElement(entry, "xhtml:link", rel="alternate", hreflang=code, href=origin + alternate)
    return tostring(root, encoding="utf-8", xml_declaration=True)
