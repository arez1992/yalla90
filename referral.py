"""Invite-a-friend programme.

Every member gets a personal link (/?ref=CODE). A friend who registers through it is recorded once.
A friend only counts after real activity — account at least 24 hours old and fan predictions on at
least MIN_PICKS (10) different matches — so empty or throw-away accounts earn nothing. Every FRIENDS_PER_REWARD (5) qualified friends
add REWARD_DAYS of Premium, at most MAX_PER_MONTH rewards in 30 days. Friends who sign up from the
same network as another of the member's friends are recorded but never counted. The owner can pause
the programme with the settings key referral_rewards = 0.
"""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta

FRIENDS_PER_REWARD = 5
REWARD_DAYS = 7
MAX_PER_MONTH = 2
MIN_PICKS = 10
MIN_AGE = timedelta(hours=24)

SCHEMA = """
CREATE TABLE IF NOT EXISTS referral_codes(code TEXT PRIMARY KEY, user_id INTEGER NOT NULL, account_created TEXT NOT NULL,
  UNIQUE(user_id, account_created));
CREATE TABLE IF NOT EXISTS referrals(user_id INTEGER NOT NULL, account_created TEXT NOT NULL,
  referrer_id INTEGER NOT NULL, referrer_created TEXT NOT NULL, network TEXT NOT NULL, joined TEXT NOT NULL,
  qualified TEXT, counted INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(user_id, account_created));
CREATE TABLE IF NOT EXISTS referral_rewards(referrer_id INTEGER NOT NULL, referrer_created TEXT NOT NULL,
  batch INTEGER NOT NULL, days INTEGER NOT NULL, prior TEXT, until TEXT NOT NULL, granted TEXT NOT NULL,
  PRIMARY KEY(referrer_id, referrer_created, batch));
"""


def ensure(c):
    c.executescript(SCHEMA)


def code_for(c, user):
    ensure(c)
    row = c.execute("SELECT code FROM referral_codes WHERE user_id=? AND account_created=?",
                    (user["id"], user["created"])).fetchone()
    if row:
        return row[0]
    while True:
        code = secrets.token_urlsafe(6).replace("-", "x").replace("_", "y")[:8]
        try:
            c.execute("INSERT INTO referral_codes VALUES(?,?,?)", (code, user["id"], user["created"]))
            return code
        except Exception:
            continue


def network(ip):
    key = (os.environ.get("SECRET_KEY") or "yalla90").encode()
    # /24 for IPv4 and /48 for IPv6: friends on the same network count once.
    part = ".".join(ip.split(".")[:3]) if "." in ip else ":".join(ip.split(":")[:3])
    return hmac.new(key, part.encode(), hashlib.sha256).hexdigest()[:20]


def attach(c, user_id, created, code, ip, now):
    """Record the referrer of a new account. Silent no-op for unknown, malformed or self codes."""
    if not isinstance(code, str) or not 4 <= len(code) <= 16 or not code.isalnum():
        return False
    ensure(c)
    row = c.execute("SELECT user_id, account_created FROM referral_codes WHERE code=?", (code,)).fetchone()
    if not row or (row[0] == user_id and row[1] == created):
        return False
    c.execute("INSERT OR IGNORE INTO referrals(user_id,account_created,referrer_id,referrer_created,network,joined) "
              "VALUES(?,?,?,?,?,?)", (user_id, created, row[0], row[1], network(ip or ""), now.isoformat()))
    return True


def settle(c, now):
    """Qualify active friends and grant earned Premium. Returns the number of rewards granted."""
    ensure(c)
    paused = c.execute("SELECT value FROM settings WHERE key='referral_rewards'").fetchone()
    for user_id, created, referrer_id, referrer_created, net in c.execute(
            "SELECT user_id,account_created,referrer_id,referrer_created,network FROM referrals WHERE qualified IS NULL").fetchall():
        if datetime.fromisoformat(created.replace("Z", "+00:00")) > now - MIN_AGE:
            continue
        picks = c.execute("SELECT COUNT(DISTINCT fixture) FROM fan_picks WHERE user_id=? AND account_created=?",
                          (user_id, created)).fetchone()[0]
        if picks < MIN_PICKS:
            continue
        exists = c.execute("SELECT 1 FROM users WHERE id=? AND created=?", (user_id, created)).fetchone()
        duplicate = c.execute("SELECT 1 FROM referrals WHERE referrer_id=? AND referrer_created=? AND network=? AND counted=1",
                              (referrer_id, referrer_created, net)).fetchone()
        c.execute("UPDATE referrals SET qualified=?, counted=? WHERE user_id=? AND account_created=?",
                  (now.isoformat(), int(bool(exists) and not duplicate), user_id, created))
    import rewards_policy
    if not rewards_policy.enabled(c, "referral"):
        return 0
    granted = 0
    for referrer_id, referrer_created, counted in c.execute(
            "SELECT referrer_id,referrer_created,SUM(counted) FROM referrals GROUP BY referrer_id,referrer_created").fetchall():
        earned = (counted or 0) // FRIENDS_PER_REWARD
        done = c.execute("SELECT COUNT(*) FROM referral_rewards WHERE referrer_id=? AND referrer_created=?",
                         (referrer_id, referrer_created)).fetchone()[0]
        recent = c.execute("SELECT COUNT(*) FROM referral_rewards WHERE referrer_id=? AND referrer_created=? AND granted>?",
                           (referrer_id, referrer_created, (now - timedelta(days=30)).isoformat())).fetchone()[0]
        member = c.execute("SELECT premium_until FROM users WHERE id=? AND created=?", (referrer_id, referrer_created)).fetchone()
        if not member:
            continue
        while done < earned and recent < MAX_PER_MONTH and rewards_policy.allow(c, "referral", REWARD_DAYS, now):
            prior = member[0]
            start = now
            if prior:
                try:
                    start = max(now, datetime.fromisoformat(prior.replace("Z", "+00:00")))
                except ValueError:
                    pass
            until = (start + timedelta(days=REWARD_DAYS)).isoformat()
            c.execute("UPDATE users SET premium_until=? WHERE id=? AND created=?", (until, referrer_id, referrer_created))
            c.execute("INSERT INTO referral_rewards VALUES(?,?,?,?,?,?,?)",
                      (referrer_id, referrer_created, done + 1, REWARD_DAYS, prior, until, now.isoformat()))
            member = (until,)
            done, recent, granted = done + 1, recent + 1, granted + 1
    return granted


def status(c, user, origin):
    code = code_for(c, user)
    joined, counted, waiting = c.execute(
        "SELECT COUNT(*), COALESCE(SUM(counted),0), COALESCE(SUM(qualified IS NULL),0) FROM referrals "
        "WHERE referrer_id=? AND referrer_created=?", (user["id"], user["created"])).fetchone()
    rewards = c.execute("SELECT COUNT(*) FROM referral_rewards WHERE referrer_id=? AND referrer_created=?",
                        (user["id"], user["created"])).fetchone()[0]
    return {"link": f"{origin}/?ref={code}", "code": code, "joined": joined, "qualified": counted,
            "waiting": waiting, "progress": counted % FRIENDS_PER_REWARD, "per_reward": FRIENDS_PER_REWARD,
            "rewards": rewards, "days": REWARD_DAYS, "min_picks": MIN_PICKS}
