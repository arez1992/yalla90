import datetime as dt
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import revenue
import server

NOW = dt.datetime(2026, 12, 15, 12, tzinfo=dt.timezone.utc)


class RevenueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        env = patch.dict(os.environ, {"DISABLE_SCHEDULER": "1", "DISABLE_GEO": "1", "DISABLE_LIVE": "1"})
        env.start(); cls.addClassCleanup(env.stop)
        st = patch.multiple(server, DB_PATH=str(Path(cls.tmp.name) / "t.db"), SECRET_KEY="r"*40,
                           PUBLIC_INDEX=str(Path(cls.tmp.name) / "index.html"), ADMIN_EMAIL="admin@example.test")
        st.start(); cls.addClassCleanup(st.stop)
        ctx = TestClient(server.app, headers={"user-agent": "headless-integration-test"})
        cls.client = ctx.__enter__(); cls.addClassCleanup(ctx.__exit__, None, None, None)
        with closing(server.db()) as c, c:
            a = c.execute("INSERT INTO users(email,pw,created,is_admin) VALUES(?,?,?,1)",
                          ("admin@example.test", server.hash_pw("x-synthetic"), server.iso(server.now_utc())))
            m = c.execute("INSERT INTO users(email,pw,created) VALUES(?,?,?)",
                          ("m@example.test", server.hash_pw("x-synthetic"), server.iso(server.now_utc())))
            cls.admin = {"Authorization": "Bearer " + server.make_token(a.lastrowid)}
            cls.member = {"Authorization": "Bearer " + server.make_token(m.lastrowid)}
            cls.uid = m.lastrowid

    def test_admin_only(self):
        self.assertEqual(self.client.get("/api/admin/revenue").status_code, 401)
        self.assertEqual(self.client.get("/api/admin/revenue", headers=self.member).status_code, 403)
        self.assertEqual(self.client.post("/api/admin/revenue/expenses", headers=self.member, json={"exp_api": 5}).status_code, 403)

    def test_no_invented_adsense_numbers(self):
        r = self.client.get("/api/admin/revenue", headers=self.admin)
        self.assertEqual(r.status_code, 200)
        j = r.json()
        self.assertFalse(j["adsense"]["connected"])
        self.assertIsNone(j["summary"]["sources"]["adsense"])
        self.assertIsNone(j["summary"]["rpm"])
        self.assertEqual(j["estimates"], {})
        self.assertTrue(any(x["key"] == "connect" for x in j["advisor"]))
        self.assertIn("no-store", r.headers["cache-control"])

    def test_premium_and_expenses_from_real_rows(self):
        today = server.iso(server.now_utc())
        with closing(server.db()) as c, c:
            c.execute("INSERT INTO payments(order_id,user_id,plan,amount,status,credited,created,updated) VALUES(?,?,?,?,?,?,?,?)",
                      ("o-r1", self.uid, "monthly", 9.99, "finished", 1, today, today))
            c.execute("INSERT INTO payments(order_id,user_id,plan,amount,status,credited,created,updated) VALUES(?,?,?,?,?,?,?,?)",
                      ("o-r2", self.uid, "monthly", 9.99, "waiting", 0, today, today))
        ok = self.client.post("/api/admin/revenue/expenses", headers=self.admin, json={"exp_hosting": "5", "exp_api": 19})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(self.client.post("/api/admin/revenue/expenses", headers=self.admin, json={"exp_api": "abc"}).status_code, 400)
        self.assertEqual(self.client.post("/api/admin/revenue/expenses", headers=self.admin, json={"exp_api": -3}).status_code, 400)
        j = self.client.get("/api/admin/revenue", headers=self.admin).json()
        self.assertAlmostEqual(j["premium"]["month"], 9.99)
        self.assertAlmostEqual(j["premium"]["today"], 9.99)
        self.assertEqual(j["premium"]["buyers"], 1)
        self.assertEqual(j["premium"]["checkout_pct"], 50)
        items = {i["key"]: i["amount"] for i in j["expenses"]["items"]}
        self.assertEqual(items["exp_hosting"], 5.0)
        self.assertEqual(items["exp_api"], 19.0)
        self.assertIsNone(items["exp_other"])
        self.assertAlmostEqual(j["summary"]["month_revenue"], 9.99)
        self.assertGreaterEqual(j["expenses"]["total"], 24.0)
        self.assertTrue(any(x["key"] == "loss" for x in j["advisor"]))

    def test_premium_card_and_language_pack(self):
        import json
        from pathlib import Path
        self.assertEqual(self.client.get("/api/premium/card?lang=ku").status_code, 401)
        j = self.client.get("/api/premium/card?lang=ku", headers=self.member).json()
        self.assertFalse(j["premium"])
        self.assertIsNone(j["until"])
        self.assertEqual(len(j["labels"]["items"]), 5)   # i1, i2, i5 (Fantasy), i3, i4
        pack = json.loads(Path("langpacks/premium.json").read_text(encoding="utf-8"))
        self.assertEqual(len(pack), 20)
        for lang, v in pack.items():
            self.assertEqual(set(v), set(pack["en"]), lang)
            self.assertIn("{n}", v["market_more"], lang)
            self.assertIn("{d}", v["prof_active"], lang)

    def test_analysis_engine_admin(self):
        self.assertEqual(self.client.get("/api/admin/analysis-engine").status_code, 401)
        self.assertEqual(self.client.get("/api/admin/analysis-engine", headers=self.member).status_code, 403)
        self.assertEqual(self.client.post("/api/admin/analysis-engine", headers=self.member, json={"cap": 20}).status_code, 403)
        self.assertEqual(self.client.post("/api/admin/analysis-engine", headers=self.admin, json={"cap": 99}).status_code, 400)
        self.assertEqual(self.client.post("/api/admin/analysis-engine", headers=self.admin, json={"cap": "x"}).status_code, 400)
        ok = self.client.post("/api/admin/analysis-engine", headers=self.admin, json={"cap": 25})
        self.assertEqual(ok.json(), {"ok": True, "cap": 25})
        self.assertEqual(self.client.get("/api/admin/analysis-engine", headers=self.admin).status_code, 200)

    def test_estimates_only_with_real_rpm(self):
        with closing(sqlite3.connect(":memory:")) as c:
            c.executescript("CREATE TABLE payments(order_id,user_id,plan,amount,status,credited,created,updated);"
                            "CREATE TABLE users(id INTEGER PRIMARY KEY, premium_until, created, is_admin DEFAULT 0);"
                            "CREATE TABLE settings(key PRIMARY KEY, value);"
                            "CREATE TABLE visits(day,h,lang,country);CREATE TABLE pageviews(day,n);"
                            "CREATE TABLE metric_counts(day,kind,key,n);")
            c.execute("INSERT INTO metric_counts VALUES(?,?,?,?)", ("2026-12-14", "section", "market", 2000))
            fake = {"connected": True, "periods": {"last_30_days": {"earnings": 4.0, "rpm": 2.0, "currency": "USD"},
                                                   "month_to_date": {"earnings": 3.0, "currency": "USD"}}}
            with patch("growth.adsense", return_value=fake), patch.object(revenue, "adsense_breakdown", return_value={}):
                out = revenue.report(c, "/nonexistent.sqlite", NOW)
        self.assertEqual(out["estimates"]["sections"]["market"], 4.0)
        self.assertEqual(out["summary"]["month_revenue"], 3.0)
        self.assertIsNone(next(i for i in out["expenses"]["items"] if i["key"] == "ai")["amount"])


if __name__ == "__main__":
    unittest.main()
