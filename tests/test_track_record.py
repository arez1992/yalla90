import datetime as dt
import sqlite3
import unittest

import track_record as T

UTC = dt.timezone.utc


def row(ko, hg, ag, bf=False, settled=True, tip=("1X", .7)):
    r = {"league": "39", "kickoff": ko, "hk": "1", "ak": "2", "home": "A", "away": "B", "free": False,
         "pH": .5, "pD": .3, "pA": .2, "score": "1-0", "o25": .6, "btts": .4, "tip": {"k": tip[0], "p": tip[1]}, "hg": hg, "ag": ag}
    if bf:
        r["bf"] = True
    if settled:
        r["settlement"] = {"status": "FT", "kickoff": ko, "score": [hg, ag]}
    return r


class TrackRecordTests(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        self.now = dt.datetime(2026, 12, 18, 12, tzinfo=UTC)

    def test_only_settled_pre_kickoff_predictions_are_kept_and_never_rewritten(self):
        arch = {"a": row("2026-12-17T18:00:00+00:00", 1, 0), "b": row("2026-12-17T18:00:00+00:00", 2, 2, bf=True),
                "c": row("2026-12-17T18:00:00+00:00", 0, 0, settled=False)}
        self.assertEqual(T.sync(self.c, arch, self.now), 1)
        arch["a"]["hg"] = 5
        self.assertEqual(T.sync(self.c, arch, self.now), 0)
        self.assertEqual(self.c.execute("SELECT hg FROM track_record").fetchall(), [(1,)])

    def test_stats_markets_and_calibration(self):
        arch = {"a": row("2026-12-17T18:00:00+00:00", 1, 0), "b": row("2026-12-16T18:00:00+00:00", 0, 3)}
        T.sync(self.c, arch, self.now)
        st = T.stats(self.c, self.now)
        self.assertEqual(st["n"], 2)
        self.assertEqual(st["markets"]["main"], {"hits": 1, "n": 2, "pct": 50})
        self.assertEqual(st["markets"]["exact"]["hits"], 1)
        self.assertEqual(st["calibration"][0]["n"], 2)
        self.assertEqual(len(st["daily"]), 30)
        html = T.render("ku", st, {}, "/lang/ku/accuracy", "all", lambda k, f: f, lambda l: l, lambda m: "/m/" + m)
        self.assertIn("50%", html)

    def test_empty_page_and_all_languages(self):
        self.assertEqual(len(T.STR), 20)
        st = T.stats(self.c, self.now)
        self.assertIn("tr-empty", T.render("en", st, {}, "/accuracy", "all", None, None, None))


if __name__ == "__main__":
    unittest.main()
