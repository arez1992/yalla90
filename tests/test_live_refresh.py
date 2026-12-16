import json
import sqlite3
import unittest
import zlib
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import match_data


def _db(records):
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE responses(key TEXT PRIMARY KEY, received INTEGER, data BLOB)")
    for mid, (status, received) in records.items():
        blob = zlib.compress(json.dumps([{"fixture": {"id": int(mid), "status": {"short": status}}, "events": [], "lineups": []}]).encode())
        db.execute("INSERT INTO responses(key,received,data) VALUES(?,?,?)", (match_data.cache_key("fixtures", {"id": mid}), received, blob))
    return db


class LiveRefresh(unittest.TestCase):
    def test_live_matches_get_a_full_record_every_few_minutes(self):
        now = datetime(2026, 12, 16, 21, 0, tzinfo=timezone.utc)
        clock = 1_000_000
        rows = [{"id": "1", "kickoff": (now - timedelta(minutes=59)).isoformat()},       # live, stale
                {"id": "2", "kickoff": (now - timedelta(minutes=30)).isoformat()},       # live, just refreshed
                {"id": "3", "kickoff": (now - timedelta(hours=2, minutes=20)).isoformat()},  # extra time, not final
                {"id": "4", "kickoff": (now + timedelta(hours=5)).isoformat()}]          # later today
        db = _db({"1": ("2H", clock - 400), "2": ("1H", clock - 30), "3": ("ET", clock - 400), "4": ("NS", clock - 400)})
        with patch.object(match_data, "stamp", return_value=clock):
            ids = [i for batch in match_data.batch_targets(db, rows, now) for i in batch]
        self.assertIn("1", ids)
        self.assertIn("3", ids)
        self.assertNotIn("2", ids)
        self.assertNotIn("4", ids)

    def test_live_window(self):
        now = datetime(2026, 12, 16, 21, 0, tzinfo=timezone.utc)
        rows = [{"id": "a", "kickoff": (now - timedelta(minutes=50)).isoformat()},
                {"id": "b", "kickoff": (now + timedelta(minutes=60)).isoformat()},
                {"id": "c", "kickoff": (now + timedelta(hours=3)).isoformat()}]
        self.assertEqual([r["id"] for r in match_data.live_window(rows, now)], ["a", "b"])


class ReserveStillServesLiveMatches(unittest.TestCase):
    def test_live_batch_runs_below_reserve_enrichment_does_not(self):
        import os, tempfile
        from pathlib import Path
        calls = []
        def transport(key, endpoint, params):
            calls.append((endpoint, dict(params)))
            ids = (params.get("ids") or "").split("-")
            return [{"fixture": {"id": int(i), "status": {"short": "2H"}}, "events": [], "lineups": []} for i in ids if i], 1600
        now = datetime.now(timezone.utc)
        live = {"id": 7, "league": "39", "hk": "1", "ak": "2", "kickoff": (now - timedelta(minutes=60)).isoformat()}
        later = {"id": 8, "league": "39", "hk": "3", "ak": "4", "kickoff": (now + timedelta(hours=20)).isoformat()}
        with tempfile.TemporaryDirectory() as d, patch.object(match_data, "path", return_value=Path(d) / "mc.sqlite"):
            def setup(key, endpoint, params):
                if endpoint == "status":
                    return None, 5000
                raise ValueError("stop")
            match_data.collect("k", [live, later], setup)
            with sqlite3.connect(Path(d) / "mc.sqlite") as db:
                db.execute("UPDATE quota SET attempts=10,remaining=1650,resume=0")
            match_data.collect("k", [live, later], transport)
        self.assertEqual([c[0] for c in calls], ["fixtures"])
        self.assertEqual(calls[0][1], {"ids": "7"})
