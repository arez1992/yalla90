from datetime import timedelta
from pathlib import Path
import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from cryptography.fernet import Fernet
from PIL import Image

from corporate import core, headquarters, social, social_provider


VERTICAL_VIDEO={"format":{"duration":"10","format_name":"mov,mp4,m4a,3gp,3g2,mj2",
                          "tags":{"major_brand":"isom"}},
                "streams":[{"codec_type":"video","codec_name":"h264","width":1080,"height":1920,
                            "pix_fmt":"yuv420p","r_frame_rate":"30/1","avg_frame_rate":"30/1",
                            "sample_aspect_ratio":"1:1","display_aspect_ratio":"9:16"}]}


class MockProvider:
    def __init__(self):
        self.calls=[]
        self.fail=None

    def inspect(self,platform,account,organization,key):
        self.calls.append(("inspect",platform))
        return {"account":account,"organization":organization,"name":"Mock account","identity":"verified",
                "publishing":"verified","analytics":"verified","permissions":["mock"]}

    def publish(self,platform,account,key,post,origin):
        self.calls.append(("publish",platform))
        if self.fail:
            raise self.fail
        return {"id":"fake-container" if platform=="instagram" else "fake-publication",
                "stage":"container" if platform=="instagram" else "submitted"}

    def advance_instagram(self,account,key,provider_id):
        self.calls.append(("advance","instagram"))
        return {"id":"fake-publication","stage":"submitted"}

    def verify(self,platform,account,key,provider_id,caption):
        self.calls.append(("verify",platform))
        return "published"

    def analytics(self,*args):
        self.calls.append(("analytics",args[0]))
        return {"views":12,"email":"data omitted"}


class SocialTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.store=core.Store(self.root/"corporate.sqlite")
        self.backend=MockProvider()
        start=core.stamp(core.clock()-timedelta(days=1))
        row={"id":"123456","kickoff":start,"hk":"1","ak":"2","hg":2,"ag":1,
             "settlement":{"kickoff":start,"status":"FT","score":[2,1]},
             "pH":.9917,"tip":{"sensitive":"never serialized"}}
        snapshot={"past":[row],"teams":{"1":["Test Home"],"2":["Test Away"]},
                  "matches":[{"id":"123457","kickoff":core.stamp(core.clock()+timedelta(days=1))}]}
        (self.root/"data.json").write_text(json.dumps(snapshot))
        env=patch.dict(os.environ,{"PUBLIC_DIR":str(self.root),"CORPORATE_ENCRYPTION_KEY":Fernet.generate_key().decode(),
                                  "CORPORATE_SOCIAL_PUBLISH":"0","CORPORATE_SOCIAL_CONNECTIVITY":"0"})
        env.start()
        self.addCleanup(env.stop)
        Image.new("RGB",(500,500),"green").save(self.root/"approved.jpg")
        (self.root/"approved.mp4").write_bytes(b"fixture-video"*250)
        with self.store.open() as db,core.atomic(db):
            db.execute("UPDATE settings SET value='true' WHERE name='enabled'")

    def action(self,op,p):
        with self.store.open() as db,core.atomic(db):
            return social.transition(db,op,p,"owner",self.root,self.root)

    def approve(self,ident):
        with self.store.open() as db,core.atomic(db):
            fp=db.execute("SELECT fingerprint FROM approvals WHERE id=?",(ident,)).fetchone()[0]
            core.decide(db,ident,"approve","owner",fp)

    def connect(self,platform,mode="manual"):
        secret="private-test-secret-for-"+platform
        self.action("credentials",{"platform":platform,"account":"123","organization":"456","key":secret,"confirm":True})
        self.assertNotIn(secret,self.store.filename.read_bytes().decode(errors="ignore"))
        self.assertEqual(self.backend.calls,[])
        social.connection(self.store,{"platform":platform},"owner",backend=self.backend)
        policy={"platform":platform,"mode":mode,"categories":["verified_result"],"confirm":True}
        approval=self.action("policy",policy)["approval"]
        self.approve(approval)
        self.action("policy",{**policy,"approval":approval})

    def prepare(self,platform, *, schedule=True):
        due=core.stamp(core.clock()+timedelta(minutes=10) if platform=="buffer" else core.clock()-timedelta(seconds=1))
        media={"path":"approved.jpg","authorized":True} if platform=="instagram" else None
        if platform=="buffer":
            media={"path":"approved.mp4","authorized":True,"buffer_asset":"known-test-asset"}
        values={"fixture":"123456","platform":platform,"language":"ku","due":due,"hashtags":["#yalla90"],"media":media}
        ident=self.action("draft",values)["id"]
        with self.assertRaisesRegex(core.Issue,"already has"):
            self.action("draft",values)
        with self.assertRaisesRegex(core.Issue,"QA and compliance"):
            self.action("schedule",{"id":ident})
        self.action("review",{"id":ident,"confirm":True})
        self.action("review",{"id":ident,"confirm":True})
        if schedule:
            result=self.action("schedule",{"id":ident})
            if "approval" in result:
                approval=result["approval"]
                self.approve(approval)
                self.action("schedule",{"id":ident,"approval":approval})
        return ident

    def dispatch(self,id):
        return social.dispatch(self.store,id,"owner",self.root,self.root,"https://test.invalid",backend=self.backend)

    def test_facebook_approval_publication_verification_metrics_and_transfers(self):
        self.connect("facebook")
        ident=self.prepare("facebook")
        with self.assertRaisesRegex(core.Issue,"External social operation is disabled"):
            social.dispatch(self.store,ident,"owner",self.root,self.root,"https://test.invalid")
        self.assertEqual(self.dispatch(ident)["state"],"submitted")
        self.assertEqual(social.reconcile(self.store,{"id":ident},"owner",backend=self.backend)["state"],"published")
        self.assertEqual(social.metrics_refresh(self.store,{"platform":"facebook","post":ident},"owner",backend=self.backend)["status"],"verified")
        with self.store.open() as db:
            state=headquarters.snapshot(db)
            self.assertEqual(len(state["offices"]),12)
            self.assertIn(("CMO","EDITOR"),{(x["src"],x["dst"]) for x in state["transfers"]})
            self.assertIn(("COO","CDO"),{(x["src"],x["dst"]) for x in state["transfers"]})
            self.assertIn(("CDO","CEO"),{(x["src"],x["dst"]) for x in state["transfers"]})
            public=social.status(db)
            serialized=json.dumps(public)
            self.assertNotIn("private-test-secret",serialized)
            self.assertNotIn(".9917",serialized)
            self.assertNotIn("data omitted",serialized)

    def test_housekeeping_cancels_stale_schedule_and_closes_old_reviews(self):
        self.connect("facebook")
        ident=self.prepare("facebook")
        self.assertEqual(social.expire_stale(self.store)[0],0)          # still timely: left alone
        with self.store.open() as db:
            self.assertEqual(db.execute("SELECT state FROM social_posts WHERE id=?",(ident,)).fetchone()[0],"scheduled")
        old=core.stamp(core.clock()-timedelta(hours=60))
        with self.store.open() as db,core.atomic(db):
            db.execute("UPDATE social_posts SET due=? WHERE id=?",(old,ident))
        self.assertEqual(social.expire_stale(self.store)[0],1)
        with self.store.open() as db:
            row=db.execute("SELECT state,task FROM social_posts WHERE id=?",(ident,)).fetchone()
            self.assertEqual(row["state"],"cancelled")
            self.assertEqual(db.execute("SELECT state FROM tasks WHERE id=?",(row["task"],)).fetchone()[0],"cancelled")
        self.assertEqual(social.expire_stale(self.store)[0],0)          # idempotent

    def test_instagram_container_persisted_before_publish(self):
        self.connect("instagram")
        ident=self.prepare("instagram")
        self.assertEqual(self.dispatch(ident)["state"],"container")
        with self.store.open() as db,core.atomic(db):
            self.assertEqual(social.post_row(db,ident)["provider_id"],"fake-container")
            db.execute("UPDATE social_posts SET retry_at=NULL WHERE id=?",(ident,))
        self.assertEqual(self.dispatch(ident)["state"],"submitted")
        self.assertEqual(self.backend.calls[-2:],[("publish","instagram"),("advance","instagram")])
        self.assertEqual(social.reconcile(self.store,{"id":ident},"owner",backend=self.backend)["state"],"published")

    def test_buffer_mock_schedule_requires_confirmed_future_policy(self):
        self.connect("buffer","automatic")
        probe=VERTICAL_VIDEO
        with patch.object(social.shutil,"which",return_value="/test/ffprobe"),patch.object(
                social.subprocess,"run",return_value=SimpleNamespace(stdout=json.dumps(probe))):
            ident=self.prepare("buffer")
            self.assertEqual(self.dispatch(ident)["state"],"submitted")
        self.assertIn(("publish","buffer"),self.backend.calls)

    def test_video_validation_rejects_wrong_encoding_geometry_and_rate(self):
        import copy
        file=self.root/"approved.mp4"
        for field,value in (("width",720),("height",1280),("codec_name","hevc"),("pix_fmt","yuv444p"),
                            ("r_frame_rate","60/1"),("avg_frame_rate","30000/1001"),
                            ("sample_aspect_ratio","4:3"),("display_aspect_ratio","1:1"),
                            ("side_data_list",[{"rotation":90}])):
            with self.subTest(field=field):
                spec=copy.deepcopy(VERTICAL_VIDEO)
                spec["streams"][0][field]=value
                with patch.object(social.shutil,"which",return_value="ffprobe"), \
                     patch.object(social.subprocess,"run",return_value=SimpleNamespace(stdout=json.dumps(spec))):
                    with self.assertRaises(core.Issue):
                        social.probe_tiktok_video(file)
        for codec in ("aac","mp3"):
            spec=copy.deepcopy(VERTICAL_VIDEO)
            spec["streams"].append({"codec_type":"audio","codec_name":codec})
            with patch.object(social.shutil,"which",return_value="ffprobe"), \
                 patch.object(social.subprocess,"run",return_value=SimpleNamespace(stdout=json.dumps(spec))):
                if codec=="aac":
                    self.assertEqual(social.probe_tiktok_video(file),(1080,1920,10))
                else:
                    with self.assertRaises(core.Issue):
                        social.probe_tiktok_video(file)

    def test_tiktok_daily_limit_uses_baghdad_day_and_counts_ambiguous(self):
        from datetime import datetime, timezone
        # 21:02 UTC is already the next day in Baghdad; tied to today so the setUp fixture stays settled.
        now=datetime.now(timezone.utc).replace(hour=21,minute=2,second=0,microsecond=0)
        with patch.object(core,"clock",return_value=now):
            self.connect("buffer")
            spec=VERTICAL_VIDEO
            with patch.object(social.shutil,"which",return_value="ffprobe"), \
                 patch.object(social.subprocess,"run",return_value=SimpleNamespace(stdout=json.dumps(spec))):
                ident=self.prepare("buffer")
                with self.store.open() as db,core.atomic(db):
                    for index in range(7):
                        key="existing-"+str(index)
                        due=core.stamp(now if index<6 else now-timedelta(minutes=4))
                        db.execute("INSERT INTO social_events VALUES(?,?,?,?)",
                                   (key,"verified_result","{}",core.stamp()))
                        db.execute("INSERT INTO social_posts "
                                   "(id,event,platform,language,campaign,caption,hashtags,fingerprint,due,state,attempts,created,updated) "
                                   "VALUES(?,?,'buffer','en','','other','[]',?,?,'ambiguous',1,?,?)",
                                   (key,key,key,due,core.stamp(),core.stamp()))
                with self.assertRaisesRegex(core.Issue,"daily publication limit"):
                    self.dispatch(ident)
                with self.store.open() as db,core.atomic(db):
                    db.execute("UPDATE social_posts SET attempts=0 WHERE id='existing-0'")
                self.assertEqual(self.dispatch(ident)["state"],"submitted")

    def test_ambiguous_refuses_retry_and_can_reconcile(self):
        self.connect("facebook")
        ident=self.prepare("facebook")
        self.backend.fail=social_provider.DeliveryError("unknown submission")
        self.assertEqual(self.dispatch(ident)["state"],"ambiguous")
        with self.assertRaisesRegex(core.Issue,"Reconcile"):
            self.dispatch(ident)
        self.assertEqual(self.backend.calls.count(("publish","facebook")),1)
        self.assertEqual(social.reconcile(self.store,{"id":ident,"provider_id":"confirmed-id","confirm":True},
                                          "owner",backend=self.backend)["state"],"published")

    def test_disabled_policy_missing_data_and_empty_analytics(self):
        with self.assertRaisesRegex(core.Issue,"verified"):
            self.action("draft",{"fixture":"123457","platform":"facebook","language":"en","due":core.stamp()})
        ident=self.prepare("facebook",schedule=False)
        with self.assertRaisesRegex(core.Issue,"policy"):
            self.action("schedule",{"id":ident})
        self.assertEqual(social.metrics_refresh(self.store,{"platform":"facebook"},"owner",backend=self.backend)["status"],"unavailable")
        self.assertEqual(self.backend.calls,[])
        with self.assertRaisesRegex(core.Issue,"missing"):
            social.connection(self.store,{"platform":"facebook"},"owner",backend=self.backend)

    def test_mock_buffer_http_shape_and_no_writes_for_connection(self):
        calls=[]
        def gql(key,q):
            calls.append(q)
            if "organizations" in q:
                return {"account":{"organizations":[{"id":"123","name":"Mock"}]}}
            if "channels" in q:
                return {"channels":[{"id":"456","name":"Test TikTok","service":"TikTok"}]}
            if "createPost" in q:
                return {"createPost":{"post":{"id":"abc"}}}
            return {"post":{"id":"abc","channelId":"456","status":"scheduled","text":"test caption"}}
        due=core.stamp(core.clock()+timedelta(minutes=5))
        with patch.object(social_provider,"gql",side_effect=gql):
            account=social_provider.inspect("buffer",None,None,"mock")
            self.assertEqual(account["account"],"456")
            self.assertEqual(account["publishing"],"unverified")
            self.assertTrue(all("mutation" not in query for query in calls))
            post=social_provider.publish("buffer","456","mock",{"due":due,"caption":"test caption",
                         "media":{"buffer_asset":"some-asset"}},"https://test.invalid")
            self.assertEqual(post["id"],"abc")
            self.assertIn("customScheduled",calls[-1])
            self.assertEqual(social_provider.verify("buffer","456","mock","abc","test caption"),"submitted")

    def test_restart_recovery_never_blindly_retries_and_headquarters_real_states(self):
        self.connect("facebook")
        ident=self.prepare("facebook")
        old=core.stamp(core.clock()-timedelta(minutes=6))
        with self.store.open() as db,core.atomic(db):
            db.execute("UPDATE social_posts SET state='publishing',updated=? WHERE id=?",(old,ident))
            social.recover(db)
            self.assertEqual(social.post_row(db,ident)["state"],"ambiguous")
            db.execute("UPDATE roles SET enabled=0 WHERE id='CTO'")
            before=core.create_task(db,{"role":"QA","title":"Actual review","objective":"Check source"},"owner")
            db.execute("UPDATE tasks SET state='running' WHERE id=?",(before,))
            snapshot=headquarters.snapshot(db)
            offices={x["role"]:x for x in snapshot["offices"]}
            self.assertEqual(offices["QA"]["phase"],"reviewing")
            self.assertEqual(offices["CTO"]["phase"],"disabled")
            self.assertEqual(offices["COO"]["phase"],"error")

    def test_meta_identity_permission_read_does_not_infer_publish(self):
        calls=[]
        def meta(secret,path,params=None,body=None):
            calls.append((path,body))
            if path=="/me":
                return {"id":"123","name":"Mock Meta","category":"Sports"}
            return {"data":[{"permission":"pages_read_engagement","status":"granted"}]}
        with patch.object(social_provider,"graph",side_effect=meta):
            result=social_provider.inspect("facebook","123",None,"mock")
            self.assertEqual(result["identity"],"verified")
            self.assertEqual(result["publishing"],"unverified")
            self.assertTrue(all(body is None for _,body in calls))
            with self.assertRaises(social_provider.DeliveryError):
                social_provider.inspect("facebook","different",None,"mock")
