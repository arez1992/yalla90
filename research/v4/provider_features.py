"""Conservative point-in-time joins for normalized API-Football observations."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isfinite

TERMINAL = {"FT", "AET", "PEN"}
MIN_RESULT_DELAY = timedelta(minutes=90)
LABELS = {"expected goals": "xg", "expected_goals": "xg", "total shots": "shots",
          "shots on goal": "shots_on_target", "goalkeeper saves": "saves",
          "ball possession": "possession_pct"}


@dataclass(frozen=True)
class PriorFixture:
    fixture_id: int
    team_id: int
    opponent_id: int
    kickoff: datetime
    result_received: datetime
    stats_received: datetime
    values: dict


def fixture_stats(row):
    """Parse raw team statistics. Omit missing, conflicting and invalid observations."""
    values = {}
    conflicts = set()
    for item in row.get("statistics", []):
        metric = LABELS.get(str(item.get("type", "")).strip().lower())
        value = item.get("value")
        if not metric or value is None or isinstance(value, bool):
            continue
        if isinstance(value, str) and value.endswith("%"):
            if metric != "possession_pct":
                continue
            value = value[:-1]
        try:
            value = float(value)
        except (TypeError, ValueError, OverflowError):
            continue
        if not isfinite(value) or value < 0 or (metric == "possession_pct" and value > 100):
            continue
        if metric in {"shots", "shots_on_target", "saves"} and not value.is_integer():
            continue
        if metric in values and values[metric] != value:
            conflicts.add(metric)
        values[metric] = value
    return {metric: value for metric, value in values.items() if metric not in conflicts}


def checked_time(value):
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("An explicit timezone is required for provider evidence")
    return value


def previous_fixture(fixture, team_rows, result_received, stats_received):
    """Join only an authoritative terminal result and its two uniquely identified teams.

    Callers must supply a statistics response bound to this fixture's request ID.
    Schedule is used for a minimum delay screen and never labeled actual kickoff.
    """
    result_received, stats_received = map(checked_time, (result_received, stats_received))
    info = fixture["fixture"]
    kickoff = checked_time(datetime.fromisoformat(info["date"]))
    if (info["status"]["short"] not in TERMINAL or
            min(result_received, stats_received) < kickoff + MIN_RESULT_DELAY):
        return ()
    score = fixture.get("score", {}).get("fulltime") or {}
    if not all(type(score.get(side)) is int and score[side] >= 0 for side in ("home", "away")):
        return ()
    home, away = (fixture["teams"][side]["id"] for side in ("home", "away"))
    teams = {row["team"]["id"]: fixture_stats(row) for row in team_rows}
    if home == away or len(team_rows) != 2 or set(teams) != {home, away}:
        return ()
    result = []
    for team, opponent in ((home, away), (away, home)):
        values = teams[team].copy()
        if "xg" in teams[opponent]:
            values["xga"] = teams[opponent]["xg"]
        result.append(PriorFixture(info["id"], team, opponent, kickoff, result_received,
                                   stats_received, values))
    return tuple(result)


def rolling_team_features(observations, target, team, cutoff, window=10):
    """Return counts and observed means. Keep revised evidence and target rows out."""
    cutoff = checked_time(cutoff)
    if window < 1:
        raise ValueError("Window must be positive")
    latest = {}
    ambiguous = set()
    for row in observations:
        if row.fixture_id == target or row.team_id != team or row.kickoff >= cutoff:
            continue
        available = max(row.result_received, row.stats_received)
        if available > cutoff:
            continue
        previous = latest.get(row.fixture_id)
        if previous is None or available > previous[0]:
            latest[row.fixture_id] = (available, row)
            ambiguous.discard(row.fixture_id)
        elif available == previous[0] and row != previous[1]:
            ambiguous.add(row.fixture_id)
    prior = sorted((row for key, (_, row) in latest.items() if key not in ambiguous),
                   key=lambda row: (row.kickoff, row.fixture_id), reverse=True)[:window]
    metrics = {}
    for row in prior:
        for metric, value in row.values.items():
            metrics.setdefault(metric, []).append(value)
    return {name: {"mean": sum(values) / len(values), "count": len(values)}
            for name, values in sorted(metrics.items())}
