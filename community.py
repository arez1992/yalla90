"""Private V3 football analysis and fan competition foundations."""
from contextlib import closing
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
import sqlite3
import json
import os
import re
from urllib.parse import urlsplit
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from html import escape
from io import BytesIO
from pathlib import Path
from pydantic import BaseModel, Field, StrictBool, StrictInt

import archive_policy
import analysis_release
import championships
import match_state
import match_discussion as discussion
import seo

SCHEMA = """
CREATE TABLE IF NOT EXISTS fan_picks (
 fixture TEXT NOT NULL, user_id INTEGER NOT NULL, account_created TEXT NOT NULL,
 home INT NOT NULL CHECK(home BETWEEN 0 AND 30), away INT NOT NULL CHECK(away BETWEEN 0 AND 30),
 submitted TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'score', PRIMARY KEY(fixture,user_id,account_created)
);
CREATE TRIGGER IF NOT EXISTS fan_picks_no_update BEFORE UPDATE ON fan_picks
BEGIN SELECT RAISE(ABORT,'immutable fan prediction'); END;
CREATE TRIGGER IF NOT EXISTS fan_picks_no_delete BEFORE DELETE ON fan_picks
BEGIN SELECT RAISE(ABORT,'immutable fan prediction'); END;
CREATE TABLE IF NOT EXISTS fan_results (
 fixture TEXT NOT NULL, revision INT NOT NULL, observed TEXT NOT NULL, kickoff TEXT NOT NULL,
 home INT NOT NULL, away INT NOT NULL, actor INT NOT NULL, rule TEXT NOT NULL, PRIMARY KEY(fixture,revision)
);
CREATE TABLE IF NOT EXISTS fan_points (
 fixture TEXT NOT NULL, revision INT NOT NULL, user_id INT NOT NULL, account_created TEXT NOT NULL,
 points INT NOT NULL, delta INT NOT NULL, PRIMARY KEY(fixture,revision,user_id,account_created)
);
CREATE TABLE IF NOT EXISTS football_analysis (
 slug TEXT NOT NULL, language TEXT NOT NULL, fixture TEXT NOT NULL, phase TEXT NOT NULL,
 access TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL, sources TEXT NOT NULL,
 author INT NOT NULL, created TEXT NOT NULL, PRIMARY KEY(language,slug)
);
CREATE TABLE IF NOT EXISTS fan_notifications (
 user_id INT NOT NULL, account_created TEXT NOT NULL, dedup TEXT NOT NULL, fixture TEXT NOT NULL,
 points INT NOT NULL, created TEXT NOT NULL, PRIMARY KEY(user_id,account_created,dedup)
);
CREATE TABLE IF NOT EXISTS fan_preferences (
 user_id INT NOT NULL, account_created TEXT NOT NULL, clubs TEXT NOT NULL, competitions TEXT NOT NULL,
 share INT NOT NULL DEFAULT 0, share_id TEXT NOT NULL UNIQUE, PRIMARY KEY(user_id,account_created)
);
CREATE TABLE IF NOT EXISTS fan_room_presence (
 fixture TEXT NOT NULL, language TEXT NOT NULL, user_id INT NOT NULL, account_created TEXT NOT NULL,
 heartbeat TEXT NOT NULL, PRIMARY KEY(fixture,language,user_id,account_created)
);
CREATE TABLE IF NOT EXISTS fan_profile_identity (
 user_id INT NOT NULL, account_created TEXT NOT NULL, username TEXT NOT NULL UNIQUE,
 avatar TEXT NOT NULL, public INT NOT NULL, notify INT NOT NULL,
 PRIMARY KEY(user_id,account_created)
);
CREATE TABLE IF NOT EXISTS fan_moderation_audit (
 id INTEGER PRIMARY KEY, message INTEGER NOT NULL, reviewer INTEGER NOT NULL, visible INT NOT NULL,
 decided TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fan_championships (
 period TEXT NOT NULL, starts TEXT NOT NULL, ends TEXT NOT NULL, user_id INT NOT NULL,
 account_created TEXT NOT NULL, confirmed TEXT NOT NULL, reward_days INT NOT NULL CHECK(reward_days>0),
 PRIMARY KEY(period,starts)
);
CREATE TABLE IF NOT EXISTS football_analysis_reviews (
 language TEXT NOT NULL, slug TEXT NOT NULL, reviewer INT NOT NULL, reviewed TEXT NOT NULL,
 visible INT NOT NULL, PRIMARY KEY(language,slug)
);
CREATE INDEX IF NOT EXISTS fan_points_by_account ON fan_points(user_id,account_created);
"""

SCHEMA += """CREATE TABLE IF NOT EXISTS fan_chat_emergency_audit (
 id INTEGER PRIMARY KEY, actor INTEGER NOT NULL, stopped INTEGER NOT NULL, recorded TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS fan_country_privacy (
 user_id INT NOT NULL, account_created TEXT NOT NULL, visible INT NOT NULL,
 PRIMARY KEY(user_id,account_created));
"""
SCHEMA += """
CREATE TABLE IF NOT EXISTS fan_competition_appeal_statements (
 period TEXT NOT NULL, starts TEXT NOT NULL, user_id INTEGER NOT NULL, account_created TEXT NOT NULL,
 statement TEXT NOT NULL, created TEXT NOT NULL, PRIMARY KEY(period,starts,user_id,account_created));
"""
SCHEMA += discussion.SCHEMA + analysis_release.SCHEMA + championships.SCHEMA + championships.V31_SCHEMA

NO_STORE = {"Cache-Control":"private, no-store", "X-Robots-Tag":"noindex"}
SCORING_RULE = "regulation-v1"
LEVEL_TITLES=("Beginner","Bronze Fan","Silver Fan","Gold Fan","Platinum Fan","Elite Analyst","Football Legend")
MAX_OBSERVATION_AGE = timedelta(minutes=3)


class Pick(BaseModel):
    """One immutable pick per match: either the result (1 / X / 2) or an exact score."""
    kind: str = Field(default="score",pattern=r"^(score|outcome)$")
    outcome: str|None = Field(default=None,pattern=r"^(1|X|2)$")
    home: StrictInt|None = Field(default=None,ge=0,le=30)
    away: StrictInt|None = Field(default=None,ge=0,le=30)
    confirmed: StrictBool


OUTCOME_SCORE = {"1":(1,0),"X":(0,0),"2":(0,1)}
OUTCOME_POINTS = 2


def migrate(c):
    """Additive: older databases get the pick kind column (existing picks are exact scores)."""
    columns={row[1] for row in c.execute("PRAGMA table_info(fan_picks)")}
    if columns and "kind" not in columns:
        c.execute("ALTER TABLE fan_picks ADD COLUMN kind TEXT NOT NULL DEFAULT 'score'")


class Preferences(BaseModel):
    clubs: list[str] = Field(default_factory=list,max_length=12)
    competitions: list[str] = Field(default_factory=list,max_length=12)
    share: StrictBool = False


class ProfileIdentity(BaseModel):
    username: str = Field(min_length=3,max_length=24,pattern=r"^[a-z0-9_]+$")
    avatar: str = Field(pattern=r"^(pitch|lime|gold|blue)$")
    public: StrictBool = False
    notify: StrictBool = True
    share_country: StrictBool = False


class Restriction(BaseModel):
    evidence: str = Field(min_length=8,max_length=500)
    policy_confirmed: StrictBool = False
    permanent: StrictBool = False


class FalseReportReview(BaseModel):
    reporter: StrictInt
    evidence_ref: str = Field(pattern=r"^[a-zA-Z0-9/_-]{8,120}$")


class EvidenceHold(BaseModel):
    active: StrictBool
    reason_ref: str = Field(pattern=r"^[a-zA-Z0-9/_-]{8,120}$")


class Appeal(BaseModel):
    statement: str = Field(min_length=5,max_length=500)


class ChampionshipWindow(BaseModel):
    period: str
    starts: datetime
    ends: datetime
    monthly_days: StrictInt|None = None
    fingerprint: str|None = None
    fraud_checked: StrictBool = False
    eligibility_checked: StrictBool = False


class Disqualification(BaseModel):
    period: str = Field(pattern=r"^(day|week|month)$")
    starts: datetime
    user_id: StrictInt|None = None
    evidence_ref: str = Field(min_length=8,max_length=120,pattern=r"^[a-zA-Z0-9/_-]+$")
    confirmed: StrictBool = False
    statement: str|None = Field(default=None,max_length=500)


class AnalysisRelease(BaseModel):
    article_key: str = Field(min_length=1,max_length=80,pattern=r"^[a-z0-9][a-z0-9-]*$")


class Analysis(BaseModel):
    fixture: str = Field(max_length=20,pattern=r"^[0-9]+$")
    phase: str = Field(pattern=r"^(pre|post)$")
    access: str = Field(pattern=r"^(free|premium)$")
    title: str = Field(min_length=8,max_length=180)
    body: str = Field(min_length=400,max_length=18000)
    sources: list[str] = Field(min_length=1,max_length=10)


def points(home, away, actual_home, actual_away):
    """Exact-score pick, highest matching rule only: exact score 5, right goal difference
    (and so the right result) 3, right result only (home win, draw or away win) 2, otherwise 0.
    (A result pick, 1 / X / 2, earns OUTCOME_POINTS when right; see settle.)"""
    margin, actual = home-away, actual_home-actual_away
    if (home,away)==(actual_home,actual_away):
        return 5
    if margin==actual:
        return 3
    if (margin>0)-(margin<0)==(actual>0)-(actual<0):
        return OUTCOME_POINTS
    return 0


def observed(match, now):
    row, seen = match_state.participation_fixture(match, now)
    if not match_state.usable(row, seen, now, MAX_OBSERVATION_AGE):
        raise HTTPException(409,"Fresh official fixture timing is required")
    fixture = row["fixture"]
    kickoff = archive_policy.instant(fixture.get("date"))
    if kickoff is None:
        raise HTTPException(409,"Verified kickoff is required")
    return row, seen, kickoff


def pick_window(match, now):
    """open | closed | unverified, using the same rules as submission."""
    row, seen = match_state.participation_fixture(match, now)
    if not match_state.usable(row, seen, now, MAX_OBSERVATION_AGE):
        return "unverified"
    kickoff = archive_policy.instant(row["fixture"].get("date"))
    if not kickoff:
        return "unverified"
    return "open" if row["fixture"]["status"]["short"]=="NS" and now<kickoff-timedelta(minutes=5) else "closed"


def submit(c, match, user, pick, clock, observe=observed):
    if not pick.confirmed:
        raise HTTPException(400,"Confirm your immutable prediction before submitting")
    c.execute("BEGIN IMMEDIATE")
    now = clock()
    row, seen, kickoff = observe(match,now)
    if row["fixture"]["status"]["short"]!="NS" or clock()>=kickoff-timedelta(minutes=5):
        raise HTTPException(409,"Predictions are closed")
    if pick.kind=="outcome":
        if pick.outcome is None:
            raise HTTPException(400,"Choose home win, draw or away win")
        home,away=OUTCOME_SCORE[pick.outcome]
    else:
        if pick.home is None or pick.away is None:
            raise HTTPException(400,"Enter both scores")
        home,away=pick.home,pick.away
    cursor=c.execute("INSERT OR IGNORE INTO fan_picks(fixture,user_id,account_created,home,away,submitted,kind) "
                     "VALUES (?,?,?,?,?,?,?)",
                     (str(match["id"]),user["id"],user["created"],home,away,now.isoformat(),pick.kind))
    if cursor.rowcount!=1:
        raise HTTPException(409,"An immutable prediction already exists")


def settle(c, match, actor, now, observe=observed):
    c.execute("BEGIN IMMEDIATE")
    row, seen, kickoff = observe(match,now)
    score=(row.get("score") or {}).get("fulltime") or {}
    home,away=score.get("home"),score.get("away")
    fixture=str(match["id"])
    last=c.execute("SELECT * FROM fan_results WHERE fixture=? ORDER BY revision DESC LIMIT 1",(fixture,)).fetchone()
    status=row["fixture"]["status"]["short"]
    is_void=status in {"CANC","ABD"}
    rule="void-regulation-v1" if is_void else SCORING_RULE
    if is_void:
        if not last:
            raise HTTPException(409,"Only a settled prediction can be voided")
        home,away=0,0
    elif (status not in match_state.FINAL or kickoff>=seen
          or any(type(x) is not int or not 0<=x<=30 for x in (home,away))):
        raise HTTPException(409,"Official regulation result is unavailable")
    canonical_kickoff=last["kickoff"] if is_void else kickoff.isoformat()
    if last and (last["home"],last["away"],last["rule"],last["kickoff"])==(home,away,rule,canonical_kickoff):
        return {"revision":last["revision"],"duplicate":True}
    if last and seen.isoformat()<=last["observed"]:
        raise HTTPException(409,"A correction requires newer official evidence")
    revision=last["revision"]+1 if last else 1
    c.execute("INSERT INTO fan_results VALUES (?,?,?,?,?,?,?,?)",
              (fixture,revision,seen.isoformat(),canonical_kickoff,home,away,actor,rule))
    sign=(home>away)-(home<away)
    score=("CASE WHEN ? THEN 0 WHEN p.kind='outcome' THEN CASE WHEN ((p.home>p.away)-(p.home<p.away))=? "
           f"THEN {OUTCOME_POINTS} ELSE 0 END ELSE fan_score(p.home,p.away,?,?) END")
    c.execute(f"""INSERT INTO fan_points
          SELECT p.fixture,?,p.user_id,p.account_created,{score},({score})-COALESCE(old.points,0)
          FROM fan_picks p LEFT JOIN fan_points old ON old.fixture=p.fixture AND old.revision=?
          AND old.user_id=p.user_id AND old.account_created=p.account_created WHERE p.fixture=?""",
              (revision,is_void,sign,home,away,is_void,sign,home,away,revision-1,fixture))
    previous_kickoff=last["kickoff"] if last else canonical_kickoff
    for table in ("fan_reward_ledger","fan_championship_titles"):
        c.execute(f"""UPDATE {table} SET correction_pending=1
                      WHERE (starts<=? AND ends>?) OR (starts<=? AND ends>?)""",
                  (canonical_kickoff,canonical_kickoff,previous_kickoff,previous_kickoff))
    if last:
        c.execute("""UPDATE fan_reward_proposals SET status='superseded' WHERE status='staged'
                     AND EXISTS(SELECT 1 FROM fan_championships ch
                        WHERE ch.period=fan_reward_proposals.period AND ch.starts=fan_reward_proposals.starts
                        AND ch.starts<=? AND ch.ends>?)""",(canonical_kickoff,canonical_kickoff))
        c.execute("DELETE FROM fan_championships WHERE starts<=? AND ends>?",
                  (canonical_kickoff,canonical_kickoff))
    c.execute("""INSERT OR IGNORE INTO fan_notifications
                 SELECT user_id,account_created,?,fixture,delta,? FROM fan_points
                 WHERE fixture=? AND revision=?""",
              (fixture+":"+str(revision),now.isoformat(),fixture,revision))
    return {"revision":revision,"duplicate":False}


def run_maintenance(stop, db, snapshot, clock, interval=60):
    """Run bounded, explicitly enabled batches using the verified fixture cache."""
    from logging import getLogger
    import sqlite3

    cursor=""
    while not stop.is_set():
        staging=os.environ.get("YALLA90_V3_PRIVATE_TEST")=="1"
        if (not release_enabled() and (not staging or os.environ.get("YALLA90_V3_TEST_BACKGROUND")!="1")
                or os.environ.get("DISABLE_SCHEDULER")=="1"):
            return
        try:
            fixtures=seo.fixtures(snapshot()[0])
            with closing(db()) as c,c:
                import legal

                unpublished=not staging and legal.publication(c) is None
            if unpublished:
                stop.wait(interval)
                continue
            with closing(db()) as c,c:
                moment=clock()
                discussion.purge_evidence(c,moment.isoformat())
                c.execute("DELETE FROM fan_report_events WHERE created<?",( (moment-timedelta(days=1)).isoformat(),))
                discussion.metric(c,"maintenance_batches",moment.isoformat())
                for period in ("week","month"):
                    if championships.auto_award(c,moment,period):
                        getLogger(__name__).info("Fan champion Premium reward granted for %s",period)
                try:
                    import referral
                    if referral.settle(c,moment):
                        getLogger(__name__).info("Referral Premium reward granted")
                except Exception:
                    getLogger(__name__).warning("Referral settlement skipped")
                batch=[row[0] for row in c.execute("""SELECT fixture FROM (
                        SELECT fixture FROM fan_picks UNION SELECT fixture FROM fan_messages)
                        WHERE fixture>? ORDER BY fixture LIMIT 32""",(cursor,))]
            cursor=batch[-1] if batch else ""
            for ident in batch:
                if stop.is_set():
                    return
                match=fixtures.get(ident)
                try:
                    with closing(db()) as c,c:
                        now=clock()
                        status=discussion.room_status(match,now) if match else "unknown"
                        if status=="expired":
                            discussion.remove_room_messages(c,ident,now.isoformat())
                        elif status=="unknown" and c.execute("SELECT 1 FROM fan_messages WHERE fixture=? LIMIT 1",(ident,)).fetchone():
                            discussion.metric(c,"cleanup_checks_missing_fixture_evidence",now.isoformat())
                    if match and (release_enabled() or os.environ.get("YALLA90_V3_TEST_SETTLEMENT_RULE")==SCORING_RULE):
                        with closing(db()) as c,c:
                            c.create_function("fan_score",4,points,deterministic=True)
                            settle(c,match,0,clock())
                except HTTPException:
                    continue
        except (sqlite3.Error,OSError,HTTPException):
            getLogger(__name__).warning("Private V3 maintenance batch unavailable")
        stop.wait(interval)


def period_start(now, period, zone):
    try:
        local = now.astimezone(ZoneInfo(zone))
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        raise HTTPException(409,"Set an explicit test competition timezone") from None
    midnight=local.replace(hour=0,minute=0,second=0,microsecond=0)
    if period=="week":
        midnight-=timedelta(days=midnight.weekday())
    elif period=="month":
        midnight=midnight.replace(day=1)
    elif period!="day":
        raise HTTPException(404)
    return midnight.astimezone(timezone.utc)


def rankings(c, cutoff, user, period=None):
    rows=[(place,row) for place,row in championships.standings(c,cutoff,period=period)
          if place<=100 or row[:2]==(user["id"],user["created"])][:101]
    names={}
    if rows:
        keys=[row[:2] for _,row in rows]
        for uid,created,name,avatar in c.execute(
                f"""SELECT user_id,account_created,username,avatar FROM fan_profile_identity
                    WHERE public=1 AND (user_id,account_created) IN (VALUES {",".join("(?,?)" for _ in keys)})""",
                [x for key in keys for x in key]):
            names[(uid,created)]=(name,avatar)
    out=[]
    for place,row in rows:
        mine=row[:2]==(user["id"],user["created"])
        name,avatar=names.get(row[:2],(None,None))
        out.append({"position":place,"points":row[2],"exact":row[3],
                    "accuracy":round(float(row[4])*100),"is_me":mine,
                    "name":name,"avatar":avatar})
    return out


def my_rank(c, user, period, now):
    cutoff=championships.window_start(now,period) if period!="all" else None
    for place,row in championships.standings(c,cutoff,period=None if period=="all" else period):
        if row[:2]==(user["id"],user["created"]):
            return place
    return None



AD_REVIEW_LANGUAGES=frozenset(("en","ar","tr","fr","es","pt","id","hi"))


def advertising_review(language, placement, *, published, substantial, moderation_clear, consent_ready, premium=False):
    """Ad placement readiness only. Production monetization cannot be activated here."""
    reasons=[]
    if premium:
        reasons.append("Premium accounts are ad-free")
    if language not in AD_REVIEW_LANGUAGES:
        reasons.append("Language not on the reviewed AdSense allowlist")
    if placement!="editorial-analysis":
        reasons.append("Only editorial analysis is in scope for placement review")
    if not published or not substantial:
        reasons.append("Substantial published editorial content is required")
    if not moderation_clear:
        reasons.append("Content compliance is unresolved")
    if not consent_ready:
        reasons.append("Consent requirements are unresolved")
    return {"eligible_for_owner_review":not reasons,"reasons":reasons,"ads_enabled":False}


def content_words(body):
    return set(re.findall(r"[^\W_]+",body.casefold()))


def quality(c, body, sources, language):
    for source in sources:
        url=urlsplit(source)
        if url.scheme!="https" or not url.hostname or url.username or url.password or len(source)>500:
            raise HTTPException(400,"Provide valid evidence links")
    words=content_words(body)
    if len(words)<45:
        raise HTTPException(400,"Analysis requires substantive original text")
    for (previous,) in c.execute("SELECT body FROM football_analysis WHERE language=? ORDER BY created DESC LIMIT 50",(language,)):
        old=content_words(previous)
        if len(words & old)*100 >= 85*len(words | old):
            raise HTTPException(409,"Analysis is too similar to an existing draft")


def fan_metrics(total, results, championships, created, now):
    xp=sum(row[0] for row in results)
    exact=sum(row[0]==5 for row in results)
    correct=sum(row[0]>0 for row in results)
    level=sum(xp>=start for start in (0,100,500,1000,2500,5000,10000))
    streak=max((len(run) for run in "".join("1" if row[0]==5 else "0" for row in results).split("0")),default=0)
    joined=archive_policy.instant(created)
    today=now.date()
    veteran=False
    if joined:
        try:
            veteran=today>=joined.date().replace(year=joined.year+1)
        except ValueError:
            veteran=today>=joined.date().replace(year=joined.year+1,month=3,day=1)
    badges=[name for earned,name in ((total>0,"First Prediction"),(exact>=10,"Exact Master"),
            (correct>=100,"Century Club"),(streak>=3,"Hat-Trick"),(correct>=500,"Football Expert"),
            (xp>=10000,"Legend"),(veteran,"Veteran"),(championships.get("week",0)>0,"Weekly King"),
            (championships.get("month",0)>0,"Monthly King")) if earned]
    return {"total":total,"settled":len(results),"exact":exact,"correct":correct,"xp":xp,
            "accuracy":round(correct*100/len(results),2) if results else None,
            "level":level,"level_title":LEVEL_TITLES[level-1],"badges":badges,"championships":championships}


def fan_results(c, account):
    return c.execute("""SELECT p.points FROM fan_points p JOIN fan_results r
        ON r.fixture=p.fixture AND r.revision=p.revision
        WHERE p.user_id=? AND p.account_created=? AND r.rule!='void-regulation-v1' AND p.revision=(
        SELECT MAX(revision) FROM fan_results WHERE fixture=p.fixture)
        ORDER BY r.kickoff,r.fixture""",account).fetchall()


def release_enabled():
    return os.environ.get("YALLA90_V31_COMMUNITY_RELEASE") == "1"


def install(app, db, user_from, admin_from, premium, snapshot, clock):
    api=APIRouter(prefix="/api/private-v3")

    public_request = ContextVar("unified_community", default=False)

    async def release_context():
        if not release_enabled():
            raise HTTPException(404)
        token=public_request.set(True)
        try:
            yield
        finally:
            public_request.reset(token)

    def gate():
        if not public_request.get() and os.environ.get("YALLA90_V3_PRIVATE_TEST")!="1":
            raise HTTPException(404)

    def require_participation(c,user):
        if not public_request.get():
            return
        import legal

        publication=legal.publication(c)
        if not publication:
            raise HTTPException(409,"policies_unpublished")
        if legal.needs_renewal(c,user,publication):
            raise HTTPException(409,"legal_renewal_required")

    def public_moderation_policy(c):
        if os.environ.get("YALLA90_V3_TEST_CHAT_POLICY"):
            return discussion.effective_policy(c)
        # Without a reviewed multilingual policy, enforce text safety and queue for human review.
        return {"languages":{language:[] for language in seo.LANGUAGES},"allow_auto_publish":False}

    def fixture(ident):
        if not re.fullmatch(r"[0-9]{1,20}",ident):
            raise HTTPException(404)
        match=seo.fixtures(snapshot()[0]).get(ident)
        if not match:
            raise HTTPException(404)
        return match

    @api.get("/access")
    def staging_access(authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        return JSONResponse({"moderator":bool(user["is_admin"])},headers=NO_STORE)

    @api.get("/fixtures")
    def fixture_list(language:str="en",authorization:str=Header(None)):
        gate()
        user_from(authorization)
        if language not in seo.LANGUAGES:
            raise HTTPException(404)
        data=snapshot()[0]
        rows=list(seo.fixtures(data).values())[:120]
        payload=[]
        for row in rows:
            item={key:row.get(key) for key in ("id","hk","ak","league","kickoff")}
            item["label"]=seo.match_names(data,row,language)[2]
            payload.append(item)
        return JSONResponse(payload,headers=NO_STORE)

    @api.put("/preferences")
    def set_preferences(preferences:Preferences,authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        rows=seo.fixtures(snapshot()[0]).values()
        clubs={str(row[key]) for row in rows for key in ("hk","ak") if key in row}
        leagues={str(row["league"]) for row in rows if "league" in row}
        if not set(preferences.clubs)<=clubs or not set(preferences.competitions)<=leagues:
            raise HTTPException(400,"Unknown club or competition")
        with closing(db()) as c,c:
            c.execute("""INSERT INTO fan_preferences VALUES(?,?,?,?,?,?) ON CONFLICT(user_id,account_created)
                      DO UPDATE SET clubs=excluded.clubs,competitions=excluded.competitions,share=excluded.share,
                      share_id=CASE WHEN excluded.share=0 THEN excluded.share_id ELSE fan_preferences.share_id END""",
                      (user["id"],user["created"],json.dumps(sorted(set(preferences.clubs))),
                       json.dumps(sorted(set(preferences.competitions))),preferences.share,uuid4().hex))
        return JSONResponse({"saved":True},headers=NO_STORE)

    @api.put("/profile-identity")
    def save_profile_identity(identity:ProfileIdentity,authorization:str=Header(None)):
        from sqlite3 import IntegrityError

        gate()
        user=user_from(authorization)
        if identity.username in {"admin","support","yalla90","moderator","system"}:
            raise HTTPException(400,"Choose a different username")
        try:
            with closing(db()) as c,c:
                c.execute("""INSERT INTO fan_profile_identity VALUES(?,?,?,?,?,?)
                             ON CONFLICT(user_id,account_created) DO UPDATE SET
                             username=excluded.username,avatar=excluded.avatar,
                             public=excluded.public,notify=excluded.notify""",
                          (user["id"],user["created"],identity.username,identity.avatar,identity.public,identity.notify))
                c.execute("""INSERT INTO fan_country_privacy VALUES(?,?,?)
                             ON CONFLICT(user_id,account_created) DO UPDATE SET visible=excluded.visible""",
                          (user["id"],user["created"],identity.share_country))
        except IntegrityError:
            raise HTTPException(409,"Username unavailable") from None
        return JSONResponse({"saved":True},headers=NO_STORE)

    @api.get("/prediction-history")
    def prediction_history(offset:int=0,authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        if not 0<=offset<=10000:
            raise HTTPException(400,"History offset is out of range")
        with closing(db()) as c:
            rows=c.execute("""SELECT p.fixture,p.home,p.away,p.submitted,p.kind,r.rule,f.points
                FROM fan_picks p LEFT JOIN fan_results r ON r.fixture=p.fixture AND r.revision=(
                    SELECT MAX(current.revision) FROM fan_results current WHERE current.fixture=p.fixture)
                LEFT JOIN fan_points f ON f.fixture=p.fixture AND f.revision=r.revision
                  AND f.user_id=p.user_id AND f.account_created=p.account_created
                WHERE p.user_id=? AND p.account_created=? ORDER BY p.submitted DESC,p.fixture LIMIT 50 OFFSET ?""",
                           (user["id"],user["created"],offset)).fetchall()
        fixtures=seo.fixtures(snapshot()[0])
        result=[dict(row,league=fixtures.get(row["fixture"],{}).get("league")) for row in rows]
        leagues={}
        for row in result:
            if row["league"] is not None:
                key=str(row["league"])
                previous=leagues.setdefault(key,{"picks":0,"points":0})
                previous["picks"]+=1
                previous["points"]+=row["points"] or 0
        return JSONResponse({"history":result,"league_stats_this_page":leagues},headers=NO_STORE)

    @api.get("/dashboard")
    def dashboard(authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        with closing(db()) as c:
            row=c.execute("SELECT * FROM fan_preferences WHERE user_id=? AND account_created=?",
                          (user["id"],user["created"])).fetchone()
        clubs=json.loads(row["clubs"]) if row else []
        leagues=json.loads(row["competitions"]) if row else []
        fixtures=seo.fixtures(snapshot()[0]).values()
        upcoming=[{k:r.get(k) for k in ("id","hk","ak","league","kickoff")} for r in fixtures
                  if str(r.get("league")) in leagues or any(str(r.get(k)) in clubs for k in ("hk","ak"))][:50]
        return JSONResponse({"clubs":clubs,"competitions":leagues,"fixtures":upcoming,
                             "share_id":row["share_id"] if row and row["share"] else None},headers=NO_STORE)

    @api.get("/shared-profile/{share_id}")
    def shared_profile(share_id:str,authorization:str=Header(None),card:bool=False):
        gate()
        if not public_request.get() or authorization:
            user_from(authorization)
        with closing(db()) as c:
            user=c.execute("""SELECT p.user_id,p.account_created FROM fan_preferences p JOIN users u
                              ON u.id=p.user_id AND u.created=p.account_created WHERE p.share_id=? AND p.share=1""",
                           (share_id,)).fetchone()
            if not user:
                raise HTTPException(404)
            xp=c.execute("SELECT COALESCE(SUM(delta),0) FROM fan_points WHERE user_id=? AND account_created=?",
                         tuple(user)).fetchone()[0]
            championships=c.execute("""SELECT period,COUNT(*) FROM fan_championship_history WHERE user_id=?
                                       AND account_created=? GROUP BY period""",tuple(user)).fetchall()
        if card:
            from PIL import Image, ImageDraw
            from corporate import creative
            image=Image.new("RGB",(900,480),"#11231d")
            draw=ImageDraw.Draw(image)
            draw.rounded_rectangle((22,22,878,458),18,outline=creative.LIME,width=4)
            creative.place(image,creative.logo_layer(330),(450,115))
            creative.fitted_text(draw,f"{xp:,} XP",(60,208,840,301),size=78,minimum=32,fill=creative.WHITE)
            data=BytesIO()
            image.save(data,"PNG")
            return Response(data.getvalue(),media_type="image/png",headers=NO_STORE)
        return JSONResponse({"xp":xp,"championships":dict(championships)},headers=NO_STORE)

    @api.post("/fan/{ident}")
    def predict(ident:str, pick:Pick, authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        match=fixture(ident)
        with closing(db()) as c, c:
            require_participation(c,user)
            submit(c,match,user,pick,clock)
        return JSONResponse({"submitted":True},headers=NO_STORE)

    @api.get("/fan/{ident}/community")
    def community(ident:str, authorization:str=Header(None)):
        gate()
        if not public_request.get() or authorization:
            user_from(authorization)
        match=fixture(ident)
        user=user_from(authorization) if authorization else None
        with closing(db()) as c:
            row=c.execute("""SELECT COUNT(*) total,SUM(home>away) home,SUM(home=away) draw,SUM(home<away) away
                             FROM fan_picks WHERE fixture=?""",(ident,)).fetchone()
            mine=c.execute("SELECT home,away,submitted,kind FROM fan_picks WHERE fixture=? AND user_id=? AND account_created=?",
                           (ident,user["id"],user["created"])).fetchone() if user else None
        total=row["total"]
        return JSONResponse({"kind":"fan_predictions","total":total,"window":pick_window(match,clock()),
                             "mine":dict(mine) if mine else None,
                             "percent":{k:round(row[k]*100/total,2) if total else None for k in ("home","draw","away")}},
                            headers=NO_STORE)

    @api.get("/championship-decisions")
    def championship_decisions(authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        with closing(db()) as c:
            rows=c.execute("""SELECT d.period,d.starts,a.filed AS appealed,a.resolved,a.reversed
                FROM fan_competition_disqualifications d LEFT JOIN fan_competition_appeals a
                ON a.period=d.period AND a.starts=d.starts AND a.user_id=d.user_id AND a.account_created=d.account_created
                WHERE d.user_id=? AND d.account_created=? ORDER BY d.starts DESC LIMIT 50""",
                (user["id"],user["created"])).fetchall()
        return JSONResponse({"decisions":[dict(r) for r in rows]},headers=NO_STORE)

    @api.post("/fan/{ident}/settle")
    def settlement(ident:str, authorization:str=Header(None)):
        gate()
        actor=admin_from(authorization)
        if os.environ.get("YALLA90_V3_TEST_SETTLEMENT_RULE")!=SCORING_RULE:
            raise HTTPException(409,"Test settlement policy is disabled")
        match=fixture(ident)
        with closing(db()) as c, c:
            c.create_function("fan_score",4,points,deterministic=True)
            result=settle(c,match,actor["id"],clock())
        return JSONResponse(result,headers=NO_STORE)

    @api.get("/fan-profile")
    def profile(authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        params=(user["id"],user["created"])
        with closing(db()) as c:
            total=c.execute("SELECT COUNT(*) FROM fan_picks WHERE user_id=? AND account_created=?",params).fetchone()[0]
            results=fan_results(c,params)
            championships=dict(c.execute("""SELECT period,COUNT(*) FROM fan_championship_history
                                               WHERE user_id=? AND account_created=? GROUP BY period""",params))
            identity=c.execute("""SELECT p.username,p.avatar,p.public,p.notify,COALESCE(v.visible,0) share_country
                                  FROM fan_profile_identity p LEFT JOIN fan_country_privacy v USING(user_id,account_created)
                                  WHERE p.user_id=? AND p.account_created=?""",params).fetchone()
            notices=c.execute("""SELECT fixture,points,created FROM fan_notifications
                       WHERE user_id=? AND account_created=? ORDER BY created DESC,dedup DESC LIMIT 50""",params).fetchall()
            ranks={"global":my_rank(c,user,"all",clock()),"weekly":my_rank(c,user,"week",clock())}
        metrics=fan_metrics(total,results,championships,user["created"],clock())
        return JSONResponse({**metrics,"ranks":ranks,"points":metrics["xp"],
                             "identity":dict(identity) if identity else None,
                             "country":user["account_country"] if "account_country" in user.keys() else None,
                             "notifications":[dict(x) for x in notices] if not identity or identity["notify"] else []},headers=NO_STORE)

    @api.post("/championship-review")
    def championship_review(window:ChampionshipWindow,authorization:str=Header(None)):
        gate()
        reviewer=admin_from(authorization)
        if not public_request.get() and os.environ.get("YALLA90_V3_TEST_CHAMPIONSHIPS")!="1":
            raise HTTPException(404)
        if not window.starts.utcoffset() == window.ends.utcoffset() == timedelta(0):
            raise HTTPException(400,"Use UTC window boundaries")
        with closing(db()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            result=championships.review_reward(c,window.period,window.starts,window.ends,clock(),reviewer["id"],
                        window.fingerprint,window.eligibility_checked,window.fraud_checked,require_evidence=True)
        return JSONResponse(result,headers=NO_STORE)

    @api.post("/championship-eligibility")
    def record_eligibility(decision:Disqualification, authorization:str=Header(None)):
        return competition_review(decision,authorization,"eligibility")

    @api.post("/championship-appeal")
    def appeal_competition(decision:Disqualification, authorization:str=Header(None)):
        return competition_review(decision,authorization,"appeal")

    @api.put("/championship-appeal")
    def decide_competition_appeal(decision:Disqualification, authorization:str=Header(None)):
        return competition_review(decision,authorization,"appeal-decision")

    def competition_review(decision, authorization, kind):
        gate()
        if not public_request.get() and os.environ.get("YALLA90_V3_TEST_CHAMPIONSHIPS")!="1":
            raise HTTPException(404)
        actor=(user_from if kind=="appeal" else admin_from)(authorization)["id"]
        start=decision.starts
        if start.utcoffset()!=timedelta(0) or start!=championships.window_start(start,decision.period) or start>clock():
            raise HTTPException(400,"A valid Baghdad competition window is required")
        uid=actor if kind=="appeal" and decision.user_id is None else decision.user_id
        if uid is None or (kind=="appeal")!=(uid==actor):
            raise HTTPException(403,"An independent reviewer or the affected user is required")
        now=clock().isoformat()
        with closing(db()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT created FROM users WHERE id=?",(uid,)).fetchone()
            if not row:
                raise HTTPException(404)
            key=(decision.period,start.isoformat(),uid,row[0])
            if kind=="eligibility":
                if not decision.confirmed:
                    raise HTTPException(400,"Reviewed age and jurisdiction evidence required")
                c.execute("INSERT OR IGNORE INTO fan_competition_evidence VALUES(?,?,?,?,?,?,?,?)",
                          (*key,kind,actor,decision.evidence_ref,now))
            else:
                fraud=c.execute("""SELECT reviewer,evidence_ref FROM fan_competition_disqualifications
                   WHERE period=? AND starts=? AND user_id=? AND account_created=?""",key).fetchone()
                if not fraud:
                    raise HTTPException(404)
                if kind=="appeal":
                    c.execute("""INSERT OR IGNORE INTO fan_competition_appeals
                                VALUES(?,?,?,?,?,?,NULL,NULL,NULL)""",(*key,decision.evidence_ref,now))
                    if decision.statement and decision.statement.strip():
                        c.execute("INSERT OR IGNORE INTO fan_competition_appeal_statements VALUES(?,?,?,?,?,?)",
                                  (*key,decision.statement.strip(),now))
                else:
                    involved=c.execute("""SELECT 1 FROM fan_competition_evidence WHERE
                          period=? AND starts=? AND user_id=? AND account_created=? AND kind='fraud' AND actor=?""",
                          (*key,actor)).fetchone()
                    if actor==fraud[0] or involved:
                        raise HTTPException(403,"A separate appeal reviewer is required")
                    changed=c.execute("""UPDATE fan_competition_appeals SET resolved_by=?,reversed=?,resolved=?
                      WHERE period=? AND starts=? AND user_id=? AND account_created=? AND resolved IS NULL""",
                        (actor,decision.confirmed,now,*key)).rowcount
                    if not changed:
                        raise HTTPException(409,"No pending appeal")
                    c.execute("INSERT INTO fan_competition_evidence VALUES(?,?,?,?,?,?,?,?)",
                         (*key,kind,actor,decision.evidence_ref,now))
                    for table in ("fan_reward_ledger","fan_championship_titles"):
                        c.execute(f"UPDATE {table} SET correction_pending=1 WHERE period=? AND starts=?",key[:2])
        return JSONResponse({"recorded":True},headers=NO_STORE)

    @api.post("/championship-disqualification")
    def disqualify_competitor(decision:Disqualification, authorization:str=Header(None)):
        gate()
        admin=admin_from(authorization)
        if not public_request.get() and os.environ.get("YALLA90_V3_TEST_CHAMPIONSHIPS")!="1":
            raise HTTPException(404)
        starts=decision.starts
        if (not decision.confirmed or decision.user_id==admin["id"] or starts.utcoffset()!=timedelta(0)
                or starts!=championships.window_start(starts,decision.period) or starts>clock()):
            raise HTTPException(400,"Confirmed independent review and a valid Baghdad period are required")
        with closing(db()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            account=c.execute("SELECT created FROM users WHERE id=?",(decision.user_id,)).fetchone()
            if not account:
                raise HTTPException(404)
            key=(decision.period,starts.isoformat(),decision.user_id,account[0])
            c.execute("INSERT OR IGNORE INTO fan_competition_evidence VALUES(?,?,?,?,?,?,?,?)",
                      (*key,"fraud",admin["id"],decision.evidence_ref,clock().isoformat()))
            count=c.execute("""SELECT COUNT(*) FROM fan_competition_evidence e JOIN users u ON u.id=e.actor
                          WHERE e.period=? AND e.starts=? AND e.user_id=? AND e.account_created=?
                          AND e.kind='fraud' AND e.evidence_ref=? AND u.is_admin=1""",(*key,decision.evidence_ref)).fetchone()[0]
            if count<2:
                return JSONResponse({"recorded":True,"status":"awaiting_independent_review"},headers=NO_STORE)
            recorded=c.execute("""INSERT OR IGNORE INTO fan_competition_disqualifications VALUES(?,?,?,?,?,?,?)""",
                (decision.period,starts.isoformat(),decision.user_id,account[0],admin["id"],
                 decision.evidence_ref,clock().isoformat())).rowcount
            if recorded:
                for table in ("fan_reward_ledger","fan_championship_titles"):
                    c.execute(f"""UPDATE {table} SET correction_pending=1
                                WHERE period=? AND starts=?""",(decision.period,starts.isoformat()))
        return JSONResponse({"recorded":bool(recorded),"staging_only":True},headers=NO_STORE)

    @api.get("/championships")
    def championship_history(authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        with closing(db()) as c:
            rows=c.execute("""SELECT period,starts,ends,confirmed,reward_days FROM fan_championship_history
                              WHERE user_id=? AND account_created=? ORDER BY ends DESC LIMIT 100""",
                           (user["id"],user["created"])).fetchall()
        return JSONResponse({"history":[dict(row) for row in rows],"reward_activation":True},headers=NO_STORE)

    @api.get("/fan-rank/{period}")
    def leaderboard(period:str, authorization:str=Header(None)):
        gate()
        user=user_from(authorization) if authorization or not public_request.get() else {"id":None,"created":None}
        if not public_request.get() and os.environ.get("YALLA90_V3_TEST_RANKING_POLICY")!="kickoff-shared-rank-v1":
            raise HTTPException(409,"Test leaderboard policy is disabled")
        cutoff=championships.window_start(clock(),period) if period!="all" else None
        with closing(db()) as c:
            rows=rankings(c,cutoff,user,period)
        return JSONResponse({"rankings":rows,"period":period,"policy":SCORING_RULE if public_request.get() else "test only"},headers=NO_STORE)

    def emergency_stop(c):
        row=c.execute("SELECT value FROM settings WHERE key='v31_chat_emergency_stop'").fetchone()
        return os.environ.get("YALLA90_V3_CHAT_EMERGENCY_STOP")=="1" or bool(row and row[0]=="1")

    def discussion_room(c, ident, language):
        if ((not public_request.get() and os.environ.get("YALLA90_V3_TEST_DISCUSSION")!="1")
                or (emergency_stop(c) if public_request.get() else os.environ.get("YALLA90_V3_CHAT_EMERGENCY_STOP")=="1")
                or language not in seo.LANGUAGES):
            raise HTTPException(404)
        now=clock()
        status=discussion.room_status(fixture(ident),now)
        if status=="expired":
            discussion.remove_room_messages(c,ident,now.isoformat())
            c.commit()
        if status!="open":
            raise HTTPException(409,{"upcoming":"discussion_opens_later","closed":"discussion_closed",
                                     "expired":"discussion_closed"}.get(status,"discussion_unverified"))

    def reviewed_message(c, ident, language, message):
        row=discussion.room_message(c,ident,language,message)
        decision=c.execute("SELECT visible FROM fan_moderation_audit WHERE message=? ORDER BY id DESC LIMIT 1",(message,)).fetchone()
        if not decision or not decision[0]:
            raise HTTPException(404)
        return row

    @api.get("/discussion/{ident}/{language}")
    def room(ident:str,language:str,after:int=0,authorization:str=Header(None)):
        gate()
        user=user_from(authorization) if authorization or not public_request.get() else None
        with closing(db()) as c, c:
            discussion_room(c,ident,language)
            rows=c.execute("""SELECT m.id,m.sent,m.body,m.reply,
                                CASE WHEN p.public=1 THEN p.username END AS username,
                                CASE WHEN p.public=1 THEN p.avatar END AS avatar,
                                (m.user_id=? AND m.account_created=?) AS mine,
                                m.user_id AS _uid,m.account_created AS _created,
                                (SELECT COUNT(*) FROM fan_championship_history t WHERE t.user_id=m.user_id
                                    AND t.account_created=m.account_created AND t.period='week') weekly_titles,
                                (SELECT COUNT(*) FROM fan_championship_history t WHERE t.user_id=m.user_id
                                    AND t.account_created=m.account_created AND t.period='month') monthly_titles,
                                (SELECT COUNT(*) FROM fan_message_likes l WHERE l.message=m.id) likes,
                                (m.hidden=1) AS pending
                                FROM fan_messages m LEFT JOIN fan_profile_identity p USING(user_id,account_created)
                                WHERE fixture=? AND language=? AND id>? AND (
                                  (hidden=0 AND 1=(SELECT a.visible FROM fan_moderation_audit a WHERE a.message=m.id ORDER BY a.id DESC LIMIT 1))
                                  -- the sender also sees their own message while it waits for review
                                  OR (hidden=1 AND m.user_id=? AND m.account_created=?
                                      AND NOT EXISTS(SELECT 1 FROM fan_moderation_audit a WHERE a.message=m.id)))
                                AND NOT EXISTS(SELECT 1 FROM fan_account_mutes mu WHERE mu.user_id=?
                                    AND mu.account_created=? AND mu.muted_id=m.user_id AND mu.muted_created=m.account_created)
                                ORDER BY id DESC LIMIT 50""",(user["id"] if user else None,user["created"] if user else None,
                                ident,language,max(after,0),user["id"] if user else None,user["created"] if user else None,
                                user["id"] if user else None,user["created"] if user else None)).fetchall()[::-1]
            vip=set()
            try:   # Premium members carry a VIP badge in the chat
                moment=clock().isoformat()
                for row in rows:
                    hit=c.execute("SELECT premium_until FROM users WHERE id=? AND created=?",(row["_uid"],row["_created"])).fetchone()
                    if hit and hit[0] and hit[0]>moment:
                        vip.add(row["id"])
            except sqlite3.Error:
                pass
        members=release_enabled() or os.environ.get("YALLA90_V3_PUBLIC_PROFILE_RELEASE")=="1"
        return JSONResponse([{**{key:value for key,value in dict(row).items()
                                 if not key.startswith("_") and (key not in ("username","avatar") or members)},
                              "vip":row["id"] in vip} for row in rows],headers=NO_STORE)

    @api.post("/discussion/{ident}/{language}/presence")
    def presence(ident:str,language:str,authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        with closing(db()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            discussion_room(c,ident,language)
            now=clock()
            cutoff=(now-timedelta(minutes=2)).isoformat()
            c.execute("DELETE FROM fan_room_presence WHERE fixture=? AND language=? AND heartbeat<?",
                      (ident,language,cutoff))
            c.execute("""INSERT INTO fan_room_presence VALUES(?,?,?,?,?) ON CONFLICT(fixture,language,user_id,account_created)
                         DO UPDATE SET heartbeat=excluded.heartbeat""",
                      (ident,language,user["id"],user["created"],now.isoformat()))
            count=c.execute("SELECT COUNT(*) FROM fan_room_presence WHERE fixture=? AND language=? AND heartbeat>=?",
                            (ident,language,cutoff)).fetchone()[0]
        return JSONResponse({"active_accounts":count,"seconds":120},headers=NO_STORE)

    def active_restriction(c,user,now):
        if os.environ.get("YALLA90_V3_TEST_CHAT_PENALTIES")!="1":
            return None
        return c.execute("""SELECT id,enforcement_until FROM fan_chat_restrictions
                  WHERE user_id=? AND account_created=? AND reversed IS NULL AND enforcement_until>?
                  ORDER BY enforcement_until DESC LIMIT 1""",(user["id"],user["created"],now.isoformat())).fetchone()

    @api.get("/discussion-restriction")
    def own_restriction(authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        now=clock()
        with closing(db()) as c:
            row=active_restriction(c,user,now)
        return JSONResponse({"active":bool(row),"restriction":row[0] if row else None,
                             "permanent":bool(row and row[1]==discussion.PERMANENT),
                             "remaining_seconds":max(0,int((archive_policy.instant(row[1])-now).total_seconds())) if row and row[1]!=discussion.PERMANENT else 0},
                            headers=NO_STORE)

    @api.post("/discussion/{ident}/{language}")
    def send_message(ident:str,language:str,message:discussion.Message,authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        with closing(db()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            discussion_room(c,ident,language)
            now=clock()
            if active_restriction(c,user,now):
                raise HTTPException(403,"Discussion access is restricted in staging")
            if message.reply:
                reviewed_message(c,ident,language,message.reply)
            require_participation(c,user)
            policy=public_moderation_policy(c) if public_request.get() else discussion.reviewed_policy()
            stamp=now.isoformat()
            discussion.metric(c,"messages_submitted",stamp)
            try:
                clean,decision=discussion.moderation_decision(message.body,policy)
                ident_message=discussion.post_message(c,ident,language,user,now,message,clean)
            except HTTPException:
                discussion.metric(c,"messages_blocked",stamp)
                c.commit()
                raise
            visible=(decision=="safe" and policy.get("allow_auto_publish") is True
                     and os.environ.get("YALLA90_V3_TEST_CHAT_AUTOPUBLISH")=="1")
            if visible:
                c.execute("INSERT INTO fan_moderation_audit(message,reviewer,visible,decided) VALUES(?,0,1,?)",
                          (ident_message,now.isoformat()))
            else:
                discussion.metric(c,"messages_held",stamp)
                c.execute("UPDATE fan_messages SET hidden=1 WHERE id=?",(ident_message,))
        return JSONResponse({"id":ident_message,"status":"visible" if visible else "pending_review"},headers=NO_STORE)

    @api.put("/discussion/{ident}/{language}/{message}/like")
    @api.delete("/discussion/{ident}/{language}/{message}/like")
    def like_message(request:Request,ident:str,language:str,message:int,authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        with closing(db()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            discussion_room(c,ident,language)
            reviewed_message(c,ident,language,message)
            params=(message,user["id"],user["created"])
            if request.method=="PUT":
                c.execute("INSERT OR IGNORE INTO fan_message_likes VALUES(?,?,?)",params)
            else:
                c.execute("DELETE FROM fan_message_likes WHERE message=? AND user_id=? AND account_created=?",params)
        return JSONResponse({"liked":request.method=="PUT"},headers=NO_STORE)

    @api.post("/discussion/{ident}/{language}/{message}/report")
    def report_message(ident:str,language:str,message:int,report:discussion.Report,authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        if report.category not in discussion.REPORT_CATEGORIES:
            raise HTTPException(400,"Invalid report reason")
        with closing(db()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            discussion_room(c,ident,language)
            if active_restriction(c,user,clock()):
                raise HTTPException(403,"Discussion access is restricted in staging")
            row=reviewed_message(c,ident,language,message)
            if row["user_id"]==user["id"] and row["account_created"]==user["created"]:
                raise HTTPException(400,"Cannot report your own message")
            now=clock().isoformat()
            cutoff=(clock()-timedelta(minutes=10)).isoformat()
            if c.execute("SELECT COUNT(*) FROM fan_report_events WHERE user_id=? AND account_created=? AND created>=?",
                         (user["id"],user["created"],cutoff)).fetchone()[0]>=5:
                raise HTTPException(429,"Report limit reached")
            changed=c.execute("INSERT OR IGNORE INTO fan_message_reports VALUES(?,?,?,?)",
                              (message,user["id"],user["created"],report.category)).rowcount
            if changed:
                discussion.metric(c,"reports_received",clock().isoformat())
                c.execute("INSERT INTO fan_report_events(user_id,account_created,created) VALUES(?,?,?)",
                          (user["id"],user["created"],now))
            reports=c.execute("""SELECT COUNT(DISTINCT r.user_id) FROM fan_message_reports r
                         JOIN users u ON u.id=r.user_id AND u.created=r.account_created WHERE r.message=?""",
                              (message,)).fetchone()[0]
            if reports>=3:
                c.execute("UPDATE fan_messages SET hidden=1 WHERE id=?",(message,))
        return JSONResponse({"recorded":bool(changed),"pending_review":reports>=3,
                             "penalty_applied":False},headers=NO_STORE)

    @api.put("/discussion/{ident}/{language}/{message}/mute")
    @api.delete("/discussion/{ident}/{language}/{message}/mute")
    def mute_account(request:Request,ident:str,language:str,message:int,authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        with closing(db()) as c,c:
            discussion_room(c,ident,language)
            row=reviewed_message(c,ident,language,message)
            if row["user_id"]==user["id"]:
                raise HTTPException(400,"Cannot mute your own account")
            params=(user["id"],user["created"],row["user_id"],row["account_created"])
            if request.method=="PUT":
                c.execute("INSERT OR IGNORE INTO fan_account_mutes VALUES(?,?,?,?)",params)
            else:
                c.execute("""DELETE FROM fan_account_mutes WHERE user_id=? AND account_created=?
                             AND muted_id=? AND muted_created=?""",params)
        return JSONResponse({"muted":request.method=="PUT"},headers=NO_STORE)

    @api.post("/moderation/{message}/restriction")
    def restrict_account(message:int,decision:Restriction,authorization:str=Header(None)):
        gate()
        admin=admin_from(authorization)
        if not decision.policy_confirmed or os.environ.get("YALLA90_V3_TEST_CHAT_PENALTIES")!="1":
            raise HTTPException(409,"Progressive staging policy is disabled")
        policy=discussion.reviewed_policy()
        days=[1,3,7,30]
        retention=policy.get("evidence_retention_days",30)
        if (not isinstance(days,list) or not days or len(days)>10 or any(type(x) is not int or not 1<=x<=365 for x in days)
                or days!=sorted(days) or type(retention) is not int or not 1<=retention<=365):
            raise HTTPException(409,"Reviewed penalty and retention policy required")
        now=clock()
        with closing(db()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT user_id,account_created,hidden FROM fan_messages WHERE id=?",(message,)).fetchone()
            reviewed=c.execute("SELECT visible,reviewer FROM fan_moderation_audit WHERE message=? ORDER BY id DESC LIMIT 1",
                               (message,)).fetchone()
            if not row or not row["hidden"] or row["user_id"]==admin["id"] or not reviewed or reviewed[0]:
                raise HTTPException(409,"Independently reviewed hidden message required")
            prior=c.execute("""SELECT COUNT(*) FROM fan_chat_restrictions
                               WHERE user_id=? AND account_created=? AND reversed IS NULL""",
                            (row["user_id"],row["account_created"])).fetchone()[0]
            if decision.permanent and (prior<4 or reviewed[1] in (admin["id"],row["user_id"],0)):
                raise HTTPException(409,"Permanent restrictions require repeated confirmed violations and a separate reviewer")
            end=discussion.PERMANENT if decision.permanent else (now+timedelta(days=days[min(prior,len(days)-1)])).isoformat()
            cursor=c.execute("""INSERT OR IGNORE INTO fan_chat_restrictions
                (user_id,account_created,actor,message_id,evidence,created,enforcement_until,evidence_until)
                VALUES(?,?,?,?,?,?,?,?)""",(row["user_id"],row["account_created"],admin["id"],message,
                decision.evidence,now.isoformat(),end,
                (now+timedelta(days=retention)).isoformat()))
        return JSONResponse({"recorded":bool(cursor.rowcount),"staging_only":True},headers=NO_STORE)

    @api.put("/moderation/{message}/malicious-report")
    def adjudicate_report(message:int, decision:FalseReportReview, authorization:str=Header(None)):
        gate()
        actor=admin_from(authorization)["id"]
        if os.environ.get("YALLA90_V3_TEST_CHAT_PENALTIES")!="1":
            raise HTTPException(404)
        discussion.reviewed_policy()
        now=clock()
        with closing(db()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            report=c.execute("""SELECT r.rowid,r.account_created,m.user_id FROM fan_message_reports r
                 JOIN users u ON u.id=r.user_id AND u.created=r.account_created JOIN fan_messages m ON m.id=r.message
                 WHERE r.message=? AND r.user_id=?""",(message,decision.reporter)).fetchone()
            if not report or actor in (decision.reporter,report[2]):
                raise HTTPException(409,"Independent review of an existing report required")
            review=c.execute("SELECT visible,reviewer FROM fan_moderation_audit WHERE message=? ORDER BY id DESC LIMIT 1",
                             (message,)).fetchone()
            if not review or not review[0] or not review[1]:
                raise HTTPException(409,"A human reviewer must first clear the reported message")
            key=(message,decision.reporter,report[1])
            case=c.execute("""SELECT first_reviewer,confirmed_by,evidence FROM fan_malicious_reports
                         WHERE message=? AND reporter=? AND account_created=?""",key).fetchone()
            if not case or not case[2]:
                c.execute("""INSERT INTO fan_malicious_reports VALUES(?,?,?,?,NULL,NULL,?,?)
                            ON CONFLICT(message,reporter,account_created) DO UPDATE SET
                            first_reviewer=excluded.first_reviewer,evidence=excluded.evidence,recorded=excluded.recorded
                            WHERE confirmed_by IS NULL""",(*key,actor,decision.evidence_ref,now.isoformat()))
                return JSONResponse({"status":"pending"},headers=NO_STORE)
            if case[1]:
                return JSONResponse({"status":"confirmed"},headers=NO_STORE)
            if case[0]==actor or case[2]!=decision.evidence_ref:
                raise HTTPException(409,"A second reviewer must confirm the same evidence")
            count=c.execute("""SELECT COUNT(*) FROM fan_chat_restrictions WHERE user_id=? AND account_created=?
                              AND reversed IS NULL""",(decision.reporter,report[1])).fetchone()[0]
            # A negative, monotonically allocated source ID keeps this sanction distinct from message violations.
            source=c.execute("SELECT COALESCE(MIN(message_id),0) FROM fan_chat_restrictions WHERE message_id<0").fetchone()[0]-1
            restriction=c.execute("""INSERT INTO fan_chat_restrictions
                         (user_id,account_created,actor,message_id,evidence,created,enforcement_until,evidence_until)
                         VALUES(?,?,?,?,?,?,?,?)""",(decision.reporter,report[1],actor,source,decision.evidence_ref,now.isoformat(),
                         (now+timedelta(days=(1,3,7,30)[min(count,3)])).isoformat(),(now+timedelta(days=30)).isoformat())).lastrowid
            c.execute("""UPDATE fan_malicious_reports SET confirmed_by=?,restriction=?
                         WHERE message=? AND reporter=? AND account_created=?""",(actor,restriction,*key))
        return JSONResponse({"status":"confirmed"},headers=NO_STORE)

    @api.put("/moderation/restrictions/{ident}/evidence-hold")
    def record_evidence_hold(ident:int, hold:EvidenceHold, authorization:str=Header(None)):
        gate()
        admin=admin_from(authorization)
        now=clock().isoformat()
        with closing(db()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT evidence FROM fan_chat_restrictions WHERE id=?",(ident,)).fetchone()
            if not row or hold.active and not row[0]:
                raise HTTPException(404)
            c.execute("INSERT INTO fan_chat_hold_events(restriction,actor,active,reason_ref,recorded) VALUES(?,?,?,?,?)",
                      (ident,admin["id"],hold.active,hold.reason_ref,now))
            if not hold.active:
                discussion.purge_evidence(c,now)
        return JSONResponse({"active":hold.active},headers=NO_STORE)

    @api.post("/moderation/restrictions/{ident}/appeal")
    def file_appeal(ident:int,appeal:Appeal,authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        with closing(db()) as c,c:
            row=c.execute("""SELECT 1 FROM fan_chat_restrictions WHERE id=? AND user_id=?
                             AND account_created=? AND reversed IS NULL""",(ident,user["id"],user["created"])).fetchone()
            if not row:
                raise HTTPException(404)
            changed=c.execute("INSERT OR IGNORE INTO fan_chat_appeals(restriction,body,filed) VALUES(?,?,?)",
                              (ident,appeal.statement,clock().isoformat())).rowcount
        return JSONResponse({"recorded":bool(changed)},headers=NO_STORE)

    @api.put("/moderation/restrictions/{ident}/appeal")
    def resolve_appeal(ident:int,reverse:StrictBool=Body(...),authorization:str=Header(None)):
        gate()
        admin=admin_from(authorization)
        now=clock().isoformat()
        with closing(db()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("""SELECT r.actor,r.user_id,f.first_reviewer FROM fan_chat_restrictions r
                             LEFT JOIN fan_malicious_reports f ON f.restriction=r.id WHERE r.id=?""",(ident,)).fetchone()
            if not row or admin["id"] in (row["actor"],row["user_id"],row["first_reviewer"]):
                raise HTTPException(409,"An independent appeal reviewer is required")
            result=c.execute("""UPDATE fan_chat_appeals SET reviewed=?,reviewer=?,outcome=?
                                WHERE restriction=? AND reviewed IS NULL""",
                             (now,admin["id"],"reversed" if reverse else "upheld",ident))
            if not result.rowcount:
                raise HTTPException(404)
            if reverse:
                c.execute("UPDATE fan_chat_restrictions SET reversed=? WHERE id=?",(now,ident))
        return JSONResponse({"reversed":reverse},headers=NO_STORE)

    @api.get("/moderation")
    def moderation_queue(authorization:str=Header(None)):
        gate()
        admin_from(authorization)
        with closing(db()) as c:
            rows=c.execute("""SELECT m.id,m.fixture,m.language,m.sent,m.body,m.hidden,
                              (SELECT COUNT(*) FROM fan_message_reports r WHERE r.message=m.id) AS reports
                              FROM fan_messages m WHERE NOT EXISTS(SELECT 1 FROM fan_message_removals x WHERE x.message=m.id)
                              AND (m.hidden=1 OR NOT EXISTS(
                              SELECT 1 FROM fan_moderation_audit a WHERE a.message=m.id AND a.visible=1) OR EXISTS(
                              SELECT 1 FROM fan_message_reports r WHERE r.message=m.id))
                              ORDER BY (reports>=2) DESC,m.id DESC LIMIT 100""").fetchall()
        return JSONResponse([dict(row) for row in rows],headers=NO_STORE)

    @api.put("/moderation/{message}")
    def moderate(message:int,visible:StrictBool=Body(...),authorization:str=Header(None)):
        gate()
        admin=admin_from(authorization)
        with closing(db()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT fixture,language,body,user_id FROM fan_messages WHERE id=?",(message,)).fetchone()
            if not row:
                raise HTTPException(404)
            if c.execute("SELECT 1 FROM fan_message_removals WHERE message=?",(message,)).fetchone():
                raise HTTPException(409,"A removed message cannot be restored")
            if visible:
                if row["user_id"]==admin["id"]:
                    raise HTTPException(409,"A different moderator must review the message")
                discussion_room(c,row["fixture"],row["language"])
                if public_request.get():
                    discussion.moderation_decision(row["body"],public_moderation_policy(c))
                else:
                    discussion.check_message(row["body"])
            c.execute("UPDATE fan_messages SET hidden=? WHERE id=?",(not visible,message))
            c.execute("INSERT INTO fan_moderation_audit(message,reviewer,visible,decided) VALUES(?,?,?,?)",
                      (message,admin["id"],visible,clock().isoformat()))
        return JSONResponse({"visible":visible,"penalty_applied":False},headers=NO_STORE)

    @api.post("/analysis/{language}")
    def write_analysis(language:str, article:Analysis, authorization:str=Header(None)):
        gate()
        author=admin_from(authorization)
        if language not in seo.LANGUAGES:
            raise HTTPException(404)
        fixture(article.fixture)
        with closing(db()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            quality(c,article.body,article.sources,language)
            slug=uuid4().hex
            c.execute("INSERT INTO football_analysis VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (slug,language,article.fixture,article.phase,article.access,article.title,article.body,
                       json.dumps(article.sources),author["id"],clock().isoformat()))
        return JSONResponse({"slug":slug,"state":"private draft"},headers=NO_STORE)

    @api.get("/analysis/{language}")
    def list_analysis(language:str,authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        if language not in seo.LANGUAGES:
            raise HTTPException(404)
        with closing(db()) as c:
            rows=c.execute("""SELECT a.slug,a.title,a.access,a.phase,a.fixture,
                              COALESCE(r.visible,0) AS reviewed FROM football_analysis a
                              LEFT JOIN football_analysis_reviews r USING(language,slug)
                              WHERE language=? AND (? OR r.visible=1)
                              ORDER BY a.created DESC LIMIT 100""",(language,user["is_admin"])).fetchall()
        return JSONResponse([dict(row) for row in rows],headers=NO_STORE)

    @api.put("/analysis/{language}/{slug}/review")
    def review_analysis(language:str,slug:str,visible:StrictBool=Body(...),authorization:str=Header(None)):
        gate()
        reviewer=admin_from(authorization)
        with closing(db()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            article=c.execute("SELECT author FROM football_analysis WHERE language=? AND slug=?",
                              (language,slug)).fetchone()
            if not article:
                raise HTTPException(404)
            if visible and article["author"]==reviewer["id"]:
                raise HTTPException(409,"A different editor must review the article")
            c.execute("DELETE FROM football_premium_release WHERE language=? AND slug=?",(language,slug))
            c.execute("""INSERT INTO football_analysis_reviews VALUES(?,?,?,?,?) ON CONFLICT(language,slug)
                         DO UPDATE SET reviewer=excluded.reviewer,reviewed=excluded.reviewed,visible=excluded.visible""",
                      (language,slug,reviewer["id"],clock().isoformat(),visible))
        return JSONResponse({"private_preview_visible":visible},headers=NO_STORE)

    @api.get("/analysis-editorial-queue/{language}")
    def editorial_queue(language:str,authorization:str=Header(None)):
        gate()
        admin_from(authorization)
        if language not in seo.LANGUAGES:
            raise HTTPException(404)
        with closing(db()) as c:
            result=analysis_release.daily_queue(c,clock().date().isoformat(),language)
        return JSONResponse(result,headers=NO_STORE)

    @api.put("/analysis/{language}/{slug}/approve-release")
    def approve_analysis_release(language:str,slug:str,decision:AnalysisRelease,authorization:str=Header(None)):
        gate()
        reviewer=admin_from(authorization)
        # Record release decisions in staging without switching on any public surface.
        with closing(db()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            analysis_release.approve(c,language,slug,decision.article_key,reviewer["id"],clock())
        return JSONResponse({"approved":True,"public_surface_enabled":analysis_release.enabled()},headers=NO_STORE)

    @api.put("/analysis/{language}/{slug}/approve-premium")
    def approve_premium(language:str,slug:str,authorization:str=Header(None)):
        gate()
        reviewer=admin_from(authorization)
        with closing(db()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            analysis_release.approve_premium(c,language,slug,reviewer["id"],clock())
        return JSONResponse({"approved":True},headers=NO_STORE)

    @app.get("/member-analysis/{language}",include_in_schema=False)
    def member_analysis_page(language:str):
        if not analysis_release.enabled() or language not in seo.LANGUAGES:
            raise HTTPException(404)
        markup="""<ul id="member-articles" class="an-list an-member"></ul><article id="member-body" hidden></article>
        <script>
        (()=>{const token=localStorage.getItem('kp_tok'), list=document.querySelector('#member-articles');
          const body=document.querySelector('#member-body'), root='/api/member-analysis/__LANG__';
          const request=async path=>{const r=await fetch(path,{headers:token?{Authorization:'Bearer '+token}:{}});
            if(!r.ok)throw Error();return r.json();};
          const unavailable=()=>{body.hidden=false;body.textContent='🔒 Premium';};
          request(root).then(rows=>{if(!rows.length){body.hidden=false;body.className='an-card an-empty';body.textContent=__EMPTY__;return;}for(const row of rows){
            const item=document.createElement('li'), button=document.createElement('button');
            button.textContent=row.title;item.append(button);list.append(item);
            button.onclick=()=>request(root+'/'+encodeURIComponent(row.slug))
              .then(article=>{body.hidden=false;body.replaceChildren();const p=document.createElement('p');
                p.textContent=article.body;body.append(p);}).catch(unavailable);
          }}).catch(unavailable);
        })();
        </script>""".replace("__LANG__",language).replace("__HOME__",seo.path(language,None)).replace(
            "__EMPTY__",seo.script_json(analysis_release.EMPTY[language]))
        response=analysis_release.page(language,"Premium · "+analysis_release.LABELS[language],
                    "/member-analysis/"+language,markup,active="analysis")
        response.headers.update(NO_STORE)
        return response

    @app.get("/api/member-analysis/{language}")
    @app.get("/api/member-analysis/{language}/{slug}")
    def member_analysis(language:str,slug:str|None=None,authorization:str=Header(None)):
        if not analysis_release.enabled() or language not in seo.LANGUAGES:
            raise HTTPException(404)
        if slug and not premium(user_from(authorization)):
            raise HTTPException(404)
        with closing(db()) as c:
            rows=c.execute("""SELECT a.slug,a.title,CASE WHEN ? IS NOT NULL THEN a.body END body
                 FROM football_analysis a JOIN football_analysis_reviews r USING(language,slug)
                 JOIN football_premium_release p USING(language,slug)
                 WHERE a.language=? AND a.access='premium' AND r.visible=1 AND (? IS NULL OR a.slug=?)
                 ORDER BY p.released_at DESC LIMIT 100""",(slug,language,slug,slug)).fetchall()
        if slug and not rows:
            raise HTTPException(404)
        return JSONResponse(dict(rows[0]) if slug else [dict(row) for row in rows],headers=NO_STORE)

    @api.get("/analysis/{language}/{slug}")
    def read_analysis(language:str,slug:str,authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        with closing(db()) as c:
            row=c.execute("""SELECT a.*,COALESCE(r.visible,0) AS visible FROM football_analysis a
                             LEFT JOIN football_analysis_reviews r USING(language,slug)
                             WHERE language=? AND slug=?""",(language,slug)).fetchone()
        if not row or not user["is_admin"] and not (
            row["visible"] and (row["access"]=="free" or premium(user))
        ):
            raise HTTPException(404)
        record={k:row[k] for k in ("title","body","fixture","phase","access")}
        record["state"]="private draft"
        return JSONResponse(record,headers=NO_STORE)

    @api.get("/moderation/cases")
    def moderation_cases(authorization:str=Header(None)):
        gate()
        admin_from(authorization)
        with closing(db()) as c:
            restrictions=c.execute("""SELECT r.id,r.enforcement_until,r.reversed,a.outcome,CASE WHEN a.reviewed IS NULL THEN a.body END AS appeal,
                         a.filed IS NOT NULL AND a.reviewed IS NULL AS pending_appeal
                         FROM fan_chat_restrictions r LEFT JOIN fan_chat_appeals a ON a.restriction=r.id
                         ORDER BY r.id DESC LIMIT 100""").fetchall()
            reports=c.execute("""SELECT r.message,r.user_id FROM fan_message_reports r
                              JOIN fan_messages m ON m.id=r.message ORDER BY r.rowid DESC LIMIT 100""").fetchall()
            counts={
                "retained_messages":c.execute("SELECT COUNT(*) FROM fan_messages").fetchone()[0],
                "hidden_messages":c.execute("SELECT COUNT(*) FROM fan_messages WHERE hidden=1").fetchone()[0],
                "retained_reports":c.execute("SELECT COUNT(*) FROM fan_message_reports").fetchone()[0],
                "confirmed_malicious_reports":c.execute("SELECT COUNT(*) FROM fan_malicious_reports WHERE confirmed_by IS NOT NULL").fetchone()[0],
                "active_restrictions":c.execute("SELECT COUNT(*) FROM fan_chat_restrictions WHERE reversed IS NULL AND enforcement_until>?",(clock().isoformat(),)).fetchone()[0],
            }
            events={r["key"]:dict(r) for r in c.execute("SELECT key,count,updated FROM fan_chat_metrics")}
            for key in ("messages_submitted","messages_blocked","messages_held","reports_received","messages_removed",
                        "removed_bodies_redacted","case_evidence_redacted","expired_messages_deleted","expired_likes",
                        "expired_reports","expired_presence_deleted","room_cleanup_batches","maintenance_batches",
                        "cleanup_checks_missing_fixture_evidence"):
                counts[key]=events.get(key,{}).get("count",0)
            counts["confirmed_violations"]=c.execute("SELECT COUNT(*) FROM fan_chat_restrictions").fetchone()[0]
            counts["appeals_filed"]=c.execute("SELECT COUNT(*) FROM fan_chat_appeals").fetchone()[0]
            counts["appeals_pending"]=c.execute("SELECT COUNT(*) FROM fan_chat_appeals WHERE reviewed IS NULL").fetchone()[0]
            cutoff=(clock()-timedelta(minutes=2)).isoformat()
            rooms=c.execute("SELECT DISTINCT fixture,language FROM fan_room_presence WHERE heartbeat>=?",(cutoff,)).fetchall()
            stopped=emergency_stop(c) if public_request.get() else os.environ.get("YALLA90_V3_CHAT_EMERGENCY_STOP")=="1"
        fixtures=seo.fixtures(snapshot()[0])
        now=clock()
        counts["active_rooms_with_recent_presence"]=sum(not stopped and (public_request.get() or os.environ.get("YALLA90_V3_TEST_DISCUSSION")=="1")
          and row["fixture"] in fixtures and discussion.room_status(fixtures[row["fixture"]],now)=="open" for row in rooms)
        try:
            with closing(db()) as c:
                policy_version=(discussion.effective_policy(c) if public_request.get() else discussion.reviewed_policy())["version"]
        except HTTPException:
            policy_version=None
        return JSONResponse({"counts":counts,"restrictions":[dict(r) for r in restrictions],
                             "reports":[dict(r) for r in reports],
                             "emergency_stop":stopped,"policy_version":policy_version,
                             "cleanup_last_run":events.get("maintenance_batches",{}).get("updated"),
                             "room_cleanup_last_run":events.get("room_cleanup_batches",{}).get("updated")},headers=NO_STORE)

    @app.get("/api/community/moderation/dictionary",dependencies=[Depends(release_context)],include_in_schema=False)
    def dictionary(authorization:str=Header(None)):
        admin_from(authorization)
        with closing(db()) as c:
            base,digest,active=discussion.policy_state(c)
            pending=c.execute("""SELECT id,author,parent,policy,created FROM fan_dictionary_revisions
                       WHERE base_digest=? AND decision IS NULL ORDER BY id LIMIT 25""",(digest,)).fetchall()
            history=c.execute("""SELECT id,parent,author,created,reviewer,reviewed_at,decision,evidence_ref
                       FROM fan_dictionary_revisions WHERE base_digest=? AND decision IS NOT NULL
                       ORDER BY id DESC LIMIT 25""",(digest,)).fetchall()
        keys=("languages","exceptions","transliterations")
        return JSONResponse({"base_version":base["version"],"active":active["id"] if active else 0,
            "policy":json.loads(active["policy"]) if active else {key:base.get(key,[]) for key in keys},
            "pending":[{**dict(row),"policy":json.loads(row["policy"])} for row in pending],
            "history":[dict(row) for row in history]},headers=NO_STORE)

    @app.post("/api/community/moderation/dictionary",dependencies=[Depends(release_context)],include_in_schema=False)
    def propose_dictionary(edits:dict=Body(...),authorization:str=Header(None)):
        author=admin_from(authorization)
        encoded=discussion.validate_edits(edits)
        with closing(db()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            _,digest,active=discussion.policy_state(c)
            if c.execute("SELECT COUNT(*) FROM fan_dictionary_revisions WHERE base_digest=? AND decision IS NULL",
                         (digest,)).fetchone()[0]>=25:
                raise HTTPException(409,"Review outstanding changes before proposing more")
            ident=c.execute("""INSERT INTO fan_dictionary_revisions(base_digest,parent,author,policy,created)
                         VALUES(?,?,?,?,?)""",(digest,active["id"] if active else 0,author["id"],encoded,clock().isoformat())).lastrowid
        return JSONResponse({"revision":ident},headers=NO_STORE)

    @app.put("/api/community/moderation/dictionary/{revision}",dependencies=[Depends(release_context)],include_in_schema=False)
    def review_dictionary(revision:int,decision:EvidenceHold,authorization:str=Header(None)):
        reviewer=admin_from(authorization)
        with closing(db()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            _,digest,active=discussion.policy_state(c)
            row=c.execute("SELECT * FROM fan_dictionary_revisions WHERE id=?",(revision,)).fetchone()
            if (not row or row["base_digest"]!=digest or row["decision"] is not None or row["author"]==reviewer["id"]
                    or decision.active and row["parent"]!=(active["id"] if active else 0)):
                raise HTTPException(409,"Independent review of a current pending revision is required")
            c.execute("""UPDATE fan_dictionary_revisions SET reviewer=?,reviewed_at=?,decision=?,evidence_ref=?
                         WHERE id=?""",(reviewer["id"],clock().isoformat(),"approved" if decision.active else "rejected",decision.reason_ref,revision))
        return JSONResponse({"approved":decision.active},headers=NO_STORE)

    @app.post("/api/community/moderation/{message}/remove",dependencies=[Depends(release_context)],include_in_schema=False)
    def remove_message(message:int,decision:EvidenceHold,authorization:str=Header(None)):
        reviewer=admin_from(authorization)
        if not decision.active:
            raise HTTPException(400,"Explicit removal confirmation is required")
        with closing(db()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT user_id FROM fan_messages WHERE id=?",(message,)).fetchone()
            if not row:
                raise HTTPException(404)
            if row["user_id"]==reviewer["id"]:
                raise HTTPException(409,"A different moderator must remove the message")
            now=clock().isoformat()
            inserted=c.execute("INSERT OR IGNORE INTO fan_message_removals VALUES(?,?,?,?)",
                               (message,reviewer["id"],decision.reason_ref,now)).rowcount
            if inserted:
                c.execute("UPDATE fan_messages SET hidden=1 WHERE id=?",(message,))
                c.execute("INSERT INTO fan_moderation_audit(message,reviewer,visible,decided) VALUES(?,?,0,?)",(message,reviewer["id"],now))
                discussion.metric(c,"messages_removed",now)
                discussion.redact_removed(c,now,message)
        return JSONResponse({"removed":True},headers=NO_STORE)

    @app.put("/api/community/moderation/emergency-stop",dependencies=[Depends(release_context)],include_in_schema=False)
    def emergency_control(stopped:StrictBool=Body(...),authorization:str=Header(None)):
        actor=admin_from(authorization)
        with closing(db()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            if not stopped:
                public_moderation_policy(c)
            c.execute("INSERT OR REPLACE INTO settings VALUES('v31_chat_emergency_stop',?)",("1" if stopped else "0",))
            c.execute("INSERT INTO fan_chat_emergency_audit(actor,stopped,recorded) VALUES(?,?,?)",
                      (actor["id"],stopped,clock().isoformat()))
            effective=emergency_stop(c)
        return JSONResponse({"emergency_stop":effective},headers=NO_STORE)

    # Reuse the existing policy handlers. Editorial and operational settlement remain on their existing paths.
    release_paths={
        "/preferences","/profile-identity","/prediction-history","/dashboard","/shared-profile/{share_id}",
        "/fan/{ident}","/fan/{ident}/community","/fan-profile","/championships","/fan-rank/{period}","/championship-decisions",
        "/discussion/{ident}/{language}","/discussion/{ident}/{language}/presence","/discussion-restriction",
        "/discussion/{ident}/{language}/{message}/like","/discussion/{ident}/{language}/{message}/report",
        "/discussion/{ident}/{language}/{message}/mute","/moderation/restrictions/{ident}/appeal",
        "/moderation","/moderation/cases","/moderation/{message}","/moderation/{message}/restriction",
        "/moderation/{message}/malicious-report","/moderation/restrictions/{ident}/evidence-hold",
    }
    async def editorial_context(authorization:str=Header(None)):
        admin_from(authorization)

    editorial_paths={"/fixtures","/analysis/{language}","/analysis/{language}/{slug}",
                     "/analysis-editorial-queue/{language}","/analysis/{language}/{slug}/review",
                     "/analysis/{language}/{slug}/approve-release","/analysis/{language}/{slug}/approve-premium"}
    competition_paths={"/championship-review","/championship-eligibility","/championship-appeal",
                       "/championship-disqualification"}
    for route in api.routes:
        path=route.path.removeprefix("/api/private-v3")
        if path in release_paths:
            app.add_api_route("/api/community"+path,route.endpoint,methods=sorted(route.methods),
                              dependencies=[Depends(release_context)],include_in_schema=False)
        if path in editorial_paths:
            app.add_api_route("/api/community/editorial"+path,route.endpoint,methods=sorted(route.methods),
                              dependencies=[Depends(release_context),Depends(editorial_context)],include_in_schema=False)
        if path in competition_paths:
            app.add_api_route("/api/community"+path,route.endpoint,methods=sorted(route.methods),
                              dependencies=[Depends(release_context)],include_in_schema=False)

    app.include_router(api)

    @app.get("/fans/{username}",include_in_schema=False)
    def public_fan(username:str):
        if not release_enabled() and os.environ.get("YALLA90_V3_PUBLIC_PROFILE_RELEASE")!="1":
            raise HTTPException(404)
        with closing(db()) as c:
            row=c.execute("""SELECT p.username,p.avatar,p.user_id,p.account_created,
                       CASE WHEN v.visible=1 THEN u.account_country END country
                       FROM fan_profile_identity p JOIN users u ON u.id=p.user_id AND u.created=p.account_created
                       LEFT JOIN fan_country_privacy v USING(user_id,account_created)
                       WHERE p.username=? AND p.public=1""",(username,)).fetchone()
            if not row:
                raise HTTPException(404)
            account=(row["user_id"],row["account_created"])
            counts=dict(c.execute("""SELECT period,COUNT(*) FROM fan_championship_history
                 WHERE user_id=? AND account_created=? GROUP BY period""",account))
            total=c.execute("SELECT COUNT(*) FROM fan_picks WHERE user_id=? AND account_created=?",account).fetchone()[0]
            metrics=fan_metrics(total,fan_results(c,account),counts,row["account_created"],clock())
        return JSONResponse({"username":row["username"],"avatar":row["avatar"],"xp":metrics["xp"],
                             "fan_level":metrics["level"],"badges":metrics["badges"],"championships":counts,
                             "predictions":metrics["total"],"settled":metrics["settled"],"exact":metrics["exact"],
                             "accuracy":metrics["accuracy"],"since":str(row["account_created"])[:7],
                             **({"country":row["country"]} if row["country"] else {})},headers=NO_STORE)

    def _cards_dir():
        return Path(os.environ.get("DB_PATH",os.path.join(os.path.dirname(os.path.abspath(__file__)),"private","site.db"))).parent/"share-cards"

    def public_extra(payload,lang):
        """Real activity counts of a public profile (page and share card share them)."""
        extra={"country_label":"","quiz_xp":None,"quiz_level":None,"leagues":None,"votes":None,"vip":False,"hl_best":None,"fantasy":[]}
        country=payload.get("country")
        if country:
            try:
                names=json.loads(Path(__file__).with_name("country-names.json").read_text())
                extra["country_label"]="".join(chr(127397+ord(char)) for char in country)+" "+names[lang].get(country,country)
            except Exception:
                pass
        try:
            with closing(db()) as c:
                who=c.execute("SELECT user_id,account_created FROM fan_profile_identity WHERE username=? AND public=1",(payload["username"],)).fetchone()
                if who:
                    try:
                        import quiz
                        q=quiz.public_stats(c,who[0],who[1],lang)
                        extra["quiz_xp"],extra["quiz_level"]=q["xp"],(q["level_title"] if q["xp"] else None)
                    except Exception:
                        pass
                    try:   # a count only, never which leagues
                        import friends
                        extra["leagues"]=friends.count_for(c,who[0],who[1])
                    except Exception:
                        pass
                    try:
                        extra["votes"]=c.execute("SELECT COUNT(*) FROM potw_votes WHERE user_id=? AND account_created=?",tuple(who)).fetchone()[0]
                    except sqlite3.Error:
                        extra["votes"]=0
                    try:
                        import higher_lower, hl_page
                        extra["hl_best"]=higher_lower.best(c,{"id":who[0],"created":who[1]})
                        hg=hl_page.strings(lang); extra["hl_label"]=hg["title"]+" · "+hg["best"]
                    except Exception:
                        pass
                    try:   # Fantasy teams are public by design (name, league, total, rank)
                        import fantasy
                        fantasy.ensure(c)
                        for tid, in c.execute("SELECT id FROM fantasy_teams WHERE user_id=? AND account_created=? ORDER BY id",tuple(who)).fetchall():
                            extra["fantasy"].append(fantasy.summary(c,tid))
                    except Exception:
                        pass
                    try:
                        until=c.execute("SELECT premium_until FROM users WHERE id=? AND created=?",tuple(who)).fetchone()[0]
                        extra["vip"]=bool(until and until>clock().isoformat())
                    except Exception:
                        pass
        except Exception:
            pass
        return extra

    @app.get("/fan-profile/{username}",include_in_schema=False)
    def public_fan_page(username:str,lang:str="en"):
        if lang not in seo.LANGUAGES:
            raise HTTPException(404)
        payload=json.loads(public_fan(username).body)
        import profile_page
        extra=public_extra(payload,lang)
        result=analysis_release.page(lang,payload["username"],"/fan-profile/"+payload["username"],
                profile_page.render(lang,payload,extra)+'<section id="fan-public" hidden data-level="'+str(int(payload["fan_level"]))+'" data-badges="[]"></section>'
                '<script defer src="/assets/fan.js"></script>',active="",show_title=False,
                description=payload["username"]+" · YALLA90",image="/share/profile/"+payload["username"]+".png?lang="+lang)
        result.headers.update(NO_STORE)
        return result

    @app.get("/share/profile/{username}.png",include_in_schema=False)
    def public_fan_card(request:Request,username:str,lang:str="en",f:str="post"):
        """The public profile as a share card (only what the public page shows)."""
        import sharecards, profile_page
        if lang not in seo.LANGUAGES or f not in sharecards.SIZES:
            raise HTTPException(404)
        payload=json.loads(public_fan(username).body)
        extra=public_extra(payload,lang)
        g=profile_page.strings(lang)
        lg=sharecards.card_lang(lang)
        gl=profile_page.strings(lg)
        rows=[(gl["votes"],extra.get("votes")),(gl["quiz"],extra.get("quiz_xp")),(gl["leagues"],extra.get("leagues")),
              ("Higher or Lower",extra.get("hl_best"))]
        for t in extra.get("fantasy") or []:
            rows.append(("Fantasy · "+t["league_name"],f'{t["total"]}'+(f' · #{t["rank"]}' if t.get("rank") else "")))
        labels={"points":gl["points"],"predictions":gl["predictions"],"accuracy":gl["accuracy"],"level":gl.get("level","Level"),"cta":"yalla90.app/fan-profile/"+payload["username"]}
        path=sharecards.profile_card(payload,{"vip":extra.get("vip"),"rows":rows},lang,f,_cards_dir(),labels)
        return FileResponse(path,media_type="image/jpeg",headers={"Cache-Control":"public, max-age=600"})

    @app.get("/fan-achievements/{share_id}",dependencies=[Depends(release_context)],include_in_schema=False)
    def public_achievement(share_id:str,lang:str="en"):
        if lang not in seo.LANGUAGES:
            raise HTTPException(404)
        payload=json.loads(shared_profile(share_id).body)
        result=analysis_release.page(lang,"YALLA90",f"/fan-achievements/{share_id}",
                f'<img width="450" style="max-width:100%;height:auto" alt="XP · {payload["xp"]}" '
                f'src="/api/community/shared-profile/{escape(share_id,quote=True)}?card=true">')
        result.headers.update(NO_STORE)
        return result

    @app.get("/private-v3/{language}",include_in_schema=False)
    def preview(language:str):
        gate()
        if language not in seo.LANGUAGES:
            raise HTTPException(404)
        path=Path(__file__).with_name("private_v3.html")
        direction="rtl" if language in ("ar","fa","ku") else "ltr"
        markup=path.read_text().replace("__LANG__",escape(language)).replace("__DIR__",direction)
        return HTMLResponse(markup,headers=NO_STORE)
