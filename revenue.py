"""Revenue Intelligence for the admin dashboard (owner and permitted managers only).

Every figure comes from a real source and says which one:
  * Google AdSense — the owner's AdSense account through the existing Growth OAuth connection;
  * Premium        — credited NOWPayments orders in our own payments table (USDT, shown as $);
  * AI spend       — the Corporate Centre's metered AI usage;
  * fixed costs    — monthly amounts the owner types in (hosting, API-Football, other);
  * traffic        — our own visit / pageview counters.
Nothing is invented: a figure without a source is shown as "—". Revenue split by section or language is an
estimate (AdSense site RPM x that part's pageviews) and is labelled as such."""
import datetime as dt
import json
import sqlite3
from contextlib import closing
from pathlib import Path

EXPENSE_KEYS = (("exp_hosting", "Railway hosting"), ("exp_api", "API-Football"), ("exp_other", "Other"))
MILESTONES = (100, 300, 500, 1000, 3000, 5000, 10000, 25000)
BREAKDOWN_TTL = 3600


def _iso(d):
    return d.strftime("%Y-%m-%d")


def _q(c, sql, args=(), default=0):
    try:
        row = c.execute(sql, args).fetchone()
        return row[0] if row and row[0] is not None else default
    except sqlite3.Error:
        return default


def _setting(c, key):
    try:
        row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row[0] if row else None
    except sqlite3.Error:
        return None


# ---------------------------------------------------------------- AdSense (real, via the owner's OAuth)
def adsense_breakdown(c, now):
    """30 days by date, by country and by platform. Cached one hour; {} when AdSense is not connected."""
    import growth
    try:
        growth.ensure(c)
        if not (growth.secret(c, "oauth_refresh") and growth._get(c, "growth_adsense_granted")):
            return {}
        row = c.execute("SELECT payload,fetched FROM growth_snapshots WHERE kind='adsense_breakdown' ORDER BY day DESC LIMIT 1").fetchone()
        if row and (now - dt.datetime.fromisoformat(row[1])).total_seconds() < BREAKDOWN_TTL:
            return json.loads(row[0])
        token = growth.access_token(c)
        account = growth._adsense_get(token, "accounts").get("accounts", [])[0]["name"]

        def report(dim, order=None, limit=None):
            q = {"dateRange": "LAST_30_DAYS", "dimensions": [dim],
                 "metrics": ["ESTIMATED_EARNINGS", "PAGE_VIEWS", "PAGE_VIEWS_RPM", "CLICKS", "IMPRESSIONS"]}
            if order:
                q["orderBy"] = order
            if limit:
                q["limit"] = limit
            rep = growth._adsense_get(token, account + "/reports:generate", q)
            cur = next((h.get("currencyCode") for h in rep.get("headers", []) if h.get("currencyCode")), None)
            out = []
            for r in rep.get("rows", []):
                v = [x.get("value") for x in r.get("cells", [])]
                f = lambda i: float(v[i] or 0) if i < len(v) else 0.0
                out.append({"key": v[0], "earnings": round(f(1), 2), "pageviews": int(f(2)), "rpm": round(f(3), 2),
                            "clicks": int(f(4)), "impressions": int(f(5))})
            return out, cur

        days, cur = report("DATE")
        countries, _ = report("COUNTRY_CODE", "-ESTIMATED_EARNINGS", 15)
        platforms, _ = report("PLATFORM_TYPE_NAME", "-ESTIMATED_EARNINGS")
        payload = {"currency": cur, "days": days, "countries": countries, "platforms": platforms}
        growth.store(c, _iso(now), "adsense_breakdown", payload)
        return payload
    except Exception as exc:
        return {"error": str(exc)[:200]}


# ---------------------------------------------------------------- Premium (real, our payments)
def premium(c, now):
    month = now.strftime("%Y-%m")
    today = _iso(now)
    since30 = _iso(now - dt.timedelta(days=30))
    paid = "FROM payments WHERE credited=1"
    by_month = dict(c.execute(f"SELECT substr(updated,1,7), ROUND(SUM(amount),2) {paid} GROUP BY 1 ORDER BY 1 DESC LIMIT 12").fetchall())
    users = _q(c, "SELECT COUNT(*) FROM users WHERE COALESCE(is_admin,0)=0") if _has_col(c, "users", "is_admin") else _q(c, "SELECT COUNT(*) FROM users")
    active = _q(c, "SELECT COUNT(*) FROM users WHERE premium_until>?", (now.isoformat(),))
    buyers = _q(c, f"SELECT COUNT(DISTINCT user_id) {paid}")
    repeat = _q(c, f"SELECT COUNT(*) FROM (SELECT user_id {paid} GROUP BY user_id HAVING COUNT(*)>=2)")
    started30 = _q(c, "SELECT COUNT(*) FROM payments WHERE substr(created,1,10)>=?", (since30,))
    paid30 = _q(c, f"SELECT COUNT(*) {paid} AND substr(updated,1,10)>=?", (since30,))
    lapsed = _q(c, "SELECT COUNT(*) FROM users WHERE premium_until IS NOT NULL AND premium_until<=? AND premium_until>=?",
                (now.isoformat(), (now - dt.timedelta(days=30)).isoformat()))
    plans = [dict(plan=p, n=n, amount=round(a or 0, 2)) for p, n, a in
             c.execute(f"SELECT plan, COUNT(*), SUM(amount) {paid} GROUP BY plan ORDER BY 3 DESC").fetchall()]
    total = _q(c, f"SELECT COALESCE(SUM(amount),0) {paid}")
    by_day = dict(c.execute(f"SELECT substr(updated,1,10), ROUND(SUM(amount),2) {paid} AND substr(updated,1,10)>=? GROUP BY 1",
                            (since30,)).fetchall())
    return {"today": round(_q(c, f"SELECT COALESCE(SUM(amount),0) {paid} AND substr(updated,1,10)=?", (today,)), 2),
            "month": round(by_month.get(month, 0) or 0, 2), "last30": round(_q(c, f"SELECT COALESCE(SUM(amount),0) {paid} AND substr(updated,1,10)>=?", (since30,)), 2),
            "by_month": by_month, "by_day": by_day, "total": round(total, 2), "users": users, "active": active, "buyers": buyers,
            "repeat_pct": round(repeat * 100 / buyers) if buyers else None,
            "conversion_pct": round(buyers * 100 / users, 2) if users else None,
            "checkout_pct": round(paid30 * 100 / started30) if started30 else None, "started30": started30, "paid30": paid30,
            "new30": _q(c, f"SELECT COUNT(DISTINCT user_id) {paid} AND substr(updated,1,10)>=? AND user_id NOT IN "
                           f"(SELECT user_id {paid} AND substr(updated,1,10)<?)", (since30, since30)),
            "churn30": lapsed, "per_member": round(total / buyers, 2) if buyers else None, "plans": plans}


def _has_col(c, table, col):
    try:
        return any(r[1] == col for r in c.execute(f"PRAGMA table_info({table})"))
    except sqlite3.Error:
        return False


# ---------------------------------------------------------------- costs (real AI spend + owner-entered fixed costs)
def ai_spend(corp_path, now):
    try:
        with closing(sqlite3.connect(f"file:{corp_path}?mode=ro", uri=True, timeout=3)) as db:
            micros = db.execute("SELECT COALESCE(SUM(COALESCE(actual,reserved)),0) FROM usage WHERE month=?",
                                (now.strftime("%Y-%m"),)).fetchone()[0] or 0
        return round(micros / 1e6, 2)
    except Exception:
        return None


def expenses(c, corp_path, now):
    items = []
    for key, label in EXPENSE_KEYS:
        v = _setting(c, key)
        try:
            items.append({"key": key, "label": label, "amount": round(float(v), 2) if v not in (None, "") else None})
        except ValueError:
            items.append({"key": key, "label": label, "amount": None})
    ai = ai_spend(corp_path, now)
    items.append({"key": "ai", "label": "AI (Corporate Centre)", "amount": ai, "metered": True})
    known = [i["amount"] for i in items if i["amount"] is not None]
    return {"items": items, "total": round(sum(known), 2), "complete": len(known) == len(items)}


# ---------------------------------------------------------------- traffic (real, our counters)
def traffic(c, now):
    since = _iso(now - dt.timedelta(days=30))
    since7 = _iso(now - dt.timedelta(days=7))

    def counts(kind):
        try:
            return dict(c.execute("SELECT key, SUM(n) FROM metric_counts WHERE kind=? AND day>=? GROUP BY key ORDER BY 2 DESC",
                                  (kind, since)).fetchall())
        except sqlite3.Error:
            return {}
    visitors7 = _q(c, "SELECT COUNT(*) FROM visits WHERE day>=?", (since7,))
    pv7 = _q(c, "SELECT COALESCE(SUM(n),0) FROM pageviews WHERE day>=?", (since7,))
    return {"visitors30": _q(c, "SELECT COUNT(*) FROM visits WHERE day>=?", (since,)),
            "pageviews30": _q(c, "SELECT COALESCE(SUM(n),0) FROM pageviews WHERE day>=?", (since,)),
            "daily_visitors": round(visitors7 / 7) if visitors7 else 0,
            "pages_per_visitor": round(pv7 / visitors7, 2) if visitors7 else None,
            "sections": counts("section"), "languages": counts("site_lang"),
            "countries": dict(c.execute("SELECT COALESCE(country,'?'), COUNT(*) FROM visits WHERE day>=? GROUP BY 1 ORDER BY 2 DESC LIMIT 12",
                                        (since,)).fetchall()) if _has_col(c, "visits", "country") else {}}


# ---------------------------------------------------------------- advisor (rules on the numbers above; no paid AI)
def advisor(r):
    out = []
    ads, prem, exp, tr = r["adsense"], r["premium"], r["expenses"], r["traffic"]
    if not ads.get("connected"):
        out.append(("CFO", "warn", "connect", {}))
    if prem["started30"] >= 3 and (prem["checkout_pct"] or 0) < 30:
        out.append(("CPO", "warn", "checkout", {"pct": prem["checkout_pct"] or 0, "n": prem["started30"]}))
    if prem["conversion_pct"] is not None and prem["users"] >= 50 and prem["conversion_pct"] < 2:
        out.append(("Growth", "info", "conversion", {"pct": prem["conversion_pct"]}))
    if prem["churn30"] and prem["active"] is not None and prem["churn30"] >= max(1, prem["active"] // 4):
        out.append(("CPO", "warn", "churn", {"n": prem["churn30"]}))
    if not exp["complete"]:
        out.append(("CFO", "info", "costs", {}))
    rev = r["summary"]["month_revenue"]
    if rev is not None and exp["total"] and rev < exp["total"]:
        out.append(("CFO", "critical", "loss", {"rev": rev, "cost": exp["total"]}))
    countries = ads.get("breakdown", {}).get("countries") or []
    if len(countries) >= 3:
        best = max(countries[:10], key=lambda x: x["rpm"])
        if best["rpm"] > 0:
            out.append(("CMO", "info", "rpm_country", {"cc": best["key"], "rpm": best["rpm"]}))
    langs = tr["languages"]
    if langs:
        top = max(langs, key=langs.get)
        share = round(langs[top] * 100 / max(1, sum(langs.values())))
        if share >= 50:
            out.append(("CMO", "info", "lang_concentration", {"lang": top, "pct": share}))
    secs = tr["sections"]
    if secs:
        top = max(secs, key=secs.get)
        out.append(("EDITOR", "info", "top_section", {"sec": top, "n": secs[top]}))
    return [{"role": a, "level": b, "key": k, "args": d} for a, b, k, d in out]


def report(c, corp_path, now):
    import growth
    a = growth.adsense(c)
    ads = {"connected": bool(a.get("connected")) and not a.get("error"), "error": a.get("error"), "periods": a.get("periods") or {}}
    if ads["connected"]:
        ads["breakdown"] = adsense_breakdown(c, now)
    prem = premium(c, now)
    exp = expenses(c, corp_path, now)
    tr = traffic(c, now)
    p = ads["periods"]
    usd = lambda k: p.get(k, {}).get("earnings") if (p.get(k, {}).get("currency") in (None, "USD")) else None
    ads_month, ads_today, ads30 = usd("month_to_date"), usd("today"), usd("last_30_days")
    month_rev = round((ads_month or 0) + prem["month"], 2) if ads["connected"] else round(prem["month"], 2)
    rev30 = round((ads30 or 0) + prem["last30"], 2)
    rpm = p.get("last_30_days", {}).get("rpm")
    summary = {"today_revenue": round((ads_today or 0) + prem["today"], 2), "month_revenue": month_rev,
               "month_expenses": exp["total"], "month_profit": round(month_rev - exp["total"], 2), "revenue30": rev30,
               "rpm": rpm, "premium_active": prem["active"], "adsense_currency": p.get("today", {}).get("currency"),
               "sources": {"adsense": ads_month, "premium": prem["month"]}}
    reached = [m for m in MILESTONES if rev30 >= m]
    summary["milestones"] = [{"target": m, "done": rev30 >= m, "pct": min(100, round(rev30 * 100 / m))} for m in MILESTONES]
    summary["next_milestone"] = next((m for m in MILESTONES if m not in reached), None)
    # estimated split of AdSense earnings by section / language: site RPM x pageviews of that part (labelled estimate)
    est = {}
    if rpm:
        for kind in ("sections", "languages"):
            est[kind] = {k: round(n * rpm / 1000, 2) for k, n in tr[kind].items()}
    out = {"summary": summary, "adsense": ads, "premium": prem, "expenses": exp, "traffic": tr, "estimates": est,
           "forecast_defaults": {"visitors": tr["daily_visitors"], "pages": tr["pages_per_visitor"] or 3,
                                 "rpm": rpm or 0, "premium": prem["active"], "costs": exp["total"],
                                 "price": _month_price()},
           "generated": now.isoformat(timespec="seconds")}
    out["advisor"] = advisor(out)
    return out


def _month_price():
    try:
        import config
        return float((config.PLANS.get("month") or {}).get("price") or 0) or None
    except Exception:
        return None


def save_expenses(c, values):
    for key, _ in EXPENSE_KEYS:
        if key in values:
            v = values[key]
            if v in (None, ""):
                c.execute("DELETE FROM settings WHERE key=?", (key,))
                continue
            amount = float(v)
            if not 0 <= amount <= 1_000_000:
                raise ValueError("amount out of range")
            c.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(amount)))
