"""Deterministic reports and explicitly approved, bounded model requests."""
from datetime import timedelta
from decimal import Decimal, ROUND_CEILING
from hashlib import sha256
import hmac
import json
import os
import re
from uuid import uuid4
from urllib.parse import urlsplit

from . import core, data, providers

PRICE = ("input_rate","cached_rate","output_rate","thinking_rate")
CAPABILITIES = ("json","text","reasoning")


def model_config(payload, now=None):
    now=now or core.clock()
    model_id=core.short(payload.get("model_id"),100)
    if not re.fullmatch("[A-Za-z0-9._-]+",model_id):
        raise core.Issue("Invalid provider model identifier")
    if payload.get("provider") not in core.PROVIDERS or payload.get("tier") not in ("economy","standard","executive"):
        raise core.Issue("Unknown provider or tier")
    capabilities=payload.get("capabilities",["text","json"])
    if not isinstance(capabilities,list) or not capabilities or any(x not in CAPABILITIES for x in capabilities):
        raise core.Issue("Invalid model capabilities")
    status=payload.get("availability","unverified")
    if status not in ("available","unverified","unavailable","retired"):
        raise core.Issue("Invalid availability")
    verified=payload.get("verified_at")
    if verified is not None:
        verified=core.instant(verified)
        if verified>core.stamp(now):
            raise core.Issue("Verification date is in the future")
    values={key:core.integer(payload[key],0,100_000_000) if payload.get(key) is not None else None for key in PRICE}
    limits={key:core.integer(payload.get(key,default),lo,hi) for key,default,lo,hi in (
        ("context_limit",4096,128,262144),("input_limit",3000,16,48000),
        ("output_limit",500,16,8192),("thinking_limit",0,0,8192))}
    if (limits["thinking_limit"]>limits["output_limit"] or limits["input_limit"]+limits["output_limit"]>limits["context_limit"]
            or payload.get("provider")=="gemini" and limits["output_limit"]-limits["thinking_limit"]<16):
        raise core.Issue("Model token limits are inconsistent")
    if values["cached_rate"] is not None and values["input_rate"] is not None and values["cached_rate"]>values["input_rate"]:
        raise core.Issue("Cached input price exceeds ordinary input price")
    source=core.short(payload.get("pricing_source",""),250,empty=True)
    if source:
        domain=urlsplit(source)
        permitted={"platform.openai.com","openai.com","developers.openai.com"} if payload["provider"]=="openai" else {"ai.google.dev"}
        if domain.scheme!="https" or domain.netloc not in permitted:
            raise core.Issue("Use the official provider pricing source")
    return {"provider":payload["provider"],"model_id":model_id,"tier":payload["tier"],
            "name":core.short(payload.get("name",model_id),100),"capabilities":sorted(set(capabilities)),
            "availability":status,"enabled":core.flag(payload.get("enabled",False)),
            "verified_at":verified,
            "pricing_source":source,
            **values,**limits}


GEMINI_OLD_ID="gemini:gemini-2.5-flash-lite"
GEMINI_NEW_ID="gemini:"+providers.GEMINI_FREE_MODEL
GEMINI_MIGRATION="gemini-flash-lite-migration"
OPENAI_MIGRATION="openai-model-migration"
OPENAI_OLD_ID="openai:gpt-5-mini"
# OpenAI shut gpt-5-mini down on 11 Dec 2026; its official replacement is gpt-6.1-terra and the low-cost tier gpt-6-luna.
OPENAI_NEW={
    "gpt-6-luna":{"tier":"economy","name":"GPT-6 Luna","input_rate":100,"cached_rate":10,"output_rate":500,"thinking_rate":500,
                  "context_limit":16384,"input_limit":8000,"output_limit":3000,"thinking_limit":3000,
                  "pricing_source":"https://developers.openai.com/api/docs/models/gpt-6-luna"},
    "gpt-6.1-terra":{"tier":"standard","name":"GPT-6.1 Terra","input_rate":1000,"cached_rate":50,"output_rate":5000,"thinking_rate":5000,
                     "context_limit":32768,"input_limit":16000,"output_limit":4000,"thinking_limit":4000,
                     "pricing_source":"https://developers.openai.com/api/docs/models/gpt-6.1-terra"},
}
OPENAI_PRICES_VERIFIED="2026-12-13T12:00:00+00:00"   # official model pages checked for these prices
OPENAI_ROLE_MODEL={"CEO":"openai:gpt-6.1-terra"}      # every other role that used gpt-5-mini moves to gpt-6-luna


def gemini_migration(db, now):
    if any(os.environ.get(key)=="1" for key in (
        "CORPORATE_PAID_AI","CORPORATE_GEMINI_FREE_EXECUTION","CORPORATE_SCHEDULER"
    )):
        raise core.Issue("Turn off AI runtime and scheduling before migrating",409)
    if db.execute("SELECT 1 FROM usage WHERE provider='gemini' AND status='reserved'").fetchone():
        raise core.Issue("A Gemini reservation is still active",409)
    old=db.execute("SELECT config FROM models WHERE id=? AND provider='gemini'",(GEMINI_OLD_ID,)).fetchone()
    new=db.execute("SELECT config FROM models WHERE id=? AND provider='gemini'",(GEMINI_NEW_ID,)).fetchone()
    account=db.execute("SELECT ciphertext,status FROM providers WHERE name='gemini'").fetchone()
    verified=db.execute("SELECT credential_hash,verified FROM model_connection WHERE id=?",(GEMINI_NEW_ID,)).fetchone()
    if not old or not new:
        raise core.Issue("Register the replacement Gemini model before requesting migration",409)
    if (not account or not account["ciphertext"] or account["status"]!="connected"
            or not verified or verified["credential_hash"]!=core.digest(account["ciphertext"])
            or verified["verified"]<core.stamp(now-timedelta(days=30))):
        raise core.Issue("Verify the replacement Gemini model with the current credential",409)
    assignments=[dict(row) for row in db.execute(
        "SELECT id,model,fallback FROM roles WHERE model=? OR fallback=? ORDER BY id",
        (GEMINI_OLD_ID,GEMINI_OLD_ID))]
    previous=core.decode(old["config"])
    if not assignments and previous["availability"]=="retired" and not previous["enabled"]:
        raise core.Issue("Gemini model migration is already applied",409)
    target=core.decode(new["config"])
    if not target.get("verified_at") or target["verified_at"]<core.stamp(now-timedelta(days=30)):
        raise core.Issue("Record a current official pricing verification date on the replacement",409)
    replacement=model_config({
        **target,"provider":"gemini","model_id":providers.GEMINI_FREE_MODEL,
        "availability":"available","enabled":previous["enabled"] or target["enabled"],
        "capabilities":["text","json","reasoning"],"context_limit":8192,"input_limit":3000,
        "output_limit":2000,"thinking_limit":1000,"input_rate":300,"cached_rate":30,
        "output_rate":2500,"thinking_rate":2500,
        "pricing_source":"https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite#pricing",
    },now)
    return {"previous":previous,"replacement_before":target,"replacement":replacement,
            "assignments":assignments,"verification":dict(verified),"billing_mode":"free_tier_only"}


def openai_migration(db, now):
    """The owner-approved switch away from the shut-down gpt-5-mini."""
    old=db.execute("SELECT config FROM models WHERE id=?",(OPENAI_OLD_ID,)).fetchone()
    if not old or core.decode(old["config"])["availability"]=="retired":
        raise core.Issue("No OpenAI migration needed",409)
    models={f"openai:{mid}":model_config({"provider":"openai","model_id":mid,"enabled":True,"availability":"available",
            "capabilities":["text","json","reasoning"],"verified_at":OPENAI_PRICES_VERIFIED,
            **cfg},now) for mid,cfg in OPENAI_NEW.items()}
    roles=[]
    for row in db.execute("SELECT id,model,fallback FROM roles ORDER BY id"):
        model,fallback=row["model"],row["fallback"]
        target=OPENAI_ROLE_MODEL.get(row["id"],"openai:gpt-6-luna")
        if model==OPENAI_OLD_ID:
            model=target
        if fallback==OPENAI_OLD_ID:
            fallback=target if target!=model else "openai:gpt-6-luna"
        if (model,fallback)!=(row["model"],row["fallback"]):
            roles.append({"role":row["id"],"model":model,"fallback":fallback})
    return {"retire":OPENAI_OLD_ID,"models":models,"roles":roles,
            "reason":"gpt-5-mini was shut down by OpenAI on 2026-12-11; official replacement gpt-6.1-terra, low-cost gpt-6-luna"}


def apply_openai_migration(db, approval, actor, now, *, verify=providers.verify_model):
    params=openai_migration(db,now)
    row=db.execute("SELECT ciphertext,status FROM providers WHERE name='openai'").fetchone()
    if not row or not row["ciphertext"] or row["status"]!="connected":
        raise core.Issue("OpenAI is not connected",409)
    key=providers.decrypt(row["ciphertext"])
    for ident in params["models"]:          # the owner's key must really reach each new model
        try:
            verify("openai",key,ident.split(":",1)[1])
        except providers.ProviderError:
            raise core.Issue(f"Your OpenAI key cannot use {ident.split(':',1)[1]} yet",409) from None
    if not core.consume(db,approval,OPENAI_MIGRATION,params,now):
        raise core.Issue("Migration approval expired or the model setup changed",409)
    for ident,model in params["models"].items():
        db.execute("INSERT INTO models VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET config=excluded.config",(ident,"openai",core.encode(model)))
        db.execute("INSERT OR REPLACE INTO model_connection VALUES(?,?,?)",(ident,core.digest(row["ciphertext"]),core.stamp(now)))
    old=core.decode(db.execute("SELECT config FROM models WHERE id=?",(OPENAI_OLD_ID,)).fetchone()["config"])
    db.execute("UPDATE models SET config=? WHERE id=?",(core.encode({**old,"enabled":False,"availability":"retired"}),OPENAI_OLD_ID))
    db.executemany("UPDATE roles SET model=?,fallback=? WHERE id=?",((r["model"],r["fallback"],r["role"]) for r in params["roles"]))
    core.audit(db,actor,"openai-model-migrated",approval,now)


def apply_gemini_migration(db, approval, actor, now):
    params=gemini_migration(db,now)
    if not core.consume(db,approval,GEMINI_MIGRATION,params,now):
        raise core.Issue("Migration approval expired or model configuration or assignments changed",409)
    retired={**params["previous"],"enabled":False,"availability":"retired"}
    db.executemany("UPDATE models SET config=? WHERE id=?",
                   ((core.encode(retired),GEMINI_OLD_ID),(core.encode(params["replacement"]),GEMINI_NEW_ID)))
    db.execute("UPDATE roles SET model=CASE WHEN model=? THEN ? ELSE model END, "
               "fallback=CASE WHEN fallback=? THEN ? ELSE fallback END WHERE model=? OR fallback=?",
               (GEMINI_OLD_ID,GEMINI_NEW_ID,GEMINI_OLD_ID,GEMINI_NEW_ID,GEMINI_OLD_ID,GEMINI_OLD_ID))
    db.execute("UPDATE approvals SET status='superseded' WHERE status IN ('pending','approved') AND "
               "((action='assignment' AND json_extract(params,'$.kind')='role' AND "
               "(json_extract(params,'$.model')=? OR json_extract(params,'$.fallback')=?)) OR "
               "(action='model' AND json_extract(params,'$.provider')='gemini' AND "
               "json_extract(params,'$.model_id')='gemini-2.5-flash-lite'))",(GEMINI_OLD_ID,GEMINI_OLD_ID))
    core.audit(db,actor,"gemini-model-migrated",approval,now)


def price(model, counts):
    thinking_rate=model["output_rate"] if model["provider"]=="openai" else model["thinking_rate"]
    total = ((counts["input"]-counts["cached"])*model["input_rate"] +
             counts["cached"]*model["cached_rate"] +
             (counts["output"]-counts["thinking"])*model["output_rate"] +
             counts["thinking"]*thinking_rate)
    return int((Decimal(total)/1000).to_integral_value(rounding=ROUND_CEILING))


def validate_usage(counts):
    if not isinstance(counts,dict) or set(counts)!={"input","output","cached","thinking"}:
        return False
    if any(type(v) is not int or not 0<=v<=10**9 for v in counts.values()):
        return False
    return counts["cached"]<=counts["input"] and counts["thinking"]<=counts["output"]


PROVIDER_DIAGNOSTICS={"response_too_large","request_rejected","authentication_rejected","model_unavailable",
    "rate_limited","quota_exhausted","free_prompt_rejected","provider_http_error","timeout","network_error","malformed_response","invalid_usage",
    "incomplete_output_limit","incomplete_content_filter","incomplete_response","response_not_completed",
    "response_refused","malformed_output","empty_output"}



def plan(db,task,report,now):
    role=db.execute("SELECT * FROM roles WHERE id=?",(task["role"],)).fetchone()
    attempts=db.execute("SELECT COUNT(*) FROM usage WHERE task=?",(task["id"],)).fetchone()[0]
    if db.execute("SELECT 1 FROM usage WHERE task=? AND status='uncertain'",(task["id"],)).fetchone():
        raise core.Issue("Reconcile the previous provider attempt before requesting another",409)
    if db.execute("SELECT 1 FROM usage WHERE task=? AND model=?",
                  (task["id"],GEMINI_NEW_ID)).fetchone():
        raise core.Issue("Gemini Free Tier tasks cannot retry or fall back after dispatch",409)
    if attempts>=2:
        raise core.Issue("Maximum of two attempts reached",409)
    if attempts:
        possible=[role["fallback"]]
    else:
        possible=[role["model"]]
    # Only compact deterministic status categories go to the provider. No owner directives,
    # free-text objectives, memories, account details, private forecasts or provider logs.
    sources={key:item["status"] for key,item in report["findings"]["evidence"].items()}
    goals={}
    try:
        for item in (report["findings"]["department"].get("growth_goals") or {}).get("weekly_goals",[])[:8]:
            goals[core.short(item["kpi"],60)]=item["status"]
    except (KeyError,TypeError,AttributeError):
        goals={}
    standard_prompt=("Return a JSON object containing action and risk as short strings written in Sorani Kurdish. "
            "You are a manager of YALLA90, a football prediction website, and the company goal is daily growth: more "
            "visitors from Google and social media, more registrations and more Premium members. Use only the given "
            "evidence: source availability and the status of this week's growth goals (ahead, on-track, behind, no-data). "
            "Recommend the single most useful concrete step for this week within your scope, focused on the goals that "
            "are behind. Avoid digits, numerical claims, instructions to execute changes and guaranteed outcomes. Evidence: "+
            core.encode({"role":task["role"],"scope":core.ROLE[task["role"]][1],"availability":sources,"weekly_goals":goals}))
    best=[]
    for key in possible:
        if not key:
            continue
        row=db.execute("SELECT m.config,p.enabled,p.ciphertext,p.status FROM models m JOIN providers p ON "
                       "m.provider=p.name WHERE m.id=?",(key,)).fetchone()
        connection=db.execute("SELECT credential_hash,verified FROM model_connection WHERE id=?",(key,)).fetchone()
        if not row or not row["enabled"] or not row["ciphertext"] or row["status"]!="connected":
            continue
        if (not connection or connection["credential_hash"]!=core.digest(row["ciphertext"]) or
            connection["verified"]<core.stamp(now-timedelta(days=30))):
            continue
        model=core.decode(row["config"])
        recent=model.get("verified_at") and model["verified_at"]>=core.stamp(now-timedelta(days=30))
        if (not model["enabled"] or model["availability"]!="available" or not recent
                or not model["pricing_source"] or "json" not in model["capabilities"]
                or any(model[k] is None for k in PRICE)):
            continue
        free=model["provider"]=="gemini" and model["model_id"]==providers.GEMINI_FREE_MODEL
        if model["provider"]=="gemini" and not free and model["model_id"] not in {"gemini-2.5-flash","gemini-2.5-flash-lite"}:
            continue
        if (model["provider"]=="openai"
                and ("reasoning" in model["capabilities"] or model["model_id"]=="gpt-5-mini")
                and model["thinking_limit"]!=model["output_limit"]):
            continue
        prompt=providers.GEMINI_FREE_PROMPT if free else standard_prompt
        conservative_input=len(prompt.encode())+256
        if conservative_input>model["input_limit"]:
            continue
        estimate=price(model,{"input":model["input_limit"],"cached":0,"output":model["output_limit"],
                              "thinking":model["thinking_limit"] if model["thinking_rate"]>model["output_rate"] else 0})
        best.append((estimate,key,model,row["ciphertext"],prompt,free))
    if not best:
        raise core.Issue("No verified, enabled model with an approved route",409)
    estimate,key,model,encrypted,prompt,free=min(best,key=lambda x:(x[0],x[1]))
    fp={"task":task["id"],"role":task["role"],"model":key,"config":core.digest(model),
        "input":core.digest(prompt),"credential":core.digest(encrypted),
        "max_cost":estimate,"attempt":attempts+1,"purpose":"private recommendation"}
    if model["provider"]=="openai" and ("reasoning" in model["capabilities"] or model["model_id"]=="gpt-5-mini"):
        fp["reasoning_effort"]=providers.OPENAI_MINI_REASONING_EFFORT
    if free:
        fp.update(billing_mode="free_tier_only",thinking_level=providers.GEMINI_FREE_THINKING_LEVEL)
    return fp,prompt,model,encrypted


def budget(db,settings,task,plan_,now):
    day,month=now.date().isoformat(),now.strftime("%Y-%m")
    provider, estimate=plan_[2]["provider"],plan_[0]["max_cost"]
    row=db.execute("SELECT monthly,daily FROM providers WHERE name=?",(provider,)).fetchone()
    role=db.execute("SELECT monthly,daily FROM roles WHERE id=?",(task["role"],)).fetchone()
    if estimate>settings["request"]:
        return "per-request limit"
    for source,column,key in ((settings,None,None),(row,"provider",provider),(role,"role",task["role"])):
        for period,value,name in (("month",month,"monthly"),("day",day,"daily")):
            sql=f"SELECT COALESCE(SUM(COALESCE(actual,reserved)),0) FROM usage WHERE {period}=?"
            args=(value,)
            if column:
                sql+=f" AND {column}=?"
                args+=(key,)
            used=db.execute(sql,args).fetchone()[0]
            limit=source[name]
            if not limit or used>=limit or used+estimate>limit:
                return f"{name} limit"
            if (used*100>=95*limit and task["priority"] not in ("high","critical")) or (
                used*100>=85*limit and task["priority"]=="low"):
                return "priority deferred by budget threshold"
    if db.execute("SELECT COUNT(*) FROM usage WHERE day=?",(day,)).fetchone()[0]>=settings["requests_day"]:
        return "daily request cap"
    if db.execute("SELECT COUNT(*) FROM usage WHERE status='reserved'").fetchone()[0]>=settings["concurrency"]:
        return "concurrency cap"
    if db.execute("SELECT 1 FROM usage WHERE provider=? AND status='uncertain' LIMIT 1",(provider,)).fetchone():
        return "unreconciled usage"
    if db.execute("SELECT COUNT(*) FROM usage WHERE provider=? AND status='failed' AND created>?",
                  (provider,core.stamp(now-timedelta(minutes=10)))).fetchone()[0]>=3:
        return "provider circuit open"
    return None


def validate_recommendation(raw):
    if not isinstance(raw,str) or len(raw)>1600:
        raise providers.ProviderError("invalid recommendation")
    try:
        body=json.loads(raw)
        if not isinstance(body,dict) or set(body)!={"action","risk"}:
            raise ValueError
        for key,item in body.items():
            core.short(item,350)
            if re.search(r"\d|https?://|guarantee|sure win|password|api key|secret|<",item,re.I):
                raise ValueError
        return body
    except (ValueError,TypeError):
        raise providers.ProviderError("recommendation failed validation") from None


def state(db,task_id):
    task=db.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
    if not task:
        raise core.Issue("Task not found",404)
    if db.execute("SELECT 1 FROM social_moves WHERE task=? AND stage<>'social-report-queued' LIMIT 1",(task_id,)).fetchone():
        raise core.Issue("Use the audited social workflow for this task",409)
    if task["state"] in ("completed","running","cancelled"):
        raise core.Issue("Task already settled or running",409)
    if not db.execute("SELECT enabled FROM roles WHERE id=?",(task["role"],)).fetchone()[0]:
        raise core.Issue("Role disabled",409)
    return task


def execute(store, task_id, metrics, actor, *, approval=None, transport=providers.generate, now=None):
    now=now or core.clock()
    with store.open() as db, core.atomic(db):
        settings=core.config(db)
        if settings["stop"]:
            raise core.Issue("Emergency stop is active",409)
        task=state(db,task_id)
        report=data.workflow(db,task["role"],metrics,now)
        report["memory"]=core.context(db,task["role"])
        for dependency in core.decode(task["dependencies"]):
            if db.execute("SELECT state FROM tasks WHERE id=?",(dependency,)).fetchone()[0]!="completed":
                db.execute("UPDATE tasks SET state='waiting for data',updated=? WHERE id=?",(core.stamp(now),task_id))
                core.audit(db,actor,"waiting-for-dependency",task_id,now)
                return {"state":"waiting for data"}
        if task["mode"]=="deterministic":
            data.creative_context(db,task,actor,now,report)
            db.execute("UPDATE tasks SET state='completed',result=?,actual=0,validation='deterministic',updated=? WHERE id=?",
                       (core.encode(report),core.stamp(now),task_id))
            core.audit(db,actor,"task-completed",task_id,now)
            return {"state":"completed"}
        fp,prompt,model,encrypted=route=plan(db,task,report,now)
        cache_fields=[task["role"],fp["input"],fp["config"]]
        free=fp.get("billing_mode")=="free_tier_only"
        if free:
            cache_fields.extend((fp["billing_mode"],fp["thinking_level"]))
        if "reasoning_effort" in fp:
            cache_fields.append(fp["reasoning_effort"])
        key=core.digest(cache_fields)
        cached=db.execute("SELECT value FROM cache WHERE key=? AND expires>?",(key,core.stamp(now))).fetchone()
        if cached:
            report["assistance"]=core.decode(cached[0])
            db.execute("UPDATE tasks SET state='completed',result=?,actual=0,validation='cached',updated=? WHERE id=?",
                       (core.encode(report),core.stamp(now),task_id))
            core.audit(db,actor,"task-cache-hit",task_id,now)
            return {"state":"completed","cached":True}
        if not approval:
            existing=db.execute("SELECT id FROM approvals WHERE task=? AND action='generate' AND fingerprint=? "
                                "AND status IN ('pending','approved') AND expires>?",
                                (task_id,core.digest(fp),core.stamp(now))).fetchone()
            req=existing[0] if existing else core.request_approval(db,task_id,"generate",fp,actor,now)
            db.execute("UPDATE tasks SET state='waiting for approval',estimate=?,model=?,updated=? WHERE id=?",
                       (fp["max_cost"],fp["model"],core.stamp(now),task_id))
            return {"state":"waiting for approval","approval":req,"estimated_max_micro_usd":fp["max_cost"]}
        if not settings["enabled"] or not settings["confirmed"]:
            raise core.Issue("AI execution is disabled",409)
        if free:
            if os.environ.get("CORPORATE_GEMINI_FREE_EXECUTION")!="1":
                raise core.Issue("Gemini Free Tier execution is disabled",409)
        elif os.environ.get("CORPORATE_PAID_AI")!="1":
            raise core.Issue("Paid AI execution is disabled",409)
        blocked=budget(db,settings,task,route,now)
        if blocked:
            db.execute("UPDATE tasks SET state='deferred by budget',validation=?,updated=? WHERE id=?",
                       (blocked,core.stamp(now),task_id))
            core.audit(db,actor,"budget-deferred",task_id,now)
            return {"state":"deferred by budget","reason":blocked}
        secret=providers.decrypt(encrypted)
        if free and not hmac.compare_digest(
                sha256(secret.encode()).hexdigest(),os.environ.get("CORPORATE_GEMINI_FREE_TIER_SHA256","")):
            raise core.Issue("The current credential is not attested for a billing-disabled Gemini project",409)
        if not core.consume(db,approval,"generate",fp,now):
            raise core.Issue("Exact request approval is missing or changed",409)
        ident=uuid4().hex
        db.execute("INSERT INTO usage VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (ident,task_id,model["provider"],fp["model"],task["role"],core.stamp(now),now.strftime("%Y-%m"),
                    now.date().isoformat(),fp["max_cost"],None,"reserved",None,None))
        db.execute("UPDATE tasks SET state='running',estimate=?,model=?,updated=? WHERE id=?",
                   (fp["max_cost"],fp["model"],core.stamp(now),task_id))
        core.audit(db,actor,"budget-reserved",ident,now)
    counts=actual=None
    with store.open() as db, core.atomic(db):
        if core.config(db)["stop"]:
            db.execute("UPDATE usage SET status='cancelled',actual=0,reason='stopped before dispatch' WHERE id=?",(ident,))
            db.execute("UPDATE tasks SET state='cancelled',actual=0,updated=? WHERE id=?",(core.stamp(),task_id))
            core.audit(db,actor,"cancelled-before-dispatch",ident)
            return {"state":"cancelled","usage":ident}
    except_reason=None
    try:
        raw,counts=transport(model["provider"],secret,model,prompt)
    except providers.ProviderError as error:
        counts=error.usage
        except_reason=error.category if error.category in PROVIDER_DIAGNOSTICS else "provider_error"
    except Exception:
        except_reason="execution_error"

    outcome="failed"
    reason=except_reason
    if validate_usage(counts):
        reference=price(model,counts)
        actual=0 if free else reference
        if (counts["input"]>model["input_limit"] or counts["output"]>model["output_limit"] or
                counts["thinking"]>model["thinking_limit"]):
            reason=reason or "usage_above_approved_limits"
        if not reason:
            try:
                assistance=validate_recommendation(raw)
                report.update(assistance=assistance,cost=actual)
                outcome="completed"
            except providers.ProviderError:
                reason="output_validation_failed"
    else:
        counts=None
        reason=reason or "invalid_usage"
    with store.open() as db, core.atomic(db):
        stopped=core.config(db)["stop"]
        if free and counts is not None:
            counts={**counts,"billing_mode":"attested_free_tier","reference_micro_usd":reference}
        db.execute("UPDATE usage SET actual=?,status=?,tokens=?,reason=? WHERE id=?",
                   (actual,"uncertain" if actual is None else outcome,core.encode(counts),reason,ident))
        if stopped:
            outcome,reason="cancelled","emergency stop after dispatch"
        if outcome=="completed":
            db.execute("INSERT OR REPLACE INTO cache VALUES(?,?,?)",
                       (key,core.encode(assistance),core.stamp(now+timedelta(hours=12))))
        spent=db.execute("SELECT SUM(COALESCE(actual,reserved)) FROM usage WHERE task=?",(task_id,)).fetchone()[0]
        db.execute("UPDATE tasks SET actual=?,state=?,result=?,validation=?,updated=? WHERE id=?",
                   (spent,outcome,core.encode(report) if outcome=="completed" else None,reason or "validated",
                    core.stamp(),task_id))
        core.audit(db,actor,"request-"+outcome,ident)
    return {"state":outcome,"usage":ident}


PHOTO_SEARCH = "photo-search"
PHOTO_MODELS = (("gemini","gemini-2.5-flash"),("openai","gpt-4.1-mini"))
PHOTO_MONTHLY = 3_000_000
PHOTO_SEARCH_FEE = 10_000  # USD 10 per 1,000 web_search calls.
# GPT-4.1 mini bills a fixed 8,000 input-token search block per call.
PHOTO_SEARCH_BLOCK = 8_000
PHOTO_OUTPUT = 256


def photo_search_route(db, settings, target, now, *, fallback=False, verify_provider=None):
    """Prefer verified billing-disabled Gemini. OpenAI needs a separate, bounded approval."""
    if not settings["enabled"] or not settings["confirmed"] or settings["stop"]:
        raise core.Issue("Corporate AI execution is disabled",409)
    for provider,name in PHOTO_MODELS:
        if verify_provider and provider!=verify_provider or fallback and provider=="gemini":
            continue
        if os.environ.get("CORPORATE_PHOTO_SEARCH")!="1":
            break
        gate="CORPORATE_GEMINI_FREE_EXECUTION" if provider=="gemini" else "CORPORATE_PAID_AI"
        if os.environ.get(gate)!="1":
            continue
        key=f"{provider}:{name}"
        row=db.execute("SELECT m.config,p.enabled,p.ciphertext,p.status,c.credential_hash,c.verified "
                       "FROM models m JOIN providers p ON p.name=m.provider "
                       "JOIN model_connection c ON c.id=m.id WHERE m.id=?",(key,)).fetchone()
        if (not row or not row["enabled"] or row["status"]!="connected" or not row["ciphertext"]
                or row["credential_hash"]!=core.digest(row["ciphertext"])
                or row["verified"]<core.stamp(now-timedelta(days=30))):
            continue
        model=core.decode(row["config"])
        if (not model["enabled"] or model["availability"]!="available" or not model.get("pricing_source")
                or (model.get("verified_at") or "")<core.stamp(now-timedelta(days=30))):
            continue
        secret=providers.decrypt(row["ciphertext"])
        if provider=="gemini" and not hmac.compare_digest(
            sha256(secret.encode()).hexdigest(),os.environ.get("CORPORATE_GEMINI_FREE_TIER_SHA256","")
        ):
            continue
        receipt_key=PHOTO_SEARCH+":capability:"+core.digest([key,row["credential_hash"]])
        if not verify_provider and not db.execute(
            "SELECT 1 FROM cache WHERE key=? AND expires>?",(receipt_key,core.stamp(now))
        ).fetchone():
            continue
        prompt=("Find official club, competition or professional photo agency pages for real action photos "
                "captured in the last 24–72 hours, at most 7 days, of this football subject. "
                "If a fixture ID is supplied, search for photos from that fixture only. "
                "Return cited source pages with original capture evidence; do not treat article dates as capture dates. "
                "Discovery only. Public subject: "+core.encode(target))
        input_bound=len(prompt.encode())
        if provider=="openai":
            if any(model.get(rate) is None for rate in PRICE):
                continue
            # Never reserve less than the dated standard reference prices.
            model={**model,"input_rate":max(400,model["input_rate"]),"output_rate":max(1600,model["output_rate"])}
            max_cost=PHOTO_SEARCH_FEE+price(model,{"input":input_bound+PHOTO_SEARCH_BLOCK,
                                                  "output":PHOTO_OUTPUT,"cached":0,"thinking":0})
        else:
            max_cost=0
        ledger_key=f"{PHOTO_SEARCH}:{key}"
        fp={"target":target,"model":ledger_key,"max_cost":max_cost,
            "credential":row["credential_hash"],"pricing":core.digest(model),"wire":2,"verification":bool(verify_provider)}
        return fp,prompt,model,secret
    raise core.Issue("No verified photo-search provider is enabled",409)


def photo_search_subject(db, payload):
    from .creative_photos import identity

    plan_id=core.short(payload.get("plan"),64)
    player=identity(payload.get("player_id"))
    if not player or not re.fullmatch("[a-f0-9]{64}",plan_id):
        raise core.Issue("A creative plan and player ID are required")
    row=db.execute("SELECT subject FROM audit WHERE action='creative-plan' AND json_extract(subject,'$.id')=?",
                   (plan_id,)).fetchone()
    if not row:
        raise core.Issue("Creative plan unavailable",404)
    plan=core.decode(row["subject"])
    if plan["source"]["status"]!="verified":
        raise core.Issue("Verified public football data is required",409)
    facts=plan["source"]["data"]
    template=plan["template"]
    if template=="Starting XI":
        subjects=[(p.get("name"),facts.get(side+"_id")) for side,lineup in facts["lineups"].items()
                  for p in lineup if identity(p.get("id"))==player]
    elif template=="Top Scorers":
        subjects=[(p.get("name"),p.get("team_id")) for p in facts["rows"]
                  if identity(p.get("player_id"))==player]
    elif template in ("Match Preview","League Table","Full Time") and facts.get("hero_players"):
        subjects=[(p.get("name"),p.get("club_id")) for p in facts["hero_players"] if identity(p.get("id"))==player]
    elif template in ("Full Time","Breaking News","Transfer News") and identity(facts.get("player_id"))==player:
        subjects=[(None,facts.get("photo_club_id") or facts.get("to_id") or facts.get("team_id"))]
    else:
        subjects=[]
    if len(subjects)!=1 or not identity(subjects[0][1]):
        raise core.Issue("Player and club must be verified in this brief",409)
    name,club=subjects[0]
    target={"player_id":player,"player":core.short(name,90) if name else None,"club_id":identity(club),
            "fixture":facts.get("fixture") if template=="Full Time" else None,
            "competition_id":identity(facts.get("competition"))}
    return plan,target


def discover_photos(store, payload, actor, *, transport=providers.search_photos, now=None):
    from .creative_photos import public_url

    now=now or core.clock()
    verify_provider=payload.get("verify_provider") or None
    if verify_provider is not None and verify_provider not in ("gemini","openai"):
        raise core.Issue("Invalid photo search verification provider")
    with store.open() as db, core.atomic(db):
        plan,target=photo_search_subject(db,payload)
        # Search once per subject and UTC day, across plans and workers.
        key=PHOTO_SEARCH+":"+core.digest([target["player_id"],target["club_id"],target["fixture"],now.date().isoformat()])
        previous=db.execute("SELECT value FROM cache WHERE key=? AND expires>?",(key,core.stamp(now))).fetchone()
        fallback=bool(previous and core.decode(previous["value"])["state"]=="free quota exhausted")
        if previous and not fallback:
            return core.decode(previous["value"])
        settings=core.config(db)
        route=photo_search_route(db,settings,target,now,fallback=fallback,verify_provider=verify_provider)
        fp,prompt,model,secret=route
        provider=model["provider"]
        task=db.execute("SELECT * FROM tasks WHERE id=?",(plan["tasks"]["QA"],)).fetchone()
        blocked=budget(db,settings,task,route,now)
        month=now.strftime("%Y-%m")
        if provider=="gemini":
            used=db.execute("SELECT COUNT(*) FROM usage WHERE day=? AND model LIKE 'photo-search:gemini:%'",
                            (now.date().isoformat(),)).fetchone()[0]
            if verify_provider and used>=500:
                raise core.Issue("Gemini photo search daily limit reached",409)
            if not verify_provider and (used>=500 or blocked in ("unreconciled usage","provider circuit open")):
                # Uncertain dispatches for the same subject already have a durable deduplication record.
                route=photo_search_route(db,settings,target,now,fallback=True)
                fp,prompt,model,secret=route
                provider=model["provider"]
                blocked=budget(db,settings,task,route,now)
        if blocked:
            raise core.Issue("Photo search blocked by "+blocked,409)
        if provider=="openai":
            used=db.execute("SELECT COALESCE(SUM(COALESCE(actual,reserved)),0) FROM usage "
                            "WHERE month=? AND model LIKE 'photo-search:openai:%'",(month,)).fetchone()[0]
            if used+fp["max_cost"]>PHOTO_MONTHLY:
                raise core.Issue("OpenAI photo search monthly limit reached",409)
        approval=payload.get("approval")
        if not approval:
            return {"state":"waiting for approval","estimated_max_micro_usd":fp["max_cost"],
                    "approval":core.request_approval(db,task["id"],PHOTO_SEARCH,fp,actor,now)}
        if not core.consume(db,approval,PHOTO_SEARCH,fp,now):
            raise core.Issue("Photo search approval expired or changed",409)
        ident=uuid4().hex
        db.execute("INSERT INTO usage VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (ident,task["id"],provider,fp["model"],task["role"],core.stamp(now),month,now.date().isoformat(),
                    fp["max_cost"],None,"reserved",None,None))
        pending={"state":"attempted","sources":[]}
        db.execute("INSERT OR REPLACE INTO cache VALUES(?,?,?)",(key,core.encode(pending),core.stamp(now+timedelta(days=1))))
        core.audit(db,actor,"photo-search-reserved",ident,now)
    result={"state":"unavailable","sources":[]}
    counts=None
    status="uncertain"
    actual=None
    with store.open() as db, core.atomic(db):
        if core.config(db)["stop"]:
            db.execute("UPDATE usage SET actual=0,status='cancelled',reason='stop before dispatch' WHERE id=?",(ident,))
            db.execute("UPDATE cache SET value=? WHERE key=?",(core.encode({"state":"stopped","sources":[]}),key))
            core.audit(db,actor,"photo-search-stopped",ident,now)
            return {"state":"stopped","sources":[]}
    try:
        urls,counts=transport(provider,secret,model["model_id"],prompt)
        if validate_usage(counts) and isinstance(urls,list):
            links=list(dict.fromkeys(u for u in urls[:40] if public_url(u)))
            from .creative_photos import preferred_source
            links.sort(key=lambda url:not preferred_source(url))
            links=links[:10]
            result={"state":"discovered" if links else "unavailable","sources":links,
                    "candidates":[{"source":url,"source_kind":"provider citation" if
                                   public_url(url)=="vertexaisearch.cloud.google.com" else "source page",
                                   "capture_date_status":"unverified","internal_review_rights":"unverified",
                                   "publication_rights":"unverified"} for url in links]}
            status="completed"
            if provider=="gemini":
                actual=0
            # OpenAI retains the conservative reservation until actual provider billing is reconciled.
    except providers.ProviderError as error:
        if provider=="gemini" and error.category=="quota_exhausted":
            # The rejected, billing-disabled request is definitive; show that no search ran.
            status,actual="failed",0
            result["state"]="free quota exhausted"
    except (TypeError, ValueError, OSError):
        pass
    with store.open() as db, core.atomic(db):
        if core.config(db)["stop"]:
            result={"state":"stopped","sources":[]}
        db.execute("UPDATE usage SET actual=?,status=?,tokens=?,reason=? WHERE id=?",
                   (actual,status,core.encode(counts) if validate_usage(counts) else None,
                    "private photo discovery",ident))
        if verify_provider and result.get("sources"):
            receipt=PHOTO_SEARCH+":capability:"+core.digest([f"{provider}:{model['model_id']}",fp["credential"]])
            db.execute("INSERT OR REPLACE INTO cache VALUES(?,?,?)",
                       (receipt,core.encode({"usage":ident,"verified":core.stamp(now)}),
                        core.stamp(now+timedelta(days=7))))
            result["provider_verified"]=provider
            core.audit(db,actor,"photo-search-capability-verified",ident,now)
        db.execute("UPDATE cache SET value=? WHERE key=?",(core.encode(result),key))
        core.audit(db,actor,"photo-search-"+status,ident,now)
    return result
