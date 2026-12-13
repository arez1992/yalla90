import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from cryptography.fernet import Fernet

from corporate import core, providers, router, workshop

NOW = datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)      # 12:00 Baghdad


class Workshop(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"CORPORATE_ENCRYPTION_KEY": Fernet.generate_key().decode(), "CORPORATE_PAID_AI": "1"})
        self.env.start()
        self.store = core.Store(Path(tempfile.mkdtemp(dir="/dev/shm")) / "corporate-v1.sqlite")
        model = router.model_config({"provider": "openai", "tier": "standard", "model_id": "gpt-5-mini", "enabled": True,
                                     "availability": "available", "verified_at": core.stamp(NOW),
                                     "pricing_source": "https://openai.com/api/pricing/", "input_rate": 250, "cached_rate": 25,
                                     "output_rate": 2000, "thinking_rate": 2000, "output_limit": 500, "thinking_limit": 500}, NOW)
        enc = providers.encrypt("mock-provider-key-12345")
        with self.store.open() as db, core.atomic(db):
            db.execute("INSERT OR REPLACE INTO models VALUES(?,?,?)", (workshop.MODEL, "openai", core.encode(model)))
            db.execute("UPDATE providers SET ciphertext=?,enabled=1,status='connected' WHERE name='openai'", (enc,))
            db.executemany("UPDATE settings SET value=? WHERE name=?",
                           ((core.encode(v), k) for k, v in {"enabled": True, "confirmed": True}.items()))

    def tearDown(self):
        self.env.stop()

    def test_one_job_per_call_with_ledger_and_validation(self):
        seen = []

        def fake(provider, key, model, prompt):
            seen.append(prompt)
            return json.dumps({"priorities": [{"owner": "EDITOR", "step": "پەڕەکانی یاری بەهێز بکە"},
                                              {"owner": "CMO", "step": "bet now https://x"}]}), \
                {"input": 900, "output": 300, "cached": 0, "thinking": 100}

        metrics = lambda: {"goals": {"kpis": [{"label": "سەردانیکەر", "owner": "CMO", "now": 5, "target": 6, "status": "behind"}]}}
        out = workshop.run(self.store, metrics, "/nonexistent", transport=fake, now=NOW)
        self.assertEqual((out["role"], out["state"]), ("CEO", "completed"))
        self.assertIn("سەردانیکەر", seen[0])
        with self.store.open() as db:
            task = db.execute("SELECT result,actual FROM tasks WHERE title='AI · growth priorities'").fetchone()
            usage = db.execute("SELECT status,actual FROM usage").fetchone()
            body = json.loads(task["result"])
            self.assertEqual(len(body["items"]), 1)                 # the spammy item was dropped
            self.assertEqual(usage["status"], "completed")
            self.assertGreater(usage["actual"], 0)
            start, end = core.stamp(NOW.replace(hour=0)), core.stamp(NOW.replace(hour=23))
            self.assertEqual(workshop.today(db, start, end)[0]["role"], "CEO")
        second = workshop.run(self.store, metrics, "/nonexistent", transport=lambda *a: (json.dumps({"pages": [{"page": "/", "title": "t"}]}),
                              {"input": 10, "output": 10, "cached": 0, "thinking": 0}), now=NOW)
        self.assertEqual(second["role"], "EDITOR")

    def test_nothing_runs_before_ten_or_when_owner_has_not_confirmed(self):
        early = datetime(2026, 12, 14, 5, 0, tzinfo=timezone.utc)
        self.assertIsNone(workshop.run(self.store, lambda: {}, "/x", transport=None, now=early))
        with self.store.open() as db, core.atomic(db):
            db.execute("UPDATE settings SET value=? WHERE name='confirmed'", (core.encode(False),))
        self.assertIsNone(workshop.run(self.store, lambda: {}, "/x", transport=None, now=NOW))


if __name__ == "__main__":
    unittest.main()
