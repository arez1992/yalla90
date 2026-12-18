import datetime as dt
import unittest
from unittest import mock

import telegram_channel as tc

UTC = dt.timezone.utc


def data():
    teams = {str(i): [f"Team{i}", f"T{i}", "#111111", "#ffffff", None] for i in range(1, 9)}
    return {"teams": teams, "leagues": {"39": {"name": "Premier League"}, "88": {"name": "Eredivisie"}},
            "matches": [{"id": "a", "league": "39", "kickoff": "2026-12-19T15:00:00Z", "hk": "1", "ak": "2"},
                        {"id": "b", "league": "39", "kickoff": "2026-12-19T17:30:00Z", "hk": "3", "ak": "4"},
                        {"id": "c", "league": "88", "kickoff": "2026-12-19T15:00:00Z", "hk": "5", "ak": "6"}],
            "past": []}


class BigDayTests(unittest.TestCase):
    def test_big_day_only_for_big_five_and_ucl(self):
        bd = tc.big_day(data(), dt.datetime(2026, 12, 19, 9, tzinfo=UTC))
        self.assertEqual(list(bd), ["39"])
        self.assertEqual(tc.big_day(data(), dt.datetime(2026, 12, 21, 9, tzinfo=UTC)), {})

    def test_matchday_preview_from_10_baghdad_with_every_fixture(self):
        with mock.patch("auto_analysis.free_ids", return_value={"a"}):
            self.assertEqual(tc.matchday_previews(data(), dt.datetime(2026, 12, 19, 6, tzinfo=UTC), "https://y"), [])
            posts = tc.matchday_previews(data(), dt.datetime(2026, 12, 19, 8, tzinfo=UTC), "https://y")
        self.assertEqual([p["key"] for p in posts], ["md:39:2026-12-19"])
        self.assertIn("PREMIER LEAGUE MATCHDAY", posts[0]["text"])
        self.assertIn("Team3", posts[0]["text"])

    def test_every_big_league_match_gets_live_coverage(self):
        d = data()
        with mock.patch.object(tc, "_big", return_value=False):
            self.assertTrue(tc._cover(d, d["matches"][1]))
            self.assertFalse(tc._cover(d, d["matches"][2]))

    def test_league_results_only_when_all_finished(self):
        d = data()
        fin = [dict(d["matches"][0], hg=2, ag=0, tip={"k": "H"})]
        with mock.patch.object(tc, "_finished", return_value=fin):
            self.assertEqual(tc.matchday_results(d, dt.datetime(2026, 12, 19, 20, tzinfo=UTC), "https://y"), [])
        fin.append(dict(d["matches"][1], hg=1, ag=1, tip={"k": "A"}))
        with mock.patch.object(tc, "_finished", return_value=fin):
            posts = tc.matchday_results(d, dt.datetime(2026, 12, 19, 20, tzinfo=UTC), "https://y")
        self.assertEqual(len(posts), 1)
        self.assertIn("1/2 correct", posts[0]["text"])


if __name__ == "__main__":
    unittest.main()


class RoundWrapAndCompareTests(unittest.TestCase):
    def test_round_wrap_for_big_competitions_only(self):
        now = dt.datetime(2026, 12, 20, 12, tzinfo=UTC)
        facts = {"table": [{"id": "1", "name": "Arsenal", "rank": 1, "pts": 40, "move": 0},
                           {"id": "2", "name": "Chelsea", "rank": 2, "pts": 38, "move": 1}],
                 "stats": {"goals": 28, "gpm": 2.8, "hw": 5, "d": 2, "aw": 3}}
        rows = [{"key": "39-2026-regular-season-17", "league": "39", "round": "Regular Season - 17", "published": "2026-12-20T08:00:00Z", "facts": facts},
                {"key": "88-2026-regular-season-15", "league": "88", "round": "Regular Season - 15", "published": "2026-12-20T08:00:00Z", "facts": facts}]
        with mock.patch.object(tc, "_season_players", return_value=[]):
            posts = tc.round_wraps(now, "https://y", lambda: rows)
        self.assertEqual([p["key"] for p in posts], ["wrap:39-2026-regular-season-17"])
        self.assertIn("PREMIER LEAGUE", posts[0]["text"])
        self.assertIn("Top scorers", "Top scorers")      # scorers line only when statistics exist
        self.assertNotIn("Top scorers:", posts[0]["text"])
        self.assertIn("/news/round/39-2026-regular-season-17", posts[0]["text"])

    def test_comparison_same_position_and_regulars(self):
        now = dt.datetime(2026, 12, 20, 16, tzinfo=UTC)
        def pl(i, pos, g, a, mins):
            return ({"id": i, "name": f"P{i}"}, {"pos": pos, "g": g, "a": a, "min": mins, "rating": 7.0, "team": 1})
        lid = tc.ROTATION[now.astimezone(tc.BAGHDAD).toordinal() % len(tc.ROTATION)]
        pos = ("F", "M", "D")[(now.astimezone(tc.BAGHDAD).toordinal() // len(tc.ROTATION)) % 3]
        other = "G"
        pool = [pl(1, pos, 10, 5, 1500), pl(2, pos, 9, 9, 300), pl(3, pos, 8, 3, 1400), pl(4, other, 0, 0, 1500)]
        with mock.patch.object(tc, "_season_players", return_value=pool), mock.patch("compare.pair_path", return_value="/compare/x"):
            p = tc.comparison_post({"leagues": {lid: {"name": "L"}}}, now, "https://y")
        self.assertIn("P1 vs P3", p["text"])          # P2 plays too little, P4 another position


class WeeklyExtrasTests(unittest.TestCase):
    def test_premium_proof_only_settled_premium_hits(self):
        now = dt.datetime(2026, 12, 19, 18, tzinfo=UTC)          # Saturday 21:00 Baghdad
        base = {"league": "39", "kickoff": "2026-12-18T19:00:00Z", "hk": "1", "ak": "2", "pH": .6, "pD": .25, "pA": .15,
                "xh": 1.8, "xa": .7, "hg": 2, "ag": 0}
        arch = {"free": dict(base, free=True, tip={"k": "H", "p": .6}), "miss": dict(base, tip={"k": "A", "p": .7}),
                "hit": dict(base, tip={"k": "1X", "p": .85})}
        d = {"teams": {"1": ["A", "A"], "2": ["B", "B"]}, "leagues": {"39": {"name": "Premier League"}}, "matches": [], "past": []}
        with mock.patch("predict.load_archive", return_value=arch), mock.patch("auto_analysis.free_ids", return_value=set()):
            p = tc.premium_proof(d, now, "https://y")
            self.assertEqual(p["key"], "proof:2026-12-19")
            self.assertIn("85%", p["text"])
            self.assertIsNone(tc.premium_proof(d, dt.datetime(2026, 12, 18, 18, tzinfo=UTC), "https://y"))   # Friday

    def test_wonderkids_top_and_team_faceoff(self):
        tue = dt.datetime(2026, 12, 22, 19, tzinfo=UTC)
        kids = [{"id": i, "name": f"K{i}", "age": 19, "team": 1, "team_name": "T", "idx": 90 - i, "official": True} for i in range(6)]
        p = tc.wonderkids_top(tue, "https://y", lambda: kids)
        self.assertIn("K0", p["text"])
        self.assertIsNone(tc.wonderkids_top(tue, "https://y", lambda: kids[:3]))
        wed = dt.datetime(2026, 12, 23, 17, tzinfo=UTC)
        local = wed.astimezone(tc.BAGHDAD)
        lid = tc.ROTATION[(local.toordinal() // 7 + local.weekday()) % len(tc.ROTATION)]
        table = [{"id": "1", "name": "A", "rank": 1, "pts": 40, "gd": 20, "p": 17}, {"id": "2", "name": "B", "rank": 2, "pts": 39, "gd": 15, "p": 17}]
        p = tc.team_faceoff(wed, "https://y", lambda: [{"league": lid, "facts": {"table": table}}])
        self.assertIn("Gap: <b>1 point</b>", p["text"])


class PreviewAndReportTests(unittest.TestCase):
    def test_free_preview_on_friday_from_premium_data(self):
        fri = dt.datetime(2026, 12, 18, 15, 30, tzinfo=UTC)          # 18:30 Baghdad
        d = {"teams": {"1": ["A", "A"], "2": ["B", "B"]}, "leagues": {"39": {"name": "Premier League"}}, "past": [],
             "matches": [{"id": "9", "league": "39", "kickoff": "2026-12-19T15:00:00Z", "hk": "1", "ak": "2"}]}
        full = {"9": {"pH": .5, "pD": .3, "pA": .2, "xh": 1.6, "xa": 1.0, "o25": .55, "btts": .5, "top": [["1-0", .12]], "tip": {"k": "1X", "p": .8}}}
        with mock.patch("auto_analysis.free_ids", return_value=set()):
            p = tc.premium_preview(d, fri, "https://y", full)
            self.assertEqual(p["key"], "preview:2026-W51")
            self.assertIn("50%", p["text"])
            self.assertIsNone(tc.premium_preview(d, fri - dt.timedelta(days=1), "https://y", full))
            self.assertIsNone(tc.premium_preview(d, fri, "https://y", {}))

    def test_weekly_report_attributes_posts(self):
        import sqlite3, tg_stats, metrics
        c = sqlite3.connect(":memory:")
        tg_stats.ensure(c); metrics.ensure(c)
        c.execute(tc.SCHEMA)
        now = dt.datetime(2026, 12, 18, 12, tzinfo=UTC)
        c.execute("INSERT INTO tg_posts VALUES('a','2026-12-17T10:00:00Z','compare',1)")
        metrics.bump(c, "tg_click", "compare", day="2026-12-17", n=6)
        metrics.bump(c, "tg_premium", "compare", day="2026-12-17")
        r = tg_stats.summary(c, now)["report"]
        self.assertEqual(r["rows"][0], {"kind": "compare", "posts": 1, "visits": 6, "signups": 0, "premium": 1, "per_post": 6.0})
        self.assertEqual(r["best"], "compare")
        self.assertTrue(any(g["kind"] == "quiz" for g in r["gaps"]))
