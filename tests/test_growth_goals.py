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
        self.assertEqual(sent[0]["keyLocation"], f"https://yalla90.app/{key}.txt")

    def test_default_competitors_until_owner_changes_them(self):
        self.assertEqual(growth.rivals(self.c), growth.DEFAULT_RIVALS)
        growth._put(self.c, growth.KEYS["rivals"], "[]")
        self.assertEqual(growth.rivals(self.c), [])


if __name__ == "__main__":
    unittest.main()


class AdsenseTests(unittest.TestCase):
    def test_earnings_are_read_and_cached(self):
        import os
        from cryptography.fernet import Fernet
        with mock.patch.dict(os.environ, {"CORPORATE_ENCRYPTION_KEY": Fernet.generate_key().decode()}):
            c = sqlite3.connect(":memory:")
            c.execute("CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            growth.ensure(c)
            self.assertEqual(growth.adsense(c), {"connected": False})
            growth._put(c, growth.KEYS["oauth_refresh"], growth._cipher().encrypt(b"r").decode())
            growth._put(c, "growth_adsense_granted", "1")
            calls = []

            def fake(token, path, query=None):
                calls.append(path)
                if path == "accounts":
                    return {"accounts": [{"name": "accounts/pub-1"}]}
                return {"headers": [{"name": "ESTIMATED_EARNINGS", "currencyCode": "USD"}],
                        "totals": {"cells": [{"value": "1.25"}, {"value": "300"}, {"value": "900"}, {"value": "4"}, {"value": "4.17"}]}}
            with mock.patch.object(growth, "access_token", return_value="t"), mock.patch.object(growth, "_adsense_get", side_effect=fake):
                first = growth.adsense(c)
                again = growth.adsense(c)
            self.assertEqual(first["periods"]["today"]["earnings"], 1.25)
            self.assertEqual(first["periods"]["month_to_date"]["clicks"], 4)
            self.assertEqual(len(calls), 1 + len(growth.ADSENSE_PERIODS))      # second call came from the cache
            self.assertEqual(again["periods"]["today"]["rpm"], 4.17)
