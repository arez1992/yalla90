"""Timestamp eligibility rules and private, append-only forecast evidence."""
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import zlib

UTC = timezone.utc
FINAL = {"FT", "AET", "PEN"}
MIN_RESULT_AGE = timedelta(minutes=90)
BASELINE = "poisson-dixon-coles@23e13a545107d2e2e227038c30f8572e90f4567e"


def parse_time(value):
    if not isinstance(value, str):
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return stamp.astimezone(UTC) if stamp.tzinfo is not None else None
    except (OverflowError, ValueError):
        return None


def timestamp(value):
    if value.tzinfo is None:
        raise ValueError("An explicit timezone is required")
    return value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def score_pair(score):
    return (isinstance(score, (list, tuple)) and len(score) == 2
            and all(type(goal) is int and goal >= 0 for goal in score))


def result_ready(kickoff, not_before=None):
    start = parse_time(kickoff)
    if start is None:
        return None
    floor = parse_time(not_before)
    if not_before is not None and floor is None:
        return None
    try:
        earliest = start + MIN_RESULT_AGE
    except OverflowError:
        return None
    return max(earliest, floor) if floor else earliest


def eligible_result(match, cutoff, *, historical=False):
    if not score_pair((match.get("hg"), match.get("ag"))):
        return False
    status = match.get("status")
    if status not in FINAL and not (historical and status is None):
        return False
    ready = result_ready(match.get("kickoff"), match.get("result_not_before"))
    if ready is None or ready > cutoff:
        return False
    observed = parse_time(match.get("result_observed_at"))
    if observed is None:
        # An explicitly imported score-only historical dataset may have no receipt log.
        return historical and "result_observed_at" not in match
    return ready <= observed <= cutoff


def eligible_xg(match, cutoff):
    if not all(type(match.get(k)) in (int, float) and math.isfinite(match[k]) and match[k] >= 0
               for k in ("hx", "ax")):
        return False
    observed = parse_time(match.get("xg_observed_at"))
    if observed is None:
        return False
    ready = result_ready(match.get("kickoff"), match.get("result_not_before"))
    return ready is not None and ready <= observed <= cutoff


def live_result(observation, cutoff):
    score = observation.get("ft")
    if not score_pair(score):
        return None
    result = {
        "kickoff": observation.get("ko"), "status": observation.get("st"),
        "hg": score[0], "ag": score[1],
        "result_observed_at": observation.get("observed_at"),
        "result_source": "api-football/live",
    }
    return result if eligible_result(result, cutoff) else None


def canonical(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


@contextmanager
def archive_lock(archive_path, *, blocking=True):
    path = Path(archive_path).with_suffix(".lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        yield


@contextmanager
def journal(archive_path):
    path = Path(archive_path).with_name("forecast-provenance.sqlite3")
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=30)) as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS replay_runs (
            id TEXT PRIMARY KEY, cutoff TEXT NOT NULL, engine TEXT NOT NULL,
            inputs BLOB NOT NULL, expected_digest TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS forecasts (
            id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES replay_runs(id),
            fixture_key TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('live','backfill')),
            kickoff TEXT NOT NULL, issued_at TEXT, simulated_at TEXT, feature_cutoff TEXT NOT NULL,
            payload TEXT NOT NULL,
            CHECK ((kind='live' AND issued_at IS NOT NULL AND simulated_at IS NULL)
                OR (kind='backfill' AND issued_at IS NULL AND simulated_at IS NOT NULL))
        );
        CREATE INDEX IF NOT EXISTS forecasts_fixture ON forecasts(fixture_key);
        CREATE TABLE IF NOT EXISTS result_revisions (
            id INTEGER PRIMARY KEY, fixture_key TEXT NOT NULL, kickoff TEXT NOT NULL,
            status TEXT NOT NULL, home_goals INTEGER NOT NULL, away_goals INTEGER NOT NULL,
            observed_at TEXT NOT NULL, recorded_at TEXT NOT NULL, source TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS result_fixture ON result_revisions(fixture_key,id);
        CREATE TABLE IF NOT EXISTS legacy_archive (
            fixture_id TEXT PRIMARY KEY, captured_at TEXT NOT NULL, payload TEXT NOT NULL
        );
        """)
        c.execute("PRAGMA foreign_keys=ON")
        with c:
            yield c


def preserve_legacy(conn, archive, captured_at):
    conn.executemany("INSERT OR IGNORE INTO legacy_archive VALUES(?,?,?)", (
        (mid, captured_at, canonical(row).decode()) for mid, row in archive.items()
        if row.get("forecast_kind") in (None, "legacy_unknown", "legacy_backfill")
    ))


def record_revisions(conn, records, recorded_at):
    for fixture_key, result in records:
        values = (result["kickoff"], result["status"], result["hg"], result["ag"])
        observed = result["result_observed_at"]
        previous = conn.execute(
            "SELECT kickoff,status,home_goals,away_goals,observed_at FROM result_revisions "
            "WHERE fixture_key=? ORDER BY id DESC LIMIT 1", (fixture_key,)
        ).fetchone()
        if previous and (parse_time(previous[4]) >= parse_time(observed) or previous[:4] == values):
            continue
        conn.execute(
            "INSERT INTO result_revisions(fixture_key,kickoff,status,home_goals,away_goals,observed_at,recorded_at,source) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (fixture_key, *values, observed, recorded_at, result["result_source"]),
        )


def fixture_key(source, fixture_id, league, home, away):
    return f"{source}:{fixture_id}:{digest([str(league), str(home), str(away)])}"


def result_history(conn):
    return {row[0]: dict(zip(("kickoff", "status", "hg", "ag", "result_observed_at", "result_source"), row[1:]))
            for row in conn.execute(
                "SELECT r.fixture_key,r.kickoff,r.status,r.home_goals,r.away_goals,r.observed_at,r.source "
                "FROM result_revisions r JOIN (SELECT MAX(id) id FROM result_revisions GROUP BY fixture_key) latest "
                "ON r.id=latest.id")}


def use_result_history(matches, source, conn, cutoff):
    history = result_history(conn)
    for m in matches:
        if not eligible_result(m, cutoff):
            continue
        key = fixture_key(source, m["id"], m["league"], m["hk"], m["ak"])
        previous = history.get(key)
        if not previous or not eligible_result(previous, cutoff):
            continue
        fields = ("kickoff", "status", "hg", "ag")
        if (all(previous[k] == m[k] for k in fields)
                or parse_time(previous["result_observed_at"]) >= parse_time(m["result_observed_at"])):
            m.update(previous)


def engine_revision():
    root = Path(__file__).resolve().parent
    files = ("model.py", "predict.py", "forecast_integrity.py", "sources.py", "teams.py")
    return digest({name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in files})


def record_run(conn, run_id, cutoff, inputs, expected_digest):
    conn.execute("INSERT OR IGNORE INTO replay_runs VALUES(?,?,?,?,?)",
                 (run_id, cutoff, engine_revision(), zlib.compress(json.dumps(inputs, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()), expected_digest))


def record_forecast(conn, run_id, fixture_key, metadata, payload):
    conn.execute("INSERT OR IGNORE INTO forecasts VALUES(?,?,?,?,?,?,?,?,?)",
                 (metadata["forecast_id"], run_id, fixture_key, metadata["forecast_kind"],
                  metadata["forecast_kickoff"], metadata.get("issued_at"), metadata.get("simulated_at"),
                  metadata["feature_cutoff_at"], canonical(payload).decode()))
