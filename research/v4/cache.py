"""Private offline API-Football cache and resumable request accounting."""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import shutil

RESERVE = 200
PRIORITY = ("fixtures", "leagues", "fixtures/events", "fixtures/headtohead", "teams/statistics", "injuries", "fixtures/statistics", "fixtures/lineups",
            "fixtures/players", "players", "players/squads", "coachs", "transfers", "standings",
            "predictions", "odds")


class BudgetUnavailable(RuntimeError):
    pass


class Cache:
    def __init__(self, path):
        self.path = Path(path)
        if not self.path.exists():
            os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        if self.path.stat().st_mode & 0o077:
            raise ValueError("Cache requires private permissions")

    def get(self, endpoint, params, *, remaining=None, transport=None, quota_day=None,
            cap=0, ttl_seconds=None, reserve=RESERVE, free_bytes=0):
        """No networking by default. An armed caller supplies verified quota and transport.

        A crash after reserving a request consumes that attempt. Research stops
        after an ambiguous failure, pending a fresh quota check.
        """
        if type(reserve) is not int or reserve < RESERVE or free_bytes < 0:
            raise ValueError("Invalid quota or storage reserve")
        if endpoint not in PRIORITY:
            raise ValueError("Unsupported endpoint")
        key = hashlib.sha256(json.dumps([endpoint, params], sort_keys=True).encode()).hexdigest()
        now = datetime.now(timezone.utc)
        today = now.date().isoformat()
        with closing(sqlite3.connect(self.path, timeout=30)) as db:
            db.executescript("""
              CREATE TABLE IF NOT EXISTS cache(key TEXT PRIMARY KEY, receipt TEXT, payload BLOB);
              CREATE TABLE IF NOT EXISTS budget(day TEXT PRIMARY KEY, attempts INTEGER, balance INTEGER, blocked INTEGER);
            """)
            db.execute("BEGIN IMMEDIATE")
            cached = db.execute("SELECT receipt,payload FROM cache WHERE key=?", (key,)).fetchone()
            if cached and (ttl_seconds is None or
                           (now-datetime.fromisoformat(cached[0])).total_seconds() <= ttl_seconds):
                db.commit()
                return json.loads(cached[1]), cached[0], True
            if (transport is None or quota_day != today or type(remaining) is not int
                    or type(cap) is not int or cap<1):
                raise BudgetUnavailable("No current quota evidence or cache entry")
            used, previous, blocked = db.execute(
                "SELECT attempts,balance,blocked FROM budget WHERE day=?", (today,)
            ).fetchone() or (0, remaining, 0)
            balance = min(previous, remaining)
            if blocked or used >= cap or balance <= reserve or shutil.disk_usage(self.path.parent).free < free_bytes:
                raise BudgetUnavailable("Reserve, cap or interrupted request prevents acquisition")
            db.execute("INSERT OR REPLACE INTO budget VALUES(?,?,?,1)", (today,used+1,balance-1))
            db.commit()
            raw, updated_remaining = transport(endpoint, params)
            receipt = datetime.now(timezone.utc).isoformat()
            payload = json.loads(raw)
            expected_type = dict if endpoint == "teams/statistics" else list
            if payload.get("errors") or not isinstance(payload.get("response"), expected_type):
                raise BudgetUnavailable("Provider error or rate limit. Interrupting acquisition.")
            if type(updated_remaining) is not int or updated_remaining < 0:
                raise BudgetUnavailable("Provider did not return valid quota evidence")
            with db:
                db.execute("INSERT OR REPLACE INTO cache VALUES(?,?,?)", (key,receipt,raw))
                db.execute("UPDATE budget SET balance=?, blocked=0 WHERE day=?",
                           (min(balance-1,updated_remaining),today))
            return payload, receipt, False
