import unittest
from unittest.mock import patch

import analysis_center
import compare


class CompareIndexing(unittest.TestCase):
    def test_sitemap_pairs_are_all_indexable(self):
        import server
        pairs = [({"id": i, "name": f"A{i}"}, {"id": i + 100, "name": f"B{i}"}) for i in range(40)]
        with patch.object(compare, "popular", side_effect=lambda views=(), limit=12: pairs[:limit]):
            pop = compare.popular((), limit=server.SITEMAP_PAIRS)
            for x, y in compare.popular((), limit=server.SITEMAP_PAIRS):
                self.assertTrue(compare.indexable(x["id"], y["id"], pop))


class TacticsLinks(unittest.TestCase):
    def test_no_tactics_link_without_data(self):
        with patch.object(analysis_center, "has_tactics", return_value=False), \
                patch.object(analysis_center, "_team_league", return_value="39"):
            html = analysis_center.nav("en", "team", "33", {"leagues": {"39": {"name": "Premier League"}}})
        self.assertNotIn("/analysis/tactics/33", html)
        with patch.object(analysis_center, "has_tactics", return_value=True), \
                patch.object(analysis_center, "_team_league", return_value="39"):
            html = analysis_center.nav("en", "team", "33", {"leagues": {"39": {"name": "Premier League"}}})
        self.assertIn("/analysis/tactics/33", html)


class TeamRegistry(unittest.TestCase):
    def test_team_page_survives_leaving_the_data_window(self):
        import os, tempfile
        from fastapi.testclient import TestClient
        import server
        d = tempfile.mkdtemp()
        data = {"teams": {"50": ["Manchester City", "MCI", "#000", "#fff", None], "40": ["Liverpool", "LIV", "#000", "#fff", None]},
                "leagues": {"39": {"name": "Premier League", "kind": "league"}},
                "matches": [], "past": [{"id": "1", "league": "39", "hk": "50", "ak": "40", "kickoff": "2026-12-01T15:00:00Z", "hg": 1, "ag": 0}]}
        with patch.object(server, "DB_PATH", os.path.join(d, "t.db")):
            server.init_db() if hasattr(server, "init_db") else None
            with patch.object(server, "public_snapshot", return_value=(data, None)):
                server._remember_teams(data)
            gone = {"teams": {}, "leagues": {}, "matches": [], "past": []}
            with patch.object(server, "public_snapshot", return_value=(gone, None)):
                r = TestClient(server.app).get("/team/50-manchester-city", follow_redirects=False)
                self.assertEqual(r.status_code, 200, r.text[:200])
                self.assertIn("Manchester City", r.text)
                self.assertEqual(TestClient(server.app).get("/team/77-nobody", follow_redirects=False).status_code, 404)
                r = TestClient(server.app).get("/lang/tr/analysis/tactics/50", follow_redirects=False)
                self.assertEqual(r.status_code, 301)
                self.assertTrue(r.headers["location"].endswith("/team/50-manchester-city"), r.headers["location"])


class OldMatchAndLegalTests(unittest.TestCase):
    def test_old_match_goes_to_club_page(self):
        import server, predict
        from unittest import mock
        server._ARCHIVE_CACHE.update(at=0.0, data={})
        with mock.patch.object(predict, "load_archive", return_value={"999": {"hk": "42", "ak": "43"}}), \
             mock.patch.object(server, "public_snapshot", return_value=({"teams": {"42": ["Erbil SC", ""]}}, None)):
            self.assertEqual(server._old_match_target("ja", "999"), "/lang/ja/team/42-erbil-sc")
            server._ARCHIVE_CACHE.update(at=0.0)
            self.assertIsNone(server._old_match_target("en", "1000"))

    def test_policy_links_have_no_version_query(self):
        import seo, legal
        pub = {"version": "1.2"}
        copy = legal.COPY["en"]
        links = seo.policy_client("en", pub, copy)["links"]
        self.assertTrue(all("?v=" not in v[0] for v in links.values()))


class QuizLevelTitles(unittest.TestCase):
    def test_every_language_has_six_level_names(self):
        import quiz
        for lang, pack in quiz.COPY.items():
            self.assertEqual(len(pack["levels"]), len(quiz.LEVELS), lang)
        self.assertEqual(quiz.level(600, "ku")[1], "هاندەری تۆپی پێ")
        self.assertEqual(quiz.level(0, "en")[1], "Football Rookie")
