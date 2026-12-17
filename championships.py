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


BAGHDAD = "Asia/Baghdad"
V31_SCHEMA = """
CREATE TABLE IF NOT EXISTS fan_competition_disqualifications (
 period TEXT NOT NULL, starts TEXT NOT NULL, user_id INT NOT NULL, account_created TEXT NOT NULL,
 reviewer INT NOT NULL, evidence_ref TEXT NOT NULL, recorded TEXT NOT NULL,
 PRIMARY KEY(period,starts,user_id,account_created)
);
CREATE TABLE IF NOT EXISTS fan_competition_evidence (
 period TEXT NOT NULL, starts TEXT NOT NULL, user_id INT NOT NULL, account_created TEXT NOT NULL,
 kind TEXT NOT NULL, actor INT NOT NULL, evidence_ref TEXT NOT NULL, created TEXT NOT NULL,
 PRIMARY KEY(period,starts,user_id,account_created,kind,actor)
);
CREATE TABLE IF NOT EXISTS fan_competition_appeals (
 period TEXT NOT NULL, starts TEXT NOT NULL, user_id INT NOT NULL, account_created TEXT NOT NULL,
 evidence_ref TEXT NOT NULL, filed TEXT NOT NULL, resolved_by INT, reversed INT, resolved TEXT,
 PRIMARY KEY(period,starts,user_id,account_created)
);
CREATE TABLE IF NOT EXISTS fan_reward_ledger (
 period TEXT NOT NULL, starts TEXT NOT NULL, ends TEXT NOT NULL, user_id INT NOT NULL,
 account_created TEXT NOT NULL, days INT NOT NULL, prior_until TEXT, new_until TEXT NOT NULL,
 fingerprint TEXT NOT NULL, granted_at TEXT NOT NULL, correction_pending INT NOT NULL DEFAULT 0,
 PRIMARY KEY(period,starts,user_id,account_created)
);
CREATE TABLE IF NOT EXISTS fan_championship_titles (
 period TEXT NOT NULL, starts TEXT NOT NULL, ends TEXT NOT NULL, user_id INT NOT NULL,
 account_created TEXT NOT NULL, confirmed TEXT NOT NULL, reward_days INT NOT NULL,
 fingerprint TEXT NOT NULL, correction_pending INT NOT NULL DEFAULT 0,
 PRIMARY KEY(period,starts,user_id,account_created)
);
CREATE VIEW IF NOT EXISTS fan_championship_history AS
 SELECT period,starts,ends,user_id,account_created,confirmed,reward_days FROM fan_championship_titles WHERE correction_pending=0
 UNION ALL
 SELECT period,starts,ends,user_id,account_created,confirmed,reward_days FROM fan_championships legacy
 WHERE NOT EXISTS(SELECT 1 FROM fan_championship_titles v31 WHERE v31.period=legacy.period AND v31.starts=legacy.starts);
"""


def window_start(now, period):
    from zoneinfo import ZoneInfo
    from datetime import timezone

    local=now.astimezone(ZoneInfo(BAGHDAD)).replace(hour=0,minute=0,second=0,microsecond=0)
    if period=="week":
        local-=timedelta(days=local.weekday())
    elif period=="month":
        local=local.replace(day=1)
    elif period!="day":
        raise HTTPException(404)
    return local.astimezone(timezone.utc)


def standings(c, starts=None, ends=None, period=None):
    from fractions import Fraction
    a=starts.isoformat() if starts else ""
    b=ends.isoformat() if ends else "9999"
    rows=c.execute("""SELECT p.user_id,p.account_created,SUM(p.points),SUM(p.points=5),
                  SUM(p.points>0),SUM(r.rule NOT LIKE 'void-%') FROM fan_points p JOIN fan_results r USING(fixture,revision)
                  JOIN users u ON u.id=p.user_id AND u.created=p.account_created
                  WHERE r.kickoff>=? AND r.kickoff<?
                    AND r.revision=(SELECT MAX(rr.revision) FROM fan_results rr WHERE rr.fixture=r.fixture)
                    AND NOT EXISTS(SELECT 1 FROM fan_competition_disqualifications d
                         WHERE d.period=? AND d.starts=? AND d.user_id=p.user_id AND d.account_created=p.account_created AND NOT EXISTS(
                          SELECT 1 FROM fan_competition_appeals a WHERE a.period=d.period AND a.starts=d.starts
                          AND a.user_id=d.user_id AND a.account_created=d.account_created AND a.reversed=1))
                  GROUP BY p.user_id,p.account_created ORDER BY p.user_id,p.account_created""",(a,b,period,a))
    ranked=sorted(((uid,created,pts,exact,Fraction(correct,total or 1))
                   for uid,created,pts,exact,correct,total in rows),key=lambda row:row[2:],reverse=True)
    last=None
    place=0
    for index,row in enumerate(ranked,1):
        if row[2:]!=last:
            place=index
            last=row[2:]
        yield place,row


def reward_evidence(c, period, starts, ends, now):
    days={"week":7,"month":30}.get(period)
    if not days or starts!=window_start(starts,period) or ends>now:
        raise HTTPException(400,"A closed Baghdad competition window is required")
    expected_end=starts+timedelta(days=7) if period=="week" else window_start(starts+timedelta(days=33),period)
    if ends!=expected_end:
        raise HTTPException(400,"Invalid competition window end")
    winners=[row[:2] for place,row in standings(c,starts,ends,period) if place==1 and row[2]>0]
    if not winners:
        raise HTTPException(409,"No qualifying winner")
    revision_rows=[tuple(row) for row in c.execute("""SELECT fixture,revision,kickoff,rule FROM fan_results
       WHERE kickoff>=? AND kickoff<? ORDER BY fixture,revision""",(starts.isoformat(),ends.isoformat()))]
    adjudication=[tuple(row) for row in c.execute("""SELECT user_id,account_created,kind,actor,evidence_ref,created
        FROM fan_competition_evidence WHERE period=? AND starts=? AND kind IN ('fraud','appeal-decision')
        ORDER BY user_id,account_created,kind,actor""",(period,starts.isoformat()))]
    payload=[winners,revision_rows]
    if adjudication:
        payload.append(adjudication)
    current=hashlib.sha256(json.dumps(payload,separators=(",",":")).encode()).hexdigest()
    return winners,current,days


def require_eligibility(c, period, starts, winners, reviewer):
    if c.execute("""SELECT 1 FROM fan_competition_appeals WHERE period=? AND starts=? AND resolved IS NULL""",
                 (period,starts.isoformat())).fetchone():
        raise HTTPException(409,"Resolve competition appeals before finalizing rewards")
    for user,created in winners:
        if not c.execute("""SELECT 1 FROM fan_competition_evidence e JOIN users u ON u.id=e.actor
                           WHERE e.period=? AND e.starts=? AND e.user_id=? AND e.account_created=?
                           AND e.kind='eligibility' AND e.actor=? AND u.is_admin=1""",
                         (period,starts.isoformat(),user,created,reviewer)).fetchone():
            raise HTTPException(409,"Reviewer must record eligibility evidence for each winner")


def review_reward(c, period, starts, ends, now, reviewer, fingerprint, eligibility_checked, fraud_checked, *, require_evidence=False):
    winners,current,days=reward_evidence(c,period,starts,ends,now)
    if fingerprint is None:
        return {"winners":[uid for uid,_ in winners],"days":days,"fingerprint":current,"granted":False}
    if (fingerprint!=current or not eligibility_checked or not fraud_checked
            or reviewer in {uid for uid,_ in winners}):
        raise HTTPException(409,"Current results and independent eligibility and fraud review required")
    if require_evidence:
        require_eligibility(c,period,starts,winners,reviewer)
    latest=c.execute("""SELECT revision,fingerprint FROM fan_championship_review
                   WHERE period=? AND starts=? ORDER BY revision DESC LIMIT 1""",(period,starts.isoformat())).fetchone()
    revision=1 if not latest else latest[0]+int(latest[1]!=current)
    c.execute("INSERT OR IGNORE INTO fan_championship_review VALUES(?,?,?,?,?,1,1,?)",
              (period,starts.isoformat(),revision,current,reviewer,now.isoformat()))
    reviewers=[row[0] for row in c.execute("""SELECT r.reviewer FROM fan_championship_review r
                    WHERE period=? AND starts=? AND revision=?""",(period,starts.isoformat(),revision))]
    if require_evidence:
        eligible=[]
        for reviewer_id in reviewers:
            try:
                require_eligibility(c,period,starts,winners,reviewer_id)
            except HTTPException:
                continue
            eligible.append(reviewer_id)
        reviewers=eligible
    count=len(reviewers)
    if count>=2:
        c.execute("""UPDATE fan_championship_titles SET correction_pending=1
                     WHERE period=? AND starts=? AND fingerprint<>?""",(period,starts.isoformat(),current))
        c.executemany("""INSERT INTO fan_championship_titles VALUES(?,?,?,?,?,?,?,?,0)
            ON CONFLICT(period,starts,user_id,account_created) DO UPDATE SET
            confirmed=excluded.confirmed,fingerprint=excluded.fingerprint,correction_pending=0""",
            [(period,starts.isoformat(),ends.isoformat(),uid,created,now.isoformat(),days,current)
             for uid,created in winners])
    return {"status":"reviewed" if count>=2 else "awaiting_independent_review",
            "days":days,"granted":False}


def grant_reviewed(c, period, starts, ends, now, fingerprint, *, isolated_test=False):
    """Write membership and ledger together. No production activation path exists."""
    if not isolated_test or any(row[2] for row in c.execute("PRAGMA database_list")):
        raise HTTPException(409,"Reward grants are disabled outside isolated test databases")
    return _commit_grant(c,period,starts,ends,now,fingerprint,require_evidence=False)


def grant_persistent(c, period, starts, ends, now, fingerprint):
    # This release deliberately has no environment switch or network route to authorize real grants.
    raise HTTPException(409,"Persistent reward grants require a separately approved release")


def _commit_grant(c, period, starts, ends, now, fingerprint, *, require_evidence=True):
    if c.in_transaction:
        raise RuntimeError("Reward grant must own its transaction")
    with c:
        c.execute("BEGIN IMMEDIATE")
        winners,current,days=reward_evidence(c,period,starts,ends,now)
        if fingerprint!=current:
            raise HTTPException(409,"Competition evidence changed")
        existing=c.execute("SELECT 1 FROM fan_reward_ledger WHERE period=? AND starts=?",
                           (period,starts.isoformat())).fetchone()
        if existing:
            return 0
        reviewers={row[0] for row in c.execute("""SELECT r.reviewer FROM fan_championship_review r
           JOIN users u ON u.id=r.reviewer AND u.is_admin=1
           WHERE r.period=? AND r.starts=? AND r.fingerprint=? AND r.fraud_checked=1
           AND r.eligibility_checked=1""",(period,starts.isoformat(),current))}
        reviewers-={uid for uid,_ in winners}
        if require_evidence:
            verified=set()
            for reviewer in reviewers:
                try:
                    require_eligibility(c,period,starts,winners,reviewer)
                except HTTPException:
                    continue
                verified.add(reviewer)
            reviewers=verified
        if len(reviewers)<2:
            raise HTTPException(409,"Two independent eligibility and fraud reviewers required")
        for user,created in winners:
            prior=c.execute("SELECT premium_until FROM users WHERE id=? AND created=?",(user,created)).fetchone()[0]
            until=(max(now,archive_policy.instant(prior) or now)+timedelta(days=days)).isoformat()
            c.execute("UPDATE users SET premium_until=? WHERE id=? AND created=?",(until,user,created))
            c.execute("INSERT INTO fan_reward_ledger VALUES(?,?,?,?,?,?,?,?,?,?,0)",
                      (period,starts.isoformat(),ends.isoformat(),user,created,days,prior,until,current,now.isoformat()))
    return len(winners)


AUTO_GRACE = timedelta(hours=12)          # late results and corrections settle before an award
AUTO_MIN_SETTLED = {"week": 20, "month": 70}  # a champion must have played the window, not one lucky pick


def closed_window(now, period):
    """The most recent fully closed Baghdad week or month, as (starts, ends)."""
    ends = window_start(now, period)
    if period == "week":
        starts = ends - timedelta(days=7)
    else:
        starts = window_start(ends - timedelta(days=1), "month")
    return starts, ends


def auto_award(c, now, period):
    """Owner-approved automatic reward: the single top-ranked fan of the closed window
    (points, then exact scores, then accuracy; disqualified fans excluded) gets Premium days.
    Idempotent per window via fan_reward_ledger; waits while an appeal is open."""
    import rewards_policy
    if not rewards_policy.allow(c, "fan", {"week": 7, "month": 30}.get(period, 30), now):
        return 0
    starts, ends = closed_window(now, period)
    if now < ends + AUTO_GRACE:
        return 0
    s = starts.isoformat()
    if c.execute("SELECT 1 FROM fan_reward_ledger WHERE period=? AND starts=? LIMIT 1", (period, s)).fetchone():
        return 0
    if c.execute("SELECT 1 FROM fan_competition_appeals WHERE period=? AND starts=? AND resolved IS NULL",
                 (period, s)).fetchone():
        return 0
    winners = [row[:2] for place, row in standings(c, starts, ends, period) if place == 1 and row[2] > 0]
    eligible = []
    for user, created in winners:
        settled = c.execute("""SELECT COUNT(*) FROM fan_points p JOIN fan_results r USING(fixture,revision)
               WHERE p.user_id=? AND p.account_created=? AND r.kickoff>=? AND r.kickoff<?
               AND r.revision=(SELECT MAX(rr.revision) FROM fan_results rr WHERE rr.fixture=r.fixture)
               AND r.rule NOT LIKE 'void-%'""", (user, created, s, ends.isoformat())).fetchone()[0]
        if settled >= AUTO_MIN_SETTLED[period]:
            eligible.append((user, created))
    days = 7 if period == "week" else 30
    fingerprint = hashlib.sha256(json.dumps([period, s, eligible], separators=(",", ":")).encode()).hexdigest()
    stamp = now.isoformat()
    for user, created in eligible:
        prior = c.execute("SELECT premium_until FROM users WHERE id=? AND created=?", (user, created)).fetchone()[0]
        until = (max(now, archive_policy.instant(prior) or now) + timedelta(days=days)).isoformat()
        c.execute("UPDATE users SET premium_until=? WHERE id=? AND created=?", (until, user, created))
        c.execute("INSERT INTO fan_reward_ledger VALUES(?,?,?,?,?,?,?,?,?,?,0)",
                  (period, s, ends.isoformat(), user, created, days, prior, until, fingerprint, stamp))
        c.execute("""INSERT INTO fan_championship_titles VALUES(?,?,?,?,?,?,?,?,0)
                     ON CONFLICT(period,starts,user_id,account_created) DO NOTHING""",
                  (period, s, ends.isoformat(), user, created, stamp, days, fingerprint))
    if not eligible:   # record the closed window so it is not re-examined every minute
        c.execute("INSERT INTO fan_reward_ledger VALUES(?,?,?,?,?,?,?,?,?,?,0)",
                  (period, s, ends.isoformat(), 0, "none", 0, None, stamp, fingerprint, stamp))
    return len(eligible)
