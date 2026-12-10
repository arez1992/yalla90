from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch

import match_state


class StateTests(unittest.TestCase):
    def test_verified_phases_and_stale_observations(self):
        now = datetime(2026,12,10,20,tzinfo=timezone.utc)
        match = {"id":"42", "league":"39", "hk":"1", "ak":"2", "kickoff":now.isoformat()}
        record = {"fixture":{"id":42,"date":now.isoformat(),"status":{"short":"NS"}},
                  "league":{"id":39},"teams":{"home":{"id":1},"away":{"id":2}},
                  "goals":{"home":None,"away":None}}
        for short, elapsed, score in [("NS",None,(None,None)),("1H",21,(1,0)),
                                      ("HT",45,(1,0)),("FT",90,(2,1))]:
            record["fixture"]["status"].update(short=short, elapsed=elapsed)
            record["goals"].update(home=score[0],away=score[1])
            with patch.object(match_state, "observed_fixture", return_value=(record,now)):
                current = match_state.state(match, now+timedelta(minutes=1))
                self.assertEqual((current["st"],current["hg"],current["ag"]), (short,*score))
                self.assertEqual(current["observed"],now.isoformat())
                self.assertFalse(current["stale"])
        record["fixture"]["status"]["short"] = "2H"
        with patch.object(match_state, "observed_fixture", return_value=(record,now)):
            self.assertTrue(match_state.state(match,now+timedelta(minutes=9))["stale"])
            self.assertIsNone(match_state.state(dict(match,hg=2,ag=1),now+timedelta(minutes=9)))

    def test_uses_freshest_identity_matched_source(self):
        now = datetime(2026,12,10,20,tzinfo=timezone.utc)
        match = {"id":"42", "league":"39", "hk":"1", "ak":"2", "kickoff":now.isoformat()}
        row = {"fixture":{"id":42,"date":now.isoformat(),"status":{"short":"HT"}},
               "league":{"id":39},"teams":{"home":{"id":1},"away":{"id":2}}}
        wrong = dict(row, league={"id":41})
        with patch.object(match_state.match_data,"read_observed",return_value=([wrong],int(now.timestamp()))):
            with patch.object(match_state.league_seo,"cache_observed",return_value=([row],int(now.timestamp())-1)):
                self.assertEqual(match_state.observed_fixture(match)[0], row)


    def test_newer_fixture_payload_supersedes_older_detail_cache(self):
        from match_center import fixture_detail
        now = datetime(2026,12,10,20,tzinfo=timezone.utc)
        inline = {"events":[{"type":"corrected"}]}
        older = [{"type":"earlier"}]
        with patch.object(match_state.match_data,"read_observed",return_value=(older,int(now.timestamp())-30)):
            self.assertEqual(fixture_detail(inline,now,"fixtures/events",{"fixture":42}), inline["events"])
        with patch.object(match_state.match_data,"read_observed",return_value=(older,int(now.timestamp())+30)):
            self.assertEqual(fixture_detail(inline,now,"fixtures/events",{"fixture":42}), older)
