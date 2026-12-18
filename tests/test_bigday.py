import datetime as dt
import unittest
from unittest import mock

import telegram_channel as tc

UTC = dt.timezone.utc


def data():
    teams = {str(i): [f"Team{i}", f"T{i}", "#111111", "#ffffff", None] for i in range(1, 9)}
    return {"teams": teams, "leagues": {"39": {"name": "Premier League"}, "88": {"name": "Eredivisie"}},
            "matches": [{"id": "a", "league": "39", "kickoff": "2026-12-19T15:00:00Z", "hk": "1", "ak": "2"},
                        {"id": "b", "league": "39", "kickoff": "2026-12-19T17:30:00Z", "hk": "3", "ak": "4"},
                        {"id": "c", "league": "88", "kickoff": "2026-12-19T15:00:00Z", "hk": "5", "ak": "6"}],
            "past": []}


class BigDayTests(unittest.TestCase):
    def test_big_day_only_for_big_five_and_ucl(self):
        bd = tc.big_day(data(), dt.datetime(2026, 12, 19, 9, tzinfo=UTC))
        self.assertEqual(list(bd), ["39"])
        self.assertEqual(tc.big_day(data(), dt.datetime(2026, 12, 21, 9, tzinfo=UTC)), {})

    def test_matchday_preview_from_10_baghdad_with_every_fixture(self):
        with mock.patch("auto_analysis.free_ids", return_value={"a"}):
            self.assertEqual(tc.matchday_previews(data(), dt.datetime(2026, 12, 19, 6, tzinfo=UTC), "https://y"), [])
            posts = tc.matchday_previews(data(), dt.datetime(2026, 12, 19, 8, tzinfo=UTC), "https://y")
        self.assertEqual([p["key"] for p in posts], ["md:39:2026-12-19"])
        self.assertIn("PREMIER LEAGUE MATCHDAY", posts[0]["text"])
        self.assertIn("Team3", posts[0]["text"])

    def test_every_big_league_match_gets_live_coverage(self):
        d = data()
        with mock.patch.object(tc, "_big", return_value=False):
            self.assertTrue(tc._cover(d, d["matches"][1]))
            self.assertFalse(tc._cover(d, d["matches"][2]))

    def test_league_results_only_when_all_finished(self):
        d = data()
        fin = [dict(d["matches"][0], hg=2, ag=0, tip={"k": "H"})]
        with mock.patch.object(tc, "_finished", return_value=fin):
            self.assertEqual(tc.matchday_results(d, dt.datetime(2026, 12, 19, 20, tzinfo=UTC), "https://y"), [])
        fin.append(dict(d["matches"][1], hg=1, ag=1, tip={"k": "A"}))
        with mock.patch.object(tc, "_finished", return_value=fin):
            posts = tc.matchday_results(d, dt.datetime(2026, 12, 19, 20, tzinfo=UTC), "https://y")
        self.assertEqual(len(posts), 1)
        self.assertIn("1/2 correct", posts[0]["text"])


if __name__ == "__main__":
    unittest.main()
