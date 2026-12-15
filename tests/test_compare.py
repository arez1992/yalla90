import json
import unittest
from unittest.mock import patch

from tests.test_club_pwa import ClubPwaRoutes

import compare


def season(**kw):
    base = {"league": "Premier League", "league_id": 39, "season": 2026, "team": 50, "team_name": "Manchester City", "pos": "F",
            "no": 9, "apps": 15, "min": 1300.0, "rating": 7.6, "g": 18.0, "a": 3.0, "on": 30.0, "kp": 14.0, "pacc": 74.0,
            "drb": 9.0, "duels": 120.0, "duelw": 50.0, "tkl": 6.0, "int": 2.0, "yc": 2.0, "rc": 0.0, "saves": None, "conceded": None}
    base.update(kw)
    return base


PROFILES = {
    7: {"id": 7, "name": "Erling Haaland", "photo": "https://media.api-sports.io/football/players/7.png", "age": 26,
        "nationality": "Norway", "height": "195 cm", "weight": "88 kg", "season": season()},
    8: {"id": 8, "name": "Kylian Mbappe", "photo": "https://media.api-sports.io/football/players/8.png", "age": 27,
        "nationality": "France", "height": "178 cm", "weight": None,
        "season": season(league="La Liga", team=541, team_name="Real Madrid", g=15.0, a=6.0, kp=30.0, drb=40.0, pacc=82.0)},
}
LEADERS = {"39": {"scorers": [7, 8]}}


class Compare(ClubPwaRoutes):
    def setUp(self):
        self.p = patch.object(compare, "data", lambda: (PROFILES, LEADERS))
        self.p.start()
        self.addCleanup(self.p.stop)

    def test_parse_and_paths(self):
        self.assertEqual(compare.parse_pair("7-erling-haaland-vs-8-kylian-mbappe"), (7, 8))
        self.assertEqual(compare.parse_pair("7-vs-8"), (7, 8))
        self.assertIsNone(compare.parse_pair("haaland-vs-mbappe"))

    def test_landing_and_home_card(self):
        r = self.client.get("/lang/ku/compare")
        self.assertEqual(r.status_code, 200)
        self.assertIn(compare.tr("ku", "center"), r.text)
        self.assertIn("/lang/ku/compare/7-erling-haaland-vs-8-kylian-mbappe", r.text)   # popular pair from the leaders
        self.assertIn("const EXPLORE=", open("template.html").read())

    def test_pair_page_season_basis(self):
        r = self.client.get("/compare/7-x-vs-8", follow_redirects=False)
        self.assertEqual((r.status_code, r.headers["location"]), (308, "/compare/7-erling-haaland-vs-8-kylian-mbappe"))
        r = self.client.get("/lang/de/compare/7-erling-haaland-vs-8-kylian-mbappe")
        self.assertEqual(r.status_code, 200)
        html = r.text
        self.assertIn("Saison 2026/27 · Premier League", html)
        self.assertIn("195 cm", html)
        self.assertIn("pc-radar", html)
        self.assertIn("Mbappe kreiert mehr Chancen", html)        # 30 vs 14 key passes per 90
        self.assertNotIn("noindex", html)                          # popular pair: indexed
        self.assertNotIn(">0 kg", html)                            # missing weight is never a zero
        r = self.client.get("/compare/7-erling-haaland-vs-9-nobody")
        self.assertEqual(r.status_code, 404)

    def test_tracked_fallback_and_noindex(self):
        prof = {7: dict(PROFILES[7], season=None)}
        with patch.object(compare, "data", lambda: (prof, {})):
            r = self.client.get("/compare/7-erling-haaland-vs-8-kylian-mbappe")
            self.assertEqual(r.status_code, 404)                   # 8 unknown everywhere
            a = compare.player(7)
            self.assertIsNotNone(a["tracked"])
            self.assertEqual(compare.basis(a, {"season": None, "tracked": None}), None)

    def test_analysis_is_only_from_numbers(self):
        a, b = compare.player(7), compare.player(8)
        sa, sb = compare.stats(a, "season"), compare.stats(b, "season")
        lines = compare.analysis("en", a, b, sa, sb)
        self.assertTrue(any("Kylian Mbappe creates more chances" in x for x in lines))
        few = compare.analysis("en", a, b, dict(sa, min=100), sb)
        self.assertEqual(few, [compare.tr("en", "s_few")])

    def test_search_and_sitemap(self):
        r = self.client.get("/api/compare/search?q=mbap").json()
        self.assertEqual(r[0]["id"], 8)
        self.assertEqual(self.client.get("/api/compare/search?q=m").json(), [])
        x = self.client.get("/sitemap-compare.xml").text
        self.assertIn("/compare/7-erling-haaland-vs-8-kylian-mbappe", x)
        self.assertIn('hreflang="ckb"', x)

    def test_every_language_has_every_phrase(self):
        import seo
        self.assertEqual(set(compare.COPY), set(seo.LANGUAGES))
        for lang, copy in compare.COPY.items():
            self.assertEqual(set(copy), set(compare.COPY["en"]), lang)


if __name__ == "__main__":
    unittest.main()
