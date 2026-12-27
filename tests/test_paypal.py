"""PayPal Premium: days are added only when PayPal reports the exact money as captured, once."""
import os
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import paypal
import server

CFG = {"client_id": "cid", "secret": "sec", "webhook_id": "WH", "mode": "sandbox"}


def done(order_id, value="9.99", cur="USD", status="COMPLETED"):
    return {"status": status, "purchase_units": [{"custom_id": order_id, "payments": {"captures": [
        {"id": "CAP1", "status": "COMPLETED", "amount": {"currency_code": cur, "value": value}}]}}]}


class PayPalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        env = patch.dict(os.environ, {"DISABLE_SCHEDULER": "1", "DISABLE_GEO": "1", "DISABLE_LIVE": "1"})
        env.start(); cls.addClassCleanup(env.stop)
        st = patch.multiple(server, DB_PATH=str(Path(cls.tmp.name) / "t.db"), SECRET_KEY="s" * 40,
                            PUBLIC_INDEX=str(Path(cls.tmp.name) / "index.html"), ADMIN_EMAIL="admin@example.test")
        st.start(); cls.addClassCleanup(st.stop)
        ctx = TestClient(server.app, headers={"user-agent": "headless-integration-test"}, follow_redirects=False)
        cls.client = ctx.__enter__(); cls.addClassCleanup(ctx.__exit__, None, None, None)
        with closing(server.db()) as c, c:
            m = c.execute("INSERT INTO users(email,pw,created) VALUES(?,?,?)",
                          ("pp@example.test", server.hash_pw("x-synthetic"), server.iso(server.now_utc())))
            cls.uid = m.lastrowid
        cls.member = {"Authorization": "Bearer " + server.make_token(cls.uid)}
        for p in (patch.object(server, "paypal_cfg", return_value=CFG),
                  patch.object(server, "require_policy", return_value=({"version": "1.3"}, "en")),
                  patch.object(server.legal, "needs_renewal", return_value=False),
                  patch.object(server, "plans", return_value={"week": {"days": 7, "price": 9.99}})):
            p.start(); cls.addClassCleanup(p.stop)

    def order(self, pp_id):
        with patch.object(paypal, "create_order", return_value=(pp_id, "https://www.sandbox.paypal.com/checkoutnow?token=" + pp_id)):
            r = self.client.post("/api/pay/paypal", headers=self.member, json={"plan": "week", "consent": {}})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("paypal.com", r.json()["invoice_url"])
        return r.json()["order_id"]

    def until(self):
        with closing(server.db()) as c:
            return c.execute("SELECT premium_until FROM users WHERE id=?", (self.uid,)).fetchone()[0]

    def test_exact_capture_adds_days_once(self):
        with closing(server.db()) as c, c:
            c.execute("UPDATE users SET premium_until=NULL WHERE id=?", (self.uid,))
        oid = self.order("PPORDERA1")
        with patch.object(paypal, "capture", return_value=done(oid)) as cap:
            r = self.client.get("/pay/paypal/return?token=PPORDERA1&PayerID=X")
            self.assertTrue(r.headers["location"].endswith("/#paid"))
            first = self.until()
            self.assertIsNotNone(first)
            self.client.get("/pay/paypal/return?token=PPORDERA1&PayerID=X")      # reload: no second credit
        self.assertEqual(self.until(), first)
        self.assertEqual(cap.call_count, 1)

    def test_wrong_amount_or_currency_or_order_gives_nothing(self):
        for i, bad in enumerate((lambda o: done(o, "1.00"), lambda o: done(o, cur="EUR"), lambda o: done("someone-else"),
                                 lambda o: done(o, status="PAYER_ACTION_REQUIRED"))):
            with closing(server.db()) as c, c:
                c.execute("UPDATE users SET premium_until=NULL WHERE id=?", (self.uid,))
            pp = f"PPBAD{i}X"
            oid = self.order(pp)
            with patch.object(paypal, "capture", return_value=bad(oid)):
                r = self.client.get(f"/pay/paypal/return?token={pp}")
            self.assertTrue(r.headers["location"].endswith("/#payfail"))
            self.assertIsNone(self.until())

    def test_unknown_token_does_nothing(self):
        with patch.object(paypal, "capture") as cap:
            r = self.client.get("/pay/paypal/return?token=NOTOURS123")
        self.assertEqual(r.status_code, 303); cap.assert_not_called()

    def test_webhook_needs_paypal_verified_signature(self):
        with patch.object(paypal, "verify_webhook", return_value=False), patch.object(paypal, "capture") as cap:
            r = self.client.post("/api/paypal/webhook", json={"event_type": "CHECKOUT.ORDER.APPROVED", "resource": {"id": "X"}})
        self.assertEqual(r.status_code, 400); cap.assert_not_called()

    def test_verified_webhook_credits_tab_closers(self):
        with closing(server.db()) as c, c:
            c.execute("UPDATE users SET premium_until=NULL WHERE id=?", (self.uid,))
        oid = self.order("PPWEBHK1")
        with patch.object(paypal, "verify_webhook", return_value=True), patch.object(paypal, "capture", return_value=done(oid)):
            r = self.client.post("/api/paypal/webhook", json={"event_type": "CHECKOUT.ORDER.APPROVED", "resource": {"id": "PPWEBHK1"}})
        self.assertEqual(r.status_code, 200)
        self.assertIsNotNone(self.until())

    def test_paid_check_unit(self):
        self.assertEqual(paypal.paid(done("o1"), "o1", 9.99), (True, "CAP1"))
        self.assertEqual(paypal.paid(done("o1", "9.98"), "o1", 9.99)[1], "amount_mismatch")
        self.assertEqual(paypal.money(5), "5.00")


if __name__ == "__main__":
    unittest.main()
