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


class Notifications(unittest.TestCase):
    def test_result_and_streak_messages_once(self):
        import community
        c = sqlite3.connect(":memory:")
        c.executescript("CREATE TABLE users(id INTEGER PRIMARY KEY, email TEXT, created TEXT);" + community.SCHEMA if hasattr(community, "SCHEMA") else "")
        c.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT, created TEXT)")
        for sql in ("CREATE TABLE IF NOT EXISTS fan_picks(fixture TEXT, user_id INT, account_created TEXT, home INT, away INT, submitted TEXT, kind TEXT)",
                    "CREATE TABLE IF NOT EXISTS fan_results(fixture TEXT, revision INT, observed TEXT, kickoff TEXT, home INT, away INT, actor INT, rule TEXT)",
                    "CREATE TABLE IF NOT EXISTS fan_points(fixture TEXT, revision INT, user_id INT, account_created TEXT, points INT, delta INT)"):
            c.execute(sql)
        now = datetime(2026, 12, 17, 18, 0, tzinfo=timezone.utc)      # 21:00 Baghdad
        c.execute("INSERT INTO users VALUES(7,'x','c7')")
        tgapp.link(c, 42, 7, "ku", "t")
        tgapp.set_notify(c, 7, True)
        c.execute("INSERT INTO fan_picks VALUES('900',7,'c7',1,0,'t','outcome')")
        c.execute("INSERT INTO fan_results VALUES('900',1,?, 'k',2,0,0,'r')", (now.isoformat(),))
        c.execute("INSERT INTO fan_points VALUES('900',1,7,'c7',2,2)")
        data = {"matches": [{"id": "900", "hk": "1", "ak": "2"}], "teams": {}}
        sent = []
        with patch("auto_analysis.team", side_effect=lambda d, k: ["Barcelona" if k == "1" else "Real Madrid"]), \
                patch("quiz.streak", return_value=3):
            c.execute("CREATE TABLE IF NOT EXISTS quiz_results(user_id INT, account_created TEXT, day TEXT, mode TEXT)")
            n = tgapp.notify_tick(c, data, now, "https://x", lambda m, p: sent.append(p))
            self.assertEqual(n, 2)
            self.assertIn("Barcelona 2–0 Real Madrid", sent[0]["text"])
            self.assertIn("+2", sent[0]["text"])
            self.assertIn("🔥 <b>3", sent[1]["text"])
            self.assertEqual(sent[0]["reply_markup"]["inline_keyboard"][0][0]["web_app"]["url"], "https://x/tg")
            self.assertEqual(tgapp.notify_tick(c, data, now, "https://x", lambda m, p: sent.append(p)), 0)
        tgapp.set_notify(c, 7, False)
        self.assertFalse(tgapp.notify_on(c, 7))

    def test_all_languages_complete(self):
        import tgapp_page
        self.assertEqual(len(tgapp_page.T), 20)


class Script(unittest.TestCase):
    def test_app_script_parses(self):
        import shutil, subprocess, tempfile, tgapp_page
        if not shutil.which("node"):
            self.skipTest("node missing")
        h = tgapp_page.HTML
        a = h.index("<script>\nconst T")
        b = h.index("</script>", a)
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
            f.write(h[a + 8:b])
        self.assertEqual(subprocess.run(["node", "--check", f.name], capture_output=True).returncode, 0)
