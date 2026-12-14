import json, os, sqlite3, tempfile, unittest, zlib
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import match_data


def fx(fid, status="FT", events=True, lineups=True):
    return {"fixture": {"id": fid, "status": {"short": status}}, "events": [{"type": "Goal"}] if events else [],
            "lineups": [{"team": {"id": 1}}] if lineups else [], "players": [], "statistics": []}


class BatchRefresh(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"MATCH_DATA_CACHE": str(Path(self.dir.name) / "mc.sqlite")})
        self.env.start()
        os.chmod(self.dir.name, 0o700)

    def tearDown(self):
        self.env.stop()
        self.dir.cleanup()

    def test_finished_matches_without_details_are_refreshed_in_one_batch(self):
        now = datetime.now(timezone.utc)
        ko = lambda h: (now - timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")
        matches = [{"id": str(100 + i), "league": "39", "hk": "1", "ak": "2", "kickoff": ko(20 + i)} for i in range(25)]
        matches.append({"id": "999", "league": "39", "hk": "1", "ak": "2", "kickoff": ko(-0.5)})  # starts in 30 min
        calls = []

        def transport(key, endpoint, params):
            calls.append((endpoint, dict(params)))
            if endpoint == "status":
                return None, 50000
            if "ids" in params:
                return [fx(int(i)) for i in params["ids"].split("-")], 50000
            return [], 50000

        with patch.object(match_data, "jobs", lambda m, n: iter(())):
            match_data.collect("k", matches, transport)
        batches = [p["ids"].split("-") for e, p in calls if "ids" in p]
        self.assertEqual([len(b) for b in batches], [20, 6])
        self.assertIn("999", batches[0])
        rec = match_data.read("fixtures", {"id": "105"})
        self.assertEqual(rec[0]["events"], [{"type": "Goal"}])
        # complete now: nothing more to fetch
        calls.clear()
        with patch.object(match_data, "jobs", lambda m, n: iter(())), patch.object(match_data, "stamp", lambda: int(now.timestamp()) + 3600):
            match_data.collect("k", [m for m in matches if m["id"] != "999"], transport)
        self.assertEqual([p for e, p in calls if "ids" in p], [])

    def test_complete_rules(self):
        self.assertFalse(match_data._complete(fx(1, "2H"), 10**10, 0))
        self.assertTrue(match_data._complete(fx(1), 0, 0))
        self.assertFalse(match_data._complete(fx(1, events=False), 3600, 0))
        self.assertTrue(match_data._complete(fx(1, events=False), 9 * 3600, 0))
        self.assertTrue(match_data._complete(fx(1, "PST", False, False), 0, 0))


if __name__ == "__main__":
    unittest.main()
