"""Automatic Instagram embeds for the five daily analyses.

Only the permalink of a club's own post is stored; the page shows it with Instagram's official embed
(nothing is downloaded or re-hosted). Accounts are confirmed through Instagram Business Discovery with the
Instagram connection saved in the Corporate Centre, and must have a large following to rule out look-alikes.
A link an admin saved by hand is never replaced.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re

# lower-case keyword in the API-Football club name -> official Instagram username
CLUBS = {
    "real madrid": "realmadrid", "barcelona": "fcbarcelona", "atletico madrid": "atleticodemadrid",
    "atlético": "atleticodemadrid", "bayern": "fcbayern", "dortmund": "bvb09", "leverkusen": "bayer04fussball",
    "leipzig": "rbleipzig", "paris saint": "psg", "psg": "psg", "marseille": "olympiquedemarseille", "lyon": "ol",
    "monaco": "asmonaco", "manchester city": "mancity", "man city": "mancity", "manchester united": "manchesterunited",
    "man united": "manchesterunited", "liverpool": "liverpoolfc", "arsenal": "arsenal", "chelsea": "chelseafc",
    "tottenham": "spursofficial", "newcastle": "nufc", "aston villa": "avfcofficial", "juventus": "juventus",
    "inter": "inter", "ac milan": "acmilan", "milan": "acmilan", "napoli": "officialsscnapoli", "roma": "officialasroma",
    "lazio": "official_sslazio", "atalanta": "atalantabc", "ajax": "afcajax", "psv": "psv", "feyenoord": "feyenoord",
    "benfica": "slbenfica", "porto": "fcporto", "sporting": "sportingcp", "galatasaray": "galatasaray",
    "fenerbahce": "fenerbahce", "fenerbahçe": "fenerbahce", "besiktas": "besiktas", "beşiktaş": "besiktas",
    "celtic": "celticfc", "rangers": "rangersfc", "al hilal": "alhilal", "al-hilal": "alhilal",
    "al nassr": "alnassr", "al-nassr": "alnassr",
}
MIN_FOLLOWERS = 300_000
MAX_AGE = timedelta(hours=48)
POST = re.compile(r"https://www\.instagram\.com/(p|reel)/([A-Za-z0-9_-]{5,40})/?")


def username(club_name):
    low = (club_name or "").lower()
    for key in sorted(CLUBS, key=len, reverse=True):     # "ac milan" before "milan"
        if key in low:
            return CLUBS[key]
    return None


def connection(store_path):
    """(instagram business account id, token) from the Corporate Centre, or None."""
    from corporate import core, providers
    if not Path(store_path).exists():
        return None
    try:
        with core.Store(store_path).open() as db:
            row = db.execute("SELECT account,credential FROM social_accounts WHERE platform='instagram'").fetchone()
        if not row or not row["account"] or not row["credential"]:
            return None
        return row["account"], providers.decrypt(row["credential"])
    except Exception:
        return None


def latest_post(account, secret, name, opponent, now, graph=None):
    """Newest post of the official account within 48 hours, preferring one that names the opponent."""
    from corporate import social_provider
    graph = graph or social_provider.graph
    if not re.fullmatch(r"[a-z0-9._]{1,30}", name):
        return None
    response = graph(secret, "/" + social_provider.safe_id(account), {
        "fields": f"business_discovery.username({name}){{username,followers_count,media.limit(12){{caption,timestamp,permalink}}}}"})
    record = (response or {}).get("business_discovery") or {}
    if record.get("username") != name or (record.get("followers_count") or 0) < MIN_FOLLOWERS:
        return None
    best = None
    for post in (record.get("media") or {}).get("data") or []:
        link = POST.fullmatch(str(post.get("permalink") or "").split("?")[0])
        try:
            when = datetime.fromisoformat(str(post.get("timestamp")).replace("+0000", "+00:00"))
        except ValueError:
            continue
        if not link or not now - MAX_AGE <= when <= now + timedelta(minutes=5):
            continue
        mentions = bool(opponent) and opponent.lower().split()[0] in str(post.get("caption") or "").lower()
        key = (mentions, when)
        if best is None or key > best[0]:
            best = (key, f"https://www.instagram.com/{link.group(1)}/{link.group(2)}/")
    return best[1] if best else None


def run(db, data, picks, store_path, now=None, graph=None):
    """Attach a post to each upcoming analysed fixture that has none. Returns the number attached."""
    now = now or datetime.now(timezone.utc)
    conn = connection(store_path)
    if not conn:
        return 0
    rows = {str(m["id"]): m for m in data.get("matches", [])}
    teams = data.get("teams") or {}
    name = lambda k: ((teams.get(str(k)) or [""])[0])
    attached = 0
    for ident in picks:
        m = rows.get(ident)
        if not m:
            continue
        kickoff = datetime.fromisoformat(m["kickoff"].replace("Z", "+00:00"))
        if not now - timedelta(hours=3) <= kickoff <= now + timedelta(hours=30):
            continue
        if db.execute("SELECT 1 FROM analysis_media WHERE fixture=?", (ident,)).fetchone():
            continue
        home, away = name(m["hk"]), name(m["ak"])
        for club, opponent in ((home, away), (away, home)):
            account = username(club)
            if not account:
                continue
            try:
                url = latest_post(conn[0], conn[1], account, opponent, now, graph)
            except Exception:
                url = None
            if url:
                db.execute("INSERT OR IGNORE INTO analysis_media VALUES(?,?,?,?)", (ident, url, 0, now.isoformat()))
                attached += 1
                break
    return attached
