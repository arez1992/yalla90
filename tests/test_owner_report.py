import sqlite3, unittest
from datetime import datetime, timezone
import owner_report as orp


def site():
    c = sqlite3.connect(":memory:")
    c.executescript("""
    CREATE TABLE users(id INTEGER PRIMARY KEY, email TEXT, is_admin INTEGER, created TEXT);
    CREATE TABLE tg_accounts(tg_id INTEGER PRIMARY KEY, user_id INTEGER, linked TEXT, lang TEXT);
    CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE visits(day TEXT, h TEXT, lang TEXT);
    CREATE TABLE visit_quality(day TEXT, h TEXT, pages INTEGER, js INTEGER);
    INSERT INTO visit_quality VALUES('2026-12-17','a',1,1),('2026-12-17','b',1,1),('2026-12-16','c',1,1);
    CREATE TABLE payments(order_id TEXT, amount REAL, credited INTEGER, updated TEXT);
    INSERT INTO users VALUES(1,'boss@x.com',1,'2026-01-01T00:00:00Z');
    INSERT INTO users VALUES(2,'fan@x.com',0,'2026-12-17T10:00:00Z');
    INSERT INTO visits VALUES('2026-12-17','a','en'),('2026-12-17','b','en'),('2026-12-16','c','en');
    INSERT INTO payments VALUES('o1',9.99,1,'2026-12-17T12:00:00Z');
    """)
    return c


NOW = datetime(2026, 12, 18, 6, 5, tzinfo=timezone.utc)


class OwnerReport(unittest.TestCase):
    def test_text_has_real_numbers_and_dash_for_missing(self):
        c = site()
        t = orp.daily_text(c, None, NOW)
        self.assertIn("2026-12-17", t)
        self.assertIn("سەردانکەری ڕاستەقینە: 2 (▲100%) · لەگەڵ ڕۆبۆت: 2", t)
        self.assertIn("Premium دوێنێ: 1 کڕین · $9.99", t)
        self.assertIn("AdSense: —", t)                   # not connected: never a made-up 0
        self.assertIn("بەشداربووانی چەناڵ: —", t)       # no tg_channel table: never 0
        self.assertIn("پێشنیاری سەرەکی: —", t)
        self.assertNotIn("fan@x.com", t)

    def test_not_linked_sends_nothing(self):
        c, calls = site(), []
        st = orp.daily(c, None, NOW, "boss@x.com", "https://y", lambda *a: calls.append(a))
        self.assertEqual(st["error"], "owner_not_linked"); self.assertEqual(calls, [])

    def test_sent_once_a_day_after_nine_baghdad_to_owner_only(self):
        c, calls = site(), []
        c.execute("INSERT INTO tg_accounts VALUES(555,1,'x','ckb')")
        call = lambda m, p: calls.append((m, p)) or {"message_id": 1}
        orp.daily(c, None, datetime(2026, 12, 18, 5, 50, tzinfo=timezone.utc), "boss@x.com", "https://y", call)
        self.assertEqual(calls, [])                      # 08:50 Baghdad: not yet
        orp.daily(c, None, NOW, "boss@x.com", "https://y", call)
        orp.daily(c, None, NOW, "boss@x.com", "https://y", call)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][1]["chat_id"], 555)
        self.assertIn("https://y/admin", str(calls[0][1]["reply_markup"]))

    def test_failures_retry_at_most_three_times(self):
        c, n = site(), [0]
        c.execute("INSERT INTO tg_accounts VALUES(555,1,'x','ckb')")
        def boom(*a):
            n[0] += 1; raise RuntimeError("x")
        for _ in range(5):
            orp.daily(c, None, NOW, "boss@x.com", "https://y", boom)
        self.assertEqual(n[0], 3)

    def test_urgent_only_critical_and_capped(self):
        c, calls = site(), []
        c.execute("INSERT INTO tg_accounts VALUES(555,1,'x','ckb')")
        call = lambda m, p: calls.append(p)
        alerts = [{"role": "CTO", "level": "warn", "title": "w", "detail": ""}] + \
                 [{"role": "CRO", "level": "critical", "title": f"c{i}", "detail": "d"} for i in range(15)]
        self.assertEqual(orp.urgent(c, alerts, NOW, "boss@x.com", "https://y", call), orp.URGENT_MAX)
        self.assertEqual(orp.urgent(c, alerts, NOW, "boss@x.com", "https://y", call), 0)
        self.assertTrue(all("🚨" in p["text"] for p in calls))


class AdSenseLines(unittest.TestCase):
    def test_connected_numbers(self):
        from unittest import mock
        fake = {"connected": True, "periods": {"yesterday": {"earnings": 3.21, "currency": "USD", "clicks": 7, "rpm": 1.5},
                                               "last_30_days": {"earnings": 40.0, "currency": "USD"}}}
        with mock.patch("growth.adsense", return_value=fake):
            t = "\n".join(orp.adsense_lines(None))
        self.assertIn("AdSense دوێنێ: $3.21 · کلیک 7 · RPM $1.50", t)
        self.assertIn("AdSense ٣٠ ڕۆژی ڕابردوو: $40.00", t)


if __name__ == "__main__":
    unittest.main()
