from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from research.v4 import provenance as p


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.now = datetime(2026,12,10,10,tzinfo=timezone.utc)
        self.kick = self.now+timedelta(hours=24)
        self.key = p.fixture_key("api-football", 42, 39, 1, 2)

    def response(self, db, when, status, schedule=None, actual=None, score=None):
        info = {"id": 42,"date":p.timestamp(schedule or self.kick),"status":{"short":status}}
        if actual:
            info["actual_kickoff"] = p.timestamp(actual)
        fixture = {"fixture":info,"league":{"id":39},"teams":{"home":{"id":1},"away":{"id":2}},
                   "score":{"fulltime":{"home":score[0],"away":score[1]} if score else {}}}
        with patch.object(p,"clock",return_value=when):
            key, raw = p.receive(db,"fixtures",lambda:json.dumps({"response":[fixture]}).encode())
        self.assertEqual(p.event(db,key)[2],when)
        return key

    @staticmethod
    def scorer(inputs):
        return {"goals":[inputs["signal"],1.0]}

    def test_publication_replay_revisions_and_actual_kickoff(self):
        with p.journal(self.root/"evidence.db") as db:
            response=self.response(db,self.now-timedelta(minutes=3),"NS")
            schedule=p.revision(db,response,self.key,scheduled=p.timestamp(self.kick),status="NS")
            moved=self.kick+timedelta(minutes=10)
            shifted=self.response(db,self.now-timedelta(minutes=1),"NS",moved)
            target=p.revision(db,shifted,self.key,scheduled=p.timestamp(moved),status="NS")
            self.assertNotEqual(schedule,target)
            with patch.object(p,"clock",return_value=self.now):
                f=p.forecast(db,self.key,self.now,{"signal":1.4,"feature_events":[]},"model",self.scorer,
                             target=target,output=self.root/"private.json")
            self.assertTrue(p.replay(db,f,"model",self.scorer))
            self.assertFalse(p.replay(db,f,"other",self.scorer))
            self.assertEqual(json.loads((self.root/"private.json").read_bytes()),{"goals":[1.4,1.0]})
            final=moved+timedelta(hours=2)
            response=self.response(db,final,"AET",moved,moved,[1,1])
            recorded=p.revision(db,response,self.key,scheduled=p.timestamp(moved),status="AET",
                                actual=p.timestamp(moved),score=[1,1])
            self.assertEqual(p.settle(db,f,recorded),[1,1])
            response=self.response(db,final+timedelta(minutes=1),"PEN",moved,moved,[2,2])
            fixed=p.revision(db,response,self.key,scheduled=p.timestamp(moved),status="PEN",
                             actual=p.timestamp(moved),score=[2,2])
            self.assertIsNone(p.settle(db,f,recorded))
            self.assertEqual(p.settle(db,f,fixed),[2,2])

    def test_no_fabricated_receipt_issuance_or_actual_kickoff(self):
        with p.journal(self.root/"evidence.db") as db:
            response=self.response(db,self.kick+timedelta(hours=2),"FT",score=[1,0])
            with self.assertRaises(ValueError):
                p.revision(db,response,self.key,scheduled=p.timestamp(self.kick),status="FT",
                           actual=p.timestamp(self.kick),score=[1,0])
            f=p.forecast(db,self.key,self.now,{"signal":1.4},"model",self.scorer,simulated=self.now)
            self.assertEqual(db.execute("SELECT kind,issued_at,published_at FROM v3_forecasts WHERE id=?",(f,)).fetchone(),
                             ("simulation",None,None))
            late=self.response(db,self.now+timedelta(minutes=1),"NS")
            target=p.revision(db,late,self.key,scheduled=p.timestamp(self.kick),status="NS")
            with self.assertRaises(ValueError):
                p.forecast(db,self.key,self.now,{"signal":1.4,"feature_events":[]},"model",self.scorer,
                           target=target,output=self.root/"blocked.json")
            self.assertFalse((self.root/"blocked.json").exists())

    def test_failed_publication_records_no_issuance(self):
        with p.journal(self.root/"evidence.db") as db:
            response=self.response(db,self.now-timedelta(minutes=1),"NS")
            target=p.revision(db,response,self.key,scheduled=p.timestamp(self.kick),status="NS")
            with patch.object(p,"clock",return_value=self.now), patch.object(p,"publish",side_effect=OSError):
                with self.assertRaises(OSError):
                    p.forecast(db,self.key,self.now,{"signal":1.4,"feature_events":[]},"model",self.scorer,
                               target=target,output=self.root/"blocked.json")
            self.assertEqual(db.execute("SELECT count(*) FROM v3_forecasts").fetchone()[0],0)
