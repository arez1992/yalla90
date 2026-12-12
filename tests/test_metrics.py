import sqlite3
import unittest
from datetime import datetime, timezone

import metrics

NOW = datetime(2026, 12, 13, 20, tzinfo=timezone.utc)
DAY = "2026-12-13"


class MetricsTests(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        self.c.executescript("""CREATE TABLE visits(day TEXT, h TEXT, lang TEXT, country TEXT);
            CREATE TABLE pageviews(day TEXT PRIMARY KEY, n INTEGER);
            CREATE TABLE users(id INTEGER PRIMARY KEY, created TEXT, premium_until TEXT);
            CREATE TABLE payments(order_id TEXT, created TEXT, updated TEXT, credited INTEGER, amount REAL);
            CREATE TABLE fan_messages(id INTEGER, sent TEXT);
            CREATE TABLE fan_picks(fixture TEXT, submitted TEXT);
            CREATE TABLE referrals(joined TEXT);""")
        metrics.ensure(self.c)

    def test_sources_and_internal_navigation(self):
        own = "yalla90.app"
        self.assertEqual(metrics.source("https://www.tiktok.com/@x", "", own), "tiktok")
        self.assertEqual(metrics.source("", "utm_source=instagram", own), "instagram")
        self.assertEqual(metrics.source("", "", own), "direct")
        self.assertIsNone(metrics.source("https://yalla90.app/latest", "", own))
        self.assertEqual(metrics.source("https://l.facebook.com/", "", own), "facebook")
        self.assertEqual(metrics.source("https://example.org/", "", own), "other")

    def test_funnel_top_matches_and_signals(self):
        for i in range(120):
            self.c.execute("INSERT INTO visits VALUES(?,?,?,?)", (DAY, f"h{i}", "en", "IQ" if i % 2 else "NG"))
        metrics.page(self.c, "/match/1557515", "https://www.tiktok.com/", "", "yalla90.app", DAY)
        metrics.page(self.c, "/lang/ku/match/1557515", "", "", "yalla90.app", DAY)
        metrics.page(self.c, "/analysis/match/77", "https://yalla90.app/", "", "yalla90.app", DAY)
        for _ in range(40):
            metrics.bump(self.c, "premium_open", day=DAY)
        for i in range(6):
            self.c.execute("INSERT INTO payments VALUES(?,?,?,?,?)", (f"o{i}", DAY + "T10:00", DAY + "T10:05", int(i == 0), 5))
        s = metrics.summary(self.c, NOW)
        t = s["today"]
        self.assertEqual(t["visitors"], 120)
        self.assertEqual(t["sources"], {"tiktok": 1, "direct": 1})
        self.assertEqual(t["funnel"], {"premium_opened": 40, "payment_started": 6, "paid": 1,
                                       "open_to_paid_pct": 2.5, "started_to_paid_pct": 16.7})
        self.assertEqual(t["revenue_usdt"], 5)
        self.assertEqual(s["top_matches_7d"][0], {"fixture": "1557515", "views": 2})
        self.assertEqual(t["analysis_views"], {"match": 1})
        roles = {r for x in s["signals"] for r in x["roles"]}
        self.assertTrue({"CPO", "CFO", "CMO", "EDITOR"} <= roles)
        self.assertTrue(all(x.get("ku") for x in s["signals"]))
        cpo = metrics.for_role("CPO", s)
        self.assertIn("funnel", cpo)
        self.assertTrue(cpo["signals"])
        data = {"teams": {"50": ["Man City"], "49": ["Chelsea"]}, "matches": [{"id": "1557515", "hk": "50", "ak": "49"}]}
        named = metrics.name_matches(s, data)
        self.assertEqual(named["top_matches_7d"][0]["match"], "Man City - Chelsea")


if __name__ == "__main__":
    unittest.main()
