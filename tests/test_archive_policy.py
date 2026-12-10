import datetime as dt
import unittest

import archive_policy


class SettlementTests(unittest.TestCase):
    def setUp(self):
        self.now = dt.datetime(2026, 12, 10, 12, tzinfo=dt.timezone.utc)
        self.kickoff = "2026-12-10T09:00:00Z"
        self.row = {"id": "123", "kickoff": self.kickoff, "tip": {"k": "H", "p": .65}}

    def test_verified_statuses_preserve_original_pick(self):
        for status in ("FT", "AET", "PEN"):
            archive_policy.settle(self.row, self.kickoff, status, [2, 1], self.now)
            self.assertTrue(archive_policy.eligible(self.row, self.now))
            self.assertEqual(self.row["tip"], {"k": "H", "p": .65})

    def test_known_statuses_and_unverified_scores_fail_closed(self):
        self.row.update(hg=2, ag=1)
        self.assertFalse(archive_policy.eligible(self.row, self.now))
        for status in ("NS", "1H", "HT", "2H", "ET", "LIVE", "PST", "CANC", "ABD", "SUSP", "INT", "AWD", "WO", None):
            with self.subTest(status=status):
                archive_policy.settle(self.row, self.kickoff, status, [2, 1], self.now)
                self.assertFalse(archive_policy.eligible(self.row, self.now))
        for scores in ([None, 1], [True, 1], [-1, 2], [1, 2], None):
            archive_policy.settle(self.row, self.kickoff, "FT", scores, self.now)
            self.assertFalse(archive_policy.eligible(self.row, self.now))
        self.assertEqual((self.row["hg"], self.row["ag"]), (2, 1))

    def test_live_conflicts_rescheduling_and_future_records(self):
        archive_policy.settle(self.row, self.kickoff, "FT", [1, 0], self.now)
        for evidence in ({"ko": self.kickoff, "st": "PST"},
                         {"ko": self.kickoff, "st": "FT", "ft": [0, 0]},
                         {"ko": "2026-12-10T08:00:00Z", "st": "FT", "ft": [1, 0]}):
            self.assertFalse(archive_policy.eligible(self.row, self.now, evidence))
        archive_policy.block(self.row)
        self.assertFalse(archive_policy.eligible(
            self.row, self.now, {"ko": self.kickoff, "st": "FT", "ft": [1, 0]}))
        future = {**self.row, "kickoff": "2026-12-10T13:00:00Z"}
        archive_policy.settle(future, future["kickoff"], "FT", [1, 0], self.now)
        self.assertFalse(archive_policy.eligible(future, self.now))
