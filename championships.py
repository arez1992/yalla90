"""Private championship review and proposed entitlement ledger."""
from datetime import timedelta
import hashlib
import json

from fastapi import HTTPException

import archive_policy

SCHEMA="""
CREATE TABLE IF NOT EXISTS fan_championship_review (
 period TEXT NOT NULL, starts TEXT NOT NULL, revision INT NOT NULL, fingerprint TEXT NOT NULL,
 reviewer INT NOT NULL, eligibility_checked INT NOT NULL CHECK(eligibility_checked=1),
 fraud_checked INT NOT NULL CHECK(fraud_checked=1), recorded TEXT NOT NULL,
 PRIMARY KEY(period,starts,revision,reviewer)
);
CREATE TABLE IF NOT EXISTS fan_reward_proposals (
 period TEXT NOT NULL, starts TEXT NOT NULL, revision INT NOT NULL, fingerprint TEXT NOT NULL,
 user_id INT NOT NULL, account_created TEXT NOT NULL, days INT NOT NULL,
 projected_until TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('staged','superseded')),
 recorded TEXT NOT NULL, PRIMARY KEY(period,starts,revision)
);
"""


def proposal(c, period, starts, ends, now, monthly_days=None):
    if period not in ("week","month") or starts>=ends or ends>now:
        raise HTTPException(400,"Use a closed weekly or monthly test window")
    days=7 if period=="week" else monthly_days
    if type(days) is not int or not 28<=days<=31 and period=="month":
        raise HTTPException(409,"Monthly reward duration must be configured")
    a,b=starts.isoformat(),ends.isoformat()
    rows=c.execute("""SELECT p.user_id,p.account_created,p.fixture,p.revision,p.points,r.rule
                      FROM fan_points p JOIN fan_results r USING(fixture,revision)
                      JOIN users u ON u.id=p.user_id AND u.created=p.account_created
                      WHERE r.kickoff>=? AND r.kickoff<? AND p.revision=(
                        SELECT MAX(newer.revision) FROM fan_results newer WHERE newer.fixture=p.fixture)
                      ORDER BY p.fixture,p.user_id,p.account_created""",(a,b)).fetchall()
    scores={}
    for user,created,_,_,points,rule in rows:
        if not rule.startswith("void-"):
            scores[user,created]=scores.get((user,created),0)+points
    if not scores or max(scores.values())<=0:
        raise HTTPException(409,"No verified positive championship score")
    leaders=[key for key,score in scores.items() if score==max(scores.values())]
    if len(leaders)!=1:
        raise HTTPException(409,"A tie requires an approved competition rule")
    fingerprint=hashlib.sha256(json.dumps([period,a,b,days,[tuple(row) for row in rows]],
                                         separators=(",",":")).encode()).hexdigest()
    return leaders[0],fingerprint,days


def finalize(c, period, starts, ends, now, reviewer, fingerprint, *, fraud_checked, eligibility_checked,
             monthly_days=None):
    if not fraud_checked or not eligibility_checked:
        raise HTTPException(409,"Verify data completeness, eligibility and fraud signals before review")
    (user,created),current,days=proposal(c,period,starts,ends,now,monthly_days)
    if fingerprint!=current:
        raise HTTPException(409,"Settlement changed; review the new standings")
    if reviewer==user:
        raise HTTPException(409,"A predicted winner cannot review the award")
    start=starts.isoformat()
    latest=c.execute("""SELECT revision,fingerprint FROM fan_championship_review
                        WHERE period=? AND starts=? ORDER BY revision DESC LIMIT 1""",(period,start)).fetchone()
    revision=(latest[0]+1 if latest[1]!=current else latest[0]) if latest else 1
    if latest and latest[1]!=current:
        c.execute("UPDATE fan_reward_proposals SET status='superseded' WHERE period=? AND starts=? AND status='staged'",
                  (period,start))
        c.execute("DELETE FROM fan_championships WHERE period=? AND starts=?",(period,start))
    c.execute("INSERT OR IGNORE INTO fan_championship_review VALUES(?,?,?,?,?,1,1,?)",
              (period,start,revision,current,reviewer,now.isoformat()))
    reviewers=c.execute("""SELECT COUNT(*) FROM fan_championship_review
                            WHERE period=? AND starts=? AND revision=?""",(period,start,revision)).fetchone()[0]
    if reviewers<2:
        return {"status":"awaiting_independent_review","revision":revision,"granted":False}
    member=c.execute("SELECT premium_until FROM users WHERE id=? AND created=?",(user,created)).fetchone()
    existing=archive_policy.instant(member[0]) if member else None
    projected=max(now,existing or now)+timedelta(days=days)
    c.execute("""INSERT OR IGNORE INTO fan_reward_proposals VALUES(?,?,?,?,?,?,?,?,?,?)""",
              (period,start,revision,current,user,created,days,projected.isoformat(),"staged",now.isoformat()))
    c.execute("INSERT OR IGNORE INTO fan_championships VALUES(?,?,?,?,?,?,?)",
              (period,start,ends.isoformat(),user,created,now.isoformat(),days))
    return {"status":"staged","revision":revision,"granted":False}
