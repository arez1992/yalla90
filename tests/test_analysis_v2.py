import unittest
from unittest import mock

import analysis_v2


def fixture(fid, date, home, away, hg, ag):
    return {"fixture": {"id": fid, "date": date, "status": {"short": "FT"}},
            "teams": {"home": {"id": home, "name": f"T{home}"}, "away": {"id": away, "name": f"T{away}"}},
            "goals": {"home": hg, "away": ag}}


SEASON = [fixture(100 + i, f"2026-11-{10+i:02d}T15:00:00+00:00", 1 if i % 2 else 3, 3 if i % 2 else 1, 2, 1) for i in range(6)] + \
         [fixture(200 + i, f"2026-11-{10+i:02d}T15:00:00+00:00", 2, 4, 0, 0) for i in range(6)]


def payload(endpoint, params):
    fid = params.get("fixture") or params.get("id")
    if endpoint == "fixtures":
        return [{"fixture": {"id": int(fid)}, "league": {"season": 2026}}]
    team = 1 if fid.startswith("10") else 2
    if endpoint == "fixtures/players":
        return [{"team": {"id": team}, "players": [
            {"player": {"id": 9, "name": "Striker"}, "statistics": [{"games": {"minutes": 90, "number": 9, "substitute": False},
             "goals": {"total": 1, "assists": 0}, "shots": {"total": 4, "on": 2}, "passes": {"key": 1},
             "duels": {"won": 3}, "dribbles": {"success": 1}, "tackles": {"total": 0, "interceptions": 0}}]},
            {"player": {"id": 4, "name": "Anchor"}, "statistics": [{"games": {"minutes": 90, "number": 4, "substitute": False},
             "goals": {"total": 0, "assists": 0}, "shots": {"total": 0, "on": 0}, "passes": {"key": 0},
             "duels": {"won": 6}, "dribbles": {"success": 0}, "tackles": {"total": 3, "interceptions": 2}}]}]}]
    if endpoint == "fixtures/statistics":
        return [{"team": {"id": team}, "statistics": [{"type": "Ball Possession", "value": "61%"}, {"type": "Passes %", "value": "88%"},
                                                     {"type": "Total Shots", "value": 15}, {"type": "Shots on Goal", "value": 3},
                                                     {"type": "expected_goals", "value": "1.10"}]},
                {"team": {"id": 99}, "statistics": [{"type": "Total Shots", "value": 7}, {"type": "expected_goals", "value": "0.70"}]}]
    if endpoint == "fixtures/lineups":
        xi = [{"player": {"id": n, "number": n, "name": f"P{n}", "grid": g}} for n, g in
              ((1, "1:1"), (2, "2:1"), (3, "2:2"), (4, "2:3"), (5, "2:4"), (6, "3:1"), (7, "3:2"), (8, "4:1"), (10, "4:2"), (11, "4:3"), (9, "5:1"))]
        return [{"team": {"id": team}, "formation": "4-2-3-1", "startXI": xi}]
    return None


class AnalysisV2Tests(unittest.TestCase):
    def setUp(self):
        self.p = [mock.patch("match_data.read", side_effect=payload),
                  mock.patch("league_seo.cache_response", return_value=SEASON)]
        for p in self.p:
            p.start()
        self.match = {"id": "555", "league": "39", "hk": "1", "ak": "2", "kickoff": "2026-12-12T17:30:00+00:00"}

    def tearDown(self):
        for p in self.p:
            p.stop()

    def test_needed_lists_last_five_per_club(self):
        need = analysis_v2.needed(self.match)
        self.assertEqual(len(need), 10)
        self.assertIn("105", need)

    def test_report_sections_and_observations(self):
        html = analysis_v2.section("ku", self.match, ("City", "Blues"))
        for text in ("ڕاپۆرتی ناسینی ڕکابەر", "#9 Striker\u2069", "4-2-3-1", "v2-field", "11/11", "61%", "ململانێی سەرەکی"):
            self.assertIn(text, html)
        en = analysis_v2.section("en", self.match, ("City", "Blues"))
        self.assertIn("controls the ball", en)
        self.assertIn("Key battle: \u2068#9 Striker\u2069 (City) against \u2068#4 Anchor\u2069 (Blues).", en)

    def test_desk_for_corporate_centre(self):
        data = {"teams": {"1": ["City"], "2": ["Blues"]}, "matches": [self.match]}
        with mock.patch("auto_analysis.picked_ids", return_value={"555"}):
            rows = analysis_v2.desk(data)
        self.assertTrue(rows[0]["complete"])
        self.assertTrue(rows[0]["story_lines"])


if __name__ == "__main__":
    unittest.main()
