import hashlib
import hmac
import json
import sqlite3
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from urllib.parse import urlencode

import tgapp

TOKEN = "123:abc"


def signed(user, token=TOKEN, age=0, tamper=False):
    fields = {"auth_date": str(int(time.time()) - age), "query_id": "q1", "user": json.dumps(user)}
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if tamper:
        fields["user"] = json.dumps({**user, "id": 999})
    return urlencode(fields)


class InitData(unittest.TestCase):
    def test_valid_and_invalid(self):
        u = {"id": 42, "first_name": "Arez", "language_code": "ckb"}
        self.assertEqual(tgapp.check_init_data(signed(u), TOKEN)["id"], 42)
        self.assertIsNone(tgapp.check_init_data(signed(u, tamper=True), TOKEN))
        self.assertIsNone(tgapp.check_init_data(signed(u), "other:token"))
        self.assertIsNone(tgapp.check_init_data(signed(u, age=2 * 86400), TOKEN))
        self.assertIsNone(tgapp.check_init_data("", TOKEN))


class Accounts(unittest.TestCase):
    def test_link_and_handoff_once(self):
        c = sqlite3.connect(":memory:")
        self.assertTrue(tgapp.link(c, 42, 7, "en", "t"))
        self.assertEqual(tgapp.linked_user(c, 42), 7)
        self.assertFalse(tgapp.link(c, 43, 7, "en", "t"))          # one account per Telegram user
        code = tgapp.new_handoff(c, 7)
        self.assertEqual(tgapp.use_handoff(c, code), 7)
        self.assertIsNone(tgapp.use_handoff(c, code))              # single use
        with patch.object(tgapp.time, "time", return_value=time.time() + 600):
            other = tgapp.new_handoff(c, 7)
        self.assertIsNotNone(other)
        self.assertIsNone(tgapp.use_handoff(c, "nope"))

    def test_expired_handoff(self):
        c = sqlite3.connect(":memory:")
        code = tgapp.new_handoff(c, 7)
        with patch.object(tgapp.time, "time", return_value=time.time() + tgapp.HANDOFF_SECONDS + 5):
            self.assertIsNone(tgapp.use_handoff(c, code))

    def test_safe_target(self):
        self.assertEqual(tgapp.safe_target("/analysis/match/5"), "/analysis/match/5")
        self.assertEqual(tgapp.safe_target("/#premium"), "/#premium")
        for bad in ("https://evil.example", "//evil.example", "/\\\\evil", None, "x"):
            self.assertEqual(tgapp.safe_target(bad), "/")


class Today(unittest.TestCase):
    def test_live_first_and_window(self):
        now = datetime(2026, 12, 17, 18, 0, tzinfo=timezone.utc)
        iso = lambda h: (now + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")
        fx = {"1": {"id": "1", "league": "39", "kickoff": iso(2), "hk": "a", "ak": "b"},
              "2": {"id": "2", "league": "39", "kickoff": iso(-1), "hk": "c", "ak": "d"},
              "3": {"id": "3", "league": "39", "kickoff": iso(40), "hk": "e", "ak": "f"}}
        data = {"teams": {}, "leagues": {"39": {"name": "Premier League"}}}
        with patch("seo.fixtures", return_value=fx), patch("auto_analysis.team", side_effect=lambda d, k: [k]), \
                patch("tiers.match", return_value=3):
            out = tgapp.today(data, {"2": {"st": "2H", "el": 61, "hg": 1, "ag": 0}}, {"1"}, {"1"}, now)
        self.assertEqual([r["id"] for r in out], ["2", "1"])
        self.assertEqual(out[0]["hg"], 1)
        self.assertTrue(out[1]["free"])


class Page(unittest.TestCase):
    def test_page_has_all_languages_and_no_ads(self):
        import tgapp_page
        self.assertIn("telegram-web-app.js", tgapp_page.HTML)
        self.assertNotIn("adsbygoogle", tgapp_page.HTML)
        keys = set(tgapp_page.T["en"])
        for lang, d in tgapp_page.T.items():
            self.assertEqual(set(d), keys, lang)
