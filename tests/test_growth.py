import json
import os
import sqlite3
import unittest
from datetime import datetime, timezone
from unittest import mock

from cryptography.fernet import Fernet

import growth
import metrics

NOW = datetime(2026, 12, 13, 12, tzinfo=timezone.utc)


def q(text, clicks, imps, pos):
    return {"keys": [text], "clicks": clicks, "impressions": imps, "ctr": round(clicks * 100 / imps, 2), "position": pos}


class GrowthTests(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"CORPORATE_ENCRYPTION_KEY": Fernet.generate_key().decode()})
        self.env.start()
        self.c = sqlite3.connect(":memory:")
        self.c.executescript("""CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE visits(day TEXT, h TEXT, lang TEXT, country TEXT); CREATE TABLE pageviews(day TEXT PRIMARY KEY, n INTEGER);
            CREATE TABLE users(id INTEGER PRIMARY KEY, created TEXT, premium_until TEXT);
            CREATE TABLE payments(order_id TEXT, created TEXT, updated TEXT, credited INTEGER, amount REAL);""")
        metrics.ensure(self.c); growth.ensure(self.c)

    def tearDown(self):
        self.env.stop()

    def test_settings_are_encrypted_and_validated(self):
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives import serialization
        pem = rsa.generate_private_key(public_exponent=65537, key_size=2048).private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
        sa = json.dumps({"type": "service_account", "client_email": "bot@x.iam.gserviceaccount.com", "private_key": pem})
        growth.save_settings(self.c, {"gsc_json": sa, "gsc_site": "sc-domain:yalla90.app", "psi_key": "AIzaSyA1234567890abcdefghij",
                                      "competitors": ["https://www.fotmob.com/"]})
        raw = self.c.execute("SELECT value FROM settings WHERE key='growth_gsc_sa'").fetchone()[0]
        self.assertNotIn("bot@x", raw)
        st = growth.status(self.c)
        self.assertEqual((st["gsc"], st["psi"], st["gsc_email"], st["competitors"]), (True, True, "bot@x.iam.gserviceaccount.com", ["https://www.fotmob.com/"]))
        with self.assertRaises(ValueError):
            growth.save_settings(self.c, {"gsc_json": "{}"})
        with self.assertRaises(ValueError):
            growth.save_settings(self.c, {"competitors": ["http://plain.example"]})
        # the token request is signed with the service-account key (JWT RS256) — network mocked
        with mock.patch("urllib.request.urlopen") as op:
            op.return_value.__enter__.return_value.read.return_value = b'{"access_token":"tok"}'
            self.assertEqual(growth.gsc_token(sa), "tok")
            assertion = op.call_args[0][0].data.decode()
            self.assertIn("assertion=", assertion)

    def test_google_sign_in_flow(self):
        growth.save_settings(self.c, {"oauth_client_id": "123-abc.apps.googleusercontent.com", "oauth_client_secret": "GOCSPX-secretvalue"})
        st = growth.status(self.c)
        self.assertEqual((st["oauth"]["client"], st["oauth"]["connected"], st["gsc"]), (True, False, False))
        url = growth.oauth_url(self.c, "https://yalla90.app", "STATE")
        self.assertIn("client_id=123-abc.apps.googleusercontent.com", url)
        self.assertIn("redirect_uri=https%3A%2F%2Fyalla90.app%2Fapi%2Fadmin%2Fgrowth%2Foauth%2Fcallback", url)
        self.assertIn("access_type=offline", url)
        with mock.patch("growth._token_post", return_value={"refresh_token": "r1", "scope": growth.GSC_SCOPE, "access_token": "a1"}):
            growth.oauth_finish(self.c, "https://yalla90.app", "code")
            self.assertEqual(growth.access_token(self.c), "a1")
        st = growth.status(self.c)
        self.assertEqual((st["gsc"], st["gsc_mode"]), (True, "google_sign_in"))
        with self.assertRaises(ValueError):
            growth.save_settings(self.c, {"oauth_client_id": "bad", "oauth_client_secret": "x"})

    def test_report_opportunities_trends_and_alerts(self):
        growth.store(self.c, "2026-12-13", "gsc", {
            "range": ["2026-11-13", "2026-12-10"], "daily": [],
            "queries": [q("man city vs chelsea prediction", 40, 900, 11.2), q("yalla90", 120, 300, 1.0),
                        q("premier league predictions today", 5, 800, 3.0), q("chelsea lineup", 2, 120, 15.0)],
            "queries_prev": [q("man city vs chelsea prediction", 5, 100, 20.0)],
            "pages": [{"keys": ["https://yalla90.app/match/1"], "clicks": 0, "impressions": 400, "ctr": 0, "position": 9}],
            "countries": [{"keys": ["irq"], "clicks": 10, "impressions": 500, "ctr": 2, "position": 8}], "devices": [],
            "query_country": [{"keys": ["man city vs chelsea prediction", "irq"], "clicks": 1, "impressions": 300, "ctr": 0, "position": 9}]})
        growth.store(self.c, "2026-12-13", "psi", {"site": [{"url": "https://yalla90.app/", "score": 45, "lcp_s": 4.6, "cls": 0.8, "tbt_ms": 30, "fcp_s": 2, "bytes_kb": 3000}],
                                                   "competitors": [{"url": "https://www.fotmob.com/", "score": 70, "lcp_s": 2, "cls": 0, "tbt_ms": 100, "fcp_s": 1, "bytes_kb": 900}]})
        data = {"teams": {"50": ["Man City"], "49": ["Chelsea"]}, "leagues": {"39": {"name": "Premier League"}}, "matches": []}
        r = growth.report(self.c, data, NOW)
        self.assertEqual(r["overview"]["google"]["now"]["clicks"], 167)
        self.assertEqual([x["keys"][0] for x in r["seo"]["page2"]], ["man city vs chelsea prediction", "chelsea lineup"])
        self.assertEqual(r["seo"]["low_ctr"][0]["keys"][0], "premier league predictions today")
        self.assertEqual(r["trends"]["rising_queries"][0]["keys"][0], "man city vs chelsea prediction")
        self.assertIn("Chelsea", [e["name"] for e in r["trends"]["searched_entities"]])
        texts = " ".join(a["text"] for a in r["alerts"])
        self.assertIn("Speed problem", texts); self.assertIn("faster on mobile", texts); self.assertIn("Search Console is not connected", texts)
        editor = growth.for_role("EDITOR", r)
        self.assertTrue(editor["mine"]); self.assertIn("seo", editor)
        self.assertIn("social", growth.for_role("CMO", r))


if __name__ == "__main__":
    unittest.main()
