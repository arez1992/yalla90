#!/usr/bin/env python3
"""Build the predictions.

  python predict.py                     # API-Football if API_FOOTBALL_KEY is set, otherwise free openfootball data
  python predict.py --source openfootball
  python predict.py --backtest

Writes:
  docs/index.html, docs/data.json   public site: all fixtures, full predictions only for the daily free picks
  private/premium.json              every prediction with full details (served to paying members by server.py)
"""
import argparse, datetime as dt, json, os, sys, uuid, zlib
import config, model, sources
import forecast_integrity as integrity
from teams import team_info

HERE = os.path.dirname(os.path.abspath(__file__))
UTC = dt.timezone.utc


def is_big(name):
    low = name.lower()
    return any(k in low for k in config.BIG_CLUBS)


def observed_before(value, cutoff):
    observed = integrity.parse_time(value)
    return observed is not None and observed <= cutoff


def prepare_matches(matches, now):
    # Duplicate IDs are safe only when they agree or one is a strictly newer observation of the same fixture.
    known, conflicts = {}, set()
    for m in matches:
        key = str(m["id"])
        if not observed_before(m.get("fixture_observed_at"), now) or integrity.parse_time(m.get("kickoff")) is None:
            continue
        old = known.get(key)
        if old is not None:
            if (m["league"], m["hk"], m["ak"]) != (old["league"], old["hk"], old["ak"]):
                conflicts.add(key)
                continue
            old_at = integrity.parse_time(old["fixture_observed_at"])
            new_at = integrity.parse_time(m["fixture_observed_at"])
            if new_at < old_at:
                continue
            if new_at == old_at and m != old:
                conflicts.add(key)
                continue
        known[key] = m
    prepared = []
    for key, m in known.items():
        if key in conflicts:
            continue
        if m.get("status") in integrity.FINAL:
            if integrity.eligible_result(m, now):
                prepared.append(dict(m))
        else:
            prepared.append({**m, "hg": None, "ag": None})
    return prepared


def forecast_payload(p):
    return {k: p[k] for k in ("pH", "pD", "pA", "score", "o25", "btts", "xh", "xa", "tip")}


def apply_result(entry, result, cutoff):
    if (not integrity.eligible_result(result, cutoff)
            or (entry["hk"], entry["ak"]) != (result.get("hk"), result.get("ak"))):
        return False
    previous = integrity.parse_time(entry.get("result_observed_at"))
    current = integrity.parse_time(result["result_observed_at"])
    if previous and current <= previous:
        return False
    new = {k: result[k] for k in ("hg", "ag", "result_observed_at", "result_source")}
    new.update(result_kickoff=result["kickoff"], result_status=result["status"], result_quarantined=False)
    if issued := integrity.parse_time(entry.get("issued_at")):
        new["pre_kickoff_verified"] = issued < integrity.parse_time(result["kickoff"])
    if all(entry.get(k) == v for k, v in new.items()):
        return False
    entry.update(new)
    return True


def visible_result(entry, now):
    if entry.get("result_quarantined"):
        return False
    # Previously stored historical results survive, with no inferred receipt or issuance timestamp.
    if "result_observed_at" not in entry:
        ready = integrity.result_ready(entry.get("kickoff"))
        return ready is not None and ready <= now and integrity.score_pair((entry.get("hg"), entry.get("ag")))
    return integrity.eligible_result({
        **entry, "kickoff": entry.get("result_kickoff"), "status": entry.get("result_status"),
    }, now)


def build(data, now, source, *, archive_snapshot=None):
    leagues, tmeta, injuries = data["leagues"], data["teams"], data["injuries"]
    matches = prepare_matches(data["matches"], now)
    for m in matches:
        if not integrity.eligible_xg(m, now):
            for key in ("hx", "ax", "xg_observed_at", "xg_source"):
                m.pop(key, None)
    now_s = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    until = (now + dt.timedelta(days=config.DAYS_AHEAD)).strftime("%Y-%m-%dT%H:%M:%SZ")
    since = (now - dt.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    upcoming = sorted((m for m in matches if m["status"] in sources.LIVE_ST | {"NS", "TBD"}
                       and since <= m["kickoff"] < until and m["league"] in leagues),
                      key=lambda m: (m["kickoff"], str(m["id"])))
    names = {k: v["name"] for k, v in tmeta.items()}

    # models: one per domestic league, one pooled model for international cups
    by_league = {}
    for m in matches:
        by_league.setdefault(m["league"], []).append(m)
    # real xG: use it only if it makes past predictions better (checked on real matches every build)
    xg_info = {"xg_used": False}
    model.XG_WEIGHT = 0.0
    bt = model.backtest(matches, leagues, as_of=now, historical=False)
    have = sum(1 for m in matches if m["hg"] is not None and m.get("hx") is not None)
    if have >= 200 and config.XG_WEIGHT > 0:
        model.XG_WEIGHT = config.XG_WEIGHT
        bt_xg = model.backtest(matches, leagues, as_of=now, historical=False)
        xg_info = {"xg_used": bool(bt_xg and bt and bt_xg["logloss"] < bt["logloss"]),
                   "logloss_goals": bt and bt["logloss"], "logloss_xg": bt_xg and bt_xg["logloss"]}
        if xg_info["xg_used"]:
            bt = bt_xg
        else:
            model.XG_WEIGHT = 0.0
    models = {lid: model.fit(ms, integrity.timestamp(now), historical=False) for lid, ms in by_league.items() if leagues.get(lid, {}).get("kind") == "league"}
    pooled = model.fit(matches, integrity.timestamp(now), historical=False) if any(leagues[m["league"]]["kind"] == "cup" for m in upcoming) else None
    stats = model.Stats(matches)
    tables = {lid: stats.table(matches, lid, meta["season"]) for lid, meta in leagues.items() if meta["kind"] == "league"}

    full = {}
    invalid_grids = 0
    for m in upcoming:
        if (m["status"] != "NS" or m.get("kickoff_estimated") or integrity.parse_time(m["kickoff"]) <= now):
            continue
        lid = m["league"]
        md = pooled if leagues[lid]["kind"] == "cup" else models.get(lid)
        if not md:
            continue
        inj = [i for i in injuries.get(str(m["id"]), [])
               if observed_before(i.get("observed_at"), now)]
        out = lambda t: sum(1 if (i.get("type") or "").startswith("Missing") else 0.5 for i in inj if i["team"] == t)
        try:
            p = model.predict(md, m["hk"], m["ak"], absent=(out(m["hk"]), out(m["ak"])),
                              effect=config.INJURY_EFFECT)
        except model.InvalidScoreGrid:
            invalid_grids += 1
            continue
        tb = tables.get(lid, {})
        p["det"] = {
            "form": [stats.form(m["hk"], m["kickoff"]), stats.form(m["ak"], m["kickoff"])],
            "pos": [tb.get(m["hk"]), tb.get(m["ak"])],
            "avg": [stats.averages(m["hk"], m["kickoff"]), stats.averages(m["ak"], m["kickoff"])],
            "h2h": stats.h2h(m["hk"], m["ak"], m["kickoff"], names),
            "inj": [[{"n": i["name"], "r": i.get("reason"), "t": i.get("type")} for i in inj if i["team"] == m["hk"]],
                    [{"n": i["name"], "r": i.get("reason"), "t": i.get("type")} for i in inj if i["team"] == m["ak"]]],
        }
        full[str(m["id"])] = p

    # daily free picks: no big clubs, no top-of-table teams, no international cups
    free = set()
    by_day = {}
    for m in upcoming:
        if str(m["id"]) in full:
            by_day.setdefault(m["kickoff"][:10], []).append(m)
    for day, ms in by_day.items():
        ok = []
        for m in ms:
            p, lid = full[str(m["id"])], m["league"]
            tb = tables.get(lid, {})
            if leagues[lid]["kind"] != "league" or not p["known"]:
                continue
            if is_big(m["home"]) or is_big(m["away"]):
                continue
            if any((tb.get(t) or {}).get("rank", 99) <= config.FREE_EXCLUDE_TOP for t in (m["hk"], m["ak"])):
                continue
            ok.append((max(p["pH"], p["pA"]), m))
        ok.sort(key=lambda x: -x[0])
        picked, used = [], set()
        for _, m in ok:                       # one per league first
            if m["league"] not in used and len(picked) < config.FREE_PER_DAY:
                picked.append(m); used.add(m["league"])
        for _, m in ok:                       # then fill up
            if m not in picked and len(picked) < config.FREE_PER_DAY:
                picked.append(m)
        free |= {str(m["id"]) for m in picked}

    # Keep the disk archive complete, including legacy and superseded display rows.
    archive = {key: dict(row) for key, row in sorted((archive_snapshot or {}).items())}
    for a in archive.values():
        a.setdefault("forecast_kind", "legacy_backfill" if a.get("bf") else "legacy_unknown")
        if (a.get("hg") is not None and "result_observed_at" not in a
                and not visible_result(a, now)):
            a["result_quarantined"] = True
    for m in upcoming:
        mid = str(m["id"])
        if mid not in full:
            continue
        old = archive.get(mid)
        if old and (old["hk"], old["ak"]) != (m["hk"], m["ak"]):
            # Do not overwrite a legacy row if the provider reuses an identifier.
            continue
        if old and (old.get("hg") is not None or old.get("bf") or old.get("forecast_kind") == "live"):
            continue
        if old is None:
            archive[mid] = {"league": m["league"], "kickoff": m["kickoff"], "hk": m["hk"], "ak": m["ak"],
                            "home": m["home"], "away": m["away"], "free": mid in free,
                            "forecast_kind": "unverified_issue", **forecast_payload(full[mid])}
    backfill(archive, matches, leagues, now)
    for m in matches:
        entry = archive.get(str(m["id"]))
        if entry and entry.get("league") == m["league"]:
            apply_result(entry, m, now)
    done = [dict(v, id=k) for k, v in archive.items() if visible_result(v, now)]
    past_days = sorted({v["kickoff"][:10] for v in done})[-7:]
    past = sorted([v for v in done if v["kickoff"][:10] in past_days], key=lambda v: v["kickoff"])

    teams = {}
    def team(k, fallback):
        if k not in teams:
            nm = (tmeta.get(k) or {}).get("name") or fallback
            short, code, c1, c2 = team_info(nm)
            teams[k] = [short, code, c1, c2, (tmeta.get(k) or {}).get("logo")]
    pub = []
    for m in upcoming:
        mid = str(m["id"])
        team(m["hk"], m["home"]); team(m["ak"], m["away"])
        row = {"id": mid, "league": m["league"], "kickoff": m["kickoff"], "hk": m["hk"], "ak": m["ak"]}
        if mid in free:
            row.update(full[mid]); row["free"] = True
        pub.append(row)
    for r in (bt or {}).get("recent", []) + past:
        team(r["hk"], r["home"]); team(r["ak"], r["away"])
    played = [m["kickoff"] for m in matches if m["hg"] is not None]
    public = {
        "generated": now_s, "source": source, "last_result": max(played) if played else None,
        "leagues": {lid: {k: v for k, v in meta.items() if k in ("name", "country", "cc", "kind", "logo")}
                    for lid, meta in leagues.items()},
        "teams": teams, "matches": pub, "backtest": bt, "plans": config.PLANS,
        "past": [{k: v for k, v in p.items() if k not in ("home", "away")} for p in past],
    }
    premium = {"generated": now_s, "matches": full}
    # per-league status for the admin page
    lstat = []
    for lid, meta in sorted(leagues.items()):
        ms = by_league.get(lid, [])
        fin = [m["kickoff"] for m in ms if m["hg"] is not None]
        lstat.append({"id": lid, "name": meta["name"], "country": meta["country"], "season": meta["season"],
                      "matches": len(ms), "finished": len(fin), "last": max(fin) if fin else None,
                      "upcoming": sum(1 for m in upcoming if m["league"] == lid),
                      "xg": sum(1 for m in ms if m.get("hx") is not None)})
    public["_status"] = {"league_status": lstat, "invalid_score_grids": invalid_grids, **xg_info}
    return public, premium, archive


def backfill(archive, matches, leagues, now, days=7):
    """Fill the results section for recent days the site did not cover (e.g. before launch).
    Each match is predicted with a model fitted ONLY on matches played before that day started,
    so nothing from the result leaks in. Marked "bf" so the page can say how it was made."""
    today = now.strftime("%Y-%m-%d")
    start = (now - dt.timedelta(days=days)).strftime("%Y-%m-%d")
    todo = {}
    for m in matches:
        day = m["kickoff"][:10]
        if m["hg"] is None or not (start <= day <= today) or str(m["id"]) in archive or m["league"] not in leagues:
            continue
        todo.setdefault(day, []).append(m)
    if not todo:
        return 0
    by_league = {}
    for m in matches:
        by_league.setdefault(m["league"], []).append(m)
    n = 0
    for day, ms in sorted(todo.items()):
        as_of = integrity.timestamp(integrity.parse_time(day + "T00:00:00Z") - dt.timedelta(seconds=1))
        models, pooled = {}, None
        for m in ms:
            lid = m["league"]
            if leagues[lid]["kind"] == "cup":
                if pooled is None:
                    pooled = model.fit(matches, as_of, historical=False) or False
                md = pooled
            else:
                if lid not in models:
                    models[lid] = model.fit(by_league.get(lid, []), as_of, historical=False)
                md = models[lid]
            if not md:
                continue
            try:
                p = model.predict(md, m["hk"], m["ak"])
            except model.InvalidScoreGrid:
                continue
            if not p.get("known"):
                continue
            archive[str(m["id"])] = {"league": lid, "kickoff": m["kickoff"], "hk": m["hk"], "ak": m["ak"],
                                     "home": m["home"], "away": m["away"], "free": False, "bf": True,
                                     "forecast_kind": "backfill", "simulated_at": as_of,
                                     "feature_cutoff_at": as_of, **forecast_payload(p)}
            n += 1
    if n:
        print(f"  past results: {n} matches from recent days predicted with data from before each day")
    return n


ARCHIVE = os.path.join(HERE, "private", "archive.json")


def load_archive():
    try:
        with open(ARCHIVE, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save_archive(archive):
    os.makedirs(os.path.dirname(ARCHIVE), exist_ok=True)
    tmp = ARCHIVE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(archive, f, ensure_ascii=False)
    os.replace(tmp, ARCHIVE)


PUBLIC_DIR = os.environ.get("PUBLIC_DIR", os.path.join(HERE, "docs"))


def write(public, premium, out=None, private=os.path.join(HERE, "private"), *, before_publish=None):
    out = out or PUBLIC_DIR
    os.makedirs(out, exist_ok=True)
    os.makedirs(private, exist_ok=True)
    with open(os.path.join(HERE, "template.html"), encoding="utf-8") as f:
        tpl = f.read()
    with open(os.path.join(HERE, "i18n.js"), encoding="utf-8") as f:
        i18n = f.read().replace("</", "<\\/")
    blob = json.dumps(public, ensure_ascii=False, allow_nan=False).replace("</", "<\\/")
    html = tpl.replace("/*__I18N__*/", i18n).replace("/*__DATA__*/null", blob)
    files = [
        (os.path.join(out, "data.json"), blob),
        (os.path.join(private, "premium.json"), json.dumps(premium, ensure_ascii=False, allow_nan=False)),
        (os.path.join(out, "index.html"), html),
    ]
    try:
        for path, content in files:
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                f.write(content)
        if before_publish:
            before_publish()
        for path, _ in files:
            os.replace(path + ".tmp", path)
    finally:
        for path, _ in files:
            if os.path.exists(path + ".tmp"):
                os.remove(path + ".tmp")


REPLAY_SETTINGS = ("DAYS_AHEAD", "FREE_PER_DAY", "FREE_EXCLUDE_TOP", "BIG_CLUBS",
                   "INJURY_EFFECT", "XG_WEIGHT", "PLANS")


def replay_outputs(inputs):
    previous = {key: getattr(config, key) for key in REPLAY_SETTINGS}
    try:
        for key in REPLAY_SETTINGS:
            setattr(config, key, inputs["settings"][key])
        return build(inputs["data"], integrity.parse_time(inputs["cutoff"]), inputs["source"],
                     archive_snapshot=inputs["archive"])
    finally:
        for key, value in previous.items():
            setattr(config, key, value)


def verify_replay(archive_path, run_id):
    from contextlib import closing
    from pathlib import Path
    import sqlite3

    path = Path(archive_path).with_name("forecast-provenance.sqlite3").resolve()
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as conn:
        row = conn.execute("SELECT inputs,expected_digest,engine FROM replay_runs WHERE id=?", (run_id,)).fetchone()
    if row is None:
        raise ValueError(f"Unknown replay run {run_id}")
    if row[2] != integrity.engine_revision():
        raise ValueError("Replay requires the recorded engine revision")
    return integrity.digest(replay_outputs(json.loads(zlib.decompress(row[0])))) == row[1]


def metadata(run_id, key, kickoff, cutoff, *, issued_at=None, simulated_at=None):
    kind = "live" if issued_at is not None else "backfill"
    record = {"forecast_id": integrity.digest([run_id, key, kind]), "forecast_kind": kind,
              "feature_cutoff_at": cutoff, "forecast_kickoff": kickoff, "model_version": integrity.BASELINE}
    if issued_at is not None:
        record["issued_at"] = issued_at
    else:
        record["simulated_at"] = simulated_at
    return record


def publish_run(inputs, outputs, run_id):
    public, premium, archive = outputs
    cutoff = integrity.parse_time(inputs["cutoff"])
    before_publication = dt.datetime.now(UTC)
    if cutoff > before_publication:
        raise ValueError("Feature cutoff is later than the publication clock")
    fixtures = {str(m["id"]): m for m in prepare_matches(inputs["data"]["matches"], cutoff)}
    replay_digest = integrity.digest(outputs)
    stale = {mid for mid in premium["matches"] if integrity.parse_time(fixtures[mid]["kickoff"]) <= before_publication}
    for mid in stale:
        premium["matches"].pop(mid)
        if mid not in inputs["archive"]:
            archive.pop(mid, None)
    if stale:
        public["matches"] = [
            {k: row[k] for k in ("id", "league", "kickoff", "hk", "ak")} if row["id"] in stale else row
            for row in public["matches"]
        ]
    status = public.pop("_status")
    free_ids = {row["id"] for row in public["matches"] if row.get("free")}
    deadline = min((integrity.parse_time(fixtures[mid]["kickoff"]) for mid in premium["matches"]), default=None)

    def verify_deadline():
        if deadline is not None and dt.datetime.now(UTC) >= deadline:
            raise RuntimeError("Fixture crossed kickoff while staging forecasts; publication cancelled")

    # Persist prepared evidence first. A failed publication cannot yield an issued forecast.
    with integrity.journal(ARCHIVE) as conn:
        integrity.preserve_legacy(conn, inputs["archive"], integrity.timestamp(before_publication))
        integrity.record_run(conn, run_id, inputs["cutoff"], inputs, replay_digest)
    write(public, premium, private=os.path.dirname(ARCHIVE), before_publish=verify_deadline)
    publication_time = dt.datetime.now(UTC)
    issued_at = integrity.timestamp(publication_time)
    with integrity.journal(ARCHIVE) as conn:
        for mid, p in premium["matches"].items():
            fixture = fixtures[mid]
            if not cutoff <= publication_time < integrity.parse_time(fixture["kickoff"]):
                continue
            key = integrity.fixture_key(inputs["source"], mid, fixture["league"], fixture["hk"], fixture["ak"])
            provenance = metadata(run_id, key, fixture["kickoff"], inputs["cutoff"], issued_at=issued_at)
            integrity.record_forecast(conn, run_id, key, provenance, p)
            row = archive.get(mid)
            if (row and row.get("hg") is None
                    and row.get("forecast_kind") in {"live", "unverified_issue"}
                    and (row["hk"], row["ak"]) == (fixture["hk"], fixture["ak"])):
                row.update(forecast_payload(p), **provenance, kickoff=fixture["kickoff"],
                           free=mid in free_ids)
        for mid, row in archive.items():
            if row.get("forecast_kind") == "backfill" and not row.get("forecast_id"):
                key = integrity.fixture_key(inputs["source"], mid, row["league"], row["hk"], row["ak"])
                stamp = row["feature_cutoff_at"]
                provenance = metadata(run_id, key, row["kickoff"], stamp, simulated_at=row["simulated_at"])
                integrity.record_forecast(conn, run_id, key, provenance, forecast_payload(row))
                row.update(provenance)
        integrity.record_revisions(conn, (
            (integrity.fixture_key(inputs["source"], mid, m["league"], m["hk"], m["ak"]), m) for mid, m in fixtures.items()
            if integrity.eligible_result(m, cutoff)
        ), issued_at)
    save_archive(archive)
    return {"source": inputs["source"], "leagues": len(inputs["data"]["leagues"]),
            "matches": len(fixtures), "upcoming": len(public["matches"]),
            "free": sum(bool(m.get("free")) for m in public["matches"]),
            "past": len(public["past"]), "accuracy": (public["backtest"] or {}).get("acc"),
            "forecast_run_id": run_id, **inputs["data"].get("api", {}), **status}


def run(source="auto"):
    with integrity.archive_lock(ARCHIVE):
        start = dt.datetime.now(UTC)
        key = os.environ.get("API_FOOTBALL_KEY", "")
        src = source if source != "auto" else ("api-football" if key else "openfootball")
        data = sources.load_api_football(key, start) if src == "api-football" else sources.load_openfootball(start)
        # Close the feature window after source acquisition and before fitting.
        closed_at = dt.datetime.now(UTC)
        with integrity.journal(ARCHIVE) as conn:
            integrity.use_result_history(data["matches"], src, conn, closed_at)
        cutoff = integrity.timestamp(closed_at)
        inputs = {"data": data, "cutoff": cutoff, "source": src, "archive": load_archive(),
                  "settings": {k: getattr(config, k) for k in REPLAY_SETTINGS}}
        return publish_run(inputs, replay_outputs(inputs), uuid.uuid4().hex)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["auto", "api-football", "openfootball"], default="auto")
    ap.add_argument("--now", help="Explicit UTC evaluation cutoff for --backtest")
    ap.add_argument("--backtest", action="store_true", help="Goals-only, outcome-based OpenFootball simulation")
    ap.add_argument("--verify-replay", metavar="RUN_ID", help="Read and verify a saved run without publishing")
    a = ap.parse_args()
    if a.verify_replay:
        if not verify_replay(ARCHIVE, a.verify_replay):
            raise SystemExit("Replay digest mismatch")
        print("Replay digest verified")
        return
    if a.now and not a.backtest:
        ap.error("--now is only supported for simulation with --backtest")
    if a.backtest:
        if a.source == "api-football":
            ap.error("Use OpenFootball for outcome-only history, or verify a captured live replay run")
        now = integrity.parse_time(a.now) if a.now else dt.datetime.now(UTC)
        if now is None or now > dt.datetime.now(UTC):
            ap.error("Use a past ISO datetime with a timezone")
        data = sources.load_openfootball(now)
        # Explicitly retrospective outcome dataset. It is never passed to the live builder.
        rows = [{k: v for k, v in m.items() if k != "result_observed_at"} for m in data["matches"]]
        model.XG_WEIGHT = 0.0
        report = model.backtest(rows, data["leagues"], as_of=now)
        print(json.dumps({"kind": "historical_simulation", "issued_at": None,
                          "evaluation_cutoff_at": integrity.timestamp(now), "metrics": report}, indent=2))
        return
    print(json.dumps(run(a.source), ensure_ascii=False))


if __name__ == "__main__":
    main()
