import datetime as dt
import unittest

from tests.test_club_pwa import ClubPwaRoutes

import history
import server


class History(ClubPwaRoutes):
    def setUp(self):
        with server.closing(server.db()) as c, c:
            uid = c.execute("INSERT INTO users(email,pw,created) VALUES(?,?,?)",
                            (f"hs{id(self)}@example.test", "x", server.iso(server.now_utc()))).lastrowid
        self.auth = {"Authorization": "Bearer " + server.make_token(uid)}

    def test_data_is_consistent(self):
        self.assertEqual(history.most_titles("champions-league")[0], ("Real Madrid", 15))
        top = dict(history.most_titles("world-cup"))
        self.assertEqual((top["Brazil"], top["Germany"], top["Italy"]), (5, 4, 4))           # West Germany counted as Germany
        self.assertEqual(len(history.finals("world-cup")), 23)
        self.assertNotIn("2020", [b["year"] for b in history.DATA["ballon-dor"]])               # not awarded

    def test_on_this_day(self):
        today, items = history.on_this_day(dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc))
        self.assertTrue(today)
        self.assertEqual(items[0][1]["winner"], "Argentina")
        today, items = history.on_this_day(dt.datetime(2026, 12, 15, tzinfo=dt.timezone.utc))
        self.assertFalse(today)
        self.assertEqual(items[0][1]["date"], "2022-12-18")

    def test_pages_and_gate(self):
        r = self.client.get("/lang/ku/history")
        self.assertEqual(r.status_code, 200)
        self.assertIn(history.tr("ku", "title"), r.text)
        self.assertIn("/lang/ku/history/world-cup", r.text)
        page = self.client.get("/history/champions-league").text
        self.assertIn('id="hsFull"', page)
        self.assertIn("Steaua", page)                                    # full list needs an account   # Explore sections are open to everyone now
        self.assertEqual(self.client.get("/history/nope").status_code, 404)
        self.assertEqual(self.client.get("/api/history/full?c=champions-league").status_code, 401)
        full = self.client.get("/api/history/full?c=champions-league&lang=en", headers=self.auth)
        self.assertEqual(full.status_code, 200)
        self.assertIn("Steaua", full.json()["html"])

    def test_every_language_has_every_key(self):
        keys = set(history.COPY["en"])
        self.assertEqual(len(history.COPY), 20)
        for lang, pack in history.COPY.items():
            self.assertEqual(set(pack), keys, lang)

    def test_sitemap(self):
        self.assertIn("/history/ballon-dor</loc>", self.client.get("/sitemap-compare.xml").text)


if __name__ == "__main__":
    unittest.main()


class HistoryLinks(unittest.TestCase):
    def test_club_honours_match_exact_names_only(self):
        self.assertEqual(history.club_honours("Real Madrid"), [("champions-league", 15, "2023–24")])
        self.assertEqual(history.club_honours("Bayern München")[0][:2], ("champions-league", 6))
        self.assertEqual(history.club_honours("Inter Miami"), [])          # never "Inter Milan"
        self.assertEqual(history.club_honours("Some Club"), [])

    def test_player_awards_never_go_to_a_namesake(self):
        self.assertEqual(len(history.player_awards("Lionel Messi", "Inter Miami")), 8)
        self.assertEqual(history.player_awards("Luis Suárez", "Inter Miami"), [])   # the 1960 winner is another player
        self.assertEqual(history.player_awards("Rodri", "Manchester City"), ["2024"])
        self.assertEqual(history.player_awards("Rodri", "Real Betis"), [])

    def test_cluster_tiles_and_reverse_links(self):
        import analysis_center
        html = analysis_center.cluster_club("en", {}, "541", "Real Madrid")
        self.assertIn("15× UEFA Champions League", html)
        self.assertIn("/history/champions-league", html)
        self.assertIn("8× Ballon d&#x27;Or", analysis_center.cluster_player("en", {}, "154", "Lionel Messi", None, "Inter Miami"))
        links = {"club": {"Real Madrid": ("541", "Real Madrid")}, "player": {}}
        page = history.competition("en", "champions-league", links)
        self.assertIn('href="/team/541', page)
