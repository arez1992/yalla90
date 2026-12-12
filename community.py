"""Private V3 football analysis and fan competition foundations."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
import os
import re
from urllib.parse import urlsplit
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StrictBool, StrictInt

import archive_policy
import match_state
import match_discussion as discussion
import seo

SCHEMA = """
CREATE TABLE IF NOT EXISTS fan_picks (
 fixture TEXT NOT NULL, user_id INTEGER NOT NULL, account_created TEXT NOT NULL,
 home INT NOT NULL CHECK(home BETWEEN 0 AND 30), away INT NOT NULL CHECK(away BETWEEN 0 AND 30),
 submitted TEXT NOT NULL, PRIMARY KEY(fixture,user_id,account_created)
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
CREATE INDEX IF NOT EXISTS fan_points_by_account ON fan_points(user_id,account_created);
"""

SCHEMA += discussion.SCHEMA

NO_STORE = {"Cache-Control":"private, no-store", "X-Robots-Tag":"noindex"}
SCORING_RULE = "regulation-v1"
MAX_OBSERVATION_AGE = timedelta(minutes=3)


class Pick(BaseModel):
    home: StrictInt = Field(ge=0,le=30)
    away: StrictInt = Field(ge=0,le=30)
    confirmed: StrictBool


class Analysis(BaseModel):
    fixture: str = Field(max_length=20,pattern=r"^[0-9]+$")
    phase: str = Field(pattern=r"^(pre|post)$")
    access: str = Field(pattern=r"^(free|premium)$")
    title: str = Field(min_length=8,max_length=180)
    body: str = Field(min_length=400,max_length=18000)
    sources: list[str] = Field(min_length=1,max_length=10)


def points(home, away, actual_home, actual_away):
    margin, actual = home-away, actual_home-actual_away
    if (home,away)==(actual_home,actual_away):
        return 5
    if margin==actual:
        return 3
    if (margin>0 and actual>0) or (margin<0 and actual<0):
        return 2
    return 0


def observed(match, now):
    row, seen = match_state.observed_fixture(match)
    if not row or not seen or not now-MAX_OBSERVATION_AGE <= seen <= now:
        raise HTTPException(409,"Fresh official fixture timing is required")
    fixture = row["fixture"]
    kickoff = archive_policy.instant(fixture.get("date"))
    if kickoff is None:
        raise HTTPException(409,"Verified kickoff is required")
    return row, seen, kickoff


def submit(c, match, user, pick, clock, observe=observed):
    if not pick.confirmed:
        raise HTTPException(400,"Confirm your immutable prediction before submitting")
    c.execute("BEGIN IMMEDIATE")
    now = clock()
    row, seen, kickoff = observe(match,now)
    if row["fixture"]["status"]["short"]!="NS" or clock()>=kickoff-timedelta(minutes=5):
        raise HTTPException(409,"Predictions are closed")
    cursor=c.execute("INSERT OR IGNORE INTO fan_picks VALUES (?,?,?,?,?,?)",
                     (str(match["id"]),user["id"],user["created"],pick.home,pick.away,now.isoformat()))
    if cursor.rowcount!=1:
        raise HTTPException(409,"An immutable prediction already exists")


def settle(c, match, actor, now, observe=observed):
    c.execute("BEGIN IMMEDIATE")
    row, seen, kickoff = observe(match,now)
    score=(row.get("score") or {}).get("fulltime") or {}
    home,away=score.get("home"),score.get("away")
    if (row["fixture"]["status"]["short"] not in match_state.FINAL or kickoff>=seen
            or any(type(x) is not int or not 0<=x<=30 for x in (home,away))):
        raise HTTPException(409,"Official regulation result is unavailable")
    fixture=str(match["id"])
    last=c.execute("SELECT * FROM fan_results WHERE fixture=? ORDER BY revision DESC LIMIT 1",(fixture,)).fetchone()
    if last and (last["home"],last["away"])==(home,away):
        return {"revision":last["revision"],"duplicate":True}
    if last and seen.isoformat()<=last["observed"]:
        raise HTTPException(409,"A correction requires newer official evidence")
    revision=last["revision"]+1 if last else 1
    c.execute("INSERT INTO fan_results VALUES (?,?,?,?,?,?,?,?)",
              (fixture,revision,seen.isoformat(),kickoff.isoformat(),home,away,actor,SCORING_RULE))
    c.execute("""INSERT INTO fan_points
          SELECT p.fixture,?,p.user_id,p.account_created,fan_score(p.home,p.away,?,?),
                 fan_score(p.home,p.away,?,?)-COALESCE(old.points,0)
          FROM fan_picks p LEFT JOIN fan_points old ON old.fixture=p.fixture AND old.revision=?
          AND old.user_id=p.user_id AND old.account_created=p.account_created WHERE p.fixture=?""",
              (revision,home,away,home,away,revision-1,fixture))
    c.execute("""INSERT OR IGNORE INTO fan_notifications
                 SELECT user_id,account_created,?,fixture,delta,? FROM fan_points
                 WHERE fixture=? AND revision=?""",
              (fixture+":"+str(revision),now.isoformat(),fixture,revision))
    return {"revision":revision,"duplicate":False}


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


def rankings(c, cutoff, user):
    args=(cutoff.isoformat() if cutoff else "",)
    query="""WITH totals AS (
        SELECT p.user_id,p.account_created,SUM(p.delta) score
        FROM fan_points p JOIN fan_results r ON r.fixture=p.fixture AND r.revision=p.revision
        JOIN users u ON u.id=p.user_id AND u.created=p.account_created
        WHERE r.kickoff>=? GROUP BY p.user_id,p.account_created
    ), ranked AS (SELECT *, RANK() OVER (ORDER BY score DESC) place FROM totals)
    SELECT * FROM ranked WHERE place<=100 OR (user_id=? AND account_created=?)
    ORDER BY place,user_id LIMIT 101"""
    return [{"position":row["place"],"points":row["score"],
             "is_me":row["user_id"]==user["id"] and row["account_created"]==user["created"]}
            for row in c.execute(query,args+(user["id"],user["created"]))]


AD_REVIEW_LANGUAGES=frozenset(("en","ar","tr","fr","es","pt","id","hi"))


def advertising_review(language, placement, *, published, substantial, moderation_clear, consent_ready):
    """Ad placement readiness only. Production monetization cannot be activated here."""
    reasons=[]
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


def install(app, db, user_from, admin_from, premium, snapshot, clock):
    api=APIRouter(prefix="/api/private-v3")

    def gate():
        if os.environ.get("YALLA90_V3_PRIVATE_TEST")!="1":
            raise HTTPException(404)

    def fixture(ident):
        if not re.fullmatch(r"[0-9]{1,20}",ident):
            raise HTTPException(404)
        match=seo.fixtures(snapshot()[0]).get(ident)
        if not match:
            raise HTTPException(404)
        return match

    @api.post("/fan/{ident}")
    def predict(ident:str, pick:Pick, authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        match=fixture(ident)
        with closing(db()) as c, c:
            submit(c,match,user,pick,clock)
        return JSONResponse({"submitted":True},headers=NO_STORE)

    @api.get("/fan/{ident}/community")
    def community(ident:str, authorization:str=Header(None)):
        gate()
        user_from(authorization)
        fixture(ident)
        with closing(db()) as c:
            row=c.execute("""SELECT COUNT(*) total,SUM(home>away) home,SUM(home=away) draw,SUM(home<away) away
                             FROM fan_picks WHERE fixture=?""",(ident,)).fetchone()
        total=row["total"]
        return JSONResponse({"kind":"fan_predictions","total":total,
                             "percent":{k:round(row[k]*100/total,2) if total else None for k in ("home","draw","away")}},
                            headers=NO_STORE)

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
            results=c.execute("""SELECT p.points FROM fan_points p JOIN fan_results r
                ON r.fixture=p.fixture AND r.revision=p.revision
                WHERE p.user_id=? AND p.account_created=? AND p.revision=(
                SELECT MAX(revision) FROM fan_results WHERE fixture=p.fixture)
                ORDER BY r.kickoff,r.fixture""",params).fetchall()
            notices=c.execute("""SELECT fixture,points,created FROM fan_notifications
                       WHERE user_id=? AND account_created=? ORDER BY created DESC,dedup DESC LIMIT 50""",params).fetchall()
        xp=sum(row[0] for row in results)
        exact=sum(row[0]==5 for row in results)
        correct=sum(row[0]>0 for row in results)
        level=sum(xp>=start for start in (0,100,500,1000,2500,5000,10000))
        streak=max((len(run) for run in "".join("1" if row[0]==5 else "0" for row in results).split("0")),default=0)
        badges=[name for earned,name in ((total>0,"First Prediction"),(exact>=10,"Exact Master"),
                (correct>=100,"Century Club"),(streak>=3,"Hat-Trick"),(correct>=500,"Football Expert"),
                (xp>=10000,"Legend")) if earned]
        return JSONResponse({"total":total,"settled":len(results),"exact":exact,"correct":correct,"xp":xp,
                             "accuracy":round(correct*100/len(results),2) if results else None,
                             "level":level,"badges":badges,"notifications":[dict(x) for x in notices]},headers=NO_STORE)

    @api.get("/fan-rank/{period}")
    def leaderboard(period:str, authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        if os.environ.get("YALLA90_V3_TEST_RANKING_POLICY")!="kickoff-shared-rank-v1":
            raise HTTPException(409,"Test leaderboard policy is disabled")
        zone=os.environ.get("YALLA90_V3_TEST_COMPETITION_ZONE")
        if not zone:
            raise HTTPException(409,"Set an explicit test competition timezone")
        cutoff=period_start(clock(),period,zone) if period!="all" else None
        with closing(db()) as c:
            rows=rankings(c,cutoff,user)
        return JSONResponse({"rankings":rows,"period":period,"policy":"test only"},headers=NO_STORE)

    def discussion_room(c, ident, language):
        if os.environ.get("YALLA90_V3_TEST_DISCUSSION")!="1" or language not in seo.LANGUAGES:
            raise HTTPException(404)
        status=discussion.room_status(fixture(ident),clock())
        if status=="expired":
            discussion.remove_room_messages(c,ident)
            c.commit()
        if status!="open":
            raise HTTPException(409,"Verified match discussion is unavailable")

    @api.get("/discussion/{ident}/{language}")
    def room(ident:str,language:str,after:int=0,authorization:str=Header(None)):
        gate()
        user_from(authorization)
        with closing(db()) as c, c:
            discussion_room(c,ident,language)
            rows=c.execute("""SELECT m.id,m.sent,m.body,m.reply,
                                (SELECT COUNT(*) FROM fan_message_likes l WHERE l.message=m.id) likes
                                FROM fan_messages m WHERE fixture=? AND language=? AND id>? AND hidden=0
                                ORDER BY id LIMIT 50""",(ident,language,max(after,0))).fetchall()
        return JSONResponse([dict(row) for row in rows],headers=NO_STORE)

    @api.post("/discussion/{ident}/{language}")
    def send_message(ident:str,language:str,message:discussion.Message,authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        with closing(db()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            discussion_room(c,ident,language)
            ident_message=discussion.post_message(c,ident,language,user,clock(),message)
        return JSONResponse({"id":ident_message},headers=NO_STORE)

    @api.put("/discussion/{ident}/{language}/{message}/like")
    @api.delete("/discussion/{ident}/{language}/{message}/like")
    def like_message(request:Request,ident:str,language:str,message:int,authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        with closing(db()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            discussion_room(c,ident,language)
            discussion.room_message(c,ident,language,message)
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
            row=discussion.room_message(c,ident,language,message)
            if row["user_id"]==user["id"] and row["account_created"]==user["created"]:
                raise HTTPException(400,"Cannot report your own message")
            changed=c.execute("INSERT OR IGNORE INTO fan_message_reports VALUES(?,?,?,?)",
                              (message,user["id"],user["created"],report.category)).rowcount
        return JSONResponse({"recorded":bool(changed),"penalty_applied":False},headers=NO_STORE)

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

    @api.get("/analysis/{language}/{slug}")
    def read_analysis(language:str,slug:str,authorization:str=Header(None)):
        gate()
        user=user_from(authorization)
        with closing(db()) as c:
            row=c.execute("SELECT * FROM football_analysis WHERE language=? AND slug=?",(language,slug)).fetchone()
        if not row or not user["is_admin"] and not (row["access"]=="premium" and premium(user)):
            raise HTTPException(404)
        record={k:row[k] for k in ("title","body","fixture","phase","access")}
        record["state"]="private draft"
        return JSONResponse(record,headers=NO_STORE)

    app.include_router(api)
