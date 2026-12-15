import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import managers_v2  # noqa: E402

NOW = datetime(2026, 12, 14, 9, tzinfo=timezone.utc)


def site(visits_yesterday):
    c = sqlite3.connect(":memory:")
    c.executescript("""CREATE TABLE visits(day TEXT, h TEXT, lang TEXT, PRIMARY KEY(day,h)); CREATE TABLE pageviews(day TEXT PRIMARY KEY, n INTEGER);
      CREATE TABLE users(id INTEGER PRIMARY KEY, email TEXT, pw TEXT, premium_until TEXT, created TEXT);
      CREATE TABLE payments(order_id TEXT PRIMARY KEY, user_id INTEGER, plan TEXT, amount REAL, invoice_id TEXT, payment_id TEXT,
        status TEXT, credited INTEGER DEFAULT 0, created TEXT, updated TEXT);
      CREATE TABLE legal_publications(id INTEGER PRIMARY KEY, version TEXT); CREATE TABLE news_reports(fixture TEXT, status TEXT);""")
    for d in range(1, 9):
        day = (NOW - timedelta(days=d)).strftime("%Y-%m-%d")
        for i in range(visits_yesterday if d == 1 else 100):
            c.execute("INSERT INTO visits VALUES(?,?,?)", (day, f"h{i}", "ku"))
    c.execute("INSERT INTO legal_publications(version) VALUES('1')")
    return c


class ManagersV2(unittest.TestCase):
    def setUp(self):
        from cryptography.fernet import Fernet
        from corporate import core
        self.env = mock.patch.dict(os.environ, {"CORPORATE_ENCRYPTION_KEY": Fernet.generate_key().decode()})
        self.env.start()
        self.store = core.Store(Path(tempfile.mkdtemp(dir="/dev/shm")) / "corporate-v1.sqlite")
        self.data = {"generated": (NOW - timedelta(hours=1)).isoformat(), "past": [], "matches": []}
        self.ctx = {"adsense": False, "pages": {"/": 200, "/news": 200}}

    def tearDown(self):
        self.env.stop()

    def test_permissions_never_include_spending_or_publishing(self):
        for role in managers_v2.ROLES:
            for action in ("publish", "spend", "settings", "payments", "credentials"):
                self.assertFalse(managers_v2.allowed(role, action))
            self.assertTrue(managers_v2.allowed(role, "task"))

    def test_traffic_drop_opens_incident_and_resolves_into_memory(self):
        out = managers_v2.run(site(30), self.store, self.data, self.ctx, NOW)
        self.assertTrue(any(a["key"] == "CMO:traffic" and a["level"] == "critical" for a in out["alerts"]))
        rep = managers_v2.report(self.store, NOW)
        self.assertEqual(len(rep["incidents"]), 1)
        inc = rep["incidents"][0]
        self.assertEqual(set(inc["findings"]), {"CTO", "CDO", "EDITOR", "QA"})
        self.assertIn("دەرەکی", inc["conclusion"])            # nothing wrong inside: external cause
        cmo = next(r for r in rep["roles"] if r["role"] == "CMO")
        self.assertLess(cmo["score"], 80)
        # next run: traffic is back
        out = managers_v2.run(site(100), self.store, self.data, self.ctx, NOW + timedelta(minutes=30))
        self.assertEqual(out["closed"], 1)
        rep = managers_v2.report(self.store, NOW)
        self.assertIsNotNone(rep["incidents"][0]["closed"])
        with self.store.open() as db:
            self.assertTrue(db.execute("SELECT 1 FROM memory WHERE title LIKE 'V2 · چارەسەر بوو%'").fetchone())
            self.assertTrue(db.execute("SELECT 1 FROM memory WHERE title LIKE 'V2 · پێداچوونەوەی ڕۆژانەی CEO%'").fetchone())

    def test_broken_home_page_is_critical_and_alerts_once(self):
        ctx = dict(self.ctx, pages={"/": 500, "/news": 200})
        first = managers_v2.run(site(100), self.store, self.data, ctx, NOW)
        second = managers_v2.run(site(100), self.store, self.data, ctx, NOW + timedelta(minutes=30))
        self.assertTrue(any(a["key"] == "QA:pages" for a in first["alerts"]))
        self.assertFalse(second["alerts"])

    def test_stale_predictions_warn_cdo(self):
        data = dict(self.data, generated=(NOW - timedelta(hours=10)).isoformat())
        managers_v2.run(site(100), self.store, data, self.ctx, NOW)
        rep = managers_v2.report(self.store, NOW)
        cdo = next(r for r in rep["roles"] if r["role"] == "CDO")
        self.assertTrue(any(s["key"] == "CDO:fresh" and s["level"] == "critical" for s in cdo["signals"]))


if __name__ == "__main__":
    unittest.main()


class ManagersKnowTheNewLanguages(unittest.TestCase):
    setUp = ManagersV2.setUp
    tearDown = ManagersV2.tearDown
    def test_briefing_is_written_once_for_every_manager(self):
        import learning
        managers_v2.run(site(100), self.store, self.data, self.ctx, NOW)
        managers_v2.run(site(100), self.store, self.data, self.ctx, NOW + timedelta(minutes=30))
        with self.store.open() as db:
            rows = db.execute("SELECT DISTINCT role FROM memory WHERE title=?", (learning.PREFIX + managers_v2.BRIEF,)).fetchall()
        self.assertEqual({r[0] for r in rows}, set(managers_v2.ROLES))
        self.assertIn("نەرویجی", learning.lessons(self.store, "CMO"))

    def test_language_and_signup_kpis(self):
        import lang_pack
        c = site(100)
        c.executescript("CREATE TABLE metric_counts(day TEXT, kind TEXT, key TEXT, n INTEGER, PRIMARY KEY(day,kind,key));")
        day = (NOW - timedelta(days=1)).strftime("%Y-%m-%d")
        c.execute("INSERT INTO visits VALUES(?,?,?)", (day, "jp1", "ja"))
        c.executemany("INSERT INTO metric_counts VALUES(?,?,?,?)", [(day, "signup_nudge", "", 40), (day, "signup_nudge_click", "", 4)])
        S, K = managers_v2._language_and_signup(c, self.data, NOW)
        k = {x["key"]: x for x in K}
        self.assertEqual(k["lang_packs"]["value"], len(lang_pack.EXTRA))
        self.assertEqual(k["new_lang_visits"]["value"], 1)
        self.assertEqual(k["signup_nudge"]["value"], 10.0)
        self.assertIn("sitemap_urls", k)
        self.assertFalse([s for s in S if s["key"] == "EDITOR:lang_packs"])


class ManagersKnowPlayerComparison(unittest.TestCase):
    setUp = ManagersV2.setUp
    tearDown = ManagersV2.tearDown

    def test_comparison_briefing_and_kpis(self):
        import learning
        managers_v2.run(site(100), self.store, self.data, self.ctx, NOW)
        self.assertIn("Player Comparison", learning.lessons(self.store, "CDO"))
        c = site(100)
        c.executescript("CREATE TABLE metric_counts(day TEXT, kind TEXT, key TEXT, n INTEGER, PRIMARY KEY(day,kind,key));")
        day = (NOW - timedelta(days=1)).strftime("%Y-%m-%d")
        c.executemany("INSERT INTO metric_counts VALUES(?,?,?,?)", [(day, "section", "compare", 12), (day, "compare_pair", "7-vs-8", 5)])
        S, K = managers_v2._language_and_signup(c, self.data, NOW)
        k = {x["key"]: x for x in K}
        self.assertEqual(k["compare_views"]["value"], 12)
        self.assertIn("7-vs-8 (5)", k["compare_pairs"]["label"])
