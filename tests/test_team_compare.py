import unittest
from unittest.mock import patch

from tests.test_club_pwa import ClubPwaRoutes, DATA
from tests.test_compare import PROFILES, LEADERS

import compare
import server
import team_compare


def stats(team, w, d, l, gf, ga, cs):
    return [{"league": {"name": "Premier League", "season": 2026}, "form": "WWDLW",
             "fixtures": {"played": {"home": 8, "away": 7, "total": w + d + l}, "wins": {"home": 6, "away": w - 6, "total": w},
                          "draws": {"total": d}, "loses": {"total": l}},
             "goals": {"for": {"total": {"total": gf}}, "against": {"total": {"total": ga}}},
             "clean_sheet": {"total": cs}, "failed_to_score": {"total": 1}, "penalty": {"scored": {"total": 2}},
             "cards": {"yellow": {"0-15": {"total": 3}, "16-30": {"total": 5}}},
             "lineups": [{"formation": "4-3-3", "played": 10}, {"formation": "4-2-3-1", "played": 5}]}]


CACHE = {
    ("teams", (("id", "50"),)): [{"team": {"name": "Manchester City", "country": "England", "founded": 1880, "logo": "https://media.api-sports.io/football/teams/50.png"},
                                 "venue": {"name": "Etihad Stadium", "capacity": 55097}}],
    ("teams/statistics", (("league", "39"), ("season", 2026), ("team", "50"))): stats(50, 10, 3, 2, 30, 12, 6),
    ("teams/statistics", (("league", "39"), ("season", 2026), ("team", "40"))): stats(40, 8, 4, 3, 25, 15, 4),
    ("players/squads", (("team", "50"),)): [{"players": [{"id": 1, "age": 20, "position": "Goalkeeper"}, {"id": 2, "age": 30, "position": "Attacker"}]}],
}


def fake_read(endpoint, params):
    return CACHE.get((endpoint, tuple(sorted(params.items()))), [])


class TeamCompare(ClubPwaRoutes):
    def setUp(self):
        team_compare.DEMAND.clear()
        for p in (patch.object(team_compare, "read", fake_read), patch("home_slides.season", lambda lid: 2026),
                  patch.object(compare, "data", lambda: (PROFILES, LEADERS))):
            p.start()
            self.addCleanup(p.stop)
        with server.closing(server.db()) as c, c:
            uid = c.execute("INSERT INTO users(email,pw,created) VALUES(?,?,?)",
                            (f"fan{id(self)}@example.test", "x", server.iso(server.now_utc()))).lastrowid
        self.auth = {"Authorization": "Bearer " + server.make_token(uid)}
        with server.closing(server.db()) as c, c:
            pid = c.execute("INSERT INTO users(email,pw,created,premium_until) VALUES(?,?,?,?)",
                            (f"pm{id(self)}@example.test", "x", server.iso(server.now_utc()), "2099-01-01T00:00:00+00:00")).lastrowid
        self.premium = {"Authorization": "Bearer " + server.make_token(pid)}

    def test_landing_lists_rivalries(self):
        r = self.client.get("/lang/ku/compare/teams")
        self.assertEqual(r.status_code, 200)
        self.assertIn(compare.tr("ku", "t_center"), r.text)
        self.assertIn("/lang/ku/compare/teams/50-manchester-city-vs-33-manchester-united", r.text)

    def test_pair_page_is_public_preview_with_login_gate(self):
        r = self.client.get("/compare/teams/50-x-vs-40", follow_redirects=False)
        self.assertEqual((r.status_code, r.headers["location"]), (308, "/compare/teams/50-manchester-city-vs-40-liverpool"))
        html = self.client.get("/compare/teams/50-manchester-city-vs-40-liverpool").text
        self.assertIn("Etihad Stadium", html)              # public team profile
        self.assertIn("1880", html)
        self.assertIn('id="pcFull"', html)                 # numbers behind the free account
        self.assertIn(compare.tr("en", "t_stats"), html)   # Explore sections are open to everyone now
        self.assertIn("noindex", html)                      # not a famous pair
        self.assertTrue(any(v[0] == "teams" and v[1] == {"id": "40"} for v in team_compare.DEMAND.values()))

    def test_full_comparison_needs_login(self):
        q = "/api/compare/full?k=team&a=50&b=40&lang=en"
        self.assertEqual(self.client.get(q).status_code, 401)
        free = self.client.get(q, headers=self.auth).json()["html"]
        self.assertIn("Season 2026/27 · Premier League", free)     # basic stats stay free with an account
        self.assertIn("Head to head", free)
        self.assertIn("y90-pm", free)                              # the deep part is Premium
        self.assertNotIn("4-3-3", free)
        self.assertNotIn("pc-radar", free)
        self.assertNotIn("stronger attack", free)
        r = self.client.get(q, headers=self.premium)
        self.assertEqual(r.status_code, 200)
        html = r.json()["html"]
        self.assertNotIn("y90-pm", html)
        self.assertIn("Season 2026/27 · Premier League", html)
        self.assertIn("4-3-3", html)
        self.assertIn("Manchester City has the stronger attack", html)   # 2.0 vs 1.67 goals per match
        self.assertIn("pc-radar", html)
        self.assertIn("no-store", r.headers["cache-control"])

    def test_player_comparison_is_gated_too(self):
        html = self.client.get("/compare/7-erling-haaland-vs-8-kylian-mbappe").text
        self.assertIn('id="pcFull"', html)
        self.assertIn('class="pc-radar"', html)   # Explore sections are open to everyone now
        self.assertIn("195 cm", html)                       # profile stays public
        self.assertEqual(self.client.get("/api/compare/full?k=player&a=7&b=8").status_code, 401)
        body = self.client.get("/api/compare/full?k=player&a=7&b=8&lang=de", headers=self.auth).json()["html"]
        self.assertIn('class="pc-radar"', body)
        self.assertIn("Saison 2026/27 · Premier League", body)
        self.assertIn("Mbappe kreiert mehr Chancen", body)

    def test_search_and_sitemap(self):
        self.assertEqual(self.client.get("/api/compare/teams/search?q=liver").json()[0]["id"], 40)
        x = self.client.get("/sitemap-compare.xml").text
        self.assertIn("/compare/teams/50-manchester-city-vs-33-manchester-united", x)
        self.assertIn("/compare/teams", x)

    def test_missing_data_is_never_zero(self):
        t = team_compare.team(40, DATA)
        self.assertIsNone(t.get("founded"))
        self.assertIsNone(t.get("squad"))
        html = team_compare.preview("en", team_compare.team(50, DATA), t)
        self.assertIn("—", html)


if __name__ == "__main__":
    unittest.main()
