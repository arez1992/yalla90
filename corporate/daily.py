"""What the managers did on one day, who did the most, and how well they handed work to each other.

Read-only: every number is counted from rows the Corporate Centre already stores (tasks, social
hand-offs and the audit log). Nothing is estimated."""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import core, workshop

NAMES = {
    "CEO": "بەڕێوەبەری گشتی", "COO": "کارگێڕی", "CFO": "دارایی", "CTO": "تەکنیکی", "CMO": "بازاڕگەری",
    "CDO": "داتا", "CCO": "پابەندبوون", "CPO": "بەرهەم", "CRO": "مەترسی", "EDITOR": "نووسەران",
    "QA": "کوالیتی", "BD": "گەشەپێدانی بازرگانی",
}
SOCIAL = {
    "campaign-planned": "پلانی کەمپەینی پۆستێکی دانا",
    "draft-created": "پۆستێکی نووسی",
    "draft-repaired": "پۆستێکی گیرخواردووی چاک کردەوە",
    "validated": "کوالیتیی پۆستێکی پشکنی",
    "reviewed": "مەترسیی پۆستێکی پشکنی و ڕێگەی پێدا",
    "scheduled": "پۆستێکی خستە خشتەی بڵاوکردنەوە",
    "publication-verified": "بڵاوبوونەوەی پۆستێکی پشتڕاست کردەوە",
    "social-report-queued": "ڕاپۆرتی پۆستێکی ئامادە کرد",
}
TITLES = {
    "Daily briefing": "کورتەی ڕۆژانەی بۆ بەڕێوەبەران ئامادە کرد",
    "Daily owner report": "ڕاپۆرتی ڕۆژانەی بۆ خاوەن ئامادە کرد",
    "Daily financial report": "ڕاپۆرتی دارایی ڕۆژانەی ئامادە کرد",
    "Daily technology and reliability review": "پشکنینی تەکنیکی و سەقامگیری سایتی کرد",
    "Daily data and statistics review": "پشکنینی داتا و ئامارەکانی کرد",
    "Daily product and membership review": "پێداچوونەوەی بەرهەم و ئەندامێتی کرد",
    "Daily business development review": "پێداچوونەوەی هاوبەشی و سپۆنسەری کرد",
    "Daily editorial plan": "پلانی نووسینی ڕۆژانەی دانا",
    "Daily quality review": "پشکنینی کوالیتی ڕۆژانەی کرد",
    "Daily risk review": "پشکنینی مەترسی ڕۆژانەی کرد",
    "Daily compliance review": "پشکنینی یاسا و پابەندبوونی ڕۆژانەی کرد",
    "Operational KPI checkpoint": "پێوەرەکانی کارگێڕیی پشکنی",
    "Marketing review": "پێداچوونەوەی بازاڕگەریی کرد",
    "Start-up department review": "پێداچوونەوەی دەستپێکی بەشەکەی کرد",
    "News · report written": "ڕاپۆرتی هەواڵی یارییەکی نووسی (١٠ زمان)",
    "News · facts checked": "ڕاستیی ڕاپۆرتێکی هەواڵی پشکنی",
    "AI · owner chat": "لەگەڵ خاوەنی کۆمپانیا قسەی کرد و پلانی دانا",
    "AI · growth priorities": "بە AI سێ ئەولەویەتی گەشەی دیاری کرد",
    "AI · SEO titles": "بە AI ناونیشان و وەسفی SEO ـی نووسی",
    "AI · post captions": "بە AI کاپشنی پۆستی بە ٣ زمان نووسی",
    "AI · premium experiments": "بە AI تاقیکردنەوەی پرێمیەمی پێشنیار کرد",
    "AI · markets and customers": "بە AI وڵات و ڕێگای دۆزینەوەی مشتەری دیاری کرد",
}
STATES = {"completed": "تەواو", "failed": "سەرنەکەوت", "queued": "لە ڕیزدا", "running": "لە کاردا",
          "waiting for data": "چاوەڕێی داتا", "waiting for approval": "چاوەڕێی ڕەزامەندی", "pending": "چاوەڕێ",
          "cancelled": "هەڵوەشێنرایەوە"}
DONE_POSTS = ("scheduled", "publishing", "checking", "submitted", "container", "published")


def describe(title):
    """Kurdish, human wording for a stored task title."""
    if title.startswith("Growth · "):
        return "ئەرکی Growth Engine: " + title.removeprefix("Growth · ")
    if title.startswith("Social · "):
        return SOCIAL.get(title.removeprefix("Social · "), title)
    return TITLES.get(title, title)


def zone(db):
    try:
        return ZoneInfo(core.config(db).get("zone") or "Asia/Baghdad")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("Asia/Baghdad")


def bounds(db, day=None):
    tz = zone(db)
    local = day or core.clock().astimezone(tz).date()
    start = datetime.combine(local, time.min, tz)
    return local, core.stamp(start.astimezone(ZoneInfo("UTC"))), core.stamp((start + timedelta(days=1)).astimezone(ZoneInfo("UTC")))


def _local(stamp, tz):
    try:
        return datetime.fromisoformat(stamp).astimezone(tz).strftime("%H:%M")
    except (TypeError, ValueError):
        return ""


def report(db, day=None):
    local, start, end = bounds(db, day)
    tz = zone(db)
    enabled = {r["id"]: bool(r["enabled"]) for r in db.execute("SELECT id,enabled FROM roles")}
    roles = {name: {"role": name, "name": NAMES.get(name, name), "enabled": enabled.get(name, False),
                    "completed": 0, "failed": 0, "waiting": 0, "steps": 0, "sent": 0, "received": 0,
                    "work": {}, "last": None, "recommendation": None} for name in core.ROLE}
    timeline = []
    for row in db.execute("SELECT role,title,state,updated,result FROM tasks WHERE updated>=? AND updated<? "
                          "ORDER BY updated DESC", (start, end)):
        entry = roles.get(row["role"])
        if not entry:
            continue
        state = row["state"]
        if state == "completed":
            entry["completed"] += 1
        elif state == "failed":
            entry["failed"] += 1
        elif state in ("queued", "running", "pending", "waiting for data", "waiting for approval"):
            entry["waiting"] += 1
        if row["title"].startswith("Social · "):
            entry["steps"] += 1
        text = describe(row["title"])
        entry["work"][text] = entry["work"].get(text, 0) + 1
        entry["last"] = entry["last"] or row["updated"]
        if entry["recommendation"] is None and state == "completed" and row["result"]:
            result = core.decode(row["result"])
            if isinstance(result, dict) and isinstance(result.get("action"), str):
                entry["recommendation"] = result["action"]
        if len(timeline) < 80:
            timeline.append({"time": _local(row["updated"], tz), "role": row["role"], "name": entry["name"],
                             "text": text, "state": state, "state_ku": STATES.get(state, state)})
    links = {}
    for row in db.execute("SELECT previous_role,next_role FROM social_moves WHERE stamp>=? AND stamp<? "
                          "AND previous_role IS NOT NULL AND previous_role<>next_role", (start, end)):
        src, dst = row["previous_role"], row["next_role"]
        links[(src, dst)] = links.get((src, dst), 0) + 1
        if src in roles:
            roles[src]["sent"] += 1
        if dst in roles:
            roles[dst]["received"] += 1
    # Posts the team worked on today and how far each one got.
    posts = [dict(r) for r in db.execute(
        "SELECT p.id,p.platform,p.state,p.error FROM social_posts p WHERE EXISTS (SELECT 1 FROM social_moves m "
        "WHERE m.post=p.id AND m.stamp>=? AND m.stamp<?)", (start, end))]
    finished = [p for p in posts if p["state"] in DONE_POSTS]
    open_posts = [p for p in posts if p["state"] in ("draft", "validated", "reviewed")]
    broken = [p for p in posts if p["state"] in ("failed", "ambiguous", "cancelled")]
    delegated = db.execute("SELECT COUNT(*) FROM audit WHERE created>=? AND created<? AND actor LIKE 'CEO (owner delegation)%'",
                           (start, end)).fetchone()[0]

    ordered = sorted(roles.values(), key=lambda r: (-r["completed"], -r["steps"], -r["received"], r["role"]))
    for rank, entry in enumerate(ordered, 1):
        entry["rank"] = rank
        entry["work"] = [{"text": k, "count": v} for k, v in sorted(entry["work"].items(), key=lambda kv: -kv[1])][:6]
        entry["last_time"] = _local(entry["last"], tz) if entry["last"] else ""
    active = [r for r in ordered if r["enabled"] and (r["completed"] or r["steps"])]
    idle = [r["role"] for r in ordered if r["enabled"] and not (r["completed"] or r["steps"] or r["waiting"])]
    total_done = sum(r["completed"] for r in ordered)
    total_failed = sum(r["failed"] for r in ordered)
    on = max(1, sum(1 for r in ordered if r["enabled"]))

    # Collaboration: half from whether hand-offs carried posts through, the rest from coverage and errors.
    reasons = []
    if posts:
        flow = (len(finished) + 0.5 * len(open_posts)) / len(posts)
        reasons.append(f"{len(posts)} پۆست لە نێوان بەشەکاندا گوازرانەوە: {len(finished)} گەیشتنە خشتە/بڵاوبوونەوە، "
                       f"{len(open_posts)} هێشتا لە ڕێگادان، {len(broken)} وەستان.")
    else:
        flow = None
        reasons.append("ئەمڕۆ هیچ پۆستێک لە نێوان بەشەکاندا نەگوازرایەوە.")
    coverage = len(active) / on
    reasons.append(f"{len(active)} لە {on} بەڕێوەبەر ئەمڕۆ کاری تەواوکراویان هەیە.")
    health = 1 - total_failed / max(1, total_done + total_failed)
    if total_failed:
        reasons.append(f"{total_failed} کار سەرنەکەوت.")
    expired = [r["platform"] for r in db.execute(
        "SELECT s.platform FROM social_accounts s LEFT JOIN approvals a ON a.id=s.policy "
        "WHERE s.mode IN ('manual','automatic') AND (a.id IS NULL OR a.expires<=?)", (core.stamp(),))]
    if expired:
        reasons.append("⚠️ ڕەزامەندیی بڵاوکردنەوەی خۆکار بەسەرچووە بۆ: " + "، ".join(expired)
                       + ". پۆستەکان پشکنراون بەڵام تا تۆ دووبارە ڕەزامەندی نەدەیت بڵاو نابنەوە.")
    elif open_posts:
        reasons.append("هەندێک پۆست هێشتا لە نێوان QA و CRO دان.")
    score = round(100 * ((0.5 * flow + 0.3 * coverage + 0.2 * health) if flow is not None else (0.6 * coverage + 0.4 * health)))
    verdict = "باش" if score >= 75 else "مامناوەند" if score >= 50 else "لاواز"
    top = ordered[0] if ordered and (ordered[0]["completed"] or ordered[0]["steps"]) else None
    return {
        "day": local.isoformat(), "generated": core.stamp(),
        "totals": {"completed": total_done, "failed": total_failed, "waiting": sum(r["waiting"] for r in ordered),
                   "handoffs": sum(links.values()), "posts": len(posts), "posts_done": len(finished),
                   "posts_open": len(open_posts), "posts_broken": len(broken), "delegated": delegated,
                   "active": len(active), "enabled": on},
        "top": top and {"role": top["role"], "name": top["name"], "completed": top["completed"]},
        "roles": ordered, "idle": idle,
        "links": [{"src": s, "dst": d, "count": c, "src_name": NAMES.get(s, s), "dst_name": NAMES.get(d, d)}
                  for (s, d), c in sorted(links.items(), key=lambda kv: -kv[1])],
        "collaboration": {"score": score, "verdict": verdict, "reasons": reasons, "publishing_blocked": expired},
        "timeline": timeline,
        "ai": workshop.today(db, start, end),
        "ai_cost_micro_usd": db.execute("SELECT COALESCE(SUM(COALESCE(actual,reserved)),0) FROM usage WHERE created>=? AND created<?",
                                        (start, end)).fetchone()[0],
    }


def feed(db, limit=14):
    """Latest actions across all departments, for the live headquarters."""
    tz = zone(db)
    rows = db.execute("SELECT role,title,state,updated FROM tasks ORDER BY updated DESC LIMIT ?", (limit,))
    return [{"time": _local(r["updated"], tz), "stamp": r["updated"], "role": r["role"],
             "name": NAMES.get(r["role"], r["role"]), "text": describe(r["title"]),
             "state": r["state"], "state_ku": STATES.get(r["state"], r["state"])} for r in rows]


def today_counts(db):
    _, start, end = bounds(db)
    return {r[0]: r[1] for r in db.execute("SELECT role,COUNT(*) FROM tasks WHERE state='completed' AND updated>=? "
                                          "AND updated<? GROUP BY role", (start, end))}
