"""Facts for the daily Premium ad in the Telegram channel. Only real numbers: the public track record,
today's published matches and the real plan prices. Nothing here is estimated or invented."""
from datetime import timedelta
from zoneinfo import ZoneInfo

BAGHDAD = ZoneInfo("Asia/Baghdad")
MIN_TRACK = 20        # the proof variant needs at least this many settled predictions in 30 days


def facts(c, data, now):
    import config
    import track_record
    out = {"plans": config.PLANS}
    try:
        m = track_record.stats(c, now, 30)["markets"].get("main")
        out["track"] = m if m and m["n"] >= MIN_TRACK else None
    except Exception:
        out["track"] = None
    day = now.astimezone(BAGHDAD).date()
    today = []
    for m in (data or {}).get("matches") or []:
        try:
            from datetime import datetime
            ko = datetime.fromisoformat(m["kickoff"].replace("Z", "+00:00"))
        except Exception:
            continue
        if ko > now and ko.astimezone(BAGHDAD).date() == day:
            today.append(m)
    free = sum(1 for m in today if m.get("free"))
    out["today"] = {"n": len(today), "free": free, "matches": today}
    return out


def per_day(plans):
    """The cheapest price per day across the real plans, as text like '$0.27'."""
    best = min((p["price"] / p["days"], k) for k, p in plans.items() if p.get("days"))
    return f"${best[0]:.2f}", best[1]


def variant(f, now):
    """Rotate daily between what the facts can honestly support."""
    options = []
    if f.get("track"):
        options.append("proof")
    if (f.get("today") or {}).get("n", 0) >= 4:
        options.append("today")
    options.append("value")
    return options[now.astimezone(BAGHDAD).timetuple().tm_yday % len(options)]
