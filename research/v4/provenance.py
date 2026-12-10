"""Isolated forecast evidence journal. No serving application integration."""
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import zlib

from .reference.forecast_integrity import canonical, digest, fixture_key, parse_time, score_pair, timestamp

LIVE_MIN = timedelta(hours=22)
LIVE_MAX = timedelta(hours=26)


def clock():
    return datetime.now(timezone.utc)


@contextmanager
def journal(path):
    path = Path(path)
    if not path.exists():
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(fd)
    if path.stat().st_mode & 0o077:
        raise ValueError("Evidence journal requires owner-only permissions")
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript("""
          CREATE TABLE IF NOT EXISTS v3_events (
            id TEXT PRIMARY KEY, kind TEXT NOT NULL, fixture TEXT,
            received_at TEXT, body BLOB NOT NULL
          );
          CREATE INDEX IF NOT EXISTS v3_fixture_events ON v3_events(fixture,kind,received_at);
          CREATE TABLE IF NOT EXISTS v3_forecasts (
            id TEXT PRIMARY KEY, fixture TEXT NOT NULL, kind TEXT NOT NULL,
            cutoff TEXT NOT NULL, issued_at TEXT, published_at TEXT,
            simulated_at TEXT, model_hash TEXT NOT NULL, input_hash TEXT NOT NULL,
            output_hash TEXT NOT NULL, inputs BLOB NOT NULL, output BLOB NOT NULL,
            CHECK ((kind='live' AND issued_at IS NOT NULL AND published_at=issued_at AND simulated_at IS NULL)
             OR (kind='simulation' AND issued_at IS NULL AND published_at IS NULL AND simulated_at IS NOT NULL))
          );
        """)
        with db:
            yield db


def record_event(db, kind, body, fixture=None, received=None):
    stamp = timestamp(received) if received else None
    key = digest([kind, fixture, stamp, body])
    db.execute("INSERT OR IGNORE INTO v3_events VALUES(?,?,?,?,?)",
               (key, kind, fixture, stamp, zlib.compress(canonical(body))))
    return key


def receive(db, endpoint, acquire):
    """Call an authorized transport and timestamp the completed response read."""
    raw = acquire()
    received = clock()
    decoded = json.loads(raw)
    key = record_event(db, "response",
                       {"endpoint": endpoint, "body_sha256": hashlib.sha256(raw).hexdigest(), "payload":decoded},
                       received=received)
    return key, raw


def event(db, key):
    row = db.execute("SELECT kind, fixture, received_at, body FROM v3_events WHERE id=?", (key,)).fetchone()
    if row is None:
        raise ValueError("Unknown evidence event")
    kind, fixture, stamp, blob = row
    return kind, fixture, parse_time(stamp), json.loads(zlib.decompress(blob))


def revision(db, response, fixture, *, scheduled, status, score=None, actual=None):
    """Append normalized provider evidence. Scheduled time never supplies actual kickoff."""
    kind, _, received, evidence = event(db, response)
    kickoff = parse_time(scheduled)
    actual_kickoff = parse_time(actual)
    if kind != "response" or received is None or kickoff is None:
        raise ValueError("Revision requires a received response and a zoned scheduled kickoff")
    matched=[]
    for row in evidence["payload"].get("response", []):
        info, teams = row["fixture"], row["teams"]
        key = fixture_key("api-football", info["id"], row["league"]["id"],
                          teams["home"]["id"], teams["away"]["id"])
        if key == fixture:
            matched.append((info, row.get("score", {}).get("fulltime", {})))
    if len(matched)!=1:
        raise ValueError("Missing or ambiguous provider fixture identity")
    info, regulation = matched[0]
    if (parse_time(info.get("date"))!=kickoff or info.get("status", {}).get("short")!=status
            or (actual is not None and parse_time(info.get("actual_kickoff"))!=actual_kickoff)
            or (score is not None and tuple(score)!=(regulation.get("home"),regulation.get("away")))):
        raise ValueError("Revision differs from the captured response")
    if actual is not None and (actual_kickoff is None or actual_kickoff > received):
        raise ValueError("Invalid actual kickoff evidence")
    if score is not None and (not score_pair(score) or status not in {"FT","AET","PEN"}
                              or actual_kickoff is None or received-actual_kickoff < timedelta(minutes=90)):
        raise ValueError("Regulation score requires verified actual kickoff and a terminal result")
    return record_event(db, "result" if score is not None else "schedule",
                        {"response":response,"scheduled":timestamp(kickoff),"status":status,
                         "regulation_score":list(score) if score is not None else None,
                         "actual":timestamp(actual_kickoff) if actual_kickoff else None},
                        fixture, received)


def model_hash(paths):
    return digest({Path(p).name: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in paths})


def publish(path, content):
    """Atomically publish a private isolated artifact and observe completion."""
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(canonical(content))
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(temporary,path)
            descriptor = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
            return clock()
        finally:
            temporary.unlink(missing_ok=True)


def forecast(db, fixture, cutoff, inputs, model, predict, *, target=None, output=None, simulated=None):
    """Record deterministic forecast inputs. Actual issuance follows successful publication."""
    feature_hash = digest(inputs)
    if simulated is None:
        kind, match, received, schedule = event(db, target)
        scheduled = parse_time(schedule["scheduled"])
        if kind!="schedule" or match!=fixture or schedule["status"]!="NS" or not received<=cutoff:
            raise ValueError("Target schedule is unavailable at cutoff")
        revisions = db.execute(
            "SELECT id,received_at FROM v3_events WHERE fixture=? AND kind IN ('schedule','result') "
            "AND received_at<=? ORDER BY received_at DESC LIMIT 2",
            (fixture,timestamp(cutoff))).fetchall()
        if not revisions or revisions[0][0]!=target or (len(revisions)>1 and revisions[0][1]==revisions[1][1]):
            raise ValueError("Target schedule was superseded or ambiguous at cutoff")
        for key in inputs["feature_events"]:
            event_kind, source_fixture, run_received, _ = event(db, key)
            if (event_kind!="result" or run_received is None or run_received>cutoff
                    or source_fixture==fixture):
                raise ValueError("Ineligible pre-kickoff feature")
        current = clock()
        if not cutoff<=current or not LIVE_MIN <= scheduled-current <= LIVE_MAX:
            raise ValueError("Outside the frozen forecast horizon")
    elif output is not None or cutoff>simulated:
        raise ValueError("Simulations cannot publish or precede their feature cutoff")
    payload = predict(inputs)
    output_hash = digest(payload)
    forecast_id = digest([fixture,timestamp(cutoff),target,model,feature_hash,
                          timestamp(simulated) if simulated else None])
    if db.execute("SELECT 1 FROM v3_forecasts WHERE id=?", (forecast_id,)).fetchone():
        return forecast_id
    issued = publish(output,payload) if simulated is None else None
    if issued is not None and not LIVE_MIN <= scheduled-issued <= LIVE_MAX:
        raise ValueError("Publication completed outside the horizon. No eligible forecast was journaled.")
    stamp = timestamp(issued) if issued else None
    db.execute("INSERT INTO v3_forecasts VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
               (forecast_id,fixture,"live" if issued else "simulation",timestamp(cutoff),stamp,stamp,
                timestamp(simulated) if simulated else None,model,feature_hash,output_hash,
                zlib.compress(canonical(inputs)),zlib.compress(canonical(payload))))
    return forecast_id


def replay(db, forecast_id, expected_model_hash, predict):
    row = db.execute("SELECT model_hash,input_hash,output_hash,inputs,output FROM v3_forecasts WHERE id=?",
                     (forecast_id,)).fetchone()
    if row is None or row[0]!=expected_model_hash:
        return False
    source, output = (json.loads(zlib.decompress(blob)) for blob in row[3:])
    return digest(source)==row[1] and digest(output)==row[2] and digest(predict(source))==row[2]


def settle(db, forecast_id, observation):
    kind, fixture, received, result = event(db, observation)
    row = db.execute("SELECT fixture,issued_at FROM v3_forecasts WHERE id=?", (forecast_id,)).fetchone()
    if kind!="result" or row is None or row[0]!=fixture or row[1] is None:
        return None
    latest = db.execute("SELECT id FROM v3_events WHERE fixture=? AND kind IN ('result','schedule') "
                        "ORDER BY received_at DESC LIMIT 2",(fixture,)).fetchall()
    if not latest or latest[0][0]!=observation:
        return None
    if len(latest)>1 and event(db,latest[1][0])[2]==received:
        return None
    actual = parse_time(result["actual"])
    issued = parse_time(row[1])
    if not LIVE_MIN <= actual-issued <= LIVE_MAX:
        return None
    return result["regulation_score"]
