"""Private match-language discussion foundation. Policy and end-time evidence fail closed."""
from datetime import timedelta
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
CREATE TABLE IF NOT EXISTS fan_messages (
 id INTEGER PRIMARY KEY AUTOINCREMENT, fixture TEXT NOT NULL, language TEXT NOT NULL,
 user_id INT NOT NULL, account_created TEXT NOT NULL, sent TEXT NOT NULL,
 body TEXT NOT NULL, normalized TEXT NOT NULL, reply INTEGER, hidden INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS fan_room ON fan_messages(fixture,language,id);
CREATE INDEX IF NOT EXISTS fan_room_account ON fan_messages(user_id,account_created,sent);
CREATE TABLE IF NOT EXISTS fan_message_likes (
 message INTEGER NOT NULL, user_id INT NOT NULL, account_created TEXT NOT NULL,
 PRIMARY KEY(message,user_id,account_created)
);
CREATE TABLE IF NOT EXISTS fan_message_reports (
 message INTEGER NOT NULL,user_id INT NOT NULL,account_created TEXT NOT NULL, category TEXT NOT NULL,
 PRIMARY KEY(message,user_id,account_created)
);
"""

REPORT_CATEGORIES = frozenset(("abuse","hate","harassment","spam","inappropriate","gambling","threat","other"))


class Message(BaseModel):
    body: str = Field(min_length=1,max_length=300)
    reply: int | None = Field(default=None,ge=1)


class Report(BaseModel):
    category: str = Field(max_length=24)


def normalize(text):
    text=unicodedata.normalize("NFKC",text).casefold()
    text="".join(c for c in text if unicodedata.category(c)!="Cf")
    return " ".join(text.split())


def check_message(body):
    clean=normalize(body)
    if not clean or re.search(r"https?\s*:|www\s*\.|[\w-]+\.(?:com|net|org|app|io)\b|[\w.+-]+@[\w.-]+",clean):
        raise HTTPException(400,"Text only; links and contact details are not accepted")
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
    except (OSError,KeyError,TypeError,ValueError):
        raise HTTPException(409,"Reviewed multilingual moderation policy is required") from None
    for lang in seo.LANGUAGES:
        for term in dictionaries[lang]:
            if re.search(r"(?<!\w)"+re.escape(normalize(term))+r"(?!\w)",clean):
                raise HTTPException(400,"Message does not meet the discussion policy")
    return clean


def room_status(match, now):
    row,seen=match_state.observed_fixture(match)
    if not row or not seen or seen>now or now-seen>timedelta(minutes=8):
        return "unknown"
    fixture=row["fixture"]
    kickoff=archive_policy.instant(fixture.get("date"))
    status=fixture["status"]["short"]
    if status in {"PST","CANC","ABD","SUSP","AWD","WO"}:
        return "closed"
    if not kickoff:
        return "unknown"
    if status=="NS":
        return "open" if kickoff-timedelta(hours=1)<=now<kickoff else "closed"
    if status in match_state.LIVE:
        return "open" if kickoff<=now else "unknown"
    if status in match_state.FINAL:
        end=archive_policy.instant(fixture.get("ended_at"))
        if not end or not kickoff<end<=seen:
            return "unknown"
        return "open" if now<end+timedelta(hours=1) else "expired"
    return "unknown"


def remove_room_messages(c, fixture):
    for table in ("fan_message_likes","fan_message_reports"):
        c.execute(f"DELETE FROM {table} WHERE message IN (SELECT id FROM fan_messages WHERE fixture=?)",(fixture,))
    c.execute("DELETE FROM fan_messages WHERE fixture=?",(fixture,))


def room_message(c, fixture, language, ident):
    record=c.execute("SELECT * FROM fan_messages WHERE fixture=? AND language=? AND id=? AND hidden=0",
                     (fixture,language,ident)).fetchone()
    if not record:
        raise HTTPException(404)
    return record


def post_message(c, fixture, language, user, sent, message):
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
