"""Bounded shared Match Center cache. Web requests open it read-only."""
from contextlib import closing
from datetime import datetime, timezone
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sqlite3
import time
from urllib.parse import urlencode
import zlib

import config
import sys

RESERVE = 1700
LIVE_FLOOR = 500   # live match pages may still use the reserve down to this (a few dozen batched requests a day)
URGENCY = {}   # fixture id -> 0 live/just finished, 1 near, 2 other
PLAYER_FIXTURES = set()
LEAGUE_SEASONS = {}   # big leagues -> current season, for the home tables and top-scorer slides (set by the server)   # the day's analysed fixtures; set by the server from auto_analysis.picked_ids
CAP = 4500     # daily attempts; RESERVE still protects the main prediction quota
BACKGROUND_CAP = 2400   # of which enrichment (not live / just finished) may use, spread over the day
MAX_DB = 512 * 1024 * 1024
MIN_DISK = 256 * 1024 * 1024
MAX_PAYLOAD = 4 * 1024 * 1024
RECEIPT_PAGES_HEADROOM = 2 * 1024 * 1024
RETENTION = 7 * 86400
PRIORITY = ("fixtures", "fixtures/lineups", "fixtures/events", "fixtures/statistics",
            "fixtures/players", "injuries", "fixtures/headtohead", "standings", "players", "transfers", "players/topscorers", "players/topassists",
            "teams/statistics", "teams", "coachs", "players/squads")
SCHEMA = """
CREATE TABLE IF NOT EXISTS responses (
    key TEXT PRIMARY KEY, received INTEGER NOT NULL, data BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS mc_expiration ON responses(received);
CREATE TABLE IF NOT EXISTS receipts (
    identifier TEXT PRIMARY KEY, key TEXT NOT NULL, received TEXT NOT NULL,
    digest TEXT NOT NULL, payload BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS mc_receipt_time ON receipts(key, received);
CREATE TRIGGER IF NOT EXISTS mc_receipt_no_delete BEFORE DELETE ON receipts
BEGIN SELECT RAISE(ABORT, 'Immutable provider receipt'); END;
CREATE TRIGGER IF NOT EXISTS mc_receipt_no_update BEFORE UPDATE ON receipts
BEGIN SELECT RAISE(ABORT, 'Immutable provider receipt'); END;
CREATE TABLE IF NOT EXISTS quota (
    day TEXT PRIMARY KEY, attempts INTEGER NOT NULL, remaining INTEGER NOT NULL,
    resume INTEGER NOT NULL
);
"""


def path():
    return Path(os.environ.get("MATCH_DATA_CACHE", str(Path(__file__).parent / "private/match-center.sqlite")))


def stamp():
    return int(time.time())


def cache_key(endpoint, params):
    return endpoint + "?" + urlencode(sorted(params.items()))


def read_observed(endpoint, params):
    try:
        uri = path().resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=.15)) as db:
            row = db.execute("SELECT data,received FROM responses WHERE key=? AND received>=?",
                             (cache_key(endpoint, params), stamp()-RETENTION)).fetchone()
        return (json.loads(zlib.decompress(row[0])), row[1]) if row else (None, None)
    except (OSError, sqlite3.Error, ValueError, zlib.error):
        return None, None


def read(endpoint, params):
    return read_observed(endpoint, params)[0]


def fetch(key, endpoint, params):
    from urllib.request import build_opener, HTTPRedirectHandler, Request

    class DenyRedirect(HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    url = "https://v3.football.api-sports.io/" + cache_key(endpoint, params)
    req = Request(url, headers={"x-apisports-key": key, "Accept": "application/json"})
    with build_opener(DenyRedirect()).open(req, timeout=12) as response:
        body = response.read(MAX_PAYLOAD+1)
        headers = response.headers
    if len(body) > MAX_PAYLOAD:
        raise ValueError("Payload limit exceeded")
    data = json.loads(body)
    if data.get("errors"):
        raise ValueError("Provider response error")
    daily = int(headers["x-ratelimit-requests-remaining"])
    minute = int(headers["x-ratelimit-remaining"])
    if minute < 2 or daily < 0:
        raise ValueError("Provider quota unavailable")
    if endpoint == "status":
        data = data["response"]
        if data["subscription"]["active"] is not True:
            raise ValueError("Inactive provider account")
        return None, min(daily, data["requests"]["limit_day"] - data["requests"]["current"])
    if endpoint == "teams/statistics" and isinstance(data.get("response"), dict):
        return [data["response"]], daily             # the only endpoint that answers with one object
    if not isinstance(data.get("response"), list):
        raise ValueError("Unexpected provider payload")
    return data["response"], daily


def jobs(matches, now):
    """Small active/recent window. Detailed refresh needs no visitor signal."""
    yield from _match_jobs(matches, now)
    try:
        import team_compare
        for endpoint, params, ttl in list(team_compare.DEMAND.values())[:team_compare.DEMAND_CAP]:
            yield endpoint, params, ttl                                          # team comparison: info, squad, season stats
    except Exception:
        pass
    try:
        import compare
        for pid, season in list(compare.DEMAND.items())[:compare.DEMAND_CAP]:
            yield "players", {"id": str(pid), "season": season}, 3 * 86400   # player comparison: season record + bio
    except Exception:
        pass
    yield from squad_jobs(matches)
    for lid, season in LEAGUE_SEASONS.items():
        yield "standings", {"league": str(lid), "season": season}, 6 * 3600
        yield "players/topscorers", {"league": str(lid), "season": season}, 12 * 3600
        yield "players/topassists", {"league": str(lid), "season": season}, 12 * 3600


SQUAD_LEAGUES = ("39", "140", "78", "135", "61", "88", "94", "144", "203")   # big five + Eredivisie, Primeira, Pro League, Süper Lig
SQUAD_PAGES = 3          # players?team= answers 20 players a page; three pages cover a first-team squad and its young players
SQUAD_TTL = 5 * 86400    # under RETENTION, so a squad's season record is always on hand


def squad_jobs(matches):
    """Every player's season record for the clubs of the strongest leagues (players?team=&season=), so the Wonderkids
    Index and player comparisons see whole squads, not only the scorer and assist leaders. ~100 requests a day."""
    seasons = {str(k): v for k, v in LEAGUE_SEASONS.items()}
    teams = {}
    for row in matches:
        lid = str(row.get("league", ""))
        if lid in SQUAD_LEAGUES and lid in seasons:
            for side in ("hk", "ak"):
                t = str(row.get(side) or "")
                if t.isdecimal():
                    teams.setdefault(t, seasons[lid])
    for t, season in sorted(teams.items()):
        for page in range(1, SQUAD_PAGES + 1):
            params = {"team": t, "season": season} if page == 1 else {"team": t, "season": season, "page": str(page)}
            yield "players", params, SQUAD_TTL


def _match_jobs(matches, now):
    historical_jobs = 0
    for row in sorted(matches, key=lambda m: m["kickoff"], reverse=True):
        mid, lid = str(row["id"]), str(row["league"])
        if not mid.isdecimal() or not lid.isdecimal():
            continue
        kickoff = datetime.fromisoformat(row["kickoff"].replace("Z", "+00:00"))
        age = (now - kickoff).total_seconds()
        if not -26*3600 <= age <= 3*86400:
            continue
        historical = age > 8*3600
        if historical:
            if historical_jobs >= 4:
                continue
            historical_jobs += 1
        live = 0 <= age <= 3*3600
        near = -3*3600 <= age <= 4*3600
        URGENCY[mid] = 0 if -1800 <= age <= 4*3600 else 1 if near else 2
        yield "fixtures", {"id": mid}, 180 if live else RETENTION if historical else 3600
        if near or historical:
            # Line-ups are published ~1 hour before kick-off: refresh every 15 minutes until the match is old,
            # so an early empty answer is never kept for a day.
            yield "fixtures/lineups", {"fixture": mid}, RETENTION if historical else 900
        if age >= 0:
            for endpoint in ("fixtures/events", "fixtures/statistics", "fixtures/players"):
                yield endpoint, {"fixture": mid}, 300 if live else RETENTION if historical else 7200
        if age < 0:
            yield "injuries", {"fixture": mid}, 7200
        if age < 0:
            # Transfer News desk: each club's completed moves, refreshed every 3 days for clubs playing soon.
            for team in (row["hk"], row["ak"]):
                if str(team).isdecimal():
                    yield "transfers", {"team": str(team)}, 3 * 86400
        if str(row["hk"]).isdecimal() and str(row["ak"]).isdecimal():
            yield "fixtures/headtohead", {"h2h": f"{row['hk']}-{row['ak']}", "last": 5}, 86400
        # Use the season verified by this fixture response rather than calendar inference.
        fixtures = read("fixtures", {"id": mid}) or []
        leagues = [f.get("league", {}) for f in fixtures if str(f.get("fixture", {}).get("id")) == mid]
        if len(leagues) == 1 and str(leagues[0].get("id")) == lid and type(leagues[0].get("season")) is int:
            yield "standings", {"league": lid, "season": leagues[0]["season"]}, 6*3600
            # Season player statistics for analysis (key players, absence impact): major leagues, next 26 hours.
            # Analysis v2: each club's last five competition matches (players, line-ups, statistics).
            if age < 0 and mid in PLAYER_FIXTURES:
                try:
                    import analysis_v2
                    for past in analysis_v2.needed(row):
                        URGENCY.setdefault(past, 1)
                        for endpoint in ("fixtures/players", "fixtures/lineups", "fixtures/statistics"):
                            yield endpoint, {"fixture": past}, RETENTION
                except Exception:
                    pass
            if age < 0 and mid in PLAYER_FIXTURES:
                for team in (row["hk"], row["ak"]):
                    if str(team).isdecimal():
                        for page in (1, 2):
                            yield "players", {"team": str(team), "season": leagues[0]["season"], "page": page}, 86400


FINAL = {"FT", "AET", "PEN", "AWD", "WO", "CANC", "PST", "ABD"}
BATCH = 20          # API-Football fixtures?ids= returns up to 20 complete fixtures (events, line-ups, statistics, players)
BATCHES_PER_PASS = 2
LAST = {"skip": ""}
LIVE_EVERY = 150    # seconds between full refreshes of a live match (one request covers 20 live matches)


def _goals_match(fixture):
    """The goal events add up to the score (the provider sometimes publishes the last goal's event late)."""
    goals = fixture.get("goals") or {}
    if goals.get("home") is None or goals.get("away") is None:
        return True
    n = sum(1 for e in fixture.get("events") or [] if e.get("type") == "Goal" and e.get("detail") != "Missed Penalty"
            and "Shootout" not in (e.get("comments") or ""))
    return n >= goals["home"] + goals["away"]


def _complete(fixture, received, kickoff):
    """True when a stored fixture record no longer needs a refresh."""
    status = ((fixture.get("fixture") or {}).get("status") or {}).get("short")
    if status not in FINAL:
        return False
    if status in ("PST", "CANC", "ABD", "AWD", "WO"):
        return True
    has_detail = bool(fixture.get("events")) and bool(fixture.get("lineups")) and _goals_match(fixture)
    # Fetched after the final whistle with full details, or the provider has had 6 hours to publish them.
    return has_detail or received >= kickoff + 8 * 3600


def batch_targets(db, matches, now):
    """Fixture ids to refresh with one fixtures?ids= request: live matches (always, every LIVE_EVERY seconds), records
    finished in the last 3 days that lack events/line-ups, and matches starting within 75 minutes with no line-ups."""
    clock, out = stamp(), []
    for row in matches:
        mid = str(row.get("id", ""))
        if not mid.isdecimal():
            continue
        try:
            kick = datetime.fromisoformat(row["kickoff"].replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue
        age, ko = (now - kick).total_seconds(), int(kick.timestamp())
        stored = db.execute("SELECT data,received FROM responses WHERE key=?", (cache_key("fixtures", {"id": mid}),)).fetchone()
        record, received = {}, 0
        if stored:
            try:
                items = json.loads(zlib.decompress(stored[0]))
                record, received = (items[0] if items else {}), stored[1]
            except (ValueError, zlib.error, IndexError, TypeError):
                pass
        status = ((record.get("fixture") or {}).get("status") or {}).get("short")
        if 0 <= age < 2 * 3600 or (2 * 3600 <= age < 4 * 3600 and status not in FINAL):
            # Live: the whole record (score, goal events, line-ups, statistics) every LIVE_EVERY seconds, so the
            # match page and the Telegram cards never show a score without its goals or a live match without line-ups.
            if clock - received >= LIVE_EVERY:
                out.append((-1, ko, mid))
        elif 2 * 3600 <= age <= 3 * 86400:
            if not _complete(record, received, ko) and clock - received >= 1200:
                out.append((0 if age < 12 * 3600 else 1, -ko, mid))
        elif -75 * 60 <= age < 0 and not record.get("lineups") and clock - received >= 600:
            out.append((0, ko, mid))
    out.sort()
    ids = list(dict.fromkeys(mid for *_, mid in out))
    return [ids[i:i + BATCH] for i in range(0, len(ids), BATCH)][:BATCHES_PER_PASS]


def store_fixtures(db, payload, wanted):
    """Save each fixture of a fixtures?ids= answer under its own fixtures?id= key (with its receipt)."""
    saved = 0
    for item in payload if isinstance(payload, list) else []:
        fid = str(((item or {}).get("fixture") or {}).get("id", ""))
        if fid not in wanted:
            continue
        encoded = json.dumps([item], ensure_ascii=False, separators=(",", ":")).encode()
        packed = zlib.compress(encoded)
        cache_id = cache_key("fixtures", {"id": fid})
        received = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        checksum = sha256(encoded).hexdigest()
        identifier = sha256(f"{cache_id}|{received}|{checksum}".encode()).hexdigest()
        db.execute("INSERT OR IGNORE INTO receipts VALUES(?,?,?,?,?)", (identifier, cache_id, received, checksum, packed))
        db.execute("INSERT OR REPLACE INTO responses VALUES(?,?,?)", (cache_id, stamp(), packed))
        saved += 1
    return saved


def collect(key, matches, transport=fetch, batch_only=False):
    """One bounded pass. Persist quota before networking and fail closed on errors."""
    if not key:
        return 0
    location = path()
    folder = location.parent
    if not folder.is_dir() or shutil.disk_usage(folder).free < MIN_DISK:
        return 0
    lock = os.open(str(location)+".lock", os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        if not location.exists():
            os.close(os.open(location, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        if location.is_symlink() or location.stat().st_mode & 0o077:
            return 0
        with closing(sqlite3.connect(location)) as db:
            db.execute(f"PRAGMA max_page_count={MAX_DB // db.execute('PRAGMA page_size').fetchone()[0]}")
            db.executescript(SCHEMA)
            return collect_locked(db, key, matches, transport, batch_only)
    finally:
        os.close(lock)


def used_pages_bytes(db):
    page_size = db.execute("PRAGMA page_size").fetchone()[0]
    pages = db.execute("PRAGMA page_count").fetchone()[0]
    free_pages = db.execute("PRAGMA freelist_count").fetchone()[0]
    return (pages-free_pages)*page_size


def collect_locked(db, key, matches, transport, batch_only=False):
    now = datetime.now(timezone.utc)
    today, clock = now.date().isoformat(), stamp()
    with db:
        db.execute("DELETE FROM responses WHERE received < ?", (clock-RETENTION,))
        db.execute("DELETE FROM quota WHERE day < ?", (today,))
    matches = list(matches)
    batches = batch_targets(db, matches, now)
    candidates = {}
    for endpoint, params, ttl in ([] if batch_only else jobs(matches, now)):
        cache_id = cache_key(endpoint, params)
        if cache_id in candidates:
            continue
        row = db.execute("SELECT received FROM responses WHERE key=?", (cache_id,)).fetchone()
        if not row or clock-row[0] >= ttl:
            candidates[cache_id] = (row[0] if row else 0, endpoint, params)
    if not candidates and not batches:
        return 0
    row = db.execute("SELECT attempts,remaining,resume FROM quota WHERE day=?", (today,)).fetchone()
    attempts, balance, resume = row or (0, None, 0)
    if balance == -1:
        balance = None
    floor = RESERVE
    if balance is not None and LIVE_FLOOR < balance <= RESERVE and resume <= clock:
        # The prediction reserve is reached: only matches being played (or about to start) are still refreshed,
        # one batched request per 20 matches, down to LIVE_FLOOR. Everything else waits for tomorrow's quota.
        live_rows = live_window(matches, now)
        batches = batch_targets(db, live_rows, now)[:1]
        candidates = {}
        floor = LIVE_FLOOR
        if not batches:
            LAST["skip"] = f"reserve reached (balance {balance}); no live match due"
            return 0
    if resume > clock or attempts >= CAP or (balance is not None and balance <= floor):
        LAST["skip"] = f"quota: attempts {attempts}/{CAP}, balance {balance}, floor {floor}, paused {max(0, resume - clock)}s"
        return 0
    LAST["skip"] = ""
    # Enrichment is paced through the day so the evening's live matches always have quota left:
    # by hour h only (h/24 + 0.15) of the background allowance may be spent.
    day_share = (now.hour * 3600 + now.minute * 60) / 86400
    background_open = attempts < BACKGROUND_CAP * min(1.0, day_share + 0.15)

    def budget(remaining, pause):
        with db:
            db.execute("INSERT OR REPLACE INTO quota VALUES(?,?,?,?)",
                       (today, attempts, remaining, pause))

    successes = 0
    # Keep verified live score work ahead of enrichment; retain insertion order for ties.
    def urgency(params):
        return URGENCY.get(str(params.get("fixture") or params.get("id") or ""), 2)
    # Live and just-finished matches first (all their details), then the usual endpoint order.
    ranked = sorted(candidates.items(), key=lambda x: (urgency(x[1][2]), PRIORITY.index(x[1][1]), x[1][0]))
    if not background_open:
        ranked = [job for job in ranked if urgency(job[1][2]) == 0]
        if not ranked and not batches:
            return 0
    # Finished and about-to-start matches: one fixtures?ids= request refreshes up to 20 complete fixtures, so every
    # match gets its events, line-ups, statistics and player ratings (not only the few the per-fixture jobs reach).
    batch_jobs = [(cache_key("fixtures", {"ids": "-".join(ids)}), (0, "fixtures", {"ids": "-".join(ids)})) for ids in batches]
    ranked = [job for job in ranked if not (job[1][1] == "fixtures" and any(str(job[1][2].get("id")) in ids for ids in batches))]
    fixture_jobs = [job for job in ranked if job[1][1] == "fixtures"]
    detail_jobs = [job for job in ranked if job[1][1] != "fixtures"]
    work = fixture_jobs[:3] + detail_jobs[:7]
    chosen = {key for key, _ in work}
    work.extend([job for job in ranked if job[0] not in chosen][:10-len(work)])
    work = batch_jobs + work
    if balance is None:
        work.insert(0, ("", (0, "status", {})))
        balance = RESERVE+1
    for cache_id, (_, endpoint, params) in work:
        if attempts >= CAP or balance <= floor or datetime.now(timezone.utc).date() != now.date():
            break
        if (used_pages_bytes(db) > MAX_DB-RECEIPT_PAGES_HEADROOM
                or shutil.disk_usage(path().parent).free < MIN_DISK):
            print("Match Center store full: detail collection paused", file=sys.stderr)
            break
        attempts += 1
        budget(balance-1 if endpoint != "status" else -1, stamp()+600)
        try:
            payload, daily = transport(key, endpoint, params)
            received = datetime.now(timezone.utc).isoformat(timespec="microseconds")
            if type(daily) is not int or daily < 0:
                raise ValueError("Invalid quota reading")
            balance = daily if endpoint == "status" else min(balance-1, daily)
            if endpoint == "fixtures" and "ids" in params:
                with db:
                    if used_pages_bytes(db) > MAX_DB-RECEIPT_PAGES_HEADROOM:
                        raise ValueError("Receipt store near capacity")
                    successes += store_fixtures(db, payload, set(params["ids"].split("-")))
            elif endpoint != "status":
                encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
                if len(encoded) > MAX_PAYLOAD:
                    raise ValueError("Payload limit exceeded")
                packed = zlib.compress(encoded)
                checksum = sha256(encoded).hexdigest()
                identifier = sha256(f"{cache_id}|{received}|{checksum}".encode()).hexdigest()
                with db:
                    if used_pages_bytes(db) + 2*len(packed) > MAX_DB-RECEIPT_PAGES_HEADROOM:
                        raise ValueError("Receipt store near capacity")
                    # The evidence ledger only replays fixture receipts; detail payloads stay in the cache only.
                    if endpoint == "fixtures":
                        db.execute("INSERT OR IGNORE INTO receipts VALUES(?,?,?,?,?)",
                                   (identifier, cache_id, received, checksum, packed))
                    db.execute("INSERT OR REPLACE INTO responses VALUES(?,?,?)",
                               (cache_id, stamp(), packed))
                successes += 1
            budget(balance, 0)
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
            # The attempt was already persisted. A later pass retries only within the cap.
            print(f"Match Center request failed: {endpoint}", file=sys.stderr)
            break
    return successes


def live_window(matches, now):
    """Matches from 75 minutes before kick-off to 4 hours after: what the fast live pass refreshes."""
    out = []
    for row in matches:
        try:
            age = (now - datetime.fromisoformat(row["kickoff"].replace("Z", "+00:00"))).total_seconds()
        except (KeyError, ValueError, TypeError):
            continue
        if -75 * 60 <= age <= 4 * 3600:
            out.append(row)
    return out
