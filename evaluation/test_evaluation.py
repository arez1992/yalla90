import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest

import baseline
import summarize


class EvaluationTests(unittest.TestCase):
    def test_date_only_input_and_future_exclusion(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp,"football-data","2026","E0.csv")
            file.parent.mkdir(parents=True)
            file.write_text(
                "Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR\n"
                "01/08/2026,A,B,1,0,H\n"
                "01/08/2026,A,B,1,0,H\n"
                "01/08/2026,C,D,0,1,H\n"
                "11/12/2026,E,F,2,1,H\n"
            )
            rows,counts=baseline.load(Path(tmp),"E0")
            self.assertEqual(len(rows),1)
            self.assertEqual(counts["duplicates"],1)
            self.assertEqual(counts["invalid"],1)
            self.assertEqual(counts["outside_cutoff"],1)
            self.assertNotIn("result_observed_at",rows[0])
            self.assertTrue(rows[0]["result_not_before"].startswith("2026-08-02"))

    def test_reference_and_proper_scores(self):
        row={"y":[1,0],"p":[.5,.3,.2],"o25":.25,"btts":.25,"score":"1-0",
             "tip":{"k":"H","p":.5},"ref":[.4,.3,.3,.6,.6],"ref_score":"0-0"}
        result=dict(zip(summarize.KEYS,summarize.vector(row)))
        self.assertEqual(result["acc"],1)
        self.assertAlmostEqual(result["brier"],.38)
        self.assertAlmostEqual(result["log_loss"],.69314718056)
        self.assertEqual(result["ref_ou_acc"],0)
        self.assertEqual(result["exact"],1)
        self.assertEqual(result["ref_exact"],0)

    def test_simulated_forecast_cannot_claim_live_issuance(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp,"test.jsonl")
            path.write_text(json.dumps({"forecast_id":"unique","forecast_kind":"historical_simulation",
                                        "issued_at":"2026-01-01T00:00:00Z"})+"\n")
            with self.assertRaises(ValueError):
                summarize.read(Path(tmp))

    def test_holdout_and_domestic_are_distinct_and_frozen(self):
        self.assertFalse(set(baseline.EXTERNAL.values()) & set(baseline.DOMESTIC.values()))
        self.assertEqual(baseline.FINAL_START,dt.date(2023,7,3))
        self.assertEqual(baseline.CUTOFF,dt.date(2026,12,10))


if __name__=="__main__":
    unittest.main()
