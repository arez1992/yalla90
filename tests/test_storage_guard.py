import os
import sqlite3
import tempfile
import time
import unittest
from contextlib import closing

import storage_guard


class StorageGuard(unittest.TestCase):
    def test_trim_cards_keeps_crests_and_fresh(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ("pillar-a.png", "crest-b.png", "pillar-new.png"):
                open(os.path.join(d, n), "wb").write(b"x")
            old = time.time() - 7200
            os.utime(os.path.join(d, "pillar-a.png"), (old, old))
            os.utime(os.path.join(d, "crest-b.png"), (old, old))
            self.assertEqual(storage_guard.trim_cards(d), 1)
            self.assertEqual(sorted(os.listdir(d)), ["crest-b.png", "pillar-new.png"])

    def test_checkpoint_truncates_big_wal(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.db")
            with closing(sqlite3.connect(p)) as c:
                c.execute("PRAGMA journal_mode=WAL")
                c.execute("PRAGMA wal_autocheckpoint=0")
                c.execute("CREATE TABLE t(x)")
                c.executemany("INSERT INTO t VALUES(?)", [("y" * 1000,)] * 3000)
                c.commit()
                self.assertGreater(os.path.getsize(p + "-wal"), 1_000_000)
                out = storage_guard.checkpoint([d], limit=1_000_000)
            self.assertEqual(len(out), 1)
            self.assertLess(os.path.getsize(p + "-wal") if os.path.exists(p + "-wal") else 0, 1_000_000)


class CardCap(unittest.TestCase):
    def test_cap_removes_oldest(self):
        with tempfile.TemporaryDirectory() as d:
            for i in range(5):
                p = os.path.join(d, f"analysis-{i}.png")
                open(p, "wb").write(b"x" * 1000)
                os.utime(p, (time.time() - 100 + i, time.time() - 100 + i))
            storage_guard.trim_cards(d, max_bytes=2500)
            self.assertEqual(sorted(os.listdir(d)), ["analysis-3.png", "analysis-4.png"])


class CardCrawlers(unittest.TestCase):
    def test_ai_crawler_refused_social_allowed(self):
        os.environ.setdefault("SECRET_KEY", "k" * 40)
        from fastapi.testclient import TestClient
        import server
        cl = TestClient(server.app)
        r = cl.get("/share/pillar/power.png", headers={"User-Agent": "Mozilla/5.0 (compatible; ClaudeBot/1.0)"})
        self.assertEqual(r.status_code, 403)
        r = cl.get("/share/pillar/nope.png", headers={"User-Agent": "Twitterbot/1.0"})
        self.assertEqual(r.status_code, 404)          # allowed through, then unknown kind
        txt = cl.get("/robots.txt").text
        self.assertIn("User-agent: ClaudeBot", txt)
        self.assertIn("Disallow: /share/", txt)
        self.assertTrue(txt.startswith("User-agent: *\nDisallow: /admin"))
