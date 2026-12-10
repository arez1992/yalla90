"""Gate public predictions on positively verified terminal score evidence."""
from datetime import datetime
from functools import lru_cache
import json
from pathlib import Path

FINISHED = {"FT", "AET", "PEN"}


def instant(value):
    try:
        parsed = datetime.fromisoformat(value)
        return parsed if parsed.utcoffset() is not None else None
    except (TypeError, ValueError):
        return None


def final_score(kickoff, status, scores, expected, now):
    actual, original = instant(kickoff), instant(expected)
    if not (actual and actual == original and actual < now and status in FINISHED):
        return None
    if not isinstance(scores, (tuple, list)) or len(scores) != 2:
        return None
    if any(type(score) is not int or score < 0 for score in scores):
        return None
    return tuple(scores)


def settle(row, kickoff, status, scores, now):
    """Record terminal evidence without correcting past scores or rewriting picks."""
    evidence = final_score(kickoff, status, scores, row["kickoff"], now)
    old = row.get("hg"), row.get("ag")
    if evidence is None or (old != (None, None) and old != evidence):
        block(row)
        return
    row.pop("settlement_blocked", None)
    row["hg"], row["ag"] = evidence
    row["settlement"] = {"status": status, "kickoff": kickoff, "score": list(evidence)}


def block(row):
    row.pop("settlement", None)
    row["settlement_blocked"] = True


def settle_live(row, entry, now):
    settle(row, entry.get("ko"), entry.get("st"), entry.get("ft"), now)


def eligible(row, now, live=None):
    if row.get("settlement_blocked"):
        return False
    scores = row.get("hg"), row.get("ag")
    if live is not None:
        if not isinstance(live, dict):
            return False
        return final_score(live.get("ko"), live.get("st"), live.get("ft"), row["kickoff"], now) == scores
    evidence = row.get("settlement")
    return isinstance(evidence, dict) and final_score(
        evidence.get("kickoff"), evidence.get("status"), evidence.get("score"), row["kickoff"], now
    ) == scores


@lru_cache(maxsize=4)
def read_evidence(file, revision):
    return json.loads(file.read_bytes())


def live_evidence(filename):
    """Read the existing local live cache, invalidated whenever it changes."""
    file = Path(filename)
    try:
        stat = file.stat()
        data = read_evidence(file, (stat.st_mtime_ns, stat.st_ino, stat.st_size))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def public_past(rows, live, now):
    return [row for row in rows if eligible(row, now, live.get(str(row["id"])))]
