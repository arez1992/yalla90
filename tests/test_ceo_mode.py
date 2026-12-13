import tempfile
import unittest
from pathlib import Path

from corporate import core, web


class CeoMode(unittest.TestCase):
    def test_ceo_approves_only_delegated_decisions(self):
        folder = tempfile.mkdtemp(dir="/dev/shm")
        store = lambda: core.Store(Path(folder) / "corporate-v1.sqlite")
        with store().open() as db, core.atomic(db):
            proposal = core.request_approval(db, None, "proposal", {"idea": "x"}, "CMO")
            budget = core.request_approval(db, None, "budget", {"monthly": 999}, "CFO")
        web._ceo_tick(store, lambda: {}, lambda: Path(folder))        # mode off: nothing happens
        with store().open() as db:
            self.assertEqual(db.execute("SELECT status FROM approvals WHERE id=?", (proposal,)).fetchone()[0], "pending")
            db.execute("INSERT OR REPLACE INTO settings VALUES('ceo_decisions',?)", (core.encode(True),))
            db.commit()
        web._ceo_tick(store, lambda: {}, lambda: Path(folder))
        with store().open() as db:
            status = dict(db.execute("SELECT id,status FROM approvals"))
            actor = db.execute("SELECT actor FROM approvals WHERE id=?", (proposal,)).fetchone()[0]
        self.assertEqual(status[proposal], "approved")
        self.assertEqual(actor, "CEO (owner delegation)")
        self.assertEqual(status[budget], "pending")          # spending stays with the owner


if __name__ == "__main__":
    unittest.main()


class PolicyApproval(unittest.TestCase):
    def test_second_save_uses_the_approved_policy(self):
        from corporate import social
        folder = tempfile.mkdtemp(dir="/dev/shm")
        store = core.Store(Path(folder) / "corporate-v1.sqlite")
        with store.open() as db, core.atomic(db):
            db.execute("INSERT OR REPLACE INTO social_accounts(platform,credential,account,mode) VALUES('facebook','enc','1559','disabled')")
        body = {"platform": "facebook", "mode": "automatic", "categories": [social.CATEGORY], "confirm": True}
        with store.open() as db, core.atomic(db):
            first = social.transition(db, "policy", dict(body), "owner", Path(folder), Path(folder))
        with store.open() as db, core.atomic(db):
            again = social.transition(db, "policy", dict(body), "owner", Path(folder), Path(folder))
        self.assertEqual(first["approval"], again["approval"])            # no duplicate requests
        with store.open() as db, core.atomic(db):
            fp = db.execute("SELECT fingerprint FROM approvals WHERE id=?", (first["approval"],)).fetchone()[0]
            core.decide(db, first["approval"], "approve", "owner", fp)
        web._apply_policies(store, lambda: Path(folder), Path(folder))      # no second click needed
        with store.open() as db:
            self.assertEqual(db.execute("SELECT mode FROM social_accounts WHERE platform='facebook'").fetchone()[0], "automatic")
            expires = db.execute("SELECT expires FROM approvals WHERE id=?", (first["approval"],)).fetchone()[0]
        from datetime import timedelta
        self.assertGreater(expires, core.stamp(core.clock() + timedelta(days=29)))     # owner approves monthly, not daily


class ResultMedia(unittest.TestCase):
    def test_instagram_card_and_tiktok_clip(self):
        from unittest.mock import patch
        from corporate import social
        docs = Path(tempfile.mkdtemp(dir="/dev/shm"))
        evidence = {"home": "Real Madrid", "away": "Barcelona", "score": [3, 2]}
        with patch.object(social, "verified_event", return_value=evidence):
            media = web._result_media({"platform": "instagram"}, {"id": "123"}, docs, docs)
            self.assertEqual(media["path"], "social/result-123.jpg")
            checked = social.media_check("instagram", media, docs)
            self.assertEqual(checked["path"], "social/result-123.jpg")
            with patch.object(web.social_provider, "upload_buffer_video", return_value="asset9") as up, \
                 patch.object(web.providers, "decrypt", return_value="tok"):
                clip = web._result_media({"platform": "buffer", "credential": "x", "organization": "org"}, {"id": "123"}, docs, docs)
            self.assertEqual(clip["buffer_asset"], "asset9")
            self.assertEqual(social.media_check("buffer", clip, docs)["buffer_asset"], "asset9")
            fb = web._result_media({"platform": "facebook"}, {"id": "123"}, docs, docs)
            self.assertEqual(social.media_check("facebook", fb, docs)["path"], "social/result-123.jpg")


class StuckPosts(unittest.TestCase):
    def test_post_whose_graphic_was_lost_is_repaired_and_reviewed_again(self):
        from datetime import timedelta
        from unittest.mock import patch
        from PIL import Image
        from corporate import social
        folder = Path(tempfile.mkdtemp(dir="/dev/shm"))
        store = lambda: core.Store(folder / "corporate-v1.sqlite")
        old = core.stamp(core.clock() - timedelta(minutes=30))
        soon = core.stamp(core.clock() + timedelta(minutes=10))
        with store().open() as db, core.atomic(db):
            db.execute("INSERT OR REPLACE INTO social_accounts(platform,credential,account,mode) VALUES('instagram','enc','1','automatic')")
            for ident, due in (("late", old), ("fresh", soon)):
                db.execute("INSERT INTO social_events VALUES(?,'verified_result',?,?)", ("e" + ident, '{"fixture": "%s"}' % ident, old))
                db.execute("INSERT INTO social_posts(id,event,platform,language,campaign,caption,hashtags,media,fingerprint,due,state,created,updated) "
                           "VALUES(?,?,'instagram','ku','c','x','[]','{\"path\": \"social/gone.jpg\"}','f',?,'validated',?,?)",
                           (ident, "e" + ident, due, old, old))
            db.execute("INSERT OR REPLACE INTO settings VALUES('ceo_posts',?)", (core.encode(True),))

        def card(acct, row, root, docs):
            Image.new("RGB", (1080, 1350), "white").save(Path(docs) / "social" / "rebuilt.jpg", quality=80)
            return {"path": "social/rebuilt.jpg", "authorized": True}

        evidence = {"fixture": "late", "home": "A", "away": "B", "score": [1, 0]}
        with patch.object(social, "current_policy", side_effect=core.Issue("expired")), \
                patch.object(social, "verified_event", return_value=evidence), patch.object(web, "_result_media", side_effect=card):
            web._ceo_tick(store, lambda: {}, lambda: folder)
        with store().open() as db:
            self.assertEqual(db.execute("SELECT state FROM social_posts WHERE id='late'").fetchone()[0], "validated")  # no loop without a policy
        with patch.object(social, "current_policy", return_value="automatic"), \
                patch.object(social, "verified_event", return_value=evidence), patch.object(web, "_result_media", side_effect=card):
            web._ceo_tick(store, lambda: {}, lambda: folder)
        with store().open() as db:
            rows = {r["id"]: dict(r) for r in db.execute("SELECT * FROM social_posts")}
        self.assertEqual(rows["late"]["state"], "draft")                 # back through QA and compliance review
        self.assertGreater(rows["late"]["due"], core.stamp(core.clock()))  # with a fresh window
        self.assertIn("rebuilt.jpg", rows["late"]["media"])
        self.assertEqual(rows["fresh"]["state"], "validated")           # still inside its window: left alone
        self.assertTrue((folder / "corporate-docs" / "social").is_dir())  # graphics now on the persistent volume
        with patch.object(social, "verified_event", return_value=evidence):
            web._ceo_tick(store, lambda: {}, lambda: folder)
        with store().open() as db:
            self.assertEqual(db.execute("SELECT state FROM social_posts WHERE id='late'").fetchone()[0], "validated")  # QA accepts the repair
