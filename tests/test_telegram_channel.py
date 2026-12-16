import os
import sqlite3
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import telegram_channel as tc


def _data(now):
    ko = lambda h: (now + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"teams": {"1": ["Barcelona", "BAR", "#000", "#fff", None], "2": ["Real Madrid", "RMA", "#000", "#fff", None]},
            "leagues": {"140": {"name": "La Liga"}},
            "matches": [{"id": "900", "league": "140", "kickoff": ko(2), "hk": "1", "ak": "2", "free": True,
                         "pH": 0.5, "pD": 0.25, "pA": 0.25, "tip": {"k": "H", "p": 0.5}}]}


class Channel(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)   # Monday 15:00 Baghdad
        self.env = patch.dict(os.environ, {"TELEGRAM_CHANNEL_POSTS": "1", "TELEGRAM_CHANNEL_BOT_TOKEN": "x",
                                           "TELEGRAM_CHANNEL_ID": "@yalla90"})
        self.env.start()
        self.picks = patch("auto_analysis.daily_picks", return_value={self.now.strftime("%Y-%m-%d"): ["900"]})
        self.picks.start()

    def tearDown(self):
        self.env.stop()
        self.picks.stop()

    def test_tip_rules(self):
        self.assertTrue(tc.tip_hit("H", 2, 1))
        self.assertFalse(tc.tip_hit("X2", 2, 1))
        self.assertTrue(tc.tip_hit("O25", 2, 1))
        self.assertTrue(tc.tip_hit("U25", 1, 1))
        self.assertEqual(tc.tip_text("1X", "A", "B"), "A or draw")
        self.assertEqual(tc.tip_text("O25", "A", "B"), "Over 2.5 goals")

    def test_posts_drive_to_site_and_send_once(self):
        finished = [{"id": "900", "league": "140", "kickoff": (self.now - timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "hk": "1", "ak": "2", "hg": 2, "ag": 0, "tip": {"k": "H", "p": 0.5}}]
        c = sqlite3.connect(":memory:")
        with patch.object(tc, "_finished", return_value=finished), patch.object(tc, "send", return_value={"message_id": 1}) as send:
            n = tc.tick(c, _data(self.now), self.now, "https://yalla90.app")
            kinds = [call.args[0]["kind"] for call in send.call_args_list]
            self.assertIn("digest", kinds)
            self.assertIn("free", kinds)
            self.assertIn("result", kinds)
            self.assertIn("awards", kinds)                   # Monday afternoon
            for call in send.call_args_list:
                self.assertIn("utm_source=telegram", call.args[0]["button"][1])
            free = next(call.args[0] for call in send.call_args_list if call.args[0]["kind"] == "free")
            self.assertIn("50%", free["text"])
            self.assertIn('🔗 <a href="https://yalla90.app/analysis/match/900?utm_source=telegram', free["text"])
            self.assertIn(">yalla90.app/analysis/match/900</a>", free["text"])
            self.assertIn("Barcelona to win", free["text"])
            res = next(call.args[0] for call in send.call_args_list if call.args[0]["kind"] == "result")
            self.assertIn("2–0", res["text"])
            self.assertIn("/share/ft/900.png", res["photo"])
            self.assertIn("✅", res["text"])
            self.assertEqual(tc.tick(c, _data(self.now), self.now, "https://yalla90.app"), 0)
            self.assertEqual(n, send.call_count)

    def test_off_without_switch(self):
        with patch.dict(os.environ, {"TELEGRAM_CHANNEL_POSTS": "0"}):
            self.assertEqual(tc.tick(sqlite3.connect(":memory:"), _data(self.now), self.now, "https://yalla90.app"), 0)

    def test_results_digest(self):
        late = datetime(2026, 12, 14, 20, 40, tzinfo=timezone.utc)   # 23:40 Baghdad
        rows = [{"id": str(i), "league": "140", "kickoff": "2026-12-14T15:00:00Z", "hk": "1", "ak": "2", "hg": h, "ag": a,
                 "tip": {"k": "H"}} for i, (h, a) in enumerate([(2, 0), (0, 1), (3, 1)])]
        with patch.object(tc, "_finished", return_value=rows):
            post = tc.results_digest(_data(late), late, "https://yalla90.app")
        self.assertIn("2/3 correct (67%)", post["text"])


class FullTime(unittest.TestCase):
    def test_waits_for_report_then_lists_scorers(self):
        now = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
        m = {"id": "900", "league": "140", "kickoff": "2026-12-14T10:00:00Z", "hk": "1", "ak": "2", "hg": 2, "ag": 0, "tip": {"k": "H"}}
        with patch.object(tc, "_finished", return_value=[m]), patch("auto_analysis.picked_ids", return_value={"900"}):
            self.assertEqual(tc.final_results(_data(now), now, "https://x", report=lambda f: None), [])
            facts = {"events": [{"code": "goal", "player": "Yamal", "min": 12, "side": "home"},
                                {"code": "pen", "player": "Lewandowski", "min": 70, "side": "home"}]}
            post = tc.final_results(_data(now), now, "https://x", report=lambda f: facts)[0]
            self.assertIn("Yamal 12'", post["text"])
            self.assertIn("Lewandowski 70' pen", post["text"])
            late = now + timedelta(hours=2)
            self.assertEqual(len(tc.final_results(_data(late), late, "https://x", report=lambda f: None)), 1)


class ResultCard(unittest.TestCase):
    def test_draws_card(self):
        import tempfile, sharecards
        from PIL import Image
        data = {"teams": {"1": ["A", "A", "#000", "#fff", None], "2": ["B", "B", "#000", "#fff", None]}, "leagues": {}}
        m = {"id": "5", "league": "1", "kickoff": "2026-12-14T10:00:00Z", "hk": "1", "ak": "2", "hg": 1, "ag": 0}
        with tempfile.TemporaryDirectory() as d, patch("sharecards.crest", return_value=None):
            p = sharecards.result_card(data, m, {"score": [1, 0], "events": [{"code": "goal", "side": "home", "player": "X", "min": 9}]},
                                       "A to win", True, d)
            self.assertEqual(Image.open(p).size, (1080, 1350))


class MorePosts(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 13, 18, 0, tzinfo=timezone.utc)   # Sunday 21:00 Baghdad
        self.big = patch.object(tc, "_big", return_value=True)
        self.big.start()

    def tearDown(self):
        self.big.stop()

    def test_premium_teaser_has_no_pick(self):
        data = _data(self.now)
        with patch("auto_analysis.free_ids", return_value=set()), patch("auto_analysis.picked_ids", return_value={"900"}):
            post = tc.premium_teasers(data, self.now, "https://x")[0]
        self.assertNotIn("50%", post["text"])
        self.assertNotIn("to win", post["text"])
        self.assertIn("/share/900.png", post["photo"])

    def test_lineups_and_kickoff(self):
        data = _data(self.now)
        data["matches"][0]["kickoff"] = (self.now + timedelta(minutes=50)).strftime("%Y-%m-%dT%H:%M:%SZ")
        rec = {"fixture": {"venue": {"name": "Camp Nou", "city": "Barcelona"}, "referee": "A. Ref"},
               "lineups": [{"team": {"id": 1, "name": "Barcelona"}, "formation": "4-3-3", "coach": {"name": "Flick"},
                            "startXI": [{"player": {"name": f"B{i}"}} for i in range(11)]},
                           {"team": {"id": 2, "name": "Real Madrid"}, "formation": "4-4-2", "coach": {"name": "X"},
                            "startXI": [{"player": {"name": f"R{i}"}} for i in range(11)]}]}
        with patch("auto_analysis.picked_ids", return_value=set()):
            post = tc.lineups(data, self.now, "https://x", record=lambda f: rec)[0]
            self.assertIn("Barcelona</b> (4-3-3)", post["text"])
            self.assertIn("B10", post["text"])
            self.assertIn("/match/900", post["button"][1])
            later = self.now + timedelta(minutes=55)
            ko = tc.kickoffs(data, later, "https://x", record=lambda f: rec)[0]
            self.assertIn("Camp Nou", ko["text"])

    def test_fans_and_record(self):
        top = lambda: [{"name": "a", "points": 30}, {"name": None, "points": 25}, {"name": "b", "points": 20}, {"name": "c", "points": 9}]
        post = tc.weekly_fans(self.now, "https://x", top)
        self.assertIn("🥇 <b>a</b> — 30 pts", post["text"])
        self.assertIn("🥉 <b>c</b>", post["text"])
        late = datetime(2026, 12, 13, 19, 40, tzinfo=timezone.utc)
        rows = [{"kickoff": "2026-12-12T15:00:00Z", "hg": 1, "ag": 0, "tip": {"k": "H"}}] * 6
        with patch.object(tc, "_finished", return_value=rows):
            self.assertIn("6/6", tc.weekly_record({}, late, "https://x")["text"])

    def test_skip_report_when_full_time_sent(self):
        c = sqlite3.connect(":memory:")
        c.execute(tc.SCHEMA)
        c.execute("INSERT INTO tg_posts VALUES('ft:7','x','result',1)")
        post = {"key": "news:7", "skip_if": "ft:7", "kind": "news", "text": "t"}
        with patch.dict(os.environ, {"TELEGRAM_CHANNEL_POSTS": "1", "TELEGRAM_CHANNEL_BOT_TOKEN": "x", "TELEGRAM_CHANNEL_ID": "@y"}), \
                patch.object(tc, "due", return_value=[post]), patch.object(tc, "send") as send:
            self.assertEqual(tc.tick(c, {"matches": []}, self.now, "https://x"), 0)
            send.assert_not_called()


class EveryPostIsACard(unittest.TestCase):
    def test_all_kinds_have_an_image_and_community_call(self):
        now = datetime(2026, 12, 14, 20, 40, tzinfo=timezone.utc)      # Monday 23:40 Baghdad
        data = _data(now)
        data["matches"][0]["kickoff"] = (now + timedelta(minutes=50)).strftime("%Y-%m-%dT%H:%M:%SZ")
        rec = {"lineups": [{"team": {"id": i, "name": n}, "startXI": [{"player": {"name": f"P{j}"}} for j in range(11)]}
                           for i, n in ((1, "Barcelona"), (2, "Real Madrid"))]}
        fin = [{"id": "901", "league": "140", "kickoff": "2026-12-14T17:00:00Z", "hk": "1", "ak": "2", "hg": 1, "ag": 0, "tip": {"k": "H"}}]
        with patch.object(tc, "_big", return_value=True), patch.object(tc, "_finished", return_value=fin), \
                patch("auto_analysis.daily_picks", return_value={"2026-12-14": ["900"]}), \
                patch("auto_analysis.picked_ids", return_value={"900", "901"}):
            posts = tc.due(data, now, "https://x", report=lambda f: {"events": []}, record=lambda f: rec, reports=lambda: [],
                           top=lambda: [])
        kinds = {p["kind"] for p in posts}
        self.assertTrue({"digest", "lineups", "result", "results", "awards"} <= kinds, kinds)
        for p in posts:
            self.assertTrue(p.get("photo") or p.get("card"), p["kind"])
            self.assertTrue("Fan Predictions" in p["text"] or "Live Discussion" in p["text"], p["kind"])
            self.assertIn("win free YALLA90 Premium", p["text"], p["kind"])
