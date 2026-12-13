"""Compact read-only corporate activity, derived from persisted rows."""
from datetime import timedelta

from . import core, daily


def snapshot(db):
    recent=core.stamp(core.clock()-timedelta(minutes=10))
    lately=core.stamp(core.clock()-timedelta(minutes=30))
    today=daily.today_counts(db)
    roles={}
    counts={}
    for role,state,count in db.execute("SELECT role,state,COUNT(*) FROM tasks GROUP BY role,state"):
        roles.setdefault(role,{})[state]=count
        counts[state]=counts.get(state,0)+count
    offices=[]
    for row in db.execute("SELECT r.*,m.provider FROM roles r LEFT JOIN models m ON m.id=r.model"):
        name=row["id"]
        records=roles.get(name,{})
        last=[dict(r) for r in db.execute("SELECT id,title,state,updated,actual,validation FROM tasks WHERE role=? "
                                         "ORDER BY updated DESC LIMIT 3",(name,))]
        phase="idle"
        if not row["enabled"]:
            phase="disabled"
        elif records.get("running"):
            phase="reviewing" if name in ("QA","CRO") else "working"
        elif records.get("waiting for approval"):
            phase="approval"
        elif records.get("waiting for data"):
            phase="waiting"
        elif last and last[0]["updated"]>=lately and last[0]["state"] in ("failed","completed"):
            phase="error" if last[0]["state"]=="failed" else "completed"
        cost=db.execute("SELECT COALESCE(SUM(COALESCE(actual,reserved)),0) FROM usage WHERE role=? AND month=?",
                        (name,core.clock().strftime("%Y-%m"))).fetchone()[0]
        report=db.execute("SELECT result FROM tasks WHERE role=? AND state='completed' AND result IS NOT NULL "
                          "ORDER BY updated DESC LIMIT 1",(name,)).fetchone()
        result=core.decode(report[0]) if report else None
        offices.append({"role":name,"department":core.ROLE[name][0],"phase":phase,"counts":records,
                        "model":row["model"],"provider":row["provider"],"cost":cost,"tasks":last,
                        "recommendation":result.get("action") if isinstance(result,dict) else None,
                        "today":today.get(name,0),"name":daily.NAMES.get(name,name),
                        "doing":daily.describe(last[0]["title"]) if last else None,
                        "doing_at":last[0]["updated"] if last else None})
    transfers=[dict(r) for r in db.execute("SELECT id,post,previous_role AS src,next_role AS dst,stage,stamp "
                                         "FROM social_moves WHERE previous_role IS NOT NULL AND stamp>=? "
                                         "ORDER BY id DESC LIMIT 16",(recent,))]
    return {"offices":offices,"counts":counts,"transfers":transfers,
            "approvals":db.execute("SELECT COUNT(*) FROM approvals WHERE status='pending' AND expires>?",(core.stamp(),)).fetchone()[0],
            "feed":daily.feed(db),
            "memory":db.execute("SELECT COUNT(DISTINCT id) FROM memory").fetchone()[0]}
