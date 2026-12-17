"""Company metrics: privacy-friendly daily counters and the summary the Corporate Centre reads.

Only aggregate counts are stored (day, kind, key, n): no IP address, e-mail, cookie or per-person trail.
Sources come from the Referer host or utm_source of the first page a visitor opens from outside the site.
"""
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit, parse_qs

SCHEMA = """CREATE TABLE IF NOT EXISTS metric_counts(day TEXT NOT NULL, kind TEXT NOT NULL, key TEXT NOT NULL,
  n INTEGER NOT NULL, PRIMARY KEY(day, kind, key));"""

CLIENT_KINDS = {"premium_open", "share_card", "referral_copy", "signup_nudge", "signup_nudge_click", "hl_start", "hl_over", "potw_vote", "fantasy_new", "fantasy_save", "fantasy_squad", "fantasy_transfer", "fantasy_chip", "fantasy_share", "fantasy_chat", "fantasy_premium"}
SOURCES = (("tiktok", ("tiktok.",)), ("instagram", ("instagram.",)), ("facebook", ("facebook.", "fb.", "messenger.")),
           ("whatsapp", ("whatsapp.", "wa.me")), ("telegram", ("t.me", "telegram.")), ("google", ("google.",)),
           ("youtube", ("youtube.", "youtu.be")), ("x", ("twitter.", "x.com", "t.co")),
           ("bing", ("bing.",)), ("yandex", ("yandex.",)))
MATCH = re.compile(r"^(?:/lang/[a-z]{2,3})?/match/(\d{1,12})$")
ANALYSIS = re.compile(r"^(?:/lang/[a-z]{2,3})?/analysis/(match|review)/([\w-]{1,40})$")


def ensure(c):
    c.executescript(SCHEMA)


def bump(c, kind, key="", day=None, n=1):
    day = day or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    c.execute("INSERT INTO metric_counts VALUES(?,?,?,?) ON CONFLICT(day,kind,key) DO UPDATE SET n=n+excluded.n",
              (day, kind, str(key)[:40], n))


def source(referer, query, own_host):
    utm = (parse_qs(query or "").get("utm_source") or [""])[0].lower()[:30]
    if utm:
        for name, hints in SOURCES:
            if name in utm or any(h.strip(".") in utm for h in hints):
                return name
        return "campaign"
    if not referer:
        return "direct"
    host = (urlsplit(referer).hostname or "").lower()
    if not host or host == own_host or host.endswith("." + own_host):
        return None                                   # internal navigation
    for name, hints in SOURCES:
        if any(h in host for h in hints):
            return name
    return "other"


def page(c, path, referer, query, own_host, day):
    """Counters for one human page view (bots are filtered by the caller)."""
    src = source(referer, query, own_host)
    if src:
        bump(c, "source", src, day)
    if src == "telegram":                             # which kind of channel post brought the visit
        content = (parse_qs(query or "").get("utm_content") or [""])[0][:20]
        if content and re.fullmatch(r"[a-z]{2,20}", content):
            bump(c, "tg_click", content, day)
    m = MATCH.match(path)
    if m:
        bump(c, "match_view", m.group(1), day)
    a = ANALYSIS.match(path)
    if a:
        bump(c, "analysis_view", a.group(1), day)
    lang, rest = "en", path
    lm = re.match(r"^/lang/([a-z]{2,3})(/.*)?$", path)
    if lm:
        lang, rest = lm.group(1), lm.group(2) or "/"
    bump(c, "site_lang", lang, day)
    bump(c, "section", section(rest), day)


def section(path):
    """Which part of the site a page belongs to (Home, Match, Analysis, News, Transfers, Team, Player, League ...)."""
    first = (path.strip("/").split("/") or [""])[0]
    return {"": "home", "match": "match", "analysis": "analysis", "news": "news", "transfers": "transfers", "team": "team",
            "player": "player", "league": "league", "latest": "latest", "leaderboard": "leaderboard", "legal": "legal",
            "about": "about", "compare": "compare", "stats": "stats", "history": "history", "quiz": "quiz", "market": "market"}.get(first, "other")


def summary(c, now, days=7):
    """Today, yesterday and the last `days` days, with funnel rates and top matches (read-only)."""
    since = (now - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    today = now.strftime("%Y-%m-%d")
    yesterday = (now - timedelta(days=1)).strftime("%Y-%m-%d")

    def counts(kind, start, end=today):
        try:
            return {k: n for k, n in c.execute("SELECT key,SUM(n) FROM metric_counts WHERE kind=? AND day BETWEEN ? AND ? "
                                               "GROUP BY key ORDER BY SUM(n) DESC", (kind, start, end))}
        except sqlite3.Error:
            return {}

    def total(kind, start, end=today):
        return sum(counts(kind, start, end).values())

    def q(sql, *args, default=0):
        try:
            row = c.execute(sql, args).fetchone()
            return row[0] if row and row[0] is not None else default
        except sqlite3.Error:
            return default

    def countries(start, end):
        try:
            return dict(c.execute("SELECT COALESCE(country,'?'),COUNT(*) FROM visits WHERE day BETWEEN ? AND ? "
                                  "GROUP BY country ORDER BY COUNT(*) DESC LIMIT 5", (start, end)).fetchall())
        except sqlite3.Error:
            return {}

    def day_block(start, end):
        orders = q("SELECT COUNT(*) FROM payments WHERE substr(created,1,10) BETWEEN ? AND ?", start, end)
        paid = q("SELECT COUNT(*) FROM payments WHERE credited=1 AND substr(updated,1,10) BETWEEN ? AND ?", start, end)
        opened = total("premium_open", start, end)
        return {
            "visitors": q("SELECT COUNT(*) FROM visits WHERE day BETWEEN ? AND ?", start, end),
            "pageviews": q("SELECT COALESCE(SUM(n),0) FROM pageviews WHERE day BETWEEN ? AND ?", start, end),
            "registrations": q("SELECT COUNT(*) FROM users WHERE substr(created,1,10) BETWEEN ? AND ?", start, end),
            "sources": counts("source", start, end),
            "signup_sources": counts("signup_source", start, end),
            "funnel": {"premium_opened": opened, "payment_started": orders, "paid": paid,
                       "open_to_paid_pct": round(paid * 100 / opened, 1) if opened else None,
                       "started_to_paid_pct": round(paid * 100 / orders, 1) if orders else None},
            "revenue_usdt": round(q("SELECT COALESCE(SUM(amount),0) FROM payments WHERE credited=1 AND substr(updated,1,10) BETWEEN ? AND ?",
                                    start, end), 2),
            "analysis_views": counts("analysis_view", start, end),
            "community": {"chat_messages": q("SELECT COUNT(*) FROM fan_messages WHERE substr(sent,1,10) BETWEEN ? AND ?", start, end),
                          "fan_predictions": q("SELECT COUNT(*) FROM fan_picks WHERE substr(submitted,1,10) BETWEEN ? AND ?", start, end),
                          "share_cards": total("share_card", start, end),
                          "referral_signups": q("SELECT COUNT(*) FROM referrals WHERE substr(joined,1,10) BETWEEN ? AND ?", start, end)},
            "countries": countries(start, end),
        }

    top = list(counts("match_view", since).items())[:10]
    out = {"today": day_block(today, today), "yesterday": day_block(yesterday, yesterday),
           "last_7_days": day_block(since, today), "top_matches_7d": [{"fixture": k, "views": n} for k, n in top],
           "privacy": "aggregate counts only; no IP, e-mail, cookie or per-person trail"}
    out["signals"] = signals(out)
    return out


def name_matches(s, data):
    """Attach 'Home - Away' names to the top fixtures from the public snapshot."""
    if not s or not data:
        return s
    teams = data.get("teams") or {}
    by_id = {str(m.get("id")): m for m in (data.get("matches") or []) + (data.get("past") or []) if isinstance(m, dict)}
    for row in s.get("top_matches_7d", []):
        m = by_id.get(row["fixture"])
        if m:
            row["match"] = f'{(teams.get(str(m["hk"])) or [m["hk"]])[0]} - {(teams.get(str(m["ak"])) or [m["ak"]])[0]}'
    for sig in s.get("signals", []):
        top = s.get("top_matches_7d") or [{}]
        if top[0].get("match") and "fixture " + str(top[0].get("fixture")) in sig["text"]:
            for k in ("text", "ku"):
                if k in sig:
                    sig[k] = sig[k].replace("fixture " + str(top[0]["fixture"]), top[0]["match"])
    return s


def signals(s):
    """Plain rule-based findings, each tagged with the departments that act on it."""
    w, y, t = s["last_7_days"], s["yesterday"], s["today"]
    out = []
    f = w["funnel"]
    if f["premium_opened"] >= 20 and (f["open_to_paid_pct"] or 0) < 5:
        out.append({"roles": ["CPO", "CFO", "CEO"], "level": "high",
                    "text": f'{f["premium_opened"]} visitors opened Premium in 7 days but only {f["paid"]} paid '
                            f'({f["open_to_paid_pct"] or 0}%, target 5%). Review price, a short trial plan and payment clarity.',
                    "ku": f'لە ٧ ڕۆژدا {f["premium_opened"]} کەس پەڕەی Premium ـیان کردەوە بەڵام تەنها {f["paid"]} کەس پارەیان دا '
                          f'({f["open_to_paid_pct"] or 0}٪، ئامانج ٥٪). نرخ، پلانێکی تاقیکردنەوەی کورت و ڕوونیی پارەدان پێداچوونەوەی پێویستە.'})
    if f["payment_started"] >= 5 and (f["started_to_paid_pct"] or 0) < 40:
        out.append({"roles": ["CPO", "CTO", "CFO"], "level": "high",
                    "text": f'{f["payment_started"]} payments started but {f["paid"]} completed ({f["started_to_paid_pct"] or 0}%). '
                            'Check the USDT payment steps (network choice, invoice expiry, instructions).',
                    "ku": f'{f["payment_started"]} پارەدان دەستی پێکرد بەڵام تەنها {f["paid"]} تەواو بوو ({f["started_to_paid_pct"] or 0}٪). '
                          'هەنگاوەکانی پارەدانی USDT بپشکنە (هەڵبژاردنی تۆڕ، کاتی بەسەرچوونی پسوولە، ڕێنماییەکان).'})
    src = {k: v for k, v in w["sources"].items() if k != "direct"}
    if src:
        best = max(src, key=src.get)
        out.append({"roles": ["CMO", "CEO"], "level": "normal",
                    "text": f'Top outside source this week: {best} ({src[best]} visits). Put more posts on {best}.',
                    "ku": f'باشترین سەرچاوەی دەرەکی ئەم هەفتەیە: {best} ({src[best]} سەردان). پۆستی زیاتر لە {best} دابنێ.'})
    social = sum(w["sources"].get(k, 0) for k in ("tiktok", "instagram", "facebook"))
    if w["visitors"] >= 100 and social * 100 < w["visitors"] * 5:
        out.append({"roles": ["CMO"], "level": "normal",
                    "text": f'Social media brought only {social} of {w["visitors"]} visitors this week. Social posts need a stronger link to the site.',
                    "ku": f'سۆشیال میدیا تەنها {social} لە {w["visitors"]} سەردانکەری ئەم هەفتەیە هێنا. پۆستەکان پێویستیان بە لینکی بەهێزتر بۆ سایتە.'})
    if y["visitors"] >= 50 and t["visitors"] and t["visitors"] < y["visitors"] * 0.6 and datetime.now(timezone.utc).hour >= 18:
        out.append({"roles": ["COO", "CTO", "CEO"], "level": "high",
                    "text": f'Visitors today ({t["visitors"]}) are far below yesterday ({y["visitors"]}). Check site health and indexing.',
                    "ku": f'سەردانکەرانی ئەمڕۆ ({t["visitors"]}) زۆر کەمترن لە دوێنێ ({y["visitors"]}). تەندروستیی سایت و گووگڵ بپشکنە.'})
    if s["top_matches_7d"]:
        out.append({"roles": ["EDITOR", "CMO"], "level": "normal",
                    "text": f'Most viewed match page this week: fixture {s["top_matches_7d"][0]["fixture"]} '
                            f'({s["top_matches_7d"][0]["views"]} views). Prioritise this kind of fixture in analysis and posts.',
                    "ku": f'زۆرترین یاری بینراوی ئەم هەفتەیە: fixture {s["top_matches_7d"][0]["fixture"]} '
                          f'({s["top_matches_7d"][0]["views"]} بینین). ئەم جۆرە یارییانە لە شیکاری و پۆستەکاندا لە پێشەوە دابنێ.'})
    if w["community"]["share_cards"] == 0 and w["visitors"] >= 100:
        out.append({"roles": ["CPO", "CMO"], "level": "normal",
                    "text": "No match cards were shared this week. Make the Share button more visible or promote it.",
                    "ku": "ئەم هەفتەیە هیچ کارتێکی یاری شەیر نەکرا. دوگمەی شەیرکردن دیارتر بکە یان ناساندنی بۆ بکە."})
    return out


ROLE_VIEW = {
    "CEO": ("today", "yesterday", "last_7_days", "top_matches_7d"),
    "CMO": ("sources", "community", "countries", "top_matches_7d"),
    "CFO": ("funnel", "revenue_usdt"), "CPO": ("funnel", "registrations", "community"),
    "EDITOR": ("top_matches_7d", "analysis_views"), "COO": ("visitors", "pageviews"),
    "CTO": ("visitors", "pageviews", "funnel"), "CDO": ("visitors", "pageviews", "sources"),
    "BD": ("visitors", "countries", "revenue_usdt"), "CRO": ("funnel",), "QA": ("analysis_views",), "CCO": (),
}


def for_role(role, s):
    if not s:
        return None
    keys = ROLE_VIEW.get(role, ())
    view = {}
    for k in keys:
        if k in s:
            view[k] = s[k]
        else:
            view[k] = {"today": s["today"].get(k), "last_7_days": s["last_7_days"].get(k)}
    view["signals"] = [x["text"] for x in s["signals"] if role in x["roles"]]
    return view
