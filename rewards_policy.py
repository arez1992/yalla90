"""One owner-controlled policy for every automatic Premium reward (fan champion + referral).

Both reward paths check the same switch and share one monthly budget of reward days, so Premium can never be
given away without the owner's setting, and the total exposure is capped and visible to the CFO."""
from datetime import datetime, timedelta

DEFAULT_MONTHLY_DAYS = 120      # at most this many Premium days given away by rewards in 30 days


def _setting(c, key):
    row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else None


def enabled(c, kind):
    """kind: 'fan', 'referral' or 'quiz'. Off when the master switch or the kind's own switch is '0'."""
    if _setting(c, "premium_rewards") == "0":
        return False
    return _setting(c, {"fan": "fan_auto_rewards", "quiz": "quiz_rewards", "fantasy": "fantasy_rewards"}.get(kind, "referral_rewards")) != "0"


def monthly_cap(c):
    try:
        return max(0, int(_setting(c, "premium_rewards_cap") or DEFAULT_MONTHLY_DAYS))
    except ValueError:
        return DEFAULT_MONTHLY_DAYS


def days_granted(c, now):
    since = (now - timedelta(days=30)).isoformat()
    total = 0
    for sql in ("SELECT COALESCE(SUM(days),0) FROM fan_reward_ledger WHERE granted_at>?",
                "SELECT COALESCE(SUM(days),0) FROM referral_rewards WHERE granted>?"):
        try:
            total += c.execute(sql, (since,)).fetchone()[0] or 0
        except Exception:
            pass
    import quiz
    return total + quiz.days_granted(c, since)


def allow(c, kind, days, now):
    """True when a reward of `days` may be granted now."""
    return enabled(c, kind) and days_granted(c, now) + days <= monthly_cap(c)


def status(c, now):
    return {"premium_rewards": _setting(c, "premium_rewards") != "0", "fan": enabled(c, "fan"), "referral": enabled(c, "referral"), "quiz": enabled(c, "quiz"), "fantasy": enabled(c, "fantasy"),
            "cap_days": monthly_cap(c), "granted_30d": days_granted(c, now)}
