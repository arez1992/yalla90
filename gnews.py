"""Google News readiness: a News sitemap of the last 48 hours of articles (match reports, round reports and transfer
stories) in every language, and the public editorial-standards page that Publisher Center reviewers read."""
from datetime import datetime, timedelta, timezone
from html import escape

import news
import seo
import transfers

LIMIT = 1000


def _recent(stamp, now):
    try:
        when = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return False
    when = when if when.tzinfo else when.replace(tzinfo=timezone.utc)
    return now - when <= timedelta(hours=48)


def entries(c, now=None):
    now = now or datetime.now(timezone.utc)
    out = []
    for f in news.reports(c, 200):
        if _recent(f.get("published"), now):
            for lang in news.LANGS:
                out.append((news.path(lang, f), lang, news.headline(f, lang), f["published"]))
    for s in transfers.stories(c, 200):
        if _recent(s.get("created"), now):
            for lang in transfers.LANGS:
                out.append((transfers.path(lang, s), lang, transfers.text(s, lang)["headline"], s["created"]))
    try:
        import round_reports
        for r in round_reports.recent(c, 100):
            if _recent(r["published"], now):
                for lang in seo.LANGUAGES:
                    out.append((round_reports.path(lang, r), lang, round_reports.title(r, lang), r["published"]))
    except Exception:
        pass
    return out[:LIMIT]


# Google News rejects these as <news:language> ("Invalid tag value"); their pages stay in the regular sitemaps.
NOT_IN_GOOGLE_NEWS = {"ku"}


def news_language(lang):
    """Google News takes two-letter ISO 639-1 codes: Kurdish is "ku" there (the pages keep hreflang "ckb")."""
    return "ku" if lang == "ku" else seo.language_tag(lang)


def sitemap(origin, c, now=None):
    items = "".join(
        f"<url><loc>{escape(origin + p)}</loc><news:news><news:publication><news:name>YALLA90</news:name>"
        f"<news:language>{news_language(lang)}</news:language></news:publication>"
        f"<news:publication_date>{escape(str(when))}</news:publication_date><news:title>{escape(title)}</news:title></news:news></url>"
        for p, lang, title, when in entries(c, now) if lang not in NOT_IN_GOOGLE_NEWS)
    return ('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">' + items + "</urlset>")


EDITORIAL = """<style>.ed{max-width:760px;margin:0 auto;display:grid;gap:14px}.ed section{background:var(--sf);border:1px solid var(--line);border-radius:20px;padding:18px 20px}
.ed h1{font-size:clamp(24px,5vw,32px);margin:6px 0}.ed h2{font-size:17px;margin:0 0 8px;display:flex;gap:8px;align-items:center}
.ed h2:before{content:"";width:4px;height:16px;border-radius:4px;background:var(--acc)}.ed p,.ed li{color:var(--ink);line-height:1.65;margin:0 0 8px}
.ed .lead{color:var(--mute);font-size:16px}.ed ul{margin:0;padding-inline-start:20px}</style>
<div class="ed"><header><h1>About YALLA90 &amp; editorial standards</h1>
<p class="lead">YALLA90 is a multilingual football site publishing match analysis, live scores, match reports, round reports and transfer news in ten languages.</p></header>
<section><h2>Who writes our content</h2><p>Articles are produced by the YALLA90 editorial desk. Match reports, round reports and statistics are generated from official
match data licensed from API-Football and checked by our automated quality desk before publication. Transfer stories are written by our editors from several
independent outlets; every outlet used is credited by name on the article.</p></section>
<section><h2>Accuracy rules</h2><ul><li>Scores, scorers, minutes and statistics are published only when they match the official match data.</li>
<li>Transfer fees, contract lengths and salaries are shown only when they appear in the cited sources; otherwise they are left out — never estimated.</li>
<li>Pre-match analysis is a statistical view of form and data, not a guarantee of any result.</li>
<li>We do not publish rumours as fact: each transfer story is labelled with its status (official, reported by several outlets, or rumour).</li></ul></section>
<section><h2>Corrections</h2><p>If you find a mistake, write to us through our <a href="{contact}">contact page</a>. Confirmed errors are corrected promptly and the article's
modified date is updated.</p></section>
<section><h2>Independence</h2><p>YALLA90 has no ownership ties to any club, league or betting operator. Advertising never influences what we write.</p></section>
<section><h2>Languages</h2><p>English, Kurdish (Sorani), Arabic, Spanish, Portuguese, French, Turkish, Persian, Indonesian and Hindi.</p></section></div>"""
