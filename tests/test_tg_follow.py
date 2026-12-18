import sqlite3
import unittest

import tg_follow
import webpush


class TgFollowTests(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        self.c.execute("CREATE TABLE tg_accounts(tg_id INTEGER, user_id INTEGER, lang TEXT)")
        self.c.execute("INSERT INTO tg_accounts VALUES(500, 1, 'ku')")
        self.sent = []

    def call(self, method, payload):
        self.sent.append(payload)

    def item(self, kind, hg=1, ag=0):
        return (f"m1|{kind}|{hg}-{ag}", ("42", "49"),
                lambda lang: webpush.message(lang, kind, "Arsenal", "Chelsea", hg, ag, "/match/m1", None))

    def test_followers_get_each_event_once_in_their_language(self):
        tg_follow.set_follow(self.c, 1, "42", True, "2026-12-18T10:00:00")
        tg_follow.dispatch(self.c, [self.item("goal")], "https://yalla90.app", "2026-12-18T15:10:00", self.call)
        tg_follow.dispatch(self.c, [self.item("goal")], "https://yalla90.app", "2026-12-18T15:11:00", self.call)
        self.assertEqual(len(self.sent), 1)
        self.assertIn("گۆڵ", self.sent[0]["text"])
        self.assertEqual(self.sent[0]["chat_id"], 500)

    def test_not_following_gets_nothing_and_unfollow_stops(self):
        tg_follow.dispatch(self.c, [self.item("kickoff")], "https://x", "2026-12-18T15:00:00", self.call)
        self.assertEqual(self.sent, [])
        tg_follow.set_follow(self.c, 1, "49", True, "t")
        tg_follow.set_follow(self.c, 1, "49", False, "t")
        tg_follow.dispatch(self.c, [self.item("final", 2, 2)], "https://x", "2026-12-18T17:00:00", self.call)
        self.assertEqual(self.sent, [])

    def test_all_languages_have_push_text(self):
        self.assertEqual(len(webpush.TEXT), 20)


if __name__ == "__main__":
    unittest.main()
