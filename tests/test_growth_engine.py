import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import growth
import growth_engine
import metrics
from corporate import core

NOW = datetime(2026, 12, 14, 9, tzinfo=timezone.utc)


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        self.c.executescript("""CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE visits(day TEXT, h TEXT, lang TEXT, country TEXT); CREATE TABLE pageviews(day TEXT PRIMARY KEY, n INTEGER);
            CREATE TABLE users(id INTEGER PRIMARY KEY, created TEXT, premium_until TEXT);
            CREATE TABLE payments(order_id TEXT, created TEXT, updated TEXT, credited INTEGER, amount REAL);
            CREATE TABLE fan_picks(fixture TEXT, user_id INT, account_created TEXT, home INT, away INT, submitted TEXT, kind TEXT);
            CREATE TABLE fan_messages(id INTEGER PRIMARY KEY, fixture TEXT, language TEXT, user_id INT, account_created TEXT, sent TEXT, body TEXT, normalized TEXT, reply INT, hidden INT);""")
        metrics.ensure(self.c); growth.ensure(self.c)
        for d, u in (("2026-12-13", 1), ("2026-12-14", 1), ("2026-12-13", 2), ("2026-12-12", 3)):
            self.c.execute("INSERT INTO fan_picks VALUES('f',?,'a',1,0,?,'score')", (u, d + "T10:00:00"))
        self.store = core.Store(Path(tempfile.mkdtemp(dir="/dev/shm")) / "corporate-v1.sqlite")
        q = lambda t, c, i, p: {"keys": [t], "clicks": c, "impressions": i, "ctr": round(c * 100 / i, 2), "position": p}
        growth.store(self.c, "2026-12-14", "gsc", {"queries": [q("napoli milan prediction", 1, 80, 11.0)], "queries_prev": [], "pages": [],
                                                    "daily": [], "countries": [], "devices": [], "query_country": []})

    def test_assign_then_evaluate_and_learn(self):
        out = growth_engine.run(self.c, self.store, {}, NOW)
        self.assertGreater(out["assigned"], 0)
        self.assertEqual(out["retention"]["returning_members_7d"], 1)          # user 1 came back on a second day
        with self.store.open() as db:
            titles = [r[0] for r in db.execute("SELECT title FROM tasks WHERE title LIKE 'Growth · %'")]
        self.assertTrue(any("SEO" in t for t in titles))
        again = growth_engine.run(self.c, self.store, {}, NOW)
        self.assertEqual(again["assigned"], 0)                                 # one assignment per finding per week
        # a week later the query moved up: the SEO assignment is evaluated as improved
        q = {"keys": ["napoli milan prediction"], "clicks": 9, "impressions": 200, "ctr": 4.5, "position": 6.0}
        growth.store(self.c, "2026-12-21", "gsc", {"queries": [q], "queries_prev": [], "pages": [], "daily": [], "countries": [], "devices": [], "query_country": []})
        later = growth_engine.run(self.c, self.store, {}, NOW + timedelta(days=7, hours=1))
        self.assertGreater(later["evaluated"], 0)
        self.assertEqual(later["learned"]["seo"]["improved"], 1)
        rep = growth_engine.report(self.c, NOW)
        self.assertTrue(any(a["outcome_ku"] == "باشتر بوو" for a in rep["assignments"]))


if __name__ == "__main__":
    unittest.main()
