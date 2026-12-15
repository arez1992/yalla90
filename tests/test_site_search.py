import unittest
from unittest.mock import patch

from tests.test_club_pwa import ClubPwaRoutes, DATA

import server
import site_search


class Search(ClubPwaRoutes):
    def setUp(self):
        site_search._IDX.update(at=0, key=None, rows=[])

    def test_finds_clubs_players_leagues(self):
        j = self.client.get("/api/search?q=manch&lang=ku").json()
        self.assertEqual(j["teams"][0]["name"], "Manchester City")
        self.assertEqual(j["teams"][0]["href"], "/lang/ku/team/50-manchester-city")
        self.assertIn("Premier League", j["teams"][0]["sub"])
        self.assertEqual(self.client.get("/api/search?q=haal").json()["players"][0]["href"], "/player/7-erling-haaland")
        self.assertEqual(self.client.get("/api/search?q=premier").json()["leagues"][0]["name"], "Premier League")
        self.assertEqual(self.client.get("/api/search?q=x").json(), {"players": [], "teams": [], "leagues": []})
        # accents and case do not matter
        self.assertEqual(site_search.norm("Mbappé  FC"), "mbappe fc")

    def test_log_and_stats(self):
        ua = {"user-agent": "Mozilla/5.0"}
        self.client.post("/api/search/log", json={"q": "Haaland", "n": 1, "pick": "player"}, headers=ua)
        self.client.post("/api/search/log", json={"q": "Unknown FC", "n": 0}, headers=ua)
        with server.closing(server.db()) as c:
            st = site_search.stats(c, "2000-01-01")
        self.assertIn(("haaland", 1), st["top"])
        self.assertEqual(st["none"], [("unknown fc", 1)])
        self.assertEqual(st["picks"], {"player": 1})

    def test_home_has_search_box(self):
        self.assertIn('id="srch"', self.client.get("/").text)
        js = self.client.get("/assets/search.js").text
        self.assertIn("گەڕان بۆ یاریزان", js)
        self.assertNotIn("__L__", js)


class LiveInSearchAndClubPage(unittest.TestCase):
    def setUp(self):
        self.data = {"generated": "live-t", "leagues": {"140": {"name": "La Liga", "country": "Spain", "kind": "league"}},
                     "teams": {"529": ["Barcelona"], "715": ["Zaragoza"]},
                     "matches": [{"id": 9001, "hk": 715, "ak": 529, "kickoff": "2026-12-15T20:00:00+00:00", "league": "140"}], "past": []}
        self.live = {"9001": {"st": "2H", "el": 67, "hg": 0, "ag": 1, "ko": "2026-12-15T20:00:00+00:00"}}

    def test_search_shows_live_match_for_club(self):
        import site_search
        site_search._IDX["key"] = None
        r = site_search.search(self.data, "barc", "ku", live=self.live)
        lv = r["teams"][0]["live"]
        self.assertEqual((lv["h"], lv["hg"], lv["ag"], lv["a"], lv["min"]), ("Zaragoza", 0, 1, "Barcelona", "67'"))
        self.assertEqual(lv["href"], "/lang/ku/match/9001")
        self.assertNotIn("live", site_search.search(self.data, "barc", "en", live={})["teams"][0])

    def test_club_page_next_match_turns_live(self):
        import club_pages
        html = club_pages.team_page(self.data, "en", "529", None, live=self.live)
        self.assertIn("Live now", html)
        self.assertIn("0 – 1", html)
        self.assertIn("67&#x27;", html)
        self.assertIn('data-mid="9001"', html)
        calm = club_pages.team_page(self.data, "en", "529", None, live={})
        self.assertIn("Next match", calm)
        self.assertNotIn("class=\"mid cp-live\"", calm)
        done = club_pages.team_page(self.data, "en", "529", None, live={"9001": {"st": "FT", "hg": 0, "ag": 1}})
        self.assertNotIn("class=\"cp-next\"", done)
