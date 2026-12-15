"""Smart Analysis Engine — decides which matches get an analysis page, how many per day, and checks quality first.

Everything is computed from real inputs; nothing here calls a paid AI model (analyses are built from the model output):
  * priority 0-100 per match: competition, club fame, visitor demand (our own page views), stakes (league table),
    Google interest (Search Console query impressions that mention the clubs), data completeness, revenue potential
    (how much analysis traffic that competition brought us);
  * adaptive volume: rest / normal / busy / Champions League / World Cup day, capped by the owner (default 20);
  * quality gate 0-100: only analyses scoring >= QUALITY_MIN are published; the rest are listed with the reason;
  * self-learning: demand, revenue potential and pick accuracy are re-measured from the last weeks every refresh;
  * topic discovery: data stories (title race, relegation fight, form runs) suggested to the EDITOR, never auto-published.
A component without data scores 0 and is reported as missing — it is never guessed."""
import math
import threading
import time
from datetime import datetime, timedelta, timezone

QUALITY_MIN = 90
DEFAULT_CAP = 20
PRIORITY_MIN = 45
WEIGHTS = {"competition": 20, "fame": 15, "demand": 20, "stakes": 15, "google": 15, "data": 10, "revenue": 5}
WORLD = {"1", "4", "9", "6"}          # World Cup, EURO, Copa America, AFCON
UCL = {"2"}
UEFA = {"2", "3", "848"}
TOP5 = {"39", "140", "135", "78", "61"}
DOMESTIC_CUPS = {"45", "48", "143", "137", "81", "66"}
DAY_TYPES = (("worldcup", 20, 40), ("ucl", 20, 30), ("busy", 20, 30), ("normal", 10, 20), ("rest", 5, 10))

_LOCK = threading.Lock()
_STATE = {"signals": None, "at": 0.0, "plan": None, "plan_key": None}


def _team_name(data, k):
    v = (data.get("teams") or {}).get(str(k))
    return (v[0] if isinstance(v, list) and v and v[0] else str(k))


def _iso(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None


# ---------------------------------------------------------------- signals (real data, refreshed every 30 minutes)
def signals(c, data, now):
    """Page views, Search Console impressions and pick accuracy from the last weeks."""
    since = (now - timedelta(days=28)).strftime("%Y-%m-%d")

    def counts(kind):
        try:
            return {str(k): n for k, n in c.execute("SELECT key, SUM(n) FROM metric_counts WHERE kind=? AND day>=? GROUP BY key",
                                                    (kind, since))}
        except Exception:
            return {}
    mv, av = counts("match_view"), counts("analysis_view")
    rows = list(data.get("matches") or []) + list(data.get("past") or [])
    team_views, league_views, league_analysis = {}, {}, {}
    for m in rows:
        i = str(m.get("id"))
        v = mv.get(i, 0) + av.get(i, 0) + av.get(i.lstrip("p"), 0)
        for k in (m.get("hk"), m.get("ak")):
            team_views[str(k)] = team_views.get(str(k), 0) + v
        lg = str(m.get("league"))
        league_views[lg] = league_views.get(lg, 0) + v
        league_analysis[lg] = league_analysis.get(lg, 0) + av.get(i, 0) + av.get(i.lstrip("p"), 0)
    queries = []
    try:
        import growth
        g = growth.latest(c, "gsc") or {}
        queries = [((r.get("keys") or [""])[0].lower(), r.get("impressions") or 0) for r in g.get("queries") or []]
    except Exception:
        pass
    # self-learning input: how often our main pick was right, per competition (last 60 days)
    acc = {}
    try:
        from model import hit
        cut = (now - timedelta(days=60)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for m in data.get("past") or []:
            if m.get("hg") is None or not m.get("tip") or str(m.get("kickoff")) < cut:
                continue
            a = acc.setdefault(str(m.get("league")), [0, 0])
            a[1] += 1
            a[0] += bool(hit(m["tip"]["k"], m["hg"], m["ag"]))
    except Exception:
        pass
    return {"team_views": team_views, "league_views": league_views, "league_analysis": league_analysis, "queries": queries,
            "accuracy": {k: {"hits": h, "n": n, "pct": round(h * 100 / n)} for k, (h, n) in acc.items() if n},
            "measured": now.isoformat(timespec="seconds")}


def _scale(v, top):
    return 0.0 if not v or not top else min(1.0, math.log1p(v) / math.log1p(top))


def google_interest(names, queries):
    total = 0
    for name in names:
        words = [w for w in name.lower().replace("fc ", " ").split() if len(w) >= 4]
        if not words:
            continue
        key = max(words, key=len)
        total += sum(imp for q, imp in queries if key in q)
    return total


# ---------------------------------------------------------------- priority 0-100
def priority(data, m, p, sig):
    import tiers
    lg = str(m.get("league"))
    det = (p or {}).get("det") or m.get("det") or {}
    comp = 1.0 if lg in WORLD | UCL else 0.85 if lg in TOP5 else 0.75 if lg in UEFA else 0.6 if lg in DOMESTIC_CUPS else 0.45
    try:
        tier = tiers.match(data, m, det)
    except Exception:
        tier = 3
    names = [_team_name(data, m.get("hk")), _team_name(data, m.get("ak"))]
    try:
        t1 = sum(tiers.club(n, lg) == 1 for n in names)
    except Exception:
        t1 = 0
    fame = 1.0 if t1 == 2 else 0.75 if t1 == 1 else 0.45 if tier == 2 else 0.2
    tv = sig.get("team_views") or {}
    top_team = max(tv.values(), default=0)
    demand = _scale(tv.get(str(m.get("hk")), 0) + tv.get(str(m.get("ak")), 0), top_team * 2) if top_team else None
    pos = det.get("pos") or [None, None]
    stakes = None
    if pos[0] and pos[1]:
        r1, r2, of = pos[0].get("rank") or 99, pos[1].get("rank") or 99, pos[0].get("of") or 20
        if r1 <= 4 and r2 <= 4:
            stakes = 1.0
        elif r1 >= of - 3 and r2 >= of - 3:
            stakes = 0.8
        elif abs(r1 - r2) <= 3 and min(r1, r2) <= of // 2:
            stakes = 0.75
        else:
            stakes = max(0.2, 1 - (r1 + r2) / (2 * of))
    elif lg in WORLD | UEFA | DOMESTIC_CUPS:
        stakes = 0.7                       # knockout / tournament football: every match decides something
    queries = sig.get("queries") or []
    g = google_interest(names, queries) if queries else None
    top_q = max((imp for _, imp in queries), default=0)
    google = _scale(g, top_q * 3) if g is not None else None
    have = [bool(p and p.get("pH") is not None), bool((det.get("form") or [None, None])[0]), bool(pos[0] and pos[1]),
            bool((det.get("avg") or [None, None])[0]), bool(det.get("h2h"))]
    data_s = sum(have) / len(have)
    la = sig.get("league_analysis") or {}
    revenue = _scale(la.get(lg, 0), max(la.values(), default=0)) if la and max(la.values(), default=0) else None
    parts = {"competition": comp, "fame": fame, "demand": demand, "stakes": stakes, "google": google, "data": data_s, "revenue": revenue}
    pts = {k: round((v or 0) * WEIGHTS[k], 1) for k, v in parts.items()}
    return {"score": round(sum(pts.values())), "parts": pts, "missing": [k for k, v in parts.items() if v is None]}


# ---------------------------------------------------------------- quality gate 0-100
def quality(data, m, p, now):
    """Checks the analysis inputs before publishing. Returns score and the failed checks."""
    fails, score = [], 0
    p = p or {}
    probs = [p.get("pH"), p.get("pD"), p.get("pA")]
    ok_probs = all(isinstance(x, (int, float)) and 0 <= x <= 1 for x in probs) and 0.97 <= sum(probs) <= 1.03
    score += 30 if ok_probs else 0
    if not ok_probs:
        fails.append("probabilities")
    tip = p.get("tip") or {}
    ok_tip = bool(tip.get("k")) and isinstance(tip.get("p"), (int, float)) and 0 < tip["p"] <= 1
    score += 15 if ok_tip else 0
    if not ok_tip:
        fails.append("pick")
    ok_xg = isinstance(p.get("xh"), (int, float)) and isinstance(p.get("xa"), (int, float)) and p["xh"] >= 0 and p["xa"] >= 0
    score += 10 if ok_xg else 0
    if not ok_xg:
        fails.append("xg")
    gen = _iso(data.get("generated"))
    fresh = bool(gen and now - gen <= timedelta(hours=36))
    score += 15 if fresh else 0
    if not fresh:
        fails.append("freshness")
    named = all(_team_name(data, k) and _team_name(data, k) != "None" for k in (m.get("hk"), m.get("ak")))
    score += 10 if named else 0
    if not named:
        fails.append("teams")
    det = p.get("det") or m.get("det") or {}
    form, pos, avg = det.get("form") or [None, None], det.get("pos") or [None, None], det.get("avg") or [None, None]
    for ok, w, key in ((form[0] and form[1], 8, "form"), (pos[0] and pos[1], 4, "table"), (avg[0] and avg[1], 4, "averages"),
                       (det.get("h2h"), 4, "h2h")):
        score += w if ok else 0
        if not ok:
            fails.append(key)
    hard = not ok_probs or not ok_tip
    return {"score": score, "fails": fails, "publish": score >= QUALITY_MIN and not hard}


# ---------------------------------------------------------------- adaptive daily volume
def day_type(ms):
    leagues = {str(m.get("league")) for m in ms}
    if leagues & WORLD:
        return "worldcup"
    if leagues & UCL:
        return "ucl"
    if len(ms) >= 40:
        return "busy"
    if len(ms) >= 15:
        return "normal"
    return "rest"


def plan(data, premium, sig, now, cap=DEFAULT_CAP):
    """{day: {type, volume, range, picks:[...], rejected:[...], candidates:[...]}} for every fixture day."""
    by_day = {}
    for m in data.get("matches") or []:
        by_day.setdefault(str(m.get("kickoff", ""))[:10], []).append(m)
    out = {}
    for day, ms in sorted(by_day.items()):
        kind = day_type(ms)
        lo, hi = next((a, b) for k, a, b in DAY_TYPES if k == kind)
        hi = min(hi, cap)
        lo = min(lo, hi)
        rows = []
        for m in ms:
            p = premium.get(str(m.get("id"))) or {}
            pr = priority(data, m, p, sig)
            q = quality(data, m, p, now)
            rows.append({"id": str(m.get("id")), "league": str(m.get("league")), "kickoff": m.get("kickoff"),
                         "home": _team_name(data, m.get("hk")), "away": _team_name(data, m.get("ak")),
                         "priority": pr["score"], "parts": pr["parts"], "missing": pr["missing"],
                         "quality": q["score"], "fails": q["fails"], "ok": q["publish"]})
        rows.sort(key=lambda r: (-r["priority"], r["kickoff"] or ""))
        good = [r for r in rows if r["ok"]]
        strong = [r for r in good if r["priority"] >= PRIORITY_MIN]
        volume = max(lo, min(hi, len(strong)))
        picks = good[:volume]
        chosen = {r["id"] for r in picks}
        rejected = [r for r in rows if not r["ok"]][:30]
        out[day] = {"type": kind, "range": [lo, hi], "fixtures": len(ms), "volume": len(picks),
                    "picks": picks, "rejected": rejected, "next": [r for r in rows if r["ok"] and r["id"] not in chosen][:10]}
    return out


def picks_by_day(day_plan):
    return {day: [r["id"] for r in d["picks"]] for day, d in day_plan.items()}


# ---------------------------------------------------------------- topic discovery (suggestions for the EDITOR)
def topics(data, limit=8):
    out = []
    try:
        import stats_centre
        for lid, meta in stats_centre.leagues(data).items():
            if lid not in TOP5:
                continue
            rows = stats_centre.results(lid, meta)
            table = sorted(stats_centre.team_rows(rows).values(), key=lambda r: (-r["pts"], -(r["gf"] - r["ga"])))
            if len(table) < 6 or table[0]["p"] < 5:
                continue
            name = meta.get("name") or lid
            gap = table[0]["pts"] - table[1]["pts"]
            if gap <= 3:
                out.append({"kind": "title_race", "league": name, "score": 100 - gap * 8,
                            "facts": f'{table[0]["name"]} {table[0]["pts"]} – {table[1]["name"]} {table[1]["pts"]} ({name})'})
            bottom = table[-4:]
            if bottom[0]["pts"] - bottom[-1]["pts"] <= 4:
                out.append({"kind": "relegation", "league": name, "score": 80 - (bottom[0]["pts"] - bottom[-1]["pts"]) * 5,
                            "facts": " · ".join(f'{r["name"]} {r["pts"]}' for r in bottom)})
            hot = max(table, key=lambda r: (r["wins_run"], r["last5"] or 0))
            if hot["wins_run"] >= 4:
                out.append({"kind": "form_run", "league": name, "score": 60 + hot["wins_run"] * 4,
                            "facts": f'{hot["name"]}: {hot["wins_run"]} wins in a row ({name})'})
    except Exception:
        pass
    return sorted(out, key=lambda x: -x["score"])[:limit]


# ---------------------------------------------------------------- server glue
def refresh(c, data, now):
    with _LOCK:
        if _STATE["signals"] and time.time() - _STATE["at"] < 1800:
            return _STATE["signals"]
    s = signals(c, data, now)
    with _LOCK:
        _STATE.update(signals=s, at=time.time(), plan=None, plan_key=None)
    return s


def cached_plan(data, premium, now, cap=DEFAULT_CAP):
    """The plan for the current snapshot; rebuilt when the data, the signals or the cap change (at most every 10 minutes)."""
    sig = _STATE["signals"] or {}
    key = (data.get("generated"), _STATE["at"], cap, now.strftime("%Y-%m-%d %H"), int(time.time() // 600))
    with _LOCK:
        if _STATE["plan_key"] == key and _STATE["plan"] is not None:
            return _STATE["plan"]
    out = plan(data, premium, sig, now, cap)
    with _LOCK:
        _STATE.update(plan=out, plan_key=key)
    return out


def report(data, premium, now, cap=DEFAULT_CAP):
    """What the admin tab and the managers see."""
    day_plan = cached_plan(data, premium, now, cap)
    sig = _STATE["signals"] or {}
    today = now.strftime("%Y-%m-%d")
    upcoming = {d: v for d, v in day_plan.items() if d >= today}
    days = [{"day": d, "type": v["type"], "range": v["range"], "fixtures": v["fixtures"], "volume": v["volume"],
             "rejected": len(v["rejected"])} for d, v in sorted(upcoming.items())[:7]]
    first_day = today if today in upcoming else (min(upcoming) if upcoming else today)
    first = upcoming.get(first_day)
    picks = [r for v in upcoming.values() for r in v["picks"]]
    avg_q = round(sum(r["quality"] for r in picks) / len(picks), 1) if picks else None
    from auto_analysis import LANGS
    return {"cap": cap, "quality_min": QUALITY_MIN, "priority_min": PRIORITY_MIN, "weights": WEIGHTS,
            "today": {"day": first_day, "volume": first["volume"] if first else 0, "versions": (first["volume"] if first else 0) * len(LANGS),
                      "type": first["type"] if first else None, "picks": first["picks"] if first else [],
                      "rejected": first["rejected"] if first else [], "next": first["next"] if first else []},
            "days": days, "avg_quality": avg_q, "languages": len(LANGS), "ai_cost": 0,
            "accuracy": sig.get("accuracy") or {}, "measured": sig.get("measured"),
            "google_connected": bool(sig.get("queries")), "topics": topics(data),
            "league_names": {str(k): (v or {}).get("name") or str(k) for k, v in (data.get("leagues") or {}).items()}}
