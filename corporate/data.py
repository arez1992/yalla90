"""Read-only existing-app adapters. No account or provider credentials leave this module."""
from contextlib import closing
from datetime import timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
import json
import shutil
import sqlite3

from .core import ROLE, clock, stamp


def read(db_path, root, now=None):
    now = now or clock()
    start = stamp(now-timedelta(days=30))
    result={name:{"status":"not connected"} for name in
            ("search_console","railway_billing","social","traffic","customers","payments","legal","football","technical","business")}
    try:
        with closing(sqlite3.connect(Path(db_path).resolve().as_uri()+"?mode=ro",uri=True,timeout=2)) as connection:
            connection.execute("PRAGMA query_only=ON")
            users, active, expires = connection.execute(
                """SELECT COUNT(*), COUNT(CASE WHEN premium_until>? THEN 1 END),
                      COUNT(CASE WHEN premium_until>? AND premium_until<=? THEN 1 END) FROM users""",
                (stamp(now),stamp(now),stamp(now+timedelta(days=7)))).fetchone()
            result["customers"]={"status":"available","users":users,"active_premium":active,"expires_7d":expires}
            bucket = connection.execute("SELECT credited,status,COUNT(*) FROM payments GROUP BY credited,status").fetchall()
            total = sum((Decimal(str(r[0])) for r in connection.execute(
                "SELECT amount FROM payments WHERE credited=1 AND updated>=?",(start,))),Decimal(0))
            result["payments"]={"status":"available","credited_revenue_cents_30d":
                                int((total*100).quantize(Decimal(1),rounding=ROUND_HALF_UP)),
                                "credited":sum(n for b,_,n in bucket if b==1),
                                "uncredited":sum(n for b,_,n in bucket if b!=1),
                                "failed_or_expired":sum(n for _,s,n in bucket if s in ("failed","expired")),
                                "refund_status_rows":sum(n for _,s,n in bucket if s in ("refund","refunded"))}
            declared=connection.execute("SELECT COUNT(*) FROM legal_publications").fetchone()[0]
            result["legal"]={"status":"available","publication_count":declared}
            views=connection.execute("SELECT COUNT(*),COALESCE(SUM(n),0) FROM pageviews WHERE day>=?",(start[:10],)).fetchone()
            result["traffic"]={"status":"available" if views[0] else "insufficient","pageviews_30d":views[1],"days_observed":views[0]}
    except (OSError, sqlite3.Error, InvalidOperation, ValueError):
        pass
    root=Path(root)
    try:
        free=shutil.disk_usage(root).free
        result["technical"]={"status":"available","local_filesystem_free_bytes":free}
    except OSError:
        pass
    # Existing build status is an operational indicator, never serialized wholesale.
    status_file=root/"status.json"
    try:
        if status_file.stat().st_size <= 512*1024:
            status=json.loads(status_file.read_text())
            if result["technical"]["status"]=="available":
                result["technical"]["build_status_present"]=isinstance(status,dict)
                result["technical"]["build_status_age_seconds"]=max(0,int(now.timestamp()-status_file.stat().st_mtime))
    except (OSError,TypeError,ValueError):
        pass
    snapshot=root/"public"/"data.json"
    try:
        if snapshot.stat().st_size > 5*1024*1024:
            return result
        data=json.loads(snapshot.read_text())
        archive=data.get("past",[])
        plans=data.get("plans",{})
        if isinstance(plans,dict):
            result["business"]={"status":"available","published_plan_count":len(plans)}
        from archive_policy import eligible
        verified=[m for m in archive if isinstance(m,dict) and eligible(m,now)]
        scores={"status":"available" if now.timestamp()-snapshot.stat().st_mtime<86400 else "stale",
                "observed":stamp(now),"snapshot_mtime":stamp(now.fromtimestamp(snapshot.stat().st_mtime, now.tzinfo)),
                "published_fixtures":len(data.get("matches",[])),
                "verified_settled_results":len(verified),
                "verified_settled_by_league":{},"calibration_status":"insufficient",
                "api_quota_status":"unverified"}
        for row in verified:
            key=row.get("league")
            if isinstance(key,str) and key.isalnum():
                scores["verified_settled_by_league"][key]=scores["verified_settled_by_league"].get(key,0)+1
        result["football"]=scores
    except (OSError,ValueError,TypeError,KeyError):
        pass
    return result


INPUTS={
    "CEO":("customers","payments","football","technical","business"),
    "COO":("technical","traffic"),"CFO":("payments","customers","railway_billing"),
    "CTO":("technical","football"),"CMO":("traffic","search_console","social","customers"),
    "CDO":("football","traffic"),"CCO":("customers","legal"),
    "CPO":("customers","traffic","business"),"CRO":("legal","technical","payments"),
    "EDITOR":("football","legal"),"QA":("football","legal","technical"),
    "BD":("traffic","customers","payments"),
}

ACTIONS={
    "CEO":"Review available evidence and record owner priorities.",
    "COO":"Review overdue tasks, dependencies and incidents before assigning work.",
    "CFO":"Reconcile credited revenue and review recorded expenses. Request verified costs for profitability.",
    "CTO":"Review storage and freshness. Keep deployment and maintenance as owner proposals.",
    "CMO":"Prepare private brand and campaign proposals from available audience evidence.",
    "CDO":"Review missing or stale evidence. Escalate verification gaps without changing forecasts.",
    "CCO":"Review membership expirations and draft internal retention recommendations.",
    "CPO":"Propose roadmap priorities and measure conversion only from verified cohorts.",
    "CRO":"Review missing evidence and escalate privacy, legal and cost decisions to the owner.",
    "EDITOR":"Prepare a private editorial plan. Source-check facts before writing match narratives.",
    "QA":"Check source availability, report schema and unresolved validation before approval.",
    "BD":"Record private partnership and market proposals for owner review.",
}


def workflow(db, role, metrics, now=None):
    now=now or clock()
    evidence={key:metrics[key] for key in INPUTS[role]}
    memory=[]
    for row in db.execute("SELECT kind,COUNT(*) n FROM memory WHERE version=(SELECT MAX(version) FROM memory m WHERE m.id=memory.id) "
                          "AND (role IS NULL OR role=?) GROUP BY kind",(role,)):
        memory.append(dict(row))
    queue={r[0]:r[1] for r in db.execute("SELECT state,COUNT(*) FROM tasks WHERE role=? GROUP BY state",(role,))}
    late=db.execute("SELECT COUNT(*) FROM tasks WHERE role=? AND deadline<? "
                    "AND state NOT IN ('completed','cancelled','failed')",(role,stamp(now))).fetchone()[0]
    department = {}
    if role=="CFO":
        month=(now-timedelta(days=30)).date().isoformat()
        costs={r[0]:r[1] for r in db.execute("SELECT kind,SUM(cents) FROM expenses WHERE date BETWEEN ? AND ? GROUP BY kind",
                                          (month,now.date().isoformat()))}
        revenue=evidence["payments"].get("credited_revenue_cents_30d")
        ai=db.execute("SELECT COALESCE(SUM(COALESCE(actual,reserved)),0) FROM usage WHERE day>=?",(month,)).fetchone()[0]
        department={"recorded_expenses_cents":costs,"ai_ledger_micro_usd":ai,
                    "partial_margin_micro_usd":(revenue-costs.get("actual",0))*10000-ai if revenue is not None else None,
                    "margin_basis":"Credited payments less recorded actual expenses and reserved/settled AI usage. External bills may be missing.",
                    "gross_receipts_next_30d_scenario_cents":revenue,
                    "scenario_basis":"Estimate assumes prior thirty-day credited receipts repeat. No guarantee."}
    elif role in ("CEO","COO","CTO","CRO","QA"):
        department={"open_owner_approvals":db.execute("SELECT COUNT(*) FROM approvals WHERE status='pending' AND expires>?",(stamp(now),)).fetchone()[0],
                    "evidence_checks":{key:value["status"] for key,value in evidence.items()},
                    "recent_incident_count":sum(item["n"] for item in memory if item["kind"]=="incident")}
    elif role in ("CMO","CPO","BD"):
        department={"proposal_count":sum(item["n"] for item in memory if item["kind"]=="proposal"),
                    "conversion_cohort":"insufficient","public_actions":"owner review only"}
    elif role=="CCO":
        department={"expiring_memberships":evidence["customers"].get("expires_7d"),
                    "support_satisfaction":"not connected","contact":"private drafts only"}
    elif role=="EDITOR":
        department={"verified_results":evidence["football"].get("verified_settled_results"),
                    "draft_outline":["Competition context","Verified result or fixture","Sourced discussion","Owner review"],
                    "publication":"private"}
    elif role=="CDO":
        department={"league_counts":evidence["football"].get("verified_settled_by_league",{}),
                    "calibration":"insufficient","forecast_engine":"read only"}
    if role in ("CEO","COO","CMO","CDO","CCO","CFO","QA","CRO","EDITOR"):
        department["social"]={"publication_states":{r[0]:r[1] for r in db.execute(
            "SELECT state,COUNT(*) FROM social_posts GROUP BY state")},
            "confirmed_metric_observations":db.execute("SELECT COUNT(*) FROM social_metrics WHERE status='verified' AND measured>?",
                                                       (stamp(now-timedelta(days=1)),)).fetchone()[0]}
    return {"objective":ROLE[role][1],"findings":{"evidence":evidence,"queue":queue,"department":department,
            "overdue":late,"memory_counts":memory},"evidence":list(evidence),"data_timestamp":stamp(now),
            "limitations":[k+": "+evidence[k]["status"] for k in evidence if evidence[k]["status"]!="available"],
            "action":ACTIONS[role],"priority":"high" if late else "normal",
            "risk":"Review evidence and permissions before acting.","cost":0,"approval_required":True}
