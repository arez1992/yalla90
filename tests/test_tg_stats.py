import datetime as dt
import sqlite3
import unittest

import tg_stats as T

UTC = dt.timezone.utc


class TgStatsTests(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        self.c.execute("CREATE TABLE metric_counts(day TEXT, kind TEXT, key TEXT, n INT)")
        self.c.execute("CREATE TABLE tg_accounts(tg_id INT, user_id INT, linked TEXT, lang TEXT, notify INT DEFAULT 0)")
        self.c.execute("CREATE TABLE users(id INT, premium_until TEXT, account_country TEXT)")
        self.now = dt.datetime(2026, 12, 17, 12, tzinfo=UTC)

    def tearDown(self):
        self.c.close()

    def test_unique_users_sources_and_countries(self):
        T.record_open(self.c, 1, "IQ", "start_param=fy&x=1", self.now)
        T.record_open(self.c, 1, "IQ", "", self.now)                     # same user, same day: not counted twice
        T.record_open(self.c, 2, None, "start_param=lg_ABCDEFGH", self.now)
        T.record_open(self.c, 3, "DE", "", self.now - dt.timedelta(days=3))
        s = T.summary(self.c, self.now)
        self.assertEqual((s["app"]["dau"], s["app"]["wau"]), (2, 3))
        self.assertEqual(dict(s["sources"]), {"fantasy": 1, "league_invite": 1, "bot": 1})
        self.assertEqual(dict(s["countries"]), {"IQ": 1, "??": 1, "DE": 1})
        self.assertEqual(s["app"]["launches7"], 4)

    def test_channel_snapshot_once_a_day_and_growth(self):
        calls = []
        def call(method, payload):
            calls.append(method)
            return 120
        self.c.executescript(T.SCHEMA)
        self.c.execute("INSERT INTO tg_channel VALUES('2026-12-10', 100)")
        T.channel_snapshot(self.c, self.now, call, "@yalla90")
        T.channel_snapshot(self.c, self.now, call, "@yalla90")
        self.assertEqual(calls, ["getChatMemberCount"])
        s = T.summary(self.c, self.now)
        self.assertEqual((s["channel"]["members"], s["channel"]["week"]), (120, 20))

    def test_no_channel_data_is_none_not_zero(self):
        s = T.summary(self.c, self.now)
        self.assertIsNone(s["channel"]["members"])
        self.assertIsNone(s["channel"]["week"])


if __name__ == "__main__":
    unittest.main()
