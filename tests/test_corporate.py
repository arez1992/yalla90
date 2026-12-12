from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from threading import Event

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

import server
from corporate import core, data, providers, router


class CorporateTests(unittest.TestCase):
    def setUp(self):
        self.scratch=tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.root=Path(self.scratch.name)
        self.env=patch.dict(os.environ,{"CORPORATE_ENCRYPTION_KEY":Fernet.generate_key().decode(),
                                     "DISABLE_SCHEDULER":"1","DISABLE_GEO":"1","DISABLE_LIVE":"1",
                                     "ENABLE_MATCH_DATA":"0","CORPORATE_SCHEDULER":"0","CORPORATE_PAID_AI":"0",
                                     "CORPORATE_PROVIDER_CONNECTIVITY":"0"})
        self.env.start()
        self.addCleanup(self.env.stop)
        config=patch.multiple(server,DB_PATH=str(self.root/"site.db"),SECRET_KEY="corporate-mock-integration-isolated-only",
                             ADMIN_EMAIL="owner@example.test",PUBLIC_URL="https://test.invalid")
        config.start()
        self.addCleanup(config.stop)
        self.client=TestClient(server.app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__,None,None,None)
        with closing(server.db()) as db, db:
            for i,email,admin in ((1,"owner@example.test",1),(2,"admin@example.test",1),(3,"user@example.test",0)):
                db.execute("INSERT INTO users(id,email,pw,created,is_admin) VALUES(?,?,?,?,?)",
                           (i,email,"unused",core.stamp(),admin))
        self.auth={"Authorization":"Bearer "+server.make_token(1)}
        self.path="/api/admin/corporate"
        self.csrf=self.client.get(self.path,headers=self.auth).json()["csrf"]
        self.store=core.Store(self.root/"corporate-v1.sqlite")
        self.fixture=data.read(server.DB_PATH,self.root)

    def request(self,operation,params,status=200):
        res=self.client.post(f"{self.path}/{operation}",json=params,
                             headers={**self.auth,"X-Corporate-CSRF":self.csrf,"Origin":"https://test.invalid"})
        self.assertEqual(res.status_code,status,res.text)
        return res.json()

    def snapshot(self):
        return self.client.get(self.path,headers=self.auth).json()

    def approve(self,key):
        row=next(a for a in self.snapshot()["approvals"] if a["id"]==key)
        self.request("approve",{"id":key,"fingerprint":row["fingerprint"],"verdict":"approve"})

    def test_permissions_csrf_encryption_rotation_and_mock_connectivity(self):
        self.assertEqual(self.client.get(self.path).status_code,401)
        for person in (2,3):
            self.assertEqual(self.client.get(self.path,headers={"Authorization":"Bearer "+server.make_token(person)}).status_code,403)
        self.assertEqual(self.client.post(self.path+"/settings",json={"stop":True},headers=self.auth).status_code,403)
        self.assertEqual(self.client.post(self.path+"/settings",json={"stop":True},headers={
            **self.auth,"X-Corporate-CSRF":self.csrf,"Origin":"https://other.invalid"}).status_code,403)
        key="synthetic-private-key-test-1234567890"
        self.request("credentials",{"provider":"openai","key":key,"confirm":True})
        self.assertNotIn(key,self.store.filename.read_bytes().decode(errors="ignore"))
        self.assertNotIn(key,str(self.snapshot()))
        self.request("test-provider",{"provider":"openai"},409)
        with patch.dict(os.environ,{"CORPORATE_PROVIDER_CONNECTIVITY":"1"}), patch.object(providers,"test") as verify:
            self.assertEqual(self.request("test-provider",{"provider":"openai"})["status"],"connected")
            verify.assert_called_once_with("openai",key)
        self.request("credentials",{"provider":"openai","remove":True,"confirm":True})
        self.assertFalse(next(p for p in self.snapshot()["providers"] if p["name"]=="openai")["configured"])
        with patch.dict(os.environ,{"CORPORATE_ENCRYPTION_KEY":""}):
            self.request("credentials",{"provider":"gemini","key":key,"confirm":True},503)

    def test_model_failure_does_not_disconnect_other_verified_models(self):
        key="synthetic-private-key-test-1234567890"
        for provider,model_id in (("openai","test-mini"),("gemini","gemini-2.5-flash-lite")):
            with self.subTest(provider=provider):
                self.request("credentials",{"provider":provider,"key":key,"confirm":True})
                model=self.request("model",{"provider":provider,"model_id":model_id,"tier":"economy"})["id"]
                with self.store.open() as db,core.atomic(db):
                    db.execute("UPDATE providers SET status='connected' WHERE name=?",(provider,))
                    cipher=db.execute("SELECT ciphertext FROM providers WHERE name=?",(provider,)).fetchone()[0]
                    db.execute("INSERT INTO model_connection VALUES(?,?,?)",(model,core.digest(cipher),core.stamp()))
                with patch.dict(os.environ,{"CORPORATE_PROVIDER_CONNECTIVITY":"1"}), \
                     patch.object(providers,"verify_model",side_effect=providers.ProviderError("model unavailable")):
                    self.assertEqual(self.request("test-provider",{"provider":provider,"model":model})["status"],"failed")
                snapshot=self.snapshot()
                account=next(p for p in snapshot["providers"] if p["name"]==provider)
                self.assertEqual(account["status"],"connected")
                self.assertIsNone(next(m for m in snapshot["models"] if m["id"]==model)["account_verified_at"])

    def test_all_departments_deduplication_and_versioned_memory(self):
        for role in core.ROLE:
            payload={"role":role,"title":"Verified report","objective":"پێشکەشکردنی ڕاپۆرت"}
            task=self.request("command",payload)["id"]
            self.assertEqual(self.request("task",payload)["id"],task)
            self.assertEqual(self.request("execute",{"id":task})["state"],"completed")
            self.request("execute",{"id":task},409)
        self.assertEqual(self.snapshot()["counts"]["completed"],12)
        row={"kind":"directive","title":"Priority","body":"Private objective","role":"CEO"}
        ident=self.request("memory",row)["id"]
        self.request("memory",{**row,"id":ident,"version":1,"body":"Updated"})
        self.request("memory",{**row,"id":ident,"version":1},409)
        self.request("task",{"role":"CEO","title":"Depth","objective":"Scope","depth":3},400)
        filtered=self.client.get(self.path+"?role=CEO&q=updated",headers=self.auth).json()
        self.assertEqual([x["version"] for x in filtered["memory"]],[2])

    def test_budget_increase_exact_approval_and_emergency_stop(self):
        approval=self.request("settings",{"monthly":16_000_000})["approval"]
        self.assertEqual(self.snapshot()["settings"]["monthly"],15_000_000)
        self.request("approve",{"id":approval,"fingerprint":"different","verdict":"approve"},409)
        self.approve(approval)
        self.request("apply-approval",{"id":approval})
        self.request("apply-approval",{"id":approval},409)
        self.assertEqual(self.snapshot()["settings"]["monthly"],16_000_000)
        self.request("settings",{"stop":True})
        task=self.request("task",{"role":"COO","title":"Local","objective":"Owner review"})["id"]
        self.request("execute",{"id":task},409)

    def route(self,provider="openai",limit=100000, **overrides):
        now=core.clock()
        model_id=overrides.get("model_id", "test-mini" if provider=="openai" else "gemini-2.5-flash-lite")
        model=router.model_config({"provider":provider,"tier":"standard","model_id":model_id,
             "enabled":True,"availability":"available","verified_at":core.stamp(now),
             "pricing_source":"https://openai.com/api/pricing/" if provider=="openai" else "https://ai.google.dev/gemini-api/docs/pricing",
             "input_rate":1000,"cached_rate":500,"output_rate":2000,"thinking_rate":2000,**overrides})
        encrypted=providers.encrypt("mock-provider-key-12345")
        key=f"{provider}:{model_id}"
        with self.store.open() as db,core.atomic(db):
            db.execute("INSERT INTO models VALUES(?,?,?)",(key,provider,core.encode(model)))
            db.execute("INSERT INTO model_connection VALUES(?,?,?)",(key,core.digest(encrypted),core.stamp(now)))
            db.execute("UPDATE providers SET ciphertext=?,enabled=1,status='connected' WHERE name=?",(encrypted,provider))
            db.execute("UPDATE roles SET model=? WHERE id='CEO'",(key,))
            db.executemany("UPDATE settings SET value=? WHERE name=?",
                ((core.encode(v),k) for k,v in {"enabled":True,"confirmed":True,"daily":limit}.items()))
        return model

    def paid_job(self,title):
        task=self.request("task",{"role":"CEO","title":title,"objective":"Private Bearerless objective","mode":"assisted"})["id"]
        request=self.request("execute",{"id":task})
        self.assertEqual(request["state"],"waiting for approval")
        self.approve(request["approval"])
        return task,request["approval"]

    def test_mock_ledger_cache_and_activation(self):
        self.route()
        task,approval=self.paid_job("Mock")
        self.request("execute",{"id":task,"approval":approval},409)
        def mock(provider,key,model,prompt):
            self.assertEqual(provider,"openai")
            self.assertNotIn("Bearerless",prompt)
            return '{"action":"Review evidence","risk":"Verify sources"}',dict(input=70,cached=20,output=30,thinking=0)
        with patch.dict(os.environ,{"CORPORATE_PAID_AI":"1"}):
            out=router.execute(self.store,task,self.fixture,"1",approval=approval,transport=mock)
        self.assertEqual(out["state"],"completed")
        self.assertEqual(self.snapshot()["usage"][0]["actual"],120)
        ident=self.request("task",{"role":"CEO","title":"Second report","objective":"Different text","mode":"assisted"})["id"]
        self.assertTrue(self.request("execute",{"id":ident})["cached"])

    def test_concurrent_budget_and_uncertain_failure(self):
        self.route("gemini",5000)
        first,second=self.paid_job("First"),self.paid_job("Second")
        ready,released=Event(),Event()
        def blocked(provider,key,model,prompt):
            self.assertEqual(provider,"gemini")
            ready.set()
            released.wait(5)
            raise providers.ProviderError("fake transport failure")
        with patch.dict(os.environ,{"CORPORATE_PAID_AI":"1"}), ThreadPoolExecutor(2) as pool:
            execute=lambda task:router.execute(self.store,task[0],self.fixture,"1",approval=task[1],transport=blocked)
            outstanding=pool.submit(execute,first)
            try:
                self.assertTrue(ready.wait(4))
                self.assertEqual(execute(second)["state"],"deferred by budget")
            finally:
                released.set()
            self.assertEqual(outstanding.result()["state"],"failed")
        ledger=self.snapshot()["usage"]
        self.assertEqual((len(ledger),ledger[0]["status"]),(1,"uncertain"))
        self.assertIsNone(ledger[0]["actual"])

    def test_human_only_proposal_never_executes_external_action(self):
        task=self.request("task",{"role":"CFO","title":"Proposal","objective":"Review refund evidence"})["id"]
        proposal=self.request("proposal",{"id":task,"category":"refund","action":"Review potential refund",
             "justification":"Owner decision required","benefit":"Resolve discrepancy","risk":"Unverified charge",
             "evidence":"Internal reference","cost":9000})["approval"]
        self.approve(proposal)
        self.request("apply-approval",{"id":proposal},400)
        self.assertEqual(self.snapshot()["approvals"][0]["status"],"approved")

    def test_mocked_provider_http_contracts(self):
        fixture={"candidates":[{"content":{"parts":[{"text":"{}"}]}}],
                 "usageMetadata":{"promptTokenCount":20,"candidatesTokenCount":5,"thoughtsTokenCount":2}}
        with patch.object(providers,"call",return_value=fixture) as requested:
            _,usage=providers.generate("gemini","mock",{"model_id":"gemini-2.5-flash-lite",
                                                        "output_limit":30,"thinking_limit":4},"safe")
            self.assertEqual(usage["output"],7)
            self.assertEqual(requested.call_args.args[3]["generationConfig"]["maxOutputTokens"],26)
        with patch.object(providers,"call",side_effect=providers.ProviderError("authentication rejected")):
            with self.assertRaises(providers.ProviderError):
                providers.test("openai","mock")
        with patch.object(providers,"call",return_value={"id":"test-mini"}) as request:
            providers.verify_model("openai","mock","test-mini")
            request.assert_called_once_with("openai","mock","/models/test-mini")

    def mini_route(self):
        return self.route(limit=1_000_000, model_id="gpt-5-mini", context_limit=8192,
                          input_limit=3000, output_limit=2000, thinking_limit=2000,
                          capabilities=["text","json","reasoning"], input_rate=250, cached_rate=25,
                          output_rate=2000, thinking_rate=2000)

    def test_openai_usage_survives_incomplete_and_invalid_output(self):
        self.mini_route()
        usage={"input_tokens":1000,"input_tokens_details":{"cached_tokens":200},"output_tokens":500,
               "output_tokens_details":{"reasoning_tokens":450}}
        examples=[
            ({"status":"incomplete","incomplete_details":{"reason":"max_output_tokens"}}, "incomplete_output_limit"),
            ({"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":"invalid"}]}]},
             "output_validation_failed"),
            ({"status":"completed","output":[{"type":"message","content":[{"type":"output_text"}]}]},
             "malformed_output"),
        ]
        for index,(response,reason) in enumerate(examples):
            task,approval=self.paid_job(f"OpenAI test {index}")
            with patch.dict(os.environ,{"CORPORATE_PAID_AI":"1"}), \
                 patch.object(providers,"call",return_value={**response,"usage":usage}) as call:
                result=self.request("execute",{"id":task,"approval":approval})
            self.assertEqual(result["state"],"failed")
            payload=call.call_args.args[3]
            self.assertEqual(payload["reasoning"],{"effort":"low"})
            self.assertEqual(payload["max_output_tokens"],2000)
            self.assertFalse(payload["store"])
            row=next(r for r in self.snapshot()["usage"] if r["id"]==result["usage"])
            self.assertEqual((row["reserved"],row["actual"],row["status"],row["reason"]),(4750,1205,"failed",reason))

    def test_openai_output_and_reasoning_share_cost_and_limits(self):
        self.mini_route()
        task,approval=self.paid_job("Reasoning with valid recommendation")
        response={"status":"completed","output":[{"type":"reasoning"},
            {"type":"message","content":[{"type":"output_text","text":'{"action":"Review evidence","risk":"Verify sources"}'}]}],
            "usage":{"input_tokens":3000,"output_tokens":2000,"output_tokens_details":{"reasoning_tokens":1500}}}
        with patch.dict(os.environ,{"CORPORATE_PAID_AI":"1"}),patch.object(providers,"call",return_value=response):
            result=self.request("execute",{"id":task,"approval":approval})
        row=next(r for r in self.snapshot()["usage"] if r["id"]==result["usage"])
        self.assertEqual((result["state"],row["actual"],row["reserved"]),("completed",4750,4750))

    def test_openai_uncertain_attempt_blocks_fallback_and_keeps_reservation(self):
        from urllib.error import HTTPError, URLError
        self.mini_route()
        cases=[(URLError(TimeoutError("private-secret")),"timeout"),
               (HTTPError("https://example.test",429,"private-secret",{},None),"rate_limited")]
        for index,(error,category) in enumerate(cases):
            task,approval=self.paid_job(f"Transport failure {index}")
            with patch.dict(os.environ,{"CORPORATE_PAID_AI":"1"}), \
                 patch.object(providers,"build_opener") as opener:
                opener.return_value.open.side_effect=error
                result=self.request("execute",{"id":task,"approval":approval})
                self.request("execute",{"id":task},409)
                self.request("execute",{"id":task,"approval":approval},409)
                opener.return_value.open.assert_called_once()
            row=next(r for r in self.snapshot()["usage"] if r["id"]==result["usage"])
            self.assertEqual((row["reserved"],row["actual"],row["status"],row["reason"]),(4750,None,"uncertain",category))
            self.assertNotIn("private-secret",str(self.snapshot()))
            self.request("reconcile-usage",{"id":row["id"],"confirm":True,"reference":"Isolated billing fixture","cost":0})

    def test_openai_model_update_requires_fresh_exact_approval_and_preserves_roles(self):
        model=self.mini_route()
        task,old=self.paid_job("Approval before model update")
        proposal=self.request("model",{**model,"output_limit":1800,"thinking_limit":1800})["approval"]
        self.approve(proposal)
        self.request("apply-approval",{"id":proposal})
        self.request("apply-approval",{"id":proposal},409)
        with self.store.open() as db:
            self.assertEqual(db.execute("SELECT model FROM roles WHERE id='CEO'").fetchone()[0],"openai:gpt-5-mini")
        with patch.dict(os.environ,{"CORPORATE_PAID_AI":"1"}),patch.object(providers,"call") as call:
            self.request("execute",{"id":task,"approval":old},409)
            call.assert_not_called()
        self.assertEqual(self.request("execute",{"id":task})["estimated_max_micro_usd"],4350)

    def stage_gemini_migration(self):
        old=self.route("gemini")
        target=self.request("model",{"provider":"gemini","model_id":providers.GEMINI_FREE_MODEL,
                                     "tier":"economy","verified_at":core.stamp()})["id"]
        with patch.dict(os.environ,{"CORPORATE_PROVIDER_CONNECTIVITY":"1"}), \
             patch.object(providers,"call",return_value={"name":"models/"+providers.GEMINI_FREE_MODEL,
                          "supportedGenerationMethods":["generateContent"]}) as call:
            self.assertEqual(self.request("test-provider",{"provider":"gemini","model":target})["status"],"connected")
            call.assert_called_once_with("gemini","mock-provider-key-12345","/models/"+providers.GEMINI_FREE_MODEL)
        return old

    def test_gemini_migration_is_atomic_and_preserves_history_and_openai(self):
        self.route()
        old=self.stage_gemini_migration()
        task=self.request("task",{"role":"CEO","title":"Historic report","objective":"Private history"})["id"]
        with self.store.open() as db,core.atomic(db):
            db.execute("UPDATE roles SET model=?,fallback=?", (router.GEMINI_OLD_ID,"openai:test-mini"))
            db.execute("UPDATE roles SET fallback=? WHERE id='CEO'",(router.GEMINI_OLD_ID,))
            db.execute("INSERT INTO usage VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       ("past",task,"gemini",router.GEMINI_OLD_ID,"CEO",core.stamp(),"2026-12","2026-12-11",100,75,
                        "completed",None,None))
            db.execute("UPDATE tasks SET state='completed',result=? WHERE id=?",(core.encode({"historic":True}),task))
        before=self.snapshot()
        pending=self.request("model",old)["approval"]
        ident=self.request(router.GEMINI_MIGRATION,{})["approval"]
        self.request("apply-approval",{"id":ident},409)
        self.approve(ident)
        with self.store.open() as db,core.atomic(db):
            db.execute("UPDATE roles SET fallback=NULL WHERE id='CEO'")
        self.request("apply-approval",{"id":ident},409)
        self.assertTrue(all(r["model"]==router.GEMINI_OLD_ID for r in self.snapshot()["roles"]))
        with self.store.open() as db,core.atomic(db):
            db.execute("UPDATE roles SET fallback=? WHERE id='CEO'",(router.GEMINI_OLD_ID,))
        self.request("apply-approval",{"id":ident})
        self.request("apply-approval",{"id":ident},409)
        self.request("model",old,409)
        after=self.snapshot()
        self.assertEqual(after["usage"],before["usage"])
        self.assertEqual(after["tasks"],before["tasks"])
        self.assertEqual(after["settings"],before["settings"])
        self.assertEqual(after["providers"],before["providers"])
        self.assertTrue(all(r["model"]==router.GEMINI_NEW_ID for r in after["roles"]))
        self.assertEqual(next(r for r in after["roles"] if r["id"]=="CEO")["fallback"],router.GEMINI_NEW_ID)
        self.assertTrue(all(r["fallback"]=="openai:test-mini" for r in after["roles"] if r["id"]!="CEO"))
        self.assertEqual(next(a for a in after["approvals"] if a["id"]==pending)["status"],"superseded")
        self.assertEqual(next(m for m in after["models"] if m["id"]==router.GEMINI_OLD_ID)["availability"],"retired")
        self.assertEqual(next(m for m in after["models"] if m["provider"]=="openai"),
                         next(m for m in before["models"] if m["provider"]=="openai"))
        self.assertTrue(any(a["action"]=="gemini-model-migrated" for a in after["audit"]))

    def test_gemini_free_gate_privacy_usage_and_quota_no_fallback(self):
        from hashlib import sha256
        from urllib.error import HTTPError
        self.route()
        self.stage_gemini_migration()
        with self.store.open() as db,core.atomic(db):
            db.execute("UPDATE roles SET fallback='openai:test-mini' WHERE id='CEO'")
        ident=self.request(router.GEMINI_MIGRATION,{})["approval"]
        self.approve(ident)
        self.request("apply-approval",{"id":ident})
        success=self.paid_job("Free tier request")
        failure=self.paid_job("Quota exhaustion")
        free_env={"CORPORATE_GEMINI_FREE_EXECUTION":"1",
                  "CORPORATE_GEMINI_FREE_TIER_SHA256":sha256(b"mock-provider-key-12345").hexdigest()}
        response={"usageMetadata":{"promptTokenCount":8,"candidatesTokenCount":4,"thoughtsTokenCount":3},
                  "candidates":[{"finishReason":"STOP","content":{"parts":[
                      {"thought":True,"text":"private reasoning"},
                      {"text":'{"action":"Review a checklist","risk":"Check assumptions"}'}]}}]}
        with patch.object(providers,"call",return_value=response) as call:
            with patch.dict(os.environ,{"CORPORATE_PAID_AI":"1","CORPORATE_GEMINI_FREE_EXECUTION":"0"}):
                self.request("execute",{"id":success[0],"approval":success[1]},409)
            with patch.dict(os.environ,{"CORPORATE_GEMINI_FREE_EXECUTION":"1","CORPORATE_GEMINI_FREE_TIER_SHA256":"wrong"}):
                self.request("execute",{"id":success[0],"approval":success[1]},409)
            call.assert_not_called()
            with patch.dict(os.environ,free_env):
                result=self.request("execute",{"id":success[0],"approval":success[1]})
            self.assertEqual(result["state"],"completed")
            payload=call.call_args.args[3]
            self.assertEqual(payload["contents"],[{"parts":[{"text":providers.GEMINI_FREE_PROMPT}]}])
            self.assertEqual(payload["generationConfig"]["thinkingConfig"],{"thinkingLevel":"minimal"})
            self.assertEqual(payload["generationConfig"]["maxOutputTokens"],1000)
        row=next(r for r in self.snapshot()["usage"] if r["id"]==result["usage"])
        self.assertEqual((row["reserved"],row["actual"]),(5900,0))
        self.assertEqual((row["tokens"]["output"],row["tokens"]["thinking"],row["tokens"]["reference_micro_usd"]),(7,3,20))
        # Avoid a cache hit in this isolated test so quota handling exercises the wire adapter.
        with self.store.open() as db,core.atomic(db):
            db.execute("DELETE FROM cache")
        with patch.dict(os.environ,free_env),patch.object(providers,"build_opener") as opener:
            opener.return_value.open.side_effect=HTTPError("https://example.test",429,"private diagnostic",{},None)
            result=self.request("execute",{"id":failure[0],"approval":failure[1]})
            opener.return_value.open.assert_called_once()
        row=next(r for r in self.snapshot()["usage"] if r["id"]==result["usage"])
        self.assertEqual((row["status"],row["reason"],row["actual"]),("uncertain","quota_exhausted",None))
        self.request("reconcile-usage",{"id":row["id"],"cost":0,"reference":"Mock quota evidence","confirm":True})
        with patch.dict(os.environ,{"CORPORATE_PAID_AI":"1"}),patch.object(providers,"call") as call:
            self.request("execute",{"id":failure[0]},409)
            call.assert_not_called()

    def test_creative_departments_complete_a_held_internal_campaign(self):
        import json
        now=core.clock()
        public=self.root/"public"
        public.mkdir()
        kickoff=core.stamp(now-timedelta(days=1))
        snapshot={"matches":[],"teams":{"11":["Test Home"],"22":["Test Away"]},"past":[{
            "id":"123456","hk":"11","ak":"22","hg":2,"ag":1,"kickoff":kickoff,
            "settlement":{"kickoff":kickoff,"status":"FT","score":[2,1]},
            "premium":True,"pH":0.9999,"tip":{"private":"do-not-copy-forecast"},
        }]}
        (public/"data.json").write_text(json.dumps(snapshot))
        with self.store.open() as db,core.atomic(db):
            db.execute("INSERT INTO social_events VALUES(?,?,?,?)",
                       ("feedback-event","verified_result","{}",core.stamp()))
            db.execute("INSERT INTO social_posts "
                       "(id,event,platform,language,campaign,caption,hashtags,fingerprint,due,state,created,updated) "
                       "VALUES('feedback-post','feedback-event','facebook','en','','private-post-text','[]',"
                       "'feedback',?,'published',?,?)",(core.stamp(),core.stamp(),core.stamp()))
            db.execute("INSERT INTO social_metrics(platform,post,measured,status,metrics) VALUES(?,?,?,?,?)",
                       ("facebook","feedback-post",core.stamp(),"verified",core.encode({"views":17,"email":"private"})))
        request={"template":"Full Time","fixture":"123456","player_id":"42"}
        before=self.snapshot()["settings"]
        with patch.dict(os.environ,{"PUBLIC_DIR":str(public)}), \
             patch("match_data.read",return_value=[{"team":{"id":11},"players":[{"player":{"id":42}}]},
                                                  {"team":{"id":22},"players":[{"player":{"id":43}}]}]), \
             patch.object(providers,"call") as inference, \
             patch("corporate.social.social_provider.request") as egress:
            plan=self.request("creative-plan",request)
            repeated=self.request("creative-plan",request)
            self.assertTrue(repeated["existing"])
            self.assertEqual(plan["tasks"],repeated["tasks"])
            self.assertEqual(set(plan["tasks"]),set(core.ROLE))
            self.assertEqual(self.request("execute",{"id":plan["tasks"]["CEO"]})["state"],"waiting for data")
            preview_url=self.path+"/creative-preview/"+plan["plan"]
            self.assertEqual(self.client.get(preview_url).status_code,401)
            self.assertEqual(self.client.get(preview_url,headers=self.auth).status_code,409)
            for role in data.CREATIVE_ROUTES:
                self.assertEqual(self.request("execute",{"id":plan["tasks"][role]})["state"],"completed")
            inference.assert_not_called()
            from io import BytesIO
            from PIL import Image
            self.assertEqual(self.client.get(preview_url,headers=self.auth).status_code,409)
            staged=(Image.new("RGBA",(1300,800)),{"kind":"fresh-photo","status":"available","sha256":"fixture",
                                                   "source":"https://club.example/gallery","image_url":"https://club.example/shot.png",
                                                   "capture_date":core.stamp(),"rights":"private-review","rights_reference":"Fixture license"})
            def comparison(template,layout,fingerprint):
                return {"render_sha256":fingerprint,"reviewer":"Test reviewer"}
            with patch("corporate.creative_photos.staged_photo",return_value=staged), \
                 patch("corporate.creative.visual_comparison",side_effect=comparison):
                candidate=self.client.get(preview_url+"?candidate=true",headers=self.auth)
                self.assertEqual(candidate.status_code,200)
                self.assertEqual(candidate.headers["X-Creative-Status"],"NOT APPROVED")
                self.assertEqual(len(candidate.headers["X-Creative-Render-SHA256"]),64)
                self.assertEqual(self.client.get(preview_url+"?candidate=true&layout=motion",headers=self.auth).status_code,409)
                self.assertEqual(self.client.get(preview_url,headers=self.auth).status_code,409)
                photo=self.request("photo-candidate",{"plan":plan["plan"],"player_id":"42"})
                self.assertEqual((photo["internal_review_rights"],photo["publication_rights"]),("permitted","unverified"))
                self.assertEqual(photo["source"],"https://club.example/gallery")
                self.assertTrue(photo["image_data"])
                self.request("creative-photo-recheck",{"plan":plan["plan"]})
                for role in ("QA","CEO"):
                    self.request("execute",{"id":plan["tasks"][role]})
                preview=self.client.get(preview_url,headers=self.auth)
                self.assertEqual(preview.status_code,200)
                self.assertIn("no-store",preview.headers["Cache-Control"])
                self.assertEqual(Image.open(BytesIO(preview.content)).size,(1080,1920))
                self.assertEqual(self.client.get(preview_url+"?layout=static",headers=self.auth).status_code,409)
                vertical=self.client.get(preview_url+"?layout=vertical",headers=self.auth)
                self.assertEqual(Image.open(BytesIO(vertical.content)).size,(1080,1920))
                with patch("corporate.creative._render_plan",return_value=Image.new("RGB",(1080,1920))):
                    self.assertEqual(self.client.get(preview_url,headers=self.auth).status_code,409)
                with patch("corporate.creative.motion",return_value=b"isolated-mp4") as motion:
                    video=self.client.get(preview_url+"?layout=motion",headers=self.auth)
                    self.assertEqual((video.status_code,video.headers["content-type"]),(200,"video/mp4"))
                    self.assertEqual(Image.open(BytesIO(motion.call_args.args[0])).size,(1080,1920))
            self.assertEqual(self.client.get(preview_url,headers=self.auth).status_code,409)
            egress.assert_not_called()
        state=self.snapshot()
        tasks={row["role"]:row["result"] for row in state["tasks"]}
        self.assertEqual(tasks["CDO"]["creative"]["verified_input"]["data"]["score"],[2,1])
        self.assertEqual(tasks["CMO"]["findings"]["evidence"]["social"]["verified_post_totals"],{"facebook":{"views":17}})
        self.assertEqual(tasks["QA"]["creative"]["state"],"held")
        self.assertEqual(tasks["CEO"]["creative"]["state"],"held")
        approval=tasks["CEO"]["creative"]["owner_approval"]
        self.approve(approval)
        self.request("apply-approval",{"id":approval},400)
        self.assertEqual(state["settings"],before)
        self.assertEqual(state["usage"],[])
        for forbidden in ("do-not-copy-forecast","private-post-text","0.9999"):
            self.assertNotIn(forbidden,str(tasks))
        self.assertEqual(len([m for m in state["memory"] if "deferred roadmap" in m["title"]]),1)
        self.assertEqual(len([a for a in state["audit"] if a["action"]=="creative-handoff"]),
                         sum(len(deps) for deps,_ in data.CREATIVE_ROUTES.values())
                         +len(data.CREATIVE_ROUTES["QA"][0])+len(data.CREATIVE_ROUTES["CEO"][0]))
        self.assertEqual(self.client.post(self.path+"/creative-plan",json=request).status_code,401)

    def test_editorial_creative_plan_requires_exact_owner_approval(self):
        payload={"template":"Breaking News","source_url":"https://example.test/confirmed-club-update",
                 "headline":"Test club announces training update","detail":"Fictional source for this isolated workflow"}
        self.request("creative-editorial",{**payload,"source_url":payload["source_url"]+"?private=token"},400)
        request=self.request("creative-editorial",payload)["approval"]
        self.assertEqual(self.snapshot()["tasks"],[])
        self.request("apply-approval",{"id":request},409)
        self.approve(request)
        with patch.object(providers,"call") as provider:
            plan=self.request("apply-approval",{"id":request})
            self.request("apply-approval",{"id":request},409)
            for role in data.CREATIVE_ROUTES:
                self.request("execute",{"id":plan["tasks"][role]})
            provider.assert_not_called()
        qa=next(task for task in self.snapshot()["tasks"] if task["role"]=="QA")["result"]["creative"]
        self.assertEqual(qa["state"],"held")
        self.assertEqual(qa["verified_input"]["source"],"owner-verified editorial evidence")
        self.assertEqual(qa["verified_input"]["source_url"],payload["source_url"])

    def test_creative_match_preview_and_lineups_only_use_allowed_public_fields(self):
        import json
        public=self.root/"public"
        public.mkdir()
        now=core.clock()
        (public/"data.json").write_text(json.dumps({"teams":{"11":["Test Home"],"22":["Test Away"]},
            "matches":[{"id":"123456","hk":"11","ak":"22","kickoff":core.stamp(now+timedelta(hours=1)),
                        "tip":"private pick","odds":"excluded"}]}))
        rows=[]
        for team,shape in ((11,(4,3,3)),(22,(4,4,2))):
            entries=[{"player":{"id":team*100+line*10+col,"name":f"Test player {line}-{col}",
                        "grid":f"{line}:{col}","photo":"unauthorized image"}}
                     for line,count in enumerate((1,*shape),1) for col in range(1,count+1)]
            rows.append({"team":{"id":team},"formation":"-".join(map(str,shape)),"startXI":entries[::-1]})
        with patch.dict(os.environ,{"PUBLIC_DIR":str(public)}):
            preview=data.creative_source(self.root,"Match Preview","123456",now)
            self.assertEqual(set(preview["data"]),{"fixture","home","away","kickoff","home_id","away_id"})
            with patch("match_data.read_observed",return_value=(rows,int(now.timestamp()))):
                lineup=data.creative_source(self.root,"Starting XI","123456",now)
                self.assertEqual(len(lineup["data"]["lineups"]["home"]),11)
                from corporate import creative
                self.assertEqual(lineup["data"]["formations"],{"home":"4-3-3","away":"4-4-2"})
                for side in ("home","away"):
                    positions=creative.formation_positions(lineup["data"]["lineups"][side],lineup["data"]["formations"][side])
                    self.assertEqual(len({(x,y) for x,y,_ in positions}),11)
                self.assertNotIn("unauthorized image",str(lineup))
            with patch("match_data.read_observed",return_value=(rows,int(now.timestamp())-1801)):
                self.assertEqual(data.creative_source(self.root,"Starting XI","123456",now)["status"],"unavailable")

    def test_creative_cached_table_is_scoped_and_never_invents_unavailable_scorers(self):
        table=[{"league":{"id":39,"season":2026,"standings":[[
            {"rank":1,"team":{"id":101,"name":"Test United","logo":"unlicensed"},"points":32,
             "all":{"played":13,"win":10,"draw":2,"lose":1},"goalsDiff":17}
        ]]}}]
        now=core.clock()
        with patch("match_data.read_observed",return_value=(table,int(now.timestamp()))) as read:
            result=data.creative_source(self.root,"League Table","",now,"39",2026)
            self.assertEqual(result["data"]["rows"],[[{"rank":1,"team":"Test United","team_id":101,"p":13,"w":10,"d":2,"l":1,"gd":17,"points":32}]])
            self.assertEqual(data.creative_source(self.root,"League Table","",now,"40",2026)["status"],"unavailable")
            read.assert_called_with("standings",{"league":"40","season":2026})
        with patch("match_data.read_observed",return_value=(None,None)):
            self.assertEqual(data.creative_source(self.root,"Top Scorers","",now,"39",2026)["status"],"unavailable")

    def test_locked_masters_and_authorized_assets_are_fail_closed(self):
        from corporate import creative
        from PIL import Image
        from hashlib import sha256
        import json
        self.assertEqual(len(creative.MASTERS),8)
        for (category,layout),(filename,_,_) in creative.MASTERS.items():
            self.assertEqual(creative.render(category,None,layout).size,creative.FORMATS[layout])
        with self.assertRaises(core.Issue):
            creative.render("Daily Model Performance",None,"vertical")
        assets=self.root/"vetted-assets"
        assets.mkdir()
        photo=assets/"sample.png"
        Image.new("RGBA",(100,100),(0,255,30,255)).save(photo)
        entry={"file":photo.name,"approved":True,"rights_reference":"test agreement","sha256":sha256(photo.read_bytes()).hexdigest()}
        manifest=assets/"manifest.json"
        with patch.dict(os.environ,{"CORPORATE_CREATIVE_ASSETS":str(assets)}):
            manifest.write_text(json.dumps({"players":{"88":entry}}))
            self.assertIsNotNone(creative.authorized_asset("players",88,(40,40)))
            self.assertIsNone(creative.authorized_asset("clubs",88,(40,40)))
            manifest.write_text(json.dumps({"players":{"88":{**entry,"sha256":"wrong"}}}))
            self.assertIsNone(creative.authorized_asset("players",88,(40,40)))

    def test_creative_logo_zones_clear_original_decorations_and_banners_center_ink(self):
        from PIL import Image, ImageDraw
        from corporate import creative
        self.assertEqual(len({zone[2] for zone in creative.LOGO_ZONES.values()}),8)
        for (category,_),(name,_,_) in creative.MASTERS.items():
            with self.subTest(template=name):
                x,y,w=creative.LOGO_ZONES[name]
                logo=creative.logo_layer(w)
                self.assertLessEqual(abs(logo.height-w*234/800),0.5)
                pad=20
                area=(round(x-logo.width/2)-pad,round(y-logo.height/2)-pad,
                      round(x-logo.width/2)+logo.width+pad,round(y-logo.height/2)+logo.height+pad)
                pixels=creative.master(name).crop(area).get_flattened_data()
                self.assertTrue(all(max(r,g,b)<=110 and not (g>55 and g>r+13 and g>b+24)
                                    for r,g,b in pixels))
                left,top,right,bottom,size=creative.BANNERS[name]
                layer=Image.new("L",creative.master(name).size)
                creative.fitted_text(ImageDraw.Draw(layer),category.upper(),(left,top,right,bottom),
                                     size=size,minimum=40,fill=255)
                box=layer.getbbox()
                self.assertLessEqual(abs(box[0]+box[2]-left-right),6)
                self.assertLessEqual(abs(box[1]+box[3]-top-bottom),6)

    def test_provider_creative_assets_cache_and_pin_private_rights(self):
        from io import BytesIO
        from PIL import Image
        from corporate import creative_media

        png=BytesIO()
        pixels=Image.new("RGBA",(100,50),(120,100,70,255))
        pixels.putpixel((0,0),(0,0,0,0))
        pixels.save(png,"PNG")
        with patch.dict(os.environ,{"CORPORATE_CREATIVE_CACHE":str(self.root/"art")}), \
                patch.object(creative_media,"download",return_value=png.getvalue()) as fetch, \
                patch.object(creative_media.shutil,"disk_usage") as disk:
            disk.return_value.free=1024**3
            assets=creative_media.PreviewAssets(fetch=True)
            image=assets.resolve("clubs",42,(40,40))
            self.assertEqual((image.size,image.mode),((40,20),"RGBA"))
            self.assertIsNone(assets.resolve("clubs","../42",(40,40)))
            self.assertEqual(assets.records["teams/42"]["rights"],"unverified")
            self.assertEqual(fetch.call_args.args[0],"https://media.api-sports.io/football/teams/42.png")
            self.assertIsNotNone(creative_media.PreviewAssets(fetch=True).resolve("clubs",42,(40,40)))
            reader=creative_media.PreviewAssets(reviewed=assets.records)
            self.assertIsNotNone(reader.resolve("clubs",42,(40,40)))
            self.assertIsNone(creative_media.PreviewAssets(reviewed={}).resolve("clubs",42,(40,40)))
            (self.root/"art"/"teams-42.png").write_bytes(b"not a PNG")
            self.assertIsNone(creative_media.PreviewAssets(reviewed=assets.records).resolve("clubs",42,(40,40)))
            fetch.assert_called_once()
            fetch.return_value=b"invalid response"
            self.assertIsNone(assets.resolve("leagues",39,(40,40)))
            self.assertEqual(assets.records["leagues/39"]["status"],"unavailable")

    def test_creative_long_labels_wrap_or_abbreviate_inside_approved_bounds(self):
        from PIL import Image, ImageDraw
        from corporate import creative
        box=(100,20,231,75)
        for label in ("L. Cruz","Alexander Montgomery-Silva","NorthumberlandInternationalFootballClub"):
            layer=Image.new("L",(350,100))
            creative.fitted_text(ImageDraw.Draw(layer),label,box,size=48,minimum=26,
                                 lines=2,abbreviate=True,fill=255)
            left,top,right,bottom=layer.getbbox()
            self.assertTrue(box[0]<=left<right<=box[2] and box[1]<=top<bottom<=box[3])
        with self.assertRaises(core.Issue):
            creative.fitted_text(ImageDraw.Draw(layer),"Text cannot be made this small",(0,0,3,3),
                                 size=48,minimum=26,fill=255)

    def test_v2_charter_full_day_with_collaboration(self):
        from corporate import charter
        self.assertEqual(core.ROLE["CCO"][0],"Compliance")
        overview=self.client.get(self.path,headers=self.auth).json()
        self.assertEqual({r["id"] for r in overview["roles"] if r["charter"]["duties"]},set(charter.ALL))
        self.assertEqual(overview["company_goal"],charter.GOAL)
        day=datetime(2026,12,13,tzinfo=timezone.utc)
        with self.store.open() as db,core.atomic(db):
            db.execute("UPDATE settings SET value='true' WHERE name IN ('enabled','schedule')")
        ran=[]
        for at,role,_ in charter.DAILY:
            hour,minute=map(int,at.split(":"))
            moment=day.replace(hour=hour,minute=minute)-timedelta(hours=3)+timedelta(minutes=1)
            with self.store.open() as db,core.atomic(db):
                created=core.schedule(db,moment)
            self.assertTrue(created,at)
            for task in created:
                self.assertEqual(router.execute(self.store,task,self.fixture,"scheduler",now=moment)["state"],"completed")
                ran.append((role,task))
        self.assertEqual({r for r,_ in ran},set(charter.ALL))
        with self.store.open() as db:
            reports={}
            for role,task in ran:
                reports.setdefault(role,[]).append(core.decode(db.execute("SELECT result FROM tasks WHERE id=?",(task,)).fetchone()[0]))
        final=reports["CEO"][-1]
        self.assertEqual(final["charter"]["kpi"],charter.CHARTER["CEO"]["kpi"])
        self.assertEqual(sum(item["status"]=="received" for item in final["collaboration"]),11)
        cfo=reports["CFO"][0]["collaboration"]
        self.assertTrue(all(item["status"]=="received" for item in cfo if item["role"] in ("CEO","CTO","CDO")))

    def test_scheduler_duplicate_recovery_and_injection(self):
        now=datetime(2026,12,10,5,0,tzinfo=timezone.utc)
        with self.store.open() as db,core.atomic(db):
            db.execute("UPDATE settings SET value='true' WHERE name IN ('enabled','schedule')")
            tasks=core.schedule(db,now)
            self.assertEqual(len(tasks),1)
            self.assertEqual(core.schedule(db,now),[])
            db.execute("UPDATE tasks SET state='running' WHERE id=?",(tasks[0],))
            core.recover(db,now+timedelta(minutes=6))
            self.assertEqual(db.execute("SELECT state FROM tasks WHERE id=?",(tasks[0],)).fetchone()[0],"failed")
        for raw in ('{"action":"guarantee a win","risk":"Unsafe"}','{"tool":"shell","action":"run","risk":"no"}'):
            with self.assertRaises(providers.ProviderError):
                router.validate_recommendation(raw)

    def test_financial_aggregates_has_no_pii_and_exact_expenses(self):
        now=core.clock()
        with closing(server.db()) as db,db:
            db.execute("INSERT INTO payments(order_id,user_id,plan,amount,status,credited,created,updated) VALUES(?,?,?,?,?,?,?,?)",
                ("private-stub-id",1,"month",19.95,"finished",1,core.stamp(now),core.stamp(now)))
        self.request("expense",{"title":"Fixture cost","date":now.date().isoformat(),"cents":510,"kind":"actual","reference":"test receipt"})
        task=self.request("task",{"role":"CFO","title":"Expense review","objective":"Reconcile approximately"})["id"]
        self.request("execute",{"id":task})
        output=next(t for t in self.snapshot()["tasks"] if t["id"]==task)["result"]
        self.assertEqual(output["findings"]["department"]["partial_margin_micro_usd"],14_850_000)
        self.assertNotIn("private-stub-id",str(output))
        self.assertNotIn("owner@example.test",str(output))
