import io
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from cryptography.fernet import Fernet
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import analysis_card  # noqa: E402
import card_backgrounds  # noqa: E402
import share_card  # noqa: E402
from corporate import core, providers  # noqa: E402

NOW = datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)


def png():
    buf = io.BytesIO()
    Image.new("RGB", (1024, 1536), (20, 120, 60)).save(buf, "PNG")
    return buf.getvalue()


class CardBackgrounds(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"CORPORATE_ENCRYPTION_KEY": Fernet.generate_key().decode(), "CORPORATE_PAID_AI": "1"})
        self.env.start()
        self.base = Path(tempfile.mkdtemp(dir="/dev/shm"))
        self.store = core.Store(self.base / "corporate-v1.sqlite")
        with self.store.open() as db, core.atomic(db):
            db.execute("UPDATE providers SET ciphertext=?,enabled=1,status='connected' WHERE name='openai'",
                       (providers.encrypt("mock-provider-key-12345"),))

    def tearDown(self):
        self.env.stop()

    def confirm(self):
        with self.store.open() as db, core.atomic(db):
            db.executemany("UPDATE settings SET value=? WHERE name=?", ((core.encode(True), k) for k in ("enabled", "confirmed")))

    def test_needs_confirmed_budget(self):
        with self.assertRaises(RuntimeError):
            card_backgrounds.generate(self.base, self.store, "match", request=lambda *a: (png(), 200, ""), now=NOW)

    def test_generate_records_usage_falls_back_on_unknown_model_and_cards_use_the_pick(self):
        self.confirm()
        tried = []

        def fake(key, model, prompt):
            tried.append(model)
            self.assertNotIn("score", prompt.lower())
            return (None, 404, "model not found") if len(tried) == 1 else (png(), 200, "")

        made = card_backgrounds.generate(self.base, self.store, "analysis", request=fake, now=NOW)
        self.assertEqual(made["model"], card_backgrounds.MODELS[1])
        with self.store.open() as db:
            row = db.execute("SELECT status,actual,role FROM usage").fetchone()
        self.assertEqual((row["status"], row["actual"], row["role"]), ("completed", card_backgrounds.ESTIMATE, "CMO"))
        listing = card_backgrounds.listing(self.base)
        self.assertEqual(len(listing["analysis"]["images"]), 1)
        self.assertIsNone(card_backgrounds.chosen(self.base, "analysis")[0])
        card_backgrounds.select(self.base, "analysis", made["name"])
        tag, img = card_backgrounds.chosen(self.base, "analysis")
        self.assertEqual((tag, img.size), (made["name"], (1080, 1350)))
        with self.assertRaises(ValueError):
            card_backgrounds.select(self.base, "analysis", "../site.db")
        card_backgrounds.remove(self.base, "analysis", made["name"])
        self.assertIsNone(card_backgrounds.chosen(self.base, "analysis")[0])

    def test_failed_request_is_recorded_without_cost(self):
        self.confirm()
        with self.assertRaises(RuntimeError):
            card_backgrounds.generate(self.base, self.store, "report", request=lambda *a: (None, 429, "rate limit"), now=NOW)
        with self.store.open() as db:
            self.assertEqual(db.execute("SELECT status,actual FROM usage").fetchone()[:], ("failed", 0))


if __name__ == "__main__":
    unittest.main()
