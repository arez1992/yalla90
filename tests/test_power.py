import random
import sqlite3
import unittest
from datetime import datetime, timedelta, timezone

import power

NOW = datetime(2026, 12, 16, tzinfo=timezone.utc)
SITE = {"leagues": {"39": {"name": "Premier League", "country": "England", "kind": "league"},
                    "140": {"name": "La Liga", "country": "Spain", "kind": "league"},
                    "2": {"name": "UEFA Champions League", "country": "World", "kind": "cup"},
                    "253": {"name": "Major League Soccer", "country": "USA", "kind": "league"}}}


def season(seed=1):
    rnd = random.Random(seed)
    ms, mid = [], 0
    teams = {"39": [str(100 + i) for i in range(8)], "140": [str(200 + i) for i in range(8)], "253": [str(300 + i) for i in range(8)]}
    strength = {t: (8 - i) for lg in teams.values() for i, t in enumerate(lg)}
    start = NOW - timedelta(days=300)
    for lg, ts in teams.items():
        for r in range(4):
            for h in ts:
                for a in ts:
                    if h == a or rnd.random() < 0.6:
                        continue
                    mid += 1
                    gh = max(0, int(rnd.gauss(1.4 + (strength[h] - strength[a]) * .15, 1)))
                    ga = max(0, int(rnd.gauss(1.1 + (strength[a] - strength[h]) * .15, 1)))
                    when = start + timedelta(days=(mid % 280))
                    ms.append({"id": mid, "league": lg, "hk": h, "ak": a, "home": f"Club {h}", "away": f"Club {a}", "hg": gh, "ag": ga,
                               "kickoff": when.strftime("%Y-%m-%dT%H:%M:%SZ")})
    for k in range(20):                                      # Champions League links England and Spain
        mid += 1
        h, a = teams["39"][k % 8], teams["140"][(k * 3) % 8]
        ms.append({"id": mid, "league": "2", "hk": h, "ak": a, "home": f"Club {h}", "away": f"Club {a}", "hg": k % 3, "ag": (k + 1) % 2,
                   "kickoff": (start + timedelta(days=10 + k * 10)).strftime("%Y-%m-%dT%H:%M:%SZ")})
    return sorted(ms, key=lambda m: m["kickoff"])


class PowerIndex(unittest.TestCase):
    def setUp(self):
        self.ms = season()
        self.data = power.compute(SITE, self.ms, NOW)

    def test_groups_and_isolation(self):
        main = power.main_rows(self.data)
        self.assertEqual({r["league"] for r in main}, {"39", "140"})          # linked by the Champions League
        mls = [r for r in self.data["clubs"] if r["league"] == "253"]
        self.assertTrue(mls and all(r["grp"] != "main" for r in mls))           # never forced into the global table
        self.assertEqual([r["rank"] for r in main], list(range(1, len(main) + 1)))
        self.assertTrue(all(0 <= r["idx"] <= 100 for r in self.data["clubs"]))
        self.assertTrue(isinstance(self.data["leagues"], list) and {l["id"] for l in self.data["leagues"]} == {"39", "140"})
        self.assertEqual(power.select(self.data, "americas"), [])
        self.assertTrue(power.isolated_groups(self.data, "americas"))

    def test_deterministic_and_strong_teams_on_top(self):
        again = power.compute(SITE, self.ms, NOW)
        self.assertEqual([(r["id"], r["idx"]) for r in again["clubs"]], [(r["id"], r["idx"]) for r in self.data["clubs"]])
        top = power.main_rows(self.data)[:3]
        self.assertTrue(all(r["id"] in ("100", "101", "102", "103", "200", "201", "202") for r in top))   # strongest sides lead
        bottom = power.main_rows(self.data)[-1]
        self.assertIn(bottom["id"], ("104", "105", "106", "107", "204", "205", "206", "207"))

    def test_eligibility_missing_data_and_movement(self):
        few = [m for m in self.ms if m["hk"] != "107" and m["ak"] != "107"][:]
        few += [m for m in self.ms if "107" in (m["hk"], m["ak"])][:3]
        d = power.compute(SITE, sorted(few, key=lambda m: m["kickoff"]), NOW)
        self.assertIsNone(power.by_team(d, "107"))                              # fewer than 10 matches
        mls = next(r for r in self.data["clubs"] if r["league"] == "253")
        self.assertNotIn("competition", mls["comps"])                           # no comparable leagues: left out, not zero
        c = sqlite3.connect(":memory:")
        power.save(c, self.data)
        power.snapshot(c, self.data, NOW - timedelta(days=7))
        prev = power.previous_ranks(c, NOW)
        moved = power.compute(SITE, self.ms, NOW, prev)
        self.assertTrue(all(r["move"] == 0 for r in moved["clubs"]))
        power._MEM["data"] = None
        self.assertEqual(power.load(c)["model"], power.MODEL)

    def test_pages_and_cards(self):
        hub = power.hub("ku", self.data)
        self.assertIn("pw-pod", hub); self.assertIn('id="pwFull"', hub)
        self.assertIn("pw-tbl", power.full("en", self.data, "hub"))
        self.assertIn("Major League Soccer", power.full("en", self.data, "americas"))
        a, b = power.by_team(self.data, "100"), power.by_team(self.data, "200")
        self.assertIn("pw-cmp", power.compare_card("en", a, b))
        self.assertIn("pw-pro", power.club_card("ar", a, [("2026-W49", 80.0, 3), ("2026-W50", 82.0, 2)]))
        self.assertIsNone(power.list_title("en", "nonsense", self.data))
        self.assertIn("pw-empty", power.hub("en", None))

    def test_langpack(self):
        en = set(power.COPY["en"])
        self.assertEqual(len(power.COPY), 20)
        for l, d in power.COPY.items():
            self.assertEqual(set(d), en, l)
