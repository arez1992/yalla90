"""Data sources. Both return the same normalized shape.

match = {id, league, season, hk, ak, home, away, kickoff (UTC ISO 'Z'), hg, ag, status}
league meta = {id: {name, country, cc, kind, logo, season}}
team meta   = {key: {name, logo}}
"""
import datetime as dt, hashlib, json, os, sys, time, urllib.parse, urllib.request
from zoneinfo import ZoneInfo
import config

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("CACHE_DIR", os.path.join(HERE, "cache"))
UTC = dt.timezone.utc
DONE = {"FT", "AET", "PEN"}
LIVE_ST = {"1H", "HT", "2H", "ET", "BT", "P", "LIVE", "INT"}
LIVE_FILE = os.path.join(HERE, "private", "live.json")
DROP = {"PST", "CANC", "ABD", "AWD", "WO", "SUSP", "INT"}


def iso_utc(d):
    return d.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------- API-Football
class QuotaLow(Exception):
    pass


class ApiFootball:
    def __init__(self, key, base=config.API_FOOTBALL_BASE):
        self.key, self.base = key, base.rstrip("/")
        self.calls, self.remaining = 0, None
        os.makedirs(CACHE, exist_ok=True)

    def get(self, path, ttl, keep=True, **params):
        """GET with disk cache. ttl in seconds (None = keep forever). keep=False: do not store the raw response."""
        q = urllib.parse.urlencode(sorted(params.items()))
        name = hashlib.sha1(f"{path}?{q}".encode()).hexdigest()[:20] + ".json"
        fp = os.path.join(CACHE, name)
        if os.path.exists(fp) and (ttl is None or time.time() - os.path.getmtime(fp) < ttl):
            with open(fp, encoding="utf-8") as f:
                return json.load(f)
        if self.remaining is not None and self.remaining < config.API_RESERVE:
            raise QuotaLow(f"only {self.remaining} requests left today")
        req = urllib.request.Request(f"{self.base}/{path}?{q}", headers={"x-apisports-key": self.key})
        with urllib.request.urlopen(req, timeout=60) as r:
            rem = r.headers.get("x-ratelimit-requests-remaining")
            data = json.load(r)
        self.calls += 1
        if rem is not None and rem.isdigit():
            self.remaining = int(rem)
        errs = data.get("errors")
        if errs and (isinstance(errs, dict) and errs or isinstance(errs, list) and errs):
            raise RuntimeError(f"API-Football error for {path} {params}: {errs}")
        if keep:
            with open(fp, "w", encoding="utf-8") as f:
                json.dump(data, f)
        time.sleep(0.25)  # stay far below the per-minute limit
        return data


def resolve_leagues(api):
    """Check every configured league against the API (cached a week) and find its current season."""
    out = {}
    for lid, country, name, cc, kind in config.LEAGUES:
        try:
            if lid:
                res = api.get("leagues", 7 * 86400, id=lid).get("response", [])
                if res and res[0]["country"]["name"].lower() != country.lower():
                    print(f"  ! league {lid} is {res[0]['country']['name']} / {res[0]['league']['name']}, expected {country}", file=sys.stderr)
            else:
                res = [r for r in api.get("leagues", 7 * 86400, country=country, type="league").get("response", [])]
                res.sort(key=lambda r: r["league"]["id"])  # lowest id = top division in API-Football
            if not res:
                print(f"  ! league not found: {country} {name}", file=sys.stderr)
                continue
            r = res[0]
            cur = [s for s in r.get("seasons", []) if s.get("current")] or r.get("seasons", [])[-1:]
            if not cur:
                continue
            out[str(r["league"]["id"])] = {
                "name": r["league"]["name"], "country": r["country"]["name"], "cc": cc, "kind": kind,
                "logo": r["league"].get("logo"), "season": cur[0]["year"],
            }
        except QuotaLow:
            raise
        except Exception as e:
            print(f"  ! league {lid or country}: {e}", file=sys.stderr)
    return out


def _norm_fixture(f, lid, season):
    st = f["fixture"]["status"]["short"]
    if st in DROP:
        return None
    ft = (f.get("score") or {}).get("fulltime") or {}
    done = st in DONE and ft.get("home") is not None
    th, ta = f["teams"]["home"], f["teams"]["away"]
    k = dt.datetime.fromisoformat(f["fixture"]["date"].replace("Z", "+00:00"))
    return {
        "id": f["fixture"]["id"], "league": lid, "season": season,
        "hk": str(th["id"]), "ak": str(ta["id"]), "home": th["name"], "away": ta["name"],
        "hlogo": th.get("logo"), "alogo": ta.get("logo"),
        "kickoff": iso_utc(k), "hg": ft.get("home") if done else None, "ag": ft.get("away") if done else None,
        "status": st,
    }


def load_api_football(key, now):
    """Fixtures for the current and two previous seasons of every league, plus injuries for the coming days.
    First run ~130 requests; afterwards ~34 per build (past seasons are cached forever)."""
    api = ApiFootball(key)
    leagues = resolve_leagues(api)
    matches, teams, archive_status = [], {}, {}
    for lid, meta in leagues.items():
        # two finished seasons (fetched once, cached forever) + the current one (refreshed every 6 hours)
        # results arrive every few minutes through the live feed, so the season list only needs a daily refresh
        cur_ttl = 24 * 3600 if config.LIVE_EVERY_MIN else 6 * 3600
        for season, ttl in ((meta["season"] - 2, None), (meta["season"] - 1, None), (meta["season"], cur_ttl)):
            try:
                data = api.get("fixtures", ttl, league=lid, season=season)
            except QuotaLow:
                raise
            except Exception as e:
                print(f"  ! fixtures {lid}/{season}: {e}", file=sys.stderr)
                continue
            for f in data.get("response", []):
                m = _norm_fixture(f, lid, season)
                if not m:
                    archive_status[str(f["fixture"]["id"])] = f["fixture"]["status"]["short"]
                    continue
                matches.append(m)
                hl, al = m.pop("hlogo"), m.pop("alogo")
                teams.setdefault(m["hk"], {"name": m["home"], "logo": hl})
                teams.setdefault(m["ak"], {"name": m["away"], "logo": al})
    # finished results from the live feed (fresher than the daily season list)
    live = load_live()
    for m in matches:
        v = live.get(str(m["id"]))
        if v and v.get("ft") and m["hg"] is None:
            m["hg"], m["ag"] = v["ft"]
    fetch_xg(api, matches, now)
    injuries = {}
    for d in range(3):
        day = (now + dt.timedelta(days=d)).strftime("%Y-%m-%d")
        try:
            for r in api.get("injuries", 6 * 3600, date=day).get("response", []):
                fid = (r.get("fixture") or {}).get("id")
                if fid:
                    injuries.setdefault(fid, []).append({
                        "team": str(r["team"]["id"]), "name": r["player"]["name"],
                        "type": r["player"].get("type"), "reason": r["player"].get("reason"),
                    })
        except QuotaLow:
            break
        except Exception as e:
            print(f"  ! injuries {day}: {e}", file=sys.stderr)
    print(f"  API-Football: {api.calls} new requests, {api.remaining if api.remaining is not None else '?'} left today")
    return {"leagues": leagues, "matches": matches, "teams": teams, "injuries": injuries,
            "archive_status": archive_status, "api": {"calls": api.calls, "remaining": api.remaining, **getattr(api, "xg", {})}}


def load_live():
    try:
        with open(LIVE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_live(live):
    os.makedirs(os.path.dirname(LIVE_FILE), exist_ok=True)
    tmp = LIVE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(live, f)
    os.replace(tmp, LIVE_FILE)


def fetch_live(api, days, league_ids):
    """Scores of every match on the given UTC days in ONE request per day (fixtures?date=...)."""
    out = {}
    for day in days:
        for f in api.get("fixtures", 240, date=day).get("response", []):
            if str((f.get("league") or {}).get("id")) not in league_ids:
                continue
            st = f["fixture"]["status"]
            g, ft = f.get("goals") or {}, (f.get("score") or {}).get("fulltime") or {}
            done = st.get("short") in DONE and ft.get("home") is not None
            out[str(f["fixture"]["id"])] = {
                "st": st.get("short"), "el": st.get("elapsed"),
                "hg": g.get("home"), "ag": g.get("away"),
                "ft": [ft["home"], ft["away"]] if done else None,
                "ko": f["fixture"]["date"],
            }
    return out


XG_FILE = os.path.join(HERE, "private", "xg.json")


def _stat(stats, name):
    for s in stats or []:
        if (s.get("type") or "").lower() == name.lower():
            v = s.get("value")
            if v is None:
                return None
            try:
                return float(str(v).rstrip("%"))
            except ValueError:
                return None
    return None


def prune_raw_statistics(folder=None):
    """Delete raw fixtures?ids responses left by earlier builds. Their xG is already in private/xg.json."""
    folder = folder or CACHE
    freed = 0
    try:
        names = os.listdir(folder)
    except OSError:
        return 0
    for name in names:
        fp = os.path.join(folder, name)
        try:
            if not name.endswith(".json") or os.path.getsize(fp) < 50_000:
                continue
            with open(fp, "rb") as f:
                head = f.read(160)
            if b'"get": "fixtures"' in head and b'"parameters": {"ids"' in head:
                size = os.path.getsize(fp)
                os.remove(fp)
                freed += size
        except OSError:
            continue
    if freed:
        print(f"  cache: removed {freed / 1e6:.0f} MB of raw statistics responses")
    return freed


def fetch_xg(api, matches, now):
    """Real xG for finished matches, 20 matches per request (fixtures?ids=...).
    Stored for good in private/xg.json; newest matches first, older seasons filled in a little each build."""
    prune_raw_statistics()
    try:
        with open(XG_FILE, encoding="utf-8") as f:
            store = json.load(f)
    except (OSError, ValueError):
        store = {}
    recent = iso_utc(now - dt.timedelta(days=3))
    todo = sorted([m for m in matches if m["hg"] is not None and str(m["id"]) not in store], key=lambda m: m["kickoff"], reverse=True)
    calls = 0
    for i in range(0, len(todo), 20):
        if calls >= config.XG_CALLS_PER_BUILD:
            break
        chunk = todo[i:i + 20]
        try:
            # Only the extracted numbers are kept (private/xg.json); the raw response (~1 MB) is not stored.
            res = api.get("fixtures", 30 * 86400, keep=False, ids="-".join(str(m["id"]) for m in chunk)).get("response", [])
        except QuotaLow:
            break
        except Exception as e:
            print(f"  ! statistics: {e}", file=sys.stderr)
            break
        calls += 1
        by_id = {str(r["fixture"]["id"]): r for r in res}
        for m in chunk:
            r = by_id.get(str(m["id"]))
            stats = {str(t["team"]["id"]): t.get("statistics") for t in (r or {}).get("statistics") or []}
            sh, sa = stats.get(m["hk"]), stats.get(m["ak"])
            val = None
            if sh and sa:
                xh, xa = _stat(sh, "expected_goals"), _stat(sa, "expected_goals")
                if xh is not None and xa is not None:
                    val = [round(xh, 2), round(xa, 2), "xg"]
                else:  # no xG published for this league: estimate from shots
                    ph, pa = (_stat(sh, "Shots on Goal"), _stat(sh, "Total Shots")), (_stat(sa, "Shots on Goal"), _stat(sa, "Total Shots"))
                    if None not in ph + pa:
                        est = lambda on, tot: round(0.30 * on + 0.04 * max(tot - on, 0), 2)
                        val = [est(*ph), est(*pa), "shots"]
            if val:
                store[str(m["id"])] = val
            elif m["kickoff"] < recent:
                store[str(m["id"])] = None          # nothing published; do not ask again
    os.makedirs(os.path.dirname(XG_FILE), exist_ok=True)
    tmp = XG_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(store, f)
    os.replace(tmp, XG_FILE)
    for m in matches:
        v = store.get(str(m["id"]))
        if v:
            m["hx"], m["ax"] = v[0], v[1]
    have = sum(1 for m in matches if m["hg"] is not None and "hx" in m)
    done = sum(1 for m in matches if m["hg"] is not None)
    api.xg = {"xg_calls": calls, "xg_have": have, "xg_finished": done, "xg_left": max(0, len(todo) - calls * 20)}
    print(f"  xG: {calls} requests, {have}/{done} finished matches have statistics")


# --------------------------------------------------------------- openfootball (free fallback, 5 leagues)
OF = {"39": ("en.1", "Europe/London", "Premier League", "England", "GB-ENG"),
      "140": ("es.1", "Europe/Madrid", "La Liga", "Spain", "ES"),
      "135": ("it.1", "Europe/Rome", "Serie A", "Italy", "IT"),
      "78": ("de.1", "Europe/Berlin", "Bundesliga", "Germany", "DE"),
      "61": ("fr.1", "Europe/Paris", "Ligue 1", "France", "FR")}


def load_openfootball(now):
    y = now.year if now.month >= 7 else now.year - 1
    leagues, matches, teams = {}, [], {}
    for lid, (fname, tz, name, country, cc) in OF.items():
        leagues[lid] = {"name": name, "country": country, "cc": cc, "kind": "league", "logo": None, "season": y}
        for season in (y - 2, y - 1, y):
            url = f"https://raw.githubusercontent.com/openfootball/football.json/master/{season}-{str(season + 1)[2:]}/{fname}.json"
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "predict"}), timeout=40) as r:
                    data = json.load(r)
            except Exception as e:
                print(f"  ! {lid} {season}: {e}", file=sys.stderr)
                continue
            for i, m in enumerate(data.get("matches", [])):
                s = m.get("score")
                ft = s.get("ft") if isinstance(s, dict) else (s if isinstance(s, list) and len(s) == 2 else None)
                try:
                    k = dt.datetime.fromisoformat(f"{m['date']}T{(m.get('time') or '15:00')[:5]}").replace(tzinfo=ZoneInfo(tz))
                except ValueError:
                    continue
                for t in (m["team1"], m["team2"]):
                    teams.setdefault(t, {"name": t, "logo": None})
                matches.append({"id": f"{lid}-{season}-{i}", "league": lid, "season": season,
                                "hk": m["team1"], "ak": m["team2"], "home": m["team1"], "away": m["team2"],
                                "kickoff": iso_utc(k), "hg": ft[0] if ft else None, "ag": ft[1] if ft else None,
                                "status": "FT" if ft else "NS"})
    return {"leagues": leagues, "matches": matches, "teams": teams, "injuries": {}}
