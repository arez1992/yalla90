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
