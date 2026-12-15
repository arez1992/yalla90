import json
import sqlite3
import tempfile
import unittest
import zlib
from datetime import datetime, timezone
from pathlib import Path

import awards

POS = ["G"] + ["D"] * 4 + ["M"] * 4 + ["F"] * 3


def record(fid, day, home, away, hg, ag, league=39, seed=0):
    def side(team, base):
        ps = []
        for i, pos in enumerate(POS):
            pid = team * 100 + i
            ps.append({"player": {"id": pid, "name": f"P{pid}"}, "statistics": [{
                "games": {"minutes": 90, "position": pos, "rating": str(round(6.4 + ((pid + seed) % 9) * 0.25, 1))},
                "goals": {"total": 1 if pos == "F" and i % 2 else 0, "assists": 1 if pos == "M" and i == 6 else 0, "saves": 3 if pos == "G" else 0, "conceded": ag if team == home else hg},
                "passes": {"key": 2, "accuracy": "84"}, "shots": {"on": 1}, "tackles": {"total": 2, "interceptions": 1},
                "duels": {"total": 10, "won": 6}, "dribbles": {"success": 1}, "cards": {"yellow": 0, "red": 0}}]})
        return {"team": {"id": team}, "players": ps}
    return {"fixture": {"id": fid, "date": f"{day}T15:00:00+00:00", "status": {"short": "FT"}},
            "league": {"id": league, "name": "Premier League", "country": "England"},
            "teams": {"home": {"id": home, "name": f"Club {home}", "logo": f"https://media.api-sports.io/football/teams/{home}.png"},
                      "away": {"id": away, "name": f"Club {away}", "logo": f"https://media.api-sports.io/football/teams/{away}.png"}},
            "goals": {"home": hg, "away": ag},
            "lineups": [{"team": {"id": home}, "coach": {"id": 1, "name": f"Coach {home}"}, "formation": "4-3-3"},
                        {"team": {"id": away}, "coach": {"id": 2, "name": f"Coach {away}"}, "formation": "4-4-2"}],
            "statistics": [{"team": {"id": home}, "statistics": [{"type": "Ball Possession", "value": "58%"}, {"type": "Shots on Goal", "value": 6}]},
                           {"team": {"id": away}, "statistics": [{"type": "Ball Possession", "value": "42%"}, {"type": "Shots on Goal", "value": 2}]}],
            "players": [side(home, 0), side(away, 1)]}


class AwardsEngine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cache = Path(self.tmp.name) / "mc.sqlite"
        with sqlite3.connect(self.cache) as db:
            db.execute("CREATE TABLE responses(key TEXT PRIMARY KEY, received INT, data BLOB)")
            n = 0
            for d, day in enumerate(("2026-12-07", "2026-12-09", "2026-12-12", "2026-12-13")):
                for k in range(3):
                    n += 1
                    h, a = 10 + n * 2, 11 + n * 2
                    rec = record(5000 + n, day, h, a, (n % 3), (n + 1) % 2, seed=n)
                    db.execute("INSERT INTO responses VALUES(?,?,?)", (f"fixtures?id={5000 + n}", 0, zlib.compress(json.dumps([rec]).encode())))
            db.execute("INSERT INTO responses VALUES(?,?,?)", ("players?id=1203&season=2026", 0,
                       zlib.compress(json.dumps([{"player": {"id": 1203, "age": 19}}]).encode())))
        self.c = sqlite3.connect(":memory:")

    def tearDown(self):
        self.tmp.cleanup()

    def test_full_week(self):
        added = awards.ingest(self.c, self.cache, {"5001": {"pH": 0.6, "pD": 0.25, "pA": 0.15}})
        self.assertEqual(added, 12)
        self.assertEqual(awards.ingest(self.c, self.cache), 0)                # stored once
        week = awards.week_of(datetime(2026, 12, 9, 12, tzinfo=timezone.utc))
        self.assertEqual(week, "2026-W50")
        self.assertFalse(awards.week_done(week, datetime(2026, 12, 13, 22, tzinfo=timezone.utc)))
        self.assertEqual(awards.publish_due(self.c, datetime(2026, 12, 14, 6, tzinfo=timezone.utc)), ["2026-W50"])
        data = awards.load(self.c)
        g = data["scopes"]["global"]
        self.assertEqual(len(g["xi"]["players"]), 11)
        self.assertEqual(len({p["id"] for p in g["xi"]["players"]}), 11)
        self.assertEqual(sum(1 for p in g["xi"]["players"] if p["pos"] == "G"), 1)
        self.assertTrue(all(0 <= p["score"] <= 10 for p in g["ranking"]))
        self.assertTrue(g["coach"]["name"].startswith("Coach"))
        self.assertEqual(g["young"]["id"], 1203)                          # age from the cached players response
        self.assertIn("39", data["scopes"])                                 # league with >= 3 matches
        html = awards.page("ku", data, ("2026-W51", 0))
        self.assertIn("aw-pitch", html)
        self.assertIn('id="awFull"', html)
        self.assertNotIn("class=\"aw-rank\"", html)                                 # top 10 only for signed-in visitors
        full = awards.full("en", data, awards.weeks(self.c))
        self.assertIn("Coach of the Week", full)
        self.assertIn("class=\"aw-rank\"", full)
        self.assertIn("/awards/2026-W50", full)

    def test_not_enough_matches_is_not_published(self):
        with sqlite3.connect(self.cache) as db:
            db.execute("DELETE FROM responses WHERE key LIKE 'fixtures?id=500%' AND key NOT IN ('fixtures?id=5001','fixtures?id=5002')")
        awards.ingest(self.c, self.cache)
        self.assertEqual(awards.publish_due(self.c, datetime(2026, 12, 20, tzinfo=timezone.utc)), [])
        self.assertIn("aw-empty", awards.page("en", None, ("2026-W51", 2)))

    def test_short_minutes_and_unfinished_ignored(self):
        rec = record(1, "2026-12-09", 1, 2, 1, 0)
        rec["players"][0]["players"][1]["statistics"][0]["games"]["minutes"] = 30
        m = awards.match_from_record(rec)
        self.assertIsNone(awards.score_player_match(m, m["players"][1]))
        rec["fixture"]["status"]["short"] = "1H"
        self.assertIsNone(awards.match_from_record(rec))

    def test_langpack_complete(self):
        en = set(awards.COPY["en"])
        for l in ("ku", "ar", "es", "pt", "fr", "tr", "fa", "id", "hi", "de", "it", "nl", "ja", "ko", "pl", "sv", "vi", "th", "no"):
            self.assertEqual(set(awards.COPY[l]), en, l)


class Showcase(unittest.TestCase):
    def test_awards_slide_from_real_week_and_empty_when_no_data(self):
        import showcase
        c = sqlite3.connect(":memory:")
        self.assertNotIn("A. Silva", showcase.build("en", c, {}, datetime(2026, 12, 16, tzinfo=timezone.utc)))
        awards.migrate(c)
        week = {"week": "2026-W50", "from": "2026-12-07", "to": "2026-12-13", "matches": 12, "leagues": {}, "scopes": {"global": {
            "xi": {"formation": "4-3-3", "score": 7.6, "players": []}, "player": {"name": "A. Silva", "score": 8.4, "logo": None},
            "coach": {"name": "Coach X", "score": 8.6, "logo": None}}}}
        c.execute("INSERT INTO award_weeks VALUES(?,?,?)", ("2026-W50", json.dumps(week), "x"))
        html = showcase.build("ku", c, {}, datetime(2026, 12, 16, tzinfo=timezone.utc))
        self.assertIn("A. Silva", html)
        self.assertIn("/lang/ku/awards", html)
        self.assertNotIn("How it works", html)

    def test_home_template_has_no_how_it_works_or_footer_source(self):
        t = open("template.html", encoding="utf-8").read()
        self.assertNotIn('aria-labelledby="hH"', t)
        self.assertNotIn('<div id="foot">', t)
        self.assertIn('id="showcase"', t)
        self.assertIn("['/awards',", t)
