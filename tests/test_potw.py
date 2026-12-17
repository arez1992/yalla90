import datetime as dt
import json
import sqlite3
import unittest

import awards
import potw

NOW = dt.datetime(2026, 12, 17, 12, tzinfo=dt.timezone.utc)
A, B = {"id": 1, "created": "x"}, {"id": 2, "created": "y"}


def db(with_week=True):
    c = sqlite3.connect(":memory:")
    awards.migrate(c)
    if with_week:
        ranking = [{"id": 100 + i, "name": f"P{i}", "team_name": "T", "logo": None, "score": 8.0 - i / 10, "g": i, "a": 0, "matches": 1}
                   for i in range(7)]
        c.execute("INSERT INTO award_weeks(week,data,published) VALUES(?,?,?)",
                  ("2026-W50", json.dumps({"week": "2026-W50", "scopes": {"global": {"ranking": ranking}}}), "t"))
    return c


class PlayerOfTheWeek(unittest.TestCase):
    def test_top5_vote_once_and_shares_after_voting(self):
        c = db()
        s = potw.state(c, A)
        self.assertEqual(len(s["candidates"]), 5)
        self.assertNotIn("votes", s["candidates"][0])           # hidden before voting
        with self.assertRaises(potw.VoteError):
            potw.vote(c, A, "106", NOW)                          # 6th player is not a candidate
        r = potw.vote(c, A, "101", NOW)
        self.assertEqual(r["mine"], "101")
        self.assertEqual(r["total"], 1)
        self.assertEqual([p["pct"] for p in r["candidates"] if p["id"] == "101"], [100])
        with self.assertRaises(potw.VoteError) as e:
            potw.vote(c, A, "102", NOW)
        self.assertEqual(e.exception.key, "already")
        potw.vote(c, B, "102", NOW)
        self.assertEqual(potw.state(c, A)["total"], 2)

    def test_no_published_week(self):
        c = db(False)
        self.assertEqual(potw.state(c, A)["candidates"], [])
        with self.assertRaises(potw.VoteError):
            potw.vote(c, A, "1", NOW)
