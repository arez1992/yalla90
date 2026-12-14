"""Competitor Intelligence (history, both screens, per-metric gaps, changes) and Global Market Intelligence.

Competitors are measured only through Google's public PageSpeed test of their home pages, as before:
no scraping, no copying of their content or data. Markets come from our own visitors (country, language)
and Search Console (country). Nothing is estimated."""
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

# language versions of the site and the markets each one serves
MARKETS = {
    "GB": ("بەریتانیا", "en"), "US": ("ئەمریکا", "en"), "NG": ("نیجیریا", "en"), "SA": ("سعودیە", "ar"), "EG": ("میسر", "ar"),
    "AE": ("ئیمارات", "ar"), "MA": ("مەغریب", "ar"), "BR": ("بەرازیل", "pt"), "PT": ("پورتوگال", "pt"), "ES": ("ئیسپانیا", "es"),
    "MX": ("مەکسیک", "es"), "AR": ("ئەرجەنتین", "es"), "FR": ("فەڕەنسا", "fr"), "TR": ("تورکیا", "tr"), "ID": ("ئیندۆنیزیا", "id"),
    "IN": ("هیندستان", "hi"), "IQ": ("عێراق / کوردستان", "ku"), "IR": ("ئێران", "fa"), "DE": ("ئەڵمانیا", "en"), "IT": ("ئیتاڵیا", "en"),
}
LANG_KU = {"en": "ئینگلیزی", "ar": "عەرەبی", "pt": "پورتوگالی", "es": "ئیسپانی", "fr": "فەڕەنسی", "tr": "تورکی",
           "id": "ئیندۆنیزی", "hi": "هیندی", "ku": "کوردی", "fa": "فارسی"}
ISO3 = {"gbr": "GB", "usa": "US", "nga": "NG", "sau": "SA", "egy": "EG", "are": "AE", "mar": "MA", "bra": "BR", "prt": "PT",
        "esp": "ES", "mex": "MX", "arg": "AR", "fra": "FR", "tur": "TR", "idn": "ID", "ind": "IN", "irq": "IQ", "irn": "IR",
        "deu": "DE", "ita": "IT"}


def _snapshots(c, kind, days):
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    try:
        return [(d, json.loads(p)) for d, p in c.execute(
            "SELECT day,payload FROM growth_snapshots WHERE kind=? AND day>=? ORDER BY day", (kind, since))]
    except (sqlite3.Error, ValueError):
        return []


def host(url):
    return (urlsplit(url or "").hostname or url or "").removeprefix("www.")


def competitors(c):
    snaps = _snapshots(c, "psi", 30)
    latest = snaps[-1][1] if snaps else {}
    week_ago = next((p for d, p in reversed(snaps)
                     if d <= (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")), None)

    def by_host(rows):
        return {host(r.get("url")): r for r in rows or [] if r.get("score") is not None}

    mobile = {"yalla90.app": next((r for r in latest.get("site", []) if r.get("score") is not None
                                   and urlsplit(r["url"]).path in ("", "/")), None), **by_host(latest.get("competitors"))}
    desktop = {"yalla90.app": next((r for r in latest.get("site_desktop", []) if r.get("score") is not None), None),
               **by_host(latest.get("competitors_desktop"))}
    rows = []
    for name in dict.fromkeys(list(mobile) + list(desktop)):
        m, d = mobile.get(name), desktop.get(name)
        if not m and not d:
            continue
        rows.append({"site": name, "ours": name == "yalla90.app",
                     "mobile": m and m["score"], "desktop": d and d["score"], "lcp_s": m and m.get("lcp_s"),
                     "cls": m and m.get("cls"), "tbt_ms": m and m.get("tbt_ms"), "kb": m and m.get("bytes_kb")})
    rows.sort(key=lambda r: -(r["mobile"] or 0))
    for rank, r in enumerate(rows, 1):
        r["rank"] = rank
    ours = next((r for r in rows if r["ours"]), None)

    # where a competitor beats us, metric by metric (lower is better except scores)
    gaps = []
    if ours:
        for r in rows:
            if r["ours"]:
                continue
            for key, label, better_low, unit in (("lcp_s", "LCP", True, "s"), ("tbt_ms", "TBT", True, "ms"),
                                                 ("kb", "قەبارەی پەڕە", True, " KB"), ("desktop", "Desktop", False, "")):
                a, b = ours.get(key), r.get(key)
                if a is None or b is None:
                    continue
                if (better_low and b < a * 0.8) or (not better_low and b > a + 5):
                    gaps.append({"site": r["site"], "metric": label, "ours": a, "theirs": b, "unit": unit})

    # changes over the last week
    changes = []
    if week_ago:
        before = {"yalla90.app": next((r for r in week_ago.get("site", []) if r.get("score") is not None
                                       and urlsplit(r["url"]).path in ("", "/")), None), **by_host(week_ago.get("competitors"))}
        for r in rows:
            old = before.get(r["site"])
            if old and r["mobile"] is not None and abs(r["mobile"] - old["score"]) >= 8:
                changes.append({"site": r["site"], "before": old["score"], "now": r["mobile"]})

    # daily mobile score history per site
    history = {}
    for day, p in snaps[-14:]:
        for r in p.get("competitors", []) or []:
            if r.get("score") is not None:
                history.setdefault(host(r["url"]), []).append({"day": day, "score": r["score"]})
        home = next((r for r in p.get("site", []) if r.get("score") is not None and urlsplit(r["url"]).path in ("", "/")), None)
        if home:
            history.setdefault("yalla90.app", []).append({"day": day, "score": home["score"]})
    return {"rows": rows, "ours": ours, "gaps": gaps, "changes": changes, "history": history,
            "measured": snaps[-1][0] if snaps else None}


def markets(c):
    """Visitors by country and language (7 days, our counters) and Google demand by country (28 days)."""
    since = (datetime.now(timezone.utc) - timedelta(days=6)).strftime("%Y-%m-%d")
    site, langs, real, engaged = {}, {}, {}, {}
    try:
        for country, n in c.execute("SELECT UPPER(COALESCE(country,'?')),COUNT(*) FROM visits WHERE day>=? GROUP BY 1", (since,)):
            site[country] = n
        # real = a browser really showed the page (beacon); engaged = real and 2+ pages that day
        for country, r_, e_ in c.execute(
                "SELECT UPPER(COALESCE(v.country,'?')),SUM(q.js),SUM(q.js AND q.pages>=2) FROM visits v "
                "JOIN visit_quality q ON q.day=v.day AND q.h=v.h WHERE v.day>=? GROUP BY 1", (since,)):
            real[country], engaged[country] = r_ or 0, e_ or 0
        for lang, n in c.execute("SELECT COALESCE(lang,'?'),COUNT(*) FROM visits WHERE day>=? GROUP BY 1", (since,)):
            langs[lang] = n
    except sqlite3.Error:
        pass
    google = {}
    gsc = (_snapshots(c, "gsc", 10) or [(None, {})])[-1][1]
    for r in gsc.get("countries", []) or []:
        code = ISO3.get(r["keys"][0].lower(), r["keys"][0].upper()[:2])
        google[code] = {"clicks": r["clicks"], "impressions": r["impressions"]}
    out = []
    for code in dict.fromkeys(list(MARKETS) + list(site) + list(google)):
        if code in ("?", ""):
            continue
        name, lang = MARKETS.get(code, (code, None))
        visitors, g = site.get(code, 0), google.get(code, {})
        if not visitors and not g and code not in MARKETS:
            continue
        lang_visits = langs.get(lang, 0) if lang else None
        measured = bool(real)
        base = real.get(code, 0) if measured else visitors
        score = base * 3 + engaged.get(code, 0) * 2 + g.get("impressions", 0) * 0.2 + g.get("clicks", 0) * 5
        out.append({"code": code, "name": name, "language": lang, "language_ku": LANG_KU.get(lang, "—"),
                    "visitors_7d": visitors, "real_7d": real.get(code) if measured else None,
                    "engaged_7d": engaged.get(code) if measured else None,
                    "real_share": round(real.get(code, 0) * 100 / visitors) if measured and visitors else None,
                    "google_impressions": g.get("impressions", 0), "google_clicks": g.get("clicks", 0),
                    "language_visits_7d": lang_visits, "score": round(score, 1)})
    out.sort(key=lambda r: -r["score"])
    for r in out:
        v = r["real_7d"] if r["real_7d"] is not None else r["visitors_7d"]
        r["stage"] = ("گەشەکردوو" if v >= 100 else "سەرەتایی" if v >= 10 or r["google_impressions"] >= 50
                      else "دەرفەت" if r["code"] in MARKETS else "بچووک")
    focus = [r for r in out if r["code"] in MARKETS][:3]
    return {"markets": out[:25], "focus": focus, "languages_7d": langs}


def findings(c):
    """Competitor and market findings for the Growth Engine (new kinds only; speed scores are already alerts)."""
    comp, mk = competitors(c), markets(c)
    out = []
    for g in comp["gaps"][:3]:
        out.append({"kind": "competitor", "role": "CTO", "metric": "speed:site",
                    "text": f'{g["site"]} لە {g["metric"]} لە ئێمە باشترە ({g["theirs"]}{g["unit"]} بەرامبەر {g["ours"]}{g["unit"]}). '
                            'هۆکارەکە بدۆزەرەوە و پلانی چاککردن دابنێ.'})
    for ch in comp["changes"][:3]:
        if ch["site"] == "yalla90.app":
            continue
        word = "خێراتر" if ch["now"] > ch["before"] else "خاوتر"
        out.append({"kind": "competitor", "role": "BD", "metric": "kpi:visitors",
                    "text": f'{ch["site"]} لەم هەفتەیەدا لە مۆبایل {word} بوو ({ch["before"]} ← {ch["now"]}). '
                            'بپشکنە چ گۆڕانکارییەکی گشتیی کردووە و چی بۆ ئێمە مانای هەیە.'})
    for m in mk["focus"][:2]:
        if m["stage"] in ("دەرفەت", "سەرەتایی"):
            out.append({"kind": "market", "role": "CMO", "metric": "kpi:visitors",
                        "text": f'بازاڕی {m["name"]} ({m["code"]}) بە زمانی {m["language_ku"]}: {m["visitors_7d"]} سەردان و '
                                f'{m["google_impressions"]} دەرکەوتن لە گووگڵ. پلانێکی بچووک بۆ گەیشتن بەم بازاڕە دابنێ.'})
    return out
