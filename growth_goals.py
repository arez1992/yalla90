"""Weekly growth goals for the managers: the last 7 days against the 7 before, with a +10% target.

Every figure is counted from stored rows (visits, users, payments, Search Console snapshots, PageSpeed
snapshots, published posts). Nothing is estimated; a KPI without data says so."""
import json
import sqlite3
from datetime import date, datetime, timedelta, timezone

NAMES = {"CEO": "بەڕێوەبەری گشتی", "CMO": "بازاڕگەری", "EDITOR": "نووسەران", "CPO": "بەرهەم", "CFO": "دارایی",
         "CTO": "تەکنیکی", "CDO": "داتا", "BD": "گەشەپێدانی بازرگانی", "COO": "کارگێڕی"}


def _q(c, sql, *args):
    try:
        row = c.execute(sql, args).fetchone()
        return row[0] if row and row[0] is not None else 0
    except sqlite3.Error:
        return 0


def _latest(c, kind):
    try:
        row = c.execute("SELECT payload FROM growth_snapshots WHERE kind=? ORDER BY day DESC LIMIT 1", (kind,)).fetchone()
        return json.loads(row[0]) if row else {}
    except (sqlite3.Error, ValueError):
        return {}


def _kpi(key, label, owner, now, before, higher=True, unit=""):
    if now is None:
        return {"key": key, "label": label, "owner": owner, "owner_name": NAMES.get(owner, owner), "now": None,
                "before": None, "target": None, "progress": None, "status": "no-data", "unit": unit}
    if higher:
        target = max(round(before * 1.1, 1), before + 1) if before else max(1, round(now * 1.1, 1)) if now else 1
        progress = round(min(150, now * 100 / target)) if target else None
        status = ("ahead" if now >= target or (not before and now) else
                  "on-track" if now >= before and now else "behind")
    else:                                   # lower is better (Google position)
        target = round(before * 0.9, 1) if before else None
        progress = round(min(150, target * 100 / now)) if target and now else None
        status = "no-data" if not before else "ahead" if now <= target else "on-track" if now <= before else "behind"
    change = None if not before else round((now - before) * 100 / before)
    return {"key": key, "label": label, "owner": owner, "owner_name": NAMES.get(owner, owner), "now": now,
            "before": before, "target": target, "progress": progress, "status": status, "change": change, "unit": unit}


def compute(c, corporate=None, today=None):
    today = today or datetime.now(timezone.utc).date()
    cur = ((today - timedelta(days=6)).isoformat(), today.isoformat())
    prev = ((today - timedelta(days=13)).isoformat(), (today - timedelta(days=7)).isoformat())

    def site(sql, span):
        return _q(c, sql, *span)

    visits = "SELECT COUNT(*) FROM visits WHERE day BETWEEN ? AND ?"
    views = "SELECT COALESCE(SUM(n),0) FROM pageviews WHERE day BETWEEN ? AND ?"
    users = "SELECT COUNT(*) FROM users WHERE substr(created,1,10) BETWEEN ? AND ?"
    paid = "SELECT COUNT(*) FROM payments WHERE credited=1 AND substr(updated,1,10) BETWEEN ? AND ?"
    analysis = "SELECT COALESCE(SUM(n),0) FROM metric_counts WHERE kind='analysis_view' AND day BETWEEN ? AND ?"
    google_src = "SELECT COALESCE(SUM(n),0) FROM metric_counts WHERE kind='source' AND key='google' AND day BETWEEN ? AND ?"
    picks = "SELECT COUNT(*) FROM fan_picks WHERE substr(submitted,1,10) BETWEEN ? AND ?"

    # Search Console: daily rows lag 2-3 days, so compare the latest 7 reported days with the 7 before.
    gsc = _latest(c, "gsc")
    daily = sorted(((r["keys"][0], r) for r in gsc.get("daily", [])), key=lambda x: x[0])
    last7, prev7 = [r for _, r in daily[-7:]], [r for _, r in daily[-14:-7]]

    def g(rows, field):
        return sum(r[field] for r in rows) if rows else None

    def pos(rows):
        imps = sum(r["impressions"] for r in rows)
        return round(sum(r["position"] * r["impressions"] for r in rows) / imps, 1) if imps else None

    published_now = published_before = None
    if corporate is not None:
        span = lambda a, b: (a + "T00:00:00", b + "T23:59:59")
        published_now = _q(corporate, "SELECT COUNT(*) FROM social_posts WHERE state IN ('published','submitted') AND updated BETWEEN ? AND ?", *span(*cur))
        published_before = _q(corporate, "SELECT COUNT(*) FROM social_posts WHERE state IN ('published','submitted') AND updated BETWEEN ? AND ?", *span(*prev))

    psi = _latest(c, "psi")
    mine = next((r.get("score") for r in psi.get("site", []) if r.get("score") is not None), None)
    rivals = [r for r in psi.get("competitors", []) if r.get("score") is not None]

    kpis = [
        _kpi("visitors", "سەردانیکەر (٧ ڕۆژ)", "CMO", site(visits, cur), site(visits, prev)),
        _kpi("pageviews", "پەڕە بینراو (٧ ڕۆژ)", "CPO", site(views, cur), site(views, prev)),
        _kpi("google_visits", "سەردان لە گووگڵەوە (٧ ڕۆژ)", "EDITOR", site(google_src, cur), site(google_src, prev)),
        _kpi("gsc_clicks", "کلیکی گووگڵ (Search Console)", "EDITOR", g(last7, "clicks"), g(prev7, "clicks") or 0),
        _kpi("gsc_impressions", "دەرکەوتن لە گووگڵ", "CMO", g(last7, "impressions"), g(prev7, "impressions") or 0),
        _kpi("gsc_position", "پلەی ناوەند لە گووگڵ", "EDITOR", pos(last7), pos(prev7), higher=False),
        _kpi("analysis", "خوێندنەوەی شیکارییەکان", "EDITOR", site(analysis, cur), site(analysis, prev)),
        _kpi("registrations", "هەژماری نوێ", "CPO", site(users, cur), site(users, prev)),
        _kpi("premium", "پرێمیەمی پارەدراو", "CFO", site(paid, cur), site(paid, prev)),
        _kpi("fan_picks", "پێشبینیی هاندەران", "CPO", site(picks, cur), site(picks, prev)),
        _kpi("posts", "پۆستی بڵاوکراوە", "COO", published_now, published_before or 0),
    ]
    speed = {"mine": mine, "rivals": [{"host": (r.get("url") or "").split("/")[2] if "//" in (r.get("url") or "") else r.get("url"),
                                       "score": r["score"], "lcp_s": r.get("lcp_s")} for r in rivals]}

    # 14-day series for the "growing every day" line.
    series = []
    for i in range(13, -1, -1):
        d = (today - timedelta(days=i)).isoformat()
        series.append({"day": d, "visitors": _q(c, visits, d, d), "registrations": _q(c, users, d, d),
                       "google": _q(c, google_src, d, d)})
    gdaily = [{"day": k, "clicks": r["clicks"], "impressions": r["impressions"]} for k, r in daily[-28:]]

    ahead = [k for k in kpis if k["status"] == "ahead"]
    behind = [k for k in kpis if k["status"] == "behind"]
    summary = []
    if ahead:
        summary.append("✅ لە پێش ئامانجن: " + "، ".join(k["label"] for k in ahead))
    if behind:
        summary.append("⚠️ لە دواوەن: " + "، ".join(f'{k["label"]} ({k["owner"]})' for k in behind))
    if mine is not None and rivals:
        faster = [r for r in speed["rivals"] if r["score"] > mine]
        summary.append(f"⚡ خێرایی مۆبایل: YALLA90 {mine} — " + ("هەموو ڕکابەرەکان لە دواوەن." if not faster else
                       "خێراتر لە ئێمە: " + "، ".join(f'{r["host"]} ({r["score"]})' for r in faster)))
    return {"week": {"from": cur[0], "to": cur[1]}, "previous": {"from": prev[0], "to": prev[1]},
            "kpis": kpis, "speed": speed, "series": series, "google_daily": gdaily, "summary": summary}


def for_role(role, goals):
    if not goals:
        return None
    mine = [{"kpi": k["label"], "now": k["now"], "target": k["target"], "status": k["status"]}
            for k in goals["kpis"] if k["owner"] == role or role == "CEO"]
    return {"weekly_goals": mine, "summary": goals["summary"]} if mine else None
