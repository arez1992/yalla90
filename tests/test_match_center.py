from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import match_center
import match_data


class MatchCenterTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name) / "cache.sqlite"
        self.patch = patch.object(match_data, "path", return_value=self.path)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.match = {"id": 42, "league": "39", "hk": "1", "ak": "2",
                      "kickoff": (datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat()}

    def test_quota_guard_and_no_cache_on_budget_stop(self):
        calls = []
        def transport(key, endpoint, params):
            calls.append(endpoint)
            return None, match_data.RESERVE
        self.assertIsNone(match_data.read("fixtures", {"id": "42"}))
        self.assertFalse(self.path.exists())
        self.assertEqual(match_data.collect("synthetic", [self.match], transport), 0)
        self.assertEqual(calls, ["status"])

    def test_receipts_shared_and_immutable_outage_backoff(self):
        calls = []
        def transport(key, endpoint, params):
            calls.append(endpoint)
            if endpoint == "status":
                return None, 4000
            if endpoint == "fixtures/lineups":
                raise TimeoutError
            return [{"fixture": {"id": 42}}], 3900
        self.assertEqual(match_data.collect("synthetic", [self.match, self.match], transport), 1)
        self.assertEqual(match_data.read("fixtures", {"id": "42"}), [{"fixture": {"id": 42}}])
        self.assertEqual(match_data.collect("synthetic", [self.match], transport), 0)
        self.assertEqual(calls, ["status", "fixtures", "fixtures/lineups"])
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM receipts").fetchone()[0], 1)
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM receipts")

    def test_storage_floor_blocks_requests(self):
        with patch.object(match_data, "MIN_DISK", 10 ** 18):
            self.assertEqual(match_data.collect("synthetic", [self.match]), 0)
        self.assertFalse(self.path.exists())

    def test_lineup_position_photo_and_events_are_scoped(self):
        grid = ["1:1","2:1","2:2","2:3","2:4","3:1","3:2","3:3","3:4","4:1","4:2"]
        players = [{"player": {"id":i, "grid":g, "name":f'Player <{i}>', "number":None}}
                   for i,g in enumerate(grid)]
        team = {"team":{"id":1,"name":"Home"}, "formation":"4-4-2", "startXI":players}
        result = match_center.lineups([team, dict(team, team={"id":3,"name":"Unrelated"})], self.match, "en")
        self.assertEqual(result.count("mc-player"), 11)
        self.assertIn("mc-pitch", result)
        self.assertIn("Player &lt;0&gt;", result)
        self.assertNotIn("None", result)
        self.assertNotIn("Unrelated", result)
        players[0]["player"]["grid"] = None
        self.assertNotIn("mc-pitch", match_center.lineups([team], self.match, "en"))

    def test_missing_stat_is_neither_zero_nor_percentage(self):
        first = {"team":{"id":1},"statistics":[{"type":"Expected Goals","value":None}]}
        second = {"team":{"id":2},"statistics":[{"type":"Expected Goals","value":"0.25"}]}
        out = match_center.comparison([first,second], self.match)
        self.assertIn("—", out)
        self.assertIn("0.25", out)
        self.assertNotIn("<meter", out)
