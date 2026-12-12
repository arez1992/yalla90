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
        with store.open() as db, core.atomic(db):
            done = social.transition(db, "policy", dict(body), "owner", Path(folder), Path(folder))
        self.assertEqual(done, {"mode": "automatic"})
        with store.open() as db:
            self.assertEqual(db.execute("SELECT mode FROM social_accounts WHERE platform='facebook'").fetchone()[0], "automatic")
