from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from corporate import buffer_draft_test as draft, core, social, social_provider


class BufferDraftTests(unittest.TestCase):
    def test_upload_uses_tus_and_requires_ready_video(self):
        from unittest.mock import MagicMock
        response=MagicMock(status=201)
        response.__enter__.return_value=response
        response.read.return_value=b'{"id":"asset-id","status":"ready","type":"video"}'
        with patch.object(social_provider,"build_opener") as opener:
            opener.return_value.open.return_value=response
            self.assertEqual(social_provider.upload_buffer_video("mock",draft.ORG,"fixture.mp4",b"x"*1024),"asset-id")
            request=opener.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url,"https://uploads.buffer.com/uploads")
            self.assertEqual(request.get_header("Tus-resumable"),"1.0.0")
            self.assertEqual(request.get_header("Upload-length"),"1024")
            self.assertEqual(request.get_method(),"POST")
            self.assertEqual(request.get_header("Upload-metadata"),
                             "filename Zml4dHVyZS5tcDQ=,organizationId NmIxMTUzNDQ3OTE1ZWJhYTJjYzIyNjE3")
            response.read.return_value=b'{"id":"asset-id","status":"processing","type":"video"}'
            with self.assertRaises(social_provider.DeliveryError):
                social_provider.upload_buffer_video("mock",draft.ORG,"fixture.mp4",b"x"*1024)

    def test_transport_sends_draft_only_and_confirms_provider_state(self):
        with patch.object(social_provider, "gql", side_effect=[
            {"createPost": {"__typename":"PostActionSuccess","post": {"id": "draft-id"}}},
            {"post": {"id": "draft-id", "channelId": draft.CHANNEL, "text": draft.CAPTION, "status": "draft",
                      "dueAt": None, "sentAt": None, "externalLink": None}},
            {"post": {"id": "draft-id", "channelId": draft.CHANNEL, "text": draft.CAPTION, "status": "scheduled"}},
        ]) as transport:
            reference = social_provider.create_buffer_draft("mock", draft.CHANNEL, draft.CAPTION, "asset-id")
            mutation = transport.call_args.args[1]
            self.assertIn("saveToDraft:true", mutation)
            self.assertIn("mode:addToQueue", mutation)
            self.assertNotIn("dueAt", mutation)
            self.assertNotIn("shareNow", mutation)
            self.assertEqual(social_provider.verify_buffer_draft("mock", draft.CHANNEL, reference, draft.CAPTION),
                             {"id": "draft-id", "status": "draft"})
            with self.assertRaises(social_provider.DeliveryError):
                social_provider.verify_buffer_draft("mock", draft.CHANNEL, reference, draft.CAPTION)

    def test_interrupted_verification_cannot_repeat_draft_mutation(self):
        with tempfile.TemporaryDirectory() as temp:
            video = Path(temp) / "test.mp4"
            video.write_bytes(b"a" * 1024)
            store = core.Store(Path(temp) / "corporate.sqlite")
            with store.open() as db, core.atomic(db):
                db.execute("UPDATE social_accounts SET account=?,organization=?,credential='mock' WHERE platform='buffer'",
                           (draft.CHANNEL, draft.ORG))
            backend = Mock()
            backend.inspect.return_value = {"account": draft.CHANNEL, "organization": draft.ORG, "identity": "verified"}
            backend.upload_buffer_video.return_value = "asset-id"
            backend.create_buffer_draft.return_value = "draft-id"
            backend.verify_buffer_draft.side_effect = social_provider.DeliveryError("timeout")
            with patch.object(social, "probe_tiktok_video", return_value=(1080, 1920, 10.0)), \
                 patch.object(draft.providers, "decrypt", return_value="mock-secret"):
                with self.assertRaises(social_provider.DeliveryError):
                    draft.run(store, video, backend=backend)
                with self.assertRaisesRegex(core.Issue, "already reserved"):
                    draft.run(store, video, backend=backend)
            backend.create_buffer_draft.assert_called_once()
            with store.open() as db:
                self.assertEqual(db.execute("SELECT subject FROM audit WHERE action='buffer-draft-reference'").fetchone()[0],
                                 "draft-id")

    def test_upload_failure_is_audited_and_legacy_search_cannot_reopen_attempt(self):
        from urllib.error import HTTPError
        with patch.object(social_provider,"build_opener") as opener:
            opener.return_value.open.side_effect=HTTPError("https://uploads.buffer.com/uploads",403,
                                                          "private remote details",{},None)
            with self.assertRaises(social_provider.DeliveryError) as rejection:
                social_provider.upload_buffer_video("mock",draft.ORG,"fixture.mp4",b"x"*1024)
            self.assertEqual(rejection.exception.code,"permission")
            self.assertNotIn("private",str(rejection.exception))
        with tempfile.TemporaryDirectory() as temp:
            video=Path(temp)/"test.mp4"
            video.write_bytes(b"a"*1024)
            store=core.Store(Path(temp)/"corporate.sqlite")
            with store.open() as db,core.atomic(db):
                db.execute("UPDATE social_accounts SET account=?,organization=?,credential='mock' WHERE platform='buffer'",
                           (draft.CHANNEL,draft.ORG))
            backend=Mock()
            backend.inspect.return_value={"account":draft.CHANNEL,"organization":draft.ORG,"identity":"verified"}
            backend.upload_buffer_video.side_effect=social_provider.DeliveryError("private details",code="permission")
            backend.find_buffer_draft.return_value={"status":"unresolved"}
            with patch.object(social,"probe_tiktok_video",return_value=(1080,1920,10.0)), \
                 patch.object(draft.providers,"decrypt",return_value="mock-secret"):
                with self.assertRaisesRegex(social_provider.DeliveryError,"^upload: permission$"):
                    draft.run(store,video,backend=backend)
                self.assertEqual(draft.reconcile(store,backend=backend),{"status":"unresolved"})
                with self.assertRaisesRegex(core.Issue,"already reserved"):
                    draft.run(store,video,backend=backend)
                backend.find_buffer_draft.return_value={"status":"draft","id":"recovered"}
                self.assertEqual(draft.reconcile(store,backend=backend)["id"],"recovered")
            backend.create_buffer_draft.assert_not_called()
            backend.upload_buffer_video.assert_called_once()
            with store.open() as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM audit WHERE action='buffer-draft-started'").fetchone()[0],1)
                self.assertEqual(db.execute("SELECT subject FROM audit WHERE action='buffer-draft-upload-failed'").fetchone()[0],
                                 "permission")
                self.assertEqual(db.execute("SELECT subject FROM audit WHERE action='buffer-draft-verified'").fetchone()[0],
                                 "recovered")

    def test_draft_union_error_and_read_only_discovery(self):
        timestamp="2026-12-11T10:00:00+00:00"
        post={"id":"draft-1","channelId":draft.CHANNEL,"text":draft.CAPTION,"status":"draft",
              "createdAt":timestamp,"dueAt":None,"sentAt":None,"externalLink":None}
        page=lambda rows,more=False: {"posts":{"pageInfo":{"hasNextPage":more},"edges":[{"node":r} for r in rows]}}
        with patch.object(social_provider,"gql",side_effect=[
            {"createPost":{"__typename":"InvalidInputError","message":"private details"}},
            page([]),page([post]),page([post],True),page([{**post,"status":"sent"}]),
        ]) as gql:
            with self.assertRaises(social_provider.DeliveryError) as rejection:
                social_provider.create_buffer_draft("mock",draft.CHANNEL,draft.CAPTION,"asset-1")
            self.assertEqual(rejection.exception.code,"invalid_draft")
            self.assertNotIn("private",str(rejection.exception))
            def search():
                return social_provider.find_buffer_draft("mock",draft.ORG,draft.CHANNEL,timestamp,draft.CAPTION)
            self.assertEqual(search(),{"status":"unresolved"})
            self.assertEqual(search(),{"status":"draft","id":"draft-1"})
            for code in ("search_incomplete","draft_state_mismatch"):
                with self.assertRaises(social_provider.DeliveryError) as mismatch:
                    search()
                self.assertEqual(mismatch.exception.code,code)
            self.assertTrue(all(call.args[1].startswith("query") for call in gql.call_args_list[1:]))

    def test_atomic_buffer_quota_reservation_never_crosses_limit(self):
        with tempfile.TemporaryDirectory() as temp:
            store = core.Store(Path(temp) / "corporate.sqlite")
            from datetime import timedelta
            with store.open() as db, core.atomic(db):
                for _ in range(26):
                    core.audit(db, "owner", "social-egress", "buffer", core.clock() - timedelta(seconds=8))
                with self.assertRaisesRegex(core.Issue, "throttle"):
                    social.cap_egress(db, social_provider, "buffer", "owner", operations=5)
                social.cap_egress(db, social_provider, "buffer", "owner", operations=4)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM audit WHERE action='social-egress'").fetchone()[0], 30)
