"""Admin-only corporate API and opt-in deterministic scheduler."""
from base64 import b64encode
from contextlib import closing, suppress
from datetime import date, timedelta
import fcntl
import hashlib
import hmac
from io import BytesIO
import json
import re
import subprocess
import os
from pathlib import Path
import sqlite3
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from . import core, ceo_chat, daily, workshop, creative, creative_photos, data, headquarters, providers, router, social, social_provider

ASSETS = Path(__file__).parent


def install(app, *, authenticate, owner_email, secret, account_path, origin, health_root):
    routes=APIRouter()

    def owner(auth):
        user=authenticate(auth)
        email=owner_email()
        if not email or not hmac.compare_digest(str(user["email"]).lower(),email.lower()):
            raise HTTPException(403,"Corporate owner access required")
        return str(user["id"])

    def csrf(auth):
        return hmac.new(secret().encode(),("corporate\n"+auth).encode(),hashlib.sha256).hexdigest()

    def store():
        return core.Store(Path(account_path()).parent/"corporate-v1.sqlite")

    def metrics():
        return data.read(account_path(), health_root())

    def report_rows(db, table, columns="*", where="", args=()):
        # All identifiers and filters originate from this module, never from a request.
        order="rowid DESC"
        return [dict(r) for r in db.execute(f"SELECT {columns} FROM {table} {where} ORDER BY {order} LIMIT 100",args)]

    @routes.get("/admin/corporate-assets/{name}")
    def assets(name:str):
        if name not in ("center.css","center.js","headquarters.js","social_ui.js","office.css","office_scene.js","presentation.js","locale.js"):
            raise HTTPException(404)
        return FileResponse(ASSETS/name,headers={"Cache-Control":"no-cache","X-Content-Type-Options":"nosniff"})

    @routes.get("/api/admin/corporate")
    def overview(authorization:str=Header(None), role:str|None=None,q:str=""):
        actor=owner(authorization)
        if role is not None and role not in core.ROLE:
            raise HTTPException(404)
        try:
            with store().open() as db:
                settings=core.config(db)
                from . import charter
                roles=[dict(r,department=core.ROLE[r["id"]][0],responsibilities=core.ROLE[r["id"]][1],
                            suggested_provider=core.ROLE[r["id"]][2],suggested_tier=core.ROLE[r["id"]][3],
                            charter={**charter.CHARTER[r["id"]],"daily_slots":charter.slots(r["id"])})
                       for r in db.execute("SELECT * FROM roles")]
                fold="WHERE role=?" if role else ""
                args=(role,) if role else ()
                tasks=report_rows(db,"tasks",where=fold,args=args)
                for t in tasks:
                    for field in ("result","sources","dependencies"):
                        t[field]=core.decode(t[field])
                query=core.short(q,100,empty=True)
                mem=[dict(r) for r in db.execute("SELECT * FROM memory WHERE (? IS NULL OR role=? OR role IS NULL) "
                    "AND (instr(lower(title),lower(?))>0 OR instr(lower(body),lower(?))>0) ORDER BY created DESC LIMIT 100",
                    (role,role,query,query))]
                providers_state=report_rows(db,"providers",
                    "name, ciphertext IS NOT NULL AS configured, enabled, status, verified_at, error, monthly,daily")
                models=[dict(core.decode(r["config"]),id=r["id"],account_verified_at=r["verified"]) for r in db.execute(
                    "SELECT m.*,c.verified FROM models m LEFT JOIN model_connection c ON m.id=c.id")]
                usage=report_rows(db,"usage",where=fold,args=args)
                for item in usage:
                    item["tokens"]=core.decode(item["tokens"])
                approvals=report_rows(db,"approvals")
                for item in approvals:
                    item["params"]=core.decode(item["params"])
                day=core.clock().date().isoformat()
                monthly=db.execute("SELECT COALESCE(SUM(COALESCE(actual,reserved)),0) FROM usage WHERE month=?",
                                   (day[:7],)).fetchone()[0]
                daily=db.execute("SELECT COALESCE(SUM(COALESCE(actual,reserved)),0) FROM usage WHERE day=?",(day,)).fetchone()[0]
                counts={r[0]:r[1] for r in db.execute("SELECT state,COUNT(*) FROM tasks "+fold+" GROUP BY state",args)}
                distribution=[dict(r) for r in db.execute(
                    "SELECT provider,model,role,COUNT(*) n,SUM(COALESCE(actual,reserved)) spent "
                    "FROM usage WHERE month=? GROUP BY provider,model,role",(day[:7],))]
                return JSONResponse({"csrf":csrf(authorization),"settings":settings,
                            "paid_runtime_allowed":os.environ.get("CORPORATE_PAID_AI")=="1",
                            "roles":roles,"tasks":tasks,"memory":mem,"providers":providers_state,"models":models,
                            "usage":usage,"expenses":report_rows(db,"expenses"),"approvals":approvals,"metrics":metrics(),"counts":counts,
                            "schedule":core.SCHEDULE,"company_goal":charter.GOAL,"charter_version":charter.VERSION,"audit":report_rows(db,"audit"),"routing_totals":distribution,
                            "budget":{"month_used":monthly,"daily_used":daily,
                                      "month_remaining":max(0,settings["monthly"]-monthly),
                                      "warning": bool(settings["monthly"] and monthly*100>=70*settings["monthly"])}},
                            headers={"Cache-Control":"no-store"})
        except core.Issue as error:
            raise HTTPException(error.status,str(error)) from None
        except (sqlite3.Error,OSError):
            raise HTTPException(503,"Corporate store temporarily unavailable") from None

    @routes.get("/api/admin/corporate/v3-readiness")
    def v3_readiness(authorization:str=Header(None)):
        owner(authorization)
        if os.environ.get("YALLA90_V3_PRIVATE_TEST")!="1":
            raise HTTPException(404)
        observations=metrics()
        with store().open() as db:
            scorecard=data.executive_scorecard(db)
            social_metrics=data.cached_marketing_metrics(db,core.clock())
        evidence={key:observations.get(key) for key in ("traffic","payments","football")}
        evidence["social"]=social_metrics
        moment=core.clock()
        try:
            with closing(sqlite3.connect(Path(account_path()).resolve().as_uri()+"?mode=ro",uri=True)) as site:
                evidence["account_country"]=data.account_country_summary(
                    site,core.stamp(moment-timedelta(days=30)),core.stamp(moment))
        except (sqlite3.Error,OSError):
            evidence["account_country"]={"status":"unavailable"}
        return JSONResponse({"scorecard":scorecard,"media_kit_evidence":evidence,
            "outreach_enabled":False},headers={"Cache-Control":"private, no-store"})

    @routes.get("/api/admin/corporate/creative-preview/{plan_id}")
    def creative_preview(plan_id:str, layout:str="vertical", side:str="home", candidate:bool=False,
                         authorization:str=Header(None)):
        owner(authorization)
        if layout not in ("static","vertical","motion") or side not in ("home","away"):
            raise HTTPException(400,"Unknown creative preview layout")
        if candidate and layout=="motion":
            raise HTTPException(409,"A visual comparison is required before motion export")
        headers={"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"}
        try:
            with store().open() as db:
                preview=creative.private_preview(db,core.short(plan_id,64),
                                                 "vertical" if layout=="motion" else layout,side,
                                                 candidate=candidate)
            png,template=preview[:2]
            if candidate:
                name,digest=creative.APPROVED_REFERENCES[(template,layout)]
                headers.update({"X-Creative-Status":"NOT APPROVED","X-Creative-Render-SHA256":preview[2],
                                "X-Creative-Reference":name,"X-Creative-Reference-SHA256":digest})
            body=creative.motion(png,template) if layout=="motion" else png
        except core.Issue as error:
            raise HTTPException(error.status,str(error)) from None
        except (sqlite3.Error,OSError):
            raise HTTPException(503,"Creative preview unavailable") from None
        return Response(body,media_type="video/mp4" if layout=="motion" else "image/png",
                        headers=headers)

    @routes.get("/api/admin/corporate/office")
    def office(request:Request,authorization:str=Header(None)):
        owner(authorization)
        try:
            with store().open() as db:
                result=headquarters.snapshot(db)
                etag='"'+core.digest(result)+'"'
                headers={"Cache-Control":"private, no-cache","ETag":etag}
                if request.headers.get("if-none-match")==etag:
                    from fastapi import Response
                    return Response(status_code=304,headers=headers)
                return JSONResponse(result,headers=headers)
        except (sqlite3.Error,OSError,core.Issue):
            raise HTTPException(503,"Corporate office temporarily unavailable") from None

    @routes.get("/api/admin/corporate/ceo-chat")
    def ceo_chat_view(authorization:str=Header(None)):
        owner(authorization)
        try:
            with store().open() as db, core.atomic(db):
                ceo_chat.ensure(db)
                return JSONResponse({"csrf":csrf(authorization),"status":ceo_chat.status(db),"messages":ceo_chat.history(db)},
                                    headers={"Cache-Control":"no-store"})
        except (sqlite3.Error,OSError):
            raise HTTPException(503,"Corporate store temporarily unavailable") from None

    @routes.get("/api/admin/corporate/daily")
    def daily_report(day:str|None=None,authorization:str=Header(None)):
        owner(authorization)
        try:
            chosen=date.fromisoformat(day) if day else None
        except ValueError:
            raise HTTPException(400,"Invalid day") from None
        try:
            with store().open() as db:
                return JSONResponse(daily.report(db,chosen),headers={"Cache-Control":"private, no-store"})
        except (sqlite3.Error,OSError,core.Issue):
            raise HTTPException(503,"Corporate report temporarily unavailable") from None

    @routes.get("/api/admin/corporate/social")
    def social_overview(authorization:str=Header(None)):
        owner(authorization)
        try:
            with store().open() as db:
                return JSONResponse(social.status(db),headers={"Cache-Control":"no-store"})
        except (sqlite3.Error,OSError,core.Issue):
            raise HTTPException(503,"Social workflow temporarily unavailable") from None

    def settings_action(db,p,actor):
        current=core.config(db)
        updates={}
        for name in ("enabled","stop","schedule","confirmed"):
            if name in p:
                updates[name]=core.flag(p[name])
        for name in ("monthly","daily","request","concurrency","requests_day"):
            if name in p:
                updates[name]=core.integer(p[name],0,2 if name=="concurrency" else 50 if name=="requests_day" else 100_000_000_000)
        if "zone" in p:
            try:
                updates["zone"]=str(ZoneInfo(core.short(p["zone"],80)))
            except ZoneInfoNotFoundError:
                raise core.Issue("Unknown time zone") from None
        if updates.get("confirmed") is True and p.get("confirm_budget") is not True:
            raise core.Issue("Explicit budget confirmation required")
        increases={k:v for k,v in updates.items() if k in ("monthly","daily","request","concurrency","requests_day") and v>current[k]}
        if increases and not core.consume(db,p.get("approval"),"budget",updates,core.clock()):
            return {"approval":core.request_approval(db,None,"budget",updates,actor)}
        db.executemany("UPDATE settings SET value=? WHERE name=?",((core.encode(v),k) for k,v in updates.items()))
        core.audit(db,actor,"settings-updated")
        return {"saved":True}

    def mutate(operation,p,actor):
        if operation=="ceo-chat":
            return ceo_chat.ask(store(),metrics,p.get("text"))
        if operation in ("ceo-chat-plan","ceo-chat-clear"):
            with store().open() as db, core.atomic(db):
                if operation=="ceo-chat-clear":
                    ceo_chat.clear(db)
                    return {"cleared":True}
                return ceo_chat.save_plan(db,core.short(p.get("id"),64),"owner (CEO chat)")
        if operation.startswith("social-"):
            action=operation.removeprefix("social-")
            backend=store()
            docs=social_docs(health_root)
            if action=="connection":
                return social.connection(backend,p,actor)
            if action=="analytics":
                return social.metrics_refresh(backend,p,actor)
            if action=="comments":
                return social.read_comments(backend,p,actor)
            if action=="dispatch":
                return social.dispatch(backend,core.short(p.get("id"),64),actor,health_root(),docs,origin())
            if action=="reconcile":
                return social.reconcile(backend,p,actor)
            with backend.open() as db, core.atomic(db):
                return social.transition(db,action,p,actor,health_root(),docs)
        if operation=="photo-instagram":
            with store().open() as db:
                _,target=router.photo_search_subject(db,p)
            return creative_photos.discover_instagram(store(),target,actor)
        if operation=="register-visual-policy":
            with store().open() as db, core.atomic(db):
                return core.register_visual_policy(db,actor)
        if operation=="photo-search":
            return router.discover_photos(store(),p,actor)
        if operation=="photo-candidate":
            with store().open() as db:
                plan,target=router.photo_search_subject(db,p)
            staged=creative_photos.staged_photo(target["player_id"],target["club_id"],target["fixture"],
                                               core.clock(),plan["source"]["data"].get("kickoff"),
                                               creative_photos.photo_context(plan["template"],{
                                                   **plan["source"]["data"],
                                                   "editorial_source_url":plan["source"].get("source_url")}))
            if not staged:
                raise core.Issue("No eligible, rights-reviewed photo is staged for this subject",409)
            image,record=staged
            image.thumbnail((360,360))
            thumb=BytesIO()
            image.save(thumb,"PNG")
            return {"state":"private review","image_data":b64encode(thumb.getvalue()).decode("ascii"),
                    "source":record["source"],"image_url":record["image_url"],
                    "capture_date":record["capture_date"],"internal_review_rights":"permitted",
                    "publication_rights":"cleared for this asset" if record["rights"]=="publication-cleared" else "unverified",
                    "rights_reference":record["rights_reference"]}
        if operation=="execute":
            return router.execute(store(),core.short(p.get("id"),64),metrics(),actor,approval=p.get("approval"))
        if operation=="test-provider":
            provider=p.get("provider")
            if provider not in core.PROVIDERS:
                raise core.Issue("Unknown provider")
            if os.environ.get("CORPORATE_PROVIDER_CONNECTIVITY")!="1":
                raise core.Issue("External connectivity checks are disabled",409)
            with store().open() as db, core.atomic(db):
                cipher=db.execute("SELECT ciphertext FROM providers WHERE name=?",(provider,)).fetchone()[0]
                credential=providers.decrypt(cipher)
                model_key=p.get("model")
                if model_key is not None:
                    model_row=db.execute("SELECT config FROM models WHERE id=? AND provider=?",(model_key,provider)).fetchone()
                    if not model_row:
                        raise core.Issue("Unknown provider model",404)
                    model=core.decode(model_row[0])
                recent=db.execute("SELECT COUNT(*) FROM audit WHERE action='provider-test-started' AND subject=? AND created>?",
                                  (provider,core.stamp(core.clock()-timedelta(minutes=1)))).fetchone()[0]
                if recent:
                    raise core.Issue("Please wait before another connection test",429)
                core.audit(db,actor,"provider-test-started",provider)
            try:
                if model_key is None:
                    providers.test(provider,credential)
                else:
                    providers.verify_model(provider,credential,model["model_id"])
                status,error="connected",None
            except providers.ProviderError:
                status,error="failed","Provider connection failed"
            with store().open() as db, core.atomic(db):
                current=db.execute("SELECT ciphertext FROM providers WHERE name=?",(provider,)).fetchone()
                if not current or current["ciphertext"]!=cipher:
                    raise core.Issue("Credential changed during verification",409)
                if model_key is None:
                    db.execute("UPDATE providers SET status=?,error=?,verified_at=COALESCE(?,verified_at) "
                               "WHERE name=?",(status,error,core.stamp() if not error else None,provider))
                elif error is None:
                    db.execute("INSERT OR REPLACE INTO model_connection VALUES(?,?,?)",
                               (model_key,core.digest(cipher),core.stamp()))
                else:
                    # A missing model does not invalidate the entire provider account.
                    db.execute("DELETE FROM model_connection WHERE id=?",(model_key,))
                core.audit(db,actor,"provider-test-finished",provider)
            return {"status":status}
        with store().open() as db, core.atomic(db):
            if operation=="settings":
                return settings_action(db,p,actor)
            if operation=="ceo-mode":
                saved={}
                for name in ("ceo_posts","ceo_decisions"):
                    if name in p:
                        value=core.flag(p[name])
                        db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)",(name,core.encode(value)))
                        core.audit(db,actor,name+("-on" if value else "-off"))
                        saved[name]=value
                return {"saved":saved}
            if operation=="credentials":
                provider=p.get("provider")
                if provider not in core.PROVIDERS or p.get("confirm") is not True:
                    raise core.Issue("Confirm credential replacement or removal")
                ciphertext=None if p.get("remove") is True else providers.encrypt(p.get("key"))
                db.execute("UPDATE providers SET ciphertext=?,enabled=0,status='not connected',verified_at=NULL,error=NULL "
                           "WHERE name=?",(ciphertext,provider))
                core.audit(db,actor,"credential-removed" if ciphertext is None else "credential-replaced",provider)
                return {"configured":bool(ciphertext),"enabled":False}
            if operation in ("provider","role"):
                ident=p.get("id")
                table, identifiers=("providers",core.PROVIDERS) if operation=="provider" else ("roles",core.ROLE)
                lookup="name" if operation=="provider" else "id"
                if ident not in identifiers:
                    raise core.Issue("Unknown assignment")
                row=db.execute(f"SELECT * FROM {table} WHERE {lookup}=?",(ident,)).fetchone()
                enabled=core.flag(p.get("enabled",bool(row["enabled"])))
                limits={k:core.integer(p.get(k,row[k])) for k in ("monthly","daily")}
                approved={"kind":operation,"id":ident,"enabled":enabled,**limits}
                if operation=="role":
                    approved.update({k:p.get(k,row[k]) for k in ("model","fallback")})
                    if any(x is not None and (not isinstance(x,str) or not db.execute(
                        "SELECT 1 FROM models WHERE id=?",(x,)).fetchone()) for x in (approved["model"],approved["fallback"])):
                        raise core.Issue("Unknown assigned model")
                    if router.GEMINI_OLD_ID in (approved["model"],approved["fallback"]):
                        old=db.execute("SELECT config FROM models WHERE id=?",(router.GEMINI_OLD_ID,)).fetchone()
                        if old and core.decode(old["config"])["availability"]=="retired":
                            raise core.Issue("The legacy Gemini model is retired",409)
                if (any(limits[k]>row[k] for k in limits) or enabled and not row["enabled"] or
                    operation=="role" and any(approved[k]!=row[k] for k in ("model","fallback"))):
                    if not core.consume(db,p.get("approval"),"assignment",approved,core.clock()):
                        return {"approval":core.request_approval(db,None,"assignment",approved,actor)}
                db.execute(f"UPDATE {table} SET enabled=?,monthly=?,daily=? WHERE {lookup}=?",
                           (enabled,limits["monthly"],limits["daily"],ident))
                if operation=="role":
                    db.execute("UPDATE roles SET model=?,fallback=? WHERE id=?",(approved["model"],approved["fallback"],ident))
                core.audit(db,actor,"assignment-updated",ident)
                return {"saved":True}
            if operation=="model":
                model=router.model_config(p)
                ident=f"{model['provider']}:{model['model_id']}"
                if ident==router.GEMINI_OLD_ID:
                    old=db.execute("SELECT config FROM models WHERE id=?",(ident,)).fetchone()
                    if old and core.decode(old["config"])["availability"]=="retired":
                        raise core.Issue("The legacy Gemini model is retired",409)
                if model["enabled"] and not core.consume(db,p.get("approval"),"model",model,core.clock()):
                    return {"approval":core.request_approval(db,None,"model",model,actor)}
                db.execute("INSERT INTO models VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET config=excluded.config",
                           (ident,model["provider"],core.encode(model)))
                core.audit(db,actor,"model-saved",ident)
                return {"id":ident}
            if operation==router.GEMINI_MIGRATION:
                now=core.clock()
                params=router.gemini_migration(db,now)
                return {"approval":core.request_approval(db,None,router.GEMINI_MIGRATION,params,actor,now)}
            if operation=="creative-editorial":
                params=data.editorial_evidence(p)
                return {"approval":core.request_approval(db,None,"creative-editorial",params,actor)}
            if operation=="creative-plan":
                return data.create_creative_plan(db,p,actor,health_root())
            if operation=="creative-photo-recheck":
                return data.recheck_creative_photos(db,core.short(p.get("plan"),64),actor)
            if operation=="task":
                return {"id":core.create_task(db,p,actor)}
            if operation=="command":
                prompt=core.short(p.get("objective"),1500)
                # Owner chooses the bounded workflow. Kurdish objectives remain private.
                item={**p,"objective":prompt,"title":p.get("title","Executive directive")}
                return {"id":core.create_task(db,item,actor)}
            if operation in ("queue","cancel"):
                ident=core.short(p.get("id"),64)
                row=db.execute("SELECT * FROM tasks WHERE id=?",(ident,)).fetchone()
                if not row or row["state"] in ("running","completed","cancelled") or operation=="queue" and row["mode"]!="deterministic":
                    raise core.Issue("Task can't transition",409)
                db.execute("UPDATE tasks SET state=?,updated=? WHERE id=?",
                           ("queued" if operation=="queue" else "cancelled",core.stamp(),ident))
                core.audit(db,actor,operation,ident)
                return {"saved":True}
            if operation=="proposal":
                ident=core.short(p.get("id"),64)
                task=db.execute("SELECT role FROM tasks WHERE id=?",(ident,)).fetchone()
                if not task:
                    raise core.Issue("Task not found",404)
                if p.get("category") not in core.PROPOSALS:
                    raise core.Issue("Unknown controlled proposal category")
                params={"category":p["category"],"requesting_role":task["role"],
                        **{k:core.short(p.get(k),600) for k in ("action","justification","benefit","risk","evidence")},
                        "estimated_cost_micro_usd":core.integer(p.get("cost",0)),
                        "permission":"Owner decision only. This application cannot execute it."}
                return {"approval":core.request_approval(db,ident,"proposal",params,actor)}
            if operation=="approve":
                core.decide(db,core.short(p.get("id"),64),p.get("verdict"),actor,p.get("fingerprint"))
                return {"saved":True}
            if operation=="apply-approval":
                ident=core.short(p.get("id"),64)
                row=db.execute("SELECT action,params,status,expires FROM approvals WHERE id=?",(ident,)).fetchone()
                if not row or row["status"]!="approved" or row["expires"]<=core.stamp():
                    raise core.Issue("Approved action unavailable",409)
                params=core.decode(row["params"])
                action=row["action"]
                if action=="budget":
                    return settings_action(db,{**params,"approval":ident,"confirm_budget":True},actor)
                if action=="assignment":
                    table,key=("providers","name") if params["kind"]=="provider" else ("roles","id")
                    if not core.consume(db,ident,action,params,core.clock()):
                        raise core.Issue("Approval already used",409)
                    db.execute(f"UPDATE {table} SET enabled=?,monthly=?,daily=? WHERE {key}=?",
                        (params["enabled"],params["monthly"],params["daily"],params["id"]))
                    if table=="roles":
                        db.execute("UPDATE roles SET model=?,fallback=? WHERE id=?",
                                   (params["model"],params["fallback"],params["id"]))
                elif action=="model":
                    if not core.consume(db,ident,action,params,core.clock()):
                        raise core.Issue("Approval already used",409)
                    key=f"{params['provider']}:{params['model_id']}"
                    db.execute("INSERT INTO models VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET config=excluded.config",
                               (key,params["provider"],core.encode(params)))
                elif action=="creative-editorial":
                    if not core.consume(db,ident,action,params,core.clock()):
                        raise core.Issue("Editorial approval expired or changed",409)
                    plan=data.create_creative_plan(db,params,actor,health_root(),approved_editorial=params)
                    core.audit(db,actor,"approval-applied",ident)
                    return plan
                elif action==creative_photos.INSTAGRAM_MAPPING_ACTION:
                    if os.environ.get("YALLA90_V3_PRIVATE_TEST")!="1":
                        raise core.Issue("Private staging unavailable",404)
                    if not core.consume(db,ident,action,params,core.clock()):
                        raise core.Issue("Mapping approval expired or changed",409)
                    for entry in params["entries"]:
                        core.audit(db,actor,action,core.encode(entry))
                elif action==router.GEMINI_MIGRATION:
                    router.apply_gemini_migration(db,ident,actor,core.clock())
                elif action==router.OPENAI_MIGRATION:
                    router.apply_openai_migration(db,ident,actor,core.clock())
                elif action=="proposal":
                    raise core.Issue("Owner decisions are recorded. External execution is unavailable.")
                else:
                    raise core.Issue("This approval is applied through its exact task")
                core.audit(db,actor,"approval-applied",ident)
                return {"saved":True}
            if operation=="reconcile-usage":
                if p.get("confirm") is not True:
                    raise core.Issue("Confirm the provider billing evidence")
                ident=core.short(p.get("id"),64)
                reference=core.short(p.get("reference"),240)
                cents=core.integer(p.get("cost"))
                row=db.execute("SELECT task FROM usage WHERE id=? AND (status='uncertain' OR "
                               "(status='completed' AND actual IS NULL AND model LIKE 'photo-search:openai:%'))",
                               (ident,)).fetchone()
                if not row:
                    raise core.Issue("Usage already settled or not found",409)
                db.execute("UPDATE usage SET actual=?,status='reconciled',reason=? WHERE id=?",
                           (cents,"Manual billing evidence · "+reference,ident))
                db.execute("UPDATE tasks SET actual=(SELECT SUM(COALESCE(actual,reserved)) FROM usage WHERE task=?) WHERE id=?",
                           (row["task"],row["task"]))
                core.audit(db,actor,"usage-reconciled",ident)
                return {"saved":True}
            if operation=="expense":
                title=core.short(p.get("title"),180)
                reference=core.short(p.get("reference"),240)
                due=date.fromisoformat(p.get("date")).isoformat()
                cents=core.integer(p.get("cents"),0,100_000_000)
                category=p.get("kind")
                if category not in ("actual","estimated"):
                    raise core.Issue("Unknown expense category")
                key=core.digest([title,due,cents,category,reference])
                db.execute("INSERT OR IGNORE INTO expenses VALUES(?,?,?,?,?,?,?)",
                           (key,title,due,cents,category,reference,actor))
                core.audit(db,actor,"expense-recorded",key)
                return {"id":key}
            if operation=="v3-instagram-mapping":
                if os.environ.get("YALLA90_V3_PRIVATE_TEST")!="1":
                    raise core.Issue("Private staging unavailable",404)
                params=creative_photos.review_instagram_mapping(p)
                action=creative_photos.INSTAGRAM_MAPPING_ACTION
                return {"approval":core.request_approval(db,None,action,params,actor)}
            if operation=="v3-commercial-research":
                if os.environ.get("YALLA90_V3_PRIVATE_TEST")!="1":
                    raise core.Issue("Private staging unavailable",404)
                return {"id":data.commercial_revision(db,p,actor)}
            if operation=="memory":
                return {"id":core.memory(db,p,actor)}
            raise core.Issue("Unknown operation",404)

    @routes.post("/api/admin/corporate/{operation}")
    async def action(operation:str,request:Request,authorization:str=Header(None),
                     x_corporate_csrf:str=Header("")):
        actor=owner(authorization)
        request_origin=request.headers.get("origin")
        if (request_origin and request_origin!=origin()) or not hmac.compare_digest(x_corporate_csrf,csrf(authorization)):
            raise HTTPException(403,"Corporate CSRF validation failed")
        if request.headers.get("content-type","").split(";")[0]!="application/json":
            raise HTTPException(415)
        try:
            blob=bytearray()
            async for chunk in request.stream():
                if len(blob)+len(chunk)>12288:
                    raise HTTPException(413)
                blob.extend(chunk)
            payload=json.loads(blob)
            if not isinstance(payload,dict):
                raise core.Issue("Invalid request object")
            result=await run_in_threadpool(mutate,operation,payload,actor)
            return JSONResponse(result,headers={"Cache-Control":"no-store"})
        except core.Issue as error:
            raise HTTPException(error.status,str(error)) from None
        except (TypeError,ValueError,KeyError,OverflowError):
            raise HTTPException(400,"Invalid corporate parameters") from None
        except (sqlite3.Error,OSError):
            raise HTTPException(503,"Corporate store temporarily unavailable") from None

    app.include_router(routes)
    return lambda stop: worker(stop,store,metrics,health_root,origin)


def worker(stop, store, metrics, health_root, origin):
    if os.environ.get("CORPORATE_SCHEDULER")!="1":
        return
    lock = str(store().filename)+".scheduler.lock"
    try:
        descriptor=os.open(lock,os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW,0o600)
    except OSError:
        return
    try:
        try:
            fcntl.flock(descriptor,fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        _run_worker(stop,store,metrics,health_root,origin)
    finally:
        os.close(descriptor)


def _autostart(store):
    """Owner request (12 Dec 2026): run the company. Once only: turn on the company and its daily schedule and give
    every department a start-up review so the virtual headquarters shows work at once. AI spending stays off
    (settings 'confirmed' is untouched) and the owner can switch everything off again; it is never re-enabled."""
    with suppress(core.Issue,sqlite3.Error,OSError):
        with store().open() as db, core.atomic(db):
            if db.execute("SELECT 1 FROM settings WHERE name='autostart'").fetchone():
                return
            now=core.clock()
            db.execute("UPDATE settings SET value='true' WHERE name IN ('enabled','schedule')")
            db.execute("INSERT INTO settings VALUES('autostart',?)",(core.encode(core.stamp(now)),))
            for role in core.ROLE:
                key=core.create_task(db,{"role":role,"title":"Start-up department review",
                                         "objective":"Start-up department review"},"scheduler",now=now)
                db.execute("UPDATE tasks SET state='queued' WHERE id=? AND state='pending'",(key,))
            core.audit(db,"scheduler","company-autostart",None,now)


# Owner delegation: what the CEO may approve on the owner's behalf. Spending limits, AI models,
# department assignments and social account policies always stay with the owner.
CEO_DECISIONS = {"social-publish","proposal","generate"}


def social_docs(health_root):
    """Generated post graphics live on the persistent volume, so a restart or deploy cannot orphan a queued post."""
    folder=Path(health_root())/"corporate-docs"
    (folder/"social").mkdir(parents=True,exist_ok=True)
    return folder


def _result_media(acct,row,root,docs):
    """Generated graphic for a verified result: JPEG for Instagram, uploaded MP4 asset for Buffer/TikTok."""
    from . import social_media_maker
    evidence=social.verified_event(root,str(row["id"]))
    folder=Path(docs)/"social"
    folder.mkdir(parents=True,exist_ok=True)
    slug="result-"+re.sub(r"[^a-z0-9]","",str(row["id"]).lower())[:30]
    if acct["platform"] in ("instagram","facebook"):      # same original YALLA90 result card on both
        social_media_maker.card(evidence,folder/(slug+".jpg"))
        return {"path":"social/"+slug+".jpg","authorized":True}
    clip=folder/(slug+".mp4")
    if not clip.exists():
        social_media_maker.video(evidence,clip)
    asset=social_provider.upload_buffer_video(providers.decrypt(acct["credential"]),acct["organization"],clip.name,clip.read_bytes())
    return {"path":"social/"+clip.name,"buffer_asset":asset,"authorized":True}


def _report_media(fixture,language,docs,platform="any"):
    """The News share card (post-match analysis card) as the post image, drawn from the same published report facts."""
    import analysis_card
    import news
    from PIL import Image
    db_path=os.environ["DB_PATH"]
    con=sqlite3.connect(f"file:{db_path}?mode=ro",uri=True,timeout=3)
    con.row_factory=sqlite3.Row
    try:
        f=news.report(con,str(fixture))
    finally:
        con.close()
    if not f or news.check(f):
        raise core.Issue("The News report did not pass QA",409)
    data=json.loads((Path(os.environ.get("PUBLIC_DIR",""))/"data.json").read_bytes())
    match=next((m for m in data.get("past",[]) if str(m.get("id"))==str(fixture)),None)
    if not match or [match.get("hg"),match.get("ag")]!=list(f["score"]):
        raise core.Issue("The share card would not match the verified result",409)
    png=analysis_card.render(data,match,language,Path(db_path).parent/"share-cards",facts=f)
    folder=Path(docs)/"social"
    folder.mkdir(parents=True,exist_ok=True)
    name="report-"+re.sub(r"[^0-9]","",str(fixture))[:20]+"-"+language+"-"+platform+".jpg"   # one file per post
    Image.open(png).convert("RGB").save(folder/name,"JPEG",quality=92)
    return {"path":"social/"+name,"authorized":True}


def _analysis_media(fixture,language,docs,platform="any"):
    """The pre-match analysis share card as the post image."""
    import analysis_card
    from PIL import Image
    data=json.loads((Path(os.environ.get("PUBLIC_DIR",""))/"data.json").read_bytes())
    match=next((m for m in data.get("matches",[]) if str(m.get("id"))==str(fixture)),None)
    if not match:
        raise core.Issue("Analysis match unavailable",409)
    png=analysis_card.render(data,match,language,Path(os.environ["DB_PATH"]).parent/"share-cards")
    folder=Path(docs)/"social"
    folder.mkdir(parents=True,exist_ok=True)
    name="analysis-"+re.sub(r"[^0-9]","",str(fixture))[:20]+"-"+language+"-"+platform+".jpg"
    Image.open(png).convert("RGB").save(folder/name,"JPEG",quality=92)
    return {"path":"social/"+name,"authorized":True}


def _analysis_posts(backend,health_root,docs,ready,data,now,actor):
    """Each of the day's pre-match analyses goes to Instagram and Facebook between 20 and 1 hours before kick-off
    (post-match reviews are not posted here: the News reports cover finished matches)."""
    import auto_analysis
    picked=auto_analysis.picked_ids(data)
    rows=sorted((m for m in data.get("matches",[]) if str(m.get("id")) in picked),key=lambda m:m["kickoff"])
    soon=[m for m in rows if core.stamp(now+timedelta(hours=1))<=m["kickoff"].replace("Z","+00:00")<=core.stamp(now+timedelta(hours=20))]
    for acct in [a for a in ready if a["platform"] in REPORT_CAP and social.ANALYSIS in (core.decode(a["categories"]) or [])]:
        platform=acct["platform"]
        with backend.open() as db:
            used=db.execute("SELECT COUNT(*) FROM social_posts WHERE platform=? AND created>=? AND state<>'cancelled'",
                            (platform,core.stamp(now-timedelta(hours=24)))).fetchone()[0]
        slot=0
        for m in soon:
            fixture=str(m["id"])
            if used>=REPORT_CAP[platform] or not _first_try(platform+":analysis",fixture,hours=1):
                continue
            with backend.open() as db:
                if db.execute("SELECT 1 FROM social_posts WHERE event=? AND platform=?",
                              (core.digest(["api-football",fixture,social.ANALYSIS]),platform)).fetchone():
                    continue
            language=post_language(data,m)
            try:
                evidence=social.preview_event(health_root(),fixture)
                media=_analysis_media(fixture,language,docs,platform)
                tags=(["#yalla90","#football"]+social.tags_for(evidence)+["#matchanalysis"])[:8]
                body={"platform":platform,"language":language,"fixture":fixture,"campaign":social.ANALYSES,
                      "due":core.stamp(now+timedelta(minutes=8+6*slot)),"hashtags":tags,"media":media}
                with backend.open() as db, core.atomic(db):
                    social.transition(db,"draft",body,actor,health_root(),docs)
                used+=1
                slot+=1
                print(f"social: {platform} analysis post drafted for match {fixture}",flush=True)
            except (core.Issue,sqlite3.Error,OSError,ValueError,KeyError) as error:
                print(f"social: {platform} analysis post for match {fixture} stopped: {str(error)[:160]}",flush=True)


_TRIED={}


def _first_try(platform,fixture,hours=6):
    """True once per (platform, fixture) every few hours, so a post that cannot be drafted is not retried every 30 seconds."""
    import time as _time
    key=(platform,str(fixture))
    if _time.time()-_TRIED.get(key,0)<hours*3600:
        return False
    _TRIED[key]=_time.time()
    if len(_TRIED)>5000:
        _TRIED.clear()
    return True


REPORT_CAP={"instagram":40,"facebook":40}     # Instagram allows 50 API posts a day: stay safely under it


def _report_posts(backend,health_root,docs,ready,data,now,actor):
    """Every finished match with a published, QA-checked News report goes to Instagram and Facebook:
    the post-match share card, the report summary and hashtags from the clubs and the competition."""
    import news
    import tiers
    db_path=os.environ.get("DB_PATH")
    if not db_path:
        return
    con=sqlite3.connect(f"file:{db_path}?mode=ro",uri=True,timeout=3)
    try:
        rows=[r[0] for r in con.execute("SELECT fixture FROM news_reports WHERE status='published' AND kickoff>=? ORDER BY kickoff DESC",
                                        (core.stamp(now-timedelta(hours=30)),))]
    except sqlite3.Error:
        rows=[]
    finally:
        con.close()
    past={str(m.get("id")):m for m in data.get("past",[])}
    if _first_try("status","reports",hours=1):
        print(f"social: report posts check · accounts ready: {sorted(a['platform'] for a in ready)} · "
              f"published reports (30h): {len(rows)} · in results archive: {sum(fx in past for fx in rows)}",flush=True)
        with suppress(sqlite3.Error), backend.open() as db:
            for r in db.execute("SELECT platform,campaign,state,COUNT(*) n,MAX(error) e FROM social_posts WHERE created>=? "
                                "GROUP BY platform,campaign,state",(core.stamp(now-timedelta(hours=24)),)):
                print(f"social: posts 24h · {r['platform']} · {r['campaign']} · {r['state']}: {r['n']}"
                      +(f" · last error: {str(r['e'])[:160]}" if r["e"] else ""),flush=True)
    rows.sort(key=lambda fx:(tiers.match(data,past[fx]) if fx in past else 9))
    for acct in [a for a in ready if a["platform"] in REPORT_CAP and social.CATEGORY in (core.decode(a["categories"]) or [])]:
        platform=acct["platform"]
        with backend.open() as db:
            used=db.execute("SELECT COUNT(*) FROM social_posts WHERE platform=? AND created>=? AND state<>'cancelled'",
                            (platform,core.stamp(now-timedelta(hours=24)))).fetchone()[0]
        slot=0
        for fixture in rows:
            if used>=REPORT_CAP[platform]:
                break
            row=past.get(fixture)
            if not row or not _first_try(platform,fixture,hours=1):
                continue
            with backend.open() as db:
                if db.execute("SELECT 1 FROM social_posts WHERE event=? AND platform=?",
                              (core.digest(["api-football",fixture,social.CATEGORY]),platform)).fetchone():
                    continue
            language=post_language(data,row)
            try:
                evidence=social.verified_event(health_root(),fixture,include_ids=True,league=True)
                if not social.report_summary(evidence,language):
                    raise core.Issue("report does not match",409)
                media=_report_media(fixture,language,docs,platform)
                tags=(["#yalla90","#football"]+social.tags_for(evidence)+["#matchresult"])[:8]
                body={"platform":platform,"language":language,"fixture":fixture,"campaign":social.REPORTS,
                      "due":core.stamp(now+timedelta(minutes=10+6*slot)),"hashtags":tags,"media":media}
                with backend.open() as db, core.atomic(db):
                    social.transition(db,"draft",body,actor,health_root(),docs)
                used+=1
                slot+=1
                print(f"social: {platform} post drafted for match {fixture}",flush=True)
            except (core.Issue,sqlite3.Error,OSError,ValueError,KeyError) as error:
                print(f"social: {platform} post for match {fixture} stopped: {str(error)[:160]}",flush=True)
                with suppress(core.Issue,sqlite3.Error):
                    with backend.open() as db, core.atomic(db):
                        task=core.create_task(db,{"role":"QA","title":"Social · report post stopped",
                                                  "objective":f"{fixture} {platform}: {str(error)[:200]}"},actor,
                                              occurrence=f"social:stopped:{fixture}:{platform}")
                        db.execute("UPDATE tasks SET state='failed',updated=? WHERE id=?",(core.stamp(),task))


MARKET_LANGUAGE={"brazil":"pt","portugal":"pt","spain":"es","argentina":"es","mexico":"es","colombia":"es","chile":"es",
    "france":"fr","turkey":"tr","saudi-arabia":"ar","saudi arabia":"ar","egypt":"ar","morocco":"ar","qatar":"ar","uae":"ar",
    "iran":"fa","indonesia":"id","india":"hi","iraq":"ku"}


def post_language(data,row):
    """Post in the language of the league's home market (Brazilian football in Portuguese…); English otherwise."""
    country=str(((data.get("leagues") or {}).get(str(row.get("league"))) or {}).get("country") or "").lower()
    return MARKET_LANGUAGE.get(country,"en")


def _ceo_prepare(backend,health_root,docs):
    """CEO delegation for posts: keep account checks fresh and draft verified-result posts for elite clubs."""
    now=core.clock()
    actor="CEO (owner delegation)"
    with backend.open() as db:
        accounts=[dict(r) for r in db.execute("SELECT platform,credential,checked,mode,categories FROM social_accounts "
                                              "WHERE platform IN ('facebook','instagram')")]
    for row in accounts:
        if row["credential"] and (not row["checked"] or row["checked"]<core.stamp(now-timedelta(hours=20))):
            with suppress(core.Issue,sqlite3.Error,OSError):
                social.connection(backend,{"platform":row["platform"]},actor)
    # Facebook takes text; Instagram gets a generated result card; TikTok (Buffer) a generated vertical clip.
    with backend.open() as db:
        accounts=[dict(r) for r in db.execute("SELECT platform,credential,organization,mode,categories FROM social_accounts")]
    ready=[r for r in accounts if r["platform"] in ("facebook","instagram","buffer") and r["mode"] in ("manual","automatic")
           and set(social.CATEGORIES) & set(core.decode(r["categories"]) or [])]
    if not ready:
        if _first_try("status","accounts",hours=1):
            print("social: no account has an active publishing policy: "+", ".join(f'{a["platform"]}={a["mode"]}' for a in accounts),flush=True)
        return
    try:
        import tiers
        path=Path(os.environ.get("PUBLIC_DIR",str(Path(health_root())/"public")))/"data.json"
        data=json.loads(path.read_bytes())
    except (OSError,ValueError,ImportError):
        return
    _analysis_posts(backend,health_root,docs,ready,data,now,actor)
    _report_posts(backend,health_root,docs,ready,data,now,actor)
    ready=[r for r in ready if r["platform"] not in REPORT_CAP and social.CATEGORY in (core.decode(r["categories"]) or [])]       # TikTok (Buffer) keeps the elite-results clips
    if not ready:
        return
    since=core.stamp(now-timedelta(hours=24))
    with backend.open() as db:
        today=db.execute("SELECT COUNT(*) FROM social_posts WHERE platform='buffer' AND created>=? AND state<>'cancelled'",(core.stamp(now-timedelta(hours=24)),)).fetchone()[0]
    for row in sorted(data.get("past",[]),key=lambda r:r.get("kickoff",""),reverse=True):
        if today>=10:      # up to 5 elite results a day on Facebook and Instagram
            break
        if row.get("kickoff","")<since or tiers.match(data,row)!=1:
            continue
        for acct in ready:
            platform=acct["platform"]
            if not _first_try(platform,row["id"]):
                continue           # one attempt per result every 6 hours: a failing draft must not re-upload video every tick
            with suppress(core.Issue,sqlite3.Error,OSError,ValueError,subprocess.SubprocessError,social_provider.DeliveryError):
                with backend.open() as db:
                    if db.execute("SELECT 1 FROM social_posts p JOIN social_events e ON e.id=p.event WHERE p.platform=? "
                                  "AND e.evidence LIKE ?",(platform,'%"'+str(row["id"])+'"%')).fetchone():
                        continue
                media=_result_media(acct,row,health_root(),docs)
                body={"platform":platform,"language":post_language(data,row),"fixture":str(row["id"]),
                      "due":core.stamp(now+timedelta(minutes=10)),"hashtags":["#yalla90","#football","#matchresult"],
                      "campaign":"Elite results"}
                if media:
                    body["media"]=media
                with backend.open() as db, core.atomic(db):
                    social.transition(db,"draft",body,actor,health_root(),docs)
                today+=1


def _apply_policies(backend,health_root,docs):
    """An owner-approved publication policy is activated at once; no second click needed."""
    with backend.open() as db:
        rows=[dict(r) for r in db.execute("SELECT id,params FROM approvals WHERE action='social-policy' "
                                          "AND status='approved' AND expires>?",(core.stamp(),))]
    for row in rows:
        params=core.decode(row["params"]) or {}
        with suppress(core.Issue,sqlite3.Error,OSError,KeyError):
            with backend.open() as db, core.atomic(db):
                social.transition(db,"policy",{"platform":params["platform"],"mode":params["mode"],
                    "categories":params["categories"],"confirm":True,"approval":row["id"]},
                    "owner approval (applied automatically)",health_root(),docs)


def _request_openai_migration(backend):
    """gpt-5-mini is shut down: ask the owner once (renewed daily while pending) to switch to its replacements."""
    with backend.open() as db, core.atomic(db):
        if db.execute("SELECT 1 FROM approvals WHERE action=? AND status IN ('pending','approved') AND expires>?",
                      (router.OPENAI_MIGRATION,core.stamp())).fetchone():
            return
        try:
            params=router.openai_migration(db,core.clock())
        except core.Issue:
            return
        core.request_approval(db,None,router.OPENAI_MIGRATION,params,"CTO (model lifecycle)")


def _ceo_tick(store,metrics,health_root):
    backend=store()
    docs=social_docs(health_root)
    with suppress(core.Issue,sqlite3.Error,OSError):
        _request_openai_migration(backend)
    _apply_policies(backend,health_root,docs)
    with backend.open() as db:
        settings=core.config(db)
    if settings.get("stop"):
        return
    if settings.get("ceo_posts"):
        _ceo_prepare(backend,health_root,docs)
        with backend.open() as db:
            posts=[(r["id"],r["state"]) for r in db.execute(
                "SELECT id,state FROM social_posts WHERE state IN ('draft','validated','reviewed') ORDER BY due LIMIT 30")]
        for ident,state in posts:
            try:
                with backend.open() as db, core.atomic(db):
                    if state in ("draft","validated"):
                        social.transition(db,"review",{"id":ident,"confirm":True},"CEO (owner delegation)",health_root(),docs)
                        continue
                    result=social.transition(db,"schedule",{"id":ident},"CEO (owner delegation)",health_root(),docs)
                    request=result.get("approval")
                if request:
                    with backend.open() as db, core.atomic(db):
                        row=db.execute("SELECT fingerprint FROM approvals WHERE id=? AND status='pending'",(request,)).fetchone()
                        if row:
                            core.decide(db,request,"approve","CEO (owner delegation)",row["fingerprint"])
                        social.transition(db,"schedule",{"id":ident,"approval":request},"CEO (owner delegation)",health_root(),docs)
            except (core.Issue,sqlite3.Error,OSError):
                _retire_stuck(backend,health_root,docs,ident)
    _ceo_decisions(backend,settings,metrics)


def _rule_based_fallback(backend,task):
    """AI could not answer (provider error or budget cap): the manager still delivers its rule-based report."""
    with backend.open() as db, core.atomic(db):
        db.execute("UPDATE tasks SET mode='deterministic',state='queued',updated=? WHERE id=? "
                   "AND mode='assisted' AND state IN ('failed','deferred by budget','queued','waiting for approval')",(core.stamp(),task))
        core.audit(db,"CEO (owner delegation)","ai-fallback-rule-based",task)


def _retire_stuck(backend,health_root,docs,ident):
    """Repair a post that can no longer move: a deploy or restart lost its graphic, or its window passed.
    The graphic is rebuilt from the same verified result, the post gets a fresh window and goes back
    through QA and compliance review. Posts older than a day are cancelled instead."""
    with suppress(core.Issue,sqlite3.Error,OSError,ValueError,KeyError,subprocess.SubprocessError,social_provider.DeliveryError):
        now=core.clock()
        with backend.open() as db:
            row=db.execute("SELECT p.*,e.evidence FROM social_posts p JOIN social_events e ON e.id=p.event WHERE p.id=?",(ident,)).fetchone()
            row=dict(row) if row else None
            acct=dict(db.execute("SELECT * FROM social_accounts WHERE platform=?",(row["platform"],)).fetchone()) if row else None
        if not row or row["state"] not in ("draft","validated","reviewed") or row["due"]>=core.stamp(now-timedelta(minutes=5)):
            return
        if row["created"]<core.stamp(now-timedelta(hours=24)):
            with backend.open() as db, core.atomic(db):
                social.transition(db,"cancel",{"id":ident},"CEO (owner delegation)",None,None)
            return
        with backend.open() as db:
            category=db.execute("SELECT category FROM social_events WHERE id=?",(row["event"],)).fetchone()[0]
            try:
                social.current_policy(db,acct,dict(row,category=category))
            except core.Issue:
                return      # waiting for the owner's publishing approval: repairing now would only loop
        fixture=core.decode(row["evidence"])["fixture"]
        reports=row["campaign"]==social.REPORTS
        analyses=row["campaign"]==social.ANALYSES
        evidence=(social.preview_event(health_root(),fixture) if analyses else
                  social.verified_event(health_root(),fixture,include_ids=reports,league=reports))
        media=None
        if core.decode(row["media"]):
            supplied=(_analysis_media(fixture,row["language"],docs,row["platform"]) if analyses else
                      _report_media(fixture,row["language"],docs,row["platform"]) if reports
                      else _result_media(acct,{"id":fixture},health_root(),docs))
            media=social.media_check(row["platform"],supplied,docs)
        tags=core.decode(row["hashtags"])
        text=social.caption(evidence,row["language"],tags,row["campaign"])
        with backend.open() as db, core.atomic(db):
            db.execute("UPDATE social_posts SET caption=?,media=?,fingerprint=?,due=?,state='draft',approval=NULL,updated=? "
                       "WHERE id=? AND state=?",
                       (text,core.encode(media),core.digest([row["platform"],row["language"],text,media]),
                        core.stamp(now+timedelta(minutes=10)),core.stamp(),ident,row["state"]))
            social.move(db,ident,"EDITOR","draft-repaired","CEO (owner delegation)",previous="CEO")
            core.audit(db,"CEO (owner delegation)","social-repaired",ident)


def _ceo_decisions(backend,settings,metrics):
    if settings.get("ceo_decisions"):
        with backend.open() as db:
            rows=[dict(r) for r in db.execute("SELECT id,task,action,fingerprint FROM approvals WHERE status='pending' "
                                              "AND expires>? ORDER BY created LIMIT 6",(core.stamp(),))]
        for row in rows:
            if row["action"] not in CEO_DECISIONS or row["action"]=="social-publish":
                continue      # social-publish approvals are consumed by the post schedule step above
            with suppress(core.Issue,sqlite3.Error,OSError):
                with backend.open() as db, core.atomic(db):
                    core.decide(db,row["id"],"approve","CEO (owner delegation)",row["fingerprint"])
                if row["action"]=="generate" and row["task"]:
                    try:
                        result=router.execute(backend,row["task"],metrics(),"CEO (owner delegation)",approval=row["id"])
                    except core.Issue:
                        result={"state":"failed"}
                    if result.get("state") in ("failed","deferred by budget"):
                        _rule_based_fallback(backend,row["task"])


def _run_worker(stop,store,metrics,health_root,origin):
    _autostart(store)
    while not stop.is_set():
        with suppress(core.Issue,sqlite3.Error,OSError):
            backend=store()
            with backend.open() as db, core.atomic(db):
                now=core.clock()
                core.recover(db,now)
                core.cleanup(db,now)
                social.recover(db,now)
                core.schedule(db,now)
                settings=core.config(db)
                if settings["enabled"] and settings["schedule"] and not settings["stop"]:
                    rows=[r[0] for r in db.execute("SELECT id FROM tasks WHERE state='queued' AND mode IN ('deterministic','assisted') AND NOT EXISTS (SELECT 1 FROM social_moves m WHERE m.task=tasks.id AND m.stage<>'social-report-queued') "
                                               "ORDER BY CASE priority WHEN 'critical' THEN 0 WHEN 'high' THEN 1 ELSE 2 END, created LIMIT 4")]
                else:
                    rows=[]
            if rows:
                snapshot=metrics()
                for task in rows:
                    if stop.is_set():
                        break
                    try:
                        router.execute(backend,task,snapshot,"scheduler")
                    except core.Issue:
                        with suppress(core.Issue,sqlite3.Error):
                            _rule_based_fallback(backend,task)
            if not stop.is_set():
                with suppress(core.Issue,sqlite3.Error,OSError):
                    _ceo_tick(store,metrics,health_root)
                with suppress(core.Issue,sqlite3.Error,OSError,ValueError,KeyError,TypeError):
                    workshop.run(backend,metrics,os.environ.get("PUBLIC_DIR",str(Path(health_root())/"public")))
                social.scheduler_tick(backend,health_root(),social_docs(health_root),origin())
        stop.wait(30)
