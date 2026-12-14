import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import news  # noqa: E402
from corporate import core, social  # noqa: E402
from test_news import DATA, RECORD  # noqa: E402


class SocialReports(unittest.TestCase):
    def setUp(self):
        self.db = Path(tempfile.mkdtemp(dir="/dev/shm")) / "site.db"
        c = sqlite3.connect(self.db)
        c.row_factory = sqlite3.Row
        news.ensure(c)
        m = DATA["past"][0]
        self.f = news.facts_for(DATA, m, RECORD)
        import json
        c.execute("INSERT INTO news_reports VALUES(?,?,?,?,?,?,?)",
                  (self.f["fixture"], str(m["league"]), m["kickoff"], json.dumps(self.f), "published", "x", "x"))
        c.commit()
        c.close()
        self.env = mock.patch.dict(os.environ, {"DB_PATH": str(self.db)})
        self.env.start()
        self.ev = {"fixture": self.f["fixture"], "home": self.f["home"]["name"], "away": self.f["away"]["name"],
                   "score": list(self.f["score"]), "home_id": self.f["home"]["id"], "away_id": self.f["away"]["id"],
                   "league_name": "Serie A"}

    def tearDown(self):
        self.env.stop()

    def test_caption_is_the_report_summary_with_club_and_league_tags(self):
        tags = ["#yalla90", "#football"] + social.tags_for(self.ev)
        text = social.caption(self.ev, "en", tags, social.REPORTS)
        self.assertTrue(text.startswith("⚽ " + news.headline(self.f, "en")))
        self.assertNotIn(news.headline(self.f, "ar"), text)          # English-language league: English only
        both = social.caption(self.ev, "ar", [], social.REPORTS)
        self.assertLess(both.index(news.headline(self.f, "en")), both.index(news.headline(self.f, "ar")))
        self.assertIn("yalla90.app/news/", text)
        self.assertIn("#SerieA", text)
        self.assertNotIn("YALLA90's", text)          # no prediction sentence on social media
        self.assertNotIn("%", text)

    def test_any_mismatch_stops_the_post(self):
        wrong = dict(self.ev, score=[self.ev["score"][0] + 1, self.ev["score"][1]])
        with self.assertRaises(core.Issue):
            social.caption(wrong, "en", [], social.REPORTS)
        swapped = dict(self.ev, home_id=self.ev["away_id"], away_id=self.ev["home_id"])
        self.assertIsNone(social.report_summary(swapped, "en"))

    def test_hashtags_come_only_from_the_result(self):
        self.assertEqual(social.tags_for({"home": "FAR Rabat", "away": "UTS Rabat", "league_name": "Botola Pro"}),
                         ["#FARRabat", "#UTSRabat", "#BotolaPro"])


if __name__ == "__main__":
    unittest.main()


class AnalysisCaption(unittest.TestCase):
    def test_english_first_then_league_language_and_link(self):
        ev = {"fixture": "1584498", "home": "Gaziantep FK", "away": "Beşiktaş", "kickoff": "2026-12-14T17:00:00Z", "league_name": "Süper Lig"}
        text = social.caption(ev, "tr", ["#yalla90", "#matchanalysis"], social.ANALYSES)
        self.assertLess(text.index("Match analysis"), text.index("Maç analizi"))
        self.assertIn("yalla90.app/lang/tr/analysis/match/1584498", text)
        self.assertNotIn("%", text)
        self.assertEqual(social.caption(ev, "en", [], social.ANALYSES).count("Match analysis"), 1)
