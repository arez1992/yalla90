import datetime as dt
import unittest
from unittest.mock import patch

from tests.test_club_pwa import ClubPwaRoutes
from tests.test_compare import PROFILES, LEADERS

import compare
import market
import server

NOW = dt.datetime(2026, 12, 15, 12, tzinfo=dt.timezone.utc)


def move(pid, name, day, fid, fname, tid, tname, kind):
    return {"player": {"id": pid, "name": name},
            "transfers": [{"date": day, "type": kind, "teams": {"in": {"id": tid, "name": tname}, "out": {"id": fid, "name": fname}}}]}


ROWS = {"50": [move(1, "Big Buy", "2026-07-20", 529, "Barcelona", 50, "Manchester City", "€ 70M"),
               move(2, "Loanee", "2026-08-30", 33, "Manchester United", 50, "Manchester City", "Loan"),
               move(3, "Old Deal", "2025-07-01", 40, "Liverpool", 50, "Manchester City", "€ 99M")],
        "40": [move(4, "Free Man", "2026-07-02", 0, "", 40, "Liverpool", "Free"),
               move(5, "Winter Buy", "2026-01-15", 50, "Manchester City", 40, "Liverpool", "€ 12.5M"),
               move(1, "Big Buy", "2026-07-20", 529, "Barcelona", 50, "Manchester City", "€ 70M"),
               move(6, "Secret", "2026-09-01", 33, "Manchester United", 40, "Liverpool", "N/A")]}


def fake_read(endpoint, params):
    return ROWS.get(params.get("team"), []) if endpoint == "transfers" else []


class Market(ClubPwaRoutes):
    def setUp(self):
        market._CACHE.clear()
        for p in (patch("match_data.read", fake_read), patch.object(compare, "data", lambda: (PROFILES, LEADERS)),
                  patch.object(server, "now_utc", lambda: NOW)):
            p.start()
            self.addCleanup(p.stop)
        with server.closing(server.db()) as c, c:
            uid = c.execute("INSERT INTO users(email,pw,created) VALUES(?,?,?)", (f"mk{id(self)}@example.test", "x", server.iso(NOW))).lastrowid
        self.auth = {"Authorization": "Bearer " + server.make_token(uid)}

    def test_fee_parsing(self):
        self.assertEqual(market.parse_fee("€ 70M"), ("€", 70_000_000))
        self.assertEqual(market.parse_fee("€ 500K"), ("€", 500_000))
        self.assertEqual(market.parse_fee("€ 12.5M"), ("€", 12_500_000))
        self.assertEqual(market.parse_fee("Loan"), ("loan", None))
        self.assertEqual(market.parse_fee("Free"), ("free", None))
        self.assertEqual(market.parse_fee("N/A"), (None, None))
        self.assertEqual(market.money(70_000_000), "€70M")

    def test_moves_are_this_season_and_deduplicated(self):
        site = {"teams": {"50": ["Manchester City"], "40": ["Liverpool"]}}
        ms = market.moves(site, NOW, fake_read)
        names = [m["player"] for m in ms]
        self.assertEqual(names.count("Big Buy"), 1)            # listed by both clubs, counted once
        self.assertNotIn("Old Deal", names)                    # last season
        self.assertNotIn("Winter Buy", names)                  # January 2026 is before this season's 1 June
        cl = market.clubs(ms)
        self.assertEqual(cl["50"]["spend"], 70_000_000)
        self.assertEqual(cl["529"]["income"], 70_000_000)
        self.assertEqual(cl["33"]["income"], 0)                # loans and undisclosed fees are not summed
        self.assertEqual(cl["50"]["in"], 2)

    def test_no_link_to_pages_that_do_not_exist(self):
        m = {"player": "Unknown Kid", "pid": 987654, "day": "2026-11-29", "to": "Small Club", "to_id": "77777",
             "from": "Other", "from_id": "88888", "kind": "Loan", "cur": "loan", "value": None}
        market._TEAMS.clear()
        html = market._move_li("en", 1, m)
        self.assertNotIn("/player/", html)
        self.assertIn("Unknown Kid", html)
        self.assertNotIn("/team/", market._count_li("en", 1, {"id": "77777", "name": "Small Club", "in": 1, "out": 0}, "in"))

    def test_value_index_rules(self):
        s = {"min": 2000, "rating": 7.8, "g": 20, "a": 8, "pos": "F", "league_id": 39}
        top = market.value_index(s, 24)
        self.assertGreaterEqual(top, 90)
        self.assertIsNone(market.value_index(dict(s, min=300), 24))   # too few minutes: no rating
        self.assertLess(market.value_index(s, 34), top)                # age adjustment
        self.assertLess(market.value_index(dict(s, league_id=999), 24), top)

    def test_pages_and_gate(self):
        r = self.client.get("/lang/ku/market")
        self.assertEqual(r.status_code, 200)
        self.assertIn(market.tr("ku", "title"), r.text)
        self.assertIn('id="mkFull"', r.text)
        self.assertIn(market.tr("ku", "idx_note"), r.text)          # the full index needs an account   # Explore sections are open to everyone now
        self.assertEqual(self.client.get("/api/market/full").status_code, 401)
        full = self.client.get("/api/market/full?lang=en", headers=self.auth)
        self.assertEqual(full.status_code, 200)
        html = full.json()["html"]
        for key in ("t_transfers", "t_clubs", "t_index", "idx_note", "src"):
            self.assertIn(market.tr("en", key), html)


    def _premium(self):
        with server.closing(server.db()) as c, c:
            pid = c.execute("INSERT INTO users(email,pw,created,premium_until) VALUES(?,?,?,?)",
                            (f"pmx{id(self)}@example.test", "x", server.iso(server.now_utc()), "2099-01-01T00:00:00+00:00")).lastrowid
        return {"Authorization": "Bearer " + server.make_token(pid)}

    def test_full_value_index_is_premium(self):
        free = self.client.get("/api/market/full?lang=en", headers=self.auth).json()["html"]
        self.assertIn("y90-pm", free)
        self.assertNotIn('id="mkIdx"', free)                            # no full list and no filters
        self.assertNotIn('id="mkF"', free)
        full = self.client.get("/api/market/full?lang=en", headers=self._premium()).json()["html"]
        self.assertNotIn("y90-pm", full)
        self.assertIn('id="mkIdx"', full)

    def test_every_language_has_every_key(self):
        keys = set(market.COPY["en"])
        self.assertEqual(len(market.COPY), 20)
        for lang, pack in market.COPY.items():
            self.assertEqual(set(pack), keys, lang)


if __name__ == "__main__":
    unittest.main()
