import sqlite3
import unittest
from unittest.mock import patch

import wk_follow
import wonderkids


def _row(pid, idx):
    return {"id": pid, "name": f"P{pid}", "team": 1, "team_name": "Club", "idx": idx, "cls": "c_high", "official": True,
            "age": 18, "pos": "M", "nat": "", "rank": 1}


class Follow(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")

    def test_follow_unfollow_and_limit(self):
        self.assertEqual(wk_follow.set_follow(self.c, 1, 10, True, 80.0, "t"), [10])
        self.assertEqual(wk_follow.set_follow(self.c, 1, 10, False, None, "t"), [])
        for i in range(wk_follow.MAX_FOLLOWS):
            wk_follow.set_follow(self.c, 1, 100 + i, True, 70.0, f"t{i:03d}")
        with self.assertRaises(ValueError):
            wk_follow.set_follow(self.c, 1, 999, True, 70.0, "t")

    def test_notify_only_on_real_rise(self):
        wk_follow.set_follow(self.c, 1, 10, True, 80.0, "t")
        self.c.execute("INSERT INTO wk_push(user,endpoint,p256dh,auth,lang) VALUES(1,'https://fcm.googleapis.com/x','k','a','ku')")
        with patch("webpush.send", return_value=201) as send:
            self.assertEqual(wk_follow.notify(self.c, [_row(10, 80.6)], "https://yalla90.app"), 0)
            self.assertEqual(wk_follow.notify(self.c, [_row(10, 81.4)], "https://yalla90.app"), 1)
            msg = send.call_args.args[1]
            self.assertIn("81.4", msg["body"])
            self.assertEqual(wk_follow.notify(self.c, [_row(10, 81.9)], "https://yalla90.app"), 0)   # measured from the last alert

    def test_mine_html_and_buttons(self):
        wk_follow.set_follow(self.c, 1, 10, True, 80.0, "t")
        html = wk_follow.mine_html("en", self.c, 1, [_row(10, 82.0)])
        self.assertIn("▲ 2.0", html)
        self.assertIn('data-wkf="10"', wonderkids.table("en", [dict(_row(10, 82.0), delta=None, cls="c_high")]))
        self.assertIn("/api/wonderkids/follow", wk_follow.assets("ku"))
