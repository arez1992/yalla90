"""Club crests for every page: API-Football logos only.

API-Football serves a crest for every team id at media.api-sports.io/football/teams/{id}.png. A club known only by
name (a transfer headline) is matched to an id from our teams and from cached API-Football responses (transfers,
fixtures). No match means no crest: nothing is guessed from other sites."""
import json
import re
import sqlite3
import time
import unicodedata
import zlib
from contextlib import closing

URL = "https://media.api-sports.io/football/teams/{}.png"
DROP = {"fc", "cf", "afc", "sc", "cd", "ac", "as", "ss", "sv", "fk", "sk", "bk", "if", "club", "de", "the", "calcio", "football"}
_INDEX = {"at": 0, "names": {}}
ALIAS = {"munich": "munchen", "utd": "united", "man": "manchester", "spurs": "tottenham hotspur", "psg": "paris saint germain",
         "wolves": "wolverhampton wanderers", "inter": "inter", "atletico": "atletico madrid", "leverkusen": "bayer leverkusen"}


def url(team_id):
    return URL.format(team_id) if str(team_id).isdigit() else None


def norm(name):
    text = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode().lower()
    words = [ALIAS.get(w, w) for w in re.findall(r"[a-z0-9]+", text) if w not in DROP]
    return " ".join(" ".join(words).split())


def _scan_cache():
    """name -> team id from cached API-Football responses (read-only)."""
    out = {}
    try:
        import match_data
        uri = match_data.path().resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=1)) as db:
            rows = db.execute("SELECT data FROM responses WHERE key LIKE 'transfers?%' OR key LIKE 'fixtures?%' LIMIT 4000").fetchall()
    except Exception:
        return out
    for (blob,) in rows:
        try:
            items = json.loads(zlib.decompress(blob))
        except (ValueError, zlib.error):
            continue
        for it in items if isinstance(items, list) else []:
            teams = []
            t = it.get("teams") if isinstance(it, dict) else None
            if isinstance(t, dict):
                teams += [t.get("home"), t.get("away")]
            for mv in (it.get("transfers") or []) if isinstance(it, dict) else []:
                teams += [(mv.get("teams") or {}).get("in"), (mv.get("teams") or {}).get("out")]
            for team in teams:
                if isinstance(team, dict) and team.get("id") and team.get("name"):
                    out.setdefault(norm(team["name"]), team["id"])
    return out


def index(data):
    if time.time() - _INDEX["at"] > 3600:
        _INDEX["names"], _INDEX["at"] = _scan_cache(), time.time()
    names = dict(_INDEX["names"])
    for k, row in (data.get("teams") or {}).items():
        if str(k).isdigit() and row:
            names[norm(row[0])] = int(k)
    return names


def find(name, data):
    """The crest URL for a club name, or None."""
    key = norm(name)
    if not key:
        return None
    names = index(data)
    if key in names:
        return url(names[key])
    words = set(key.split())
    hits = {tid for n, tid in names.items() if n and (words <= set(n.split()) or set(n.split()) <= words)}
    if len(hits) == 1:
        return url(hits.pop())
    first = key.split()[0]
    if len(first) >= 5:          # "Bayern" alone: only when exactly one club starts with it
        hits = {tid for n, tid in names.items() if n.split()[:1] == [first]}
        if len(hits) == 1:
            return url(hits.pop())
    return None
