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
