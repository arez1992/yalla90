"""Exercise the offline tools without contacting production or a provider."""
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).with_name("seo-v2-evidence")))
from reconcile import projected_snapshot, reconcile
from verify_sqlite_backup import digest, verify


class ReleaseRemediationTests(unittest.TestCase):
    def test_reconcile_conflicts_and_preserve_input(self):
        kickoff = "2026-12-09T10:00:00Z"
        now = datetime(2026, 12, 10, tzinfo=timezone.utc)
        row = {"league": "12", "hk": "1", "ak": "2", "kickoff": kickoff,
               "hg": 3, "ag": 1, "free": False, "tip": {"k": "H", "p": .62}}
        archive = {str(i): row.copy() for i in range(1, 6)}
        snapshot = [dict(copy, id=i) for i, copy in archive.items()]

        def fixture(id, status="FT", goals=3):
            return {"fixture": {"id": id, "date": kickoff, "status": {"short": status}},
                    "league": {"id": 12}, "teams": {"home": {"id": 1}, "away": {"id": 2}},
                    "score": {"fulltime": {"home": goals, "away": 1}}}

        export = {"response": [
            fixture(1), fixture(1), fixture(2, "ABD"), fixture(3, goals=4), fixture(4), fixture(4, "PST")
        ]}
        result, summary = reconcile(archive, snapshot, [export], now)
        self.assertEqual((summary["targeted"], summary["verified"], summary["unresolved"]), (5, 1, 4))
        self.assertEqual(archive["1"], row)
        self.assertEqual(result["1"]["tip"], row["tip"])
        self.assertEqual(result["1"]["settlement"]["score"], [3, 1])
        self.assertTrue(all(result[str(i)]["settlement_blocked"] for i in (2, 3, 4, 5)))
        self.assertEqual([r["id"] for r in projected_snapshot({"past": snapshot}, result, now)["past"]], ["1"])

    def test_backup_restores_records_and_rejects_wrong_digest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            backup = root / "backup.db"
            with sqlite3.connect(backup) as c:
                c.executescript("""
                    CREATE TABLE users(id INTEGER PRIMARY KEY, premium_until TEXT);
                    CREATE TABLE payments(id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id));
                    CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT);
                    CREATE TABLE legal_publications(id INTEGER PRIMARY KEY);
                    CREATE TABLE legal_renewals(user_id INTEGER REFERENCES users(id));
                    INSERT INTO users VALUES (1, '2027-01-10');
                    INSERT INTO payments VALUES (1, 1);
                    INSERT INTO legal_publications VALUES (1);
                    INSERT INTO legal_renewals VALUES (1);
                    INSERT INTO settings VALUES ('test', 'synthetic');
                """)
            checksum = digest(backup)
            self.assertEqual(verify(backup, checksum, root), checksum)
            with self.assertRaisesRegex(ValueError, "checksum"):
                verify(backup, "0" * 64, root)


if __name__ == "__main__":
    unittest.main()
