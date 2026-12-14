import json, sqlite3, unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import seo_assist


class SeoAssist(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        seo_assist.ensure(self.c)

    def test_qa_blocks_invented_numbers_wrong_language_and_promises(self):
        old = "Arsenal – fixtures, results, form and players | YALLA90"
        good = {"title": "Arsenal fixtures, results and form | YALLA90", "description": "Arsenal's next match, latest results, league position and key players, updated after every game on YALLA90."}
        self.assertEqual(seo_assist.qa(good, old, "", "en"), [])
        bad = dict(good, title="Arsenal 3-1 win guaranteed | YALLA90")
        problems = seo_assist.qa(bad, old, "", "en")
        self.assertTrue(any("new numbers" in p for p in problems))
        self.assertIn("forbidden promise", problems)
        self.assertIn("wrong language", seo_assist.qa(good, old, "", "ar"))

    def test_apply_rewrites_head_only(self):
        html = '<title>Old</title><meta name="description" content="old"><meta property="og:title" content="Old"><p>Old</p>'
        out = seo_assist.apply(html, 'New "T" | YALLA90', "Desc")
        self.assertIn("<title>New &quot;T&quot; | YALLA90</title>", out)
        self.assertIn('content="Desc"', out)
        self.assertIn("<p>Old</p>", out)

    def test_full_cycle_propose_approve_measure_revert(self):
        now = datetime(2026, 12, 14, tzinfo=timezone.utc)
        gsc = {"pages": [{"keys": ["https://yalla90.app/team/42-arsenal"], "impressions": 900, "clicks": 4, "ctr": 0.4, "position": 5}],
               "pages_7d": [{"keys": ["https://yalla90.app/team/42-arsenal"], "impressions": 300, "clicks": 1, "ctr": 0.3, "position": 5}]}
        with patch("growth.latest", lambda c, k: gsc), \
             patch.object(seo_assist, "current_head", lambda b, p: ("Arsenal – fixtures, results, form and players | YALLA90", "Old description")):
            answer = json.dumps({"title": "Arsenal fixtures, results and form | YALLA90",
                                 "description": "Arsenal's next match, latest results, league position and key players, updated after every game.", "why": "x"})
            made = seo_assist.run(self.c, None, "http://x", lambda p: answer, now)
            self.assertEqual(made, [("/team/42-arsenal", "proposed")])
            seo_assist.decide(self.c, "/team/42-arsenal", True, now)
            gsc["pages_7d"][0].update(ctr=0.1)
            seo_assist.evaluate(self.c, None, now + timedelta(days=29))
        row = self.c.execute("SELECT status,outcome FROM seo_overrides").fetchone()
        self.assertEqual(row, ("reverted", "worse"))
        self.assertIn("worse", seo_assist.lessons(self.c))


if __name__ == "__main__":
    unittest.main()
