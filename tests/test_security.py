"""Regression tests for the security audit of 18 Dec 2026 (one test per confirmed and fixed issue)."""
import datetime as dt
import hashlib
import hmac
import json
import os
import tempfile
import threading
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

from fastapi.testclient import TestClient
from starlette.requests import Request

import server
import telegram_channel
import tgapp


def req(headers, host="10.0.0.1"):
    return Request({"type": "http", "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
                    "client": (host, 1234), "method": "GET", "path": "/", "query_string": b""})


class SecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        env = patch.dict(os.environ, {"DISABLE_SCHEDULER": "1", "DISABLE_GEO": "1", "DISABLE_LIVE": "1"})
        env.start(); cls.addClassCleanup(env.stop)
        st = patch.multiple(server, DB_PATH=str(Path(cls.tmp.name) / "t.db"), SECRET_KEY="s" * 40,
                            PUBLIC_INDEX=str(Path(cls.tmp.name) / "index.html"), ADMIN_EMAIL="admin@example.test")
        st.start(); cls.addClassCleanup(st.stop)
        ctx = TestClient(server.app, headers={"user-agent": "headless-integration-test"})
        cls.client = ctx.__enter__(); cls.addClassCleanup(ctx.__exit__, None, None, None)
        with closing(server.db()) as c, c:
            m = c.execute("INSERT INTO users(email,pw,created) VALUES(?,?,?)",
                          ("m@example.test", server.hash_pw("x-synthetic"), server.iso(server.now_utc())))
            a = c.execute("INSERT INTO users(email,pw,created,is_admin) VALUES(?,?,?,1)",
                          ("admin@example.test", server.hash_pw("x-synthetic"), server.iso(server.now_utc())))
            cls.uid = m.lastrowid
            cls.member = {"Authorization": "Bearer " + server.make_token(m.lastrowid)}
            cls.admin = {"Authorization": "Bearer " + server.make_token(a.lastrowid)}

    # 1 — the client-typed left-most X-Forwarded-For could dodge every per-IP limit
    def test_client_ip_is_not_taken_from_spoofable_header(self):
        self.assertEqual(server.client_ip(req({"x-forwarded-for": "1.2.3.4, 203.0.113.9", "x-real-ip": "203.0.113.9"})), "203.0.113.9")
        self.assertEqual(server.client_ip(req({"x-forwarded-for": "1.2.3.4, 198.51.100.7"})), "198.51.100.7")
        self.assertEqual(server.client_ip(req({"x-real-ip": "not-an-ip"})), "10.0.0.1")

    def test_login_limit_holds_against_rotating_forwarded_for(self):
        server._attempts.clear()
        codes = []
        for i in range(14):
            r = self.client.post("/api/login", json={"email": f"nobody{i}@example.test", "password": "x"},
                                 headers={"x-forwarded-for": f"9.9.9.{i}", "x-real-ip": "203.0.113.50"})
            codes.append(r.status_code)
        self.assertIn(429, codes)
        server._attempts.clear()

    # 2 — the limiter's memory could grow without bound under key flooding
    def test_rate_limiter_memory_is_bounded(self):
        server._attempts.clear()
        server._attempts.update({f"old:{i}": [time.time() - 7200] for i in range(5000)})
        server._attempts_swept[0] = 0
        server.limited("fresh:1")
        self.assertLess(len(server._attempts), 10)
        server._attempts.clear()

    # 3 — two IPNs at once (confirmed + finished) could add the Premium days twice
    def test_payment_is_credited_once_even_concurrently(self):
        oid = "sec-order-1"
        with closing(server.db()) as c, c:
            c.execute("INSERT INTO payments(order_id,user_id,plan,amount,status,created,updated) VALUES(?,?,?,?,?,?,?)",
                      (oid, self.uid, "month", 14.99, "created", server.iso(server.now_utc()), server.iso(server.now_utc())))
            c.execute("UPDATE users SET premium_until=NULL WHERE id=?", (self.uid,))
        rows = []
        with closing(server.db()) as c:
            order = c.execute("SELECT * FROM payments WHERE order_id=?", (oid,)).fetchone()
        def go():
            with closing(server.db()) as c, c:
                server.credit(c, order)               # both hold the stale row with credited=0
        ts = [threading.Thread(target=go) for _ in range(4)]
        [t.start() for t in ts]; [t.join() for t in ts]
        with closing(server.db()) as c:
            until = server.parse(c.execute("SELECT premium_until FROM users WHERE id=?", (self.uid,)).fetchone()[0])
        days = (until - server.now_utc()).days
        plan = (server.plans().get("month") or server.config.PLANS["month"])["days"]
        self.assertLessEqual(days, plan)
        self.assertGreaterEqual(days, plan - 1)

    def test_forged_ipn_is_rejected_and_counted(self):
        server._sec_pending.clear()
        r = self.client.post("/api/ipn", content=json.dumps({"order_id": "x", "payment_status": "finished"}),
                             headers={"x-nowpayments-sig": "00" * 64})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(server._sec_pending.get(("sec_ipn_bad_sig", "")), 1)

    # 4 — clickjacking: pages could be framed by any site; HSTS missing
    def test_frame_and_transport_headers(self):
        r = self.client.get("/api/plans")
        self.assertEqual(r.headers["content-security-policy"], "frame-ancestors 'self'")
        self.assertEqual(r.headers["x-frame-options"], "SAMEORIGIN")
        self.assertNotIn("strict-transport-security", r.headers)
        r = self.client.get("/api/plans", headers={"x-forwarded-proto": "https"})
        self.assertTrue(r.headers["strict-transport-security"].startswith("max-age="))
        r = self.client.get("/tg")
        self.assertIn("telegram.org", r.headers["content-security-policy"])
        self.assertNotIn("x-frame-options", r.headers)

    # 5 — Telegram launch data: shorter replay window, no future-dated data
    def test_init_data_expiry_and_future_skew(self):
        tok = "123:abc"
        def signed(auth):
            fields = {"auth_date": str(auth), "user": json.dumps({"id": 5})}
            check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
            secret = hmac.new(b"WebAppData", tok.encode(), hashlib.sha256).digest()
            return urlencode({**fields, "hash": hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()})
        now = 1_800_000_000
        self.assertEqual(tgapp.check_init_data(signed(now - 60), tok, now)["id"], 5)
        self.assertIsNone(tgapp.check_init_data(signed(now - 13 * 3600), tok, now))
        self.assertIsNone(tgapp.check_init_data(signed(now + 3600), tok, now))
        self.assertIsNone(tgapp.check_init_data(signed(now - 60).replace("hash=", "hash=0"), tok, now))

    # 6 — no instant way to stop automatic channel posts
    def test_emergency_stop_blocks_channel_posts(self):
        self.assertEqual(self.client.post("/api/admin/telegram/stop", json={"stop": True}, headers=self.member).status_code, 403)
        self.assertEqual(self.client.post("/api/admin/telegram/stop", json={"stop": True}, headers=self.admin).json(), {"stopped": True})
        with patch.dict(os.environ, {"TELEGRAM_CHANNEL_POSTS": "1", "TELEGRAM_CHANNEL_BOT_TOKEN": "1:x", "TELEGRAM_CHANNEL_ID": "@x"}), \
                closing(server.db()) as c, patch.object(telegram_channel, "due", side_effect=AssertionError("must not run")):
            self.assertEqual(telegram_channel.tick(c, {"matches": []}, server.now_utc(), "https://y"), 0)
        self.assertEqual(self.client.post("/api/admin/telegram/stop", json={"stop": False}, headers=self.admin).json(), {"stopped": False})

    def test_security_events_reach_the_monitor(self):
        server._sec_pending.clear()
        server._security_event("login_fail")
        server._security_flush()
        with closing(server.db()) as c:
            n = c.execute("SELECT SUM(n) FROM metric_counts WHERE kind='sec_login_fail'").fetchone()[0]
        self.assertGreaterEqual(n, 1)

    def test_premium_file_needs_an_active_membership(self):
        self.assertEqual(self.client.get("/api/premium").status_code, 401)
        with closing(server.db()) as c, c:
            c.execute("UPDATE users SET premium_until=NULL WHERE id=?", (self.uid,))
        self.assertEqual(self.client.get("/api/premium", headers=self.member).status_code, 402)


if __name__ == "__main__":
    unittest.main()
