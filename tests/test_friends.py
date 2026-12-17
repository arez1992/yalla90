import datetime as dt
import sqlite3
import unittest

import friends

NOW = dt.datetime(2026, 12, 17, 12, tzinfo=dt.timezone.utc)


def db():
    c = sqlite3.connect(":memory:")
    c.executescript("""
    CREATE TABLE fan_results(fixture TEXT, revision INT, observed TEXT, kickoff TEXT, home INT, away INT, actor INT, rule TEXT);
    CREATE TABLE fan_points(fixture TEXT, revision INT, user_id INT, account_created TEXT, points INT, delta INT);
    CREATE TABLE fan_profile_identity(user_id INT, account_created TEXT, username TEXT, public INT, avatar TEXT);
    """)
    return c


A, B, C = ({"id": i, "created": "2026-01-01"} for i in (1, 2, 3))


class FriendsLeagues(unittest.TestCase):
    def test_create_join_table_and_privacy(self):
        c = db()
        code = friends.create(c, A, "  Office   League ", NOW)
        self.assertRegex(code, r"^[A-Z0-9]{8}$")
        with self.assertRaises(friends.LeagueError) as e:
            friends.standings(c, code, B)
        self.assertEqual(e.exception.status, 403)
        self.assertEqual(friends.preview(c, code, B)["name"], "Office League")
        friends.join(c, code, B, NOW)
        friends.join(c, code, B, NOW)            # joining twice is harmless
        # one match before the league (not counted) and one after
        c.execute("INSERT INTO fan_results VALUES('old',1,'x','2026-12-10T10:00:00+00:00',1,0,0,'r')")
        c.execute("INSERT INTO fan_results VALUES('new',1,'x','2026-12-18T10:00:00+00:00',2,1,0,'r')")
        c.executemany("INSERT INTO fan_points VALUES(?,?,?,?,?,0)",
                      [("old", 1, 1, "2026-01-01", 5), ("new", 1, 2, "2026-01-01", 5), ("new", 1, 1, "2026-01-01", 2)])
        c.execute("INSERT INTO fan_profile_identity VALUES(2,'2026-01-01','bob',1,NULL)")
        t = friends.standings(c, code, A)
        self.assertEqual([(r["position"], r["points"], r["name"]) for r in t], [(1, 5, "bob"), (2, 2, None)])
        self.assertTrue(t[1]["is_me"] and t[1]["owner"] and t[1]["tag"])
        self.assertEqual(t[0]["accuracy"], 100)

    def test_no_points_shows_dash_not_zero_accuracy(self):
        c = db()
        code = friends.create(c, A, "Family", NOW)
        self.assertIsNone(friends.standings(c, code, A)[0]["accuracy"])

    def test_limits_names_and_owner_leaving(self):
        c = db()
        for bad in ("ab", "x" * 31, "join t.me/spam", "visit www.x.com", "   "):
            with self.assertRaises(friends.LeagueError):
                friends.create(c, A, bad, NOW)
        code = friends.create(c, A, "Lads", NOW)
        friends.join(c, code, B, NOW)
        self.assertEqual(friends.leave(c, code, B), "left")
        self.assertEqual(friends.leave(c, code, A), "deleted")
        with self.assertRaises(friends.LeagueError):
            friends.preview(c, code)
        friends.create(c, C, "Free one", NOW)
        with self.assertRaises(friends.LeagueError) as e:
            friends.create(c, C, "Second", NOW)              # the second league needs Premium
        self.assertEqual((e.exception.status, e.exception.key), (402, "premium_required"))
        for i in range(friends.MAX_OWNED - 1):
            friends.create(c, C, f"League {i}", NOW, premium=True)
        with self.assertRaises(friends.LeagueError) as e:
            friends.create(c, C, "One more", NOW, premium=True)
        self.assertEqual(e.exception.key, "too_many_owned")

    def test_bad_code(self):
        with self.assertRaises(friends.LeagueError):
            friends.valid_code("../x")


if __name__ == "__main__":
    unittest.main()


class PublicLeagues(unittest.TestCase):
    def test_public_listing_and_owner_only_toggle(self):
        c = db()
        pub = friends.create(c, A, "Open League", NOW, public=True)
        priv = friends.create(c, B, "Secret", NOW)
        listed = [x["code"] for x in friends.public_list(c, C)]
        self.assertEqual(listed, [pub])
        self.assertTrue(friends.preview(c, pub)["public"])
        with self.assertRaises(friends.LeagueError):
            friends.set_public(c, priv, A, True)              # not the owner
        friends.set_public(c, priv, B, True)
        self.assertEqual(len(friends.public_list(c)), 2)
        friends.join(c, pub, C, NOW)
        self.assertTrue([x for x in friends.public_list(c, C) if x["code"] == pub][0]["member"])


class InsideALeague(unittest.TestCase):
    def setUp(self):
        self.c = db()
        self.c.execute("CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT)")
        self.c.execute("CREATE TABLE users(id INT, created TEXT, premium_until TEXT)")
        self.code = friends.create(self.c, A, "Chatters", NOW, public=True)
        friends.join(self.c, self.code, B, NOW)

    def test_chat_members_only_and_own_links(self):
        friends.post(self.c, self.code, A, "Look: https://yalla90.app/awards", NOW)
        with self.assertRaises(friends.LeagueError) as e:
            friends.post(self.c, self.code, B, "go to https://spam.example.com now", NOW)
        self.assertEqual(e.exception.key, "external_link")
        with self.assertRaises(friends.LeagueError):
            friends.post(self.c, self.code, C, "hi", NOW)                         # not a member
        with self.assertRaises(friends.LeagueError) as e:
            friends.post(self.c, self.code, A, "again", NOW + dt.timedelta(seconds=2))
        self.assertEqual(e.exception.key, "too_fast")
        msgs = friends.chat(self.c, self.code, B, NOW)
        self.assertEqual(len(msgs), 1)
        self.assertFalse(msgs[0]["can_delete"])                                 # B is neither author nor owner
        with self.assertRaises(friends.LeagueError):
            friends.delete_message(self.c, self.code, B, msgs[0]["id"])
        friends.delete_message(self.c, self.code, A, msgs[0]["id"])
        self.assertEqual(friends.chat(self.c, self.code, A, NOW), [])

    def test_ranking_by_average_not_size(self):
        big = friends.create(self.c, C, "Big", NOW, public=True, premium=True)
        for uid in range(10, 16):
            friends.join(self.c, big, {"id": uid, "created": "z"}, NOW)
        friends.join(self.c, self.code, {"id": 30, "created": "z"}, NOW)        # 3 members
        self.c.execute("INSERT INTO fan_results VALUES('m',1,'x','2026-12-18T10:00:00+00:00',1,0,0,'r')")
        self.c.executemany("INSERT INTO fan_points VALUES('m',1,?,?,?,0)", [(1, "2026-01-01", 5), (2, "2026-01-01", 3), (10, "z", 5)])
        r = friends.ranking(self.c, "")
        self.assertEqual([x["name"] for x in r], ["Chatters", "Big"])            # 8/3 beats 5/7 although smaller
        self.assertEqual(r[0]["avg"], 2.7)


class FreeLimitsAndWords(unittest.TestCase):
    def test_free_account_is_in_two_leagues_at_most(self):
        c = db()
        l1 = friends.create(c, A, "One", NOW)
        l2 = friends.create(c, B, "Two", NOW)
        l3 = friends.create(c, {"id": 9, "created": "q"}, "Three", NOW)
        friends.join(c, l2, A, NOW)                                   # A: own league + one more = 2
        with self.assertRaises(friends.LeagueError) as e:
            friends.join(c, l3, A, NOW)
        self.assertEqual((e.exception.status, e.exception.key), (402, "premium_join"))
        friends.join(c, l3, A, NOW, premium=True)                     # Premium may join more
        self.assertEqual(friends.count_for(c, 1, "2026-01-01"), 3)

    def test_bad_words_blocked_in_names_and_chat(self):
        c = db()
        c.execute("CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT)")
        c.execute("CREATE TABLE users(id INT, created TEXT, premium_until TEXT)")
        with self.assertRaises(friends.LeagueError) as e:
            friends.create(c, A, "fuck league", NOW)
        self.assertEqual(e.exception.key, "bad_name")
        code = friends.create(c, A, "Scunthorpe Fans", NOW)           # normal words that contain bad ones pass
        with self.assertRaises(friends.LeagueError) as e:
            friends.post(c, code, A, "you are a bitch", NOW)
        self.assertEqual(e.exception.key, "policy")
        friends.post(c, code, A, "What a technique from Hancock!", NOW)


class ActivityInChat(unittest.TestCase):
    def test_owner_opt_in_and_picks_hidden_until_kickoff(self):
        c = db()
        c.execute("CREATE TABLE fan_picks(fixture TEXT, user_id INT, account_created TEXT, home INT, away INT, submitted TEXT, kind TEXT)")
        c.execute("CREATE TABLE potw_votes(week TEXT, user_id INT, account_created TEXT, player TEXT, created TEXT)")
        code = friends.create(c, A, "Act", NOW - dt.timedelta(days=1))
        friends.join(c, code, B, NOW)
        later = (NOW + dt.timedelta(hours=1)).isoformat()
        c.executemany("INSERT INTO fan_picks VALUES(?,?,?,?,?,?,?)",
                      [("77", 1, "2026-01-01", 2, 1, later, "score"), ("77", 2, "2026-01-01", 1, 0, later, "outcome"),
                       ("88", 2, "2026-01-01", 0, 0, later, "score")])
        c.execute("INSERT INTO potw_votes VALUES('2026-W50',2,'2026-01-01','5',?)", (later,))
        info = {"77": {"home": "Arsenal", "away": "Chelsea", "kickoff": "2026-12-17T20:00:00+00:00"},
                "88": {"home": "Inter", "away": "Milan", "kickoff": "2026-12-17T10:00:00+00:00"}}
        resolve = info.get
        when = NOW + dt.timedelta(hours=2)
        self.assertEqual(friends.activity(c, code, A, when, resolve), [])          # off by default
        with self.assertRaises(friends.LeagueError):
            friends.set_activity(c, code, B, True)                                  # only the owner
        friends.set_activity(c, code, A, True)
        items = {(i["type"], i.get("fixture")): i for i in friends.activity(c, code, A, when, resolve)}
        arsenal = items[("pred", "77")]
        self.assertFalse(arsenal["started"])
        self.assertEqual([m["pick"] for m in arsenal["members"]], [None, None])    # hidden before kick-off
        self.assertEqual(items[("pred", "88")]["members"][0]["pick"], "0–0")       # shown after kick-off
        self.assertEqual(len(items[("vote", None)]["members"]), 1)
        after = friends.activity(c, code, A, dt.datetime(2026, 12, 17, 21, tzinfo=dt.timezone.utc), resolve)
        picks = [m["pick"] for i in after if i.get("fixture") == "77" for m in i["members"]]
        self.assertEqual(sorted(picks), ["1", "2–1"])


class ActivityOnNames(unittest.TestCase):
    def test_day_counts_on_names_only_when_owner_allows(self):
        c = db()
        c.execute("CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT)")
        c.execute("CREATE TABLE users(id INT, created TEXT, premium_until TEXT)")
        c.execute("CREATE TABLE fan_picks(fixture TEXT, user_id INT, account_created TEXT, home INT, away INT, submitted TEXT, kind TEXT)")
        c.execute("CREATE TABLE potw_votes(week TEXT, user_id INT, account_created TEXT, player TEXT, created TEXT)")
        code = friends.create(c, A, "Counts", NOW)
        day = NOW.isoformat()
        c.executemany("INSERT INTO fan_picks VALUES(?,1,'2026-01-01',1,0,?,'score')", [(str(i), day) for i in range(8)])
        c.execute("INSERT INTO potw_votes VALUES('2026-W51',1,'2026-01-01','5',?)", (day,))
        friends.post(c, code, A, "hello", NOW)
        self.assertNotIn("act", friends.chat(c, code, A, NOW)[0])          # off until the owner allows it
        friends.set_activity(c, code, A, True)
        self.assertEqual(friends.chat(c, code, A, NOW)[0]["act"], {"p": 8, "v": 1})
