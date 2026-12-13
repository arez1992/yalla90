import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from cryptography.fernet import Fernet

from corporate import ceo_chat, core, providers, router, workshop

NOW = datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)


class CeoChat(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"CORPORATE_ENCRYPTION_KEY": Fernet.generate_key().decode(), "CORPORATE_PAID_AI": "1"})
        self.env.start()
        self.store = core.Store(Path(tempfile.mkdtemp(dir="/dev/shm")) / "corporate-v1.sqlite")
        model = router.model_config({"provider": "openai", "tier": "standard", "model_id": "gpt-5-mini", "enabled": True,
                                     "availability": "available", "verified_at": core.stamp(NOW),
                                     "pricing_source": "https://openai.com/api/pricing/", "input_rate": 250, "cached_rate": 25,
                                     "output_rate": 2000, "thinking_rate": 2000, "output_limit": 500, "thinking_limit": 500}, NOW)
        with self.store.open() as db, core.atomic(db):
            db.execute("INSERT OR REPLACE INTO models VALUES(?,?,?)", (workshop.MODEL, "openai", core.encode(model)))
            db.execute("UPDATE providers SET ciphertext=?,enabled=1,status='connected' WHERE name='openai'",
                       (providers.encrypt("mock-provider-key-12345"),))

    def tearDown(self):
        self.env.stop()

    def confirm(self):
        with self.store.open() as db, core.atomic(db):
            db.executemany("UPDATE settings SET value=? WHERE name=?", ((core.encode(True), k) for k in ("enabled", "confirmed")))

    def test_needs_owner_budget_confirmation(self):
        with self.store.open() as db:
            self.assertEqual(ceo_chat.status(db)["reason"], "budget_not_confirmed")
        with self.assertRaises(core.Issue):
            ceo_chat.ask(self.store, lambda: {}, "سڵاو", transport=None, now=NOW)

    def test_conversation_is_answered_recorded_and_can_become_a_plan(self):
        self.confirm()
        prompts = []

        def fake(provider, key, model, prompt):
            prompts.append(prompt)
            return "پلان:\n١. EDITOR ناونیشانەکان باشتر بکات", {"input": 1200, "output": 400, "cached": 0, "thinking": 150}

        metrics = lambda: {"goals": {"kpis": [{"label": "سەردانیکەر", "owner": "CMO", "now": 5, "target": 6, "status": "behind"}]}}
        first = ceo_chat.ask(self.store, metrics, "پلانێک دابنێ", transport=fake, now=NOW)
        ceo_chat.ask(self.store, metrics, "زیاتر ڕوونی بکەرەوە", transport=fake, now=NOW)
        self.assertIn("سەردانیکەر", prompts[0])
        self.assertIn("OWNER: پلانێک دابنێ", prompts[1])                 # remembers the conversation
        with self.store.open() as db, core.atomic(db):
            self.assertEqual(len(ceo_chat.history(db)), 4)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM usage WHERE role='CEO' AND status='completed'").fetchone()[0], 2)
            saved = ceo_chat.save_plan(db, first["id"], "owner")
            title = db.execute("SELECT title,kind FROM memory WHERE id=?", (saved["memory"],)).fetchone()
            self.assertEqual(title["kind"], "strategy")
            self.assertTrue(title["title"].startswith("پلانی CEO"))

    def test_failed_answer_is_settled_in_the_ledger(self):
        self.confirm()

        def broken(*a):
            raise providers.ProviderError("x", category="model_unavailable", detail="The model does not exist")

        with self.assertRaises(core.Issue) as caught:
            ceo_chat.ask(self.store, lambda: {}, "سڵاو", transport=broken, now=NOW)
        self.assertIn("does not exist", str(caught.exception))
        with self.store.open() as db:
            self.assertEqual(db.execute("SELECT status FROM usage").fetchone()[0], "failed")   # never left as reserved


if __name__ == "__main__":
    unittest.main()
