import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from cryptography.fernet import Fernet

from corporate import core, providers, router, web, workshop

NOW = datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)


class OpenAiMigration(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"CORPORATE_ENCRYPTION_KEY": Fernet.generate_key().decode()})
        self.env.start()
        self.store = core.Store(Path(tempfile.mkdtemp(dir="/dev/shm")) / "corporate-v1.sqlite")
        old = router.model_config({"provider": "openai", "tier": "standard", "model_id": "gpt-5-mini", "enabled": True,
                                   "availability": "available", "verified_at": "2026-12-11T13:10:00+00:00",
                                   "pricing_source": "https://openai.com/api/pricing/", "input_rate": 250, "cached_rate": 25,
                                   "output_rate": 2000, "thinking_rate": 2000, "output_limit": 500, "thinking_limit": 500}, NOW)
        with self.store.open() as db, core.atomic(db):
            db.execute("INSERT OR REPLACE INTO models VALUES(?,?,?)", (router.OPENAI_OLD_ID, "openai", core.encode(old)))
            db.execute("UPDATE providers SET ciphertext=?,enabled=1,status='connected' WHERE name='openai'",
                       (providers.encrypt("mock-provider-key-12345"),))
            db.execute("UPDATE roles SET model=?,fallback=NULL WHERE id='CEO'", (router.OPENAI_OLD_ID,))
            db.execute("UPDATE roles SET model=NULL,fallback=? WHERE id='CMO'", (router.OPENAI_OLD_ID,))

    def tearDown(self):
        self.env.stop()

    def test_owner_approves_once_and_roles_move_to_the_replacements(self):
        web._request_openai_migration(self.store)
        web._request_openai_migration(self.store)              # no duplicate request
        with self.store.open() as db, core.atomic(db):
            rows = db.execute("SELECT id,fingerprint FROM approvals WHERE action=?", (router.OPENAI_MIGRATION,)).fetchall()
            self.assertEqual(len(rows), 1)
            core.decide(db, rows[0]["id"], "approve", "owner", rows[0]["fingerprint"])
            checked = []
            router.apply_openai_migration(db, rows[0]["id"], "owner", NOW, verify=lambda p, k, m: checked.append(m))
            roles = {r["id"]: (r["model"], r["fallback"]) for r in db.execute("SELECT id,model,fallback FROM roles")}
            old = core.decode(db.execute("SELECT config FROM models WHERE id=?", (router.OPENAI_OLD_ID,)).fetchone()[0])
        self.assertEqual(sorted(checked), ["gpt-6-luna", "gpt-6.1-terra"])          # the key really reaches both
        self.assertEqual(roles["CEO"][0], "openai:gpt-6.1-terra")
        self.assertEqual(roles["CMO"][1], "openai:gpt-6-luna")
        self.assertEqual(old["availability"], "retired")
        with self.store.open() as db:
            self.assertEqual(workshop._model(db)[0]["registry_id"], "openai:gpt-6-luna")
        web._request_openai_migration(self.store)              # nothing left to migrate
        with self.store.open() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM approvals WHERE action=? AND status='pending'",
                                        (router.OPENAI_MIGRATION,)).fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
