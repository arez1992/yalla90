"""Expose fixture-specific state only from timestamped, identity-checked provider observations."""
from datetime import datetime, timedelta, timezone

import archive_policy
import league_seo
import match_data

FINAL = {"FT", "AET", "PEN"}
LIVE = {"1H", "HT", "2H", "ET", "BT", "P", "LIVE", "INT"}
OTHER = {"NS", "TBD", "PST", "CANC", "ABD", "SUSP", "AWD", "WO"}
MAX_LIVE_AGE = timedelta(minutes=8)


def same_fixture(row, match):
    return (str((row.get("fixture") or {}).get("id")) == str(match["id"])
            and str((row.get("league") or {}).get("id")) == str(match["league"])
            and all(str(((row.get("teams") or {}).get(side) or {}).get("id")) == str(match[key])
                    for side, key in (("home","hk"),("away","ak"))))


def observed_fixture(match):
    mid = str(match["id"])
    kickoff = archive_policy.instant(match.get("kickoff"))
    if not mid.isdecimal() or kickoff is None:
        return {}, None
    direct = match_data.read_observed("fixtures", {"id": mid})
    daily = league_seo.cache_observed("fixtures", date=kickoff.astimezone(timezone.utc).date().isoformat())
    candidates = sorted((item for item in (direct,daily) if item[1] is not None),
                        key=lambda item:item[1], reverse=True)
    for rows, seen in candidates:
        scoped = [r for r in (rows or []) if isinstance(r,dict) and same_fixture(r,match)]
        if len(scoped) == 1:
            record = scoped[0]
            status = ((record.get("fixture") or {}).get("status") or {}).get("short")
            if status in FINAL | LIVE | OTHER:
                return record, datetime.fromtimestamp(seen, timezone.utc)
    return {}, None


def state(match, now):
    record, seen = observed_fixture(match)
    if not record or not seen or seen > now:
        return None
    fixture = record["fixture"]
    status = fixture["status"]["short"]
    kickoff = archive_policy.instant(fixture.get("date"))
    if kickoff is None:
        return None
    elapsed = fixture["status"].get("elapsed")
    stale = status in LIVE and now-seen > MAX_LIVE_AGE
    # A scheduled observation from before kickoff cannot tell us what is happening now.
    stale |= status == "NS" and now >= kickoff and seen < kickoff
    if stale and type(match.get("hg")) is int and type(match.get("ag")) is int:
        return None
    goals = record.get("goals") or {}
    h,a = goals.get("home"),goals.get("away")
    return {"st": status, "el": elapsed if type(elapsed) is int and elapsed >= 0 else None,
            "hg": h if type(h) is int and h >= 0 else None,
            "ag": a if type(a) is int and a >= 0 else None,
            "ko": kickoff.isoformat(), "observed": seen.isoformat(), "stale": stale}


SCHEDULE_AGE = timedelta(hours=12)


def _file_time(path):
    import os
    try:
        return datetime.fromtimestamp(os.path.getmtime(path), timezone.utc)
    except (OSError, ValueError, TypeError):
        return None


def participation_fixture(match, now):
    """Best official observation for fan participation, with its real observation time.

    Order: provider fixture caches, the five-minute live feed, then the published prediction
    snapshot (rebuilt from API-Football fixtures every few hours). Each source keeps the time it
    was actually written. Callers decide how old an observation may be for their purpose.
    """
    import os
    import sources

    row, seen = observed_fixture(match)
    candidates = [(row, seen)] if row and seen else []
    mid = str(match["id"])
    entry = (sources.load_live() or {}).get(mid)
    live_seen = _file_time(sources.LIVE_FILE)
    if isinstance(entry, dict) and entry.get("st") and live_seen and archive_policy.instant(entry.get("ko")):
        record = {"fixture": {"id": match["id"], "date": entry["ko"], "status": {"short": entry["st"], "elapsed": entry.get("el")}},
                  "goals": {"home": entry.get("hg"), "away": entry.get("ag")}}
        if entry.get("st") in FINAL and isinstance(entry.get("ft"), (list, tuple)) and len(entry["ft"]) == 2:
            record["score"] = {"fulltime": {"home": entry["ft"][0], "away": entry["ft"][1]}}
        candidates.append((record, live_seen))
    built = _file_time(os.path.join(os.environ.get("PUBLIC_DIR", ""), "data.json"))
    kickoff = archive_policy.instant(match.get("kickoff"))
    if built and kickoff:
        evidence = match.get("settlement") if isinstance(match.get("settlement"), dict) else None
        if evidence and evidence.get("status") in FINAL and isinstance(evidence.get("score"), list):
            h, a = evidence["score"]
            candidates.append(({"fixture": {"id": match["id"], "date": match["kickoff"], "status": {"short": evidence["status"]}},
                                "score": {"fulltime": {"home": h, "away": a}}, "goals": {"home": h, "away": a}}, built))
        elif match.get("hg") is None and kickoff > built:
            candidates.append(({"fixture": {"id": match["id"], "date": match["kickoff"], "status": {"short": "NS"}}}, built))
    candidates = [c for c in candidates if c[1] <= now]
    if not candidates:
        return {}, None
    return max(candidates, key=lambda item: item[1])


def usable(row, seen, now, live_age=timedelta(minutes=3)):
    """Final results stay valid; a scheduled observation is valid for SCHEDULE_AGE; anything else must be fresh."""
    if not row or not seen or seen > now:
        return False
    status = ((row.get("fixture") or {}).get("status") or {}).get("short")
    age = now - seen
    if status in FINAL:
        return True
    if status in ("NS", "TBD"):
        return age <= SCHEDULE_AGE
    return age <= live_age
