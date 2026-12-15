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
