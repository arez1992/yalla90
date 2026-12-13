import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from corporate import core, data, router, web


class AiSwitch(unittest.TestCase):
    def test_reviews_use_ai_only_when_owner_switched_it_on(self):
        self.assertFalse(core.ai_on({"confirmed": True}))
        with mock.patch.dict(os.environ, {"CORPORATE_PAID_AI": "1"}):
            self.assertTrue(core.ai_on({"confirmed": True}))
            self.assertFalse(core.ai_on({"confirmed": False}))

    def test_ai_task_without_a_usable_model_still_delivers_rule_based_report(self):
        folder = Path(tempfile.mkdtemp(dir="/dev/shm"))
        store = core.Store(folder / "corporate-v1.sqlite")
        snapshot = data.read(str(folder / "site.db"), folder)
        with store.open() as db, core.atomic(db):
            task = core.create_task(db, {"role": "CMO", "title": "Marketing review", "objective": "x", "mode": "assisted"}, "test")
            db.execute("UPDATE tasks SET state='queued' WHERE id=?", (task,))
        with self.assertRaises(core.Issue):
            router.execute(store, task, snapshot, "scheduler")
        web._rule_based_fallback(store, task)
        router.execute(store, task, snapshot, "scheduler")
        with store.open() as db:
            row = db.execute("SELECT state,mode FROM tasks WHERE id=?", (task,)).fetchone()
        self.assertEqual((row["state"], row["mode"]), ("completed", "deterministic"))


if __name__ == "__main__":
    unittest.main()
