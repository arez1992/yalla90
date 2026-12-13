"""Private corporate task, policy and cost store. Monetary values are USD microdollars."""
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_CEILING
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .social_schema import SCHEMA as SOCIAL_SCHEMA

PROVIDERS = ("openai", "gemini")
ROLE = {
    "CEO": ("Executive Office", "strategy priorities weekly and monthly reviews coordination", "openai", "standard"),
    "COO": ("Operations", "scheduling workload assignments incidents deadlines", "gemini", "economy"),
    "CFO": ("Finance", "revenue reconciliation expenses budget and profitability", "openai", "standard"),
    "CTO": ("Technology", "availability storage incidents maintenance and security", "openai", "standard"),
    "CMO": ("Marketing", "campaign planning acquisition conversion SEO and brand", "gemini", "standard"),
    "CDO": ("Data", "data freshness coverage league performance calibration and quota", "openai", "standard"),
    "CCO": ("Compliance", "platform policies ad network terms media rights privacy and sponsorship disclosure", "gemini", "economy"),
    "CPO": ("Product", "roadmap usability conversion and prioritization", "openai", "standard"),
    "CRO": ("Risk", "risk register privacy regulatory review and policy consistency", "openai", "standard"),
    "EDITOR": ("Editorial", "verified match previews reporting editorial calendar and quality", "gemini", "economy"),
    "QA": ("Quality Assurance", "numerical consistency schema validation and review", "openai", "standard"),
    "BD": ("Business Development", "partnership research sponsorship and commercial pipeline", "gemini", "standard"),
}
MEMORY_KINDS = ("objective", "responsibility", "policy", "strategy", "decision", "directive", "kpi", "expense",
                "proposal", "risk", "incident", "report")
STATES = ("pending", "queued", "running", "waiting for data", "waiting for approval", "completed",
          "failed", "deferred by budget", "cancelled")
DEFAULT_LIMIT = 15_000_000
MAX_BYTES = 48 * 1024 * 1024
MIN_FREE = 256 * 1024 * 1024
PROPOSALS = ("spending", "pricing", "refund", "outreach", "publishing", "legal",
             "deployment", "credentials", "commercial", "maintenance")
from .charter import DAILY as _DAILY
SCHEDULE = {at: (role, title) for at, role, title in _DAILY}
SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS providers (
 name TEXT PRIMARY KEY, ciphertext TEXT, enabled INTEGER NOT NULL DEFAULT 0,
 status TEXT NOT NULL DEFAULT 'not connected', verified_at TEXT, error TEXT,
 monthly INTEGER NOT NULL, daily INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS models (
 id TEXT PRIMARY KEY, provider TEXT NOT NULL REFERENCES providers(name), config TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS model_connection (
 id TEXT PRIMARY KEY REFERENCES models(id), credential_hash TEXT NOT NULL, verified TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS expenses (
 id TEXT PRIMARY KEY, title TEXT NOT NULL, date TEXT NOT NULL, cents INTEGER NOT NULL,
 kind TEXT NOT NULL, reference TEXT NOT NULL, actor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS roles (
 id TEXT PRIMARY KEY, enabled INTEGER NOT NULL DEFAULT 1, model TEXT REFERENCES models(id),
 fallback TEXT REFERENCES models(id), monthly INTEGER NOT NULL, daily INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS tasks (
 id TEXT PRIMARY KEY, dedupe TEXT UNIQUE NOT NULL, role TEXT REFERENCES roles(id),
 title TEXT NOT NULL, objective TEXT NOT NULL, priority TEXT NOT NULL, created TEXT NOT NULL,
 deadline TEXT, sources TEXT NOT NULL, dependencies TEXT NOT NULL, depth INTEGER NOT NULL,
 state TEXT NOT NULL, mode TEXT NOT NULL, result TEXT, validation TEXT, model TEXT,
 estimate INTEGER, actual INTEGER, approval_required INTEGER NOT NULL, updated TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS tasks_state ON tasks(state, created);
CREATE TABLE IF NOT EXISTS approvals (
 id TEXT PRIMARY KEY, task TEXT REFERENCES tasks(id), action TEXT NOT NULL, params TEXT NOT NULL,
 fingerprint TEXT NOT NULL, status TEXT NOT NULL, created TEXT NOT NULL, expires TEXT NOT NULL,
 decided TEXT, actor TEXT);
CREATE INDEX IF NOT EXISTS approval_task ON approvals(task, status);
CREATE TABLE IF NOT EXISTS memory (
 id TEXT NOT NULL, version INTEGER NOT NULL, kind TEXT NOT NULL, role TEXT, title TEXT NOT NULL,
 body TEXT NOT NULL, created TEXT NOT NULL, actor TEXT NOT NULL, PRIMARY KEY(id,version));
CREATE TABLE IF NOT EXISTS usage (
 id TEXT PRIMARY KEY, task TEXT NOT NULL REFERENCES tasks(id), provider TEXT NOT NULL,
 model TEXT NOT NULL, role TEXT NOT NULL, created TEXT NOT NULL, month TEXT NOT NULL, day TEXT NOT NULL,
 reserved INTEGER NOT NULL, actual INTEGER, status TEXT NOT NULL, tokens TEXT, reason TEXT);
CREATE INDEX IF NOT EXISTS usage_date ON usage(month,day,provider,role);
CREATE TABLE IF NOT EXISTS audit (
 id INTEGER PRIMARY KEY, created TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, subject TEXT);
CREATE TABLE IF NOT EXISTS schedule_occurrences (slot TEXT PRIMARY KEY, task TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, value TEXT NOT NULL, expires TEXT NOT NULL);
PRAGMA user_version=1;
"""


class Issue(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def clock():
    return datetime.now(timezone.utc)


def stamp(now=None):
    return (now or clock()).isoformat(timespec="seconds")


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def decode(value):
    return json.loads(value) if value is not None else None


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def short(value, size, *, empty=False):
    if not isinstance(value, str) or len(value) > size or (not empty and not value.strip()):
        raise Issue("Invalid text field")
    if re.search(r"(?i)(?:sk-[a-z0-9_-]{12,}|AIza[a-z0-9_-]{20,}|bearer\s+[a-z0-9._-]{12,})", value):
        raise Issue("Credentials are only accepted in the credential field")
    return value.strip()


def integer(value, lo=0, hi=100_000_000_000):
    if type(value) is not int or not lo <= value <= hi:
        raise Issue("Invalid numeric limit")
    return value


def flag(value):
    if type(value) is not bool:
        raise Issue("Expected boolean")
    return value


def instant(value):
    try:
        result = datetime.fromisoformat(value)
        if result.utcoffset() is None:
            raise ValueError
        return stamp(result.astimezone(timezone.utc))
    except (TypeError, ValueError, OverflowError):
        raise Issue("Expected a timezone-aware timestamp") from None


class Store:
    def __init__(self, filename):
        self.filename = Path(filename)

    @contextmanager
    def open(self):
        path = self.filename
        if not path.parent.is_dir() or shutil.disk_usage(path.parent).free < MIN_FREE:
            raise Issue("Corporate storage is unavailable or below the free-space floor", 503)
        if not path.exists():
            try:
                os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600))
            except FileExistsError:
                pass
        if path.is_symlink() or path.stat().st_mode & 0o077:
            raise Issue("Corporate storage must be private", 503)
        with closing(sqlite3.connect(path, timeout=4)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            pages = MAX_BYTES // db.execute("PRAGMA page_size").fetchone()[0]
            db.execute(f"PRAGMA max_page_count={pages}")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                if db.execute("SELECT 1 FROM sqlite_master WHERE type='table'").fetchone():
                    raise Issue("Corporate storage is not a dedicated database", 503)
                db.executescript("BEGIN IMMEDIATE;\n" + SCHEMA + SOCIAL_SCHEMA + "\nCOMMIT;")
            elif version == 1:
                db.executescript("BEGIN IMMEDIATE;\n" + SOCIAL_SCHEMA + "\nCOMMIT;")
            elif version != 2:
                raise Issue("Corporate schema requires a compatible release", 503)
            with db:
                db.executemany("INSERT OR IGNORE INTO providers(name,monthly,daily) VALUES(?,?,?)",
                               (("openai",9_000_000,600_000),("gemini",6_000_000,400_000)))
                db.executemany("INSERT OR IGNORE INTO roles(id,monthly,daily) VALUES(?,?,?)",
                               ((role,DEFAULT_LIMIT,1_000_000) for role in ROLE))
                db.executemany("INSERT OR IGNORE INTO settings VALUES(?,?)", (
                    ("enabled","false"),("stop","false"),("schedule","false"),("zone",encode("Asia/Baghdad")),
                    ("monthly",str(DEFAULT_LIMIT)),("daily","1000000"),("request","100000"),
                    ("concurrency","1"),("requests_day","25"),("confirmed","false")))
            yield db


@contextmanager
def atomic(db):
    db.execute("BEGIN IMMEDIATE")
    with db:
        yield


def config(db):
    return {r["name"]:decode(r["value"]) for r in db.execute("SELECT * FROM settings")}


def audit(db, actor, action, subject=None, now=None):
    db.execute("INSERT INTO audit(created,actor,action,subject) VALUES(?,?,?,?)",
               (stamp(now),str(actor),action,subject))


def cleanup(db, now):
    db.execute("DELETE FROM cache WHERE expires<=?", (stamp(now),))
    # Old transient drafts are disposable. Original reports, financial records and audit histories are retained.
    db.execute("UPDATE approvals SET status='expired' WHERE status='pending' AND expires<=?",(stamp(now),))


def create_task(db, payload, actor, *, now=None, occurrence=None):
    now = now or clock()
    role = payload.get("role")
    if role not in ROLE:
        raise Issue("Unknown corporate role")
    title, objective = short(payload.get("title"),160), short(payload.get("objective"),1500)
    priority = payload.get("priority","normal")
    mode = payload.get("mode","deterministic")
    if priority not in ("low","normal","high","critical") or mode not in ("deterministic","assisted"):
        raise Issue("Unknown task priority or mode")
    depth = integer(payload.get("depth",0),0,2)
    deps = payload.get("dependencies",[])
    if not isinstance(deps,list) or len(deps)>8 or any(not isinstance(x,str) for x in deps):
        raise Issue("Invalid task dependencies")
    if any(not db.execute("SELECT 1 FROM tasks WHERE id=?", (x,)).fetchone() for x in deps):
        raise Issue("Unknown dependency")
    deadline = instant(payload["deadline"]) if payload.get("deadline") is not None else None
    sources = payload.get("sources",[])
    if not isinstance(sources,list) or len(sources)>8:
        raise Issue("Invalid source list")
    sources = [short(source,180) for source in sources]
    request_key = payload.get("request_id")
    idempotency = short(request_key,100) if request_key is not None else None
    identity = digest([occurrence, idempotency, role, title.casefold(),objective.casefold(),
                       priority,mode,deadline,sorted(set(deps)),sources,depth])
    key = uuid4().hex
    row = db.execute("INSERT OR IGNORE INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (key,identity,role,title,objective,priority,stamp(now),deadline,encode(sources),
                      encode(deps),depth,"pending",mode,None,None,None,None,None,mode=="assisted",stamp(now)))
    if not row.rowcount:
        return db.execute("SELECT id FROM tasks WHERE dedupe=?", (identity,)).fetchone()[0]
    audit(db,actor,"task-created",key,now)
    return key


def request_approval(db, task, action, params, actor, now=None):
    now = now or clock()
    db.execute("UPDATE approvals SET status='superseded' WHERE task IS ? AND action=? AND status IN ('pending','approved')",
               (task,action))
    key = uuid4().hex
    db.execute("INSERT INTO approvals VALUES(?,?,?,?,?,?,?,?,?,?)",
               (key,task,action,encode(params),digest(params),"pending",stamp(now),
                stamp(now+timedelta(hours=24)),None,None))
    audit(db,actor,"approval-requested",key,now)
    return key


def decide(db, key, verdict, actor, expected, now=None):
    now = now or clock()
    if verdict not in ("approve","reject","revise"):
        raise Issue("Invalid decision")
    row = db.execute("SELECT * FROM approvals WHERE id=?", (key,)).fetchone()
    if not row or row["status"]!="pending" or row["expires"]<=stamp(now) or row["fingerprint"]!=expected:
        raise Issue("Approval expired, changed or already decided",409)
    status = {"approve":"approved","reject":"rejected","revise":"revision requested"}[verdict]
    db.execute("UPDATE approvals SET status=?,decided=?,actor=? WHERE id=?",(status,stamp(now),str(actor),key))
    if row["task"] and verdict!="approve":
        db.execute("UPDATE tasks SET state=?,updated=? WHERE id=? AND state='waiting for approval'",
                   ("cancelled" if verdict=="reject" else "pending",stamp(now),row["task"]))
    audit(db,actor,"approval-"+verdict,key,now)


def consume(db, key, action, params, now):
    return bool(db.execute("UPDATE approvals SET status='consumed' WHERE id=? AND action=? "
                           "AND fingerprint=? AND status='approved' AND expires>?",
                           (key,action,digest(params),stamp(now))).rowcount)


def memory(db, value, actor, now=None):
    kind, role = value.get("kind"), value.get("role")
    if kind not in MEMORY_KINDS or (role is not None and role not in ROLE):
        raise Issue("Invalid memory category")
    ident = value.get("id")
    if ident is not None:
        ident = short(ident,64)
        previous = db.execute("SELECT MAX(version) FROM memory WHERE id=?", (ident,)).fetchone()[0]
        if previous is None or value.get("version") != previous:
            raise Issue("Memory version changed",409)
        version = previous+1
    else:
        ident,version = uuid4().hex,1
    db.execute("INSERT INTO memory VALUES(?,?,?,?,?,?,?,?)",
               (ident,version,kind,role,short(value.get("title"),180),short(value.get("body"),4000),stamp(now),str(actor)))
    audit(db,actor,"memory-version",ident,now)
    return ident


def context(db, role):
    return [dict(r) for r in db.execute(
        "SELECT m.id,m.version,m.kind,m.title FROM memory m WHERE (role IS NULL OR role=?) AND "
        "version=(SELECT max(version) FROM memory WHERE id=m.id) AND kind IN ('objective','policy','strategy','decision','directive') "
        "ORDER BY (m.id IN (SELECT json_extract(subject,'$.id') FROM audit "
        "WHERE action='owner-visual-policy-v1')) DESC, created DESC LIMIT 8",(role,))]


def recover(db, now=None):
    now = now or clock()
    expired = stamp(now-timedelta(minutes=5))
    # A process crash can leave a billed request unknown. Preserve its reservation.
    db.execute("UPDATE usage SET status='uncertain',reason='interrupted' WHERE status='reserved' AND created<?",(expired,))
    db.execute("UPDATE tasks SET state='failed',validation='interrupted',updated=? "
               "WHERE state='running' AND updated<?",(stamp(now),expired))


def ai_on(settings):
    """Owner switched AI on: budget confirmed in the Corporate Centre and paid execution allowed on the server."""
    return bool(settings.get("confirmed")) and os.environ.get("CORPORATE_PAID_AI") == "1"


def schedule(db, now=None):
    now = now or clock()
    settings = config(db)
    if not settings["enabled"] or not settings["schedule"] or settings["stop"]:
        return []
    zoned = now.astimezone(ZoneInfo(settings["zone"]))
    events = [(at,*value) for at,value in SCHEDULE.items()]
    if zoned.weekday()==0:
        events.append(("09:00","CEO","Weekly executive review"))
    if zoned.day==1:
        events.append(("09:30","CFO","Monthly financial review"))
        events.append(("10:00","CEO","Monthly strategic and department review"))
    output=[]
    for at,role,title in events:
        slot_time = datetime.combine(zoned.date(),datetime.strptime(at,"%H:%M").time(),zoned.tzinfo)
        if not timedelta(0) <= zoned-slot_time < timedelta(minutes=20):
            continue
        slot = f"{settings['zone']}:{zoned.date()}:{at}:{role}"
        if db.execute("SELECT 1 FROM schedule_occurrences WHERE slot=?", (slot,)).fetchone():
            continue
        key = create_task(db,{"role":role,"title":title,"objective":title,"mode":"assisted" if ai_on(settings) else "deterministic"},
                          "scheduler",now=now,occurrence=slot)
        db.execute("UPDATE tasks SET state='queued' WHERE id=? AND state='pending'",(key,))
        db.execute("INSERT INTO schedule_occurrences VALUES(?,?)",(slot,key))
        output.append(key)
    return output


VISUAL_POLICY_TITLE = "YALLA90 CORPORATE VISUAL CONTENT POLICY V1.0"
VISUAL_POLICY = (
    "Use fresh, authentic, high-quality photography with strict content–image relevance. "
    "Verify the football subject, current club, kit and actual event. Use official Instagram first. "
    "Reject outdated, irrelevant, low-quality and AI-generated photographs and misleading event representations. "
    "Preserve the approved masters. Verify internal review, editing and publication rights separately. "
    "Require editorial and QA acceptance, preserve existing budget restrictions and hold unsuitable artwork."
)


def register_visual_policy(db, actor, now=None):
    decision = digest([VISUAL_POLICY_TITLE, VISUAL_POLICY])
    existing = db.execute(
        "SELECT subject FROM audit WHERE action='owner-visual-policy-v1' "
        "AND json_extract(subject,'$.decision')=?", (decision,)
    ).fetchone()
    if existing:
        return decode(existing["subject"])
    ident = memory(db, {"kind":"policy", "title":VISUAL_POLICY_TITLE, "body":VISUAL_POLICY}, actor, now)
    record = {"id":ident, "version":1, "decision":decision}
    audit(db, actor, "owner-visual-policy-v1", encode(record), now)
    return record
