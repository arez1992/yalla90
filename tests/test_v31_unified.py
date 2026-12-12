"""Exercise the unified public routes with isolated fixtures and publication state."""
import os
import tempfile
from contextlib import closing
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

import match_discussion
import server
from test_seo import LEGAL_FIELDS, save_publish, seed_admin


class UnifiedReleaseTests(TestCase):
    def setUp(self):
        directory=tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path=Path(directory.name)
        state=patch.multiple(server,DB_PATH=str(path/"site.db"),SECRET_KEY="local-isolated-unified-verification-key",
                             PUBLIC_URL="https://example.test",ADMIN_EMAIL="admin@example.test")
        state.start()
        self.addCleanup(state.stop)
        config=patch.dict(os.environ,{"YALLA90_V31_COMMUNITY_RELEASE":"1","YALLA90_V3_PRIVATE_TEST":"0",
            "YALLA90_V3_TEST_DISCUSSION":"1","YALLA90_V3_CHAT_EMERGENCY_STOP":"0","DISABLE_SCHEDULER":"1",
            "DISABLE_GEO":"1","DISABLE_LIVE":"1","ENABLE_MATCH_DATA":"0","CORPORATE_SCHEDULER":"0"})
        config.start()
        self.addCleanup(config.stop)
        self.client=TestClient(server.app)
        server.init_db()
        self.admin=seed_admin()

    def publish(self):
        self.assertEqual(save_publish(self.client,self.admin,LEGAL_FIELDS).status_code,200)

    def test_static_routes_are_allowlisted(self):
        for file in ("YALLA90-V3-LEGAL-DRAFT.md","YALLA90-V3-PROGRESS.md","YALLA90-MASTER-V3.0.txt",
                     "YALLA90-V3-CHAT-POLICY-DRAFT.json","YALLA90-V31-STAGING.md"):
            self.assertEqual(self.client.get("/"+file).status_code,404,file)
        for file in ("/og-image.png","/brand/yalla90.png","/index.html","/data.json","/assets/fan.js"):
            self.assertIn(self.client.get(file,follow_redirects=False).status_code,(200,307,308),file)

    def test_unified_routes_do_not_open_private_gate_or_skip_consent(self):
        self.assertEqual(self.client.get("/api/community/fan-profile").status_code,401)
        self.assertEqual(self.client.get("/api/community/fan-profile",headers=self.admin).status_code,200)
        self.assertEqual(self.client.get("/api/community/fan-rank/all").status_code,200)
        snap={"matches":[{"id":"123","hk":"1","ak":"2","league":"10","kickoff":server.iso(server.now_utc())}]}
        with patch("seo.public_snapshot",return_value=(snap,None)):
            blocked=self.client.post("/api/community/fan/123",headers=self.admin,json={"home":1,"away":0,"confirmed":True})
            self.assertEqual(blocked.json()["detail"],"policies_unpublished")
        self.publish()
        self.assertIn("/assets/fan.js",self.client.get("/").text)
        self.assertEqual(self.client.get("/api/community/fan-profile").status_code,401)
        self.assertEqual(self.client.get("/api/community/fan-profile",headers=self.admin).status_code,200)
        self.assertEqual(self.client.get("/api/private-v3/access",headers=self.admin).status_code,404)
        disabled={"period":"week","starts":"2026-12-06T21:00:00Z","ends":"2026-12-13T21:00:00Z"}
        with patch.dict(os.environ,{"YALLA90_V3_TEST_CHAMPIONSHIPS":"0"}):
            self.assertEqual(self.client.post("/api/community/championship-review",headers=self.admin,json=disabled).status_code,400)
        self.assertEqual(self.client.get("/api/community/moderation/cases").status_code,401)
        self.assertEqual(self.client.get("/api/community/moderation/cases",headers=self.admin).status_code,200)
        with patch.dict(os.environ,{"YALLA90_V31_COMMUNITY_RELEASE":"0"}):
            self.assertEqual(self.client.get("/api/community/fan-profile",headers=self.admin).status_code,404)
            self.assertNotIn("/assets/fan.js",self.client.get("/").text)

    def test_anonymous_reads_only_reviewed_room_messages_and_stop(self):
        self.publish()
        snap={"matches":[{"id":"123","hk":"1","ak":"2","league":"10","kickoff":server.iso(server.now_utc())}]}
        url="/api/community/discussion/123/en"
        with closing(server.db()) as db,db:
            for ident,body,language in [(1,"approved","en"),(2,"pending","en"),(3,"different room","ar"),(4,"withdrawn","en")]:
                db.execute("INSERT INTO fan_messages VALUES(?,'123',?,1,'synthetic','2026-01-01',?, ?,NULL,0)",
                           (ident,language,body,body))
            for ident,visible in [(1,1),(3,1),(4,1),(4,0)]:
                db.execute("INSERT INTO fan_moderation_audit(message,reviewer,visible,decided) VALUES(?,2,?,'2026-01-01')",
                           (ident,visible))
        with patch("seo.public_snapshot",return_value=(snap,None)),patch.object(match_discussion,"room_status",return_value="open"), \
                patch.object(match_discussion,"reviewed_policy",return_value={"version":"synthetic"}):
            result=self.client.get(url)
            self.assertEqual(result.status_code,200,result.text)
            self.assertEqual([row["body"] for row in result.json()],["approved"])
            self.assertIn("no-store",result.headers["cache-control"])
            self.assertEqual(self.client.post(url,json={"body":"anonymous"}).status_code,401)
            stop="/api/community/moderation/emergency-stop"
            self.assertEqual(self.client.put(stop,json=True).status_code,401)
            self.assertEqual(self.client.put(stop,headers=self.admin,json=True).status_code,200)
            self.assertEqual(self.client.get(url).status_code,404)
            self.assertEqual(self.client.put(stop,headers=self.admin,json=False).status_code,200)
            with patch.dict(os.environ,{"YALLA90_V3_CHAT_EMERGENCY_STOP":"1"}):
                self.assertEqual(self.client.get(url).status_code,404)

    def test_editorial_and_public_profile_privacy_remain_separate(self):
        self.publish()
        with closing(server.db()) as db,db:
            user=db.execute("INSERT INTO users(email,pw,created,is_admin) VALUES('reader@example.test','unused','2026-01-01',0)").lastrowid
        headers={"Authorization":"Bearer "+server.make_token(user)}
        self.assertEqual(self.client.get("/api/community/editorial/analysis/en",headers=headers).status_code,403)
        self.assertEqual(self.client.get("/api/community/editorial/analysis/en",headers=self.admin).status_code,200)
        identity={"username":"synthetic_fan","avatar":"pitch","public":False,"share_country":False}
        self.assertEqual(self.client.put("/api/community/profile-identity",json=identity,headers=headers).status_code,200)
        with patch.dict(os.environ,{"YALLA90_V3_PUBLIC_PROFILE_RELEASE":"1"}):
            self.assertEqual(self.client.get("/fan-profile/synthetic_fan").status_code,404)
            self.assertEqual(self.client.put("/api/community/profile-identity",json={**identity,"public":True},headers=headers).status_code,200)
            result=self.client.get("/fan-profile/synthetic_fan")
            self.assertEqual(result.status_code,200,result.text)
            self.assertIn("no-store",result.headers["cache-control"])
            self.assertNotIn("reader@example.test",result.text)
            self.assertEqual(self.client.put("/api/community/profile-identity",json=identity,headers=headers).status_code,200)
            self.assertEqual(self.client.get("/fan-profile/synthetic_fan").status_code,404)

    def test_dictionary_review_removal_metrics_and_retention(self):
        import json
        from datetime import timedelta
        import seo

        self.publish()
        with closing(server.db()) as db,db:
            reviewer=db.execute("INSERT INTO users(email,pw,created,is_admin) VALUES('review@example.test','unused','2026-01-01',1)").lastrowid
            member=db.execute("INSERT INTO users(email,pw,created,is_admin) VALUES('fan@example.test','unused','2026-01-01',0)").lastrowid
        reviewer_auth={"Authorization":"Bearer "+server.make_token(reviewer)}
        member_auth={"Authorization":"Bearer "+server.make_token(member)}
        base={"version":"synthetic-policy","reviewed":True,"languages":{lang:["old blocked term"] for lang in seo.LANGUAGES}}
        edited={"languages":{lang:["new blocked term"] for lang in seo.LANGUAGES},"exceptions":[],"transliterations":[]}
        policy=Path(server.DB_PATH).with_name("policy.json")
        policy.write_text(json.dumps(base))
        prefix="/api/community/moderation"
        dictionary=prefix+"/dictionary"
        route="/api/community/discussion/123/en"
        snap={"matches":[{"id":"123","hk":"1","ak":"2","league":"10","kickoff":server.iso(server.now_utc())}]}
        decision={"active":True,"reason_ref":"qualified/local-test"}
        with patch.dict(os.environ,{"YALLA90_V3_TEST_CHAT_POLICY":str(policy)}), \
                patch("seo.public_snapshot",return_value=(snap,None)), \
                patch.object(match_discussion,"room_status",return_value="open"):
            self.assertEqual(self.client.get(dictionary,headers=member_auth).status_code,403)
            self.assertEqual(self.client.post(dictionary,headers=self.admin,json={**edited,"reviewed":True}).status_code,400)
            first=self.client.post(dictionary,headers=self.admin,json=edited).json()["revision"]
            second=self.client.post(dictionary,headers=self.admin,json=edited).json()["revision"]
            self.assertEqual(self.client.get(dictionary,headers=self.admin).json()["active"],0)
            self.assertEqual(self.client.put(f"{dictionary}/{first}",headers=self.admin,json=decision).status_code,409)
            self.assertEqual(self.client.put(f"{dictionary}/{first}",headers=reviewer_auth,json=decision).status_code,200)
            self.assertEqual(self.client.put(f"{dictionary}/{second}",headers=reviewer_auth,json=decision).status_code,409)
            self.assertEqual(self.client.post(route,headers=member_auth,json={"body":"new blocked term"}).status_code,400)
            message=self.client.post(route,headers=member_auth,json={"body":"old blocked term"})
            self.assertEqual(message.status_code,200,message.text)
            ident=message.json()["id"]
            expires=server.iso(server.now_utc()+timedelta(days=2))
            now=server.iso(server.now_utc())
            with closing(server.db()) as db,db:
                db.execute("""INSERT INTO fan_chat_restrictions(user_id,account_created,actor,message_id,
                           evidence,created,enforcement_until,evidence_until) VALUES(?,?,?,?,?,?,?,?)""",
                           (member,"2026-01-01",reviewer,ident,"reviewed evidence",now,now,expires))
            self.assertEqual(self.client.post(f"{prefix}/{ident}/remove",headers=member_auth,json=decision).status_code,403)
            self.assertEqual(self.client.post(f"{prefix}/{ident}/remove",headers=reviewer_auth,json=decision).status_code,200)
            self.assertEqual(self.client.post(f"{prefix}/{ident}/remove",headers=reviewer_auth,json=decision).status_code,200)
            self.assertEqual(self.client.get(route).json(),[])
            self.assertEqual(self.client.put(f"{prefix}/{ident}",headers=self.admin,json=True).status_code,409)
            self.assertEqual(self.client.get(prefix,headers=self.admin).json(),[])
            with closing(server.db()) as db,db:
                self.assertEqual(db.execute("SELECT body FROM fan_messages WHERE id=?",(ident,)).fetchone()[0],"old blocked term")
                match_discussion.remove_room_messages(db,"123",now)
                future=server.iso(server.now_utc()+timedelta(days=3))
                match_discussion.purge_evidence(db,future)
                self.assertEqual(db.execute("SELECT body FROM fan_messages WHERE id=?",(ident,)).fetchone()[0],"")
                self.assertEqual(db.execute("SELECT reason_ref FROM fan_message_removals").fetchone()[0],"qualified/local-test")
            counts=self.client.get(prefix+"/cases",headers=self.admin).json()["counts"]
            self.assertEqual([counts[k] for k in ("messages_submitted","messages_blocked","messages_removed","removed_bodies_redacted")],[2,1,1,1])
            policy.write_text(json.dumps({**base,"version":"new-reviewed-base"}))
            self.assertEqual(self.client.get(dictionary,headers=self.admin).json()["active"],0)

    def test_public_discussion_can_queue_without_dictionary_or_test_flags(self):
        self.publish()
        snap={"matches":[{"id":"123","hk":"1","ak":"2","league":"10","kickoff":server.iso(server.now_utc())}]}
        with closing(server.db()) as db,db:
            member=db.execute("INSERT INTO users(email,pw,created,is_admin) VALUES('chat@example.test','unused','2026-01-01',0)").lastrowid
        headers={"Authorization":"Bearer "+server.make_token(member)}
        route="/api/community/discussion/123/en"
        with patch.dict(os.environ,{"YALLA90_V3_TEST_CHAT_POLICY":"","YALLA90_V3_TEST_DISCUSSION":"0",
                                    "YALLA90_V3_TEST_CHAT_AUTOPUBLISH":"1"}), \
                patch("seo.public_snapshot",return_value=(snap,None)), \
                patch.object(match_discussion,"room_status",return_value="open"):
            blocked=self.client.post(route,headers=headers,json={"body":"Visit https://example.test"})
            self.assertEqual(blocked.status_code,400)
            result=self.client.post(route,headers=headers,json={"body":"Well played"})
            self.assertEqual(result.json()["status"],"pending_review")
            ident=result.json()["id"]
            self.assertEqual(self.client.get(route).json(),[])
            self.assertEqual(self.client.put(f"/api/community/moderation/{ident}",headers=headers,json=True).status_code,403)
            self.assertEqual(self.client.put(f"/api/community/moderation/{ident}",headers=self.admin,json=True).status_code,200)
            self.assertEqual(self.client.get(route).json()[0]["body"],"Well played")
