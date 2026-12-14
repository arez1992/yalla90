import sqlite3, unittest
from datetime import datetime, timedelta, timezone

import round_reports

NOW = datetime(2026, 12, 14, 12, tzinfo=timezone.utc)
TEAMS = [(50, "Manchester City"), (40, "Liverpool"), (42, "Arsenal"), (49, "Chelsea")]


def fx(fid, rnd, day, h, a, hg=None, ag=None):
    st = "FT" if hg is not None else "NS"
    return {"fixture": {"id": fid, "date": (NOW + timedelta(days=day)).strftime("%Y-%m-%dT%H:%M:%S+00:00"), "status": {"short": st}},
            "league": {"id": 39, "season": 2026, "round": f"Regular Season - {rnd}"},
            "teams": {"home": {"id": h[0], "name": h[1], "logo": None}, "away": {"id": a[0], "name": a[1], "logo": None}},
            "score": {"fulltime": {"home": hg, "away": ag}}}


def records():
    c, l, a, ch = TEAMS
    return [fx(1, 1, -9, c, l, 2, 0), fx(2, 1, -9, a, ch, 1, 1),
            fx(3, 2, -2, l, a, 3, 0), fx(4, 2, -2, ch, c, 4, 1),
            fx(5, 3, 3, c, a), fx(6, 3, 3, l, ch)]


class RoundReportTests(unittest.TestCase):
    def test_only_recently_completed_rounds_with_real_numbers(self):
        out = round_reports.build("39", {"name": "Premier League"}, records(), NOW)
        self.assertEqual([r[0] for r in out], ["Regular Season - 2"])
        f = out[0][2]
        self.assertEqual(f["stats"], {"goals": 8, "gpm": 4.0, "hw": 2, "d": 0, "aw": 0, "cs": 1})
        self.assertEqual(f["biggest"], "4")  # 4-1 and 3-0 share the margin; more goals wins the tie
        self.assertEqual(f["most"], "4")
        self.assertEqual(f["next_round"], "Regular Season - 3")
        self.assertEqual([g["id"] for g in f["next"]], ["5", "6"])
        self.assertEqual([(x["name"], x["pts"]) for x in f["table"]][:2], [("Chelsea", 4), ("Liverpool", 3)])
        self.assertTrue(all(x["p"] == 2 for x in f["table"]))
        self.assertTrue(any(c["up"] > 0 for c in f["climbers"]))

    def test_rescheduled_leftover_round_is_skipped(self):
        recs = records()
        recs[1]["fixture"]["date"] = (NOW - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S+00:00")  # round 1 game replayed late
        recs.append(dict(recs[2]))  # duplicate record of the same fixture
        out = round_reports.build("39", {"name": "Premier League"}, recs, NOW)
        self.assertEqual([r[0] for r in out], ["Regular Season - 2"])
        self.assertEqual(len(out[0][2]["games"]), 2)

    def test_incomplete_round_is_not_published(self):
        recs = records()
        recs[3]["fixture"]["status"]["short"] = "NS"
        recs[3]["score"]["fulltime"] = {"home": None, "away": None}
        self.assertEqual(round_reports.build("39", {"name": "Premier League"}, recs, NOW), [])

    def test_page_renders_in_rtl_language(self):
        rnd, season, facts = round_reports.build("39", {"name": "Premier League"}, records(), NOW)[0]
        r = {"key": "39-2026-regular-season-2", "league": "39", "season": season, "round": rnd, "published": "2026-12-14T12:00:00Z", "facts": facts}
        html = round_reports.page(r, "ku", {}, {}, {"5"})
        self.assertIn("گەڕی 2", html)
        self.assertIn("/lang/ku/analysis/match/5", html)
        self.assertIn("/lang/ku/team/50-manchester-city", html)
        self.assertEqual(round_reports.path("ar", r), "/lang/ar/news/round/39-2026-regular-season-2")


if __name__ == "__main__":
    unittest.main()
