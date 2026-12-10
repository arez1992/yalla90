from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

from research.v4.cache import BudgetUnavailable, Cache
from research.v4.inference import forecast
from research.v4.monitor import summarize


class OfflineTests(unittest.TestCase):
    def test_budget_fails_closed_and_cached_receipt_reused(self):
        day=datetime.now(timezone.utc).date().isoformat()
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/"private.db"
            cache=Cache(path)
            calls=[]
            def request(endpoint, params):
                calls.append((endpoint,params))
                return json.dumps({"response":[{"id":42}]}).encode(),200
            with self.assertRaises(BudgetUnavailable):
                cache.get("fixtures",{"id":42})
            with self.assertRaises(BudgetUnavailable):
                cache.get("fixtures",{"id":42},remaining=200,quota_day=day,cap=1,transport=request)
            first=cache.get("fixtures",{"id":42},remaining=201,quota_day=day,cap=1,transport=request)
            second=Cache(path).get("fixtures",{"id":42})
            self.assertEqual(first[:2],second[:2])
            self.assertEqual((first[2],second[2]),(False,True))
            with self.assertRaises(BudgetUnavailable):
                cache.get("fixtures",{"id":43},remaining=201,quota_day=day,cap=2,transport=request)
            aggregate=summarize({"results":{}},cache=path)
            self.assertEqual(aggregate["quota"]["attempts"],1)
            self.assertEqual(len(calls),1)

    def test_ambiguous_request_is_not_retried(self):
        day=datetime.now(timezone.utc).date().isoformat()
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/"failed.db"
            def request(endpoint, params):
                raise TimeoutError("synthetic")
            with self.assertRaises(TimeoutError):
                Cache(path).get("fixtures",{"id":1},remaining=205,quota_day=day,cap=2,transport=request)
            with self.assertRaises(BudgetUnavailable):
                Cache(path).get("fixtures",{"id":1},remaining=205,quota_day=day,cap=2,transport=request)

    def test_joint_grid_marginals(self):
        f=forecast((1.5,1.1),-.09,(1.02,.98))
        g=f["grid"]
        self.assertAlmostEqual(sum(map(sum,g)),1)
        self.assertAlmostEqual(sum(f["1X2"]),1)
        self.assertAlmostEqual(sum(f["double_chance"]),2)
        self.assertAlmostEqual(f["btts"],sum(sum(row[1:]) for row in g[1:]))
        self.assertAlmostEqual(f["totals_over"][2],sum(p for i,row in enumerate(g) for j,p in enumerate(row) if i+j>2))
        with self.assertRaises(ValueError):
            forecast((float("nan"),1.),0.)
