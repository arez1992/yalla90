import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import legal
import match_state
import match_discussion
import sources


NOW = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)


def iso(value):
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


class Participation(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.data = Path(self.folder, "data.json")
        self.data.write_text("{}")
        built = NOW.timestamp() - 600
        os.utime(self.data, (built, built))
        self.live = Path(self.folder, "live.json")
        self.env = patch.dict(os.environ, {"PUBLIC_DIR": self.folder})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.provider = patch.object(match_state, "observed_fixture", return_value=({}, None))
        self.provider.start()
        self.addCleanup(self.provider.stop)
        self.livefile = patch.object(sources, "LIVE_FILE", str(self.live))
        self.livefile.start()
        self.addCleanup(self.livefile.stop)

    def match(self, **extra):
        return {"id": "123", "league": "39", "hk": "1", "ak": "2", "kickoff": iso(NOW + timedelta(days=1)), **extra}

    def test_scheduled_fixture_from_snapshot_is_usable(self):
        row, seen = match_state.participation_fixture(self.match(), NOW)
        self.assertEqual(row["fixture"]["status"]["short"], "NS")
        self.assertTrue(match_state.usable(row, seen, NOW))

    def test_old_snapshot_is_not_usable_for_scheduled_fixture(self):
        old = NOW.timestamp() - 13 * 3600
        os.utime(self.data, (old, old))
        row, seen = match_state.participation_fixture(self.match(), NOW)
        self.assertFalse(match_state.usable(row, seen, NOW))

    def test_live_feed_wins_and_closes_predictions(self):
        kick = NOW - timedelta(minutes=20)
        self.live.write_text(json.dumps({"123": {"st": "1H", "el": 20, "hg": 0, "ag": 0, "ko": iso(kick)}}))
        os.utime(self.live, (NOW.timestamp() - 60, NOW.timestamp() - 60))
        import community
        self.assertEqual(community.pick_window(self.match(kickoff=iso(kick)), NOW), "closed")
        self.assertEqual(match_discussion.room_status(self.match(kickoff=iso(kick)), NOW), "open")

    def test_final_result_from_verified_snapshot_settles(self):
        kick = NOW - timedelta(hours=5)
        match = self.match(kickoff=iso(kick), hg=2, ag=1, settlement={"status": "FT", "kickoff": iso(kick), "score": [2, 1]})
        row, seen = match_state.participation_fixture(match, NOW)
        self.assertEqual(row["score"]["fulltime"], {"home": 2, "away": 1})
        self.assertTrue(match_state.usable(row, seen, NOW))

    def test_discussion_reasons(self):
        self.assertEqual(match_discussion.room_status(self.match(), NOW), "upcoming")
        soon = self.match(kickoff=iso(NOW + timedelta(minutes=30)))
        self.assertEqual(match_discussion.room_status(soon, NOW), "open")

    def test_pick_window_open_before_kickoff(self):
        import community
        self.assertEqual(community.pick_window(self.match(), NOW), "open")
        late = self.match(kickoff=iso(NOW + timedelta(minutes=3)))
        self.assertEqual(community.pick_window(late, NOW), "closed")


class LegalIndividual(unittest.TestCase):
    def fields(self, **extra):
        base = {key: "" for key in legal.FIELDS}
        base.update(operator_type="individual", operator_name="Owner Name", country="Iraq",
                    support_email="support@example.com", effective_date=datetime.now(timezone.utc).date().isoformat())
        base.update(extra)
        return base

    def test_individual_publishes_without_address_and_uses_operator_as_controller(self):
        result = legal.settings(self.fields(), publish=True)
        self.assertEqual(result["controller_name"], "Owner Name")
        self.assertEqual(result["address"], "")

    def test_company_still_requires_address_and_registration(self):
        with self.assertRaises(ValueError):
            legal.settings(self.fields(operator_type="company"), publish=True)

    def test_missing_email_is_reported(self):
        with self.assertRaisesRegex(ValueError, "support email"):
            legal.settings(self.fields(support_email=""), publish=True)


class RawStatisticsCache(unittest.TestCase):
    def test_prune_removes_only_raw_statistics(self):
        folder = tempfile.mkdtemp()
        Path(folder, "a.json").write_text(json.dumps({"get": "fixtures", "parameters": {"ids": "1-2"}, "response": ["x" * 60000]}))
        Path(folder, "b.json").write_text(json.dumps({"get": "fixtures", "parameters": {"league": "39"}, "response": ["x" * 60000]}))
        self.assertGreater(sources.prune_raw_statistics(folder), 0)
        self.assertEqual(sorted(os.listdir(folder)), ["b.json"])


if __name__ == "__main__":
    unittest.main()
