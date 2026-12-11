from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from cryptography.fernet import Fernet
from PIL import Image, ImageDraw

from corporate import core, creative, creative_media, creative_photos, providers, router


class CreativePhotosTests(unittest.TestCase):
    def setUp(self):
        directory=tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root=Path(directory.name)
        self.now=datetime(2026,12,11,12,tzinfo=timezone.utc)
        patcher=patch.dict(os.environ,{
            "CORPORATE_ENCRYPTION_KEY":Fernet.generate_key().decode(),
            "CORPORATE_CREATIVE_PHOTOS":str(self.root),
            "CORPORATE_CREATIVE_PHOTO_HOSTS":"club.example,photos.club.example",
            "CORPORATE_PAID_AI":"1","CORPORATE_PHOTO_SEARCH":"1",
            "CORPORATE_GEMINI_FREE_EXECUTION":"1",
        })
        patcher.start()
        self.addCleanup(patcher.stop)

    def stage(self, **overrides):
        file=self.root/"proof.jpg"
        photo=Image.new("RGB",(1280,720),"white")
        ImageDraw.Draw(photo).rectangle((0,0,620,720),fill="black")
        photo.save(file)
        mask=Image.new("L",photo.size)
        ImageDraw.Draw(mask).ellipse((200,25,1080,700),fill=255)
        mask_file=self.root/"mask.png"
        mask.save(mask_file)
        entry={
            "mask_file":mask_file.name,"mask_sha256":sha256(mask_file.read_bytes()).hexdigest(),
            "permitted_edits":["background-removal","crop","color-grade","composite"],
            "action_photo_verified":True,"clean_mask_verified":True,
            "file":file.name,"player_id":42,"club_id":11,"fixture_id":123,"reviewed":True,
            "real_photo":True,"identity_club_kit_verified":True,"sharp_and_watermark_free":True,
            "date_evidence":"explicit_photo_caption","captured_at":core.stamp(self.now-timedelta(hours=2)),
            "source_url":"https://club.example/gallery","image_url":"https://photos.club.example/shot.jpg",
            "capture_evidence_url":"https://club.example/gallery","rights":"private-review",
            "rights_reference":"Private review test fixture","rights_until":core.stamp(self.now+timedelta(days=1)),
            "sha256":sha256(file.read_bytes()).hexdigest(),
            **overrides,
        }
        (self.root/"42-11-123.json").write_text(json.dumps(entry))

    def test_fresh_photo_checks_identity_scope_capture_rights_and_bytes(self):
        kickoff=core.stamp(self.now-timedelta(hours=3))
        self.stage()
        image,record=creative_photos.staged_photo(42,11,123,self.now,kickoff)
        self.assertEqual(record["dimensions"],[1280,720])
        self.assertEqual(image.mode,"RGBA")
        self.assertEqual(image.getpixel((0,0))[3],0)
        self.assertEqual(record["rights"],"private-review")
        self.assertIsNone(creative_photos.staged_photo(42,11,124,self.now,kickoff))
        self.assertIsNone(creative_photos.staged_photo(42,11,123,self.now,core.stamp(self.now)))
        for changes in (
            {"date_evidence":"publication_date"},
            {"date_evidence":"original_capture_metadata"},
            {"captured_at":core.stamp(self.now-timedelta(days=8))},
            {"rights_until":core.stamp(self.now)},
            {"image_url":"https://untrusted.example/shot.jpg"},
            {"image_url":"https://club.example@other.example/shot.jpg"},
            {"sha256":"0"*64},
            {"mask_sha256":"0"*64},
            {"permitted_edits":["crop","composite"]},
            {"action_photo_verified":False},
            {"clean_mask_verified":False},
            {"sharp_and_watermark_free":False},
            {"identity_club_kit_verified":False},
            {"player_id":43},
        ):
            with self.subTest(changes=changes):
                self.stage(**changes)
                self.assertIsNone(creative_photos.staged_photo(42,11,123,self.now,kickoff))

    def test_qa_readback_rejects_expired_photo_and_never_downloads_portraits(self):
        self.stage(rights_until=core.stamp(self.now+timedelta(days=10)))
        kickoff=core.stamp(self.now-timedelta(hours=3))
        with patch.object(core,"clock",return_value=self.now), patch("corporate.creative_media.download") as download:
            qa=creative_media.PreviewAssets(fetch=True)
            self.assertIsNone(qa.resolve("players",42,(64,64)))
            self.assertIsNotNone(qa.photo(42,11,123,(100,100),kickoff))
            self.assertIsNotNone(creative_media.PreviewAssets(reviewed=qa.records).photo(42,11,123,(100,100),kickoff))
            download.assert_not_called()
        with patch.object(core,"clock",return_value=self.now+timedelta(days=8)):
            self.assertIsNone(creative_media.PreviewAssets(reviewed=qa.records).photo(42,11,123,(100,100),kickoff))

    def search_fixture(self, *, verified=True):
        store=core.Store(self.root/"corporate.sqlite")
        plan_id="a"*64
        with store.open() as db, core.atomic(db):
            db.execute("UPDATE settings SET value='true' WHERE name IN ('enabled','confirmed')")
            task=core.create_task(db,{"role":"QA","title":"Photo QA","objective":"Review public art"},"owner",now=self.now)
            core.audit(db,"owner","creative-plan",core.encode({"id":plan_id,"template":"Top Scorers",
                       "source":{"status":"verified","data":{"rows":[{"player_id":42,"team_id":11,"name":"Public player"}]}},
                       "tasks":{"QA":task}}),self.now)
            for provider,name in router.PHOTO_MODELS:
                secret="mock-photo-search-key-"+provider
                if provider=="gemini":
                    os.environ["CORPORATE_GEMINI_FREE_TIER_SHA256"]=sha256(secret.encode()).hexdigest()
                ciphertext=providers.encrypt(secret)
                db.execute("UPDATE providers SET enabled=1,status='connected',ciphertext=?,monthly=15000000,daily=1000000 "
                           "WHERE name=?",(ciphertext,provider))
                model=router.model_config({"provider":provider,"model_id":name,"tier":"economy","enabled":True,
                       "verified_at":core.stamp(self.now),"availability":"available",
                       "pricing_source":"https://ai.google.dev/gemini-api/docs/pricing" if provider=="gemini"
                       else "https://developers.openai.com/api/docs/pricing",
                       "input_rate":400,"cached_rate":100,"output_rate":1600,"thinking_rate":1600},self.now)
                key=provider+":"+name
                db.execute("INSERT INTO models VALUES(?,?,?)",(key,provider,core.encode(model)))
                db.execute("INSERT INTO model_connection VALUES(?,?,?)",
                           (key,core.digest(ciphertext),core.stamp(self.now)))
                if verified:
                    receipt=router.PHOTO_SEARCH+":capability:"+core.digest([key,core.digest(ciphertext)])
                    db.execute("INSERT INTO cache VALUES(?,?,?)",
                               (receipt,"{}",core.stamp(self.now+timedelta(days=7))))
            db.execute("UPDATE roles SET monthly=15000000,daily=1000000 WHERE id='QA'")
        return store,{"plan":plan_id,"player_id":42}

    def approved_search(self, store, payload, transport):
        request=router.discover_photos(store,payload,"owner",transport=transport,now=self.now)
        key=request["approval"]
        with store.open() as db, core.atomic(db):
            fp=db.execute("SELECT fingerprint FROM approvals WHERE id=?",(key,)).fetchone()[0]
            core.decide(db,key,"approve","owner",fp,self.now)
        return router.discover_photos(store,{**payload,"approval":key},"owner",transport=transport,now=self.now)

    def test_routine_discovery_requires_real_grounded_capability_receipt(self):
        store,payload=self.search_fixture(verified=False)
        mock=Mock(return_value=(["https://unverified.example/source","https://club.example/gallery"],
                                {"input":200,"output":120,"cached":0,"thinking":0}))
        with self.assertRaisesRegex(core.Issue,"No verified photo-search"):
            router.discover_photos(store,payload,"owner",transport=mock,now=self.now)
        mock.assert_not_called()
        result=self.approved_search(store,{**payload,"verify_provider":"gemini"},mock)
        self.assertEqual(result["provider_verified"],"gemini")
        self.assertEqual(result["sources"][0],"https://club.example/gallery")
        self.assertEqual(result["candidates"][0]["publication_rights"],"unverified")
        self.assertEqual(result["candidates"][0]["capture_date_status"],"unverified")
        mock.assert_called_once()
        with store.open() as db:
            route=router.photo_search_route(db,core.config(db),{"player_id":"43"},self.now)
            self.assertEqual(route[2]["provider"],"gemini")

    def test_gemini_quota_rejection_allows_approved_openai_fallback_once(self):
        store,payload=self.search_fixture()
        gemini=Mock(side_effect=providers.ProviderError("quota",category="quota_exhausted"))
        self.assertEqual(self.approved_search(store,payload,gemini)["state"],"free quota exhausted")
        self.assertEqual(gemini.call_args.args[0],"gemini")
        openai=Mock(return_value=(["https://club.example/gallery","http://unsafe.example/","https://club.example/gallery"],
                                   {"input":9000,"output":120,"cached":0,"thinking":0}))
        result=self.approved_search(store,payload,openai)
        self.assertEqual(result["sources"],["https://club.example/gallery"])
        self.assertEqual(openai.call_args.args[0],"openai")
        self.assertEqual(router.discover_photos(store,payload,"owner",transport=openai,now=self.now),result)
        openai.assert_called_once()
        with store.open() as db:
            row=db.execute("SELECT * FROM usage WHERE provider='openai'").fetchone()
            self.assertGreater(row["reserved"],router.PHOTO_SEARCH_FEE)
            self.assertIsNone(row["actual"])

    def test_openai_photo_cap_blocks_dispatch_even_when_global_budget_has_room(self):
        store,payload=self.search_fixture()
        with patch.dict(os.environ,{"CORPORATE_GEMINI_FREE_TIER_SHA256":"not-attested"}), \
             patch.object(router,"PHOTO_MONTHLY",1):
            transport=Mock()
            with self.assertRaisesRegex(core.Issue,"OpenAI photo search monthly limit"):
                router.discover_photos(store,payload,"owner",transport=transport,now=self.now)
            transport.assert_not_called()


    def test_search_wire_enables_only_documented_search_tools(self):
        gemini={"candidates":[{"groundingMetadata":{"webSearchQueries":["football photo"],"groundingChunks":[{"web":{"uri":"https://club.example/gallery"}}]}}],
                "usageMetadata":{"promptTokenCount":120,"candidatesTokenCount":25}}
        with patch.object(providers,"call",return_value=gemini) as send:
            urls,counts=providers.search_photos("gemini","test","gemini-2.5-flash","Public football subject")
            self.assertEqual(urls,["https://club.example/gallery"])
            self.assertEqual(counts["input"],120)
            self.assertEqual(send.call_args.args[3]["tools"],[{"google_search":{}}])
        openai={"status":"completed","usage":{"input_tokens":9000,"output_tokens":25},
                "output":[{"type":"web_search_call","status":"completed"},{"type":"message","content":[
                    {"type":"output_text","text":"Public photo source","annotations":[
                        {"type":"url_citation","url":"https://club.example/gallery"}]}]}]}
        with patch.object(providers,"call",return_value=openai) as send:
            urls,_=providers.search_photos("openai","test","gpt-4.1-mini","Public football subject")
            self.assertEqual(urls,["https://club.example/gallery"])
            body=send.call_args.args[3]
            self.assertEqual((body["max_tool_calls"],body["max_output_tokens"],body["store"]),(1,256,False))

    def test_exact_reference_and_render_require_matching_visual_decision(self):
        references=self.root/"references"
        decisions=self.root/"decisions"
        references.mkdir()
        decisions.mkdir()
        key=("Breaking News","static")
        # A fixture stands in for the reviewed reference file; production pins the original bytes.
        reference=references/"reference.png"
        reference.write_bytes(b"approved reference fixture")
        digest=sha256(reference.read_bytes()).hexdigest()
        fingerprint="a"*64
        decision={"approved":True,"reference_sha256":digest,"render_sha256":fingerprint,
                  "reviewer":"QA fixture","checks":dict.fromkeys(creative.VISUAL_CHECKS,True)}
        path=decisions/(fingerprint+".json")
        with patch.dict(os.environ,{"CORPORATE_CREATIVE_VISUAL_REVIEW":str(self.root)}), \
             patch.dict(creative.APPROVED_REFERENCES,{key:(reference.name,digest)}):
            self.assertIsNone(creative.visual_comparison(*key,fingerprint))
            path.write_text(json.dumps(decision))
            self.assertEqual(creative.visual_comparison(*key,fingerprint)["reviewer"],"QA fixture")
            self.assertIsNone(creative.visual_comparison(*key,"b"*64))
            path.write_text(json.dumps({**decision,"checks":{**decision["checks"],"subject_edges":False}}))
            self.assertIsNone(creative.visual_comparison(*key,fingerprint))
            path.write_text(json.dumps(decision))
            reference.write_bytes(b"different reference")
            self.assertIsNone(creative.visual_comparison(*key,fingerprint))
