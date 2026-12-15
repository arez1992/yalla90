import datetime as dt
import json
import unittest
from unittest.mock import patch

from tests.test_club_pwa import ClubPwaRoutes

import quiz
import server


class Quiz(ClubPwaRoutes):
    def setUp(self):
        with server.closing(server.db()) as c, c:
            created = server.iso(server.now_utc())
            self.uid = c.execute("INSERT INTO users(email,pw,created) VALUES(?,?,?)", (f"qz{id(self)}@example.test", "x", created)).lastrowid
            self.uid2 = c.execute("INSERT INTO users(email,pw,created) VALUES(?,?,?)", (f"qz2{id(self)}@example.test", "x", created)).lastrowid
        self.auth = {"Authorization": "Bearer " + server.make_token(self.uid)}
        self.auth2 = {"Authorization": "Bearer " + server.make_token(self.uid2)}
        server._attempts.clear()
        p = patch.object(quiz, "BOT_LIMIT", 99)   # test answers are instant; the bot rule is tested separately
        p.start(); self.addCleanup(p.stop)

    def _play(self, auth, mode, right=True, ref=None):
        q = self.client.post("/api/quiz/start", json={"mode": mode, "lang": "en", "ref": ref}, headers=auth)
        self.assertEqual(q.status_code, 200, q.text)
        q = q.json()
        self.assertNotIn("answer", q)                        # the answer never leaves the server early
        sid = q["sid"]
        for i in range(q["n"]):
            with server.closing(server.db()) as c:
                row = c.execute("SELECT questions FROM quiz_sessions WHERE id=?", (sid,)).fetchone()
            cur = json.loads(row[0])[i]
            good = cur["opts"].index(quiz.BANK[cur["id"]]["ans"])
            r = self.client.post("/api/quiz/answer", json={"sid": sid, "i": i, "choice": good if right else (good + 1) % 4, "lang": "en"}, headers=auth).json()
            self.assertEqual(r["correct"], right)
            if "result" in r:
                return r["result"], sid
            nxt = self.client.post("/api/quiz/question", json={"sid": sid, "lang": "en"}, headers=auth)
            self.assertEqual(nxt.status_code, 200)

    def test_bank_is_real_and_options_valid(self):
        self.assertGreater(len(quiz.BANK), 300)
        import random
        for qd in list(quiz.BANK.values())[:200]:
            opts = quiz.options(qd, random.Random(1))
            self.assertEqual(len(set(map(str, opts))), 4)
            self.assertIn(qd["ans"], opts)
        self.assertEqual(quiz.BANK["wc_win:2022"]["ans"], "Argentina")
        self.assertEqual(quiz.BANK["wc_count:Germany"]["ans"], 4)

    def test_page_and_login(self):
        r = self.client.get("/lang/ku/quiz")
        self.assertEqual(r.status_code, 200)
        self.assertIn(quiz.tr("ku", "title"), r.text)
        self.assertEqual(self.client.post("/api/quiz/start", json={"mode": "daily"}).status_code, 401)

    def test_daily_once_xp_streak_and_profile(self):
        res, _ = self._play(self.auth, "daily")
        self.assertEqual(res["correct"], 10)
        self.assertGreater(res["xp"], 0)
        self.assertLessEqual(res["xp"], quiz.DAILY_CAP)
        self.assertEqual(self.client.post("/api/quiz/start", json={"mode": "daily"}, headers=self.auth).status_code, 409)
        me = self.client.get("/api/quiz/me?lang=ku", headers=self.auth).json()
        self.assertEqual(me["streak"], 1)
        self.assertIn("a_first", me["achievements"])
        self.assertIn("a_perfect", me["achievements"])
        self.assertEqual(me["labels"]["title"], quiz.tr("ku", "title"))
        board = self.client.get("/api/quiz/leaderboard?p=week").json()
        self.assertIn(me["xp"], [r["xp"] for r in board])

    def test_daily_limits(self):
        totals = []
        for _ in range(5):
            res, _ = self._play(self.auth, "classic")
            totals.append(res["xp"])
        self.assertLessEqual(sum(x > 0 for x in totals), quiz.COUNTED_PER_DAY)   # at most 3 quizzes a day earn XP
        self.assertEqual(totals[3:], [0, 0])                                      # the rest are practice
        self.assertLessEqual(sum(totals), quiz.DAILY_CAP)
        me = self.client.get("/api/quiz/me", headers=self.auth).json()
        self.assertLessEqual(me["xp_today"], quiz.DAILY_CAP)

    def test_wrong_answers_and_replay(self):
        res, sid = self._play(self.auth, "classic", right=False)
        self.assertEqual((res["correct"], res["xp"]), (0, 0))
        again = self.client.post("/api/quiz/answer", json={"sid": sid, "i": 9, "choice": 0}, headers=self.auth)
        self.assertEqual(again.status_code, 409)                             # no second answer
        own, _ = self._play(self.auth, "friend", ref=sid)
        self.assertTrue(own["practice"])                                    # replaying your own questions earns nothing
        friend, _ = self._play(self.auth2, "friend", ref=sid)
        self.assertEqual(friend["ref"], {"correct": 0, "total": 10})

    def test_timeout_counts_as_wrong(self):
        q = self.client.post("/api/quiz/start", json={"mode": "classic"}, headers=self.auth).json()
        later = server.now_utc() + dt.timedelta(seconds=quiz.SECONDS + 10)
        with patch.object(server, "now_utc", lambda: later):
            r = self.client.post("/api/quiz/answer", json={"sid": q["sid"], "i": 0, "choice": 0}, headers=self.auth).json()
        self.assertTrue(r["timeout"])
        self.assertFalse(r["correct"])

    def test_every_language_has_every_key(self):
        keys = set(quiz.COPY["en"])
        self.assertEqual(len(quiz.COPY), 20)
        for lang, pack in quiz.COPY.items():
            self.assertEqual(set(pack), keys, lang)
            for k in ("q_of", "score"):
                self.assertIn("{n}", pack[k], lang)


if __name__ == "__main__":
    unittest.main()
