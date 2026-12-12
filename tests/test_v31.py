from datetime import datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from contextlib import closing
import hashlib
import json
import sqlite3

from fastapi import HTTPException
from fastapi.testclient import TestClient

import championships
import community
import server
from corporate.data import account_country_summary


class V31Tests(TestCase):
    def test_country_registration_and_legacy_account(self):
        with TemporaryDirectory() as root, patch.object(server,"DB_PATH",str(Path(root)/"site.sqlite")), \
                patch.dict("os.environ",{"YALLA90_V31_COUNTRY":"1","YALLA90_V3_PRIVATE_TEST":"1","YALLA90_V3_PUBLIC_PROFILE_RELEASE":"1"}), \
                patch.object(server,"require_policy",return_value=({"version":"test"},"ku")), \
                patch.object(server,"limited",return_value=False), patch.object(server,"client_country",return_value="US"):
            server.init_db()
            with closing(server.db()) as db,db:
                db.execute("INSERT INTO users(id,email,pw,created,premium_until,country) VALUES(10,'legacy@example.test','x','2025-01-01','2099-01-01T00:00:00+00:00','US')")
            client=TestClient(server.app)
            codes=client.get("/api/account/countries").json()["codes"]
            self.assertEqual(len(set(codes)),249)
            self.assertTrue({"IQ","AQ","AX","BQ","UM"}<=set(codes))
            self.assertNotIn("XK",codes)
            body={"email":"test@example.test","password":"correct-horse-local"}
            self.assertEqual(client.post("/api/register",json=body).json()["detail"],"country_required")
            self.assertEqual(client.post("/api/register",json={**body,"country":"XX"}).status_code,400)
            registered=client.post("/api/register",json={**body,"country":"IQ"})
            self.assertEqual(registered.status_code,200,registered.text)
            self.assertEqual(registered.json()["me"]["account_country"],"IQ")
            self.assertEqual(client.put("/api/account/country",json={"country":"IQ"}).status_code,401)
            headers={"Authorization":"Bearer "+server.make_token(10)}
            self.assertIsNone(client.get("/api/me",headers=headers).json()["account_country"])
            self.assertEqual(client.put("/api/account/country",headers=headers,json={"country":"SE"}).status_code,200)
            self.assertTrue(client.get("/api/me",headers=headers).json()["premium"])
            identity={"username":"legacy_fan","avatar":"pitch","public":False,"share_country":True}
            route="/api/private-v3/profile-identity"
            self.assertEqual(client.put(route,headers=headers,json=identity).status_code,200)
            self.assertEqual(client.get("/fans/legacy_fan").status_code,404)
            self.assertEqual(client.put(route,headers=headers,json={**identity,"public":True,"share_country":False}).status_code,200)
            public=client.get("/fans/legacy_fan")
            self.assertNotIn("country",public.json())
            self.assertNotIn("email",public.json())
            self.assertEqual(client.put(route,headers=headers,json={**identity,"public":True}).status_code,200)
            self.assertEqual(client.get("/fans/legacy_fan").json()["country"],"SE")
            with closing(server.db()) as db:
                self.assertEqual(tuple(db.execute("SELECT country,account_country,account_country_at_registration FROM users WHERE id=10").fetchone()),("US","SE",None))
                self.assertEqual(account_country_summary(db,"2020","2099")["registered"],{})

    def test_baghdad_joint_winners_stacking_and_grant_gate(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(community.SCHEMA)
            db.executescript("""CREATE TABLE users(id INTEGER PRIMARY KEY,created TEXT,premium_until TEXT,is_admin INT);
              INSERT INTO users VALUES(1,'a','2027-01-10T00:00:00+00:00',0),(2,'b',NULL,0),(8,'c',NULL,1),(9,'d',NULL,1);
              INSERT INTO fan_results VALUES('1',1,'2026-12-15','2026-12-15T12:00:00+00:00',2,0,0,'regulation-v1');
              INSERT INTO fan_points VALUES('1',1,1,'a',5,5),('1',1,2,'b',5,5);""")
            now=datetime(2027,1,5,tzinfo=timezone.utc)
            kick=datetime(2026,12,15,tzinfo=timezone.utc)
            self.assertEqual(championships.window_start(kick,"day").hour,21)
            self.assertEqual([place for place,_ in championships.standings(db)],[1,1])
            for period,span in (("week",7),("month",31)):
                starts=championships.window_start(kick,period)
                ends=starts+timedelta(days=span)
                evidence=[tuple(row) for row in db.execute("SELECT fixture,revision,kickoff,rule FROM fan_results")]
                digest=hashlib.sha256(json.dumps([[(1,"a"),(2,"b")],evidence],separators=(",",":")).encode()).hexdigest()
                with self.assertRaises(HTTPException):
                    championships.grant_reviewed(db,period,starts,ends,now,digest)
                with self.assertRaises(HTTPException):
                    championships.grant_reviewed(db,period,starts,ends,now,digest,isolated_test=True)
                with db:
                    first=championships.review_reward(db,period,starts,ends,now,8,digest,True,True)
                    self.assertEqual(first["status"],"awaiting_independent_review")
                    second=championships.review_reward(db,period,starts,ends,now,9,digest,True,True)
                    self.assertEqual(second["status"],"reviewed")
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM fan_championship_history WHERE period=?",(period,)).fetchone()[0],2)
                self.assertEqual(championships.grant_reviewed(db,period,starts,ends,now,digest,isolated_test=True),2)
                self.assertEqual(championships.grant_reviewed(db,period,starts,ends,now,digest,isolated_test=True),0)
            self.assertEqual(db.execute("SELECT premium_until FROM users WHERE id=1").fetchone()[0],"2027-02-16T00:00:00+00:00")
            self.assertEqual(db.execute("SELECT SUM(days) FROM fan_reward_ledger WHERE user_id=2").fetchone()[0],37)

    def test_ads_unsupported_premium_and_chat(self):
        ready=dict(published=True,substantial=True,moderation_clear=True,consent_ready=True)
        for lang,placement,premium in (("ku","editorial-analysis",False),("fa","editorial-analysis",False),
                                       ("en","discussion",False),("ar","editorial-analysis",True)):
            result=community.advertising_review(lang,placement,premium=premium,**ready)
            self.assertFalse(result["eligible_for_owner_review"])
            self.assertFalse(result["ads_enabled"])

    def test_candidate_dictionary_inventory(self):
        import match_discussion
        policy=json.loads(Path("docs/YALLA90-V3-CHAT-POLICY-DRAFT.json").read_text())
        self.assertFalse(policy["reviewed"])
        self.assertEqual(set(policy["review_cases"]),set(server.seo.LANGUAGES))
        for language,cases in policy["review_cases"].items():
            with self.subTest(language=language):
                for phrase in cases["blocked"]:
                    with self.assertRaises(HTTPException):
                        match_discussion.moderation_decision(phrase,policy)
                self.assertEqual(match_discussion.moderation_decision(cases["football_allowed"],policy)[1],"safe")
                self.assertEqual(match_discussion.moderation_decision(cases["obfuscated"],policy)[1],"hold")
