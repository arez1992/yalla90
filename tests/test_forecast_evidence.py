from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import tempfile
import unittest

import forecast_evidence as evidence


class ForecastEvidenceTests(unittest.TestCase):
    def test_issue_settle_and_revise_private_forecast(self):
        now = datetime(2026, 12, 10, tzinfo=timezone.utc)
        kickoff = now + timedelta(hours=24)
        published = {"matches": [
            {"id": "42", "league": "39", "hk": "1", "ak": "2", "kickoff": kickoff.isoformat()},
            {"id": "43", "league": "39", "hk": "1", "ak": "2", "kickoff": now.isoformat()},
        ]}
        private = {"matches": {key: dict.fromkeys(evidence.PUBLIC_FIELDS, 1) for key in ("42","43")}}
        ready = now - timedelta(minutes=1)
        data_id = evidence.digest({"source": "fixture"})
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/"evidence.sqlite"
            arguments = (path, published, private, data_id, ready, now)
            self.assertEqual(evidence.capture(*arguments), 1)
            self.assertEqual(evidence.capture(*arguments), 0)
            fixture = {"fixture": {"id":42,"date":kickoff.isoformat(),
                                   "status":{"short":"FT"},"periods":{}},
                       "league":{"id":39},"teams":{"home":{"id":1},"away":{"id":2}},
                       "score":{"fulltime":{"home":1,"away":0},"extratime":{"home":2,"away":0}}}
            with evidence.journal(path) as db:
                self.assertEqual(db.execute("SELECT fixture,horizon,features FROM issuance").fetchall(),
                                 [("42","24h",data_id)])
                final = kickoff + timedelta(hours=2)
                evidence.observe(db, "missing actual clock", final, fixture)
                fixture["fixture"]["periods"]["first"] = int(kickoff.timestamp())
                evidence.observe(db, "verified terminal", final+timedelta(seconds=1), fixture)
                evidence.observe(db, "same result", final+timedelta(seconds=2), fixture)
                fixture["fixture"]["status"]["short"] = "ABD"
                evidence.observe(db, "withdrawn terminal", final+timedelta(seconds=3), fixture)
                self.assertEqual(db.execute("SELECT status,home,away,settlement_eligible FROM final_revision ORDER BY observed").fetchall(),
                                 [("FT",1,0,0),("FT",1,0,1),("ABD",None,None,0)])
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute("UPDATE issuance SET horizon='other'")
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute("DELETE FROM final_revision")

    def test_post_cutoff_feature_snapshot_is_rejected(self):
        now = datetime(2026, 12, 10, tzinfo=timezone.utc)
        with self.assertRaisesRegex(ValueError, "after issuance"):
            evidence.capture("unused", {}, {}, "hash", now+timedelta(seconds=1), now)
