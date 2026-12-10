"""Manual, bounded API-Football audit and acquisition. Never loaded by serving."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from config import LEAGUES
from .cache import BudgetUnavailable, Cache, RESERVE
from .provider_features import fixture_stats

HOST = "https://v3.football.api-sports.io"
MAX_RESPONSE = 8 * 1024 * 1024
MAX_PAGES = 100
MIN_FREE = 128 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Provider:
    def __init__(self, key):
        if not key:
            raise ValueError("Configure API_FOOTBALL_KEY as a secure environment secret")
        self.key = key
        self.attempts = 0
        self.remaining = None
        self.opener = build_opener(NoRedirect())

    def read(self, endpoint, params):
        self.attempts += 1
        request = Request(f"{HOST}/{endpoint}?{urlencode(sorted(params.items()))}",
                          headers={"x-apisports-key": self.key, "Accept": "application/json"})
        try:
            with self.opener.open(request, timeout=20) as response:
                raw = response.read(MAX_RESPONSE + 1)
                headers = response.headers
        except (URLError, TimeoutError, OSError) as error:
            code = getattr(error, "code", None)
            raise BudgetUnavailable(f"{endpoint}: transport failed" +
                                    (f" (HTTP {code})" if isinstance(code, int) else "")) from None
        if len(raw) > MAX_RESPONSE:
            raise BudgetUnavailable("Provider response exceeded local byte limit")
        return raw, headers

    def status(self):
        raw, headers = self.read("status", {})
        try:
            body = json.loads(raw)
            sub = body["response"]["subscription"]
            quota = body["response"]["requests"]
            limit, used = quota["limit_day"], quota["current"]
            if body.get("errors") or sub["active"] is not True or not 0 <= used <= limit:
                raise ValueError
            reported_remaining = number(headers, "x-ratelimit-requests-remaining")
            self.remaining = min(limit - used, reported_remaining) if reported_remaining is not None else limit - used
            return {"plan": sub["plan"], "limit": limit, "used": used,
                    "remaining": self.remaining, "rate_limit": number(headers, "x-ratelimit-limit"),
                    "rate_remaining": number(headers, "x-ratelimit-remaining")}
        except (KeyError, ValueError, TypeError):
            raise BudgetUnavailable("Status did not verify active subscription and quota") from None

    def acquire(self, endpoint, params):
        raw, headers = self.read(endpoint, params)
        rate = number(headers, "x-ratelimit-remaining")
        balance = number(headers, "x-ratelimit-requests-remaining")
        if rate is None or rate < 1:
            raise BudgetUnavailable("Provider minute budget exhausted or unverified")
        self.remaining = balance
        return raw, balance


def number(headers, name):
    value = headers.get(name, "")
    return int(value) if value.isascii() and value.isdecimal() else None


class Run:
    def __init__(self, cache, provider, cap, production_buffer):
        if cap < 1 or production_buffer < 1:
            raise ValueError("Supply a positive daily cap and a verified production allowance")
        if shutil.disk_usage(cache.path.parent).free < MIN_FREE + MAX_RESPONSE:
            raise BudgetUnavailable("Insufficient local storage")
        self.cache, self.provider, self.cap = cache, provider, cap
        self.reserve = RESERVE + production_buffer
        self.day = datetime.now(timezone.utc).date().isoformat()
        self.initial = provider.status()
        minute = self.initial["rate_remaining"]
        if self.initial["remaining"] <= self.reserve or minute is None or minute < 1:
            raise BudgetUnavailable("Provider quota is insufficient or minute balance unavailable")

    def get(self, endpoint, params, ttl=None):
        return self.cache.get(endpoint, params, remaining=self.initial["remaining"] - 1,
                              transport=self.provider.acquire, quota_day=self.day, cap=self.cap,
                              ttl_seconds=ttl, reserve=self.reserve,
                              free_bytes=MIN_FREE + MAX_RESPONSE)

    def pages(self, endpoint, params, paginated=False, ttl=None):
        total = 1
        page = 1
        while page <= total:
            query = dict(params, page=page) if paginated else params
            payload, received, cached = self.get(endpoint, query, ttl)
            paging = payload.get("paging", {})
            current, total = paging.get("current", 1), paging.get("total", 1)
            if current != page or type(total) is not int or not 0 <= total <= MAX_PAGES:
                raise BudgetUnavailable("Invalid or oversized page count")
            yield payload["response"], received, cached
            if not paginated and total > 1:
                raise BudgetUnavailable("Explicit pagination required")
            page += 1


def coverage(rows, competition):
    ids = {row.get("league", {}).get("id") for row in rows}
    if len(ids) != 1 or None in ids:
        return [{"competition": competition, "status": "unresolved identity"}]
    return [{"competition": competition, "id": row["league"]["id"],
             "season": season.get("year"), "provider_claims": season.get("coverage"),
             "status": "provider metadata"} for row in rows for season in row.get("seasons", [])]


def probes(league, season, fixture, home, away):
    common = {"league": league, "season": season}
    match = {"fixture": fixture}
    return [
        ("fixtures", {"id": fixture}),
        ("fixtures/statistics", match), ("fixtures/players", match),
        ("fixtures/lineups", match), ("fixtures/events", match),
        ("fixtures/headtohead", {"h2h": f"{home}-{away}", "last": 5}),
        ("teams/statistics", dict(common, team=home)),
        ("players", dict(common, team=home, page=1)),
        ("players/squads", {"team": home}), ("injuries", match),
        ("standings", common), ("coachs", {"team": home}),
        ("transfers", {"team": home}), ("predictions", match), ("odds", dict(match, page=1)),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--production-buffer", required=True, type=int)
    parser.add_argument("--cap", required=True, type=int)
    parser.add_argument("--catalog", action="store_true")
    parser.add_argument("--probe", nargs=5, type=int, metavar=("LEAGUE", "SEASON", "FIXTURE", "HOME", "AWAY"))
    parser.add_argument("--fixtures", nargs=2, type=int, metavar=("LEAGUE", "SEASON"))
    parser.add_argument("--statistics-limit", type=int, default=0)
    args = parser.parse_args()
    if args.statistics_limit < 0 or (args.statistics_limit and not args.fixtures):
        parser.error("--statistics-limit requires --fixtures and a positive sample size")
    provider = None
    try:
        provider = Provider(os.environ.get("API_FOOTBALL_KEY"))
        run = Run(Cache(args.cache), provider, args.cap, args.production_buffer)
        print(json.dumps({"status": run.initial}), flush=True)
        if args.catalog:
            for league, country, name, *_ in LEAGUES:
                query = {"id": league} if league is not None else {"country": country, "type": "league"}
                for rows, _, _ in run.pages("leagues", query, ttl=7 * 86400):
                    for item in coverage(rows, name):
                        print(json.dumps(item), flush=True)
        if args.fixtures:
            league, season = args.fixtures
            for rows, received, cached in run.pages("fixtures", {"league": league, "season": season}):
                print(json.dumps({"endpoint": "fixtures", "rows": len(rows),
                                  "received": received, "cache_hit": cached}), flush=True)
                if args.statistics_limit:
                    ids = sorted({row["fixture"]["id"] for row in rows
                                  if row.get("fixture", {}).get("status", {}).get("short") == "FT"
                                  and type(row["fixture"].get("id")) is int})
                    for fixture in ids[:args.statistics_limit]:
                        payload, observed, hit = run.get("fixtures/statistics", {"fixture": fixture})
                        values = [fixture_stats(team) for team in payload["response"]]
                        print(json.dumps({"endpoint": "fixtures/statistics", "fixture": fixture,
                                          "teams": len(values), "xg_teams": sum("xg" in v for v in values),
                                          "shot_teams": sum("shots" in v for v in values),
                                          "received": observed, "cache_hit": hit}), flush=True)
        if args.probe:
            for endpoint, query in probes(*args.probe):
                payload, received, cached = run.get(endpoint, query, ttl=86400)
                print(json.dumps({"endpoint": endpoint, "rows": len(payload["response"]),
                                  "received": received, "cache_hit": cached}), flush=True)
    except (BudgetUnavailable, ValueError) as error:
        parser.exit(2, f"{error}\nProvider attempts: {provider.attempts if provider else 0}\n")
    print(json.dumps({"attempts_including_status": provider.attempts,
                      "remaining_at_latest_response": provider.remaining}))


if __name__ == "__main__":
    main()
