"""Corporate Centre managers, level V2.

V1: managers run their scheduled jobs and write reports.
V2: every manager also *watches* its own part of YALLA90 from real data, every 30 minutes:

  Real-time intelligence   role monitors read the site database, the match data, Search Console / PageSpeed snapshots,
                           AdSense, the AI ledger, payments, the newsroom and the live pages themselves
  Persistent memory        every signal is stored with when it started, when it ended and what was done
  Decision engine          a signal becomes a recommendation with a severity; safe internal work becomes a task,
                           anything with cost or public effect waits for the owner
  Manager collaboration    a critical signal opens an incident: the related managers attach their own findings and the
                           CEO writes the conclusion (traffic drop → CMO, CTO, CDO, EDITOR, QA …)
  KPI monitoring           2–3 KPIs per manager with a target, kept per day
  Self-evaluation          a daily score per manager from open signals, KPIs on target and failed work
  Smart alerts             only warnings and critical signals reach the owner, once, until they are resolved
  Permission control       a fixed matrix of what each manager may do alone, with approval, or never

Nothing here spends money, publishes, changes settings or contacts anyone. The Growth Engine (growth_engine.py) still
owns growth findings; V2 does not duplicate them."""
import json
import sqlite3
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from hashlib import sha256

SCHEMA = """
CREATE TABLE IF NOT EXISTS mgr_signals(key TEXT PRIMARY KEY, role TEXT NOT NULL, level TEXT NOT NULL, title TEXT NOT NULL,
  detail TEXT NOT NULL, first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, resolved TEXT, incident TEXT);
CREATE TABLE IF NOT EXISTS mgr_kpis(day TEXT NOT NULL, role TEXT NOT NULL, key TEXT NOT NULL, label TEXT NOT NULL,
  value REAL, target REAL, better TEXT NOT NULL, PRIMARY KEY(day, role, key));
CREATE TABLE IF NOT EXISTS mgr_scores(day TEXT NOT NULL, role TEXT NOT NULL, score INTEGER NOT NULL, detail TEXT NOT NULL,
  PRIMARY KEY(day, role));
CREATE TABLE IF NOT EXISTS mgr_incidents(id TEXT PRIMARY KEY, trigger TEXT NOT NULL, title TEXT NOT NULL, opened TEXT NOT NULL,
  closed TEXT, roles TEXT NOT NULL, findings TEXT NOT NULL, conclusion TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS mgr_runs(at TEXT PRIMARY KEY, checks INTEGER NOT NULL, open INTEGER NOT NULL, seconds REAL NOT NULL);
"""

ROLES = ("CEO", "COO", "CFO", "CTO", "CMO", "CDO", "CCO", "CPO", "CRO", "EDITOR", "QA", "BD")
DUTIES = {
    "CEO": ["قۆناغی گەشە: 1,000 → 5,000 → 10,000 → 25,000 → 50,000 → 100,000 سەردانیکەر لە ڕۆژێکدا", "هەڵسەنگاندنی گشتیی YALLA90", "کۆکردنەوەی ئەنجامی بەڕێوەبەران و بڕیاری کۆتایی لە ڕووداوەکاندا", "نمرەی ڕۆژانەی هەموو بەڕێوەبەران", "٢٠ زمان: چاودێریی گەشەی بازاڕە نوێکان (ئەڵمانیا، ئیتاڵیا، هۆڵەندا، ژاپۆن، کۆریا، پۆڵەندا، سوید، ڤێتنام، تایلەند، نەرویج)", "Explore YALLA90: بەشە نوێکان یەک بە یەک (یەکەم: Player Comparison) — گەشەی سەردان لێیانەوە"],
    "COO": ["کاری ئۆتۆماتیکیی ڕاپۆرتی گەڕ و نوێکردنەوەی داتای یارییەکان", "چاودێریی هەموو کارە ئۆتۆماتیکییەکان", "دۆزینەوەی کاری شکستخواردوو و گیرخواردوو", "دڵنیابوون لە کارکردنی بەشی هەواڵ و گواستنەوە و شیکاری"],
    "CFO": ["چاودێریی داهاتی AdSense و Premium", "چاودێریی خەرجیی AI بەرامبەر بودجە", "ڕێگای کڕین: دەستپێکراو بەرامبەر تەواوبوو"],
    "CTO": ["پەڕەکانی تیم و یاریزان خێرا و بێ هەڵە بن (Player index، PWA، Web Push)", "خێرایی سایت (PageSpeed)", "هەڵەکانی پەیوەندی بە Google", "تەندروستیی پەڕە سەرەکییەکان", "قەبارەی Sitemap (کەمتر لە 45,000 لینک) و Google Sign-in (GOOGLE_CLIENT_ID)", "Player Comparison: گەڕانی یاریزان (/api/compare/search) و خێرایی پەڕەکان", "/api/compare/full تەنها بۆ بەکارهێنەری چووەژوورەوە (401 بۆ ئەوانی تر)"],
    "CMO": ["سەردانیکەر بەپێی بەش (هەواڵ، شیکاری، تیم، یاریزان...) و بەپێی زمانی ماڵپەڕ", "Sitemap ی تیم، یاریزان و Google News — ژمارەی پەڕەکان بۆ Google", "سەردانیکەرانی ڕۆژانە بەرامبەر هەفتەی پێشوو", "کلیکی Google (Search Console)", "دۆزینەوەی کەمبوونەوەی سەردان", "سەردانیکەری زمانە نوێکان (de, it, nl, ja, ko, pl, sv, vi, th, no) و پەڕەکانیان لە Google", "Player Comparison: سەردانی /compare و پەڕەکانی بەراورد، و بەراوردە بەناوبانگەکان لە Google (sitemap-compare.xml)", "Team Comparison: سەردانی /compare/teams و ڕکابەرییە بەناوبانگەکان (El Clásico, Derby...) لە Google"],
    "CDO": ["تەواوبوونی داتای یارییەکان (ڕووداو، لاینئەپ، ئامار) و خشتە/گۆڵکارانی خولەکان", "تازەیی پێشبینی و داتا", "ئەنجامی یاری کە نەگەیشتووە", "سنووری API-Football", "MLS (253): خشتە، گۆڵکاران و یارییەکان — بە تایبەت بۆ سەردانیکەرانی ئەمریکا", "Player Comparison: یاریزانانی خاوەن ئاماری وەرز (API-Football) و ڕیزی داواکاری ئامار (players?id)", "Team Comparison: داتای تیم (teams, coachs, players/squads, teams/statistics, headtohead) و ڕیزی داواکاری (زۆرترین ٨٠)"],
    "CCO": ["سیاسەتە یاسایییەکان بڵاوکراونەتەوە", "ئاشکراکردنی ڕیکلام (AdSense)", "پاراستنی مافی چاپ لە هەواڵەکاندا", "دەقە یاساییەکان بە ٢٠ زمان: زمانە نوێکان تا بڵاوکردنەوەی دووبارەی خاوەن دەقی ئینگلیزی دەبینن"],
    "CPO": ["فۆڵۆکردنی تیمەکان و ئاگادارکردنەوەی Push (گەڕانەوەی بەکارهێنەر)", "گۆڕینی سەردانیکەر بۆ ئەندام", "گەڕانەوەی ئەندامان", "بەشی بەسوود و لاواز", "خۆتۆمارکردن: کارتی بانگهێشت (پیشاندان → کلیک) و هەژماری نوێ بە Google", "Player Comparison: بەراوردە زۆر بینراوەکان (Trending) و گەڕانەوەی بەکارهێنەر بۆ بەشەکە", "Explore YALLA90 بەخۆڕاییە بەڵام چوونەژوورەوەی دەوێت: هەژماری نوێ لە بەشی بەراوردەوە"],
    "CRO": ["تۆماری خەرجیی ناڕوون لە AI", "ڕەزامەندییە چاوەڕوانکراوەکان", "پارەدانی گیرخواردوو"],
    "EDITOR": ["ڕاپۆرتی هەفتانەی گەڕەکان بۆ هەر خولێک", "ڕاپۆرت بۆ هەموو یارییە تەواوبووەکان", "ڕاپۆرتی ڕاگیراو لەلایەن QA", "هەواڵی گواستنەوە", "وەرگێڕانی ٢٠ زمان: دەقی ئینگلیزیی ماوە لە پەڕەی زمانە نوێکاندا", "Player Comparison: دەقی شیکاری بە ٢٠ زمان تەنها لە ژمارە ڕاستەقینەکانەوە"],
    "QA": ["پشکنینی پەڕەی تیم، یاریزان، ڕاپۆرتی گەڕ و لینکی شکاو", "پشکنینی پەڕە سەرەکییەکان (Broken Links)", "دروستیی ژمارەکانی شیکاری", "پشکنینی ڕاپۆرتەکان", "پشکنینی پەڕەکان بە ٢٠ زمان (hreflang، ناونیشان، تەواویی وەرگێڕان)", "Player Comparison: پەڕەکانی /compare کار بکەن، هیچ ژمارەیەکی نەبوو وەک سفر پیشان نەدرێت", "Team Comparison: هیچ ژمارەیەکی نەبوو پیشان نەدرێت؛ نازناوەکان و بەهای بازاڕ پیشان نادرێن (سەرچاوەمان نییە)"],
    "BD": ["ژمارەی پرۆفایلی یانە و یاریزان بۆ Media Kit", "Media Kit ی هەفتانە بە ژمارە ڕاستەقینەکان", "بازاڕە بەهێزەکان بۆ هاوبەشی", "سەرچاوەی داهاتی نوێ", "Media Kit بۆ بازاڕە نوێکان بەپێی سەردانیکەری ڕاستەقینەی هەر زمانێک"],
}
# what a manager may do alone / only with the owner's approval / never
PERMISSIONS = {
    "auto": ["خوێندنەوەی داتا", "دروستکردنی ئەرک بۆ بەڕێوەبەرێکی تر", "نووسینی بیرگە", "ناردنی ئاگادارکردنەوە بۆ خاوەن"],
    "approval": ["بڵاوکردنەوە لە سۆشیاڵ میدیا", "خەرجکردنی پارە یان بودجەی AI ی زیاتر", "گۆڕینی ڕێکخستنەکانی سایت", "پەیوەندی بە کەسانی دەرەوە"],
    "never": ["دەستکاریی پارەدان و Premium", "بینین یان گۆڕینی کلیل و وشەی نهێنی", "قبوڵکردنی ڕێککەوتنی یاسایی", "سڕینەوەی داتای بەکارهێنەران"],
}
ROLE_ACTIONS = {r: {"read", "task", "memory", "alert"} for r in ROLES}


def allowed(role, action):
    """Permission control: V2 code asks before every write."""
    return action in ROLE_ACTIONS.get(role, set())


PLAYBOOKS = {   # trigger prefix -> managers who investigate
    "CMO:traffic": ("CTO", "CDO", "EDITOR", "QA"),
    "CDO:fresh": ("CTO", "COO"),
    "QA:pages": ("CTO", "COO"),
    "CFO:ai": ("COO", "CRO"),
    "CCO:legal": ("CRO",),
}
LEVELS = {"critical": 3, "warn": 2, "info": 1, "ok": 0}


def ensure(db):
    db.executescript(SCHEMA)


def _iso(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def _q(c, sql, args=(), default=0):
    try:
        row = c.execute(sql, args).fetchone()
        return row[0] if row and row[0] is not None else default
    except sqlite3.Error:
        return default


def sig(role, key, level, title, detail):
    return {"role": role, "key": f"{role}:{key}", "level": level, "title": title, "detail": detail}


def kpi(role, key, label, value, target, better="up"):
    return {"role": role, "key": key, "label": label, "value": value, "target": target, "better": better}


# ------------------------------------------------------------------ monitors (real data only)
def monitors(c, db, data, ctx, now):
    """Run every role's checks. c: site database, db: corporate database. Returns (signals, kpis)."""
    import growth
    S, K = [], []
    day = lambda n: (now - timedelta(days=n)).strftime("%Y-%m-%d")

    # CMO — visitors and Google clicks
    visits = [_q(c, "SELECT COUNT(*) FROM visits WHERE day=?", (day(n),)) for n in range(1, 9)]
    yesterday, prev = visits[0], visits[1:8]
    avg7 = round(sum(prev) / 7, 1)
    K.append(kpi("CMO", "visitors", "سەردانیکەری دوێنێ", yesterday, round(avg7 * 1.05)))
    if avg7 >= 20 and yesterday < avg7 * .65:
        S.append(sig("CMO", "traffic", "critical", "کەمبوونەوەی سەردانیکەر",
                     f"دوێنێ {yesterday} سەردانیکەر بوو، تێکڕای ٧ ڕۆژی پێشوو {avg7}. ({round((1 - yesterday / avg7) * 100)}٪ کەمتر)"))
    elif avg7 >= 20 and yesterday < avg7 * .8:
        S.append(sig("CMO", "traffic", "warn", "سەردانیکەر کەم بووەتەوە", f"دوێنێ {yesterday}، تێکڕای ٧ ڕۆژ {avg7}."))
    gsc = growth.latest(c, "gsc") or {}
    rows = sorted(((r.get("keys") or [""])[0], r.get("clicks") or 0) for r in gsc.get("daily") or [])
    if len(rows) >= 14:
        last, before = sum(v for _, v in rows[-7:]), sum(v for _, v in rows[-14:-7])
        K.append(kpi("CMO", "gsc_clicks", "کلیکی Google لە ٧ ڕۆژدا", last, round(before * 1.1)))
        if before >= 20 and last < before * .75:
            S.append(sig("CMO", "gsc", "warn", "کلیکی Google کەم بووەتەوە", f"٧ ڕۆژی دوایی {last} کلیک، ٧ ڕۆژی پێشتر {before}."))

    # CTO — speed and Google connections
    psi = growth.latest(c, "psi") or {}
    site = [r for r in psi.get("site") or [] if isinstance(r, dict) and r.get("score") is not None]
    if site:
        score = site[0]["score"]
        K.append(kpi("CTO", "speed", "خێرایی مۆبایل (PageSpeed)", score, 90))
        if score < 60:
            S.append(sig("CTO", "speed", "critical", "سایت لە مۆبایل زۆر خاوە", f"نمرەی PageSpeed {score} ە (ئامانج ٩٠)."))
        elif score < 75:
            S.append(sig("CTO", "speed", "warn", "خێرایی مۆبایل کەمە", f"نمرەی PageSpeed {score} ە (ئامانج ٩٠)."))
    errors = growth.latest(c, "errors") or {}
    if errors:
        S.append(sig("CTO", "google", "warn", "هەڵە لە پەیوەندی بە Google",
                     " · ".join(f"{k}: {str(v)[:120]}" for k, v in errors.items())))

    # CDO — freshness, missing results, API quota
    gen = data.get("generated")
    if gen:
        try:
            age = (now - datetime.fromisoformat(gen.replace("Z", "+00:00"))).total_seconds() / 3600
            K.append(kpi("CDO", "fresh", "تەمەنی پێشبینییەکان (کاتژمێر)", round(age, 1), 3, "down"))
            if age > 8:
                S.append(sig("CDO", "fresh", "critical", "پێشبینییەکان نوێ نابنەوە", f"دوایین نوێکردنەوە {round(age)} کاتژمێر لەمەوبەر بوو."))
            elif age > 4:
                S.append(sig("CDO", "fresh", "warn", "پێشبینییەکان درەنگ نوێ دەبنەوە", f"دوایین نوێکردنەوە {round(age, 1)} کاتژمێر لەمەوبەر."))
        except ValueError:
            pass
    cutoff = _iso(now - timedelta(hours=4)).replace("+00:00", "Z")
    missing = [m for m in data.get("past") or [] if m.get("hg") is None and m.get("kickoff", "9") < cutoff]
    if missing:
        S.append(sig("CDO", "results", "warn", "ئەنجامی یاری نەگەیشتووە",
                     f"{len(missing)} یاری زیاتر لە ٤ کاتژمێر تەواو بووە بەڵام ئەنجامەکەی تۆمار نەکراوە."))
    try:
        import match_data
        md = sqlite3.connect(f"file:{match_data.path()}?mode=ro", uri=True, timeout=2)
        try:
            q = md.execute("SELECT attempts,remaining FROM quota WHERE day=?", (now.strftime("%Y-%m-%d"),)).fetchone()
        finally:
            md.close()
        if q:
            K.append(kpi("CDO", "quota", "داواکاریی ماوەی API-Football", q[1], 500))
            if q[1] is not None and q[1] < 300:
                S.append(sig("CDO", "quota", "warn", "سنووری API-Football نزیکە", f"تەنها {q[1]} داواکاری بۆ ئەمڕۆ ماوە."))
    except Exception:
        pass

    # CFO — payments funnel, AI budget, AdSense
    since = _iso(now - timedelta(days=7))
    started = _q(c, "SELECT COUNT(*) FROM payments WHERE created>=?", (since,))
    paid = _q(c, "SELECT COUNT(*) FROM payments WHERE created>=? AND credited=1", (since,))
    K.append(kpi("CFO", "paid", "پارەدانی سەرکەوتوو لە ٧ ڕۆژدا", paid, max(1, round(started * .3))))
    if started >= 3 and paid == 0:
        S.append(sig("CFO", "payments", "warn", "پارەدان دەست پێدەکات بەڵام تەواو نابێت",
                     f"لە ٧ ڕۆژدا {started} پارەدان دەستی پێکرد و هیچیان تەواو نەبوو. CPO ڕێگای کڕین بپشکنێت."))
    month = now.strftime("%Y-%m")
    spent = _q(db, "SELECT COALESCE(SUM(COALESCE(actual,reserved)),0) FROM usage WHERE month=?", (month,))
    try:
        from corporate import core
        budget = core.config(db).get("monthly") or 0
    except Exception:
        budget = 0
    if budget:
        share = round(spent * 100 / budget)
        K.append(kpi("CFO", "ai_budget", "خەرجیی AI ی ئەم مانگە ٪", share, 80, "down"))
        if share >= 100:
            S.append(sig("CFO", "ai", "critical", "بودجەی مانگانەی AI تەواو بوو", f"${spent / 1e6:.2f} لە ${budget / 1e6:.2f} خەرج کراوە."))
        elif share >= 80:
            S.append(sig("CFO", "ai", "warn", "بودجەی AI نزیکی تەواوبوونە", f"{share}٪ ی بودجەی مانگانە خەرج کراوە."))
    try:
        ads = growth.adsense(c) if ctx.get("adsense", True) else {}
        week = ((ads.get("periods") or {}).get("last_7_days") or {})
        if week.get("earnings") is not None:
            K.append(kpi("CFO", "adsense", f'داهاتی AdSense لە ٧ ڕۆژدا ({week.get("currency") or ""})', week["earnings"], None))
    except Exception:
        pass
    # Revenue Intelligence — the same real figures the owner sees in the admin "Revenue" tab
    try:
        import revenue
        prem_month = _q(c, "SELECT COALESCE(SUM(amount),0) FROM payments WHERE credited=1 AND substr(updated,1,7)=?", (month,))
        mtd = ((ads.get("periods") or {}).get("month_to_date") or {}) if isinstance(ads, dict) else {}
        ads_month = mtd.get("earnings") if mtd.get("currency") in (None, "USD") else None
        fixed = []
        for key, _label in revenue.EXPENSE_KEYS:
            v = revenue._setting(c, key)
            fixed.append(float(v) if v not in (None, "") else None)
        costs = sum(x for x in fixed if x is not None) + spent / 1e6
        income = round(prem_month + (ads_month or 0), 2)
        K.append(kpi("CFO", "month_revenue", "داهاتی ئەم مانگە $ (AdSense + Premium)", income, None))
        K.append(kpi("CFO", "month_profit", "قازانجی پوختی ئەم مانگە $", round(income - costs, 2), 0))
        if any(x is None for x in fixed):
            S.append(sig("CFO", "fixed_costs", "info", "خەرجییە جێگیرەکان نەنووسراون",
                         "لە تابی «زیرەکی داهات» خەرجی Railway، API-Football و هیتر بنووسە تا قازانج ڕاست بێت."))
        elif costs > income:
            S.append(sig("CFO", "loss", "warn", "خەرجی لە داهات زیاترە",
                         f"داهات ${income:.2f} و خەرجی ${costs:.2f}. هیچ خەرجییەکی نوێ بەبێ ڕەزامەندی خاوەن."))
    except Exception:
        pass

    # CPO — conversion and retention
    regs = _q(c, "SELECT COUNT(*) FROM users WHERE created>=?", (since,))
    # Real people only: visitors whose browser ran the page (js=1). Crawlers that pass the user-agent filter are
    # most of the raw count and made the rate look like 0 %.
    days7 = [day(n) for n in range(1, 8)]
    human7 = sum(_q(c, "SELECT COUNT(*) FROM visit_quality WHERE day=? AND js=1", (d,)) for d in days7)
    vis7 = human7 or sum(visits[:7])
    conv = round(regs * 100 / vis7, 2) if vis7 else 0
    K.append(kpi("CPO", "conversion", "سەردانیکەر → ئەندام ٪ (٧ ڕۆژ)", conv, 2))
    K.append(kpi("CPO", "registrations", "ئەندامی نوێ لە ٧ ڕۆژدا", regs, None))
    if vis7 >= 300 and conv < .5:
        S.append(sig("CPO", "conversion", "warn", "کەم سەردانیکەر دەبێتە ئەندام", f"{regs} ئەندامی نوێ لە {vis7} سەردانیکەری ڕاستەقینە ({conv}٪)."))

    # CCO — legal pages and copyright posture
    published = _q(c, "SELECT COUNT(*) FROM legal_publications")
    K.append(kpi("CCO", "legal", "سیاسەتی یاسایی بڵاوکراو", published, 1))
    if not published:
        S.append(sig("CCO", "legal", "critical", "سیاسەتە یاسایییەکان بڵاو نەکراونەتەوە", "AdSense و یاساکانی تایبەتمەندی پێویستیان پێیەتی."))

    # CRO — ledger, approvals, stuck payments
    stale = _q(db, "SELECT COUNT(*) FROM usage WHERE status IN ('reserved','uncertain') AND created<?", (_iso(now - timedelta(hours=1)),))
    if stale:
        S.append(sig("CRO", "ledger", "warn", "خەرجیی AI ی ناڕوون", f"{stale} تۆماری خەرجی زیاتر لە کاتژمێرێکە ڕوون نەکراوەتەوە."))
    expiring = _q(db, "SELECT COUNT(*) FROM approvals WHERE status='pending' AND expires<?", (_iso(now + timedelta(hours=6)),))
    pending = _q(db, "SELECT COUNT(*) FROM approvals WHERE status='pending'")
    K.append(kpi("CRO", "approvals", "ڕەزامەندیی چاوەڕوانکراو", pending, 0, "down"))
    if expiring:
        S.append(sig("CRO", "approvals", "warn", "ڕەزامەندی بەسەردەچێت", f"{expiring} داواکاری ڕەزامەندی لە ٦ کاتژمێری داهاتوودا بەسەردەچن."))

    # EDITOR — newsroom coverage
    fin = [m for m in data.get("past") or [] if m.get("hg") is not None and _iso(now - timedelta(hours=30)) <= m.get("kickoff", "").replace("Z", "+00:00") <= _iso(now - timedelta(hours=3))]
    if fin:
        ids = [str(m["id"]) for m in fin]
        done = _q(c, f"SELECT COUNT(*) FROM news_reports WHERE status='published' AND fixture IN ({','.join('?' * len(ids))})", ids)
        cover = round(done * 100 / len(ids))
        K.append(kpi("EDITOR", "coverage", "ڕاپۆرت بۆ یارییە تەواوبووەکان ٪", cover, 90))
        if cover < 70:
            S.append(sig("EDITOR", "coverage", "warn", "هەندێک یاری ڕاپۆرتی نییە", f"{done} لە {len(ids)} یاری تەواوبوو ڕاپۆرتیان هەیە."))
    held = _q(c, "SELECT COUNT(*) FROM news_reports WHERE status='held'")
    if held:
        S.append(sig("EDITOR", "held", "info", "ڕاپۆرتی ڕاگیراو لەلایەن QA", f"{held} ڕاپۆرت بەهۆی ناڕێکی ژمارەکان بڵاو نەکراونەتەوە."))

    # QA — live pages
    pages = ctx.get("pages") or {}
    if pages:
        bad = {p: s for p, s in pages.items() if s != 200}
        K.append(kpi("QA", "pages", "پەڕەی سەرەکیی کارا", len(pages) - len(bad), len(pages)))
        if bad:
            level = "critical" if "/" in bad else "warn"
            S.append(sig("QA", "pages", level, "پەڕەی شکاو", " · ".join(f"{p} → {s}" for p, s in bad.items())))
    failed_intel = _q(db, "SELECT COUNT(*) FROM tasks WHERE role='QA' AND title='Intelligence · figures checked' AND state='failed' AND updated>=?",
                      (_iso(now - timedelta(hours=24)),))
    if failed_intel:
        S.append(sig("QA", "intel", "warn", "ژمارەی ناڕێک لە شیکارییەکاندا", "پشکنینی ڕۆژانەی QA کێشەی دۆزیوەتەوە (بڕوانە ئەرکەکانی QA)."))

    # COO — operations
    failed = _q(db, "SELECT COUNT(*) FROM tasks WHERE state='failed' AND updated>=?", (_iso(now - timedelta(hours=24)),))
    stuck = _q(db, "SELECT COUNT(*) FROM tasks WHERE state IN ('running','queued') AND updated<?", (_iso(now - timedelta(hours=48)),))
    done24 = _q(db, "SELECT COUNT(*) FROM tasks WHERE state='completed' AND updated>=?", (_iso(now - timedelta(hours=24)),))
    K.append(kpi("COO", "done", "کاری تەواوکراو لە ٢٤ کاتژمێردا", done24, 20))
    K.append(kpi("COO", "failed", "کاری سەرنەکەوتوو لە ٢٤ کاتژمێردا", failed, 0, "down"))
    if failed > 3:
        S.append(sig("COO", "failed", "warn", "کاری سەرنەکەوتوو زۆرە", f"{failed} کار لە ٢٤ کاتژمێری ڕابردوودا سەرنەکەوتوون."))
    if stuck:
        S.append(sig("COO", "stuck", "warn", "کاری گیرخواردوو", f"{stuck} کار زیاتر لە ٤٨ کاتژمێرە لە ڕیزدان."))
    for name, (last, every) in (ctx.get("ticks") or {}).items():
        if last and time.time() - last > every * 4:
            S.append(sig("COO", "tick:" + name, "warn", f"بەشی «{name}» کار ناکات", f"دوایین کار {round((time.time() - last) / 60)} خولەک لەمەوبەر بوو."))

    S2, K2 = _site_sections(c, data, ctx, now)
    S += S2
    K += K2

    # BD — market size for partners (Media Kit numbers)
    v30 = _q(c, "SELECT COUNT(*) FROM visits WHERE day>=?", (day(30),))
    K.append(kpi("BD", "visitors30", "سەردانیکەر لە ٣٠ ڕۆژدا", v30, None))
    return S, K


# ------------------------------------------------------------------ memory, incidents, scores
def _site_sections(c, data, ctx, now):
    """Checks for the newer parts of the site: club and player profiles, match data completeness, round reports,
    league tables and scorers, Google sitemaps, PWA and push notifications."""
    S, K = [], []
    # CDO — every finished match should carry events and line-ups (batch refresh via fixtures?ids)
    try:
        import match_data, zlib
        fin = [m for m in data.get("past") or [] if m.get("hg") is not None
               and _iso(now - timedelta(days=2)) <= m.get("kickoff", "").replace("Z", "+00:00") <= _iso(now - timedelta(hours=10))]
        if fin:
            full = 0
            for m in fin:
                rec = (match_data.read("fixtures", {"id": str(m["id"])}) or [{}])[0]
                full += bool(rec.get("events")) and bool(rec.get("lineups"))
            share = round(full * 100 / len(fin))
            K.append(kpi("CDO", "match_detail", "یاری تەواوبوو بە ڕووداو و لاینئەپەوە ٪", share, 90))
            if share < 60:
                S.append(sig("CDO", "match_detail", "warn", "داتای یارییەکان ناتەواوە",
                             f"تەنها {full} لە {len(fin)} یاریی تەواوبوو ڕووداو و لاینئەپیان هەیە. نوێکردنەوەی fixtures?ids بپشکنە."))
        missing = []
        for lid, season in (match_data.LEAGUE_SEASONS or {}).items():
            if lid in ("39", "140", "135", "78", "61"):
                for ep in ("standings", "players/topscorers"):
                    if not match_data.read(ep, {"league": lid, "season": season}):
                        missing.append(f"{lid}:{ep}")
        if missing:
            S.append(sig("CDO", "leaders", "info", "خشتە یان گۆڵکاران هێشتا نەهاتوون", " · ".join(missing[:10])))
    except Exception:
        pass
    # CTO — player/club profiles index
    try:
        import club_pages
        players, teams = club_pages._INDEX["players"], club_pages._INDEX["teams"]
        K.append(kpi("CTO", "profiles", "پرۆفایلی یاریزان", len(players), None))
        age = time.time() - (club_pages._INDEX["at"] or 0)
        if not players or age > 3 * 3600:
            S.append(sig("CTO", "profiles", "warn", "لیستی پرۆفایلی یاریزانان نوێ نابێتەوە",
                         "لینکی ناوی یاریزانان بەبێ ئەم لیستە کار ناکات." if not players else f"دوایین نوێکردنەوە {round(age / 3600, 1)} کاتژمێر لەمەوبەر."))
    except Exception:
        pass
    # CTO — backups must be restorable (OPS-01: daily restore drill)
    try:
        row = c.execute("SELECT value FROM settings WHERE key='backup_check'").fetchone()
        chk = json.loads(row[0]) if row else None
    except (sqlite3.Error, ValueError):
        chk = None
    has_settings = _q(c, "SELECT COUNT(*) FROM sqlite_master WHERE name='settings'") > 0
    if not chk and has_settings and _q(c, "SELECT COUNT(*) FROM sqlite_master WHERE name='users'") > 0 and \
            _q(c, "SELECT COUNT(*) FROM settings WHERE key='backup_check'") == 0 and _q(c, "SELECT COUNT(*) FROM users") > 0:
        S.append(sig("CTO", "backup", "warn", "تاقیکردنەوەی گەڕاندنەوەی Backup هێشتا نەکراوە", "یەکەم Backup ی ڕۆژانە تاقیکردنەوەی گەڕاندنەوە دەکات."))
    elif chk:
        age_h = (now - datetime.fromisoformat(chk["at"].replace("Z", "+00:00"))).total_seconds() / 3600
        K.append(kpi("CTO", "backup", "Backup ی گەڕێنراوە و تاقیکراوە (MB)", chk.get("size_mb", 0), None))
        if not chk.get("ok") or age_h > 36:
            S.append(sig("CTO", "backup", "critical" if not chk.get("ok") else "warn",
                         "Backup نەتوانرا بگەڕێنرێتەوە" if not chk.get("ok") else "Backup ی ڕۆژانە کۆنە",
                         f'فایل {chk.get("file")} · integrity {chk.get("integrity")} · {chk.get("error", "")} · {round(age_h)} کاتژمێر لەمەوبەر'))
    # CTO / CRO / CFO — security monitor (counts only, from the server's security events of the last 24 h)
    try:
        since = (now - timedelta(days=1)).strftime("%Y-%m-%d")
        sec = dict(c.execute("SELECT kind, SUM(n) FROM metric_counts WHERE kind LIKE 'sec_%' AND day>=? GROUP BY kind", (since,)).fetchall())
        if sec or _q(c, "SELECT COUNT(*) FROM sqlite_master WHERE name='metric_counts'"):
            K.append(kpi("CTO", "sec_events", "ڕووداوی ئاسایش (٢٤ کاتژمێر): داواکاری ڕاگیراو، چوونەژوورەوەی هەڵە، …", sum(sec.values()), None, "down"))
        rules = (("sec_ipn_bad_sig", 1, "critical", ("CFO", "CTO"), "پارەدانی ساختە: IPN بە واژووی هەڵە",
                  "داواکارییەک وەک NOWPayments هات بەڵام واژووەکەی هەڵە بوو و ڕەتکرایەوە. ئەگەر دووبارە بوو، IPN Secret بپشکنە."),
                 ("sec_ipn_amount", 1, "critical", ("CFO",), "پارەدان بە بڕی هەڵە",
                  "پارەدانێک بڕەکەی لەگەڵ پلانەکە نەگونجا و Premium نەدرا. لە بەشی پارەدانەکان بیپشکنە."),
                 ("sec_login_fail", 60, "warn", ("CTO", "CRO"), "چوونەژوورەوەی هەڵەی زۆر",
                  "ژمارەیەکی زۆر هەوڵی چوونەژوورەوەی هەڵە (هەوڵی تاقیکردنەوەی وشەی نهێنی). سنووری هەوڵ چالاکە."),
                 ("sec_admin_denied", 5, "warn", ("CTO", "CRO"), "هەوڵی چوونە ناو ئەدمین بێ مۆڵەت",
                  "ئەکاونتی ئاسایی چەند جار داوای بەشی ئەدمینی کرد و ڕەتکرایەوە."),
                 ("sec_tg_auth_fail", 40, "warn", ("CTO",), "چوونەژوورەوەی ساختە لە Mini App",
                  "داتای Telegram ی واژوونەکراو یان بەسەرچوو زۆر هات و ڕەتکرایەوە."),
                 ("sec_rate_limit", 200, "warn", ("CTO",), "داواکاری زۆر لە کەمترین کاتدا",
                  "سنووری داواکاری زۆر جار گەیشت (بۆت یان هێرش). سایتەکە بە سنوورەکان پارێزراوە."))
        for kind, limit, level, roles, title, detail in rules:
            n = sec.get(kind, 0)
            if n >= limit:
                for role in roles:
                    S.append(sig(role, kind, level, title, f"{detail} ({n} جار لە ٢٤ کاتژمێردا)"))
    except Exception:
        pass
    # CPO — follows and push notifications (retention)
    subs = _q(c, "SELECT COUNT(*) FROM push_subs")
    K.append(kpi("CPO", "push", "بەشداربووی ئاگادارکردنەوە (Push)", subs, None))
    sent = _q(c, "SELECT COUNT(*) FROM push_sent WHERE at>=?", (_iso(now - timedelta(days=1)).replace("+00:00", "Z"),))
    K.append(kpi("CPO", "push_sent", "ئاگادارکردنەوەی نێردراو لە ٢٤ کاتژمێردا", sent, None))
    # EDITOR — weekly round reports
    rounds = _q(c, "SELECT COUNT(*) FROM round_reports WHERE published>=?", (_iso(now - timedelta(days=7)).replace("+00:00", "Z"),))
    K.append(kpi("EDITOR", "rounds", "ڕاپۆرتی گەڕ لە ٧ ڕۆژدا", rounds, 5))
    if rounds == 0 and any((m.get("hg") is not None) for m in data.get("past") or []):
        S.append(sig("EDITOR", "rounds", "warn", "هیچ ڕاپۆرتێکی گەڕ بڵاو نەکراوەتەوە", "لە ٧ ڕۆژی ڕابردوودا هیچ گەڕێکی خول ڕاپۆرتی نییە."))
    # CMO — what Google can index
    teams_n = len({str(m.get(k)) for m in [*(data.get("matches") or []), *(data.get("past") or [])] for k in ("hk", "ak")})
    K.append(kpi("CMO", "team_pages", "پەڕەی تیم (sitemap)", teams_n, None))
    try:
        import club_pages
        K.append(kpi("CMO", "player_pages", "پەڕەی یاریزان (sitemap)", sum(1 for p in club_pages._INDEX["players"].values() if p.get("min", 0) >= 90), None))
    except Exception:
        pass
    # CEO — growth phases (average daily visitors of the last 7 days)
    days7 = [(now - timedelta(days=n)).strftime("%Y-%m-%d") for n in range(1, 8)]
    real_days = [d for d in days7 if _q(c, "SELECT COUNT(*) FROM visit_quality WHERE day=? AND js=1", (d,)) > 0]
    if len(real_days) >= 3:          # real visitors (browser-confirmed) once that signal has a few days of data
        avg = round(sum(_q(c, "SELECT COUNT(*) FROM visit_quality WHERE day=? AND js=1", (d,)) for d in real_days) / len(real_days))
    else:
        avg = round(sum(_q(c, "SELECT COUNT(*) FROM visits WHERE day=?", (d,)) for d in days7) / 7)
    phases = (1000, 5000, 10000, 25000, 50000, 100000)
    phase = next((i for i, t in enumerate(phases) if avg < t), len(phases) - 1)
    K.append(kpi("CEO", "phase", f"قۆناغی {phase + 1} — سەردانیکەری ڕۆژانە (تێکڕای ٧ ڕۆژ)", avg, phases[phase]))
    # CMO — which sections and site languages bring visits (7 days)
    since7 = days7[-1]
    for kind, label in (("section", "بەش"), ("site_lang", "زمان")):
        try:
            rows = c.execute("SELECT key,SUM(n) FROM metric_counts WHERE kind=? AND day>=? GROUP BY key ORDER BY SUM(n) DESC LIMIT 5",
                             (kind, since7)).fetchall()
        except sqlite3.Error:
            rows = []
        if rows:
            K.append(kpi("CMO", "top_" + kind, f"باشترین {label} (٧ ڕۆژ): " + " · ".join(f"{k} {n}" for k, n in rows), rows[0][1], None))
    news48 = _q(c, "SELECT COUNT(*) FROM news_reports WHERE status='published' AND updated>=?", (_iso(now - timedelta(hours=48)),))
    K.append(kpi("CMO", "gnews", "هەواڵ لە Google News sitemap (٤٨ کاتژمێر)", news48, 20))
    S3, K3 = _language_and_signup(c, data, now)
    return S + S3, K + K3


NEW_LANGS = ("de", "it", "nl", "ja", "ko", "pl", "sv", "vi", "th", "no")


def _language_and_signup(c, data, now):
    """Added languages, sign-up funnel (invitation card + Google), Google sign-in and sitemap size."""
    S, K = [], []
    week = (now - timedelta(days=7)).strftime("%Y-%m-%d")
    # QA / EDITOR — every added language must be translated (packs: English source -> translation)
    try:
        import lang_pack, re as _re
        low = []
        for lang in lang_pack.EXTRA:
            pk = lang_pack.pack(lang)
            texts = [k for k in pk if _re.search(r"[A-Za-z]{4}", k)]
            same = sum(1 for k in texts if pk.get(k) == k and not _re.fullmatch(r"[A-Z0-9 .&'-]+|Premium|VAR|Bundesliga|La Liga|Serie A|Ligue 1|Premier League|Transfers?|Team|Model|Fan|Disclaimer|Support|Contract|Status|Rating|Report", k))
            share = round(100 - same * 100 / max(1, len(texts)))
            if share < 90:
                low.append(f"{lang} {share}%")
        K.append(kpi("QA", "lang_packs", "زمانی زیادکراو بە وەرگێڕانی تەواو", len(lang_pack.EXTRA) - len(low), len(lang_pack.EXTRA)))
        if low:
            S.append(sig("EDITOR", "lang_packs", "warn", "وەرگێڕانی هەندێک زمان ناتەواوە", "زمان: " + ", ".join(low)))
    except Exception:
        pass
    # CMO — real visits per added language (visits.lang) in the last 7 days
    rows = []
    try:
        rows = c.execute("SELECT lang, COUNT(*) FROM visits WHERE day>=? AND lang IN (%s) GROUP BY lang ORDER BY 2 DESC"
                         % ",".join("?" * len(NEW_LANGS)), (week, *NEW_LANGS)).fetchall() if c else []
    except sqlite3.Error:
        rows = []
    total = sum(n for _, n in rows)
    K.append(kpi("CMO", "new_lang_visits", "سەردانی زمانە نوێکان (٧ ڕۆژ)" + (": " + " · ".join(f"{l} {n}" for l, n in rows[:6]) if rows else ""), total, None))
    # CPO — sign-up funnel: invitation shown -> clicked -> accounts (all, and with Google)
    def mc(kind):
        return _q(c, "SELECT COALESCE(SUM(n),0) FROM metric_counts WHERE kind=? AND day>=?", (kind, week))
    shown, clicked, google = mc("signup_nudge"), mc("signup_nudge_click"), mc("google_signup")
    users7 = _q(c, "SELECT COUNT(*) FROM users WHERE created>=?", ((now - timedelta(days=7)).isoformat(),))
    K.append(kpi("CPO", "signup_nudge", f"کارتی خۆتۆمارکردن (٧ ڕۆژ): پیشاندان {shown} · کلیک {clicked}",
                 round(clicked * 100 / shown, 1) if shown else 0, 5))
    K.append(kpi("CPO", "new_accounts", f"هەژماری نوێ (٧ ڕۆژ) · بە Google: {google}", users7, None))
    if shown >= 200 and clicked * 100 < shown:
        S.append(sig("CPO", "signup_nudge", "warn", "کارتی خۆتۆمارکردن کەم کلیک دەکرێت",
                     f"لە {shown} جار پیشاندان تەنها {clicked} کلیک (کەمتر لە ١٪). دەق یان کاتی پیشاندان تاقی بکەرەوە."))
    # Player Comparison — visits, trending pairs and data coverage (real counts only)
    cmp_views = _q(c, "SELECT COALESCE(SUM(n),0) FROM metric_counts WHERE kind='section' AND key='compare' AND day>=?", (week,))
    K.append(kpi("CMO", "compare_views", "سەردانی Player Comparison (٧ ڕۆژ)", cmp_views, None))
    try:
        top = c.execute("SELECT key, SUM(n) FROM metric_counts WHERE kind='compare_pair' AND day>=? GROUP BY key ORDER BY 2 DESC LIMIT 3",
                        (week,)).fetchall() if c else []
    except sqlite3.Error:
        top = []
    K.append(kpi("CPO", "compare_pairs", "بەراوردە زۆر بینراوەکان: " + (" · ".join(f"{k} ({n})" for k, n in top) if top else "هێشتا نییە"),
                 sum(n for _, n in top), None))
    try:
        import compare
        profiles, _ = compare.data()
        with_season = sum(1 for p in profiles.values() if p.get("season"))
        K.append(kpi("CDO", "compare_data", "یاریزانی خاوەن ئاماری وەرز بۆ بەراورد", with_season, 100))
        K.append(kpi("CDO", "compare_demand", "داواکاریی ئاماری یاریزان لە ڕیزدا (players?id)", len(compare.DEMAND), None))
        pop = compare.popular(limit=40)
        K.append(kpi("EDITOR", "compare_indexed", "بەراوردی ئامادە بۆ Google (sitemap-compare)", len(pop), 10))
        if profiles and with_season < 20:
            S.append(sig("CDO", "compare_data", "warn", "ئاماری وەرز بۆ Player Comparison کەمە",
                         f"تەنها {with_season} یاریزان ئاماری وەرزیان هەیە. topscorers/topassists و players?id بپشکنە."))
    except Exception:
        pass
    # Team Comparison — visits, trending pairs and the data queue
    tv = _q(c, "SELECT COALESCE(SUM(n),0) FROM metric_counts WHERE kind='compare_team' AND day>=?", (week,))
    K.append(kpi("CMO", "team_compare_views", "سەردانی بەراوردی تیم (٧ ڕۆژ)", tv, None))
    try:
        import team_compare
        K.append(kpi("CDO", "team_compare_demand", "داواکاریی داتای تیم لە ڕیزدا", len(team_compare.DEMAND), None))
    except Exception:
        pass
    sv = _q(c, "SELECT COALESCE(SUM(n),0) FROM metric_counts WHERE kind='stats_view' AND day>=?", (week,))
    K.append(kpi("CMO", "stats_views", "سەردانی Advanced Statistics (٧ ڕۆژ)", sv, None))
    hv = _q(c, "SELECT COALESCE(SUM(n),0) FROM metric_counts WHERE kind='history_view' AND day>=?", (week,))
    K.append(kpi("CMO", "history_views", "سەردانی Football History (٧ ڕۆژ)", hv, None))
    qs = _q(c, "SELECT COALESCE(SUM(n),0) FROM metric_counts WHERE kind='quiz_start' AND day>=?", (week,))
    K.append(kpi("CPO", "quiz_starts", "دەستپێکردنی Football Quiz (٧ ڕۆژ)", qs, None))
    # Quiz — finished games, bot-flagged games (QA) and Premium days given as rewards (CFO)
    qd = _q(c, "SELECT COUNT(*) FROM quiz_results WHERE day>=?", (week,))
    qf = _q(c, "SELECT COUNT(*) FROM quiz_results WHERE day>=? AND flagged=1", (week,))
    K.append(kpi("CPO", "quiz_done", "کویزی تەواوکراو (٧ ڕۆژ)", qd, None))
    K.append(kpi("QA", "quiz_flagged", "کویزی گوماناوی (وەڵامی زۆر خێرا، ٧ ڕۆژ)", qf, 0, better="down"))
    if qd >= 10 and qf * 5 >= qd:
        S.append(sig("QA", "quiz_bots", "warn", "زۆر کویزی گوماناوی",
                     f"{qf} لە {qd} کویز وەڵامی زۆر خێرایان هەبوو و XP یان پێ نەدرا. ئەکاونتەکان بپشکنە."))
    qr = _q(c, "SELECT COALESCE(SUM(days),0) FROM quiz_reward_ledger WHERE substr(granted,1,7)=?", (now.strftime("%Y-%m"),))
    K.append(kpi("CFO", "quiz_reward_days", "ڕۆژی Premium وەک خەڵاتی کویز (ئەم مانگە)", qr, None))
    # Friends leagues, league chat, Higher or Lower and Fans' Player of the Week — real counts only
    K.append(kpi("CPO", "leagues_total", "لیگی هاوڕێیان (کۆی گشتی)", _q(c, "SELECT COUNT(*) FROM fan_leagues"), None))
    K.append(kpi("CPO", "leagues_new", "لیگی نوێ (٧ ڕۆژ)", _q(c, "SELECT COUNT(*) FROM fan_leagues WHERE created>=?", (week,)), None))
    K.append(kpi("CPO", "league_joins", "چوونە ناو لیگ (٧ ڕۆژ)", _q(c, "SELECT COUNT(*) FROM fan_league_members WHERE joined>=?", (week,)), None))
    K.append(kpi("CPO", "league_chat_msgs", "نامەی چاتی لیگ (٧ ڕۆژ)", _q(c, "SELECT COUNT(*) FROM fan_league_messages WHERE sent>=?", (week,)), None))
    K.append(kpi("CPO", "hl_games", "یاریی Higher or Lower (٧ ڕۆژ)", _q(c, "SELECT COUNT(*) FROM hl_scores WHERE day>=?", (week,)), None))
    K.append(kpi("CPO", "potw_votes", "دەنگی Player of the Week (٧ ڕۆژ)", _q(c, "SELECT COUNT(*) FROM potw_votes WHERE created>=?", (week,)), None))
    try:
        import tg_stats
        tg = tg_stats.summary(c, now)
        K.append(kpi("CMO", "tg_channel_members", "بەشداربووانی کەناڵی تێلێگرام", tg["channel"]["members"], None))
        K.append(kpi("CMO", "tg_channel_growth", "گەشەی کەناڵی تێلێگرام (٧ ڕۆژ)", tg["channel"]["week"], None))
        K.append(kpi("CPO", "tg_app_wau", "بەکارهێنەری Mini App (٧ ڕۆژ، بێ دووبارە)", tg["app"]["wau"], None))
        K.append(kpi("CPO", "tg_app_mau", "بەکارهێنەری Mini App (٣٠ ڕۆژ، بێ دووبارە)", tg["app"]["mau"], None))
        K.append(kpi("CMO", "tg_site_visits", "سەردانی سایت لە تێلێگرامەوە (٧ ڕۆژ)", tg["app"]["site_visits7"], None))
        top = [k for k, _ in tg["countries"] if k != "??"][:5]
        K.append(kpi("CDO", "tg_top_countries", "وڵاتانی سەرەکیی بەکارهێنەرانی Mini App (٣٠ ڕۆژ): " + (", ".join(top) if top else "هێشتا نییە"),
                     len(top), None))
        try:   # owner's rule: a big five / Champions League day is never an ordinary day on the channel
            import telegram_channel as _tc
            from zoneinfo import ZoneInfo as _Z
            bd = _tc.big_day(data, now)
            local = now.astimezone(_Z("Asia/Baghdad"))
            if bd and local.hour >= 12:
                d = local.strftime("%Y-%m-%d")
                missing = [_tc.PRIORITY[l] for l, ms in bd.items() if any(m.get("hg") is None for m in ms)
                           and not _q(c, "SELECT COUNT(*) FROM tg_posts WHERE key=?", (f"md:{l}:{d}",))]
                K.append(kpi("CMO", "tg_bigday_coverage", "ڕۆژی گەورە: پۆستی MATCHDAY بۆ هەموو خولە گەورەکانی ئەمڕۆ",
                             len(bd) - len(missing), len(bd)))
                if missing:
                    S.append(sig("CMO", "tg_bigday_missing", "bad", "ڕۆژی یاریی گەورە بێ پۆستی MATCHDAY",
                                 "ئەمڕۆ ئەم خولانە یاریان هەیە بەڵام پۆستی MATCHDAY ـیان لە کەناڵ نییە: " + ", ".join(missing)
                                 + ". ڕێسای خاوەن: ڕۆژی ٥ خولە گەورەکە و چامپیۆنزلیگ نابێت وەک ڕۆژی ئاسایی بێت."))
        except Exception:
            pass
        try:   # owner's content plan: every part of the site has its regular place on the channel
            import telegram_channel as _tcp
            plan = _tcp.CONTENT_PLAN
            since7 = (now - timedelta(days=7)).strftime("%Y-%m-%d")
            got = dict(c.execute("SELECT kind, COUNT(*) FROM tg_posts WHERE substr(sent,1,10)>=? GROUP BY kind", (since7,)).fetchall())
            short = [f"{label} ({got.get(k, 0)}/{need})" for k, (label, need) in plan.items() if got.get(k, 0) < need]
            K.append(kpi("CMO", "tg_content_plan", "پلانی ناوەڕۆکی کەناڵ (٧ ڕۆژ): بەشە جێبەجێکراوەکان", len(plan) - len(short), len(plan)))
            if short and got:
                S.append(sig("CMO", "tg_content_gap", "warn", "بەشێکی سایت لە کەناڵدا لەبیرکراوە",
                             "لە ٧ ڕۆژی ڕابردوودا ئەمانە کەمتر لە پلان پۆست کراون: " + "، ".join(short)
                             + ". ڕێسای خاوەن: هیچ بەشێکی سایت نابێت لەبیر بکرێت."))
        except Exception:
            pass
        wk, mem = tg["channel"]["week"], tg["channel"].get("members") or 0
        if wk is not None and wk < 0 and (-wk >= 3 or (mem and -wk * 100 / mem >= 5)):
            S.append(sig("CMO", "tg_channel_drop", "warn", "کەمبوونەوەی بەشداربووانی کەناڵ",
                         f"کەناڵ لە ٧ ڕۆژدا {tg['channel']['week']} بەشداربووی گۆڕاوە. جۆری پۆستەکان و ژمارەیان بپشکنە."))
    except Exception:
        pass
    try:
        import fantasy
        fc = fantasy.counts(c)
        K.append(kpi("CPO", "fantasy_teams", "تیمی Fantasy (کۆی گشتی)", fc["teams"], None))
        K.append(kpi("CPO", "fantasy_new", "تیمی Fantasy ـی نوێ (٧ ڕۆژ)", fc["teams_new"], None))
        K.append(kpi("CPO", "fantasy_transfers", "گواستنەوەی Fantasy (٧ ڕۆژ)", fc["transfers"], None))
        K.append(kpi("CFO", "fantasy_multi", "بەڕێوەبەری Fantasy بە زیاتر لە یەک تیم (Premium)", fc["multi"], None))
        K.append(kpi("CDO", "fantasy_players", "یاریزانی Fantasy (لە داتای ڕاستەقینە)", fc["players"], None))
        late = _q(c, "SELECT COUNT(*) FROM fantasy_fixtures WHERE done=0 AND kickoff<?", ((now - timedelta(hours=12)).isoformat(),))
        K.append(kpi("CTO", "fantasy_unscored", "یاریی Fantasy ـی بێ خاڵ (١٢+ کاتژمێر دوای دەستپێک)", late, 0, better="down"))
        if late:
            S.append(sig("CTO", "fantasy_unscored", "warn", "یاریی Fantasy بێ خاڵ",
                         f"{late} یاری ١٢ کاتژمێر دوای دەستپێک هێشتا خاڵیان نییە. داتای fixtures?id= لە Match Center بپشکنە."))
        if fc["teams"] and not fc["players"]:
            S.append(sig("CTO", "fantasy_pool", "bad", "Fantasy بێ یاریزان", "هیچ یاریزانێک لە داتای players?team= نەدۆزرایەوە."))
    except Exception:
        pass
    mv = _q(c, "SELECT COALESCE(SUM(n),0) FROM metric_counts WHERE kind='market_view' AND day>=?", (week,))
    K.append(kpi("CMO", "market_views", "سەردانی Transfer Market (٧ ڕۆژ)", mv, None))
    # Site search — what visitors look for, and what they cannot find
    try:
        top = c.execute("SELECT key, SUM(n) FROM metric_counts WHERE kind='search_q' AND day>=? GROUP BY key ORDER BY 2 DESC LIMIT 3", (week,)).fetchall()
        top = [(r[0], r[1]) for r in top]
        none = [(r[0], r[1]) for r in c.execute("SELECT key, SUM(n) FROM metric_counts WHERE kind='search_none' AND day>=? GROUP BY key ORDER BY 2 DESC LIMIT 3", (week,)).fetchall()]
        K.append(kpi("CMO", "search_top", "زۆرترین گەڕان (٧ ڕۆژ): " + (" · ".join(f"{k} ({n})" for k, n in top) if top else "هێشتا نییە"),
                     sum(n for _, n in top), None))
        K.append(kpi("EDITOR", "search_none", "گەڕانی بێ ئەنجام (٧ ڕۆژ): " + (" · ".join(f"{k} ({n})" for k, n in none) if none else "هیچ"),
                     sum(n for _, n in none), None, better="down"))
        if none and none[0][1] >= 5:
            S.append(sig("EDITOR", "search_gap", "info", "خەڵک بەدوای شتێکدا دەگەڕێت کە نییە",
                         f"«{none[0][0]}» {none[0][1]} جار گەڕا و هیچ ئەنجامێکی نەبوو. ئەگەر لە داتاکەدا هەیە، پەڕەی بۆ دروست بکە."))
    except Exception:
        pass
    # Global Power Rankings — Power Intelligence (real computed values only)
    try:
        import power
        pd = power.load(c)
        if pd:
            st = power.stats(pd)
            K.append(kpi("CDO", "power_ranked", "Power Rankings: یانەی ڕیزکراو (کۆمەڵەی سەرەکی) / هەموو", st["ranked"], None))
            K.append(kpi("EDITOR", "power_moves", "Power Rankings: بەرزبوو / دابەزیو بەراورد بە هەفتەی پێشوو", st["risers"], None))
            age_h = (now - datetime.fromisoformat(pd["at"])).total_seconds() / 3600
            if age_h > 50:
                S.append(sig("CTO", "power_stale", "info", "Power Rankings نوێ نەکراوەتەوە", f"دوایین هەژمارکردن {int(age_h)} کاتژمێر لەمەوبەر بوو."))
    except Exception:
        pass
    # Wonderkids Center — Talent Intelligence (real computed values only)
    try:
        import wonderkids
        st = wonderkids.stats(wonderkids.data(c))
        K.append(kpi("CDO", "talent_tracked", "Wonderkids: یاریزانی گەنجی بەدواداچوو / ڕیزکراو", st["tracked"], None))
        K.append(kpi("CDO", "talent_ranked", "Wonderkids: ڕیزکراو (≥٤٥٠ خولەک)", st["ranked"], None))
        K.append(kpi("EDITOR", "talent_elite", "Wonderkids: Elite (٩٠+) / Hidden gems", st["elite"], None))
        if st["conf"] is not None:
            K.append(kpi("QA", "talent_conf", "Wonderkids: تێکڕای متمانەی داتا (%)", st["conf"], 70))
    except Exception:
        pass
    # Football Awards — weekly publication from real match data
    try:
        import awards
        awards.migrate(c)
        cur, scored = awards.current(c, now)
        last = c.execute("SELECT week, published FROM award_weeks ORDER BY week DESC LIMIT 1").fetchone()
        K.append(kpi("EDITOR", "awards_week", "خەڵاتەکان: یاریی هەڵسەنگێنراو لەم هەفتەیەدا", scored, None))
        K.append(kpi("CDO", "awards_last", "دوایین هەفتەی بڵاوکراوەی خەڵاتەکان: " + (last[0] if last else "هێشتا نییە"), 1 if last else 0, None))
        prev = awards.week_of(now - timedelta(days=7))
        if awards.week_done(prev, now) and now.astimezone(awards.ZONE).weekday() == 0 and now.astimezone(awards.ZONE).hour >= 12 \
                and not (last and last[0] >= prev):
            n = c.execute("SELECT COUNT(*) FROM award_matches WHERE week=?", (prev,)).fetchone()[0]
            if n:
              S.append(sig("QA", "awards_missing", "info", "خەڵاتەکانی هەفتە بڵاو نەکرانەوە",
                           f"هەفتەی {prev} تەنها {n} یاریی هەڵسەنگێنراوی هەیە (پێویست: {awards.MIN_MATCHES_PUBLISH}) یان پشکنینەکەی سەرنەکەوت."))
    except Exception:
        pass
    # Internal linking — last crawl of our own pages and real click counters
    try:
        import internal_links
        au = internal_links.load(c)
        if au:
            K.append(kpi("CTO", "broken_links", "لینکی ناوخۆیی شکاو (دوایین پشکنین)", au.get("broken_n", 0), 0, better="down"))
            K.append(kpi("CMO", "orphan_pages", "پەڕەی sitemap بێ لینکی ناوخۆیی", au.get("orphans_n", 0), None, better="down"))
            if au.get("broken_n"):
                ex = ", ".join(b["path"] for b in au.get("broken", [])[:3])
                S.append(sig("CTO", "broken_links", "warn", "لینکی ناوخۆیی شکاو دۆزرایەوە", f'{au["broken_n"]} لینک: {ex}'))
        lv = _q(c, "SELECT COALESCE(SUM(n),0) FROM metric_counts WHERE kind='ilink_view' AND day>=?", (week,))
        lc = _q(c, "SELECT COALESCE(SUM(n),0) FROM metric_counts WHERE kind='ilink_click' AND day>=?", (week,))
        K.append(kpi("EDITOR", "ilink_clicks", "کلیکی لینکی ناوخۆیی (٧ ڕۆژ)", lc, None))
        if lv:
            K.append(kpi("EDITOR", "ilink_ctr", "ڕێژەی کلیکی لینکی ناوخۆیی ٪ (٧ ڕۆژ)", round(lc * 100 / lv, 1), None))
    except Exception:
        pass
    acv = _q(c, "SELECT COALESCE(SUM(n),0) FROM metric_counts WHERE kind='analysis_center' AND day>=?", (week,))
    K.append(kpi("EDITOR", "analysis_center_views", "سەردانی ناوەندی شیکردنەوە (٦ جۆر، ٧ ڕۆژ)", acv, None))
    # Smart Analysis Engine — today's plan (only when the server has built one; never estimated here)
    try:
        import analysis_engine
        plan = analysis_engine._STATE.get("plan") or {}
        day = plan.get(now.strftime("%Y-%m-%d"))
        if day:
            K.append(kpi("EDITOR", "analysis_today", "شیکردنەوەی ئەمڕۆ (Smart Analysis Engine)", day["volume"], day["range"][0]))
            K.append(kpi("QA", "analysis_rejected", "شیکردنەوەی ڕەتکراوە لە پشکنینی کوالیتی (ئەمڕۆ)", len(day["rejected"]), None, better="down"))
            if day["fixtures"] and not day["volume"]:
                S.append(sig("CDO", "analysis_empty", "warn", "هیچ شیکردنەوەیەک کوالیتی پێویستی نییە",
                             "داتای مۆدێل یان premium.json بپشکنە؛ شێوازی پێشوو بەکاردێت تا چاک دەبێتەوە."))
    except Exception:
        pass
    # Domestic cups — are their fixtures arriving? (CDO)
    try:
        import config as _cfg
        cups = {str(x[0]) for x in _cfg.LEAGUES if x[0] in (45, 48, 143, 137, 81, 66)}
        names = {x[2] for x in _cfg.LEAGUES if str(x[0]) in cups}
        if data:
            rows = list(data.get("matches", []))
            def _lg(m):
                lg = m.get("league")
                return (str(lg.get("id")), lg.get("name")) if isinstance(lg, dict) else (str(lg), lg)
            n_cup = sum(1 for m in rows if _lg(m)[0] in cups or _lg(m)[1] in names)
            K.append(kpi("CDO", "cup_matches", "یارییە داهاتووەکانی جامە ناوخۆییەکان", n_cup, None))
    except Exception:
        pass
    # CTO — Google sign-in configured, sitemap within Google's 50,000-URL limit
    import os as _os
    K.append(kpi("CTO", "google_signin", "Google Sign-in چالاکە (GOOGLE_CLIENT_ID)", 1 if _os.environ.get("GOOGLE_CLIENT_ID") else 0, None))
    try:
        import seo, league_seo
        urls = (1 + len(seo.fixtures(data)) + len(list(league_seo.grouped(data)))) * len(seo.LANGUAGES)
        K.append(kpi("CTO", "sitemap_urls", "لینکی sitemap.xml (سنووری Google 50,000)", urls, 45000, better="down"))
        if urls > 45000:
            S.append(sig("CTO", "sitemap_urls", "warn", "sitemap.xml نزیکی سنووری Google بووە",
                         f"{urls} لینک بە {len(seo.LANGUAGES)} زمان. پێویستە sitemap دابەش بکرێت بۆ چەند فایلێک."))
    except Exception:
        pass
    return S, K


BRIEF = "گۆڕانکارییەکانی ١٥ی کانوونی یەکەمی ٢٠٢٦"
BRIEF_BODY = {
    "ALL": ("ماڵپەڕ ئێستا ٢٠ زمانی هەیە: ئینگلیزی، عەرەبی، کوردی، ئیسپانی، پورتوگالی، فەرەنسی، تورکی، فارسی، ئیندۆنیزی، هیندی، "
            "ئەڵمانی (de)، ئیتاڵی (it)، هۆڵەندی (nl)، ژاپۆنی (ja)، کۆری (ko)، پۆڵەندی (pl)، سویدی (sv)، ڤێتنامی (vi)، تایلەندی (th)، نەرویجی (no). "
            "هەموو پەڕەکان (سەرەکی، یاری، شیکاری، هەواڵ، تیم، یاریزان، یاریی هاندەران) بەم زمانانەن. "
            "Sign in with Google زیادکراوە (کاتێک خاوەن GOOGLE_CLIENT_ID دادەنێت چالاک دەبێت)؛ هەژماری نوێ هێشتا ڕەزامەندیی مەرجەکانی دەوێت. "
            "کارتی بانگهێشتی خۆتۆمارکردن لە دووەم پەڕەی یاری ڕۆژانە دەردەکەوێت (هیچ ناوەڕۆکێک داناخات). "
            "MLS لە سلایدی سەرەکیدا هەیە و بۆ ئەمریکا/کەنەدا/مەکسیک یەکەمە. ژمارەی نەبوو دروست مەکە."),
    "CEO": "ئامانجی نوێ: گەشەی سەردانیکەری ڕاستەقینە لە بازاڕە نوێکان. ڕاپۆرتی CMO و CPO بەکاربهێنە بۆ بڕیار.",
    "CMO": "KPI ی نوێ: سەردانی زمانە نوێکان (٧ ڕۆژ). بەراوردی بکە بە کلیکی Google بۆ /lang/de، /lang/it، /lang/ja ...",
    "CPO": "KPI ی نوێ: کارتی خۆتۆمارکردن (پیشاندان → کلیک) و هەژماری نوێ بە Google. ئامانج: ڕێژەی کلیک ≥ ٥٪.",
    "CTO": "KPI ی نوێ: Google Sign-in چالاکە؟ و ژمارەی لینکی sitemap.xml (سنوور 45,000).",
    "CCO": "زمانە نوێکان تا خاوەن سیاسەتەکان دووبارە بڵاو نەکاتەوە دەقی ئینگلیزیی پابەندکەر دەبینن. ڕەزامەندیی یاسایی هەرگیز خۆت مەدە.",
    "EDITOR": "وەرگێڕانی هەر زمانێک لە langpacks/{lang}-pack.json دایە. ئەگەر دەقی ئینگلیزی لە پەڕەیەکی زمانی نوێدا بینی، ئاگادار بکەرەوە.",
    "QA": "KPI ی نوێ: ژمارەی زمانە زیادکراوەکان بە وەرگێڕانی تەواو. پەڕەکانی /lang/{lang}/ بپشکنە.",
    "CDO": "MLS (253) لە سلاید و پەڕەی خولدایە؛ تازەیی خشتە و گۆڵکارانی MLS بپشکنە.",
    "BD": "Media Kit ئێستا ژمارەی زمانەکان ڕاستەوخۆ دەژمێرێت؛ بازاڕە نوێکان بۆ هاوبەشی هەڵبسەنگێنە.",
}


BRIEF2 = "Player Comparison — ١٥ی کانوونی یەکەمی ٢٠٢٦"
BRIEF2_BODY = {
    "ALL": ("بەشی نوێ: Player Comparison (Explore YALLA90 لە پەڕەی سەرەکی، لە نێوان All leagues و Free pick of the day). "
            "پەڕەکان: /compare (هەڵبژاردنی دوو یاریزان بە گەڕان) و /compare/{id}-{name}-vs-{id}-{name} بە ٢٠ زمان. "
            "ناوەڕۆک: زانیاری یاریزان (تەمەن، نەتەوە، بەرزی، کێش، یانە، پۆست، ژمارە)، بەراوردی ئامار (کۆی گشتی و بۆ هەر ٩٠ خولەک)، "
            "ڕاداری ئاست، ئاستی ئەم دواییە، شیکاریی خۆکار تەنها لە ژمارەکانەوە، بەراوردە بەناوبانگەکان و هاوبەشکردن. "
            "سەرچاوە: ئاماری وەرزی API-Football (topscorers/topassists/players?id) یان یارییە بەدواداچووەکانی YALLA90؛ "
            "هەردوو یاریزان هەمیشە لەسەر هەمان بنەما بەراورد دەکرێن. ژمارەی نەبوو هەرگیز وەک سفر پیشان نادرێت. "
            "بەهای بازاڕ پیشان نادرێت چونکە سەرچاوەی مۆڵەتدارمان نییە. تەنها بەراوردە بەناوبانگەکان index دەکرێن؛ ئەوانی تر noindex."),
    "CMO": "KPI ی نوێ: سەردانی Player Comparison (٧ ڕۆژ). بەراوردە بەناوبانگەکان لە sitemap-compare.xml دان.",
    "CPO": "KPI ی نوێ: بەراوردە زۆر بینراوەکان — ئەمانە ڕاستەوخۆ دەبنە Trending لە پەڕەکەدا.",
    "CDO": "KPI ی نوێ: یاریزانی خاوەن ئاماری وەرز و ڕیزی داواکاری players?id (زۆرترین ٦٠).",
    "EDITOR": "KPI ی نوێ: ژمارەی بەراوردی ئامادە بۆ Google. دەقی شیکاری لە langpacks/compare.json دایە.",
    "QA": "/compare و /sitemap-compare.xml لە پشکنینی تەندروستیی پەڕەکاندان.",
    "CTO": "/api/compare/search و /compare لە پشکنینی تەندروستیدان.",
    "CEO": "Explore YALLA90 بەشەکان یەک بە یەک زیاد دەکات؛ یەکەمیان Player Comparison ە. بەشەکانی تر دواتر بە فەرمانی خاوەن.",
}
BRIEF3 = "Team Comparison و چوونەژوورەوە — ١٥ی کانوونی یەکەمی ٢٠٢٦"
BRIEF3_BODY = {
    "ALL": ("بەشی نوێ: Team Comparison لە تەنیشت Player Comparison لە Explore YALLA90 (هەردووکیان بەخۆڕایی). "
            "یاسای نوێی خاوەن: هەموو بەشەکانی Explore (ئێستا و داهاتوو) پێویستیان بە چوونەژوورەوەیە. "
            "پەڕەی گشتی تەنها ناسنامە و پرۆفایل پیشان دەدات؛ ئامار، هێڵکاری، ئاست، H2H و شیکاری لە /api/compare/full دێن کە هەژمار دەوێت. "
            "دوای چوونەژوورەوە بەکارهێنەر دەگەڕێتەوە بۆ هەمان بەراورد. "
            "Team Comparison: پرۆفایلی تیم (وڵات، دامەزراندن، یاریگا، گنجایش، ڕاهێنەر، خول، پلە، ژمارە و تەمەنی یاریزانان)، ئاماری وەرز، "
            "ئاماری پێشکەوتوو، ڕاداری هێزی تیم، ڕووبەڕووبوونەوە، ئاستی دوایی، ماڵەوە و دەرەوە، فۆرمەیشنی زۆر بەکارهاتوو، پێکهاتەی تیم، "
            "وەرز بە وەرز، شیکاریی خۆکار، ڕکابەرییە بەناوبانگەکان و هەڵبژاردە نیشتمانییەکان. "
            "نازناوەکان و بەهای بازاڕ پیشان نادرێن چونکە سەرچاوەی مۆڵەتدارمان نییە؛ ژمارەی نەبوو دروست مەکە."),
    "CMO": "KPI ی نوێ: سەردانی بەراوردی تیم. ڕکابەرییە بەناوبانگەکان و هەڵبژاردەکان لە sitemap-compare.xml دان.",
    "CPO": "Explore ئێستا هۆکاری دروستکردنی هەژمارە: هەژماری نوێ و کارتی خۆتۆمارکردن پێکەوە بپێوە.",
    "CDO": "KPI ی نوێ: ڕیزی داواکاریی داتای تیم. ڕکابەرییە بەناوبانگەکان هەر ٦ کاتژمێر جارێک پێشوەختە ئامادە دەکرێن.",
    "CTO": "/api/compare/full بۆ بەکارهێنەری نەچووەژوورەوە 401 دەگەڕێنێتەوە؛ /compare/teams لە پشکنینی تەندروستیدایە.",
}
BRIEF4 = "Advanced Statistics و جامە ناوخۆییەکان — ١٥ی کانوونی یەکەمی ٢٠٢٦"
BRIEF4_BODY = {
    "ALL": ("بەشی نوێ: Advanced Statistics (/stats و /stats/{خول}) کارتی سێیەمی Explore YALLA90 ە (بەخۆڕایی، بە چوونەژوورەوە). "
            "پەڕەی گشتی تەنها کورتەی ٣ گۆڵکاری سەرەوە پیشان دەدات؛ هەموو پلەبەندییەکان لە /api/stats/full دێن کە هەژمار دەوێت. "
            "بەشەکان: یاریزان (هێرش، دروستکردنی هەل، بەرگری، گۆڵپارێز، ڕەفتار، باشترین هەڵسەنگاندن)، تیم (باشترین هێرش و بەرگری، خاڵ بۆ هەر یاری، تۆڕی پاک، ئاستی ٥ یاری)، "
            "خولەکان (گۆڵ بۆ هەر یاری، بردنەوەی ماڵەوە/دەرەوە، Over 2.5، BTTS و بەراوردی خولەکان)، تۆمارەکان و شیکاریی خۆکار. "
            "هەموو ژمارەکان لە یاریی تەواوبووی ڕاستەقینەن؛ xG ی یاریزان و ئاماری مێژوویی پیشان نادرێن چونکە سەرچاوەی تەواومان نییە. "
            "هەروەها جامە ناوخۆییەکان زیادکران: FA Cup، EFL Cup، Copa del Rey، Coppa Italia، DFB Pokal، Coupe de France (مۆدێلی گشتیی جام)."),
    "CMO": "KPI ی نوێ: سەردانی Advanced Statistics. پەڕەکانی /stats بۆ هەموو خولەکان لە sitemap-compare.xml دان.",
    "CDO": "Advanced Statistics پشت بە خشتەی ئەنجامەکان و ئاماری یاریزانان دەبەستێت؛ ئەگەر خولێک بەتاڵ بوو داتاکەی بپشکنە.",
    "CTO": "/api/stats/full بۆ بەکارهێنەری نەچووەژوورەوە 401 دەگەڕێنێتەوە؛ /stats لە پشکنینی تەندروستیدایە.",
}
BRIEF5 = "Football History و سلایدی Explore — ١٥ی کانوونی یەکەمی ٢٠٢٦"
BRIEF5_BODY = {
    "ALL": ("بەشی نوێ: Football History (/history) کاردی چوارەمی Explore YALLA90 ە. Explore ئێستا سلایدە (٤ کاردی هاوقەبارە) و نووسینی Free لابرا. "
            "ناوەڕۆک: براوەکانی جامی جیهانی (1930–2026)، یۆرۆ (1960–2024)، Champions League (1956–2026)، پریمیەر لیگ (1992–2026)، "
            "Ballon d'Or (1956–2026)، زۆرترین نازناو، «لەم ڕۆژەدا» (لە بەرواری یارییە کۆتاییەکانی جامی جیهانی و یۆرۆ)، و هێڵی کاتی تۆپی پێ. "
            "سەرچاوە: لیستەکانی ویکیپیدیا؛ داتاکە فایلێکی بچووکی ٢٢KB ە (history_data.json)، بۆیە هیچ API، ستۆرەج یان خەرجییەکی نییە. "
            "پەڕەی گشتی: زۆرترین نازناو + ٣ دوایین براوە؛ لیستی تەواو لە /api/history/full دێت کە هەژمار دەوێت. "
            "وێنەی یاریزانە ئەفسانەییەکان و جامەکان بەکار نایەن (مافی بڵاوکردنەوە). هیچ ژمارە یان بەروارێکی نەبوو دروست مەکە."),
    "EDITOR": "دوای هەر یارییەکی کۆتایی گەورە (جامی جیهانی، یۆرۆ، Champions League، پریمیەر لیگ) یان Ballon d'Or، history_data.json پێویستی بە نوێکردنەوەیە — ئاگادار بکەرەوە.",
    "CMO": "KPI ی نوێ: سەردانی Football History. پەڕەکانی /history لە sitemap-compare.xml دان؛ «لەم ڕۆژەدا» بۆ سۆشیال میدیا باشە.",
}
BRIEF6 = "Football Quiz — ١٥ی کانوونی یەکەمی ٢٠٢٦"
BRIEF6_BODY = {
    "ALL": ("بەشی نوێ: Football Quiz (/quiz) کاردی پێنجەمی Explore YALLA90 ە. یاریکردن پێویستی بە چوونەژوورەوە هەیە؛ پلەبەندی گشتییە. "
            "جۆرەکان: تەحەددای ڕۆژانە (١٠ پرسیار، بۆ هەمووان یەکسان، ڕۆژی یەک جار)، کلاسیک، و بەپێی بابەت (جامی جیهانی، Champions League، یۆرۆ، پریمیەر لیگ، Ballon d'Or)، "
            "و تەحەددای هاوڕێ (هەمان پرسیار). پرسیارەکان خۆکار لە داتای مێژوویی پشتڕاستکراو (history_data.json) دروست دەکرێن؛ هیچ پرسیارێک دروستکراو نییە و AI ی پارەدار بەکار نایەت. "
            "XP: ئاسان ١٠، مامناوەند ٢٠، قورس ٣٠، +٥ بۆ وەڵامی خێرا؛ تەنها تەحەددای ڕۆژانە + ٣ کویز لە ڕۆژێکدا XP دەدەن، زۆرترین ٤٠٠ XP لە ڕۆژێکدا؛ ڕۆژی بەردەوام +٥ تا +٥٠. "
            "ئاستەکان: Rookie 0، Fan 500، Expert 2,000، Master 5,000، Legend 10,000، GOAT 25,000. "
            "خەڵاتەکان (قورس): پاڵەوانی مانگ (زۆرترین XP + لانیکەم ٢٠ تەحەددای ڕۆژانە + ٢٬٠٠٠ XP) ٧ ڕۆژ Premium؛ گەیشتن بە Legend ٧ ڕۆژ Premium یەک جار. "
            "هەموو خەڵاتێک بە سویچی premium_rewards / quiz_rewards و سنووری مانگانەی هاوبەشی خەڵاتەکان کۆنترۆڵ دەکرێت. "
            "دژەفێڵ: وەڵام لە سێرڤەر دەپشکنرێت، کات لە سێرڤەرە، وەڵامی ڕاست پێش وەڵامدانەوە نانێردرێت، وەڵامی دووبارە ڕەتدەکرێتەوە، "
            "وەڵامی زۆر خێرا (بۆت) XP نادات و نیشانە دەکرێت، سنووری داواکاری هەیە. ئەنجامەکان لە پرۆفایلی بەکارهێنەر دەردەکەون."),
    "CPO": "KPI ی نوێ: دەستپێکردنی کویز و سەردانی پەڕەکە. Football Quiz بۆ گەڕانەوەی ڕۆژانە و دروستکردنی ئەکاونتە.",
    "CFO": "خەڵاتی کویز لە هەمان سنووری مانگانەی ڕۆژانی Premium دایە (premium_rewards_cap)؛ quiz_rewards=0 دەیوەستێنێت.",
    "QA": "پرسیارەکان لە history_data.json دێن؛ ئەگەر ئەو فایلە نوێ کرایەوە، کویزەکان خۆکار نوێ دەبنەوە.",
}
BRIEF7 = "Transfer Market و YALLA90 Value Index — ١٥ی کانوونی یەکەمی ٢٠٢٦"
BRIEF7_BODY = {
    "ALL": ("بەشی نوێ: Transfer Market (/market) کاردی شەشەمی Explore YALLA90 ە (بە چوونەژوورەوە). "
            "١) گواستنەوە: تەنها تۆمارە فەرمییەکانی API-Football ی ئەم وەرزە (لە ١ی حوزەیران ەوە): گرانترین گواستنەوەکان، پەنجەرەی هاوین و زستان، بەخۆڕایی و بە خواستن؛ "
            "خەرجی، داهات و Net Spend ی یانەکان و خولەکان. نرخ وەک ڕاگەیەندراوە؛ تەنها نرخی یۆرۆ کۆ دەکرێتەوە؛ نرخی ئاشکرانەکراو «—». "
            "٢) YALLA90 Value Index: نمرەی ٠–١٠٠ (نەک نرخی بازاڕ): هەڵسەنگاندنی یاری ٤٥٪، گۆڵ+ئەسیست بۆ هەر ٩٠ خولەک بەپێی پۆست ٣٠٪، خولەکی یاری ٢٥٪، "
            "ڕێکخستن بەپێی تەمەن و بەهێزیی خول (Top 5 = 1.0)؛ لانیکەم ٤٥٠ خولەک. فلتەری پۆست و ژێر ٢٣/٢١/١٨، یانەکان بەپێی تێکڕای ١١ باشترین. "
            "بەرزبوونەوە/دابەزینی ٧ ڕۆژ لە وێنەی ڕۆژانەی پێوەرەکە (market_index، ٦٠ ڕۆژ). "
            "یاسا: هیچ بەهای بازاڕێکی یۆرۆ (Transfermarkt) کۆپی یان دروست مەکە؛ Value Index هەمیشە وەک «نمرەی YALLA90» بنووسە، هەرگیز وەک نرخ."),
    "CDO": "Transfer Market پشت بە transfers?team= دەبەستێت (هەر ٣ ڕۆژ). ئەگەر ژمارەی گواستنەوەکان کەم بوو، ڕیزی داواکاری API بپشکنە.",
    "CMO": "KPI ی نوێ: سەردانی Transfer Market. پەڕەی /market لە sitemap-compare.xml دایە؛ گرانترین گواستنەوەکان بۆ سۆشیال میدیا باشن.",
}
BRIEF8 = "Revenue Intelligence لە پانێڵی ئەدمین — ١٥ی کانوونی یەکەمی ٢٠٢٦"
BRIEF8_BODY = {
    "ALL": ("تابی نوێی ئەدمین: «💰 زیرەکی داهات» (/api/admin/revenue، تەنها ئەدمین). سەرچاوەکان: AdSense لە OAuth ی خاوەن، "
            "Premium لە پارەدانە پشتڕاستکراوەکان، خەرجی AI لە ناوەندی کۆمپانیا، خەرجی جێگیر (Railway، API-Football، هیتر) خاوەن دەینووسێت. "
            "داهات بەپێی زمان و بەش تەنها خەمڵاندنە (RPM × بینین) و وا نیشانە کراوە. هیچ ژمارەیەکی دروستکراو نییە؛ بێ سەرچاوە «—»."),
    "CFO": "قازانجی پوخت و ئاگاداری خەرجی لە داهات زیاتر بپشکنە؛ ئەگەر خەرجی جێگیر نەنووسراوە داوا لە خاوەن بکە.",
    "CMO": "وڵات و زمانی RPM بەرز بەکاربهێنە بۆ پلانی ناوەڕۆک؛ هیچ خەرجی ڕیکلام بەبێ ڕەزامەندی خاوەن.",
    "CPO": "تەواوبوونی پارەدان و نوێکردنەوەی پرێمیەم بەدواداچوون بکە.",
    "EDITOR": "بەشی بەهێزترین (بینین) بەکاربهێنە بۆ ئەولەویەتی ناوەڕۆک.",
}
BRIEF9 = "Premium لە بەشەکانی Explore و کارتی Premium لە پرۆفایل — ١٥ی کانوونی یەکەمی ٢٠٢٦"
BRIEF9_BODY = {
    "ALL": ("یاسای نوێ: پەڕەکان بۆ Google کراوەن (پێشبینین)، بەشی تەواو هەژماری دەوێت، و قووڵایی Premium ـە. "
            "Transfer Market: هەژماری بێبەرامبەر ١٠ ی سەرەوەی Value Index دەبینێت؛ Premium لیستی تەواو، ڕیزبەندی یانەکان، فلتەرەکان و بەرزبوونەوە/دابەزینی ٧ ڕۆژ. "
            "Advanced Statistics: گۆڵ، ئەسیست، شووت، پاس و کارت بێبەرامبەرن؛ ئامارەکانی هەر ٩٠ خولەک، بەرگری، گۆڵپارێز، بەراوردی خولەکان و شیکاری Premium ـن. "
            "Team Comparison: ئامار، ڕووبەڕووبوونەوە و یاریزانان بێبەرامبەرن؛ ئاماری پێشکەوتوو، ڕادار، فۆڕم، ماڵەوە و دەرەوە، تاکتیک، مێژووی وەرزەکان و شیکاری Premium ـن. "
            "پرۆفایل: کارتی Premium دۆخی هەژمار پیشان دەدات و دوگمەی کڕینی هەیە. ئەدمینەکان هەموو شتێک دەبینن. "
            "Quiz، History و Player Comparison بێبەرامبەر دەمێننەوە (هەژمار و سەردانی Google دەهێنن)."),
    "CFO": "بەدواداچوونی کاریگەریی ئەم گۆڕانکارییە بکە: پارەدانی سەرکەوتوو و گۆڕینی هەژمار بۆ Premium لە تابی «زیرەکی داهات».",
    "CPO": "سەیری کردنەوەی پلانەکان (premium_open) و تەواوبوونی پارەدان بکە؛ ئەگەر خەڵک کارتی Premium دەبینن بەڵام ناکڕن، پێشنیار بۆ خاوەن بنووسە.",
    "CMO": "لە سۆشیال میدیا ١٠ ی سەرەوەی Value Index بەکاربهێنە و بانگهێشت بکە بۆ بینینی لیستی تەواو بە Premium.",
    "QA": "دڵنیابە کە هەژماری بێبەرامبەر قفڵی Premium دەبینێت و Premium/ئەدمین هەموو بەشەکان دەبینن.",
}
BRIEF10 = "Smart Analysis Engine — ١٥ی کانوونی یەکەمی ٢٠٢٦"
BRIEF10_BODY = {
    "ALL": ("بەشی شیکردنەوە ئێستا بە Smart Analysis Engine بەڕێوە دەچێت (تابی ئەدمین «🧠 زیرەکی شیکردنەوە»). "
            "١) نمرەی گرنگی ١٠٠: پاڵەوانێتی ٢٠، ناوبانگی یانەکان ١٥، داواکاری سەردانیکەران ٢٠ (سەردانی ٢٨ ڕۆژ)، گرنگی ئەنجام لە خشتە ١٥، "
            "Google ١٥ (Search Console)، تەواوی داتا ١٠، توانای داهات ٥. بەشی بێ داتا ٠ وەردەگرێت و نیشانە دەکرێت. "
            "٢) ژمارەی ڕۆژانە بەپێی جۆری ڕۆژ: ئارام ٥–١٠، ئاسایی ١٠–٢٠، پڕ ٢٠–٣٠، چامپیۆنز لیگ ٢٠–٣٠، جامی جیهانی ٢٠–٤٠؛ سنووری خاوەن (سەرەتا ٢٠). "
            "٣) پشکنینی کوالیتی: ژێر ٩٠ یان ڕێژەی هەڵە بڵاو ناکرێتەوە و هۆکارەکەی دەنووسرێت. "
            "٤) فێربوون: ڕاستیی پێشبینی بەپێی خول (٦٠ ڕۆژ) و داواکاری هەر ٣٠ خولەک نوێ دەبنەوە. "
            "٥) دۆزینەوەی بابەت (کێبڕکێی نازناو، دابەزین، زنجیرەی بردنەوە) تەنها پێشنیارە بۆ EDITOR. "
            "شیکردنەوەکان لە مۆدێلەوە دروست دەکرێن و خەرجی AI یان نییە. پێشبینییەکان خۆیان نەگۆڕاون."),
    "EDITOR": "بابەتە دۆزراوەکان لە تابی زیرەکی شیکردنەوە بپشکنە و ئەولەویەت بدە بە یارییە بەرزەکان.",
    "CDO": "ئەگەر شیکردنەوەی زۆر ڕەتکرانەوە بەهۆی فۆڕم/خشتە/ڕووبەڕووبوونەوە، داواکاریی API-Football بپشکنە.",
    "QA": "ژمارەی ڕەتکراوەکان و هۆکارەکانیان هەفتانە بپشکنە.",
    "CMO": "یارییە ٩٠+ ـەکان باشترینن بۆ سۆشیال میدیا.",
}
BRIEF11 = "Analysis Center — قۆناغی دووەمی Smart Analysis Engine — ١٥ی کانوونی یەکەمی ٢٠٢٦"
BRIEF11_BODY = {
    "ALL": ("شەش جۆری نوێی شیکردنەوە زیاد کران بە ٢٠ زمان (/analysis/center): "
            "١) Competition (/analysis/competition/{خول}): کێبڕکێی نازناو، چوار پلەی یەکەم، دابەزین، خشتەی فۆڕم. "
            "٢) Team (/analysis/team/{تیم}): خاڵی بەهێز/لاواز بەپێی پلەی هێرش و بەرگری، ماڵەوە و دەرەوە، فۆڕم. "
            "٣) Tactical (/analysis/tactics/{تیم}): فۆرمەیشن و شێواز تەنها لە ئاماری تیمی API-Football؛ بێ داتا پەڕە دروست ناکرێت. "
            "٤) Player (/analysis/player/{یاریزان}): هەر ٩٠ خولەک و ڕێژەی بەراورد بە یاریزانانی هەمان خول و پۆست (لانیکەم ٢٧٠ خولەک). "
            "٥) Transfer (/analysis/transfers/{خول}): هاتن، ڕۆیشتن، بە خواستن، بەخۆڕایی، چالاکترین یانەکان و Value Index. "
            "٦) Statistical (/analysis/stats/{خول}): گۆڵ، سوودی ماڵەوە، BTTS و ٢.٥ بەراورد لە نێوان خولەکاندا (لانیکەم ٢٠ یاری). "
            "پوختە بۆ هەمووان و Google ـە؛ شیکردنەوەی تەواو هەژماری دەوێت. هەموو ڕستەیەک لە داتای ڕاستەقینەوە حیساب دەکرێت؛ خەرجی AI نییە. "
            "Competition/Stats/Transfers لە sitemap-compare.xml دان. پەڕەی /analysis ئێستا لینکی شەش جۆرەکەی لە سەرەوەیە."),
    "EDITOR": "بابەتە دۆزراوەکانی Smart Analysis Engine ڕاستەوخۆ بە Competition Analysis دەبەسترێنەوە؛ بۆ سۆشیال میدیا بەکاریان بهێنە.",
    "CMO": "KPI ی نوێ: سەردانی ناوەندی شیکردنەوە. Competition و Transfer Analysis باشترینن بۆ Google.",
    "CDO": "ئەگەر Tactical Analysis بۆ تیمێک 404 بوو، ئاماری تیمەکە (teams/statistics) لە ڕیزی API ـدا نییە.",
    "QA": "دڵنیابە پوختە بێ چوونەژوورەوە دەردەکەوێت و تەواوەکەی تەنها بە هەژمار.",
}
BRIEF12 = "Internal Linking — ١٥ی کانوونی یەکەمی ٢٠٢٦"
BRIEF12_BODY = {
    "ALL": ("سیستەمی لینکی ناوخۆیی زیاد کرا (تابی ئەدمین «🔗 لینکی ناوخۆیی»): "
            "١) Topic Cluster: پەڕەی هەر یانەیەک کارتی «هەموو شتێک دەربارەی …» ی هەیە: شیکردنەوەی تیم، تاکتیک (تەنها ئەگەر داتا هەبێت)، خول، ئاماری پێشکەوتوو، گواستنەوە، بەراورد لەگەڵ ڕکابەری داهاتوو، Value Index و کویز. پەڕەی یاریزانیش هەمان شت. "
            "٢) لینکی خۆکار: یەکەم جار ناوی یانە/یاریزان/خول لە هەواڵی یاری، گواستنەوە و دۆزینەوەکانی شیکردنەوە دەبێتە لینک؛ زۆرترین ٦ بۆ هەر وتارێک، تەنها بۆ پەڕەی هەبوو، هەرگیز بۆ خودی پەڕەکە. "
            "٣) پێوانی کلیک: بینین و کلیک بەپێی جۆری لینک (text/hub/related/nav)، بێ ناسنامەی کەس؛ کارتەکان بەپێی زۆرترین کلیکی ٢٨ ڕۆژ ڕیز دەکرێن. "
            "٤) پشکنینی ڕۆژانە: سێرڤەر تا ٢٥٠ پەڕە و ١٢٠٠ لینک دەپشکنێت؛ لینکی شکاو و پەڕەی بێ لینک لە ئەدمین. هیچ AI و خەرجییەکی نییە."),
    "CTO": "لینکی شکاو = ٠ ئامانجە. ئەگەر ئاگاداری هات، سەرچاوەی لینکەکە (from) بپشکنە.",
    "CMO": "پەڕە گرنگە بێ لینکەکان (orphan) بخەرە ناو کارتی پەیوەندیدار یان پەڕەی ناوەندی.",
    "EDITOR": "CTR ی لینکەکان هەفتانە ببینە؛ ئەو جۆرانەی زۆرترین کلیکیان هەیە لە ناوەڕۆکی نوێدا بەکاربهێنە.",
    "QA": "دڵنیابە لینکی خۆکار زیاتر لە ٦ نییە و هیچیان بۆ پەڕەی 404 ناچن.",
}
BRIEF13 = "شوێنی ڕیکلامی AdSense — ١٥ی کانوونی یەکەمی ٢٠٢٦"
BRIEF13_BODY = {
    "ALL": ("کێشە چاک کرا: ڕیکلام پێشتر تەنها لە پەڕەی سەرەکی و پەڕەی یارییەکان بار دەبوو؛ ئێستا لە هەموو پەڕەکانی تریش (شیکردنەوە، هەواڵ، گواستنەوە، یانەکان، Explore) "
            "چالاکە، بە هەمان یاسا: تەنها کاتێک سیاسەتی تایبەتمەندی AdSense ئاشکرا بکات. "
            "شوێنە دیاریکراوەکان: هەواڵی یاری و گواستنەوە (دوای پەرەگرافی دووەم)، شیکردنەوەی یاری (کۆتایی، تەنها بێبەرامبەر و پێداچوونەوە)، "
            "ناوەندی شیکردنەوە (ناوەڕاستی شیکردنەوەی تەواو + کۆتایی پەڕە)، پەڕەی یانە (نێوان بەشەکان). "
            "یاسا: هەرگیز لە سەرەتای پەڕە و تەنیشت دوگمەکان نا؛ زۆرترین ٣ بۆ هەر پەڕەیەک؛ بارکردن کاتی نزیکبوونەوە؛ شوێن پێشتر دەگیرێت؛ "
            "نیشانەی «ڕیکلام» بە زمانی پەڕەکە؛ Premium بێ ڕیکلام. هەر شوێنێک تەنها کاتێک دەردەکەوێت کە خاوەن ID ی یەکەی AdSense ی لە تابی «زیرەکی داهات» بنووسێت."),
    "CFO": "دوای زیادکردنی ID ـەکان، RPM و داهات بەپێی بەش لە تابی «زیرەکی داهات» هەفتانە بەراورد بکە.",
    "CMO": "ئەگەر کاتی مانەوە یان پەڕە بۆ هەر سەردانیکەرێک دابەزی، ڕاپۆرت بکە پێش زیادکردنی ڕیکلامی زیاتر.",
    "QA": "دڵنیابە هیچ ڕیکلامێک لە ئەدمین، یاسایی، کویز، پارەدان یان قفڵی چوونەژوورەوەدا نییە.",
}
BRIEF14 = "گەڕانی پەڕەی سەرەکی — ١٥ی کانوونی یەکەمی ٢٠٢٦"
BRIEF14_BODY = {
    "ALL": ("گەڕان زیاد کرا لە ژێر خولەکانی پەڕەی سەرەکی: یاریزان، یانە و خول (بە ٢٠ زمان). هەر ئەنجامێک ڕاستەوخۆ پەڕەی خۆی دەکاتەوە، "
            "کە کارتی «هەموو شتێک دەربارەی …» و لینکی ناوخۆیی هەیە. تەنها پەڕەی هەبوو پیشان دەدرێت. "
            "ئەوەی خەڵک بەدوایدا دەگەڕێت دەژمێردرێت (تەنها دەقی گەڕانەکە، بێ زانیاری کەس): تابی «🔗 لینکی ناوخۆیی» "
            "زۆرترین گەڕان و گەڕانی بێ ئەنجام پیشان دەدات. خەرجی نییە: لیستەکە لە بیرگەی سێرڤەرە و هەر ١٠ خولەک نوێ دەبێتەوە."),
    "CMO": "زۆرترین گەڕانەکان بەکاربهێنە بۆ بابەتی سۆشیال میدیا و SEO.",
    "EDITOR": "گەڕانی بێ ئەنجام = ناوەڕۆکی ون. هەفتانە بیپشکنە.",
    "CTO": "ئەگەر /api/search خاو بوو، قەبارەی لیستەکە و کاتی وەڵام بپشکنە.",
}
BRIEF15 = "خەڵاتەکانی تۆپی پێی YALLA90 — ١٦ی کانوونی یەکەمی ٢٠٢٦"
BRIEF15_BODY = {
    "CEO": "بەشی نوێی Awards (/awards) یەکەم کارتی Explore ـە: پێکهاتە، ڕاهێنەر و یاریزانانی هەفتە، هەموو دووشەممەیەک لە داتای ڕاستەقینە.",
    "EDITOR": "هەر ٣٠ خولەک یاریی تەواوبوو هەڵدەسەنگێنرێت؛ هەفتە دووشەممە بڵاو دەکرێتەوە ئەگەر ≥١٠ یاری و پشکنین سەرکەوتوو بێت. KPI: awards_week.",
    "QA": "پشکنین: ١١ یاریزانی جیاواز، نمرە ٠–١٠، یاری ≥١٠. ئەگەر دووشەممە نیوەڕۆ بڵاو نەبوو، ئاگادارکردنەوەی awards_missing.",
    "CDO": "داتا: fixtures?id (ڕیتینگ، ئامار، لاین-ئەپ و ڕاهێنەر) + پێشبینییەکانی خۆمان بۆ «چاوەڕوانی». هیچ خەمڵاندنێک نییە؛ وێنەی یاریزان بەکار نایەت.",
    "CMO": "هەر هەفتەیەک پەڕەی تایبەتی هەیە (/awards/2026-W51) و لە sitemap-compare.xml دایە؛ ناوی یاریزان و یانەکان لینکی ناوخۆیین.",
}
BRIEF16 = "ناوەندی Wonderkids — ١٦ی کانوونی یەکەمی ٢٠٢٦"
BRIEF16_BODY = {
    "CEO": "بەشی نوێ /wonderkids لە Explore لە نێوان Advanced Statistics و Football History: یاریزانانی ١٦–٢٣ ساڵ بەپێی YALLA90 Talent Index.",
    "CDO": "داتا: players (تەمەن، نەتەوە، ئاماری وەرز) + هەڵسەنگاندنی یارییەکان. بەشی بێ داتا لادەبرێت و کێشەکان ڕێک دەخرێنەوە؛ «متمانەی داتا» پیشان دەدرێت. نرخی بازاڕ بەکار نایەت.",
    "QA": "ڕیزبەندیی فەرمی ≥٤٥٠ خولەک؛ کەمتر = لیستی چاودێری. هیچ ژمارەیەکی خەمڵێنراو نییە؛ ڕۆژی لەدایکبوونی خوار ١٨ پیشان نادرێت.",
    "EDITOR": "Young Player of the Week لە Awards ـەوە دێت (هەمان بزوێنەر)؛ وێنەی هەفتانە بۆ گەشەکردن پاشەکەوت دەکرێت.",
    "CMO": "پەڕەکان: top-100، u17–u23، hidden-gems، پۆستەکان، و خول/وڵات کە ≥١٠ یاریزانیان هەیە؛ هەموویان لە sitemap دان.",
}
BRIEF17 = "Global Power Rankings — ١٦ی کانوونی یەکەمی ٢٠٢٦"
BRIEF17_BODY = {
    "CEO": "بەشی نوێ /power-rankings دوای Awards لە Explore: بەهێزترین یانەکان بەپێی YALLA90 Power Index (model v1).",
    "CDO": "داتا: ئەنجامی پاشەکەوتکراوی ٣ وەرز (هیچ داواکاری API ی نوێ نییە). Elo + ٧ بەش لە ٣٦٥ ڕۆژ؛ خولەکانی ئەوروپا بە UEFA و جامە ناوخۆییەکان بەیەکەوە بەستراون.",
    "QA": "خولێک کە یاریی لەگەڵ خولەکانی تر نییە (ئاسیا، ئەمریکا، ئەفریقا لە داتاکەماندا) تەنها لە ناو خۆیدا ڕیز دەکرێت. ڕیزبەندیی هەڵبژاردە نیشتمانییەکان و Top 500 داتایان بەس نییە.",
    "EDITOR": "هەموو ڕۆژێک نوێ دەبێتەوە؛ وێنەی هەفتانە بۆ جووڵە (▲▼) و ئەرشیف پاشەکەوت دەکرێت. کارتی Power لە پەڕەی یانە و Team Comparison ـیشدایە.",
}
BRIEF18 = "کارتی شەیر، دیسک و یاریی ڕاستەوخۆ — ١٦–١٧ی کانوونی یەکەمی ٢٠٢٦"
BRIEF18_BODY = {
    "ALL": ("کارتی شەیری نوێ بۆ Awards (هەر خولێک بە ناو و هەفتەی ڕاستەقینەی خول، نەک ISO week)، Power Rankings و Wonderkids (post 4:5 و story 9:16، JPEG). "
            "کارتی یاری هەموو گۆڵکەرەکان پیشان دەدات (گۆڵی سێیەم ون نابێت). کارتی Full Time ی نوێ: ئەنجام، گۆڵکەران و پێشبینیی ئێمە ✓/✗. "
            "دیسک: کارتەکان دەبوونە هۆی پڕبوونی ٥GB و هەڵەی 500؛ ئێستا storage_guard کارتی کۆن دەسڕێتەوە (سنوور ٣٠٠MB)، WAL checkpoint دەکات، و بۆتی AI/وێنە ڕێگەیان پێ نادرێت کارت دروست بکەن. "
            "یاریی ڕاستەوخۆ: هەموو ٢.٥ خولەک زانیاریی تەواوی یاریە ڕاستەوخۆکان (گۆڵ، پێکهاتە، ئامار) بە یەک داواکاری بۆ هەر ٢٠ یاری نوێ دەبێتەوە، "
            "تەنانەت دوای پڕبوونی پاشەکەوتی پێشبینی (تا ٥٠٠ داواکاری دەمێنێت)."),
    "CTO": "ئەگەر لۆگی «match live pass: … nothing refreshed» دەرکەوت، کۆتای API (quota) بپشکنە. بەکارهێنانی دیسک لە ژێر ٧٠٪ بهێڵە.",
    "QA": "دوای هەر یارییەکی گەورە پشکنە: ژمارەی گۆڵەکانی بەشی Summary = ئەنجام، و پێکهاتە لە کاتی یاریدا دەردەکەوێت.",
    "CDO": "کۆتای API: یاریی ڕاستەوخۆ پێش هەموو کارێکی تر؛ squad_jobs بۆ ٩ خولی گەورە (Wonderkids) هەر ٥ ڕۆژ.",
}
BRIEF19 = "تۆمارکردن، Google، AdSense و ڕووکار — ١٦ی کانوونی یەکەمی ٢٠٢٦"
BRIEF19_BODY = {
    "ALL": ("User Conversion Intelligence لە Company metrics: سەردانکەری ڕاستەقینە، فۆرمی کراوە/نێردراو، هۆکاری هەڵەکان، بەپێی ئامێر/زمان/پەڕە، و ئەکاونتی نوێ بەپێی سەرچاوە "
            "(telegram، google، facebook، ڕاستەوخۆ — بێ کووکی). Google Sign-in چالاکە (GOOGLE_CLIENT_ID). سەردانکەری نوێ ڕاستەوخۆ فۆرمی تۆمارکردن دەبینێت و دوای چوونەژوورەوە دەگەڕێتەوە پەڕەکەی خۆی. "
            "AdSense: ڕیکلام بۆ کوردی و فارسی لادرا (زمانی پشتگیرینەکراو لای Google)؛ ئەکاونتەکە لە پشکنیندایە. وێنەی پێشبینینی فەیسبووک (og-image) نوێ کرا. "
            "پەڕەی About نوێ کرایەوە؛ Leaderboard دیزاینی نوێی هەیە؛ دوگمەی «Join us on Telegram» لە فووتەری هەموو پەڕەکان. "
            "پۆستی ئۆتۆماتیکی فەیسبووک/ئینستاگرام/تیکتۆک ڕاگیراوە (CORPORATE_SOCIAL_PUBLISH=0) تا خاوەن داوا بکات."),
    "CPO": "ڕێژەی open→submit و هۆکارەکانی هەڵە هەفتانە بپشکنە؛ ئەگەر pw_short یان consent_missing زۆر بوو، پێشنیاری چاککردن بنووسە.",
    "CFO": "ڕیکلام تەنها بۆ زمانە پشتگیریکراوەکان؛ دوای پەسەندکردنی AdSense، ID ی یەکەکان لە تابی «زیرەکی داهات» دابنێ.",
    "CMO": "پۆستی ئۆتۆماتیکی سۆشیال میدیا ڕاگیراوە — تەنها پێشنیار بنووسە، هیچ بڵاو مەکەرەوە.",
}
BRIEF20 = "چەناڵی تەلەگرام — ١٦–١٧ی کانوونی یەکەمی ٢٠٢٦"
BRIEF20_BODY = {
    "ALL": ("چەناڵی @YALLA90Global بە ئینگلیزی خۆکارانە پۆست دەکات (هەموو پۆستێک کارد + تێکست + لینک + Fan Predictions/Live Discussion + «Top Fan Predictors win free Premium»): "
            "پێشبینیی بەیانی ١٠:٠٠، شیکردنەوەی فری ١–٤ کاتژمێر پێش یاری، Premium teaser بۆ یاریی گەورە (بێ پێشبینی)، پێکهاتە، دەستپێک، گۆڵ و نیوەی یەکەم (یاریی گەورە)، "
            "Full Time، ڕاپۆرتی یاری، ئەنجامی هەموو پێشبینییەکان ٢٣:٣٠ (✓ و ✗ پێکەوە)، گواستنەوەی فەرمی، کویزی ڕۆژانە (poll) ١٦:٠٠، مێژوو ١٣:٠٠، بەراوردی یاریزان ١٨:٠٠، "
            "باشترین گۆڵکەران (چوارشەممە/شەممە)، Awards (دووشەممە)، Power (سێشەممە)، Wonderkids (هەینی)، ڕیکۆردی هەفتانە و ٣ هاندەری یەکەم (یەکشەممە). "
            "سنوور ٧٠ پۆست/ڕۆژ (گۆڵ ٢٥). هەموو لینکەکان utm_source=telegram&utm_content=<جۆر>. هیچ پۆستێک دووبارە نابێتەوە (tg_posts). "
            "Telegram Intelligence لە Company metrics: ئەندامان، گەشە، پۆست بەپێی جۆر، کلیک بەپێی جۆر، سەردان و ئەکاونتی نوێ لە تەلەگرامەوە."),
    "CMO": "هەفتانە «باشترین جۆری پۆست» (کلیک بۆ هەر پۆستێک) بخوێنەوە و پێشنیاری گۆڕینی کات یان ژمارە بکە. ئەگەر ئەندامان کەم بوونەوە، ئاگادار بکەرەوە.",
    "EDITOR": "پۆستەکان تەنها لە داتای ڕاستەقینە دروست دەبن؛ هەڵەیەک لە کارتێکدا ببینیت، وەک کێشە تۆماری بکە (key ی پۆستەکە بنووسە).",
    "CTO": "کلیلەکان: TELEGRAM_CHANNEL_BOT_TOKEN (لای خاوەن)، TELEGRAM_CHANNEL_ID، TELEGRAM_CHANNEL_POSTS=1 (کوژاندنەوە = 0)، TELEGRAM_MINIAPP=1.",
}
BRIEF21 = "YALLA90 Mini App لە تەلەگرام — ١٧ی کانوونی یەکەمی ٢٠٢٦"
BRIEF21_BODY = {
    "ALL": ("Mini App لە /tg (بۆتی YALLA90 Official Bot: دوگمەی مینیو و Open App؛ دوگمەی «🎮 Predict & Quiz in Telegram» لەسەر پۆستەکانی چەناڵ). "
            "بەشەکان: Today (ئەرکی ڕۆژانە، پێشبینیی فری بە ڕێژە و پێشبینیی YALLA90، یاری ڕاستەوخۆ و داهاتوو)، Explore (Awards، Power، Wonderkids، ڕاپۆرت، گواستنەوە)، "
            "Quiz (هەمان لاپەڕە و بزوێنەری سایتەکە)، Ranking (سەکۆ)، Profile (Premium، ئاگادارکردنەوە). Fan prediction وەک سایتەکە: 1·X·2 یان ئەنجامی ورد. "
            "چوونەژوورەوە بە تەلەگرام (initData پشتڕاست دەکرێتەوە) بە ڕەزامەندی و وڵات وەک سایتەکە؛ ئەکاونتی کۆنیش دەبەسترێتەوە. ٢٠ زمان، خۆکار بەپێی زمانی تەلەگرام. "
            "Premium و پەڕە قووڵەکان لە Safari/Chrome دەکرێنەوە بە کۆدی یەکجاری ٣ خولەکی (بەکارهێنەر چووەتە ژوورەوە) — لە ناو ئەپەکە نە ڕیکلام هەیە نە پارەدان (یاسای Telegram Stars). "
            "پەڕەی «Add to Home Screen» لە کاتی کردنەوە (٣ ڕۆژ جارێک ئەگەر «ئێستا نا»). ئاگادارکردنەوە بە ڕەزامەندی: ئەنجامی پێشبینی و بیرخستنەوەی Streak (٢٠:٠٠–٢٢:٠٠)، زۆرترین ٤ نامە/ڕۆژ."),
    "CPO": "ڕێژەکان بپشکنە: open → signup → pick → quiz → premium click → handoff؛ و promo_show → promo_add.",
    "CMO": "ئەپەکە باشترین ڕێگای هێنانی ئەندامی چالاکە؛ لە پۆستەکاندا بانگهێشتی بۆ Fan Predictions بکە.",
    "CFO": "داهات لە ئەپەکەوە ناڕاستەوخۆیە: handoff بۆ Premium و پەڕەکانی سایت (AdSense). Telegram Stars بەکار نایەت.",
    "QA": "پشکنین: هیچ ژمارەیەکی ساختە نییە؛ پێشبینیی Premium لە ئەپ و چەناڵ ئاشکرا ناکرێت؛ چوونەژوورەوەی تەلەگرام ڕەزامەندی دەخوازێت.",
    "CTO": "ئەگەر sign-in شکستی هێنا: TELEGRAM_CHANNEL_BOT_TOKEN هەمان بۆتی Mini App ـە؛ Same-Origin Restriction چالاکە.",
}
BRIEF22 = "لیگی هاوڕێیان + چاککردنەوەی Search Console — ١٧ی کانوونی یەکەمی ٢٠٢٦"
BRIEF22_BODY = {
    "ALL": ("لیگی هاوڕێیان (Friends leagues): هەر ئەندامێک دەتوانێت تا ٥ لیگی تایبەت دروست بکات (زۆرترین ٥٠ ئەندام، هەر کەسێک تا ٢٠ لیگ). "
            "لینکی بانگهێشت: yalla90.app/leagues/CODE و لە تەلەگرام t.me/<bot>?startapp=lg_CODE (ڕاستەوخۆ پەڕەی چوونەناوە دەکاتەوە). "
            "خاڵەکان تەنها لە fan_points ـی فەرمی دێن، بۆ ئەو یاریانەی دوای دروستکردنی لیگەکە کراون — هیچ ژمارەیەک دروست ناکرێت (ڕێژەی ڕاستی بێ پێشبینی «—»). "
            "ناو بەپێی تایبەتمەندیی ئەندام: username ـی گشتی یان «Fan #TAG». پەڕەکان noindex ـن. لە Mini App لە بەشی Ranking، لە سایت /leagues و لینکێک لە Leaderboard. ٢٠ زمان. "
            "هەروەها: ناوی ئاستەکانی کوییز بە ٢٠ زمان؛ Search Console: tactics و یاری کۆن و تیپە دەرچووەکان 301 دەدەن لە جیاتی 404، لینکی یاسایی ?v= 301، "
            "Validate fix بۆ 404 و 5xx دەستی پێکرد. 5xx لە کاتی deploy (volume) چەند چرکەیەکە: deploy ـەکان کۆ بکەرەوە."),
    "CMO": "لیگی هاوڕێیان بەهێزترین ڕێگای گەشەی خۆڕسکە: لە پۆستەکانی تەلەگرام بانگەشەی «Create a league with your friends» بکە.",
    "CPO": "بپشکنە: tg_app league_new → league_share → league_join؛ ژمارەی لیگ و ئەندامی چالاک بە هەفتە.",
    "QA": "پشکنین: ئەندامی دەرەوە تەنها ناو و ژمارەی ئەندام دەبینێت (نە خشتە)؛ خاوەن بڕوات لیگەکە دەسڕێتەوە؛ ناوی لینکدار ڕەت دەکرێتەوە.",
    "CTO": "خشتەکان: fan_leagues و fan_league_members. API: /api/leagues. deploy ـەکان کەم بکەرەوە چونکە هەر deploy چەند چرکە 502 دەدات.",
}

BRIEF23 = "Higher or Lower + یاریزانی هەفتەی هاندەران — ١٧ی کانوونی یەکەمی ٢٠٢٦"
BRIEF23_BODY = {
    "ALL": ("Higher or Lower: یاریی «زیاتر یان کەمتر» بە ئاماری ڕاستەقینەی وەرز (گۆڵ، پاسی گۆڵ، یاری) لە API-Football؛ بەهای شاراوە هەرگیز پێش وەڵام نانێردرێت. "
            "لە سایت /higher-lower (لەگەڵ ڕیزبەندیی هەفتانە و هەموو کات)، لە Mini App لە تابی Quiz. زۆرترین ٦٠ یاری لە ڕۆژێکدا. "
            "یاریزانی هەفتەی هاندەران: دەنگدان لە نێوان ٥ یاریزانی سەرەوەی دوایین Awards ـی بڵاوکراوە؛ هەر ئەکاونتێک یەک دەنگ لە هەفتەیەکدا؛ "
            "ڕێژەکان تەنها دوای دەنگدان دەردەکەون. لە سایت لە سەرەوەی لاپەڕەی Awards، لە Mini App لە تابی Ranking. "
            "لیگی هاوڕێیانیش ئێستا لە لاپەڕەی Profile دەردەکەوێت. هەموو ٢٠ زمان. Mini App: گفتوگۆ تەنها پێشبینینە، نووسین لە سایتە."),
    "CMO": "پۆستی هەفتانە: «Vote for the Fans' Player of the Week» و «Can you beat a streak of 10 in Higher or Lower?» بە لینکی سایت.",
    "CPO": "بپشکنە: hl_start ← hl_over، potw_vote، و چەند کەس لە Mini Appـەوە دێنە سایت (room_open، handoff).",
    "QA": "پشکنین: یاریزانی دەرەوەی ٥ کاندیدەکە ڕەت دەکرێتەوە؛ دەنگی دووەم ڕەت دەکرێتەوە؛ Higher or Lower بەبێ داتا «no_data» دەڵێت، هیچ ژمارەیەک دروست ناکات.",
}

BRIEF24 = "یاسای نوێی خەڵاتەکان + لیگی گشتی + VIP لە چات — ١٧ی کانوونی یەکەمی ٢٠٢٦"
BRIEF24_BODY = {
    "ALL": ("خاوەنی سایت خەڵاتەکانی قورستر کرد: یەکەمی Fan Prediction ی هەفتە دەبێت لانیکەم ٢٠ پێشبینیی یەکلاکراوەی هەبێت (پێشتر ٣)، "
            "یەکەمی مانگ لانیکەم ٧٠ (پێشتر ١٠). کوییز: پاڵەوانی مانگ ٥٬٠٠٠ XP و ٢٥ تەحەدای ڕۆژانە (پێشتر ٢٬٠٠٠ و ٢٠)؛ خەڵاتی یەکجاری لە ٢٥٬٠٠٠ XP (پێشتر ١٠٬٠٠٠). "
            "بانگهێشت: ٥ هاوڕێ کە هەریەکە ١٠ پێشبینی بکات (پێشتر ٣ × ٣). سنووری گشتیی ١٢٠ ڕۆژی Premium لە مانگێکدا وەک خۆیەتی. "
            "لیگ: یەک لیگ فرییە؛ لیگی دووەم تا پێنجەم تەنها بۆ Premium (دوگمەی Premium سایتەکە دەکاتەوە، هیچ پارەدانێک لە Mini App نییە). "
            "لیگی گشتی: خاوەن هەڵدەبژێرێت گشتی بێت یان تایبەت؛ گشتییەکان لە لیستی «دۆزینەوەی لیگ» دەردەکەون؛ تایبەتەکان بە لینک یان کۆدی ٨ پیتی. "
            "چات: نامەی ئەندامانی Premium بە بڵقی زێڕین و ناوی زێڕین دەردەکەون (لەگەڵ 👑 VIP)."),
    "CFO": "خەڵاتی قورستر = ڕۆژی Premium ـی بێبەرامبەری کەمتر. چاودێری بکە: league_premium (کلیک لە دوگمەی Premium ی لیگ) و گۆڕانی فرۆشتن.",
    "CMO": "لە پۆستەکاندا مەرجی نوێ بە ڕوونی بڵێ (٢٠ پێشبینی لە هەفتەیەکدا بۆ خەڵات). بانگەشەی لیگی گشتی بکە.",
    "QA": "ناوی لیگی گشتی بۆ هەمووان دیارە: ئەگەر ناوێکی نەشیاو بینرا، خاوەن دەتوانێت بیگۆڕێت بۆ تایبەت؛ ڕاپۆرت بکە.",
}

BRIEF25 = "لاپەڕەی تەواوی لیگ + ڕیزبەندی لیگەکان — ١٧ی کانوونی یەکەمی ٢٠٢٦"
BRIEF25_BODY = {
    "ALL": ("هەر لیگێک ئێستا ٥ تابی هەیە (لە سایت و Mini App): خشتە، چات، پێشبینی، ئەنجامەکان، دەنگدان. "
            "چاتی لیگ تەنها بۆ ئەندامانە: تا ٣٠٠ پیت، نامەیەک لە ٥ چرکەدا، زۆرترین ٢٠٠ لە ڕۆژێکدا، تەنها لینکی yalla90.app ڕێگەپێدراوە (هەموو لینکێکی تر و ئیمەیڵ ڕەت دەکرێتەوە)، "
            "نامەکان دوای ٣٠ ڕۆژ دەسڕێنەوە؛ خاوەنی لیگ دەتوانێت هەر نامەیەک بسڕێتەوە. ئاگاداری: لیستی وشە خراپەکانی گفتوگۆ هێشتا دانەنراوە، بۆیە فلتەری وشە تەنها کاتێک کار دەکات کە ئەو لیستە دابنرێت. "
            "پێشبینی: یارییەکانی داهاتوو و کلیک بۆ پێشبینیی فەرمی (هەمان خاڵ). ئەنجامەکان: ئەنجامی کۆتایی ڕاستەقینەی ٣٦ کاتژمێری ڕابردوو. "
            "دەنگدان: هەمان دەنگدانی یاریزانی هەفتە، لەگەڵ ڕێژەی دەنگی ئەندامانی ئەم لیگە. "
            "ڕیزبەندی لیگەکان: تەنها لیگی گشتی بە ٣+ ئەندام، بەپێی تێکڕای خاڵ بۆ هەر ئەندامێک لەم هەفتەیەدا (نەک ژمارەی ئەندام)، پاشان تێکڕای ئەنجامی ورد."),
    "QA": "پشکنین: ئەندامی دەرەوە ناتوانێت چات بخوێنێتەوە یان بنووسێت؛ لینکی دەرەکی ڕەت دەکرێتەوە؛ لیگی گەورە بە تێکڕای کەمتر لە خوار لیگی بچووکی باشترە.",
    "CTO": "لیستی وشە بۆ moderation دابنێ (effective_policy) بۆ ئەوەی فلتەری وشە لە چاتی لیگ و گفتوگۆی یاری کار بکات.",
}

BRIEF26 = "چاتی لیگ بە شێوەی WhatsApp + چالاکی ئەندامان + سنووری لیگ — ١٧ی کانوونی یەکەمی ٢٠٢٦"
BRIEF26_BODY = {
    "ALL": ("چاتی لیگ ئێستا وەک WhatsApp ـە (بڵقی سەوز بۆ خۆت، ناوی ڕەنگاوڕەنگ، کات لە ناو بڵق، جیاکەرەوەی ڕۆژ). "
            "چالاکی ئەندامان (پێشبینی و دەنگدان) وەک کارتی کورت لە چاتدا دەردەکەون: یەک کارت بۆ هەر یارییەک و یەک بۆ دەنگدانی هەفتە؛ "
            "پێشبینییەکان تا دەستپێکی یاری شاراوەن. ئەمە بە بنەڕەت کوژاوەیە و تەنها خاوەنی لیگ دەتوانێت چالاکی بکات. "
            "هەروەها: ئەکاونتی فری تەنها دەتوانێت ئەندامی ٢ لیگ بێت (Premium تا ٢٠)؛ لیستی بنەڕەتی وشە خراپەکان بە ٢٠ زمان بۆ چات و ناوی لیگ؛ "
            "ژمارەی لیگەکان لە پرۆفایل؛ کارتی «ڕیزبەندی لیگەکان» لە ژێر Top fans لە سەرەکی."),
    "CMO": "ئەمە باشترین تایبەتمەندییە بۆ بانگەشە: «Create your league, chat like WhatsApp, see who predicted what».",
    "CFO": "سنووری ٢ لیگ بۆ فری هۆکارێکی نوێی Premium ـە؛ league_premium بپشکنە.",
}

BRIEF27 = "پرۆفایلی نوێ + چالاکی لەسەر ناو + شوێنی کاردەکان — ١٧ی کانوونی یەکەمی ٢٠٢٦"
BRIEF27_BODY = {
    "ALL": ("پرۆفایلی گشتیی هاندەران (/fan-profile/ناو) نوێ دیزاین کرا: بەشی سەرەوە (وێنە، ئاست، VIP، وڵات، ئەندامە لە)، "
            "خاڵ/پێشبینی/ڕێژەی ڕاستی، کارتی پێشبینی (ئەنجامی ورد، نازناوی هەفتانە و مانگانە)، کارتی چالاکی "
            "(ژمارەی دەنگدان بۆ یاریزانی هەفتە، XP ی کوییز، ژمارەی لیگ، باشترین زنجیرەی Higher or Lower) و نیشانەکان. هەموو ژمارەکان ڕاستەقینەن. "
            "لە چاتی لیگ: کارتی کورتکراوە لابرا؛ لە جیاتی ئەوە ژمارەی پێشبینی و دەنگدانی ئەندام لەو ڕۆژەدا لە تەنیشت ناوەکەی دەردەکەوێت "
            "(بۆ نموونە 🎯 8 · ⭐ 1)، تەنها ئەگەر خاوەنی لیگ چالاکی کردبێت. "
            "لە سەرەکی: کاردی Top fans this week و League ranking گوازرانەوە بۆ ژێر Discover YALLA90."),
}

BRIEF28 = "YALLA90 Fantasy (بەشی نوێی گەورە) — ١٧ی کانوونی یەکەمی ٢٠٢٦"
BRIEF28_BODY = {
    "ALL": ("بەشی نوێ: YALLA90 Fantasy بۆ پێنج خولە گەورەکە (Premier League، La Liga، Serie A، Bundesliga، Ligue 1). "
            "هەموو شتێک ڕاستەقینەیە: یاریزان و یانە و پۆست و ئاماری وەرز لە API-Football (players?team=)، خاڵەکان لە ئاماری کۆتایی یاری (fixtures?id=). "
            "تیم: ١٥ یاریزان (٢ گۆڵپارێز، ٥ بەرگری، ٥ ناوەڕاست، ٣ هێرش)، بودجە 100M، زۆرترین ٣ یاریزان لە یەک یانە. "
            "گەڕ (Gameweek) = هەفتەی ڕۆژژمێری (سێشەممە ← دووشەممە UTC)؛ Deadline یەک کاتژمێر پێش یەکەم یاریی خولەکە لەو هەفتەیەدا. "
            "خاڵ: یاریکردن ١/٢، گۆڵ ١٠/٦/٥/٤، ئەسیست ٣، Clean Sheet ٤/٤/١، هەر ٣ ڕزگارکردن ١، پێناڵتی ٥/−٢، زەرد −١، سوور −٣، گۆڵ لە خۆ −٢، هەر ٢ گۆڵی لێدراو −١؛ "
            "بۆنەس ٣/٢/١ بۆ سێ باشترین هەڵسەنگاندنی یارییەکە. کاپتن ×٢. هەر هەفتە ١ گواستنەوەی بەخۆڕایی (تا ٥ کۆدەبێتەوە)، زیادە −٤. "
            "ئامرازەکان: Wildcard (٢ جار)، Triple Captain و Bench Boost (یەک جار) لە وەرزێکدا. نرخەکان بەپێی کڕین و فرۆشتنی بەڕێوەبەرانی YALLA90 دەجووڵێن (±0.1M، زۆرترین 0.3M لە هەفتەیەکدا). "
            "بەخۆڕایی: یەک تیم لە خولێکی دڵخواز. Premium: یەک تیم لە هەر پێنج خولەکە + خاڵی چاوەڕوانکراو (xP) لە مۆدێلی خۆمان (تەنها خوێندنەوە، مۆدێلی پێشبینی دەستکاری ناکرێت). "
            "ئەگەر Premium تەواو بوو، تیمە زیادەکان ڕادەگیرێن (نە دەسڕێنەوە نە خاڵ دەهێنن). براوەی مانگی هەر خولێک ٧ ڕۆژ Premium (ئەکاونت ١٤+ ڕۆژ، ٢+ گەڕ؛ یەکسانبوون = هیچ). "
            "شوێنەکان: سایت /fantasy، لاپەڕەی گشتیی تیم /fantasy/t/<id> لەگەڵ کاردی شەیر، Home (کاردی پلەبەندیی Fantasy)، Profile (تیمەکانم + شەیری پرۆفایل)، "
            "Leaderboard (کارد)، لیگی هاوڕێیان (تابی Fantasy + شەیری تیم لە چات وەک کارد)، Mini App (کاردی سەرەوەی تابی Ranking، start_param=fy). هەموو ٢٠ زمان. "
            "لە Mini App هیچ پارەدانێک نییە؛ دوگمەی Premium سایتەکە دەکاتەوە."),
    "CEO": "Fantasy دەبێتە هۆکاری گەڕانەوەی هەفتانە؛ ئامانجی سەرەتا: ٥٠٠ تیم لە مانگی یەکەم، و ڕێژەی گۆڕینی Free بۆ Premium لە ڕێگەی Fantasy ـەوە بپێوە.",
    "CMO": "پۆستی هەفتانە: «Team of the Week» و «Deadline in 24h» بە لینکی /fantasy؛ کاردی تیمەکان (/share/fantasy/<id>.png) بۆ شەیرکردن. هیچ ژمارەیەک دروست مەکە.",
    "CPO": "KPI: fantasy_teams، fantasy_new، fantasy_transfers، و ڕووداوەکانی fantasy_* (new، save، transfer، chip، share، chat، premium).",
    "CTO": ("خشتەکان: fantasy_players، fantasy_teams، fantasy_squad، fantasy_picks، fantasy_transfers، fantasy_chips، fantasy_gws، fantasy_fixtures، fantasy_points، fantasy_scores، fantasy_prices. "
            "هەر ٣٠ خولەک fantasy.tick دەڕوات (Deadline، خاڵ، نرخ، خەڵات). ئەگەر یارییەکی کۆتاییهاتوو ١٢+ کاتژمێر خاڵی نەبوو، داتای Match Center بپشکنە."),
    "CFO": "خەڵاتی Fantasy (٧ ڕۆژ بۆ هەر خولێک لە مانگێکدا) لەناو هەمان سنووری ١٢٠ ڕۆژی مانگانەیە و سویچی fantasy_rewards هەیە.",
    "QA": "پشکنین: یارییەکی تەواونەبوو خاڵ وەرناگرێت؛ دوای Deadline تیم ناگۆڕێت؛ تیمی دووەم بەبێ Premium ڕەت دەکرێتەوە؛ هیچ یاریزانێک بەبێ ئاماری ڕاستەقینە زیاد ناکرێت.",
}

BRIEF29 = "داتای تێلێگرام لە داشبۆرد (کەناڵ + Mini App) — ١٧ی کانوونی یەکەمی ٢٠٢٦"
BRIEF29_BODY = {
    "ALL": ("تابی نوێی «📣 تەلەگرام» لە داشبۆردی ئەدمین: ژمارەی بەشداربووانی کەناڵ (ڕۆژانە لە Bot API، گەشەی ٧ و ٣٠ ڕۆژ)، "
            "بەکارهێنەری Mini App بێ دووبارە (ڕۆژانە، ٧ ڕۆژ، ٣٠ ڕۆژ)، سەرچاوەی کردنەوە (دوگمەی بۆت، پۆستی کەناڵ، Fantasy، بانگهێشتی لیگ)، "
            "وڵات بەپێی IP ـی پەیوەندی (نەزانراو وەک نەزانراو دەمێنێتەوە)، وڵاتی ئەکاونت، زمانی تێلێگرام، سەردانی سایت لە تێلێگرامەوە. "
            "Bot API بینینی پۆستەکان (views) نادات، بۆیە هیچ ژمارەیەکی بینین دروست مەکە. کەناڵ ئێستا پۆستێکی pin کراوی هەیە کە Mini App دەکاتەوە، "
            "و لە ژێر هەموو پۆستێکدا دوگمەی «Open the YALLA90 App» هەیە."),
    "CMO": "KPI: tg_channel_members، tg_channel_growth، tg_site_visits. ئامانج: گەشەی هەفتانەی کەناڵ و گۆڕینی بەشداربوو بۆ بەکارهێنەری Mini App.",
    "CPO": "KPI: tg_app_wau، tg_app_mau. بەراوردی سەرچاوەکان بکە: کام جۆری پۆست زیاتر خەڵک دەهێنێتە ناو ئەپ.",
    "CDO": "KPI: tg_top_countries — بۆ هەڵبژاردنی زمان و کاتی پۆستەکان بەکاری بهێنە.",
}

BRIEF30 = "ڕێسای خاوەن: ڕۆژی ٥ خولە گەورەکە و چامپیۆنزلیگ — ١٨ی کانوونی یەکەمی ٢٠٢٦"
BRIEF30_BODY = {
    "ALL": ("ئەو ڕۆژانەی پریمیەرلیگ، لالیگا، سێریا ئا، بوندسلیگا، لیگ ١ یان چامپیۆنزلیگ یاریان هەیە، نابێت وەک ڕۆژی ئاسایی بن. "
            "کەناڵی تێلێگرام لەو ڕۆژانەدا: پۆستێکی «MATCHDAY» بۆ هەر خولێک لە ١٠:٠٠ی بەغدا بە هەموو یارییەکان و کاتەکانیان؛ "
            "لاینئەپ، دەستپێک، گۆڵ، نیوەی یاری و ئەنجامی کۆتایی بۆ هەموو یارییەکانی ئەو خولانە (نەک تەنها یانە گەورەکان)؛ "
            "کاتێک هەموو یارییەکانی خولێک تەواو دەبن پۆستی «ALL RESULTS» لەگەڵ ✓/✕ ی پێشبینییەکانمان. "
            "سنووری پۆستی ڕۆژانە لەو ڕۆژانەدا بەرزترە (١٣٠) و هەواڵ و گواستنەوە کەمتر دەبن تا جێ بۆ یارییەکان بمێنێتەوە."),
    "CMO": "KPI: tg_bigday_coverage — ئەگەر لە ١٢:٠٠ دوای بەغدا پۆستی MATCHDAY ـی خولێک نەبوو، ئاگاداری tg_bigday_missing دەردەچێت.",
    "EDITOR": "ناوەڕۆکی ئەو ڕۆژانە دەبێت هەمووی دەربارەی یارییەکانی ئەو خولانە بێت؛ پێشنیارەکانت بۆ ئەو ڕۆژانە ئامادە بکە.",
}
BRIEF31 = "ڕێسای خاوەن: پلانی ناوەڕۆکی کەناڵ — هیچ بەشێکی سایت لەبیر ناکرێت — ١٨ی کانوونی یەکەمی ٢٠٢٦"
BRIEF31_BODY = {
    "ALL": ("کەناڵی تێلێگرام هەموو بەشەکانی YALLA90 بە پرۆفیشناڵی پیشان دەدات تا بەشداربووان سایتەکە بکەنەوە و سوودەکەی بزانن: "
            "ڕۆژانە: پێشبینییەکانی ئەمڕۆ (گرنگی بۆ ئەو خولانەی جەماوەری پێشبینی و گرەوی زۆرە)، کوییز (پرسیاری ڕاستەوخۆ)، Fantasy، Premium، "
            "و بەراوردی دوو یاریزانی هەمان پۆزیشن کە هەردووکیان سەرەکین (پۆزیشن و خول هەموو ڕۆژێک دەگۆڕێن). "
            "هەفتانە: Awards (دووشەممە)، Global Power Rankings (سێشەممە)، Wonderkids (سێشەممە: Top 5، هەینی: پۆستی گشتی)، "
            "بەراوردی یانە (چوارشەممە و یەکشەممە: دوو یەکەمی خولێک)، و «PREMIUM PICK CAME TRUE» (سێشەممە، پێنجشەممە، شەممە): "
            "پێشبینییەکی Premium ـی ڕاستدەرچوو بە هەمان ژمارەکانی پێش یاری — هیچ پێشبینییەکی داهاتوو ئاشکرا ناکرێت. "
            "دوای تەواوبوونی هەر گەڕێکی ٥ خولە گەورەکە و قۆناغی لیگی چامپیۆنزلیگ، یۆروپالیگ و کۆنفرانسلیگ: پۆستی «COMPLETE» "
            "بە خشتە، باشترین گۆڵکاران و ئەسیستکاران و لینکی ڕاپۆرتی گەڕەکە، خشتە و ناوەندی ئامار. "
            "هەموو ژمارەکان ڕاستەقینەن؛ ئەگەر ئامار نەبوو، ئەو بەشە پیشان نادرێت."),
    "CMO": "KPI: tg_content_plan — ئەگەر بەشێک لە ٧ ڕۆژدا کەمتر لە پلان پۆست کرابوو، ئاگاداری tg_content_gap دەردەچێت.",
    "EDITOR": "پێشنیار بکە بۆ باشترکردنی دەق و کاتی ئەم پۆستانە؛ بڕیاری کۆتایی لای خاوەنە.",
}
BRIEFS = ((BRIEF, BRIEF_BODY), (BRIEF2, BRIEF2_BODY), (BRIEF3, BRIEF3_BODY), (BRIEF4, BRIEF4_BODY), (BRIEF5, BRIEF5_BODY), (BRIEF6, BRIEF6_BODY), (BRIEF7, BRIEF7_BODY), (BRIEF8, BRIEF8_BODY), (BRIEF9, BRIEF9_BODY), (BRIEF10, BRIEF10_BODY), (BRIEF11, BRIEF11_BODY), (BRIEF12, BRIEF12_BODY), (BRIEF13, BRIEF13_BODY), (BRIEF14, BRIEF14_BODY), (BRIEF15, BRIEF15_BODY), (BRIEF16, BRIEF16_BODY), (BRIEF17, BRIEF17_BODY), (BRIEF18, BRIEF18_BODY), (BRIEF19, BRIEF19_BODY), (BRIEF20, BRIEF20_BODY), (BRIEF21, BRIEF21_BODY), (BRIEF22, BRIEF22_BODY), (BRIEF23, BRIEF23_BODY), (BRIEF24, BRIEF24_BODY), (BRIEF25, BRIEF25_BODY), (BRIEF26, BRIEF26_BODY), (BRIEF27, BRIEF27_BODY), (BRIEF28, BRIEF28_BODY), (BRIEF29, BRIEF29_BODY), (BRIEF30, BRIEF30_BODY), (BRIEF31, BRIEF31_BODY))


def brief(store):
    """Write the change briefing once into every manager's memory (read by every AI task through core.context)."""
    import learning
    wrote = False
    for title, body in BRIEFS:
        try:
            with store.open() as db:
                done = db.execute("SELECT 1 FROM memory WHERE title=? LIMIT 1", (learning.PREFIX + title,)).fetchone()
        except Exception:
            done = None
        if done:
            continue
        for role in ROLES:
            text = "\n".join(x for x in (body.get("ALL", ""), body.get(role, "")) if x)
            if text:
                learning.remember(store, role, title, text)
        wrote = True
    return wrote


def _remember(db, role, kind, title, body):
    from corporate import core
    if allowed(role, "memory"):
        core.memory(db, {"kind": kind, "role": role, "title": title[:180], "body": body[:4000]}, f"{role} (V2)")


def _task(db, role, title, objective, ok=True):
    from corporate import core
    if not allowed(role, "task"):
        return None
    t = core.create_task(db, {"role": role, "title": title, "objective": objective[:1400]}, f"{role} (V2)",
                         occurrence="v2:" + sha256((title + objective).encode()).hexdigest()[:20])
    db.execute("UPDATE tasks SET state=?,updated=? WHERE id=?", ("completed" if ok else "failed", core.stamp(), t))
    return t


def media_kit(c, now):
    lang = c.execute("SELECT lang, COUNT(*) FROM visits WHERE day>=? AND lang IS NOT NULL GROUP BY lang ORDER BY 2 DESC LIMIT 5",
                     ((now - timedelta(days=30)).strftime("%Y-%m-%d"),)).fetchall() if c else []
    v30 = _q(c, "SELECT COUNT(*) FROM visits WHERE day>=?", ((now - timedelta(days=30)).strftime("%Y-%m-%d"),))
    pv = _q(c, "SELECT COALESCE(SUM(n),0) FROM pageviews WHERE day>=?", ((now - timedelta(days=30)).strftime("%Y-%m-%d"),))
    members = _q(c, "SELECT COUNT(*) FROM users")
    prem = _q(c, "SELECT COUNT(*) FROM users WHERE premium_until>?", (now.isoformat(),))
    return (f"YALLA90 Media Kit · {now:%Y-%m-%d}\nسەردانیکەری ٣٠ ڕۆژ: {v30}\nپەڕەی بینراو ٣٠ ڕۆژ: {pv}\nئەندام: {members} (Premium: {prem})\n"
            "زمانە سەرەکییەکان: " + ", ".join(f"{l} {n}" for l, n in lang) + "\n١٠ زمان · پێشبینی، شیکاری، هەواڵ، گواستنەوە")


def score(signals, kpis, failed):
    crit = sum(s["level"] == "critical" for s in signals)
    warn = sum(s["level"] == "warn" for s in signals)
    hit = [k for k in kpis if k["target"] is not None and k["value"] is not None]
    good = sum((k["value"] >= k["target"]) if k["better"] == "up" else (k["value"] <= k["target"]) for k in hit)
    value = 100 - 30 * crit - 12 * warn - min(20, 5 * failed) + (5 if hit and good == len(hit) else 0)
    detail = {"critical": crit, "warn": warn, "kpis_on_target": f"{good}/{len(hit)}", "failed_tasks": failed}
    return max(0, min(100, value)), detail


def run(c, store, data, ctx=None, now=None):
    """One V2 pass. c: site database; store: Corporate Centre store."""
    from corporate import core
    ctx = ctx or {}
    now = now or datetime.now(timezone.utc)
    t0 = time.time()
    try:
        brief(store)
    except Exception:
        pass
    with store.open() as db:
        ensure(db)
        signals, kpis = monitors(c, db, data or {}, ctx, now)
    today, stamp = now.strftime("%Y-%m-%d"), _iso(now)
    opened, closed, alerts = [], [], []
    import learning
    ai_ok = learning.ai_allowed(store)
    ai_left = max(0, learning.DAILY_AI_TASKS - learning.ai_tasks_today(store, now)) if ai_ok else 0
    lessons = {r: learning.lessons(store, r, 5) for r in ROLES} if ai_ok else {}
    with store.open() as db, core.atomic(db):
        ensure(db)
        current = {s["key"]: s for s in signals}
        before = {r["key"]: dict(r) for r in db.execute("SELECT * FROM mgr_signals WHERE resolved IS NULL")}
        for key, s in current.items():
            if key in before:
                db.execute("UPDATE mgr_signals SET level=?,title=?,detail=?,last_seen=? WHERE key=? AND resolved IS NULL",
                           (s["level"], s["title"], s["detail"], stamp, key))
            else:
                db.execute("INSERT OR REPLACE INTO mgr_signals(key,role,level,title,detail,first_seen,last_seen) VALUES(?,?,?,?,?,?,?)",
                           (key, s["role"], s["level"], s["title"], s["detail"], stamp, stamp))
                opened.append(s)
                if s["level"] in ("warn", "critical") and allowed(s["role"], "alert"):
                    alerts.append(s)
                    _task(db, s["role"], "V2 · " + s["title"], s["detail"], ok=True)
                    if ai_left > 0:
                        # the manager's AI analyses the new problem with its data report and its own lessons
                        ai_left -= 1
                        t = core.create_task(db, {"role": s["role"], "title": "V2 AI · " + s["title"], "mode": "assisted",
                                                  "priority": "high" if s["level"] == "critical" else "normal",
                                                  "objective": (f'کێشە: {s["title"]}\n{s["detail"]}\n\n'
                                                                "هۆکاری ڕاستەقینە بدۆزەرەوە لە داتاکانی ڕاپۆرتەکەت (ژمارەی نەبوو دانەنێیت)، "
                                                                "پاشان ٣ هەنگاوی ڕوون پێشنیار بکە کە بە داتا دەپێورێن. "
                                                                "ئەگەر وانەیەکی پێشووت هەیە کە پەیوەندیی هەیە، بەکاری بهێنە:\n"
                                                                + (lessons.get(s["role"]) or "هێشتا وانە نییە."))[:1400]},
                                             f'{s["role"]} (V2 AI)', occurrence="v2ai:" + sha256((s["key"] + today).encode()).hexdigest()[:20])
                        db.execute("UPDATE tasks SET state='queued' WHERE id=? AND state='pending'", (t,))
        for key, row in before.items():
            if key not in current:
                db.execute("UPDATE mgr_signals SET resolved=? WHERE key=?", (stamp, key))
                closed.append(row)
                _remember(db, row["role"], "decision", "V2 · چارەسەر بوو: " + row["title"],
                          f'{row["detail"]}\nدەستیپێکرد {row["first_seen"]} · کۆتایی هات {stamp}')
                if row.get("incident"):
                    db.execute("UPDATE mgr_incidents SET closed=? WHERE id=? AND closed IS NULL", (stamp, row["incident"]))
        # collaboration: a new critical signal opens an incident with the related managers' findings
        for s in opened:
            if s["level"] != "critical":
                continue
            team = next((roles for prefix, roles in PLAYBOOKS.items() if s["key"].startswith(prefix)), ("CTO", "COO"))
            findings = {}
            for role in team:
                mine = [x for x in signals if x["role"] == role and x["level"] in ("warn", "critical")]
                findings[role] = [f'{x["title"]}: {x["detail"]}' for x in mine] or ["لە بەشی من هیچ کێشەیەک نەدۆزرایەوە."]
                _task(db, role, "V2 · لێکۆڵینەوە: " + s["title"], "\n".join(findings[role]))
            causes = [r for r, f in findings.items() if not f[0].startswith("لە بەشی من")]
            conclusion = (("هۆکاری ئەگەری لە ناوەوە: " + ", ".join(causes) + ". سەرەتا ئەمانە چارەسەر بکرێن.") if causes else
                          "هیچ هۆکارێکی ناوخۆیی نەدۆزرایەوە: ئەگەری هەیە هۆکارەکە دەرەکی بێت (Google، وەرز، ڕکابەر). CMO چاودێری بەردەوام بکات.")
            ident = sha256((s["key"] + stamp).encode()).hexdigest()[:16]
            db.execute("INSERT INTO mgr_incidents VALUES(?,?,?,?,?,?,?,?)",
                       (ident, s["key"], s["title"], stamp, None, json.dumps([s["role"], *team]), json.dumps(findings, ensure_ascii=False), conclusion))
            db.execute("UPDATE mgr_signals SET incident=? WHERE key=?", (ident, s["key"]))
            _task(db, "CEO", "V2 · بڕیاری ڕووداو: " + s["title"], conclusion)
            _remember(db, "CEO", "incident", "V2 · ڕووداو: " + s["title"], s["detail"] + "\n" + conclusion)
        # KPIs and self-evaluation
        for k in kpis:
            db.execute("INSERT OR REPLACE INTO mgr_kpis VALUES(?,?,?,?,?,?,?)",
                       (today, k["role"], k["key"], k["label"], k["value"], k["target"], k["better"]))
        scores = {}
        for role in ROLES:
            failed = _q(db, "SELECT COUNT(*) FROM tasks WHERE role=? AND state='failed' AND updated>=?", (role, _iso(now - timedelta(hours=24))))
            mine = [s for s in signals if s["role"] == role]
            if role == "CEO":
                mine = [s for s in signals if s["level"] == "critical"]
            value, detail = score(mine, [k for k in kpis if k["role"] == role], failed)
            scores[role] = value
            db.execute("INSERT OR REPLACE INTO mgr_scores VALUES(?,?,?,?)", (today, role, value, json.dumps(detail)))
        # once a day: CEO review and BD's media kit (Mondays)
        if not db.execute("SELECT 1 FROM memory WHERE title=?", (f"V2 · پێداچوونەوەی ڕۆژانەی CEO · {today}",)).fetchone():
            weak = sorted(scores.items(), key=lambda kv: kv[1])[:3]
            body = (f"نمرەی گشتیی کۆمپانیا: {round(sum(scores.values()) / len(scores))}/100\n"
                    f"کێشە کراوەکان: {sum(s['level'] == 'critical' for s in signals)} گرنگ · {sum(s['level'] == 'warn' for s in signals)} ئاگاداری\n"
                    "پێویستیان بە یارمەتی هەیە: " + ", ".join(f"{r} ({v})" for r, v in weak))
            _remember(db, "CEO", "report", f"V2 · پێداچوونەوەی ڕۆژانەی CEO · {today}", body)
            if now.weekday() == 0:
                _remember(db, "BD", "report", f"V2 · Media Kit · {today}", media_kit(c, now))
        db.execute("INSERT OR REPLACE INTO mgr_runs VALUES(?,?,?,?)", (stamp, len(signals) + len(kpis),
                                                                    len(current), round(time.time() - t0, 2)))
        db.execute("DELETE FROM mgr_runs WHERE at<?", (_iso(now - timedelta(days=7)),))
    return {"signals": len(signals), "opened": len(opened), "closed": len(closed), "alerts": alerts, "scores": scores}


def check_pages(base, paths, timeout=8):
    """QA: fetch the main pages from the running server itself."""
    out = {}
    for p in paths:
        try:
            req = urllib.request.Request(base + p, headers={"User-Agent": "YALLA90-QA/1"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out[p] = r.status
        except urllib.error.HTTPError as e:
            out[p] = e.code
        except Exception:
            out[p] = 0
    return out


def report(store, now=None):
    """Everything the admin shows for V2."""
    from corporate import daily
    now = now or datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")
    with store.open() as db:
        ensure(db)
        sigs = [dict(r) for r in db.execute("SELECT * FROM mgr_signals WHERE resolved IS NULL ORDER BY last_seen DESC")]
        resolved = [dict(r) for r in db.execute("SELECT * FROM mgr_signals WHERE resolved IS NOT NULL ORDER BY resolved DESC LIMIT 15")]
        kp = [dict(r) for r in db.execute("SELECT * FROM mgr_kpis WHERE day=(SELECT MAX(day) FROM mgr_kpis)")]
        sc = {r["role"]: (r["score"], json.loads(r["detail"])) for r in db.execute("SELECT * FROM mgr_scores WHERE day=(SELECT MAX(day) FROM mgr_scores)")}
        week = {}
        for r in db.execute("SELECT role,day,score FROM mgr_scores WHERE day>=? ORDER BY day", ((now - timedelta(days=7)).strftime("%Y-%m-%d"),)):
            week.setdefault(r["role"], []).append(r["score"])
        inc = [dict(r, roles=json.loads(r["roles"]), findings=json.loads(r["findings"]))
               for r in db.execute("SELECT * FROM mgr_incidents ORDER BY opened DESC LIMIT 8")]
        last = db.execute("SELECT * FROM mgr_runs ORDER BY at DESC LIMIT 1").fetchone()
    roles = []
    for role in ROLES:
        s, detail = sc.get(role, (None, {}))
        roles.append({"role": role, "name": daily.NAMES.get(role, role), "level": "V2", "score": s, "detail": detail, "trend": week.get(role, []),
                      "duties": DUTIES[role], "kpis": [k for k in kp if k["role"] == role],
                      "signals": [x for x in sigs if x["role"] == role]})
    company = [r["score"] for r in roles if r["score"] is not None]
    return {"generated": _iso(now), "last_run": dict(last) if last else None, "company": round(sum(company) / len(company)) if company else None,
            "roles": roles, "alerts": [x for x in sigs if x["level"] in ("critical", "warn")], "resolved": resolved,
            "incidents": inc, "permissions": PERMISSIONS, "capabilities": [
                ["Real-Time Intelligence", "هەر ٣٠ خولەک هەموو بەڕێوەبەران داتای ڕاستەقینە دەپشکنن"],
                ["Persistent Memory", "هەر کێشەیەک کەی دەستیپێکرد و کەی چارەسەر بوو، و بڕیارەکان لە بیرگەدا"],
                ["Decision Engine", "کێشە دەبێتە ئەرک بۆ بەرپرسەکەی؛ هەرچی تێچوو یان بڵاوکردنەوەی هەبێت چاوەڕێی تۆ دەکات"],
                ["Manager Collaboration", "کێشەی گرنگ ڕووداوێک دەکاتەوە، بەڕێوەبەرانی پەیوەندیدار لێکۆڵینەوە دەکەن، CEO بڕیار دەدات"],
                ["KPI Monitoring", "هەر بەڕێوەبەرێک ٢–٣ پێوەری هەیە لەگەڵ ئامانج"],
                ["Self-Evaluation", "نمرەی ڕۆژانە لە ١٠٠ و ڕەوتی ٧ ڕۆژ"],
                ["Smart Alerts", "تەنها ئاگاداری و کێشە گرنگەکان، یەکجار تا چارەسەر دەبن"],
                ["Permission Control", "خشتەی ئەوەی بەڕێوەبەر خۆی دەیکات، بە ڕەزامەندی، یان هەرگیز"]]}
