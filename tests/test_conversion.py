import sqlite3
import unittest
from datetime import datetime, timezone

import conversion


class Conversion(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        self.c.executescript("""CREATE TABLE visits(day TEXT, h TEXT, lang TEXT, country TEXT);
            CREATE TABLE visit_quality(day TEXT, h TEXT, pages INTEGER, js INTEGER);
            CREATE TABLE users(id INTEGER PRIMARY KEY, email TEXT, pw TEXT, created TEXT);""")
        self.day = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def test_only_known_values_are_counted(self):
        self.assertTrue(conversion.record(self.c, "open", "signup", "mobile", "ku", "awards"))
        self.assertFalse(conversion.record(self.c, "hack", "signup"))
        self.assertFalse(conversion.record(self.c, "error", "signup", reason="<script>"))
        self.assertTrue(conversion.record(self.c, "error", "signup", "mobile", reason="consent_missing"))
        keys = {r[0] for r in self.c.execute("SELECT kind||':'||key FROM metric_counts")}
        self.assertIn("fx_page:open:signup|awards", keys)
        self.assertIn("fx_err:consent_missing", keys)

    def test_funnel_and_signals(self):
        for i in range(10):
            self.c.execute("INSERT INTO visits VALUES(?,?,?,?)", (self.day, f"h{i}", "en", "IQ"))
            self.c.execute("INSERT INTO visit_quality VALUES(?,?,1,?)", (self.day, f"h{i}", 1 if i < 2 else 0))
        for _ in range(6):
            conversion.record(self.c, "open", "signup", "mobile")
        conversion.record(self.c, "submit", "signup", "mobile")
        conversion.record(self.c, "error", "signup", reason="pw_short")
        self.c.execute("INSERT INTO users(email,pw,created) VALUES('a@b.c','x',?)", (self.day + "T10:00:00Z",))
        cv = conversion.summary(self.c, datetime.now(timezone.utc))
        t = cv["today"]
        self.assertEqual((t["visitors"], t["real_visitors"], t["likely_bots"]), (10, 2, 8))
        self.assertEqual(t["abandoned_forms"], 5)
        self.assertEqual(t["errors"], 1)
        self.assertEqual(t["conversion_pct"], 50.0)
        roles = [s["roles"] for s in conversion.signals(cv, google_on=False)]
        self.assertTrue(any("CTO" in r for r in roles))
        self.assertTrue(conversion.signals(cv, google_on=False)[0]["ku"])


class GateBeacon(unittest.TestCase):
    def test_gate_reports_prompt_and_click(self):
        import analysis_release
        self.assertIn("fx('prompt')", analysis_release.GATE_HEAD)
        self.assertIn("[data-login]", analysis_release.GATE_HEAD)


if __name__ == "__main__":
    unittest.main()
