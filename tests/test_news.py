import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import news
from corporate import core

NOW = datetime(2026, 12, 14, 0, 30, tzinfo=timezone.utc)
DATA = {"teams": {"492": ["Napoli", "NAP", "#", "#", "https://media.api-sports.io/football/teams/492.png"],
                  "489": ["AC Milan", "MIL", "#", "#", "https://media.api-sports.io/football/teams/489.png"]},
        "leagues": {"135": {"name": "Serie A", "country": "Italy"}},
        "past": [{"id": "1550234", "league": "135", "kickoff": "2026-12-13T19:45:00Z", "hk": "492", "ak": "489",
                  "hg": 1, "ag": 1, "tip": {"k": "1X", "p": 0.7}}]}
RECORD = {"fixture": {"id": 1550234, "referee": "D. Orsato", "venue": {"name": "Stadio Diego Armando Maradona", "city": "Napoli"},
                      "status": {"short": "FT"}},
          "league": {"name": "Serie A", "round": "Regular Season - 15"},
          "teams": {"home": {"id": 492}, "away": {"id": 489}}, "goals": {"home": 1, "away": 1},
          "score": {"halftime": {"home": 0, "away": 0}, "penalty": {"home": None, "away": None}},
          "events": [{"time": {"elapsed": 46}, "team": {"id": 489}, "player": {"name": "C. Pulisic"}, "assist": {}, "type": "Goal", "detail": "Normal Goal"},
                     {"time": {"elapsed": 52}, "team": {"id": 492}, "player": {"name": "S. McTominay"}, "assist": {"name": "K. De Bruyne"}, "type": "Goal", "detail": "Normal Goal"},
                     {"time": {"elapsed": 70}, "team": {"id": 489}, "player": {"name": "F. Tomori"}, "assist": {}, "type": "Card", "detail": "Yellow Card"}],
          "statistics": [{"team": {"id": 492}, "statistics": [{"type": "Ball Possession", "value": "58%"}, {"type": "Total Shots", "value": 14}, {"type": "Shots on Goal", "value": 5}]},
                         {"team": {"id": 489}, "statistics": [{"type": "Ball Possession", "value": "42%"}, {"type": "Total Shots", "value": 9}, {"type": "Shots on Goal", "value": 3}]}],
          "players": [{"team": {"id": 492}, "players": [{"player": {"name": "S. McTominay"}, "statistics": [{"games": {"rating": "8.2"}}]}]}],
          "lineups": [{"team": {"id": 492}, "formation": "3-4-2-1", "startXI": [{"player": {"name": "Milinković-Savić"}}]},
                      {"team": {"id": 489}, "formation": "4-3-3", "startXI": [{"player": {"name": "Maignan"}}]}]}


class NewsTests(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        self.store = core.Store(Path(tempfile.mkdtemp(dir="/dev/shm")) / "corporate-v1.sqlite")

    def test_report_written_checked_and_rendered_in_every_language(self):
        n = news.generate(self.c, DATA, NOW, record_for=lambda mid: RECORD, corporate=self.store)
        self.assertEqual(n, 1)
        f = news.report(self.c, "1550234")
        self.assertTrue(f["tip_hit"])                                  # 1X with a 1–1 draw
        self.assertEqual(news.headline(f, "en"), "Napoli and AC Milan draw 1–1")
        story = " ".join(news.story(f, "en"))
        self.assertIn("C. Pulisic 46'", story)
        self.assertIn("58%", story)
        for lang in news.LANGS:
            html = news.article(f, lang, [])
            self.assertIn("nw-hero", html)
            self.assertTrue(news.story(f, lang))
        self.assertEqual(news.path("en", f), "/news/1550234-napoli-ac-milan")
        with self.store.open() as db:
            states = dict(db.execute("SELECT role,state FROM tasks WHERE title LIKE 'News · %'"))
        self.assertEqual(states, {"EDITOR": "completed", "QA": "completed"})
        self.assertEqual(news.generate(self.c, DATA, NOW, record_for=lambda mid: RECORD), 0)   # not written twice

    def test_qa_holds_a_report_whose_goals_do_not_add_up(self):
        bad = json.loads(json.dumps(RECORD))
        bad["goals"] = {"home": 2, "away": 1}
        news.generate(self.c, DATA, NOW, record_for=lambda mid: bad, corporate=self.store)
        self.assertIsNone(news.report(self.c, "1550234"))
        with self.store.open() as db:
            self.assertEqual(db.execute("SELECT state FROM tasks WHERE title='News · facts checked'").fetchone()[0], "failed")


if __name__ == "__main__":
    unittest.main()
