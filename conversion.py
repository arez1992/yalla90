"""User Conversion Intelligence: why visitors do or do not create an account.

Aggregate counters only (metric_counts: day, kind, key, n): no IP address, e-mail, cookie or per-person trail.
Steps of the registration funnel:
  prompt   a signed-out real visitor saw a "log in / create a free account" box (locked section, nudge)
  click    pressed one of those buttons
  open     the sign-up or log-in form opened (key: signup / login)
  submit   pressed the form button or Google (key: signup / login / google)
  ok       account created or signed in (counted by the server: signup / login / google)
  error    a reason it failed (client validation and server answers)
Each step is also counted by device (mobile / desktop), site language and page section.
"""
from datetime import timedelta

STEPS = ("prompt", "click", "open", "submit", "ok", "error")
MODES = ("signup", "login", "google", "")
DEVICES = ("mobile", "desktop")
REASONS = ("pw_short", "consent_missing", "country_missing", "email_invalid", "email_exists", "wrong_password",
           "rate_limited", "policies_unpublished", "google_failed", "google_off", "server_error", "network")
SECTIONS = ("home", "awards", "power", "wonderkids", "compare", "stats", "history", "quiz", "market", "analysis", "match",
            "news", "team", "player", "league", "other")
LANGS = {"en", "ar", "ku", "es", "pt", "fr", "tr", "fa", "id", "hi", "de", "it", "nl", "ja", "ko", "pl", "sv", "vi", "th", "no"}


def device(ua):
    return "mobile" if any(x in (ua or "") for x in ("Mobile", "Android", "iPhone", "iPad")) else "desktop"


def clean(step, mode="", dev="", lang="", section="", reason=""):
    """Validated event fields, or None for anything not on the fixed lists."""
    if step not in STEPS or mode not in MODES:
        return None
    if step == "error" and reason not in REASONS:
        return None
    return (step, mode, dev if dev in DEVICES else "", lang if lang in LANGS else "",
            section if section in SECTIONS else "", reason if step == "error" else "")


def record(c, step, mode="", dev="", lang="", section="", reason="", day=None):
    import metrics
    ev = clean(step, mode, dev, lang, section, reason)
    if not ev:
        return False
    metrics.ensure(c)
    step, mode, dev, lang, section, reason = ev
    name = step + (":" + mode if mode else "")
    metrics.bump(c, "fx", name, day)
    if dev:
        metrics.bump(c, "fx_dev", f"{name}|{dev}", day)
    if lang:
        metrics.bump(c, "fx_lang", f"{name}|{lang}", day)
    if section:
        metrics.bump(c, "fx_page", f"{name}|{section}", day)
    if reason:
        metrics.bump(c, "fx_err", reason, day)
    return True


def _counts(c, kind, start, end):
    try:
        return {k: n for k, n in c.execute("SELECT key,SUM(n) FROM metric_counts WHERE kind=? AND day BETWEEN ? AND ? GROUP BY key",
                                           (kind, start, end))}
    except Exception:
        return {}


def _q(c, sql, *args):
    try:
        row = c.execute(sql, args).fetchone()
        return row[0] if row and row[0] is not None else 0
    except Exception:
        return 0


def _pct(a, b):
    return round(a * 100 / b, 1) if b else None


def block(c, start, end):
    """The funnel for one period, with breakdowns and the reasons people failed."""
    fx = _counts(c, "fx", start, end)
    g = lambda k: fx.get(k, 0)
    humans = _q(c, "SELECT COUNT(*) FROM visit_quality WHERE js=1 AND day BETWEEN ? AND ?", start, end)
    visitors = _q(c, "SELECT COUNT(*) FROM visits WHERE day BETWEEN ? AND ?", start, end)
    new_accounts = _q(c, "SELECT COUNT(*) FROM users WHERE substr(created,1,10) BETWEEN ? AND ?", start, end)
    google = _q(c, "SELECT COUNT(*) FROM users WHERE pw LIKE 'google!%' AND substr(created,1,10) BETWEEN ? AND ?", start, end)
    opened = g("open:signup") + g("open:login")
    submitted = g("submit:signup") + g("submit:google")
    out = {
        "visitors": visitors, "real_visitors": humans, "likely_bots": max(0, visitors - humans) if humans else None,
        "prompt": g("prompt"), "click": g("click"), "prompt_total": g("prompt"), "open_signup": g("open:signup"), "open_login": g("open:login"),
        "submit_signup": g("submit:signup"), "submit_google": g("submit:google"), "submit_login": g("submit:login"),
        "ok_signup": g("ok:signup"), "ok_google": g("ok:google"), "ok_login": g("ok:login"),
        "new_accounts": new_accounts, "google_accounts": google,
        "errors": sum(n for k, n in fx.items() if k == "error" or k.startswith("error:")),
        "error_reasons": dict(sorted(_counts(c, "fx_err", start, end).items(), key=lambda kv: -kv[1])),
        "conversion_pct": _pct(new_accounts, humans), "prompt_click_pct": _pct(g("click"), g("prompt")),
        "open_submit_pct": _pct(submitted, g("open:signup")), "submit_ok_pct": _pct(g("ok:signup") + g("ok:google"), submitted),
        "abandoned_forms": max(0, g("open:signup") - submitted),
        "opened": opened,
    }
    for kind, key in (("fx_dev", "by_device"), ("fx_lang", "by_language"), ("fx_page", "by_page")):
        rows = {}
        for k, n in _counts(c, kind, start, end).items():
            step, _, part = k.partition("|")
            rows.setdefault(part, {})[step] = n
        out[key] = dict(sorted(rows.items(), key=lambda kv: -sum(kv[1].values()))[:12])
    return out


def summary(c, now, days=7):
    today = now.strftime("%Y-%m-%d")
    since = (now - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    yesterday = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    return {"today": block(c, today, today), "yesterday": block(c, yesterday, yesterday), "last_7_days": block(c, since, today)}


REASON_KU = {"pw_short": "وشەی نهێنی کورتە (کەمتر لە ٨ پیت)", "consent_missing": "خانەی ڕەزامەندی نیشانە نەکراوە",
             "country_missing": "وڵات هەڵنەبژێردراوە", "email_invalid": "ئیمەیڵ هەڵەیە", "email_exists": "ئیمەیڵ پێشتر تۆمارکراوە",
             "wrong_password": "ئیمەیڵ یان وشەی نهێنی هەڵەیە", "rate_limited": "هەوڵی زۆر", "policies_unpublished": "مەرجەکان بڵاو نەکراونەتەوە",
             "google_failed": "چوونەژوورەوەی Google سەرکەوتوو نەبوو", "google_off": "Google Sign-in ڕێکنەخراوە",
             "server_error": "هەڵەی سێرڤەر", "network": "ئینتەرنێت پچڕا"}


def signals(conv, google_on):
    """Findings for the managers (CPO, CMO, CTO, CEO), from real counts only."""
    w = conv["last_7_days"]
    out = []
    if not google_on:
        out.append({"roles": ["CTO", "CPO", "CEO"], "level": "high",
                    "text": "Google sign-in is not configured (GOOGLE_CLIENT_ID is missing), so visitors must type an e-mail, a password, "
                            "a country and tick the consent box. One-tap Google sign-up usually converts far better on phones.",
                    "ku": "Google Sign-in ڕێکنەخراوە (GOOGLE_CLIENT_ID نییە)، بۆیە سەردانکەر دەبێت ئیمەیڵ، وشەی نهێنی و وڵات بنووسێت و خانەی "
                          "ڕەزامەندی نیشانە بکات. تۆمارکردن بە یەک کلیکی Google لە مۆبایل زۆر زیاتر ئەکاونت دروست دەکات."})
    if w["real_visitors"] and w["visitors"] and w["real_visitors"] * 4 < w["visitors"]:
        out.append({"roles": ["CMO", "CDO", "CEO"], "level": "normal",
                    "text": f'Only {w["real_visitors"]} of {w["visitors"]} counted visitors this week ran the page in a real browser; '
                            'the rest look like crawlers. Judge sign-ups against real visitors.',
                    "ku": f'لە {w["visitors"]} سەردانکەری ئەم هەفتەیە تەنها {w["real_visitors"]} کەس بە وێبگەڕی ڕاستەقینە پەیجەکەیان بینیوە؛ '
                          'ئەوانی تر بۆت دەچن. ڕێژەی تۆمارکردن بەراورد بە سەردانکەری ڕاستەقینە بکە.'})
    if w["open_signup"] >= 5 and w["abandoned_forms"] * 2 >= w["open_signup"]:
        out.append({"roles": ["CPO", "CTO"], "level": "high",
                    "text": f'{w["abandoned_forms"]} of {w["open_signup"]} opened sign-up forms were left without pressing the button. '
                            'The form is too long for phones: shorten it (Google, fewer fields).',
                    "ku": f'{w["abandoned_forms"]} لە {w["open_signup"]} فۆرمی تۆمارکردن کرانەوە بەڵام دوگمەکە دانەگیرا. '
                          'فۆرمەکە بۆ مۆبایل درێژە؛ کورتی بکەرەوە (Google، خانەی کەمتر).'})
    if w["errors"]:
        top = next(iter(w["error_reasons"]), None)
        if top:
            out.append({"roles": ["CTO", "CPO"], "level": "high" if w["errors"] >= 5 else "normal",
                        "text": f'{w["errors"]} sign-up/log-in errors this week; most common: {top} ({w["error_reasons"][top]}).',
                        "ku": f'ئەم هەفتەیە {w["errors"]} هەڵە لە تۆمارکردن/چوونەژوورەوەدا ڕوویدا؛ زۆرترینیان: '
                              f'{REASON_KU.get(top, top)} ({w["error_reasons"][top]}).'})
    if w["prompt"] >= 20 and (w["prompt_click_pct"] or 0) < 5:
        out.append({"roles": ["CPO", "CMO"], "level": "normal",
                    "text": f'The "create a free account" boxes were seen {w["prompt"]} times but pressed {w["click"]} times '
                            f'({w["prompt_click_pct"] or 0}%). Make the benefit clearer.',
                    "ku": f'بانگهێشتی «ئەکاونتی بێبەرامبەر» {w["prompt"]} جار بینرا بەڵام تەنها {w["click"]} جار دانرا '
                          f'({w["prompt_click_pct"] or 0}٪). سوودی ئەکاونت ڕوونتر بکەرەوە.'})
    return out
