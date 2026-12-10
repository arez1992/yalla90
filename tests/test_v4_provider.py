from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from research.v4 import inference, provenance, provider, provider_features as features, shadow
from research.v4.cache import BudgetUnavailable, Cache


class ProviderTests(unittest.TestCase):
    def test_status_reports_quota_without_returning_account_fields(self):
        api = provider.Provider("synthetic-test-key")
        raw = json.dumps({"response": {"account": {"email": "unused@example.test"},
                          "subscription": {"plan": "test", "active": True},
                          "requests": {"limit_day": 500, "current": 30}}}).encode()
        with patch.object(api, "read", return_value=(raw, {"x-ratelimit-remaining": "4", "x-ratelimit-requests-remaining": "465"})):
            status = api.status()
        self.assertEqual(status["remaining"], 465)
        self.assertEqual(status["rate_remaining"], 4)
        self.assertNotIn("account", status)
        with self.assertRaises(ValueError):
            provider.Provider(None)

    def test_pages_resume_and_protect_production_reserve(self):
        class Fake:
            def __init__(self):
                self.calls = []

            def status(self):
                return {"remaining": 504, "rate_remaining": 10}

            def acquire(self, endpoint, params):
                page = params["page"]
                self.calls.append(page)
                body = {"response": [page], "paging": {"current": page, "total": 3}}
                return json.dumps(body).encode(), 503 - page

        with tempfile.TemporaryDirectory() as root:
            cache = Cache(Path(root) / "cache.db")
            api = Fake()
            run = provider.Run(cache, api, 9, 301)
            with self.assertRaises(BudgetUnavailable):
                list(run.pages("players", {}, paginated=True))
            self.assertEqual(api.calls, [1, 2])
            self.assertEqual(next(run.pages("players", {}, paginated=True))[::2], ([1], True))
            self.assertEqual(api.calls, [1, 2])

    def test_team_statistics_accepts_documented_object(self):
        with tempfile.TemporaryDirectory() as root:
            cache = Cache(Path(root) / "cache.db")
            day = datetime.now(timezone.utc).date().isoformat()
            body = {"response": {"team": {"id": 1}}}
            def acquire(endpoint, params):
                return json.dumps(body).encode(), 499

            result, _, cached = cache.get("teams/statistics", {"team": 1}, remaining=500,
                                          transport=acquire, quota_day=day, cap=1)
            self.assertEqual(result, body)
            self.assertFalse(cached)
            self.assertTrue(cache.get("teams/statistics", {"team": 1})[2])

    def test_statistics_require_identity_and_point_in_time_receipts(self):
        kick = datetime(2025, 1, 2, tzinfo=timezone.utc)
        fixture = {"fixture": {"id": 3, "date": kick.isoformat(), "status": {"short": "FT"}},
                   "teams": {"home": {"id": 1}, "away": {"id": 2}},
                   "score": {"fulltime": {"home": 1, "away": 0}}}
        teams = [
            {"team": {"id": 1}, "statistics": [{"type": "Total Shots", "value": 0},
                                               {"type": "Expected Goals", "value": None}]},
            {"team": {"id": 2}, "statistics": [{"type": "expected_goals", "value": "1.25"}]},
        ]
        seen = kick + timedelta(hours=2)
        rows = features.previous_fixture(fixture, teams, seen, seen)
        self.assertEqual(features.rolling_team_features(rows, 4, 1, seen),
                         {"shots": {"mean": 0, "count": 1}, "xga": {"mean": 1.25, "count": 1}})
        self.assertEqual(features.rolling_team_features(rows, 3, 1, seen), {})
        self.assertEqual(features.rolling_team_features(rows, 4, 1, seen-timedelta(seconds=1)), {})
        self.assertEqual(features.previous_fixture(fixture, teams[:1]*2, seen, seen), ())
        self.assertEqual(features.previous_fixture(fixture, teams, kick, seen), ())

    def test_shadow_pair_settles_and_rejects_invalid_grid(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        kickoff = now + timedelta(hours=24)
        key = provenance.fixture_key("api-football", 3, 39, 1, 2)
        fixture = {"fixture": {"id": 3, "date": kickoff.isoformat(), "status": {"short": "NS"}},
                   "teams": {"home": {"id": 1}, "away": {"id": 2}}, "league": {"id": 39}}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "journal.db"
            with provenance.journal(path) as db, patch.object(provenance, "clock", return_value=now):
                receipt, _ = provenance.receive(db, "fixtures",
                    lambda: json.dumps({"response": [fixture]}).encode())
                target = provenance.revision(db, receipt, key, scheduled=kickoff.isoformat(), status="NS")
            baseline = ("baseline", lambda _: inference.forecast((1.1, 1.0), -.1))
            challenger = ("challenger", lambda _: inference.forecast((1.3, 1.0), -.1))
            with patch.object(provenance, "clock", return_value=now):
                with self.assertRaises(ValueError):
                    shadow.capture(path, key, target, now, {"feature_events": []},
                                   baseline, ("bad", lambda _: {"grid": [[1]]}))
                pair = shadow.capture(path, key, target, now, {"feature_events": []},
                                      baseline, challenger)
            fixture["fixture"].update(status={"short": "FT"}, actual_kickoff=kickoff.isoformat())
            fixture["score"] = {"fulltime": {"home": 1, "away": 0}}
            final = kickoff + timedelta(hours=2)
            with provenance.journal(path) as db, patch.object(provenance, "clock", return_value=final):
                self.assertEqual(db.execute("SELECT count(*) FROM v3_forecasts").fetchone()[0], 2)
                receipt, _ = provenance.receive(db, "fixtures",
                    lambda: json.dumps({"response": [fixture]}).encode())
                observation = provenance.revision(db, receipt, key, scheduled=kickoff.isoformat(),
                                                  status="FT", actual=kickoff.isoformat(), score=[1, 0])
                self.assertEqual(shadow.evaluate(db, pair, observation)["observation"], observation)
