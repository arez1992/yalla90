import sqlite3
import unittest

import wonderkids


def prof(pid, age, pos, minutes, rating, league=39, g=3, a=2, nat="Brazil"):
    return {"id": pid, "name": f"Player {pid}", "age": age, "nationality": nat, "season": {
        "league": "Premier League" if league == 39 else "Eredivisie", "league_id": league, "team": 40, "team_name": "Club",
        "pos": pos, "min": minutes, "apps": minutes // 80, "rating": rating, "g": g, "a": a, "on": 10, "kp": 15, "pacc": 82,
        "drb": 12, "duels": 100, "duelw": 55, "tkl": 20, "int": 10, "yc": 2, "rc": 0, "saves": 40 if pos == "G" else None,
        "conceded": 20 if pos == "G" else None}}


class TalentIndex(unittest.TestCase):
    def setUp(self):
        self.profiles = {}
        for i in range(40):                                   # reference cohort (all ages)
            self.profiles[i] = prof(i, 27, "FMDG"[i % 4], 1500, 6.5 + (i % 10) * 0.1)
        self.profiles[100] = prof(100, 18, "F", 1600, 7.6, g=12, a=6)
        self.profiles[101] = prof(101, 20, "M", 1200, 7.1, league=88)
        self.profiles[102] = prof(102, 17, "D", 300, 7.0)     # too few minutes -> watchlist
        self.profiles[103] = prof(103, 25, "F", 2000, 7.9)    # too old
        self.profiles[104] = {"id": 104, "name": "No age", "season": prof(104, 19, "F", 900, 7)["season"]}
        self.tracked = {100: {"form": [(i, 6.8 + i * 0.1) for i in range(8)]}}

    def test_eligibility_and_ranking(self):
        rows = wonderkids.build(self.profiles, self.tracked)
        ids = {r["id"] for r in rows}
        self.assertIn(100, ids); self.assertIn(102, ids)
        self.assertNotIn(103, ids); self.assertNotIn(104, ids)       # over 23 / age unknown
        top = rows[0]
        self.assertEqual(top["id"], 100)
        self.assertEqual(top["rank"], 1)
        self.assertTrue(0 <= top["idx"] <= 100)
        self.assertIn("development", top["comps"])                    # from real per-match ratings
        watch = wonderkids.by_id(rows, 102)
        self.assertFalse(watch["official"]); self.assertNotIn("rank", watch)
        nodev = wonderkids.by_id(rows, 101)
        self.assertNotIn("development", nodev["comps"])                # missing data left out, not zero
        self.assertLess(nodev["conf"], 100)
        for r in rows:                                                 # hidden gem rule: ranked, 80+, outside the big five
            self.assertEqual(r["gem"], r["official"] and r["idx"] >= 80 and r["league_id"] not in wonderkids.TOP_LEAGUES)
        self.assertEqual(wonderkids.build(self.profiles, self.tracked), rows)   # deterministic

    def test_lists_and_snapshots(self):
        rows = wonderkids.build(self.profiles, self.tracked)
        self.assertTrue(all(r["age"] <= 19 for r in wonderkids.select(rows, "u19")))
        self.assertTrue(all(r["pos"] == "F" for r in wonderkids.select(rows, "forwards")))
        self.assertEqual(wonderkids.select(rows, "rising"), [])        # no earlier snapshot yet
        c = sqlite3.connect(":memory:")
        wonderkids.snapshot(c, rows)
        self.assertEqual(len(wonderkids.history(c, 100)), 1)
        moved = wonderkids.build(self.profiles, self.tracked, {100: rows[0]["idx"] - 3})
        self.assertEqual(wonderkids.by_id(moved, 100)["delta"], 3.0)

    def test_pages(self):
        rows = wonderkids.build(self.profiles, self.tracked)
        hub = wonderkids.hub("ku", rows)
        self.assertIn("WONDERKIDS", hub); self.assertIn('id="wkFull"', hub)
        self.assertIn("wk-tbl", hub)
        self.assertIn("Player 100", wonderkids.full("en", rows, "hub"))
        card = wonderkids.profile_card("ar", rows[0], [("2026-W49", 80.0), ("2026-W50", 84.5)])
        self.assertIn("polyline", card)
        self.assertIsNone(wonderkids.list_title("en", "league-999", rows))   # no thin pages

    def test_langpack_complete(self):
        en = set(wonderkids.COPY["en"])
        self.assertEqual(len(wonderkids.COPY), 20)
        for l, d in wonderkids.COPY.items():
            self.assertEqual(set(d), en, l)
