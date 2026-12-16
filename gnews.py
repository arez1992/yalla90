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


EDITORIAL = """<style>.ed{max-width:820px;margin:0 auto;display:grid;gap:14px}.ed section{background:var(--sf);border:1px solid var(--line);border-radius:20px;padding:18px 20px}
.ed h1{font-size:clamp(26px,6vw,36px);margin:6px 0;line-height:1.15}.ed h2{font-size:17px;margin:0 0 10px;display:flex;gap:8px;align-items:center}
.ed h2:before{content:"";width:4px;height:16px;border-radius:4px;background:var(--acc)}.ed p,.ed li{color:var(--ink);line-height:1.65;margin:0 0 8px}
.ed .lead{color:#ffffffc8;font-size:16px;margin:0}.ed ul{margin:0;padding-inline-start:20px}
.ed-hero{background:radial-gradient(120% 120% at 0 0,#1f3415,#0c100d 60%)!important;border:0!important;color:#fff;padding:24px 20px!important}
.ed-hero .b{display:inline-block;background:#c6ff3d;color:#0c100d;font-weight:900;font-size:12px;letter-spacing:.08em;border-radius:999px;padding:5px 12px}
.ed-hero h1{color:#fff}.ed-hero h1 b{color:#c6ff3d}
.ed-kpi{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:16px}.ed-kpi div{background:#ffffff12;border:1px solid #ffffff1f;border-radius:14px;padding:10px 4px;text-align:center}
.ed-kpi b{display:block;color:#c6ff3d;font-size:20px;font-weight:900}.ed-kpi span{font-size:11px;color:#ffffffb0;font-weight:700}
.ed-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px}
.ed-grid a{display:grid;gap:4px;padding:14px;border-radius:16px;background:var(--sf2,#f3f6f3);text-decoration:none;color:var(--ink)}
.ed-grid a b{font-size:15px}.ed-grid a span{color:var(--mute);font-size:13px;line-height:1.5}
.ed-langs{display:flex;flex-wrap:wrap;gap:6px}.ed-langs span{padding:6px 11px;border-radius:999px;border:1px solid var(--line);font-size:13px;font-weight:700}</style>
<div class="ed">
<section class="ed-hero"><span class="b">ABOUT YALLA90</span><h1>Football intelligence, <b>built on real data</b></h1>
<p class="lead">YALLA90 is a multilingual football platform: live scores, match analysis and predictions, match reports, transfer news and
football intelligence sections — in 20 languages, on the web and as an installable app.</p>
<div class="ed-kpi"><div><b>20</b><span>Languages</span></div><div><b>24/7</b><span>Live scores</span></div><div><b>0</b><span>Invented numbers</span></div><div><b>Free</b><span>Account</span></div></div></section>
<section><h2>What you can do on YALLA90</h2><div class="ed-grid">
<a href="/"><b>⚽ Live scores &amp; matches</b><span>Fixtures, live minute-by-minute scores, line-ups, events and statistics.</span></a>
<a href="/analysis"><b>📈 Analysis &amp; predictions</b><span>Pre-match analysis with win probabilities from our statistical model, and reviews after the final whistle.</span></a>
<a href="/news"><b>📰 Match reports</b><span>A report for every finished match: scorers, cards, statistics and key moments.</span></a>
<a href="/transfers"><b>🔁 Transfers</b><span>Transfer news with every source credited and a clear status: official, reported or rumour.</span></a>
<a href="/awards"><b>🏆 Football Awards</b><span>Team, Player and Coach of the Week, overall and for each league, chosen from real match ratings.</span></a>
<a href="/power-rankings"><b>⚡ Global Power Rankings</b><span>Club strength rated every week by the YALLA90 Power Index (results, form, attack, defence, opponents).</span></a>
<a href="/wonderkids"><b>⭐ Wonderkids Center</b><span>Players aged 16–23 ranked by the YALLA90 Talent Index; follow a talent and get an alert when they rise.</span></a>
<a href="/compare"><b>⚖️ Compare</b><span>Player against player and club against club, side by side.</span></a>
<a href="/stats"><b>📊 Advanced statistics</b><span>Leaders and team numbers across the competitions we cover.</span></a>
<a href="/history"><b>📜 Football history</b><span>Champions, finals, Ballon d'Or winners and football's timeline.</span></a>
<a href="/quiz"><b>🧠 Quiz</b><span>A daily football quiz, topic quizzes and a fans leaderboard.</span></a>
<a href="/market"><b>💹 Transfer Market</b><span>Record transfers, club spending and the YALLA90 Value Index.</span></a></div>
<p style="margin-top:10px">Matches, Awards, Power Rankings and Wonderkids have share cards — a ready image for Instagram, TikTok, WhatsApp or X.</p></section>
<section><h2>Where our data comes from</h2><p>Scores, events, line-ups, player statistics, club crests and player photos come from <b>API-Football</b>, our licensed
football data provider. Predictions, the Power Index, the Talent Index and the Awards are calculated by YALLA90 from that data with published methods
that are explained on each page.</p></section>
<section><h2>Accuracy rules</h2><ul><li>We never invent a number. When data is missing we show “—”, never a guess and never 0.</li>
<li>Scores, scorers, minutes and statistics are published only when they match the official match data.</li>
<li>Transfer fees, contract lengths and salaries are shown only when they appear in the cited sources; otherwise they are left out.</li>
<li>Predictions are a statistical view of form and data, not a guarantee of any result.</li>
<li>We do not publish rumours as fact: each transfer story is labelled with its status (official, reported by several outlets, or rumour).</li></ul></section>
<section><h2>Who writes our content</h2><p>Articles are produced by the YALLA90 editorial desk. Match reports and statistics are generated from the official match data and
checked by our automated quality desk before publication. Transfer stories are written by our editors from several independent outlets, and every
outlet used is credited by name on the article.</p></section>
<section><h2>Your account &amp; privacy</h2><p>A free account opens the full lists of every section, fan predictions and follows. Premium unlocks every
match analysis and is paid in USDT. Our visitor statistics are aggregate counts only — no advertising profile is built from your visits.
See the <a href="/legal/privacy">Privacy Policy</a> for details.</p></section>
<section><h2>Corrections</h2><p>If you find a mistake, write to us through our <a href="{contact}">contact page</a>. Confirmed errors are corrected promptly and the article's
modified date is updated.</p></section>
<section><h2>Independence</h2><p>YALLA90 has no ownership ties to any club, league or betting operator. Advertising never influences what we write.</p></section>
<section><h2>Languages</h2><div class="ed-langs"><span>English</span><span>کوردی (Sorani)</span><span>العربية</span><span>Español</span><span>Português</span>
<span>Français</span><span>Türkçe</span><span>فارسی</span><span>Bahasa Indonesia</span><span>हिन्दी</span><span>Deutsch</span><span>Italiano</span><span>Nederlands</span>
<span>日本語</span><span>한국어</span><span>Polski</span><span>Svenska</span><span>Tiếng Việt</span><span>ไทย</span><span>Norsk</span></div></section></div>"""
