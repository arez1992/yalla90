"""Private match-language discussion foundation. Policy and end-time evidence fail closed."""
from datetime import timedelta
from hashlib import sha256
import json
from pathlib import Path
import os
import re
import unicodedata

from fastapi import HTTPException
from pydantic import BaseModel, Field

import archive_policy
import match_state
import seo

SCHEMA = """
CREATE TABLE IF NOT EXISTS fan_dictionary_revisions (
 id INTEGER PRIMARY KEY, base_digest TEXT NOT NULL, parent INTEGER NOT NULL,
 author INTEGER NOT NULL, policy TEXT NOT NULL, created TEXT NOT NULL,
 reviewer INTEGER, reviewed_at TEXT, decision TEXT CHECK(decision IN ('approved','rejected')), evidence_ref TEXT
);
CREATE TABLE IF NOT EXISTS fan_message_removals (
 message INTEGER PRIMARY KEY, actor INTEGER NOT NULL, reason_ref TEXT NOT NULL, recorded TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fan_chat_metrics (
 key TEXT PRIMARY KEY, count INTEGER NOT NULL DEFAULT 0, updated TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fan_messages (
 id INTEGER PRIMARY KEY AUTOINCREMENT, fixture TEXT NOT NULL, language TEXT NOT NULL,
 user_id INT NOT NULL, account_created TEXT NOT NULL, sent TEXT NOT NULL,
 body TEXT NOT NULL, normalized TEXT NOT NULL, reply INTEGER, hidden INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS fan_room ON fan_messages(fixture,language,id);
CREATE INDEX IF NOT EXISTS fan_room_account ON fan_messages(user_id,account_created,sent);
CREATE TABLE IF NOT EXISTS fan_account_mutes (
 user_id INT NOT NULL, account_created TEXT NOT NULL, muted_id INT NOT NULL, muted_created TEXT NOT NULL,
 PRIMARY KEY(user_id,account_created,muted_id,muted_created)
);
CREATE TABLE IF NOT EXISTS fan_chat_restrictions (
 id INTEGER PRIMARY KEY, user_id INT NOT NULL, account_created TEXT NOT NULL, actor INT NOT NULL,
 message_id INTEGER NOT NULL UNIQUE, evidence TEXT NOT NULL, created TEXT NOT NULL,
 enforcement_until TEXT NOT NULL, evidence_until TEXT NOT NULL, reversed TEXT
);
CREATE TABLE IF NOT EXISTS fan_chat_appeals (
 restriction INTEGER PRIMARY KEY, body TEXT NOT NULL, filed TEXT NOT NULL,
 reviewed TEXT, reviewer INT, outcome TEXT
);
CREATE TABLE IF NOT EXISTS fan_malicious_reports (
 message INTEGER NOT NULL, reporter INTEGER NOT NULL, account_created TEXT NOT NULL,
 first_reviewer INTEGER NOT NULL, confirmed_by INTEGER, restriction INTEGER,
 evidence TEXT NOT NULL, recorded TEXT NOT NULL,
 PRIMARY KEY(message,reporter,account_created)
);
CREATE TABLE IF NOT EXISTS fan_chat_hold_events (
 id INTEGER PRIMARY KEY, restriction INTEGER NOT NULL, actor INTEGER NOT NULL,
 active INTEGER NOT NULL, reason_ref TEXT NOT NULL, recorded TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fan_report_events (
 id INTEGER PRIMARY KEY, user_id INT NOT NULL, account_created TEXT NOT NULL, created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fan_message_likes (
 message INTEGER NOT NULL, user_id INT NOT NULL, account_created TEXT NOT NULL,
 PRIMARY KEY(message,user_id,account_created)
);
CREATE TABLE IF NOT EXISTS fan_message_reports (
 message INTEGER NOT NULL,user_id INT NOT NULL,account_created TEXT NOT NULL, category TEXT NOT NULL,
 PRIMARY KEY(message,user_id,account_created)
);
"""

def metric(c,key,now,count=1):
    c.execute("""INSERT INTO fan_chat_metrics VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET
                 count=count+excluded.count,updated=excluded.updated""",(key,count,now))


def encode_policy(policy):
    return json.dumps(policy,sort_keys=True,separators=(",",":"),ensure_ascii=False)


def active_revision(c,digest):
    return c.execute("""SELECT * FROM fan_dictionary_revisions WHERE base_digest=? AND decision='approved'
                      ORDER BY id DESC LIMIT 1""",(digest,)).fetchone()


def policy_state(c):
    base=reviewed_policy()
    digest=sha256(encode_policy(base).encode()).hexdigest()
    revision=active_revision(c,digest)
    return base,digest,revision


def effective_policy(c):
    base,_,revision=policy_state(c)
    if not revision:
        return base
    return {**base,**json.loads(revision["policy"]),"version":f'{base["version"]} / {revision["id"]}'}


def validate_edits(edits):
    if set(edits)!= {"languages","exceptions","transliterations"}:
        raise HTTPException(400,"Only dictionary content can be edited")
    dictionaries=edits["languages"]
    if not isinstance(dictionaries,dict) or set(dictionaries)!=set(seo.LANGUAGES):
        raise HTTPException(400,"Supply all ten language dictionaries")
    for key,terms in (*dictionaries.items(),("exceptions",edits["exceptions"]),("transliterations",edits["transliterations"])):
        if (not isinstance(terms,list) or len(terms)>400 or key in dictionaries and not terms
                or any(not isinstance(term,str) or not normalize(term) or len(term)>100 for term in terms)):
            raise HTTPException(400,"Invalid dictionary entries")
    encoded=encode_policy(edits)
    if len(encoded.encode())>262144:
        raise HTTPException(400,"Dictionary edit is too large")
    return encoded


# Keep only bodies still required by an active restriction retention window, appeal or evidence hold.
RETAINED_BODY = """EXISTS(SELECT 1 FROM fan_chat_restrictions r WHERE r.message_id=fan_messages.id AND (
    r.evidence_until>? OR EXISTS(SELECT 1 FROM fan_chat_appeals a WHERE a.restriction=r.id AND a.reviewed IS NULL)
    OR 1=(SELECT active FROM fan_chat_hold_events h WHERE h.restriction=r.id ORDER BY id DESC LIMIT 1)))"""


def redact_removed(c, now, message=None):
    redacted=c.execute(f"""UPDATE fan_messages SET body='',normalized='',reply=NULL
        WHERE EXISTS(SELECT 1 FROM fan_message_removals v WHERE v.message=fan_messages.id)
        AND (? IS NULL OR id=?) AND body<>'' AND NOT {RETAINED_BODY}""",(message,message,now)).rowcount
    if redacted:
        metric(c,"removed_bodies_redacted",now,redacted)


PERMANENT = "9999-12-31T23:59:59+00:00"


def purge_evidence(c, now):
    expired="""SELECT r.id FROM fan_chat_restrictions r WHERE r.evidence_until<=?
        AND NOT EXISTS(SELECT 1 FROM fan_chat_appeals a WHERE a.restriction=r.id AND a.reviewed IS NULL)
        AND NOT EXISTS(SELECT 1 FROM fan_chat_hold_events h WHERE h.restriction=r.id
            AND h.id=(SELECT MAX(id) FROM fan_chat_hold_events WHERE restriction=r.id) AND h.active=1)"""
    redacted=0
    redacted+=c.execute(f"UPDATE fan_chat_appeals SET body='' WHERE body<>'' AND restriction IN ({expired})",(now,)).rowcount
    redacted+=c.execute(f"UPDATE fan_malicious_reports SET evidence='' WHERE evidence<>'' AND restriction IN ({expired})",(now,)).rowcount
    redacted+=c.execute(f"UPDATE fan_chat_restrictions SET evidence='' WHERE evidence<>'' AND id IN ({expired})",(now,)).rowcount
    redacted+=c.execute("""UPDATE fan_malicious_reports SET evidence='' WHERE restriction IS NULL
                 AND recorded<=? AND evidence<>''""",
              ((archive_policy.instant(now)-timedelta(days=30)).isoformat(),)).rowcount
    expired_messages=c.execute(f"""DELETE FROM fan_messages WHERE EXISTS(
                    SELECT 1 FROM fan_message_removals v WHERE v.message=fan_messages.id AND v.actor=0)
                    AND NOT {RETAINED_BODY}""",(now,)).rowcount
    if expired_messages:
        metric(c,"expired_messages_deleted",now,expired_messages)
    redact_removed(c,now)
    if redacted:
        metric(c,"case_evidence_redacted",now,redacted)



REPORT_CATEGORIES = frozenset(("abuse","hate","harassment","spam","inappropriate","gambling","threat","other"))


class Message(BaseModel):
    body: str = Field(min_length=1,max_length=300)
    reply: int | None = Field(default=None,ge=1)


class Report(BaseModel):
    category: str = Field(max_length=24)


def normalize(text):
    text=unicodedata.normalize("NFKC",text).casefold()
    text="".join(c for c in text if unicodedata.category(c) not in ("Cf","Cc") or c.isspace())
    return " ".join(text.split())


def detection_key(text):
    value=unicodedata.normalize("NFKD",normalize(text))
    value="".join(c for c in value if unicodedata.category(c)!="Mn")
    return value.translate(str.maketrans({"0":"o","1":"i","3":"e","4":"a","5":"s","7":"t",
                                         "а":"a","е":"e","о":"o","с":"c","р":"p","і":"i","ك":"ک","ي":"ی"}))


def reviewed_policy():
    try:
        path=Path(os.environ["YALLA90_V3_TEST_CHAT_POLICY"])
        with path.open("rb") as source:
            raw=source.read(262145)
        if len(raw)>262144:
            raise ValueError
        policy=json.loads(raw)
        if policy["reviewed"] is not True or not policy["version"]:
            raise ValueError
        dictionaries=policy["languages"]
        if not all(isinstance(dictionaries[lang],list) and dictionaries[lang] and
                   all(isinstance(term,str) and normalize(term) and len(term)<=100 for term in dictionaries[lang])
                   for lang in seo.LANGUAGES):
            raise ValueError
        for field in ("exceptions","transliterations"):
            values=policy.get(field,[])
            if not isinstance(values,list) or any(not isinstance(word,str) or not normalize(word)
                                                 or len(word)>100 for word in values):
                raise ValueError
        return policy
    except (OSError,KeyError,TypeError,ValueError):
        raise HTTPException(409,"Reviewed multilingual moderation policy is required") from None


def moderation_decision(body, policy):
    clean=normalize(body)
    if not clean or re.search(r"https?\s*:|www\s*\.|[\w-]+\.(?:com|net|org|app|io)\b|[\w.+-]+@[\w.-]+",clean):
        raise HTTPException(400,"Text only; links and contact details are not accepted")
    def whole(value):
        return r"(?<!\w)"+re.escape(value)+r"(?!\w)"
    allowed=clean
    for exception in policy.get("exceptions",[]):
        allowed=re.sub(whole(normalize(exception))," ",allowed)
    words=[term for lang in seo.LANGUAGES for term in policy["languages"][lang]]
    for term in words:
        if re.search(whole(normalize(term)),allowed):
            raise HTTPException(400,"Message does not meet the discussion policy")
    keyed=detection_key(allowed)
    def compact(value):
        return re.sub(r"(.)\1{2,}",r"\1",re.sub(r"[^\w]","",value))
    for term in (*words,*policy.get("transliterations",[])):
        target=detection_key(term)
        if re.search(whole(target),keyed):
            return clean,"hold"
        target=compact(target)
        if len(target)>=4 and target in compact(keyed):
            return clean,"hold"
    return clean,"safe"


def check_message(body):
    return moderation_decision(body,reviewed_policy())[0]


def room_status(match, now):
    """open | upcoming | closed | expired | unknown, from the best real fixture observation."""
    row,seen=match_state.participation_fixture(match,now)
    if not match_state.usable(row,seen,now,timedelta(minutes=8)):
        return "unknown"
    fixture=row["fixture"]
    kickoff=archive_policy.instant(fixture.get("date"))
    status=fixture["status"]["short"]
    if status in {"PST","CANC","ABD","SUSP","AWD","WO"}:
        return "closed"
    if not kickoff:
        return "unknown"
    if status in ("NS","TBD"):
        if now<kickoff-timedelta(hours=1):
            return "upcoming"
        return "open" if now<kickoff else "unknown"
    if status in match_state.LIVE:
        return "open" if kickoff<=now else "unknown"
    if status in match_state.FINAL:
        end=archive_policy.instant(fixture.get("ended_at"))
        if not end:
            # The provider does not publish an end time: regulation plus half-time, or extra time.
            end=kickoff+timedelta(minutes=150 if status in ("AET","PEN") else 110)
        if not kickoff<end:
            return "unknown"
        return "open" if now<end+timedelta(hours=1) else "expired"
    return "unknown"


def remove_room_messages(c, fixture, now):
    # Remove room interactions even when case evidence must survive the room.
    changed=0
    for table,key in (("fan_message_likes","expired_likes"),("fan_message_reports","expired_reports")):
        count=c.execute(f"DELETE FROM {table} WHERE message IN (SELECT id FROM fan_messages WHERE fixture=?)",(fixture,)).rowcount
        if count:
            metric(c,key,now,count)
            changed+=count
    deleted=c.execute(f"DELETE FROM fan_messages WHERE fixture=? AND NOT {RETAINED_BODY}",(fixture,now)).rowcount
    retained=c.execute("""INSERT OR IGNORE INTO fan_message_removals(message,actor,reason_ref,recorded)
                          SELECT id,0,'room/expiry',? FROM fan_messages WHERE fixture=?""",(now,fixture)).rowcount
    c.execute("UPDATE fan_messages SET hidden=1,reply=NULL WHERE fixture=? AND (hidden=0 OR reply IS NOT NULL)",(fixture,))
    presence=c.execute("DELETE FROM fan_room_presence WHERE fixture=?",(fixture,)).rowcount
    if deleted:
        metric(c,"expired_messages_deleted",now,deleted)
    if presence:
        metric(c,"expired_presence_deleted",now,presence)
    if changed or deleted or retained or presence:
        metric(c,"room_cleanup_batches",now)


def room_message(c, fixture, language, ident):
    record=c.execute("SELECT * FROM fan_messages WHERE fixture=? AND language=? AND id=? AND hidden=0",
                     (fixture,language,ident)).fetchone()
    if not record:
        raise HTTPException(404)
    return record


def post_message(c, fixture, language, user, sent, message, clean=None):
    if clean is None:
        clean=check_message(message.body)
    if message.reply:
        room_message(c,fixture,language,message.reply)
    recent=c.execute("SELECT sent,normalized FROM fan_messages WHERE user_id=? AND account_created=? "
                     "AND sent>=? ORDER BY sent DESC LIMIT 30",
                     (user["id"],user["created"],(sent-timedelta(minutes=5)).isoformat())).fetchall()
    if recent and sent-archive_policy.instant(recent[0]["sent"])<timedelta(seconds=5):
        raise HTTPException(429,"Wait before sending another message")
    if any(item["normalized"]==clean for item in recent):
        raise HTTPException(409,"Duplicate message")
    return c.execute("INSERT INTO fan_messages(fixture,language,user_id,account_created,sent,body,normalized,reply) "
                     "VALUES (?,?,?,?,?,?,?,?)",(fixture,language,user["id"],user["created"],
                     sent.isoformat(),message.body.strip(),clean,message.reply)).lastrowid
