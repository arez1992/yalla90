import tempfile
import unittest
from pathlib import Path

from PIL import Image

import sharecards


def _week():
    pos = ["G", "D", "D", "D", "D", "M", "M", "M", "F", "F", "F"]
    pl = [{"name": f"Player Number {i}", "pos": p, "score": 7.0 + i / 10, "logo": None} for i, p in enumerate(pos)]
    return {"week": "2026-W50", "model": "v3", "from": "2026-12-07", "to": "2026-12-13", "matches": 40,
            "scopes": {"global": {"xi": {"formation": "4-3-3", "score": 8.1, "players": pl},
                                  "player": {"name": "Player Number 10", "score": 9.0, "logo": None},
                                  "coach": {"name": "Coach", "score": 8.0, "logo": None}}}}


def _power():
    return {"at": "2026-12-15T10:00:00", "clubs": [{"rank": i + 1, "grp": "main", "id": i, "logo": None, "name": f"Club {i}", "country": "Spain",
                                                    "league_name": "La Liga", "idx": 90 - i, "move": (i % 3) - 1} for i in range(14)]
            + [{"rank": 1, "grp": "g2", "id": 99, "logo": None, "name": "Isolated", "country": "X", "league_name": "Y", "idx": 99, "move": None}]}


def _kids():
    return [{"rank": i + 1, "official": True, "team": None, "name": f"Kid {i}", "age": 18, "team_name": "Club", "nat": "Spain",
             "idx": 90 - i, "cls": "c_elite"} for i in range(12)] + [{"rank": None, "official": False, "team": None, "name": "Unranked",
                                                                       "age": 17, "team_name": "", "nat": "", "idx": 99, "cls": "c_gen"}]


class ShareCards(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cache = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_sizes_and_languages(self):
        for lang in ("en", "ku", "ar", "ja"):
            for f, h in sharecards.SIZES.items():
                for path in (sharecards.awards_card(_week(), lang, f, self.cache), sharecards.power_card(_power(), lang, f, self.cache),
                             sharecards.wonderkids_card(_kids(), lang, f, self.cache)):
                    with Image.open(path) as im:
                        self.assertEqual(im.size, (1080, h))

    def test_league_scope(self):
        week = _week()
        week["scopes"]["39"] = dict(week["scopes"]["global"], matches=8)
        week["leagues"] = {"39": {"name": "Premier League"}}
        g = sharecards.awards_card(week, "en", "post", self.cache)
        pl = sharecards.awards_card(week, "en", "post", self.cache, "39")
        self.assertNotEqual(g, pl)
        with Image.open(pl) as im:
            self.assertEqual(im.size, (1080, 1350))

    def test_cache_reused(self):
        a = sharecards.power_card(_power(), "en", "post", self.cache)
        b = sharecards.power_card(_power(), "en", "post", self.cache)
        self.assertEqual(a, b)
        self.assertNotEqual(a, sharecards.power_card(_power(), "en", "story", self.cache))

    def test_no_font_language_falls_back(self):
        self.assertEqual(sharecards.card_lang("ja"), "en")
        self.assertEqual(sharecards.card_lang("ku"), "ku")

    def test_widget(self):
        html = sharecards.widget("ku", "/share/pillar/power.png?lang=ku", "yalla90-power-rankings")
        self.assertIn('class="sc-btn"', html)
        self.assertIn("/share/pillar/power.png?lang=ku", html)
        self.assertIn("navigator.share", html)
        self.assertIn("کارتی هاوبەشکردن", html)
        self.assertEqual(set(sharecards.LABELS), {"en", "ku", "ar", "es", "pt", "fr", "tr", "fa", "id", "hi", "de", "it", "nl", "ja", "ko",
                                                   "pl", "sv", "vi", "th", "no"})


class ShareRoute(unittest.TestCase):
    def test_route_rejects_bad_input(self):
        import os
        os.environ.setdefault("SECRET_KEY", "k" * 40)
        from fastapi.testclient import TestClient
        import server
        cl = TestClient(server.app)
        self.assertEqual(cl.get("/share/pillar/other.png").status_code, 404)
        self.assertEqual(cl.get("/share/pillar/power.png?f=wide").status_code, 404)
        self.assertEqual(cl.get("/share/pillar/awards.png?w=bad").status_code, 404)
        self.assertEqual(cl.get("/share/pillar/awards.png?s=../x").status_code, 404)


if __name__ == "__main__":
    unittest.main()


class Rounds(unittest.TestCase):
    def test_round_of(self):
        import awards
        self.assertEqual(awards.round_of(["Regular Season - 16"] * 9 + [""]), "16")
        self.assertEqual(awards.round_of(["Regular Season - 15", "Regular Season - 16"]), "15–16")
        self.assertEqual(awards.round_of(["League Stage - 6"] * 3), "League Stage - 6")
        self.assertEqual(awards.round_of([]), "")

    def test_round_label(self):
        import awards
        data = {"leagues": {"39": {"name": "Premier League", "round": "16"}, "2": {"name": "UCL", "round": "League Stage - 6"}}}
        self.assertIn("16", awards.round_label("en", data, "39"))
        self.assertTrue(awards.round_label("en", data, "39").startswith("Matchweek"))
        self.assertEqual(awards.round_label("en", data, "2"), "League Stage - 6")
        self.assertEqual(awards.round_label("en", data, "global"), "")
        import json
        from pathlib import Path
        packs = json.loads((Path(awards.__file__).parent / "langpacks" / "awards.json").read_text(encoding="utf-8"))
        self.assertTrue(all("{n}" in v["round"] for v in packs.values()))


class MatchCards(unittest.TestCase):
    def test_goals_match(self):
        import match_data
        fx = {"goals": {"home": 0, "away": 3}, "events": [{"type": "Goal", "detail": "Normal Goal"}] * 2}
        self.assertFalse(match_data._goals_match(fx))
        fx["events"] = fx["events"] + [{"type": "Goal", "detail": "Penalty"}, {"type": "Goal", "detail": "Missed Penalty"}]
        self.assertTrue(match_data._goals_match(fx))

    def test_every_scorer_fits(self):
        import analysis_card
        from unittest.mock import patch
        data = {"teams": {"1": ["A", "A", "#000", "#fff", None], "2": ["B", "B", "#000", "#fff", None]}, "leagues": {}}
        m = {"id": "9", "hk": "1", "ak": "2", "hg": 0, "ag": 7, "league": 1, "kickoff": "2026-12-15T20:00:00Z"}
        ev = [{"code": "goal", "side": "away", "player": f"Player {i}", "min": 10 + i} for i in range(7)]
        f = {"score": [0, 7], "stats": {k: {"home": 1, "away": 2} for k in ("xg", "shots", "sot", "poss")}, "events": ev}
        drawn = []
        from PIL import ImageDraw
        orig = ImageDraw.ImageDraw.text
        def spy(self, xy, text, *a, **k):
            drawn.append((text, xy))
            return orig(self, xy, text, *a, **k)
        with tempfile.TemporaryDirectory() as d, patch.object(ImageDraw.ImageDraw, "text", spy):
            analysis_card.render(data, m, "en", d, facts=f)
        scorer_lines = [xy for t, xy in drawn if str(t).startswith("Player ")]
        self.assertEqual(len(scorer_lines), 7)
        self.assertTrue(all(xy[1] < 1190 for xy in scorer_lines))
