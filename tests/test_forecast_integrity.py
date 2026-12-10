import datetime as dt
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import config
import forecast_integrity as integrity
import model
import predict
import seo
import server
import sources


UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 10, 12, tzinfo=UTC)


def match(mid, kickoff, *, observed=None, score=(1, 0), status="FT"):
    receipt = observed if observed is not None else kickoff + dt.timedelta(hours=2)
    return {
        "id": mid, "league": "1", "season": 2026, "hk": "h", "ak": "a",
        "home": "North Town", "away": "South Town", "kickoff": integrity.timestamp(kickoff),
        "fixture_observed_at": integrity.timestamp(receipt), "result_observed_at": integrity.timestamp(receipt),
        "hg": score[0], "ag": score[1], "status": status, "result_source": "fixture-test",
    }


def history(now):
    return [match(str(i), now - dt.timedelta(days=i+10), score=(i % 3, (i+1) % 3))
            for i in range(45)]


def snapshot(now):
    return {
        "leagues": {"1": {"kind": "league", "name": "Fixture League", "country": "Fixture",
                          "season": 2026, "cc": "ZZ"}},
        "teams": {}, "injuries": {},
        "matches": history(now) + [
            match("500", now + dt.timedelta(days=1), observed=now - dt.timedelta(minutes=1),
                  score=(None, None), status="NS"),
            match("501", now - dt.timedelta(days=1)),
            match("502", now + dt.timedelta(days=162), observed=now - dt.timedelta(minutes=1)),
        ],
    }


class IntegrityTests(unittest.TestCase):
    def test_result_constraints_and_late_correction(self):
        start = NOW - dt.timedelta(hours=3)
        valid = match("10", start)
        self.assertTrue(integrity.eligible_result(valid, NOW))
        for bad in (match("10", NOW + dt.timedelta(days=160), observed=NOW),
                    match("10", NOW - dt.timedelta(minutes=89), observed=NOW),
                    match("10", start, observed=NOW + dt.timedelta(seconds=1)),
                    match("10", start, score=(1, None)), match("10", start, score=(True, 0)),
                    match("10", start, score=(1, -1)), match("10", start, status="LIVE"),
                    {**valid, "kickoff": "2026-12-10T00:00:00"}):
            self.assertFalse(integrity.eligible_result(bad, NOW), bad)
        unknown = {k: v for k, v in valid.items() if k != "result_observed_at"}
        self.assertFalse(integrity.eligible_result(unknown, NOW))
        self.assertTrue(integrity.eligible_result(unknown, NOW, historical=True))
        self.assertIsNone(integrity.live_result(
            {"ko": valid["kickoff"], "st": "FT", "ft": [1, 0]}, NOW))
        self.assertFalse(sources.display_live(
            {"ko": valid["kickoff"], "st": "FT", "ft": [1, None], "observed_at": valid["result_observed_at"]}, NOW))

    def test_fit_rejects_post_cutoff_results_and_xg(self):
        base = history(NOW)
        late = match("late", NOW - dt.timedelta(days=4), observed=NOW + dt.timedelta(hours=1), score=(6, 0))
        early_started = match("ongoing", NOW - dt.timedelta(minutes=5), observed=NOW, score=(10, 0))
        stamp = integrity.timestamp(NOW)
        with patch.object(model, "XG_WEIGHT", 0.5):
            contaminated = [{**m, "hx": 9, "ax": 0, "xg_observed_at": late["result_observed_at"]} for m in base]
            self.assertEqual(model.fit(base, stamp), model.fit(contaminated + [late, early_started], stamp))
        report = model.backtest(base + [late, early_started], snapshot(NOW)["leagues"], as_of=NOW)
        self.assertEqual(report["to"], "2026-11-30")

    def test_grid_guard_preserves_baseline_for_valid_score(self):
        fitted = model.fit(history(NOW), integrity.timestamp(NOW))
        p = model.predict(fitted, "h", "a")
        self.assertAlmostEqual(p["pH"] + p["pD"] + p["pA"], 1, delta=.002)
        self.assertEqual(p, model.predict(fitted, "h", "a"))
        with self.assertRaises(model.InvalidScoreGrid):
            model.predict({**fitted, "base": 20, "rho": -.25}, "h", "a")

    def test_colliding_fixtures_and_late_features(self):
        data = snapshot(NOW)
        scheduled = data["matches"][-3]
        self.assertFalse(any(m["id"] == "500" for m in predict.prepare_matches(
            [scheduled, {**scheduled, "ak": "different"}], NOW)))
        data["injuries"]["500"] = [{"team": "h", "name": "Late report", "type": "Missing",
                                     "observed_at": integrity.timestamp(NOW + dt.timedelta(seconds=1))}]
        p = predict.build(data, NOW, "test")[1]["matches"]["500"]
        self.assertEqual(p["det"]["inj"], [[], []])
        self.assertNotIn("502", predict.build(data, NOW, "test")[1]["matches"])
        contaminated = {**scheduled, "hg": 99, "ag": 0}
        self.assertIsNone(predict.prepare_matches([contaminated], NOW)[0]["hg"])

    def test_issuance_backfill_legacy_database_and_replay(self):
        now = dt.datetime.now(UTC) - dt.timedelta(seconds=2)
        data = snapshot(now)
        legacy = {"41": {**data["matches"][0], "kickoff": integrity.timestamp(now - dt.timedelta(days=120)),
                         "free": False}}
        inputs = {"data": data, "cutoff": integrity.timestamp(now), "archive": legacy, "source": "test",
                  "settings": {key: getattr(config, key) for key in predict.REPLAY_SETTINGS}}
        outputs = predict.replay_outputs(inputs)
        self.assertIsNone(outputs[2]["501"].get("issued_at"))
        self.assertEqual(outputs[2]["501"]["forecast_kind"], "backfill")
        self.assertNotIn("issued_at", outputs[2]["41"])
        with TemporaryDirectory() as scratch:
            archive = str(Path(scratch, "archive.json"))
            with patch.multiple(predict, ARCHIVE=archive, PUBLIC_DIR=str(Path(scratch, "public"))):
                predict.publish_run(inputs, outputs, "sample")
                self.assertTrue(predict.verify_replay(archive, "sample"))
                published = predict.load_archive()
                self.assertEqual(published["41"]["forecast_kind"], "legacy_unknown")
                self.assertIsNone(published["501"].get("issued_at"))
                live = published["500"]
                self.assertTrue(integrity.parse_time(live["feature_cutoff_at"])
                                <= integrity.parse_time(live["issued_at"])
                                < integrity.parse_time(live["forecast_kickoff"]))
                with integrity.journal(archive) as conn:
                    self.assertEqual(conn.execute("SELECT count(*) FROM forecasts").fetchone()[0], 2)
                    self.assertEqual(json.loads(conn.execute("SELECT payload FROM legacy_archive").fetchone()[0]),
                                     legacy["41"])
                    self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                with patch.object(predict, "write", side_effect=OSError("fixture disk failure")):
                    with self.assertRaises(OSError):
                        predict.publish_run(inputs, predict.replay_outputs(inputs), "failed")
                with integrity.journal(archive) as conn:
                    self.assertEqual(conn.execute("SELECT count(*) FROM forecasts WHERE run_id='failed'").fetchone()[0], 0)

    def test_result_revision_chain_rejects_stale_updates(self):
        start = NOW - dt.timedelta(hours=5)
        first = match("10", start, observed=NOW - dt.timedelta(hours=2))
        revised = match("10", start, observed=NOW, score=(2, 0))
        identical_refresh = {**revised, "result_observed_at": integrity.timestamp(NOW + dt.timedelta(seconds=1))}
        key = integrity.fixture_key("test", "10", "1", "h", "a")
        with TemporaryDirectory() as scratch, integrity.journal(str(Path(scratch, "archive.json"))) as conn:
            stamps = integrity.timestamp(NOW)
            integrity.record_revisions(conn, [(key, first), (key, revised), (key, first)], stamps)
            integrity.use_result_history([identical_refresh], "test", conn, NOW + dt.timedelta(seconds=1))
            self.assertEqual(identical_refresh["result_observed_at"], revised["result_observed_at"])
            self.assertEqual(conn.execute("SELECT home_goals FROM result_revisions ORDER BY id").fetchall(), [(1,), (2,)])
        entry = {"hk": "h", "ak": "a", "issued_at": integrity.timestamp(start + dt.timedelta(seconds=1))}
        self.assertTrue(predict.apply_result(entry, revised, NOW))
        self.assertFalse(entry["pre_kickoff_verified"])
        self.assertFalse(predict.apply_result(entry, first, NOW))

    def test_live_worker_keeps_only_observed_results_and_applies_match_identity(self):
        kickoff = NOW - dt.timedelta(hours=2)
        issued = integrity.timestamp(kickoff - dt.timedelta(minutes=3))
        start = integrity.timestamp(kickoff)
        observations = {
            "10": {"ko": start, "st": "FT", "ft": [2, 1], "observed_at": integrity.timestamp(NOW),
                   "league": "1", "hk": "h", "ak": "a"},
            "11": {"ko": integrity.timestamp(NOW + dt.timedelta(days=1)), "st": "FT",
                   "ft": [9, 0], "observed_at": integrity.timestamp(NOW), "league": "1", "hk": "h", "ak": "a"},
            "12": {"ko": start, "st": "FT", "ft": [1, 1], "observed_at": integrity.timestamp(NOW),
                   "league": "1", "hk": "elsewhere", "ak": "a"},
        }
        with TemporaryDirectory() as scratch:
            archive = str(Path(scratch, "archive.json"))
            with patch.object(predict, "ARCHIVE", archive), patch.object(sources, "LIVE_FILE", str(Path(scratch, "live.json"))), \
                 patch.object(server, "_public_kickoffs", return_value=({"10": start}, {"1"})), \
                 patch.object(server, "_save_live_status"), patch.object(server, "read_status", return_value={}), \
                 patch.object(server, "setting", return_value=""):
                predict.save_archive({k: {"kickoff": start, "hk": "h", "ak": "a", "league": "1", "issued_at": issued,
                                          "forecast_kind": "live"} for k in observations})
                server.live_tick(NOW, fetch=lambda _days: observations)
                stored = predict.load_archive()
                self.assertEqual(stored["10"]["hg"], 2)
                self.assertTrue(stored["10"]["pre_kickoff_verified"])
                self.assertNotIn("hg", stored["11"])
                self.assertNotIn("hg", stored["12"])
                self.assertNotIn("11", sources.load_live())

    def test_existing_public_snapshot_drops_future_results_without_writes(self):
        with TemporaryDirectory() as scratch:
            file = Path(scratch, "data.json")
            data = {"matches": [], "generated": integrity.timestamp(NOW),
                    "last_result": "2027-05-21T15:30:00Z", "backtest": {"to": "2027-05-21"},
                    "past": [{"kickoff": "2027-05-21T15:30:00Z"}]}
            file.write_text(json.dumps(data))
            cropped, raw = seo.public_snapshot(scratch, scratch)
            self.assertIsNone(cropped["backtest"])
            self.assertIsNone(cropped["last_result"])
            self.assertEqual(json.loads(raw)["past"], [])
            self.assertEqual(json.loads(file.read_text()), data)


if __name__ == "__main__":
    unittest.main()
