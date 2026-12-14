import unittest
from unittest.mock import patch

import analysis_players
import tiers


def players(team):
    def row(pid, name, g, a, mins, rating):
        return {"player": {"id": pid, "name": name, "photo": f"https://media.api-sports.io/football/players/{pid}.png"},
                "statistics": [{"team": {"id": team}, "games": {"appearences": 15, "minutes": mins, "rating": rating, "position": "F"},
                                "goals": {"total": g, "assists": a}}]}
    return [row(team * 10 + 1, "Star", 12, 4, 1300, "7.6"), row(team * 10 + 2, "Mid", 2, 5, 1250, "7.0"),
            row(team * 10 + 3, "Back", 0, 1, 1350, "6.8"), row(team * 10 + 4, "Sub", 1, 0, 200, "6.5")]


def fake_read(endpoint, params):
    if endpoint == "fixtures":
        return [{"fixture": {"id": 99}, "league": {"season": 2026}}]
    if endpoint == "players":
        return players(int(params["team"])) if params["page"] == 1 else []
    if endpoint == "injuries":
        return [{"team": {"id": 1}, "player": {"id": 11, "name": "Star", "reason": "Hamstring"}}]
    if endpoint == "fixtures/lineups":
        return [{"team": {"id": 2}, "startXI": [{"player": {"id": 22}}, {"player": {"id": 23}}]}]
    return None


class PlayerAnalysis(unittest.TestCase):
    def test_tiers(self):
        self.assertEqual(tiers.club("Real Madrid", "140"), 1)
        self.assertEqual(tiers.club("Getafe", "140", rank=3), 1)
        self.assertEqual(tiers.club("Getafe", "140", rank=12), 2)
        self.assertEqual(tiers.club("Preston", "40"), 3)

    def test_absence_and_lineup_impact(self):
        with patch.object(analysis_players.match_data, "read", side_effect=fake_read):
            html = analysis_players.pre_section("en", 99, ("1", "Home FC"), ("2", "Away FC"))
        self.assertIn("Key players", html)
        self.assertIn("Star is out (Hamstring)", html)
        self.assertIn("64% of Home FC", html)          # (12+4) of 25 goal involvements
        self.assertIn("High impact", html)
        self.assertIn("Star is not in the starting XI", html)   # away star (id 21) left out of the XI


if __name__ == "__main__":
    unittest.main()


class DailySelection(unittest.TestCase):
    def test_five_per_day_two_free_elite_first(self):
        import auto_analysis
        teams = {str(i): [n] for i, n in enumerate(["Real Madrid", "Barcelona", "Liverpool", "Arsenal", "Getafe", "Preston",
                                                     "Bolton", "Wrexham", "Bayern", "Leeds", "Hull", "Stoke"])}
        pairs = [(0, 1, "140"), (2, 3, "39"), (4, 5, "40"), (6, 7, "40"), (8, 9, "78"), (10, 11, "40"), (2, 9, "39")]
        data = {"teams": teams, "matches": [{"id": str(100 + i), "hk": str(h), "ak": str(a), "league": l,
                                             "kickoff": f"2026-12-13T{10+i:02d}:00:00Z", "free": i == 6}
                                            for i, (h, a, l) in enumerate(pairs)]}
        self.assertEqual((auto_analysis.DAILY, auto_analysis.FREE_PER_DAY), (10, 3))
        self.assertEqual(len(auto_analysis.daily_picks(data)["2026-12-13"]), 7)      # ten a day: all seven
        with patch.object(auto_analysis, "DAILY", 5), patch.object(auto_analysis, "FREE_PER_DAY", 2):
            self._ranking(auto_analysis, data)

    def _ranking(self, auto_analysis, data):
        picks = auto_analysis.daily_picks(data)["2026-12-13"]
        self.assertEqual(len(picks), 5)
        self.assertEqual(picks[:2], ["100", "101"])          # elite v elite first
        self.assertNotIn("105", picks)                         # Hull v Stoke left out
        free = auto_analysis.free_ids(data)
        self.assertEqual(len(free), 2)
        self.assertIn("106", free)                              # the public free pick is one of the free two


class InstagramEmbed(unittest.TestCase):
    def test_post_link_check_and_embed(self):
        import server, auto_analysis
        ok = server.INSTAGRAM_POST.fullmatch("https://www.instagram.com/p/DAbc123_x/")
        self.assertTrue(ok)
        self.assertTrue(server.INSTAGRAM_POST.fullmatch("https://www.instagram.com/realmadrid/reel/C9xyz12/"))
        self.assertIsNone(server.INSTAGRAM_POST.fullmatch("https://evil.example/p/DAbc123/"))
        self.assertIsNone(server.INSTAGRAM_POST.fullmatch("https://www.instagram.com/realmadrid/"))
        with patch.object(auto_analysis, "MEDIA", lambda f: "https://www.instagram.com/p/DAbc123_x/" if f == "7" else None):
            self.assertIn('data-instgrm-permalink="https://www.instagram.com/p/DAbc123_x/"', auto_analysis.instagram("7"))
            self.assertEqual(auto_analysis.instagram("8"), "")


class InstagramAuto(unittest.TestCase):
    def test_official_account_newest_relevant_post_and_manual_link_kept(self):
        import sqlite3
        from datetime import datetime, timezone
        import instagram_auto
        now = datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc)
        calls = []

        def graph(secret, path, params):
            calls.append(params["fields"])
            name = params["fields"].split("username(")[1].split(")")[0]
            followers = 5_000_000 if name != "fcbarcelona" else 10      # look-alike check
            return {"business_discovery": {"username": name, "followers_count": followers, "media": {"data": [
                {"caption": "Training", "timestamp": "2026-12-13T08:00:00+0000", "permalink": "https://www.instagram.com/p/NEWEST1/"},
                {"caption": "Matchday vs Barcelona", "timestamp": "2026-12-13T07:00:00+0000", "permalink": "https://www.instagram.com/reel/VSBARCA/?x=1"},
                {"caption": "Old", "timestamp": "2026-12-01T07:00:00+0000", "permalink": "https://www.instagram.com/p/OLD1234/"}]}}}

        self.assertEqual(instagram_auto.username("AC Milan"), "acmilan")
        self.assertEqual(instagram_auto.username("Preston"), None)
        url = instagram_auto.latest_post("1784", "tok", "realmadrid", "Barcelona", now, graph)
        self.assertEqual(url, "https://www.instagram.com/reel/VSBARCA/")          # names the opponent
        self.assertIsNone(instagram_auto.latest_post("1784", "tok", "fcbarcelona", "Real", now, graph))

        db = sqlite3.connect(":memory:")
        db.execute("CREATE TABLE analysis_media(fixture TEXT PRIMARY KEY, url TEXT NOT NULL, added_by INTEGER NOT NULL, added TEXT NOT NULL)")
        db.execute("INSERT INTO analysis_media VALUES('2','https://www.instagram.com/p/MANUAL1/',1,'x')")
        data = {"teams": {"1": ["Real Madrid"], "2": ["Barcelona"], "3": ["Getafe"]},
                "matches": [{"id": "1", "hk": "1", "ak": "2", "kickoff": "2026-12-13T20:00:00Z"},
                            {"id": "2", "hk": "3", "ak": "1", "kickoff": "2026-12-13T21:00:00Z"}]}
        with patch.object(instagram_auto, "connection", return_value=("1784", "tok")):
            self.assertEqual(instagram_auto.run(db, data, ["1", "2"], "/nowhere", now, graph), 1)
        self.assertEqual(dict(db.execute("SELECT fixture,url FROM analysis_media")),
                         {"1": "https://www.instagram.com/reel/VSBARCA/", "2": "https://www.instagram.com/p/MANUAL1/"})
