import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import intel  # noqa: E402
import intel_text  # noqa: E402

DATA = {"teams": {"1": ["Napoli", "NAP"], "2": ["AC Milan", "MIL"]}, "leagues": {}, "matches": []}
M = {"id": "900", "hk": "1", "ak": "2", "league": "135", "kickoff": "2026-12-20T19:45:00Z"}
ROWS = [{"id": str(i), "date": f"2026-11-{i + 1:02d}T18:00:00Z", "hk": "1" if i % 2 else "2", "ak": "2" if i % 2 else "1",
         "hn": "Napoli" if i % 2 else "AC Milan", "an": "AC Milan" if i % 2 else "Napoli", "hg": 2, "ag": 0} for i in range(12)]
P = {"pH": .52, "pD": .26, "pA": .22, "xh": 1.7, "xa": 1.1, "score": "2-1", "o25": .55, "btts": .5, "tip": {"k": "H", "p": .52},
     "det": {"form": ["WWDWL", "LDWWL"], "pos": [{"rank": 2, "of": 20, "pts": 31}, {"rank": 5, "of": 20, "pts": 26}],
             "avg": [{"gf": 1.9, "ga": .8, "cs": .4}, {"gf": 1.4, "ga": 1.3, "cs": .2}], "h2h": [], "inj": [[], []]}}


class Intel(unittest.TestCase):
    def setUp(self):
        self.p1 = mock.patch.object(intel, "season_results", lambda m: ROWS)
        self.p1.start()
        import analysis_v2
        self.p2 = mock.patch.object(analysis_v2, "build", lambda m, names: None)
        self.p2.start()

    def tearDown(self):
        self.p1.stop()
        self.p2.stop()

    def test_every_language_has_every_label(self):
        for lang, labels in intel_text.L.items():
            self.assertEqual(set(labels), set(intel_text.KEYS), lang)

    def test_profile_counts_home_and_away(self):
        pr = intel.profile(ROWS, "1", M["kickoff"])
        self.assertEqual(pr["n"], 10)
        self.assertEqual(pr["home"]["w"] + pr["home"]["l"] + pr["home"]["d"], pr["home"]["n"])
        self.assertEqual(pr["home"]["w"], 5)          # always 2-0 for the home side; records cover the same 10 matches as the form
        self.assertEqual(pr["home"]["n"] + pr["away"]["n"], 10)

    def test_locked_page_shows_facts_but_never_model_output(self):
        html = intel.pre_page("en", DATA, M, {"det": P["det"]}, False, "/#premium", "Unlock")
        self.assertIn("Last 10 matches", html)
        self.assertIn("Team comparison", html)
        self.assertIn("aa-premium", html)
        self.assertNotIn("52%", html)
        self.assertNotIn("Model outlook", html.split("aa-premium")[0])

    def test_free_page_has_model_with_uncertainty(self):
        html = intel.pre_page("ku", DATA, M, P, True, "/#premium", "Unlock")
        self.assertIn("in-unc med", html)
        self.assertIn("52%", html)

    def test_post_match_explains_the_win(self):
        rec = {"teams": {"home": {"id": 1}, "away": {"id": 2}}, "goals": {"home": 2, "away": 1}, "fixture": {"status": {"short": "FT"}},
               "events": [{"type": "Goal", "detail": "Normal Goal", "team": {"id": 2}, "player": {"name": "Pulisic"}, "time": {"elapsed": 23}},
                          {"type": "Goal", "detail": "Normal Goal", "team": {"id": 1}, "player": {"name": "McTominay"}, "time": {"elapsed": 51}},
                          {"type": "Goal", "detail": "Penalty", "team": {"id": 1}, "player": {"name": "Lukaku"}, "time": {"elapsed": 77}}],
               "statistics": [{"team": {"id": 1}, "statistics": [{"type": "expected_goals", "value": "2.14"}, {"type": "Shots on Goal", "value": 7}]},
                              {"team": {"id": 2}, "statistics": [{"type": "expected_goals", "value": "1.36"}, {"type": "Shots on Goal", "value": 4}]}]}
        with mock.patch.object(intel, "record", lambda mid: rec):
            html = intel.post_page("en", DATA, dict(M, hg=2, ag=1))
        self.assertIn("Why Napoli won", html)
        self.assertIn("xG 2.14 against 1.36", html)
        self.assertIn("Lukaku scored in minute 77", html)

    def test_desk_records_daily_work_once(self):
        from cryptography.fernet import Fernet
        from corporate import core
        with mock.patch.dict(os.environ, {"CORPORATE_ENCRYPTION_KEY": Fernet.generate_key().decode()}):
            store = core.Store(Path(tempfile.mkdtemp(dir="/dev/shm")) / "corporate-v1.sqlite")
            now = datetime(2026, 12, 14, 9, tzinfo=timezone.utc)
            self.assertIsNotNone(intel.desk(store, DATA, {}, now))
            self.assertIsNone(intel.desk(store, DATA, {}, now))
            with store.open() as db:
                roles = {r[0] for r in db.execute("SELECT role FROM tasks WHERE title LIKE 'Intelligence%'")}
        self.assertEqual(roles, {"CDO", "QA", "EDITOR"})


if __name__ == "__main__":
    unittest.main()
