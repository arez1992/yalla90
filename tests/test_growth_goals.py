import io
import json
import sqlite3
import unittest
from datetime import date, timedelta
from unittest import mock

import growth
import growth_goals
import metrics

TODAY = date(2026, 12, 13)


class GoalsTests(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        self.c.executescript("""CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE visits(day TEXT, h TEXT, lang TEXT, country TEXT); CREATE TABLE pageviews(day TEXT PRIMARY KEY, n INTEGER);
            CREATE TABLE users(id INTEGER PRIMARY KEY, created TEXT, premium_until TEXT);
            CREATE TABLE payments(order_id TEXT, created TEXT, updated TEXT, credited INTEGER, amount REAL);""")
        metrics.ensure(self.c); growth.ensure(self.c)

    def test_week_against_previous_week(self):
        for i in range(14):
            d = (TODAY - timedelta(days=i)).isoformat()
            for _ in range(20 if i < 7 else 10):
                self.c.execute("INSERT INTO visits VALUES(?, 'h', 'en', 'IQ')", (d,))
        daily = [{"keys": [(TODAY - timedelta(days=i + 3)).isoformat()], "clicks": 2 if i < 7 else 1, "impressions": 50,
                  "ctr": 2, "position": 8 if i < 7 else 12} for i in range(14)]
        growth.store(self.c, TODAY.isoformat(), "gsc", {"daily": daily})
        growth.store(self.c, TODAY.isoformat(), "psi", {"site": [{"url": "x", "score": 90}],
                                                        "competitors": [{"url": "https://www.forebet.com/", "score": 40}]})
        g = growth_goals.compute(self.c, None, TODAY)
        k = {x["key"]: x for x in g["kpis"]}
        self.assertEqual((k["visitors"]["now"], k["visitors"]["before"], k["visitors"]["target"]), (140, 70, 77.0))
        self.assertEqual(k["visitors"]["status"], "ahead")
        self.assertEqual(k["gsc_clicks"]["now"], 14)
        self.assertEqual(k["gsc_position"]["status"], "ahead")          # 8 is better than 12
        self.assertEqual(k["posts"]["status"], "no-data")
        self.assertEqual(len(g["series"]), 14)
        self.assertEqual(g["speed"]["rivals"][0]["host"], "www.forebet.com")
        self.assertTrue(any("YALLA90 90" in line for line in g["summary"]))
        self.assertTrue(growth_goals.for_role("EDITOR", g)["weekly_goals"])

    def test_indexnow_sends_only_new_pages(self):
        sent = []

        class Reply(io.BytesIO):
            status = 202
            def __enter__(self): return self
            def __exit__(self, *a): return False

        def fake(req, timeout=0):
            sent.append(json.loads(req.data))
            return Reply(b"")

        with mock.patch("urllib.request.urlopen", fake):
            first = growth.indexnow_submit(self.c, "https://yalla90.app", ["https://yalla90.app/", "https://yalla90.app/match/1", "https://evil.test/x"])
            again = growth.indexnow_submit(self.c, "https://yalla90.app", ["https://yalla90.app/", "https://yalla90.app/match/2"])
        self.assertEqual(first["submitted"], 2)
        self.assertEqual(again["submitted"], 1)
        self.assertEqual(sent[1]["urlList"], ["https://yalla90.app/match/2"])
        key = growth.indexnow_key(self.c)
        self.assertEqual(sent[0]["keyLocation"], f"https://yalla90.app/indexnow/{key}.txt")

    def test_default_competitors_until_owner_changes_them(self):
        self.assertEqual(growth.rivals(self.c), growth.DEFAULT_RIVALS)
        growth._put(self.c, growth.KEYS["rivals"], "[]")
        self.assertEqual(growth.rivals(self.c), [])


if __name__ == "__main__":
    unittest.main()
