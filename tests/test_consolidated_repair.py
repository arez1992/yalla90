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


class PickKinds(unittest.TestCase):
    def test_result_and_exact_score_picks_settle_with_their_own_points(self):
        import sqlite3
        from contextlib import closing
        import community
        from fastapi import HTTPException
        path = Path(tempfile.mkdtemp(), "site.sqlite")
        now = datetime(2026, 12, 12, 12, tzinfo=timezone.utc)
        match = {"id": "123", "league": "40", "hk": "12", "ak": "14", "kickoff": "2026-12-12T13:00:00Z"}

        def connect():
            db = sqlite3.connect(path, timeout=5)
            db.row_factory = sqlite3.Row
            db.create_function("fan_score", 4, community.points, deterministic=True)
            return db
        with closing(connect()) as c, c:
            c.executescript(community.SCHEMA)
            c.execute("CREATE TABLE users(id INTEGER, created TEXT)")
        scheduled = lambda m, n: ({"fixture": {"status": {"short": "NS"}}}, n, now + timedelta(hours=1))
        picks = {1: community.Pick(kind="outcome", outcome="1", confirmed=True),   # right result
                 2: community.Pick(kind="outcome", outcome="X", confirmed=True),   # wrong
                 3: community.Pick(home=2, away=1, confirmed=True),                # exact
                 4: community.Pick(home=3, away=2, confirmed=True),                # right difference
                 5: community.Pick(home=4, away=0, confirmed=True)}                # right winner only
        for uid, pick in picks.items():
            with closing(connect()) as c, c:
                community.submit(c, match, {"id": uid, "created": "2026-01-01"}, pick, lambda: now, scheduled)
        with self.assertRaises(HTTPException):     # one pick per match
            with closing(connect()) as c, c:
                community.submit(c, match, {"id": 1, "created": "2026-01-01"},
                                 community.Pick(home=1, away=0, confirmed=True), lambda: now, scheduled)
        with self.assertRaises(HTTPException):     # a result pick needs a choice
            with closing(connect()) as c, c:
                community.submit(c, match, {"id": 9, "created": "2026-01-01"},
                                 community.Pick(kind="outcome", confirmed=True), lambda: now, scheduled)
        seen = now + timedelta(hours=3)
        row = {"fixture": {"status": {"short": "FT"}}, "score": {"fulltime": {"home": 2, "away": 1}}}
        with closing(connect()) as c, c:
            community.settle(c, match, 0, seen, lambda m, n: (row, seen, now + timedelta(hours=1)))
            got = dict(c.execute("SELECT user_id, points FROM fan_points"))
        self.assertEqual(got, {1: 2, 2: 0, 3: 5, 4: 3, 5: 2})
        self.assertEqual([community.points(1, 1, 0, 0), community.points(2, 2, 0, 0), community.points(1, 1, 2, 1)], [3, 3, 0])
        with closing(connect()) as c, c:
            c.executemany("INSERT INTO users VALUES (?,?)", [(u, "2026-01-01") for u in picks])
            c.execute("INSERT INTO fan_profile_identity VALUES (3,'2026-01-01','ace_fan','gold',1,1)")
            c.execute("INSERT INTO fan_profile_identity VALUES (4,'2026-01-01','hidden_fan','gold',0,1)")
            board = community.rankings(c, None, {"id": 4, "created": "2026-01-01"})
            mine = community.my_rank(c, {"id": 4, "created": "2026-01-01"}, "all", seen)
        self.assertEqual(board[0]["name"], "ace_fan")          # public profile shows its name
        self.assertEqual(board[1]["name"], None)               # private profile stays anonymous
        self.assertTrue(board[1]["is_me"]); self.assertEqual(mine, 2)


class AutoReward(unittest.TestCase):
    def test_weekly_champion_gets_seven_days_once(self):
        import sqlite3, championships, community
        from datetime import datetime, timezone, timedelta
        c = sqlite3.connect(":memory:")
        c.executescript(community.SCHEMA)
        c.execute("CREATE TABLE users(id INTEGER, created TEXT, premium_until TEXT, is_admin INT DEFAULT 0)")
        c.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)")
        c.executemany("INSERT INTO users VALUES (?,?,NULL,0)", [(1, "a"), (2, "a")])
        now = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)       # Monday, week closed 13 Dec 21:00 UTC
        starts, ends = championships.closed_window(now, "week")
        for i in range(20):                                              # a weekly champion needs 20 settled picks
            k = (starts + timedelta(days=1, hours=i)).isoformat()
            c.execute("INSERT INTO fan_results VALUES (?,?,?,?,?,?,?,?)", (100 + i, 1, k, k, 1, 0, 0, "regulation-v1"))
            c.execute("INSERT INTO fan_points VALUES (?,?,?,?,?,?)", (100 + i, 1, 1, "a", 5, 5))
            c.execute("INSERT INTO fan_points VALUES (?,?,?,?,?,?)", (100 + i, 1, 2, "a", 2, 2))
        self.assertEqual(championships.auto_award(c, ends + timedelta(hours=1), "week"), 0)   # grace period
        self.assertEqual(championships.auto_award(c, now, "week"), 1)
        self.assertEqual(championships.auto_award(c, now, "week"), 0)                         # once only
        until = c.execute("SELECT premium_until FROM users WHERE id=1").fetchone()[0]
        self.assertTrue(until.startswith((now + timedelta(days=7)).date().isoformat()))
        self.assertIsNone(c.execute("SELECT premium_until FROM users WHERE id=2").fetchone()[0])
