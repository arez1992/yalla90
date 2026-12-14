"""YALLA90 Growth Engine: collect → analyse → assign → evaluate → learn, once a day.

  collect   Search Console, PageSpeed (site + competitors), IndexNow, the site's own counters, members' activity
  analyse   growth opportunities and alerts (growth.report), weekly goals behind target (growth_goals), retention
  assign    each finding becomes a real Corporate Centre task for the responsible manager (one per finding per week)
  evaluate  seven days later the finding's own metric is measured again: improved, unchanged or worse
  learn     success rate per kind of finding decides which kinds are assigned first next time

Everything is counted from stored rows; nothing is estimated. The engine assigns and measures; it does not
change the website, spend money or publish."""
import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from hashlib import sha256

SCHEMA = """CREATE TABLE IF NOT EXISTS growth_engine(
  key TEXT PRIMARY KEY, kind TEXT NOT NULL, role TEXT NOT NULL, text TEXT NOT NULL, metric TEXT NOT NULL,
  baseline REAL, task TEXT, created TEXT NOT NULL, evaluated TEXT, result REAL, outcome TEXT);"""
DAILY_LIMIT = 8
EVALUATE_AFTER = timedelta(days=7)
KIND_KU = {"seo": "SEO (لاپەڕەی ٢)", "ctr": "ناونیشانی کلیک‌کەم", "trend": "ترێندی گەڕان", "audience": "وڵات و زمان",
           "funnel": "ڕێگای کڕین", "goal": "ئامانجی دواکەوتوو", "speed": "خێرایی", "alert": "ئاگاداری",
           "retention": "گەڕانەوەی ئەندامان", "competitor": "چاودێریی ڕکابەر", "market": "بازاڕی جیهانی"}
OUTCOME_KU = {"improved": "باشتر بوو", "unchanged": "نەگۆڕا", "worse": "خراپتر بوو", "no-data": "داتا نییە",
              "not-executed": "جێبەجێ نەکرا"}


def ensure(c):
    c.executescript(SCHEMA)
    cols = {r[1] for r in c.execute("PRAGMA table_info(growth_engine)")}
    if "result28" not in cols:
        c.execute("ALTER TABLE growth_engine ADD COLUMN result28 REAL")
        c.execute("ALTER TABLE growth_engine ADD COLUMN outcome28 TEXT")


def _key(kind, text, week):
    # Numbers in a finding change every day (231 → 232 visits); the finding itself does not.
    stable = re.sub(r"[0-9٠-٩.,٪%]+", "#", text)
    return sha256(f"{kind}|{stable}|{week}".encode()).hexdigest()[:24]


def retention(c, now):
    """Members active (prediction or chat) on two or more different days in the last 7 days."""
    since = (now - timedelta(days=6)).strftime("%Y-%m-%d")
    try:
        rows = c.execute("""SELECT user_id, COUNT(DISTINCT d) FROM (
              SELECT user_id, substr(submitted,1,10) d FROM fan_picks WHERE substr(submitted,1,10)>=?
              UNION ALL SELECT user_id, substr(sent,1,10) d FROM fan_messages WHERE substr(sent,1,10)>=?)
              GROUP BY user_id""", (since, since)).fetchall()
    except sqlite3.Error:
        return {"active_members_7d": None, "returning_members_7d": None, "returning_pct": None}
    active = len(rows)
    back = sum(1 for _, days in rows if days >= 2)
    return {"active_members_7d": active, "returning_members_7d": back,
            "returning_pct": round(back * 100 / active, 1) if active else None}


def measure(c, metric, goals):
    """Current value of a finding's metric (from the latest snapshots)."""
    import growth
    kind, _, name = metric.partition(":")
    if kind == "query":
        gsc = growth.latest(c, "gsc") or {}
        row = next((q for q in gsc.get("queries", []) if q["keys"][0] == name), None)
        return float(row["clicks"] * 1000 + row["impressions"]) if row else 0.0
    if kind == "page":
        gsc = growth.latest(c, "gsc") or {}
        row = next((r for r in gsc.get("pages", []) if r.get("keys") and r["keys"][0] == name), None)
        return float(row["clicks"]) if row else 0.0
    if kind == "kpi":
        k = next((k for k in goals.get("kpis", []) if k["key"] == name), None)
        if not k or k["now"] is None:
            return None
        return float(-k["now"] if name == "gsc_position" else k["now"])      # higher is better
    if kind == "speed":
        psi = growth.latest(c, "psi") or {}
        score = next((r.get("score") for r in psi.get("site", []) if r.get("score") is not None), None)
        return float(score) if score is not None else None
    if kind == "retention":
        value = retention(c, datetime.now(timezone.utc))["returning_members_7d"]
        return float(value) if value is not None else None
    return None


def _compare(before, after):
    """Changes within ±5% are noise, not success or failure."""
    if after > before * 1.05 + 0.01:
        return "improved"
    if after < before * 0.95 - 0.01:
        return "worse"
    return "unchanged"


def _executed(store, task):
    """True only when the Corporate task behind the finding was actually completed (or was an owner-approved action)."""
    if not task or store is None:
        return False
    try:
        with store.open() as db:
            row = db.execute("SELECT state FROM tasks WHERE id=?", (task,)).fetchone()
        return bool(row) and row[0] in ("completed", "approved")
    except Exception:
        return False


def learned(c):
    """Success rate per kind of finding from evaluated assignments."""
    out = {}
    for kind, total, good in c.execute("SELECT kind, COUNT(*), SUM(outcome='improved') FROM growth_engine "
                                       "WHERE outcome IN ('improved','unchanged','worse') GROUP BY kind"):
        out[kind] = {"evaluated": total, "improved": good or 0, "rate": round((good or 0) * 100 / total)}
    return out


def findings(c, rep, goals, now):
    out = []
    for o in rep.get("opportunities", []):
        text = o.get("ku") or o.get("text") or ""
        metric = "kpi:visitors"
        if o.get("page"):
            metric = "page:" + o["page"]
        elif o.get("type") in ("seo", "ctr", "trend") and "«" in text:
            metric = "query:" + text.split("«", 1)[1].split("»", 1)[0]
        elif o.get("type") == "funnel":
            metric = "kpi:premium"
        elif o.get("type") == "audience":
            metric = "kpi:visitors"
        out.append({"kind": o.get("type") or "alert", "role": o.get("owner") or "CEO", "text": text, "metric": metric})
    for a in rep.get("alerts", []):
        if a.get("level") == "setup":
            continue
        out.append({"kind": "speed" if a.get("owner") == "CTO" else "alert", "role": a.get("owner") or "CEO",
                    "text": a.get("ku") or a.get("text") or "", "metric": "speed:site" if a.get("owner") == "CTO" else "kpi:visitors"})
    for k in goals.get("kpis", []):
        if k["status"] == "behind":
            out.append({"kind": "goal", "role": k["owner"], "metric": "kpi:" + k["key"],
                        "text": f'ئامانجی «{k["label"]}» لە دواوەیە: ئێستا {k["now"]}، ئامانج {k["target"]}. '
                                f'هەنگاوێکی ئەم هەفتە دیاری بکە و ئەنجامەکەی بپێوە.'})
    ret = retention(c, now)
    if ret["active_members_7d"] and (ret["returning_pct"] or 0) < 40:
        out.append({"kind": "retention", "role": "CPO", "metric": "retention:members",
                    "text": f'تەنها {ret["returning_members_7d"]} لە {ret["active_members_7d"]} ئەندامی چالاک لەم هەفتەیەدا '
                            'گەڕانەوە. ڕێگایەک بدۆزەرەوە کە هاندەران ڕۆژانە بگەڕێنەوە (پێشبینیی ڕۆژانە، ئاگادارکردنەوە، پێشبڕکێ).'})
    try:
        import market_intel
        out.extend(market_intel.findings(c))
    except Exception:
        pass
    return [f for f in out if f["text"]]


def _lesson(c, store, key, outcome, before, after, days):
    """A measured outcome becomes a lesson in the responsible manager's memory."""
    if store is None or outcome in (None, "no-data"):
        return
    row = c.execute("SELECT kind,role,text FROM growth_engine WHERE key=?", (key,)).fetchone()
    if not row:
        return
    try:
        import learning
        learning.remember(store, row[1] if row[1] else "CEO", f"{KIND_KU.get(row[0], row[0])} · {OUTCOME_KU.get(outcome, outcome)} ({days} ڕۆژ)",
                          f"{row[2][:600]}\nپێوانە: {before} → {after}.")
    except Exception:
        pass


def run(c, store, data, now=None):
    """One daily pass. `c` is the site database, `store` the Corporate Centre store (or None)."""
    import growth
    import growth_goals
    from corporate import core
    now = now or datetime.now(timezone.utc)
    ensure(c)
    goals = growth_goals.compute(c)
    rep = growth.report(c, data or {}, now)
    week = now.strftime("%G-W%V")

    # evaluate assignments that are a week old
    evaluated = 0
    for row in c.execute("SELECT key,metric,baseline,task FROM growth_engine WHERE evaluated IS NULL AND created<=?",
                         ((now - EVALUATE_AFTER).isoformat(timespec="seconds"),)).fetchall():
        value = measure(c, row[1], goals)
        if not _executed(store, row[3]):
            outcome = "not-executed"          # GRO-01: a task nobody carried out is never credited with growth
        elif value is None or row[2] is None:
            outcome = "no-data"
        else:
            outcome = _compare(row[2], value)
        c.execute("UPDATE growth_engine SET evaluated=?,result=?,outcome=? WHERE key=?",
                  (now.isoformat(timespec="seconds"), value, outcome, row[0]))
        evaluated += 1
        _lesson(c, store, row[0], outcome, row[2], value, 7)

    # second measurement after 28 days: did the improvement last?
    for row in c.execute("SELECT key,metric,baseline FROM growth_engine WHERE outcome28 IS NULL AND evaluated IS NOT NULL "
                         "AND outcome<>'not-executed' AND created<=?",
                         ((now - timedelta(days=28)).isoformat(timespec="seconds"),)).fetchall():
        value = measure(c, row[1], goals)
        outcome = "no-data" if value is None or row[2] is None else _compare(row[2], value)
        c.execute("UPDATE growth_engine SET result28=?,outcome28=? WHERE key=?", (value, outcome, row[0]))
        _lesson(c, store, row[0], outcome, row[2], value, 28)

    # assign new findings, kinds that worked best first
    rate = {k: v["rate"] for k, v in learned(c).items()}
    ranked = sorted(findings(c, rep, goals, now), key=lambda f: -rate.get(f["kind"], 50))
    today = now.strftime("%Y-%m-%d")
    used = c.execute("SELECT COUNT(*) FROM growth_engine WHERE substr(created,1,10)=?", (today,)).fetchone()[0]
    assigned = 0
    for f in ranked:
        if used + assigned >= DAILY_LIMIT:
            break
        key = _key(f["kind"], f["text"], week)
        if c.execute("SELECT 1 FROM growth_engine WHERE key=?", (key,)).fetchone():
            continue
        task = None
        if store is not None:
            with store.open() as db, core.atomic(db):
                role = f["role"] if f["role"] in core.ROLE else "CEO"
                task = core.create_task(db, {"role": role, "title": "Growth · " + KIND_KU.get(f["kind"], f["kind"]),
                                             "objective": f["text"][:1400], "priority": "high" if f["kind"] in ("goal", "speed") else "normal"},
                                        "Growth Engine", occurrence="growth:" + key)
                db.execute("UPDATE tasks SET state='queued' WHERE id=? AND state='pending'", (task,))
        c.execute("INSERT INTO growth_engine(key,kind,role,text,metric,baseline,task,created) VALUES(?,?,?,?,?,?,?,?)",
                  (key, f["kind"], f["role"], f["text"], f["metric"], measure(c, f["metric"], goals), task,
                   now.isoformat(timespec="seconds")))
        assigned += 1
    summary = {"assigned": assigned, "evaluated": evaluated, "retention": retention(c, now), "learned": learned(c)}
    growth.store(c, today, "engine", summary)
    return summary


def ceo_brief(c, store, now=None):
    """The CEO's daily report: growth today, new users, who did what, what worked, blockers, tomorrow."""
    import growth_goals
    now = now or datetime.now(timezone.utc)
    day = lambda n: (now - timedelta(days=n)).strftime("%Y-%m-%d")

    def count(sql, d):
        try:
            return c.execute(sql, (d,)).fetchone()[0] or 0
        except sqlite3.Error:
            return 0
    visits = "SELECT COUNT(*) FROM visits WHERE day=?"
    users = "SELECT COUNT(*) FROM users WHERE substr(created,1,10)=?"
    growth_today = {k: {"today": count(q, day(0)), "yesterday": count(q, day(1)), "last_week": count(q, day(7))}
                    for k, q in (("visitors", visits), ("registrations", users))}
    managers, tomorrow, blocked = None, [], []
    if store is not None:
        try:
            from corporate import daily
            with store.open() as db:
                rep = daily.report(db)
                managers = {"top": rep["top"], "active": rep["totals"]["active"], "enabled": rep["totals"]["enabled"],
                            "completed": rep["totals"]["completed"], "collaboration": rep["collaboration"]["verdict"],
                            "work": [{"role": r["role"], "name": r["name"], "did": [w["text"] for w in r["work"][:2]]}
                                     for r in rep["roles"] if r["work"]][:6]}
                blocked += [x for x in rep["collaboration"]["reasons"] if x.startswith("⚠️")]
                ceo = next((j for j in rep["ai"] if j["role"] == "CEO" and j["state"] == "completed"), None)
                if ceo:
                    tomorrow = [f'{i.get("owner", "")}: {i.get("step", "")}' for i in ceo["result"]["items"]]
        except Exception:
            pass
    goals = growth_goals.compute(c)
    blocked += [f'{k["label"]} ({k["owner"]}) لە دواوەیە' for k in goals["kpis"] if k["status"] == "behind"]
    best = sorted(learned(c).items(), key=lambda kv: -kv[1]["rate"])
    if not tomorrow:
        tomorrow = [f'{r[0]}: {r[1][:160]}' for r in c.execute(
            "SELECT role,text FROM growth_engine WHERE evaluated IS NULL ORDER BY created DESC LIMIT 3")]
    return {"growth": growth_today, "managers": managers,
            "worked": [{"kind": KIND_KU.get(k, k), "rate": v["rate"], "evaluated": v["evaluated"]} for k, v in best[:3]],
            "blockers": blocked[:6], "tomorrow": tomorrow[:3]}


def report(c, now=None, store=None):
    import growth
    now = now or datetime.now(timezone.utc)
    ensure(c)
    status = growth.status(c)
    psi = growth.latest(c, "psi") or {}
    idx = growth.latest(c, "indexnow") or {}
    rows = [dict(zip(("kind", "role", "text", "metric", "baseline", "created", "evaluated", "result", "outcome"), r))
            for r in c.execute("SELECT kind,role,text,metric,baseline,created,evaluated,result,outcome FROM growth_engine "
                               "ORDER BY created DESC LIMIT 80")]
    for r in rows:
        r["kind_ku"] = KIND_KU.get(r["kind"], r["kind"])
        r["outcome_ku"] = OUTCOME_KU.get(r["outcome"], "چاوەڕێی هەڵسەنگاندن")
    learned_rows = learned(c)
    for k, v in learned_rows.items():
        v["kind_ku"] = KIND_KU.get(k, k)
    sources = [
        {"name": "Google Search Console", "ok": bool(status.get("gsc")), "note": "گەڕان، کلیک، پلە، وڵات"},
        {"name": "PageSpeed Insights", "ok": bool(psi.get("site")), "note": "خێرایی سایت و ڕکابەرەکان"},
        {"name": "Competitors", "ok": bool([r for r in psi.get("competitors", []) if r.get("score") is not None]),
         "note": f'{len(status.get("competitors", []))} ڕکابەر'},
        {"name": "IndexNow (Bing, Yandex)", "ok": bool(idx.get("known") or idx.get("submitted")), "note": "ناساندنی پەڕە نوێکان"},
        {"name": "YALLA90 Database", "ok": True, "note": "سەردانیکەر، سەرچاوە، تۆمارکردن، پرێمیەم، کۆمەڵگە"},
        {"name": "Social Media", "ok": True, "note": "سەردان لە TikTok، Instagram، Facebook و…"},
        {"name": "AI (OpenAI)", "ok": None, "note": "شیکاری و پێشنیاری بەڕێوەبەران"},
        {"name": "Google Trends", "ok": False, "note": "API ـی فەرمی تەنها alpha ـیە؛ داوای دەستگەیشتن بکە"},
        {"name": "Bing Webmaster (وشەی گەڕان بە وڵات)", "ok": False, "note": "کلیلی API پێویستە"},
    ]
    import market_intel
    return {"generated": now.isoformat(timespec="seconds"), "sources": sources, "last_run": growth.latest(c, "engine"),
            "ceo_brief": ceo_brief(c, store, now), "competitors": market_intel.competitors(c), "markets": market_intel.markets(c),
            "assignments": rows, "learned": learned_rows, "retention": retention(c, now)}
