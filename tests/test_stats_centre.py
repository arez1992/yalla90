import json
import unittest
from unittest.mock import patch

from tests.test_club_pwa import ClubPwaRoutes
from tests.test_compare import PROFILES, LEADERS

import club_pages
import compare
import server
import stats_centre


def res(i, h, a, hg, ag, day):
    return {"id": i, "league": "39", "season": 2026, "hk": h, "ak": a, "home": {"50": "Manchester City", "40": "Liverpool", "33": "Manchester United"}[h],
            "away": {"50": "Manchester City", "40": "Liverpool", "33": "Manchester United"}[a], "kickoff": f"2026-10-{day:02d}T15:00:00Z",
            "hg": hg, "ag": ag, "status": "FT"}


ROWS = [res(1, "50", "40", 3, 0, 1), res(2, "40", "33", 2, 2, 2), res(3, "33", "50", 0, 1, 3), res(4, "40", "50", 1, 1, 4),
        res(5, "50", "33", 5, 1, 5), res(6, "33", "40", 0, 2, 6), res(7, "50", "40", 2, 1, 7), res(8, "40", "33", 3, 0, 8),
        res(9, "33", "50", 1, 4, 9), res(10, "50", "33", 2, 0, 10), res(11, "40", "50", 0, 0, 11)]


class StatsCentre(ClubPwaRoutes):
    def setUp(self):
        stats_centre._CACHE.clear()
        for p in (patch("league_seo.season_history", lambda lid, meta: (2026, ROWS if str(lid) == "39" else [])),
                  patch.object(compare, "data", lambda: (PROFILES, LEADERS))):
            p.start()
            self.addCleanup(p.stop)
        with server.closing(server.db()) as c, c:
            uid = c.execute("INSERT INTO users(email,pw,created) VALUES(?,?,?)",
                            (f"st{id(self)}@example.test", "x", server.iso(server.now_utc()))).lastrowid
        self.auth = {"Authorization": "Bearer " + server.make_token(uid)}

    def test_team_figures_are_computed_from_real_results(self):
        t = stats_centre.team_rows(ROWS)
        city = t["50"]
        self.assertEqual((city["p"], city["w"], city["d"], city["l"], city["gf"], city["ga"]), (8, 6, 2, 0, 18, 4))
        self.assertEqual(city["unbeaten"], 8)
        s = stats_centre.summary(ROWS)
        self.assertEqual(s["n"], 11)
        self.assertAlmostEqual(s["gpm"], 31 / 11)
        rec = stats_centre.records(ROWS, t)
        self.assertEqual(rec["big"]["id"], 5)        # 5-1

    def test_public_page_previews_and_locks(self):
        r = self.client.get("/lang/ku/stats")
        self.assertEqual(r.status_code, 200)
        self.assertIn(stats_centre.tr("ku", "title"), r.text)
        self.assertIn('id="stFull"', r.text)
        self.assertIn(stats_centre.tr("ku", "l_cmp"), r.text)    # rankings need an account   # Explore sections are open to everyone now
        self.assertEqual(self.client.get("/stats/999999").status_code, 404)

    def test_full_stats_need_login(self):
        self.assertEqual(self.client.get("/api/stats/full?league=39&lang=en").status_code, 401)
        r = self.client.get("/api/stats/full?league=39&lang=en", headers=self._premium())
        self.assertEqual(r.status_code, 200)
        html = r.json()["html"]
        for key in ("t_players", "t_teams", "t_leagues", "t_records", "t_ai", "best_att", "big_win"):
            self.assertIn(stats_centre.tr("en", key), html)
        self.assertIn("Manchester City", html)
        self.assertIn("no-store", r.headers["cache-control"])


    def _premium(self):
        with server.closing(server.db()) as c, c:
            pid = c.execute("INSERT INTO users(email,pw,created,premium_until) VALUES(?,?,?,?)",
                            (f"pmx{id(self)}@example.test", "x", server.iso(server.now_utc()), "2099-01-01T00:00:00+00:00")).lastrowid
        return {"Authorization": "Bearer " + server.make_token(pid)}

    def test_deep_stats_are_premium(self):
        free = self.client.get("/api/stats/full?league=39&lang=en", headers=self.auth).json()["html"]
        self.assertIn("y90-pm", free)
        self.assertIn(stats_centre.tr("en", "t_players"), free)
        self.assertNotIn(stats_centre.tr("en", "per90"), free)          # per-90 boards are Premium
        self.assertEqual(free.count('class="y90-pm"'), 3)              # per-90 boards, league comparison, insights
        self.assertIn(stats_centre.tr("en", "best_att"), free)          # team boards stay free
        full = self.client.get("/api/stats/full?league=39&lang=en", headers=self._premium()).json()["html"]
        self.assertNotIn("y90-pm", full)
        self.assertIn(stats_centre.tr("en", "best_att"), full)

    def test_every_language_has_every_key(self):
        keys = set(stats_centre.COPY["en"])
        self.assertEqual(len(stats_centre.COPY), 20)
        for lang, pack in stats_centre.COPY.items():
            self.assertEqual(set(pack), keys, lang)

    def test_sitemap_lists_stats(self):
        self.assertIn("/stats</loc>", self.client.get("/sitemap-compare.xml").text)


if __name__ == "__main__":
    unittest.main()
