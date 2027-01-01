import json
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_club_pwa import ClubPwaRoutes, DATA
from tests.test_compare import PROFILES, LEADERS
NAMES = {"50": "Manchester City", "40": "Liverpool", "33": "Manchester United", "42": "Arsenal", "47": "Tottenham", "49": "Chelsea"}


def res(i, h, a, hg, ag, day):
    return {"id": i, "league": "39", "season": 2026, "hk": h, "ak": a, "home": NAMES[h], "away": NAMES[a],
            "kickoff": f"2026-10-{day:02d}T15:00:00Z", "hg": hg, "ag": ag, "status": "FT"}


IDS = list(NAMES)
ROWS = [res(n * 10 + j, IDS[(n + j) % 6], IDS[(n + j + 1 + n % 5) % 6], (n * 7 + j) % 4, (n * 3 + j * 2) % 3, 1 + n)
        for n in range(8) for j in range(3) if IDS[(n + j) % 6] != IDS[(n + j + 1 + n % 5) % 6]]

import analysis_center as AC
import compare
import server
import stats_centre


class AnalysisCenter(ClubPwaRoutes):
    def setUp(self):
        stats_centre._CACHE.clear()
        for p in (patch("league_seo.season_history", lambda lid, meta: (2026, ROWS if str(lid) == "39" else [])),
                  patch.object(compare, "data", lambda: (PROFILES, LEADERS))):
            p.start()
            self.addCleanup(p.stop)
        with server.closing(server.db()) as c, c:
            uid = c.execute("INSERT INTO users(email,pw,created) VALUES(?,?,?)",
                            (f"ac{id(self)}@example.test", "x", server.iso(server.now_utc()))).lastrowid
        self.auth = {"Authorization": "Bearer " + server.make_token(uid)}

    def test_every_language_has_every_key(self):
        pack = json.loads(Path("langpacks/analysis_center.json").read_text(encoding="utf-8"))
        self.assertEqual(len(pack), 20)
        for lang, v in pack.items():
            self.assertEqual(set(v), set(pack["en"]), lang)

    def test_competition_from_real_results(self):
        art = AC.competition("en", DATA, "39")
        self.assertIsNotNone(art)
        # City 20 pts (6W 2D), Liverpool and United behind: sentence numbers come from the table
        t = stats_centre.team_rows(ROWS)
        lead = max(t.values(), key=lambda r: r["pts"])
        self.assertIn(lead["name"], art["public"])
        self.assertIn("Title race", art["full"])
        self.assertIsNone(AC.competition("en", DATA, "999"))

    def test_team_and_player(self):
        team = AC.team("ku", DATA, "50")
        self.assertIsNotNone(team)
        self.assertIn("Manchester City", team["title"])
        player = AC.player("en", DATA, "7")
        self.assertIsNotNone(player)
        self.assertIn("18 goals in 1300 minutes", player["public"])
        self.assertIn("Per 90 minutes", player["full"])
        self.assertIsNone(AC.player("en", DATA, "999999"))

    def test_statistics_need_enough_matches(self):
        with patch("league_seo.season_history", lambda lid, meta: (2026, ROWS[:10])):
            stats_centre._CACHE.clear()
            self.assertIsNone(AC.stats("en", DATA, "39"))      # 10 matches < 20: no comparison is made up
        stats_centre._CACHE.clear()
        art = AC.stats("en", DATA, "39")
        self.assertIsNotNone(art)
        self.assertIn("goals per match", art["public"])

    def test_tactics_only_with_provider_data(self):
        with patch("team_compare.team", lambda tid, site, season=None: {"stats": {"lineups": [("4-3-3", 10), ("4-2-3-1", 5)]},
                                                                       "advanced": {"pos": 61, "acc": 88, "sh": 16.2, "on": 6.1}}):
            art = AC.tactics("en", DATA, "50")
        self.assertIn("4-3-3", art["full"])
        self.assertIn("61%", art["full"])
        with patch("team_compare.team", lambda tid, site, season=None: {}):
            self.assertIsNone(AC.tactics("en", DATA, "50"))

    def test_routes_preview_and_login(self):
        r = self.client.get("/analysis/competition/39")
        self.assertEqual(r.status_code, 200)
        self.assertIn('id="acFull"', r.text)
        self.assertIn('class="ac-tbl"', r.text)            # the full tables are not in the public page   # Explore sections are open to everyone now
        self.assertEqual(self.client.get("/lang/ku/analysis/center").status_code, 200)
        self.assertEqual(self.client.get("/analysis/competition/999").status_code, 404)
        self.assertEqual(self.client.get("/analysis/team/50").status_code, 200)
        q = "/api/analysis-center/full?k=competition&i=39&lang=en"
        self.assertEqual(self.client.get(q).status_code, 401)
        full = self.client.get(q, headers=self.auth)
        self.assertEqual(full.status_code, 200)
        self.assertIn("Relegation fight", full.json()["html"])
        self.assertEqual(self.client.get("/api/analysis-center/full?k=bad&i=39&lang=en", headers=self.auth).status_code, 404)
        self.assertIn("/analysis/competition/39", self.client.get("/sitemap-compare.xml").text)


if __name__ == "__main__":
    unittest.main()
