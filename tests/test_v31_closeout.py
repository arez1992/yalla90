from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import sqlite3

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

import analysis_release
import championships
import community
import match_discussion
import server


class Closeout(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/"test.db"
        self.now=datetime(2026,12,21,12,tzinfo=timezone.utc)
        with closing(self.db()) as c,c:
            c.executescript(community.SCHEMA)
            c.executescript("""CREATE TABLE users(id INTEGER PRIMARY KEY,created TEXT,premium_until TEXT,is_admin INT);
              INSERT INTO users VALUES(1,'a',NULL,0),(2,'b',NULL,1),(3,'c',NULL,1),(4,'d',NULL,1);""")

    def db(self):
        connection=sqlite3.connect(self.path)
        connection.row_factory=sqlite3.Row
        return connection

    def test_premium_release_needs_separate_approval_and_entitlement(self):
        app=FastAPI()
        def auth(value):
            if not value:
                raise HTTPException(401)
            return {"is_admin":False,"member":value=="premium"}
        community.install(app,self.db,auth,auth,lambda user:user["member"],lambda:({},None),lambda:self.now)
        client=TestClient(app)
        with closing(self.db()) as c,c:
            for i in range(6):
                slug=str(i)
                c.execute("INSERT INTO football_analysis VALUES(?,?,?,?,?,?,?,?,?,?)",
                          (slug,"en","1","pre","premium","private title","secret copy","[]",2,self.now.isoformat()))
                c.execute("INSERT INTO football_analysis_reviews VALUES(?,?,?,?,1)",("en",slug,3,self.now.isoformat()))
            with self.assertRaises(HTTPException):
                analysis_release.approve_premium(c,"en","0",3,self.now)
            for i in range(5):
                analysis_release.approve_premium(c,"en",str(i),4,self.now)
            with self.assertRaises(HTTPException):
                analysis_release.approve_premium(c,"en","5",4,self.now)
        with patch.dict("os.environ",{"YALLA90_V3_ANALYSIS_RELEASE":"0"}):
            self.assertEqual(client.get("/api/member-analysis/en/0",headers={"Authorization":"premium"}).status_code,404)
        with patch.dict("os.environ",{"YALLA90_V3_ANALYSIS_RELEASE":"1"}):
            self.assertEqual(client.get("/api/member-analysis/en/0",headers={"Authorization":"free"}).status_code,404)
            self.assertNotIn("secret copy",client.get("/member-analysis/en").text)
            response=client.get("/api/member-analysis/en/0",headers={"Authorization":"premium"})
            self.assertEqual(response.json()["body"],"secret copy")
            self.assertIn("no-store",response.headers["cache-control"])
            with closing(self.db()) as c:
                self.assertEqual(analysis_release.articles(c),[])

    def test_disk_grant_is_guarded_and_internal_transaction_is_idempotent(self):
        start=championships.window_start(self.now-timedelta(days=7),"week")
        end=start+timedelta(days=7)
        kick=start+timedelta(hours=1)
        with closing(self.db()) as c,c:
            c.execute("INSERT INTO fan_results VALUES('1',1,?,?,2,1,0,'regulation-v1')",
                      (kick.isoformat(),kick.isoformat()))
            c.execute("INSERT INTO fan_points VALUES('1',1,1,'a',5,5)")
            _,digest,_=championships.reward_evidence(c,"week",start,end,self.now)
            with self.assertRaises(HTTPException):
                championships.review_reward(c,"week",start,end,self.now,2,digest,True,True,require_evidence=True)
            for reviewer in (2,3):
                c.execute("INSERT INTO fan_competition_evidence VALUES(?,?,?,?,?,?,?,?)",
                          ("week",start.isoformat(),1,"a","eligibility",reviewer,"case/test-1",self.now.isoformat()))
                championships.review_reward(c,"week",start,end,self.now,reviewer,digest,True,True,require_evidence=True)
            with self.assertRaises(HTTPException):
                championships.grant_persistent(c,"week",start,end,self.now,digest)
        def grant(_):
            with closing(self.db()) as c:
                return championships._commit_grant(c,"week",start,end,self.now,digest)
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(grant,range(2))),[0,1])
        with closing(self.db()) as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM fan_reward_ledger").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT premium_until FROM users WHERE id=1").fetchone()[0],
                             (self.now+timedelta(days=7)).isoformat())

    def test_retention_honors_holds_and_pending_appeals(self):
        with closing(self.db()) as c,c:
            stamp=(self.now-timedelta(days=31)).isoformat()
            for i in (1,2,3):
                c.execute("INSERT INTO fan_chat_restrictions VALUES(?,1,'a',2,?,'proof',?,?,?,NULL)",
                          (i,i,stamp,match_discussion.PERMANENT,stamp))
            c.execute("INSERT INTO fan_chat_hold_events VALUES(1,1,2,1,'case/legal',?)",(stamp,))
            c.execute("INSERT INTO fan_chat_appeals VALUES(2,'appeal',?,NULL,NULL,NULL)",(stamp,))
            match_discussion.purge_evidence(c,self.now.isoformat())
            self.assertEqual([row[0] for row in c.execute("SELECT evidence FROM fan_chat_restrictions ORDER BY id")],
                             ["proof","proof",""])

    def test_approved_logo_is_original_bytes(self):
        client=TestClient(server.app)
        response=client.get("/brand/yalla90.png")
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.content,Path("corporate/creative_assets/yalla90-logo.png").read_bytes())

    def test_country_aggregation_current_and_signup_are_independently_suppressed(self):
        from corporate.data import account_country_summary
        with closing(sqlite3.connect(":memory:")) as c:
            c.execute("""CREATE TABLE users(account_country TEXT,account_country_at_registration TEXT,
                       created TEXT,is_admin INT)""")
            c.executemany("INSERT INTO users VALUES(?,?,?,?)",
                          [("IQ","IQ","2026-12-12",0)]*4+[("IQ","SE","2026-12-12",0),("IQ","IQ","2026-12-12",1)])
            result=account_country_summary(c,"2026-12-01","2026-12-21")
            self.assertEqual(result["registered"],{"IQ":5})
            self.assertEqual(result["new_registrations_30d"],{})
            self.assertEqual(result["revenue_attribution"],"unavailable")

    def test_malicious_report_requires_independent_concurrence_and_reversal(self):
        app=FastAPI()
        def auth(value):
            if value not in {"1","2","3","4"}:
                raise HTTPException(401)
            return {"id":int(value),"created":"abcd"[int(value)-1],"is_admin":value!="1"}
        def admin(value):
            user=auth(value)
            if not user["is_admin"]:
                raise HTTPException(403)
            return user
        community.install(app,self.db,auth,admin,lambda user:False,lambda:({},None),lambda:self.now)
        client=TestClient(app)
        with closing(self.db()) as c,c:
            c.execute("INSERT INTO fan_messages VALUES(1,'1','en',4,'d',?,'test','test',NULL,0)",(self.now.isoformat(),))
            c.execute("INSERT INTO fan_message_reports VALUES(1,1,'a','other')")
            c.execute("INSERT INTO fan_moderation_audit VALUES(1,1,2,1,?)",(self.now.isoformat(),))
        url="/api/private-v3/moderation/1/malicious-report"
        report={"reporter":1,"evidence_ref":"case/review-1"}
        with patch.dict("os.environ",{"YALLA90_V3_PRIVATE_TEST":"1","YALLA90_V3_TEST_CHAT_PENALTIES":"1"}), \
                patch.object(match_discussion,"reviewed_policy",return_value={}):
            self.assertEqual(client.put(url,headers={"Authorization":"1"},json=report).status_code,403)
            self.assertEqual(client.put(url,headers={"Authorization":"2"},json=report).json()["status"],"pending")
            self.assertEqual(client.put(url,headers={"Authorization":"2"},json=report).status_code,409)
            self.assertEqual(client.put(url,headers={"Authorization":"3"},json=report).json()["status"],"confirmed")
            status=client.get("/api/private-v3/discussion-restriction",headers={"Authorization":"1"}).json()
            self.assertTrue(status["active"])
            appeal=f"/api/private-v3/moderation/restrictions/{status['restriction']}/appeal"
            self.assertEqual(client.post(appeal,headers={"Authorization":"1"},json={"statement":"Request independent review"}).status_code,200)
            self.assertEqual(client.put(appeal,headers={"Authorization":"2"},json=True).status_code,409)
            self.assertEqual(client.put(appeal,headers={"Authorization":"4"},json=True).status_code,200)
            self.assertFalse(client.get("/api/private-v3/discussion-restriction",headers={"Authorization":"1"}).json()["active"])
            with closing(self.db()) as c,c:
                c.execute("INSERT INTO fan_messages VALUES(2,'1','en',1,'a',?,'test','test',NULL,1)",(self.now.isoformat(),))
                c.execute("INSERT INTO fan_moderation_audit VALUES(2,2,2,0,?)",(self.now.isoformat(),))
            sanction="/api/private-v3/moderation/2/restriction"
            decision={"evidence":"case/test-permanent","policy_confirmed":True,"permanent":True}
            self.assertEqual(client.post(sanction,headers={"Authorization":"3"},json=decision).status_code,409)
            with closing(self.db()) as c,c:
                stamp=self.now.isoformat()
                c.executemany("""INSERT INTO fan_chat_restrictions
                    (user_id,account_created,actor,message_id,evidence,created,enforcement_until,evidence_until)
                    VALUES(1,'a',2,?,'test',?,?,?)""",[(i,stamp,stamp,stamp) for i in range(10,14)])
            self.assertEqual(client.post(sanction,headers={"Authorization":"2"},json=decision).status_code,409)
            self.assertEqual(client.post(sanction,headers={"Authorization":"3"},json=decision).status_code,200)
            self.assertTrue(client.get("/api/private-v3/discussion-restriction",
                                      headers={"Authorization":"1"}).json()["permanent"])
