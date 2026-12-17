import sqlite3
import unittest
from datetime import datetime, timedelta, timezone

import referral

NOW = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)


class ReferralTests(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        self.c.executescript("""CREATE TABLE users(id INTEGER PRIMARY KEY, created TEXT, premium_until TEXT);
            CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE fan_picks(fixture TEXT, user_id INTEGER, account_created TEXT);""")
        self.c.execute("INSERT INTO users VALUES(1,'2026-01-01T00:00:00+00:00',NULL)")
        self.owner = {"id": 1, "created": "2026-01-01T00:00:00+00:00"}
        self.code = referral.code_for(self.c, self.owner)

    def friend(self, uid, ip, picks=10, age=timedelta(days=2)):
        created = (NOW - age).isoformat()
        self.c.execute("INSERT INTO users VALUES(?,?,NULL)", (uid, created))
        referral.attach(self.c, uid, created, self.code, ip, NOW - age)
        for i in range(picks):
            self.c.execute("INSERT INTO fan_picks VALUES(?,?,?)", (f"f{i}", uid, created))

    def premium(self):
        return self.c.execute("SELECT premium_until FROM users WHERE id=1").fetchone()[0]

    def test_five_active_friends_earn_seven_days(self):
        for uid, ip in ((2, "1.1.1.1"), (3, "2.2.2.2"), (4, "3.3.3.3"), (5, "4.4.4.4")):
            self.friend(uid, ip)
        self.assertEqual(referral.settle(self.c, NOW), 0)          # four friends are not enough any more
        self.friend(6, "5.5.5.5")
        self.assertEqual(referral.settle(self.c, NOW), 1)
        self.assertEqual(self.premium(), (NOW + timedelta(days=7)).isoformat())
        self.assertEqual(referral.settle(self.c, NOW), 0)
        st = referral.status(self.c, self.owner, "https://yalla90.app")
        self.assertEqual((st["joined"], st["qualified"], st["rewards"]), (5, 5, 1))
        self.assertTrue(st["link"].startswith("https://yalla90.app/?ref="))

    def test_inactive_new_or_same_network_friends_do_not_count(self):
        self.friend(2, "1.1.1.1")
        self.friend(3, "1.1.1.9")                       # same /24 network
        self.friend(4, "3.3.3.3", picks=9)              # not active enough (10 needed)
        self.friend(5, "4.4.4.4", age=timedelta(hours=2))  # too new
        self.assertEqual(referral.settle(self.c, NOW), 0)
        self.assertIsNone(self.premium())

    def test_bad_codes_and_pause(self):
        self.assertFalse(referral.attach(self.c, 9, "x", "../bad", "1.1.1.1", NOW))
        self.assertFalse(referral.attach(self.c, 1, self.owner["created"], self.code, "1.1.1.1", NOW))
        self.c.execute("INSERT INTO settings VALUES('referral_rewards','0')")
        for uid, ip in ((2, "1.1.1.1"), (3, "2.2.2.2"), (4, "3.3.3.3")):
            self.friend(uid, ip)
        self.assertEqual(referral.settle(self.c, NOW), 0)


if __name__ == "__main__":
    unittest.main()
