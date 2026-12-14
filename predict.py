#!/usr/bin/env python3
"""Build the predictions.

  python predict.py                     # API-Football if API_FOOTBALL_KEY is set, otherwise free openfootball data
  python predict.py --source openfootball
  python predict.py --backtest

Writes:
  docs/index.html, docs/data.json   public site: all fixtures, full predictions only for the daily free picks
  private/premium.json              every prediction with full details (served to paying members by server.py)
"""
import argparse, datetime as dt, json, os, sys
import archive_policy
import config, model, sources
from teams import team_info

HERE = os.path.dirname(os.path.abspath(__file__))
UTC = dt.timezone.utc


def is_big(name):
    low = name.lower()
    return any(k in low for k in config.BIG_CLUBS)


def build(data, now, source):
    leagues, matches, tmeta, injuries = data["leagues"], data["matches"], data["teams"], data["injuries"]
    now_s = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    until = (now + dt.timedelta(days=config.DAYS_AHEAD)).strftime("%Y-%m-%dT%H:%M:%SZ")
    since = (now - dt.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    upcoming = sorted([m for m in matches if m["hg"] is None and since <= m["kickoff"] < until and m["league"] in leagues],
                      key=lambda m: m["kickoff"])
    names = {k: v["name"] for k, v in tmeta.items()}

    # models: one per domestic league, one pooled model for international cups
    by_league = {}
    for m in matches:
        by_league.setdefault(m["league"], []).append(m)
    # real xG: use it only if it makes past predictions better (checked on real matches every build)
    xg_info = {"xg_used": False}
    model.XG_WEIGHT = 0.0
    bt = model.backtest(matches, leagues)
    have = sum(1 for m in matches if m["hg"] is not None and m.get("hx") is not None)
    if have >= 200 and config.XG_WEIGHT > 0:
        model.XG_WEIGHT = config.XG_WEIGHT
        bt_xg = model.backtest(matches, leagues)
        xg_info = {"xg_used": bool(bt_xg and bt and bt_xg["logloss"] < bt["logloss"]),
                   "logloss_goals": bt and bt["logloss"], "logloss_xg": bt_xg and bt_xg["logloss"]}
        if xg_info["xg_used"]:
            bt = bt_xg
        else:
            model.XG_WEIGHT = 0.0
    models = {lid: model.fit(ms, now_s) for lid, ms in by_league.items() if leagues.get(lid, {}).get("kind") == "league"}
    pooled = model.fit(matches, now_s) if any(leagues[m["league"]]["kind"] == "cup" for m in upcoming) else None
    stats = model.Stats(matches)
    tables = {lid: stats.table(matches, lid, meta["season"]) for lid, meta in leagues.items() if meta["kind"] == "league"}

    full = {}
    for m in upcoming:
        lid = m["league"]
        md = pooled if leagues[lid]["kind"] == "cup" else models.get(lid)
        if not md:
            continue
        inj = injuries.get(m["id"]) or injuries.get(str(m["id"])) or []
        out = lambda t: sum(1 if (i.get("type") or "").startswith("Missing") else 0.5 for i in inj if i["team"] == t)
        p = model.predict(md, m["hk"], m["ak"], absent=(out(m["hk"]), out(m["ak"])), effect=config.INJURY_EFFECT)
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

    # ---- archive: predictions frozen before kick-off, final scores attached afterwards
    archive = load_archive()
    by_id = {str(m["id"]): m for m in matches}
    for m in upcoming:
        mid = str(m["id"])
        if mid in full and mid not in archive and m["kickoff"] > now_s:          # only while the match has not started
            p = full[mid]
            archive[mid] = {"league": m["league"], "kickoff": m["kickoff"], "hk": m["hk"], "ak": m["ak"],
                            "home": m["home"], "away": m["away"], "free": mid in free,
                            **{k: p[k] for k in ("pH", "pD", "pA", "score", "o25", "btts", "xh", "xa", "tip")}}
    backfill(archive, matches, leagues, now)
    live = sources.load_live()
    for mid, a in archive.items():
        src = by_id.get(mid)
        if mid in data.get("archive_status", {}):
            archive_policy.block(a)
        elif mid in live:
            archive_policy.settle_live(a, live[mid], now)
        elif src:
            archive_policy.settle(a, src["kickoff"], src["status"], (src["hg"], src["ag"]), now)
    cutoff = (now - dt.timedelta(days=60)).strftime("%Y-%m-%dT%H:%M:%SZ")
    archive = {k: v for k, v in archive.items() if v["kickoff"] >= cutoff}
    done = [dict(v, id=k) for k, v in archive.items() if archive_policy.eligible(v, now)]
    past_days = sorted({v["kickoff"][:10] for v in done})[-7:]
    past = sorted([v for v in done if v["kickoff"][:10] in past_days], key=lambda v: v["kickoff"])

    teams = {}
    def team(k, fallback):
        if k not in teams:
            nm = (tmeta.get(k) or {}).get("name") or fallback
            short, code, c1, c2 = team_info(nm)
            logo = (tmeta.get(k) or {}).get("logo") or (f"https://media.api-sports.io/football/teams/{k}.png" if str(k).isdigit() else None)
            teams[k] = [short, code, c1, c2, logo]
    pub = []
    for m in upcoming:
        mid = str(m["id"])
        if mid not in full:
            continue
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
    for lid, meta in leagues.items():
        ms = by_league.get(lid, [])
        fin = [m["kickoff"] for m in ms if m["hg"] is not None]
        lstat.append({"id": lid, "name": meta["name"], "country": meta["country"], "season": meta["season"],
                      "matches": len(ms), "finished": len(fin), "last": max(fin) if fin else None,
                      "upcoming": sum(1 for m in upcoming if m["league"] == lid),
                      "xg": sum(1 for m in ms if m.get("hx") is not None)})
    public["_status"] = {"league_status": lstat, **xg_info}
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
        as_of = day + "T00:00:00Z"
        models, pooled = {}, None
        for m in ms:
            lid = m["league"]
            if leagues[lid]["kind"] == "cup":
                if pooled is None:
                    pooled = model.fit(matches, as_of) or False
                md = pooled
            else:
                if lid not in models:
                    models[lid] = model.fit(by_league.get(lid, []), as_of)
                md = models[lid]
            if not md:
                continue
            p = model.predict(md, m["hk"], m["ak"])
            if not p.get("known"):
                continue
            archive[str(m["id"])] = {"league": lid, "kickoff": m["kickoff"], "hk": m["hk"], "ak": m["ak"],
                                     "home": m["home"], "away": m["away"], "free": False, "bf": True,
                                     **{k: p[k] for k in ("pH", "pD", "pA", "score", "o25", "btts", "xh", "xa", "tip")}}
            n += 1
    if n:
        print(f"  past results: {n} matches from recent days predicted with data from before each day")
    return n


ARCHIVE = os.path.join(HERE, "private", "archive.json")


def load_archive():
    try:
        with open(ARCHIVE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_archive(archive):
    os.makedirs(os.path.dirname(ARCHIVE), exist_ok=True)
    tmp = ARCHIVE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(archive, f, ensure_ascii=False)
    os.replace(tmp, ARCHIVE)


PUBLIC_DIR = os.environ.get("PUBLIC_DIR", os.path.join(HERE, "docs"))


def write(public, premium, out=None, private=os.path.join(HERE, "private")):
    out = out or PUBLIC_DIR
    os.makedirs(out, exist_ok=True); os.makedirs(private, exist_ok=True)
    public_tmp = os.path.join(out, "data.json.tmp")
    with open(public_tmp, "w", encoding="utf-8") as f:
        json.dump(public, f, ensure_ascii=False)
    os.replace(public_tmp, os.path.join(out, "data.json"))
    tmp = os.path.join(private, "premium.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(premium, f, ensure_ascii=False)
    os.replace(tmp, os.path.join(private, "premium.json"))
    tpl = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()
    i18n = open(os.path.join(HERE, "i18n.js"), encoding="utf-8").read().replace("</", "<\\/")
    blob = json.dumps(public, ensure_ascii=False).replace("</", "<\\/")
    html = tpl.replace("/*__I18N__*/", i18n).replace("/*__DATA__*/null", blob)
    tmp = os.path.join(out, "index.html.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(html)
    os.replace(tmp, os.path.join(out, "index.html"))


def run(source="auto", now=None):
    observed_run = now is None
    now = now or dt.datetime.now(UTC)
    key = os.environ.get("API_FOOTBALL_KEY", "")
    src = source if source != "auto" else ("api-football" if key else "openfootball")
    print(f"[{now:%Y-%m-%d %H:%M}Z] source: {src}")
    data = sources.load_api_football(key, now) if src == "api-football" else sources.load_openfootball(now)
    print(f"  leagues: {len(data['leagues'])}  matches: {len(data['matches'])}  finished: {sum(m['hg'] is not None for m in data['matches'])}")
    evidence = None
    if observed_run and src == "api-football":
        import forecast_evidence
        if forecast_evidence.enabled():
            try:
                evidence = forecast_evidence.digest(data), dt.datetime.now(UTC)
            except (TypeError, ValueError):
                print("Forecast evidence unavailable for this build")
    public, premium, archive = build(data, now, src)
    status = public.pop("_status")
    write(public, premium)
    save_archive(archive)
    if evidence:
        issued = dt.datetime.now(UTC)
        try:
            forecast_evidence.capture(forecast_evidence.default_path(), public, premium, *evidence, issued)
        except (OSError, ValueError, forecast_evidence.sqlite3.Error):
            print("Forecast evidence paused")
    info = {"source": src, "leagues": len(data["leagues"]), "matches": len(data["matches"]),
            "upcoming": len(public["matches"]), "free": sum(1 for m in public["matches"] if m.get("free")),
            "past": len(public["past"]), "accuracy": (public["backtest"] or {}).get("acc"), **data.get("api", {}), **status}
    print(f"  upcoming: {info['upcoming']}  free: {info['free']}  past results shown: {info['past']}")
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["auto", "api-football", "openfootball"], default="auto")
    ap.add_argument("--now", help="pretend the current UTC time is this ISO datetime (testing)")
    ap.add_argument("--backtest", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.fromisoformat(a.now).replace(tzinfo=UTC) if a.now else None
    if a.backtest:
        now = now or dt.datetime.now(UTC)
        key = os.environ.get("API_FOOTBALL_KEY", "")
        src = a.source if a.source != "auto" else ("api-football" if key else "openfootball")
        data = sources.load_api_football(key, now) if src == "api-football" else sources.load_openfootball(now)
        bt = model.backtest(data["matches"], data["leagues"]); bt.pop("recent")
        print(json.dumps(bt, indent=2)); return
    run(a.source, now)


if __name__ == "__main__":
    main()
