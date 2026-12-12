"""Isolated V3 release-path and recovery coverage."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import hashlib
import os
import shutil
import sqlite3

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

import analysis_release
import championships
import community
import match_discussion
import seo
from corporate import core, creative_photos


class V3ReleaseTests(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.site=self.root/"site.sqlite"
        self.now=datetime(2026,12,12,tzinfo=timezone.utc)
        with closing(self.db()) as c,c:
            c.executescript(community.SCHEMA)
            c.execute("CREATE TABLE users(id INTEGER,created TEXT,premium_until TEXT)")
            c.execute("INSERT INTO users VALUES(1,'2025-01-01','2026-12-22T00:00:00+00:00')")

    def db(self):
        c=sqlite3.connect(self.site,timeout=5)
        c.row_factory=sqlite3.Row
        c.create_function("fan_score",4,community.points,deterministic=True)
        return c

    def article(self,c,lang,slug,access="free"):
        c.execute("INSERT INTO football_analysis VALUES(?,?,?,?,?,?,?,?,?,?)",
                  (slug,lang,"123","pre",access,"Reviewed <title>","Fixture evidence & analysis","[]",2,self.now.isoformat()))
        c.execute("INSERT INTO football_analysis_reviews VALUES(?,?,?,?,1)",(lang,slug,3,self.now.isoformat()))

    def test_release_surfaces_are_off_and_never_include_premium(self):
        with closing(self.db()) as c,c:
            self.article(c,"en","english")
            self.article(c,"ar","arabic")
            self.article(c,"en","private","premium")
            for lang,slug in (("en","english"),("ar","arabic")):
                analysis_release.approve(c,lang,slug,"test-group",4,self.now)
            with self.assertRaises(HTTPException):
                analysis_release.approve(c,"en","private","private-group",4,self.now)
        app=FastAPI()
        analysis_release.install(app,self.db,lambda:({},None),lambda:self.now,lambda:"https://test.invalid")
        client=TestClient(app)
        with patch.dict(os.environ,{"YALLA90_V3_ANALYSIS_RELEASE":"0"}):
            self.assertEqual(client.get("/analysis/english").status_code,404)
            with closing(self.db()) as c:
                self.assertEqual(analysis_release.sitemap_groups(c),())
        with patch.dict(os.environ,{"YALLA90_V3_ANALYSIS_RELEASE":"1","SEO_NOINDEX":"1"}):
            arabic=client.get("/lang/ar/analysis/arabic")
            self.assertEqual(arabic.status_code,200)
            self.assertIn('dir="rtl"',arabic.text)
            self.assertIn('hreflang="en"',arabic.text)
            self.assertIn("Reviewed &lt;title&gt;",arabic.text)
            self.assertIn('name="robots" content="noindex,nofollow"',arabic.text)
            self.assertEqual(client.get("/analysis/private").status_code,404)
            with closing(self.db()) as c:
                xml=seo.sitemap("https://test.invalid",None,False,analysis_release.sitemap_groups(c))
                self.assertIn(b"/lang/ar/analysis/arabic",xml)
                self.assertNotIn(b"/analysis/private",xml)
                self.assertEqual(analysis_release.daily_queue(c,"2026-12-12","ar")["remaining"],1)

    def test_daily_performance_counts_correct_and_incorrect_without_backfills(self):
        def past(ident,score,**extra):
            return dict(id=ident,kickoff="2026-12-11T15:00:00+00:00",score=score,hg=2,ag=1,
                        settlement={"kickoff":"2026-12-11T15:00:00+00:00","status":"FT","score":[2,1]},**extra)
        result=analysis_release.performance({"past":[past(1,"2-1"),past(2,"1-1"),past(4,"2-1",bf=True)]},
                                            self.now,"2026-12-11")
        self.assertEqual(result,{"evaluated":2,"correct":1,"incorrect":1,"excluded":1,"accuracy":50.0})

    def test_two_reviewers_stage_weekly_extension_and_duplicate_changes_nothing(self):
        start=self.now-timedelta(days=7)
        kick=self.now-timedelta(days=2)
        with closing(self.db()) as c,c:
            c.execute("INSERT INTO fan_picks(fixture,user_id,account_created,home,away,submitted) VALUES('123',1,'2025-01-01',2,1,?)",(start.isoformat(),))
            c.execute("INSERT INTO fan_results VALUES('123',1,?,?,2,1,0,'regulation-v1')",
                      (kick.isoformat(),kick.isoformat()))
            c.execute("INSERT INTO fan_points VALUES('123',1,1,'2025-01-01',5,5)")
            _,fingerprint,days=championships.proposal(c,"week",start,self.now,self.now)
            self.assertEqual(days,7)
            def finalize(reviewer):
                return championships.finalize(c,"week",start,self.now,self.now,reviewer,fingerprint,
                                             fraud_checked=True,eligibility_checked=True)
            self.assertEqual(finalize(2)["status"],"awaiting_independent_review")
            self.assertEqual(finalize(2)["status"],"awaiting_independent_review")
            self.assertEqual(finalize(3)["status"],"staged")
            self.assertFalse(finalize(3)["granted"])
            self.assertEqual(c.execute("SELECT projected_until FROM fan_reward_proposals").fetchone()[0],
                             "2026-12-29T00:00:00+00:00")
            self.assertEqual(c.execute("SELECT premium_until FROM users").fetchone()[0],"2026-12-22T00:00:00+00:00")
        with closing(self.db()) as c,c:
            evidence={"fixture":{"status":{"short":"CANC"}}}
            community.settle(c,{"id":"123"},0,self.now,lambda m,n:(evidence,self.now,kick))
            self.assertEqual(c.execute("SELECT status FROM fan_reward_proposals").fetchone()[0],"superseded")
            self.assertEqual(c.execute("SELECT COUNT(*) FROM fan_championships").fetchone()[0],0)

    def test_moderation_decisions_and_unreviewed_draft(self):
        policy={"languages":{lang:["very bad phrase"] for lang in seo.LANGUAGES},
                "transliterations":["ramz oboor"],"exceptions":["very bad phase of play"]}
        self.assertEqual(match_discussion.moderation_decision("A very bad phase of play",policy)[1],"safe")
        self.assertEqual(match_discussion.moderation_decision("v3ry b.a.d phr4se",policy)[1],"hold")
        self.assertEqual(match_discussion.moderation_decision("ramz oboor",policy)[1],"hold")
        with self.assertRaises(HTTPException):
            match_discussion.moderation_decision("very bad phrase",policy)
        draft=Path(__file__).resolve().parents[1]/"docs"/"YALLA90-V3-CHAT-POLICY-DRAFT.json"
        with patch.dict(os.environ,{"YALLA90_V3_TEST_CHAT_POLICY":str(draft)}):
            with self.assertRaises(HTTPException):
                match_discussion.reviewed_policy()

    def test_instagram_mapping_requires_evidence_and_supports_revocation(self):
        fields={"kind":"clubs","id":"123","username":"club.example",
                "profile":"https://www.instagram.com/club.example/","evidence":"https://example.test/social"}
        store=core.Store(self.root/"corporate.sqlite")
        with patch.dict(os.environ,{"CORPORATE_CREATIVE_PHOTO_HOSTS":"example.test"}),store.open() as c,core.atomic(c):
            with self.assertRaises(core.Issue):
                creative_photos.review_instagram_mapping({"entries":[fields],"owner_verified":False})
            params=creative_photos.review_instagram_mapping({"entries":[fields],"owner_verified":True})
            core.audit(c,"owner",creative_photos.INSTAGRAM_MAPPING_ACTION,core.encode(params["entries"][0]))
            self.assertEqual(creative_photos.instagram_accounts({"club_id":"123"},c),["club.example"])
            core.audit(c,"owner",creative_photos.INSTAGRAM_MAPPING_ACTION,core.encode({**params["entries"][0],"verified":False}))
            self.assertEqual(creative_photos.instagram_accounts({"club_id":"123"},c),[])

    def test_corporate_database_and_private_asset_restore(self):
        store=core.Store(self.root/"corporate.sqlite")
        asset=self.root/"private-media.txt"
        asset.write_bytes(b"authorized synthetic media fixture")
        backup=self.root/"restore"
        backup.mkdir()
        with store.open() as c,core.atomic(c):
            core.audit(c,"owner","isolated-backup-test","private")
        with store.open() as source,closing(sqlite3.connect(backup/"corporate.sqlite")) as restored:
            source.backup(restored)
            self.assertEqual(restored.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            self.assertEqual(restored.execute("SELECT subject FROM audit WHERE action='isolated-backup-test'").fetchone()[0],"private")
        restored_asset=backup/asset.name
        shutil.copyfile(asset,restored_asset)
        self.assertEqual(hashlib.sha256(asset.read_bytes()).digest(),hashlib.sha256(restored_asset.read_bytes()).digest())
