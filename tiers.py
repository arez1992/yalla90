"""Club tiers for analysis depth and social media focus.

Tier 1: elite clubs (config.BIG_CLUBS) and the top four of the five major leagues.
Tier 2: every other club in the five major leagues or a UEFA club competition.
Tier 3: everything else.  A match takes the highest tier of its two clubs.
"""
import config

TOP5 = {"39", "140", "135", "78", "61"}
UEFA = {"2", "3", "848"}
DEEP = TOP5 | UEFA          # leagues whose clubs get season player statistics


def club(name, league, rank=None):
    low = (name or "").lower()
    if any(k in low for k in config.BIG_CLUBS):
        return 1
    if str(league) in TOP5 and rank and rank <= 4:
        return 1
    if str(league) in DEEP:
        return 2
    return 3


def match(data, m, det=None):
    teams = data.get("teams") or {}
    pos = (det or m.get("det") or {}).get("pos") or [None, None]
    name = lambda k: ((teams.get(str(k)) or teams.get(k) or [""])[0])
    rank = lambda p: (p or {}).get("rank")
    return min(club(name(m["hk"]), m["league"], rank(pos[0])), club(name(m["ak"]), m["league"], rank(pos[1])))
