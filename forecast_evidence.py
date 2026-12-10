"""Private, append-only issuance and settlement evidence for unchanged public forecasts."""
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sqlite3
import zlib

import archive_policy

UTC = timezone.utc
MAX_BYTES = 16 * 1024 * 1024
MIN_FREE = 256 * 1024 * 1024
PUBLIC_FIELDS = ("pH", "pD", "pA", "score", "o25", "btts", "xh", "xa", "tip")
SCHEMA = """
CREATE TABLE IF NOT EXISTS issuance (
    id TEXT PRIMARY KEY, fixture TEXT NOT NULL, competition TEXT NOT NULL,
    home TEXT NOT NULL, away TEXT NOT NULL, scheduled TEXT NOT NULL,
    issued TEXT NOT NULL, features_ready TEXT NOT NULL, model TEXT NOT NULL,
    features TEXT NOT NULL, horizon TEXT NOT NULL, payload BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS issuance_fixture ON issuance(fixture);
CREATE TABLE IF NOT EXISTS final_revision (
    id TEXT PRIMARY KEY, issuance TEXT NOT NULL REFERENCES issuance(id),
    source TEXT NOT NULL, observed TEXT NOT NULL, actual TEXT, status TEXT NOT NULL,
    home INTEGER, away INTEGER, settlement_eligible INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS revision_history ON final_revision(issuance,observed);
"""


def encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":")).encode()


def digest(data):
    return sha256(encode(data)).hexdigest()


def timestamp(value):
    if value.utcoffset() is None:
        raise ValueError("Evidence timestamps must have an offset")
    return value.astimezone(UTC).isoformat(timespec="microseconds")


def horizon(kickoff, issued):
    lead = kickoff-issued
    if timedelta(hours=22) <= lead <= timedelta(hours=26):
        return "24h"
    if timedelta(minutes=30) <= lead <= timedelta(minutes=90):
        return "late-baseline"
    return "other"


def enabled():
    return os.environ.get("ENABLE_FORECAST_EVIDENCE") == "1"


def default_path():
    return Path(__file__).parent / "private/v5-forecast-evidence.sqlite"


@contextmanager
def journal(location):
    location = Path(location)
    if not location.parent.is_dir() or shutil.disk_usage(location.parent).free < MIN_FREE:
        raise ValueError("Insufficient evidence storage")
    if not location.exists():
        try:
            os.close(os.open(location, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        except FileExistsError:
            pass
    if location.is_symlink() or location.stat().st_mode & 0o077:
        raise ValueError("Evidence journal must have private permissions")
    with closing(sqlite3.connect(location, timeout=2)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        pages = MAX_BYTES // db.execute("PRAGMA page_size").fetchone()[0]
        db.execute(f"PRAGMA max_page_count={pages}")
        db.executescript(SCHEMA)
        for table in ("issuance", "final_revision"):
            for op in ("UPDATE", "DELETE"):
                db.execute(f"CREATE TRIGGER IF NOT EXISTS immutable_{table}_{op} BEFORE {op} ON {table} "
                           "BEGIN SELECT RAISE(ABORT, 'immutable evidence'); END")
        with db:
            yield db


def model_identifier():
    """Identify exactly the production model code and configured feature logic."""
    root = Path(__file__).parent
    return digest([sha256((root / name).read_bytes()).hexdigest() for name in
                   ("predict.py", "model.py", "sources.py", "config.py")])


def capture(location, published, premium, feature_id, ready, issued):
    """Capture only predictions that the real build has already published.

    Build-input observation does not prove each historical provider feature's
    original availability. This journal does not mark rows eligible for model
    comparison on that basis.
    """
    if ready > issued:
        raise ValueError("Feature snapshot became available after issuance")
    model_id = model_identifier()
    count = 0
    with journal(location) as db:
        for match in published.get("matches", []):
            fixture = str(match["id"])
            kickoff = archive_policy.instant(match.get("kickoff"))
            if not fixture.isdecimal() or kickoff is None or kickoff <= issued:
                continue
            output = premium["matches"].get(fixture)
            if not output or not all(field in output for field in PUBLIC_FIELDS):
                continue
            values = {key: output[key] for key in PUBLIC_FIELDS}
            row = (fixture, str(match["league"]), str(match["hk"]), str(match["ak"]),
                   timestamp(kickoff), timestamp(issued), timestamp(ready), model_id, feature_id,
                   horizon(kickoff, issued))
            identifier = digest([row, values])
            count += db.execute("INSERT OR IGNORE INTO issuance VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                                (identifier, *row, zlib.compress(encode(values)))).rowcount
    return count


def observe(db, source, received, fixture):
    """Capture result revisions from verified fixture identity and provider periods.

    Provider first-period start is required to score an observation. Missing
    clock evidence leaves the result recorded but ineligible.
    """
    obj = fixture["fixture"]
    status = obj["status"]["short"]
    finals = {"FT", "AET", "PEN"}
    cancelled = {"PST", "CANC", "ABD", "AWD", "WO", "SUSP", "INT"}
    if status not in finals | cancelled:
        return
    teams = fixture["teams"]
    identity = (str(obj["id"]), str(fixture["league"]["id"]),
                str(teams["home"]["id"]), str(teams["away"]["id"]))
    scheduled = archive_policy.instant(obj.get("date"))
    start = (obj.get("periods") or {}).get("first")
    actual = datetime.fromtimestamp(start, UTC) if type(start) is int and 0 < start < 4102444800 else None
    scores = (fixture.get("score") or {}).get("fulltime") or {}
    h, a = scores.get("home"), scores.get("away")
    valid_score = all(type(n) is int and n >= 0 for n in (h,a))
    if not valid_score or status not in finals:
        h = a = None
    observed = timestamp(received)
    for key, expected, raw_issued, group in db.execute(
        "SELECT id,scheduled,issued,horizon FROM issuance WHERE fixture=? AND competition=? AND home=? AND away=?",
        identity
    ):
        issued = archive_policy.instant(raw_issued)
        eligible = bool(
            scheduled and timestamp(scheduled) == expected and actual and h is not None
            and status in finals and actual < received and issued < actual
            and received-actual >= timedelta(minutes=90)
            and group == "24h" and horizon(actual, issued) == "24h"
        )
        firm_start = timestamp(actual) if actual else None
        values = firm_start, status, h, a, int(eligible)
        latest = db.execute("SELECT actual,status,home,away,settlement_eligible FROM final_revision "
                            "WHERE issuance=? ORDER BY observed DESC LIMIT 1", (key,)).fetchone()
        if latest == values:
            continue
        revision = (key, source, observed, *values)
        db.execute("INSERT OR IGNORE INTO final_revision VALUES(?,?,?,?,?,?,?,?,?)",
                   (digest(revision), *revision))


def reconcile(location, source_db):
    """Replay authenticated Match Center fixture receipts into the private ledger."""
    location = Path(location)
    if not location.exists() or not Path(source_db).exists():
        return
    uri = Path(source_db).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=2)) as source, journal(location) as dest:
        dest.execute("CREATE TABLE IF NOT EXISTS processed(id TEXT PRIMARY KEY)")
        for identifier, raw_time, checksum, blob in source.execute(
            "SELECT identifier,received,digest,payload FROM receipts WHERE key LIKE 'fixtures?id=%' ORDER BY received"
        ):
            if dest.execute("SELECT 1 FROM processed WHERE id=?", (identifier,)).fetchone():
                continue
            raw = zlib.decompress(blob)
            received = archive_policy.instant(raw_time)
            if received and sha256(raw).hexdigest() == checksum:
                for fixture in json.loads(raw):
                    try:
                        observe(dest, identifier, received, fixture)
                    except (KeyError, TypeError, ValueError):
                        continue
            dest.execute("INSERT OR IGNORE INTO processed VALUES(?)", (identifier,))
