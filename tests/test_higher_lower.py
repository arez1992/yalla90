import datetime as dt
import random
import sqlite3
import unittest

import higher_lower as hl

NOW = dt.datetime(2026, 12, 17, 12, tzinfo=dt.timezone.utc)
U = {"id": 1, "created": "2026-01-01"}


def profiles(n=40):
    return {str(i): {"id": i, "name": f"P{i}", "photo": None,
                     "season": {"g": i % 25 + 1, "a": i % 9 + 1, "apps": 10 + i % 7, "min": 900, "team_name": "T", "league": "L"}}
            for i in range(1, n + 1)}


class HigherLower(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        self.p = profiles()

    def test_hidden_value_and_correct_answer_extends_streak(self):
        s = hl.start(self.c, U, self.p, NOW, rng=random.Random(1))
        self.assertIn("v", s["a"])
        self.assertNotIn("v", s["b"])         # never sent before the guess
        pool = {r["id"]: r["v"] for r in hl.pool(self.p, s["stat"])}
        right = "higher" if pool[s["b"]["id"]] >= pool[s["a"]["id"]] else "lower"
        r = hl.guess(self.c, s["id"], U, right, self.p, NOW)
        self.assertTrue(r["right"])
        self.assertEqual(r["streak"], 1)
        self.assertNotIn("v", r["b"])

    def test_wrong_answer_ends_and_records_best(self):
        s = hl.start(self.c, U, self.p, NOW, rng=random.Random(2))
        pool = {r["id"]: r["v"] for r in hl.pool(self.p, s["stat"])}
        a, b = pool[s["a"]["id"]], pool[s["b"]["id"]]
        if a == b:
            self.skipTest("tie")
        wrong = "lower" if b > a else "higher"
        r = hl.guess(self.c, s["id"], U, wrong, self.p, NOW)
        self.assertFalse(r["right"])
        self.assertTrue(r["over"])
        with self.assertRaises(hl.HLError):
            hl.guess(self.c, s["id"], U, "higher", self.p, NOW)
        self.assertEqual(hl.top(self.c)[0]["streak"] if hl.top(self.c) else 0, 0)

    def test_other_user_cannot_answer_and_no_data(self):
        s = hl.start(self.c, U, self.p, NOW)
        with self.assertRaises(hl.HLError):
            hl.guess(self.c, s["id"], {"id": 2, "created": "x"}, "higher", self.p, NOW)
        with self.assertRaises(hl.HLError) as e:
            hl.start(self.c, U, {}, NOW)
        self.assertEqual(e.exception.key, "no_data")

    def test_ranking_names_follow_privacy(self):
        hl.ensure(self.c)
        self.c.execute("INSERT INTO hl_scores VALUES(1,'2026-01-01',7,'2026-12-17','t')")
        self.c.execute("INSERT INTO hl_scores VALUES(2,'x',9,'2026-12-17','t')")
        t = hl.top(self.c, user=U)
        self.assertEqual([r["streak"] for r in t], [9, 7])
        self.assertTrue(t[1]["is_me"] and t[0]["tag"])


if __name__ == "__main__":
    unittest.main()
