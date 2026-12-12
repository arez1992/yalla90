from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

import community
import match_discussion as discussion
import seo
from corporate import core, creative_photos


class PrivateV3Tests(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.path=self.root/"site.sqlite"
        self.now=datetime(2026,12,12,12,tzinfo=timezone.utc)
        self.match={"id":"123","league":"40","hk":"12","ak":"14","kickoff":"2026-12-12T13:00:00Z"}
        self.user={"id":1,"created":"2026-01-01","is_admin":0}
        with closing(self.connect()) as c, c:
            c.executescript(community.SCHEMA)
            c.executescript(community.SCHEMA)
            c.execute("CREATE TABLE users(id INTEGER, created TEXT)")
            c.execute("INSERT INTO users VALUES(1,'2026-01-01')")

    def connect(self):
        db=sqlite3.connect(self.path,timeout=5)
        db.row_factory=sqlite3.Row
        db.create_function("fan_score",4,community.points,deterministic=True)
        return db

    def test_confirmation_deadline_live_status_and_concurrent_immutable_submission(self):
        kickoff=self.now+timedelta(hours=1)
        scheduled=lambda match,now: ({"fixture":{"status":{"short":"NS"}}},now,kickoff)
        def submit(p, at=self.now, observe=scheduled):
            try:
                with closing(self.connect()) as db, db:
                    community.submit(db,self.match,self.user,p,lambda:at,observe)
                return 200
            except HTTPException as error:
                return error.status_code
        valid=community.Pick(home=2,away=1,confirmed=True)
        self.assertEqual(submit(community.Pick(home=2,away=1,confirmed=False)),400)
        self.assertEqual(submit(valid,kickoff-timedelta(minutes=5)),409)
        self.assertEqual(submit(valid,observe=lambda m,n:({"fixture":{"status":{"short":"1H"}}},n,kickoff)),409)
        with ThreadPoolExecutor(max_workers=5) as workers:
            results=list(workers.map(lambda _:submit(valid),range(10)))
        self.assertEqual(results.count(200),1)
        self.assertEqual(results.count(409),9)
        with closing(self.connect()) as c, c:
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("UPDATE fan_picks SET home=0")
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("DELETE FROM fan_picks")

    def test_settlement_delta_revision_notifications_and_ranks(self):
        with closing(self.connect()) as c,c:
            c.execute("INSERT INTO fan_picks(fixture,user_id,account_created,home,away,submitted) VALUES('123',1,'2026-01-01',2,1,?)",(self.now.isoformat(),))
        def settle(home,away,seen,status="FT"):
            row={"fixture":{"status":{"short":status}},"score":{"fulltime":{"home":home,"away":away}}}
            with closing(self.connect()) as c,c:
                return community.settle(c,self.match,2,seen,
                         lambda m,n:(row,seen,self.now-timedelta(hours=3)))
        for status in ("PST","CANC","ABD"):
            with self.assertRaises(HTTPException):
                settle(2,1,self.now,status)
        self.assertFalse(settle(2,1,self.now)["duplicate"])
        self.assertTrue(settle(2,1,self.now)["duplicate"])
        with self.assertRaises(HTTPException):
            settle(1,2,self.now)
        self.assertEqual(settle(1,2,self.now+timedelta(minutes=1))["revision"],2)
        with closing(self.connect()) as c:
            self.assertEqual([tuple(r) for r in c.execute("SELECT points,delta FROM fan_points ORDER BY revision")],[(5,5),(0,-5)])
            self.assertEqual(c.execute("SELECT COUNT(*) FROM fan_notifications").fetchone()[0],2)
            self.assertEqual(community.rankings(c,None,self.user),[{"position":1,"points":0,"exact":0,"accuracy":0,"is_me":True,"name":None,"avatar":None}])
        self.assertEqual(community.period_start(self.now,"week","Asia/Baghdad").isoformat(),"2026-12-06T21:00:00+00:00")
        self.assertEqual([community.points(*scores,2,0) for scores in ((2,0),(3,1),(1,0),(0,1))],[5,3,2,0])

    def test_chat_language_isolation_global_throttle_policy_and_cleanup(self):
        policy=self.root/"policy.json"
        policy.write_text(json.dumps({"version":"mock","reviewed":True,"languages":{k:["blocked example"] for k in seo.LANGUAGES}}))
        with patch.dict(os.environ,{"YALLA90_V3_TEST_CHAT_POLICY":str(policy)}), closing(self.connect()) as c,c:
            for body in ("https://bad.example","blocked\u200b example"):
                with self.assertRaises(HTTPException):
                    discussion.check_message(body)
            ident=discussion.post_message(c,"123","en",self.user,self.now,discussion.Message(body="Tactical counterattack"))
            with self.assertRaises(HTTPException):
                discussion.room_message(c,"123","ar",ident)
            with self.assertRaises(HTTPException) as throttle:
                discussion.post_message(c,"123","ar",self.user,self.now,discussion.Message(body="Second"))
            self.assertEqual(throttle.exception.status_code,429)
            c.execute("INSERT INTO fan_message_likes VALUES(?,1,'2026-01-01')",(ident,))
            discussion.remove_room_messages(c,"123",self.now.isoformat())
            self.assertEqual(c.execute("SELECT COUNT(*) FROM fan_message_likes").fetchone()[0],0)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM fan_messages").fetchone()[0],0)

    def test_instagram_carousel_dedup_and_expired_media(self):
        live=format(int((self.now+timedelta(minutes=5)).timestamp()),"x")
        past=format(int((self.now-timedelta(minutes=5)).timestamp()),"x")
        def image(ident, expiry):
            return {"id":ident,"media_type":"IMAGE","media_url":f"https://scontent.cdninstagram.com/a.jpg?oe={expiry}"}
        base={"timestamp":self.now.isoformat(),"permalink":"https://www.instagram.com/p/post/","caption":"Match post"}
        rows=creative_photos.instagram_candidates([
            {**base,"media_type":"CAROUSEL_ALBUM","children":{"data":[image("15",live),image("15",live),image("16",past)]}},
            {**base,**image("17",live),"permalink":"https://example.com/p/post/"},
            {**base,**image("18",live)},
        ],"official",self.now)
        self.assertEqual([r["id"] for r in rows],["15","18"])
        self.assertTrue(all(r["capture_date_status"]==r["publication_rights"]=="unverified" for r in rows))
        mapping=self.root/"map.json"
        mapping.write_text(json.dumps({"clubs":{"12":{"username":"club","verified":True,"evidence":"https://club.example/social"}},
                                      "players":{"23":{"username":"impostor","verified":False}}}))
        with patch.dict(os.environ,{"CORPORATE_INSTAGRAM_FOOTBALL_MAP":str(mapping)}):
            self.assertEqual(creative_photos.instagram_accounts({"club_id":12,"player_id":23}),["club"])

    def test_visual_policy_idempotent_and_shared_with_every_role(self):
        store=core.Store(self.root/"corporate.sqlite")
        with store.open() as db,core.atomic(db):
            first=core.register_visual_policy(db,"owner",self.now)
            self.assertEqual(core.register_visual_policy(db,"owner",self.now),first)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM audit WHERE action='owner-visual-policy-v1'").fetchone()[0],1)
            for role in core.ROLE:
                self.assertTrue(any(m["id"]==first["id"] for m in core.context(db,role)))

    def test_context_gate_requires_exact_story_and_rejects_off_duty_photos(self):
        story="https://club.example/news/transfer"
        context=creative_photos.photo_context("Transfer News",{"editorial_source_url":story})
        entry={"template":"Transfer News","story":story,"activity":"official-presentation",
               "relevance_reviewed":True,"relevance_evidence":story}
        with patch.dict(os.environ,{"CORPORATE_CREATIVE_PHOTO_HOSTS":"club.example"}):
            self.assertEqual(creative_photos.context_review(entry,context)["story"],story)
            for change in ({"activity":"lifestyle"},{"story":story+"/other"},{"relevance_reviewed":False}):
                with self.assertRaises(ValueError):
                    creative_photos.context_review({**entry,**change},context)

    def test_private_endpoints_default_off_and_require_membership_for_premium_drafts(self):
        from fastapi import FastAPI
        app=FastAPI()
        user={"id":1,"created":"2026-01-01","is_admin":0}
        admin={**user,"is_admin":1}
        def auth(token):
            if not token:
                raise HTTPException(401)
            return admin if token=="owner" else user
        def owner(token):
            if not auth(token)["is_admin"]:
                raise HTTPException(403)
            return admin
        community.install(app,self.connect,auth,owner,lambda account:False,lambda:({},None),lambda:self.now)
        client=TestClient(app)
        url="/api/private-v3/analysis/en/article"
        with closing(self.connect()) as c,c:
            c.execute("INSERT INTO football_analysis VALUES(?,?,?,?,?,?,?,?,?,?)",
                      ("article","en","123","pre","premium","Premium test","secret draft","[]",1,self.now.isoformat()))
        with patch.dict(os.environ,{"YALLA90_V3_PRIVATE_TEST":"0"}):
            self.assertEqual(client.get(url,headers={"Authorization":"owner"}).status_code,404)
        with patch.dict(os.environ,{"YALLA90_V3_PRIVATE_TEST":"1"}):
            self.assertEqual(client.get(url).status_code,401)
            response=client.get(url,headers={"Authorization":"member"})
            self.assertEqual(response.status_code,404)
            self.assertNotIn("secret draft",response.text)
            response=client.get(url,headers={"Authorization":"owner"})
            self.assertEqual(response.json()["body"],"secret draft")
            self.assertEqual(response.headers["X-Robots-Tag"],"noindex")

    def test_ad_eligibility_suppresses_unsupported_languages_and_discussion(self):
        facts={"published":True,"substantial":True,"moderation_clear":True,"consent_ready":True}
        self.assertTrue(community.advertising_review("en","editorial-analysis",**facts)["eligible_for_owner_review"])
        self.assertFalse(community.advertising_review("ku","editorial-analysis",**facts)["eligible_for_owner_review"])
        self.assertFalse(community.advertising_review("fa","editorial-analysis",**facts)["eligible_for_owner_review"])
        self.assertFalse(community.advertising_review("en","match-chat",**facts)["eligible_for_owner_review"])
        self.assertFalse(community.advertising_review("en","editorial-analysis",**facts)["ads_enabled"])

    def test_void_reverses_the_award_once_and_reinstatement_uses_new_evidence(self):
        with closing(self.connect()) as c,c:
            c.execute("INSERT INTO fan_picks(fixture,user_id,account_created,home,away,submitted) VALUES('123',1,'2026-01-01',2,1,?)",(self.now.isoformat(),))
        def apply(status, offset):
            seen=self.now+timedelta(minutes=offset)
            row={"fixture":{"status":{"short":status}},"score":{"fulltime":{"home":2,"away":1}}}
            with closing(self.connect()) as c,c:
                return community.settle(c,self.match,2,seen,lambda m,n:(row,seen,self.now-timedelta(hours=3)))
        self.assertEqual(apply("FT",0)["revision"],1)
        self.assertEqual(apply("CANC",1)["revision"],2)
        self.assertTrue(apply("CANC",2)["duplicate"])
        with closing(self.connect()) as c:
            self.assertEqual(community.rankings(c,None,self.user)[0]["points"],0)
        self.assertEqual(apply("FT",3)["revision"],3)
        with closing(self.connect()) as c:
            self.assertEqual([tuple(r) for r in c.execute("SELECT points,delta FROM fan_points ORDER BY revision")],
                             [(5,5),(0,-5),(5,5)])

    def test_local_backup_preserves_ledger_and_immutable_pick_trigger(self):
        copy=self.root/"restored.sqlite"
        with closing(self.connect()) as source,source:
            source.execute("INSERT INTO fan_picks(fixture,user_id,account_created,home,away,submitted) VALUES('123',1,'2026-01-01',2,1,?)",(self.now.isoformat(),))
        with closing(self.connect()) as source,closing(sqlite3.connect(copy)) as destination:
            source.backup(destination)
            self.assertEqual(destination.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            self.assertEqual(destination.execute("SELECT fixture,home,away FROM fan_picks").fetchall(),[("123",2,1)])
            with self.assertRaises(sqlite3.IntegrityError):
                destination.execute("DELETE FROM fan_picks")

    def test_private_discussion_holds_messages_until_independent_moderation(self):
        from fastapi import FastAPI
        app=FastAPI()
        admin={"id":2,"created":"2026-01-01","is_admin":1}
        reporters={f"reporter-{i}":{"id":i,"created":"2026-01-01","is_admin":0} for i in (3,4,5)}
        with closing(self.connect()) as c,c:
            c.executemany("INSERT INTO users VALUES(?,?)",[(x["id"],x["created"]) for x in reporters.values()])
        def auth(token):
            if token in reporters:
                return reporters[token]
            if token not in ("fan","moderator"):
                raise HTTPException(401)
            return admin if token=="moderator" else self.user
        def moderator(token):
            if not auth(token)["is_admin"]:
                raise HTTPException(403)
            return admin
        community.install(app,self.connect,auth,moderator,lambda account:False,
                          lambda:({"matches":[self.match]},None),lambda:self.now)
        policy=self.root/"reviewed-fixture.json"
        policy.write_text(json.dumps({"version":"test-only","reviewed":True,
                                     "languages":{lang:["fake blocked term"] for lang in seo.LANGUAGES}}))
        room="/api/private-v3/discussion/123/en"
        client=TestClient(app)
        with patch.dict(os.environ,{"YALLA90_V3_PRIVATE_TEST":"1","YALLA90_V3_TEST_DISCUSSION":"1",
                                    "YALLA90_V3_TEST_CHAT_POLICY":str(policy)}),              patch.object(discussion,"room_status",return_value="open"):
            fan={"Authorization":"fan"}
            owner={"Authorization":"moderator"}
            created=client.post(room,json={"body":"Pressing created space"},headers=fan)
            self.assertEqual(created.json()["status"],"pending_review")
            mid=created.json()["id"]
            held=client.get(room,headers=fan).json()                  # the sender sees it, marked pending
            self.assertEqual([(m["id"],m["pending"]) for m in held],[(mid,1)])
            self.assertEqual(client.get(room,headers=owner).json(),[])  # nobody else does until approved
            self.assertEqual(client.put(f"/api/private-v3/moderation/{mid}",json=True,headers=fan).status_code,403)
            self.assertEqual(client.put(f"/api/private-v3/moderation/{mid}",json=True,headers=owner).status_code,200)
            self.assertEqual(client.get(room,headers=fan).json()[0]["body"],"Pressing created space")
            self.assertEqual(client.get(room,headers=fan).json()[0]["pending"],0)
            self.assertEqual(client.get(room.replace("/en","/ar"),headers=fan).json(),[])
            self.assertEqual(client.post(room+"/presence",headers=fan).json()["active_accounts"],1)
            self.assertEqual(client.post(room+"/presence",headers=fan).json()["active_accounts"],1)
            report_url=f"{room}/{mid}/report"
            category=next(iter(discussion.REPORT_CATEGORIES))
            def report(i):
                return client.post(report_url,json={"category":category},
                                   headers={"Authorization":f"reporter-{i}"}).json()
            self.assertTrue(report(3)["recorded"])
            self.assertFalse(report(3)["recorded"])
            self.assertFalse(report(4)["pending_review"])
            third=report(5)
            self.assertTrue(third["pending_review"])
            self.assertFalse(third["penalty_applied"])
            self.assertEqual(client.get(room,headers=fan).json(),[])
