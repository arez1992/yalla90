import datetime as dt
import sqlite3
import unittest

import fantasy as F

UTC = dt.timezone.utc


def db():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE users(id INT, created TEXT, premium_until TEXT, is_admin INT DEFAULT 0)")
    c.execute("CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT)")
    c.execute("CREATE TABLE fan_reward_ledger(days INT, granted_at TEXT)")
    c.execute("CREATE TABLE referral_rewards(days INT, granted TEXT)")
    c.execute("CREATE TABLE quiz_reward_ledger(kind TEXT, key TEXT, user_id INT, account_created TEXT, days INT, prior TEXT, until TEXT, granted TEXT)")
    F.ensure(c)
    return c


def squads():
    """6 clubs x (3 GK, 6 DEF, 6 MID, 4 FWD) in the Premier League, real-looking season numbers."""
    rows, pid = {}, 100
    for club in range(1, 7):
        for pos, n in (("G", 3), ("D", 6), ("M", 6), ("F", 4)):
            for k in range(n):
                pid += 1
                rows[pid] = {"pid": pid, "name": f"P{pid}", "photo": None, "team": club, "team_name": f"Club {club}", "pos": pos,
                             "season": 2026, "apps": 10, "min": 900 - k * 120, "g": (k if pos in "MF" else 0), "a": k % 2,
                             "rating": 6.5 + k / 10, "saves": 20 if pos == "G" else 0, "conceded": 10, "yc": 1, "rc": 0}
    return {"39": rows, "140": {}, "135": {}, "78": {}, "61": {}}


def pick(c):
    """A legal squad: 2 G, 5 D, 5 M, 3 F, at most 3 per club, cheapest first."""
    rows = c.execute("SELECT pid,pos,team,price FROM fantasy_players WHERE league='39' ORDER BY price, pid").fetchall()
    need, clubs, out = dict(F.SQUAD), {}, []
    for pid, pos, team, price in rows:
        if need[pos] and clubs.get(team, 0) < 3:
            out.append((pid, pos)); need[pos] -= 1; clubs[team] = clubs.get(team, 0) + 1
    by = {p: [x for x, q in out if q == p] for p in "GDMF"}
    xi = by["G"][:1] + by["D"][:4] + by["M"][:4] + by["F"][:2]
    bench = by["G"][1:] + by["D"][4:] + by["M"][4:] + by["F"][2:]
    return {"xi": xi, "bench": bench, "captain": xi[-1], "vice": xi[-2]}


class FantasyTests(unittest.TestCase):
    def setUp(self):
        self.c = db()
        self.now = dt.datetime(2026, 12, 15, 10, tzinfo=UTC)      # a Tuesday
        F.refresh_pool(self.c, self.now, squads())
        self.c.execute("INSERT INTO users VALUES(1,'2026-01-01T00:00:00+00:00',NULL,0)")
        self.c.execute("INSERT INTO users VALUES(2,'2026-01-01T00:00:00+00:00','2027-01-01T00:00:00+00:00',0)")
        self.u1 = {"id": 1, "created": "2026-01-01T00:00:00+00:00"}
        self.u2 = {"id": 2, "created": "2026-01-01T00:00:00+00:00"}
        self.matches = [{"id": 9001, "league": "39", "kickoff": "2026-12-19T15:00:00Z", "hk": "1", "ak": "2"},
                        {"id": 9002, "league": "39", "kickoff": "2026-12-20T15:00:00Z", "hk": "3", "ak": "4"}]
        F.sync_fixtures(self.c, self.matches, self.now)

    def tearDown(self):
        self.c.close()

    def test_prices_follow_real_numbers_and_ranges(self):
        rows = self.c.execute("SELECT pos, MIN(price), MAX(price) FROM fantasy_players GROUP BY pos").fetchall()
        for pos, lo, hi in rows:
            self.assertGreaterEqual(lo, F.PRICE_RANGE[pos][0]); self.assertLessEqual(hi, F.PRICE_RANGE[pos][1])
            self.assertEqual(lo % 5, 0)
        top = self.c.execute("SELECT pid FROM fantasy_players WHERE pos='F' ORDER BY price DESC LIMIT 1").fetchone()[0]
        self.assertEqual(squads()["39"][top]["g"], 3)          # the forward who scored most costs most

    def test_deadline_is_one_hour_before_first_match(self):
        gw, dl = F.open_gw(self.c, "39", self.now)
        self.assertEqual(gw, "2026-12-15")
        self.assertEqual(dl, dt.datetime(2026, 12, 19, 14, tzinfo=UTC))

    def test_free_one_team_premium_five(self):
        F.create(self.c, self.u1, "39", "Arez FC", self.now)
        with self.assertRaises(F.FantasyError) as e:
            F.create(self.c, self.u1, "140", "Second", self.now)
        self.assertEqual(e.exception.status, 402)
        for lg in F.LEAGUES:
            F.create(self.c, self.u2, lg, "Kings " + lg, self.now)
        self.assertEqual(len(F.mine(self.c, self.u2, self.now)), 5)

    def test_squad_rules(self):
        tid = F.create(self.c, self.u1, "39", "Arez FC", self.now)
        body = pick(self.c)
        bad = dict(body, captain=body["bench"][0])
        with self.assertRaises(F.FantasyError):
            F.save(self.c, self.u1, tid, bad, self.now)
        F.save(self.c, self.u1, tid, body, self.now)
        self.assertEqual(len(F.squad(self.c, tid)), 15)

    def test_first_week_free_then_hits(self):
        tid = F.create(self.c, self.u1, "39", "Arez FC", self.now)
        body = pick(self.c)
        F.save(self.c, self.u1, tid, body, self.now)
        # deadline passes: squad frozen, next week opens with 2 free transfers (1 + 1 rolled)
        later = dt.datetime(2026, 12, 19, 14, 30, tzinfo=UTC)
        F.sync_fixtures(self.c, self.matches + [{"id": 9003, "league": "39", "kickoff": "2026-12-26T15:00:00Z", "hk": "5", "ak": "6"}], later)
        F.lock_due(self.c, later)
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM fantasy_picks WHERE team_id=?", (tid,)).fetchone()[0], 15)
        self.assertEqual(self.c.execute("SELECT ft FROM fantasy_teams WHERE id=?", (tid,)).fetchone()[0], 2)
        # three swaps of the same position: two free, one costs 4
        cur = {r["id"]: r for r in F.squad(self.c, tid)}
        spare = [r[0] for r in self.c.execute("SELECT pid FROM fantasy_players WHERE pos='D' AND pid NOT IN (%s) ORDER BY price"
                                              % ",".join(map(str, cur)))]
        body2 = dict(body); d_out = [p for p in body["xi"] if cur[p]["pos"] == "D"][:3]
        clubs = {}
        for r in cur.values():
            if r["id"] not in d_out:
                clubs[r["team"]] = clubs.get(r["team"], 0) + 1
        ins = []
        for p in spare:
            t = self.c.execute("SELECT team FROM fantasy_players WHERE pid=?", (p,)).fetchone()[0]
            if clubs.get(t, 0) < 3:
                ins.append(p); clubs[t] = clubs.get(t, 0) + 1
            if len(ins) == 3:
                break
        body2["xi"] = [ins[d_out.index(p)] if p in d_out else p for p in body["xi"]]
        prev = F.save(self.c, self.u1, tid, body2, later, dry=True)
        self.assertEqual((prev["transfers"], prev["hits"]), (3, 4))
        F.save(self.c, self.u1, tid, body2, later)
        self.assertEqual(self.c.execute("SELECT hits FROM fantasy_scores WHERE team_id=? AND gw='2026-12-22'", (tid,)).fetchone()[0], 4)

    def test_points_from_real_record(self):
        tid = F.create(self.c, self.u1, "39", "Arez FC", self.now)
        body = pick(self.c)
        F.save(self.c, self.u1, tid, body, self.now)
        later = dt.datetime(2026, 12, 19, 18, tzinfo=UTC)
        F.lock_due(self.c, later)
        cap = body["captain"]
        team = self.c.execute("SELECT team, pos FROM fantasy_players WHERE pid=?", (cap,)).fetchone()
        rec = {"fixture": {"id": 9001, "status": {"short": "FT"}}, "goals": {"home": 2, "away": 0},
               "teams": {"home": {"id": team[0]}, "away": {"id": 99}}, "events": [],
               "players": [{"team": {"id": team[0]}, "players": [
                   {"player": {"id": cap}, "statistics": [{"games": {"minutes": 90, "rating": "8.4"}, "goals": {"total": 1, "assists": 1},
                                                          "cards": {"yellow": 0, "red": 0}, "penalty": {}}]}]}]}
        self.assertEqual(F.score_fixture(self.c, 9001, rec), 1)
        pts = self.c.execute("SELECT pts FROM fantasy_points WHERE pid=?", (cap,)).fetchone()[0]
        # 2 (90 min) + goal + 3 assist + 3 bonus (best rating) [+ clean sheet if his team kept one]
        cs = F.CS_PTS[team[1]]
        self.assertEqual(pts, 2 + F.GOAL_PTS[team[1]] + 3 + 3 + cs)
        F.settle(self.c, later)
        total = self.c.execute("SELECT pts FROM fantasy_scores WHERE team_id=?", (tid,)).fetchone()[0]
        self.assertEqual(total, pts * 2)                               # captain doubled

    def test_live_points_then_final(self):
        tid = F.create(self.c, self.u1, "39", "Arez FC", self.now)
        body = pick(self.c)
        F.save(self.c, self.u1, tid, body, self.now)
        cap = body["captain"]
        team = self.c.execute("SELECT team FROM fantasy_players WHERE pid=?", (cap,)).fetchone()[0]
        rec = lambda st, mins: {"fixture": {"id": 9001, "status": {"short": st}}, "goals": {"home": 1, "away": 0},
                                "teams": {"home": {"id": team}, "away": {"id": 99}}, "events": [],
                                "players": [{"team": {"id": team}, "players": [{"player": {"id": cap}, "statistics": [
                                    {"games": {"minutes": mins, "rating": "7.9"}, "goals": {"total": 1}, "cards": {}, "penalty": {}}]}]}]}
        during = dt.datetime(2026, 12, 19, 15, 50, tzinfo=UTC)
        state = {"r": rec("2H", 50)}
        self.assertEqual(F.live_pass(self.c, during, lambda fid: state["r"] if fid == "9001" else None), 1)
        live, done = self.c.execute("SELECT p.live, f.done FROM fantasy_points p JOIN fantasy_fixtures f USING(fixture) WHERE pid=?", (cap,)).fetchone()
        self.assertEqual((live, done), (1, 0))
        v = F.view(self.c, tid, self.u1, during)
        self.assertTrue(v["live"]["live"])
        self.assertEqual(v["live"]["pts"], (1 + F.GOAL_PTS[self.c.execute("SELECT pos FROM fantasy_players WHERE pid=?", (cap,)).fetchone()[0]] + 3) * 2)
        state["r"] = rec("FT", 90)
        F.live_pass(self.c, during + dt.timedelta(hours=2), lambda fid: state["r"] if fid == "9001" else None)
        live, done = self.c.execute("SELECT p.live, f.done FROM fantasy_points p JOIN fantasy_fixtures f USING(fixture) WHERE pid=?", (cap,)).fetchone()
        self.assertEqual((live, done), (0, 1))

    def test_unfinished_match_is_not_scored(self):
        rec = {"fixture": {"id": 9001, "status": {"short": "2H"}}, "goals": {"home": 0, "away": 0}, "teams": {}, "players": []}
        self.assertEqual(F.score_fixture(self.c, 9001, rec), 0)

    def test_paused_team_when_premium_ends(self):
        F.create(self.c, self.u2, "39", "One", self.now)
        t2 = F.create(self.c, self.u2, "140", "Two", self.now)
        self.c.execute("UPDATE users SET premium_until='2026-01-02T00:00:00+00:00' WHERE id=2")
        with self.assertRaises(F.FantasyError) as e:
            F.save(self.c, self.u2, t2, pick(self.c), self.now)
        self.assertEqual(e.exception.key, "paused")

    def test_bonus_ties_share(self):
        self.assertEqual(F._bonus({1: 8.0, 2: 8.0, 3: 7.0, 4: 6.0}), {1: 3, 2: 3, 3: 1})

    def test_sell_price_keeps_half_the_rise(self):
        self.assertEqual(F.sell_price(60, 63), 61)
        self.assertEqual(F.sell_price(60, 58), 58)


    def test_price_changes_and_channel_post(self):
        day0, day1 = self.now.date().isoformat(), "2026-12-16"
        self.assertEqual(F.price_changes(self.c, day0)["up"], [])          # first prices are not moves
        lid, pid, price = self.c.execute("SELECT league, pid, price FROM fantasy_players LIMIT 1").fetchone()
        self.c.execute("INSERT OR REPLACE INTO fantasy_prices VALUES(?,?,?,?)", (lid, pid, day1, price + 1))
        lid2, pid2, price2 = self.c.execute("SELECT league, pid, price FROM fantasy_players WHERE pid!=? LIMIT 1", (pid,)).fetchone()
        self.c.execute("INSERT OR REPLACE INTO fantasy_prices VALUES(?,?,?,?)", (lid2, pid2, day1, price2 - 1))
        ch = F.price_changes(self.c, day1)
        self.assertEqual([(r["pid"], r["old"], r["new"]) for r in ch["up"]], [(pid, price, price + 1)])
        self.assertEqual([(r["pid"], r["new"]) for r in ch["down"]], [(pid2, price2 - 1)])
        import telegram_channel as tc
        at = dt.datetime(2026, 12, 16, 9, tzinfo=UTC)                     # 12:00 Baghdad
        post = tc.fantasy_prices(at, "https://yalla90.app", {"prices": ch})
        self.assertEqual(post["key"], "fyprice:2026-12-16")
        self.assertIn("FANTASY PRICE CHANGES", post["text"])
        self.assertIsNone(tc.fantasy_prices(at, "https://yalla90.app", {"prices": dict(ch, up=[], down=[])}))
        self.assertIsNone(tc.fantasy_prices(at.replace(hour=6), "https://yalla90.app", {"prices": ch}))

if __name__ == "__main__":
    unittest.main()
