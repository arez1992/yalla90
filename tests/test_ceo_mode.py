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
