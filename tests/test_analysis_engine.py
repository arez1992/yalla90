import datetime as dt
import unittest
from unittest.mock import patch

import analysis_engine as E
import auto_analysis

NOW = dt.datetime(2026, 12, 15, 12, tzinfo=dt.timezone.utc)
FULL_DET = {"form": ["WWDLW", "LDWWW"], "pos": [{"rank": 1, "of": 20, "pts": 30}, {"rank": 3, "of": 20, "pts": 27}],
            "avg": [{"gf": 2, "ga": 1, "cs": .4}, {"gf": 1.5, "ga": 1, "cs": .3}], "h2h": [{"hg": 1, "ag": 1}]}


def prem(**kw):
    p = {"pH": .5, "pD": .25, "pA": .25, "tip": {"k": "H", "p": .5}, "xh": 1.6, "xa": 1.0, "det": FULL_DET}
    p.update(kw)
    return p


def data(n=3, league="39"):
    teams = {"Real Madrid": ["Real Madrid"], "Barcelona": ["Barcelona"], "Alpha": ["Alpha Town"], "Beta": ["Beta City"]}
    ms = [{"id": "ucl-1", "league": "2", "kickoff": "2026-12-16T20:00:00Z", "hk": "Real Madrid", "ak": "Barcelona"}]
    ms += [{"id": f"m{i}", "league": league, "kickoff": "2026-12-16T15:00:00Z", "hk": "Alpha", "ak": "Beta"} for i in range(n)]
    return {"generated": "2026-12-15T06:00:00Z", "teams": teams, "matches": ms, "past": []}


class Engine(unittest.TestCase):
    def test_priority_prefers_big_competitions_and_clubs(self):
        d = data()
        big = E.priority(d, d["matches"][0], prem(), {})
        small = E.priority(d, d["matches"][1], prem(det={}), {})
        self.assertGreater(big["score"], small["score"])
        self.assertIn("google", big["missing"])          # no Search Console data -> reported, not guessed
        self.assertEqual(big["parts"]["google"], 0)

    def test_quality_gate(self):
        d = data()
        m = d["matches"][0]
        ok = E.quality(d, m, prem(), NOW)
        self.assertEqual(ok["score"], 100)
        self.assertTrue(ok["publish"])
        bad = E.quality(d, m, prem(pH=.9, pD=.3), NOW)               # probabilities do not add up
        self.assertFalse(bad["publish"])
        self.assertIn("probabilities", bad["fails"])
        thin = E.quality(d, m, prem(det={}), NOW)                     # no evidence at all
        self.assertEqual(thin["score"], 80)
        self.assertFalse(thin["publish"])
        stale = E.quality(d, m, prem(), NOW + dt.timedelta(days=3))   # old model output
        self.assertIn("freshness", stale["fails"])

    def test_adaptive_volume_and_cap(self):
        d = data(n=45)
        premium = {m["id"]: prem() for m in d["matches"]}
        premium["m0"] = prem(pH=None)                                   # rejected with a reason
        day = E.plan(d, premium, {}, NOW, cap=20)["2026-12-16"]
        self.assertEqual(day["type"], "ucl")
        self.assertLessEqual(day["volume"], 20)
        self.assertGreaterEqual(day["volume"], 20)
        self.assertEqual(day["picks"][0]["id"], "ucl-1")
        self.assertTrue(any(r["id"] == "m0" for r in day["rejected"]))
        quiet = E.plan(data(n=2, league="999"), {"m0": prem(), "m1": prem(), "ucl-1": prem()}, {}, NOW, cap=20)
        self.assertEqual(quiet["2026-12-16"]["type"], "ucl")
        d2 = data(n=3, league="999")
        d2["matches"] = d2["matches"][1:]
        self.assertEqual(E.day_type(d2["matches"]), "rest")

    def test_demand_and_google_signals_raise_priority(self):
        d = data()
        sig = {"team_views": {"Alpha": 500, "Real Madrid": 10}, "queries": [("alpha town fc", 900), ("other", 50)],
               "league_analysis": {"39": 100}}
        boosted = E.priority(d, d["matches"][1], prem(), sig)
        plain = E.priority(d, d["matches"][1], prem(), {})
        self.assertGreater(boosted["score"], plain["score"])
        self.assertGreater(boosted["parts"]["google"], 0)

    def test_daily_picks_fall_back_when_engine_has_no_plan(self):
        d = data()
        legacy = auto_analysis._legacy_picks(d)
        with patch.object(auto_analysis, "PLANNER", lambda data: {}):
            self.assertEqual(auto_analysis.daily_picks(d), legacy)
        with patch.object(auto_analysis, "PLANNER", lambda data: {"2026-12-16": ["ucl-1"]}):
            self.assertEqual(auto_analysis.daily_picks(d)["2026-12-16"], ["ucl-1"])
        with patch.object(auto_analysis, "PLANNER", lambda data: 1 / 0):
            self.assertEqual(auto_analysis.daily_picks(d), legacy)

    def test_report_shape(self):
        d = data()
        premium = {m["id"]: prem() for m in d["matches"]}
        E._STATE.update(signals={"accuracy": {"39": {"hits": 6, "n": 10, "pct": 60}}}, at=1, plan=None, plan_key=None)
        r = E.report(d, premium, NOW, 20)
        self.assertEqual(r["ai_cost"], 0)
        self.assertEqual(r["languages"], 20)
        self.assertEqual(r["quality_min"], 90)
        self.assertEqual(r["days"][0]["day"], "2026-12-16")


if __name__ == "__main__":
    unittest.main()
