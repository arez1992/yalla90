"""Read-only existing-app adapters. No account or provider credentials leave this module."""
from contextlib import closing
from datetime import timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from urllib.parse import urlsplit
import json
import re
import shutil
import sqlite3

from .core import ROLE, clock, stamp


def account_country_summary(connection, since, until):
    """Owner-only aggregate. Suppress small current and signup cohorts independently."""
    columns={row[1] for row in connection.execute("PRAGMA table_info(users)")}
    if not {"account_country","account_country_at_registration","is_admin"} <= columns:
        return {"status":"unavailable"}
    registered=dict(connection.execute("""SELECT account_country,COUNT(*) FROM users
           WHERE is_admin=0 AND account_country IS NOT NULL GROUP BY account_country HAVING COUNT(*)>=5"""))
    new=dict(connection.execute("""SELECT account_country_at_registration,COUNT(*) FROM users
           WHERE is_admin=0 AND account_country_at_registration IS NOT NULL AND created>=? AND created<=?
           GROUP BY account_country_at_registration HAVING COUNT(*)>=5""",(since,until)))
    return {"basis":"self-declared account country","minimum_group_size":5,
            "registered":registered,"new_registrations_30d":new,"revenue_attribution":"unavailable"}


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
            registrations=connection.execute("SELECT COUNT(*) FROM users WHERE created>=? AND created<=?",
                                             (start,stamp(now))).fetchone()[0]
            result["customers"]={"status":"available","users":users,"active_premium":active,"expires_7d":expires,
                                 "registrations_30d":registrations,"membership_conversion":"unavailable"}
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
    try:   # company metrics: traffic sources, sales funnel, content and community (aggregate counts only)
        import metrics as company_metrics
        with closing(sqlite3.connect(Path(db_path).resolve().as_uri()+"?mode=ro",uri=True,timeout=2)) as connection:
            result["company"]=company_metrics.summary(connection, now)
    except Exception:
        result["company"]=None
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
        # Analysis and social focus: matches by club tier (1 elite, 2 major leagues, 3 other).
        try:
            import tiers
            teams=data.get("teams") or {}
            soon=sorted((m for m in data.get("matches",[]) if isinstance(m,dict) and m.get("kickoff","")>=stamp(now)
                         and m.get("kickoff","")<=stamp(now+timedelta(days=2))),key=lambda m:m["kickoff"])
            name=lambda k:((teams.get(str(k)) or [""])[0])
            ranked=[{"fixture":str(m["id"]),"tier":tiers.match(data,m),"kickoff":m["kickoff"],
                     "match":core_short(name(m["hk"])+" - "+name(m["ak"]))} for m in soon]
            scores["analysis_focus"]={"tier_1":[r for r in ranked if r["tier"]==1][:12],
                                      "tier_2_count":sum(r["tier"]==2 for r in ranked),
                                      "tier_3_count":sum(r["tier"]==3 for r in ranked),
                                      "rule":"Social posts and premium analysis: tier 1 first; tier 2 only for major fixtures; tier 3 site-only."}
            try:
                import analysis_v2
                scores["analysis_v2"]=analysis_v2.desk(data, now)
            except Exception:
                scores["analysis_v2"]=[]
        except Exception:
            pass
        result["football"]=scores
        try:
            import metrics as company_metrics
            company_metrics.name_matches(result.get("company"), data)
        except Exception:
            pass
        try:   # Growth Center: Search Console, PageSpeed, trends, audience, opportunities and alerts
            import growth
            with closing(sqlite3.connect(Path(db_path).resolve().as_uri()+"?mode=ro",uri=True,timeout=2)) as connection:
                result["growth"]=growth.report(connection, data, now)
                import growth_goals
                result["goals"]=growth_goals.compute(connection)
        except Exception:
            result["growth"]=result.get("growth")
    except (OSError,ValueError,TypeError,KeyError):
        pass
    return result


INPUTS={
    "CEO":("customers","payments","football","technical","business"),
    "COO":("technical","traffic"),"CFO":("payments","customers","railway_billing"),
    "CTO":("technical","football"),"CMO":("traffic","search_console","social","customers","football"),
    "CDO":("football","traffic"),"CCO":("legal","technical"),
    "CPO":("customers","traffic","business","payments"),"CRO":("legal","technical","payments"),
    "EDITOR":("football","legal"),"QA":("football","legal","technical"),
    "BD":("traffic","customers","payments"),
}

ACTIONS={
    "CEO":"Review available evidence and record owner priorities. Use growth_center (overview, alerts, opportunities) to set this week's top 3 growth priorities.",
    "COO":"Review overdue tasks, dependencies and incidents before assigning work.",
    "CFO":"Reconcile credited revenue and review recorded expenses. Request verified costs for profitability.",
    "CTO":"Review storage and freshness. Keep deployment and maintenance as owner proposals. Watch growth_center speed scores against competitors and raise speed alerts.",
    "CMO":"Prepare private brand and campaign proposals from available audience evidence. Use growth_center: grow the social sources that bring visitors and post about the most-searched clubs.",
    "CDO":"Check Analysis v2 data completeness for each analysed fixture (last 5 matches: player stats, team stats, line-ups). Also keep Growth Center data sources connected and fresh. Escalate gaps without changing forecasts.",
    "CCO":"Check platform, advertising, media-rights and privacy compliance before anything is published.",
    "CPO":"Review membership value, expirations and purchase experience; propose priorities from verified cohorts.",
    "CRO":"Review missing evidence and escalate privacy, legal and cost decisions to the owner.",
    "EDITOR":"Own Analysis v2: for each of the day's 5 analysed fixtures choose the headline story from the scouting data (most dangerous player, key battle, absences) and plan the editorial order. Source-check every number. Use growth_center SEO: page-2 queries and low-CTR titles are your rewrite list.",
    "QA":"Hold any Analysis v2 report whose data pack is incomplete or whose claims lack data. Check source availability and report schema before approval.",
    "BD":"Record private partnership and market proposals for owner review. Use growth_center audience and Google country demand to pick the next market.",
}


def collaboration(db, role, now, hours=36):
    """Latest completed work of each collaborator (last 36 hours), so departments build on each other."""
    from . import charter
    shared=[]
    since=stamp(now-timedelta(hours=hours))
    for partner in charter.CHARTER[role]["collaborators"]:
        row=db.execute("SELECT id,title,updated,result FROM tasks WHERE role=? AND state='completed' AND updated>=? "
                       "ORDER BY updated DESC LIMIT 1",(partner,since)).fetchone()
        if not row:
            shared.append({"role":partner,"status":"no report in the last 36 hours"})
            continue
        result=json.loads(row["result"] or "{}") if isinstance(row["result"],str) else (row["result"] or {})
        findings=result.get("findings") or {}
        shared.append({"role":partner,"status":"received","task":row["id"],"title":row["title"],"completed":row["updated"],
                       "priority":result.get("priority"),"overdue":findings.get("overdue"),
                       "limitations":(result.get("limitations") or [])[:5],"action":result.get("action")})
    return shared


def workflow(db, role, metrics, now=None):
    now=now or clock()
    metrics_all=metrics
    evidence={key:metrics[key] for key in INPUTS[role]}
    if role=="CMO":
        evidence["social"]=cached_marketing_metrics(db,now)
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
        if role=="CPO":
            department["expiring_memberships"]=evidence["customers"].get("expires_7d")
        if role=="CMO" and "football" in evidence:
            department["social_focus"]=evidence["football"].get("analysis_focus")
    elif role=="CCO":
        department={"policy_checks":["Facebook","Instagram","TikTok","Google AdSense","API terms",
                                     "Privacy Policy","Terms of Service","sponsorship disclosure","media rights"],
                    "site_policies":evidence["legal"].get("status"),
                    "advertising":"disabled pending compliance review","publication":"owner approval required"}
    elif role=="EDITOR":
        department={"verified_results":evidence["football"].get("verified_settled_results"),
                    "analysis_focus":evidence["football"].get("analysis_focus"),
                    "analysis_v2_desk":evidence["football"].get("analysis_v2"),
                    "report_structure":["Top players by role","Most dangerous player","Recent formations and XI stability",
                                        "Team numbers vs opponent","Observations and key battles","Absence impact"],
                    "draft_outline":["Competition context","Verified result or fixture","Sourced discussion","Owner review"],
                    "publication":"private"}
    elif role=="CDO":
        department={"league_counts":evidence["football"].get("verified_settled_by_league",{}),
                    "calibration":"insufficient","forecast_engine":"read only",
                    "analysis_v2_data":[{"match":r["match"],"complete":r["complete"],"data_ready":r["data_ready"]}
                                        for r in evidence["football"].get("analysis_v2") or []],
                    "data_rule":"Each club needs at least 3 of its last 5 matches with player stats, team stats and 2 line-ups. Report gaps; swap incomplete fixtures."}
    elif role=="QA":
        department={"analysis_v2_checks":[{"match":r["match"],"ready_to_publish":r["complete"]}
                                          for r in evidence["football"].get("analysis_v2") or []],
                    "checklist":["Every number traces to an API-Football payload","Players named exist in the club's recent line-ups",
                                 "No claim without data behind it","Premium/free split respected (2 free of 5)"]}
    if role in ("CEO","COO","CMO","CDO","CCO","CFO","QA","CRO","EDITOR"):
        department["social"]={"publication_states":{r[0]:r[1] for r in db.execute(
            "SELECT state,COUNT(*) FROM social_posts GROUP BY state")},
            "confirmed_metric_observations":db.execute("SELECT COUNT(*) FROM social_metrics WHERE status='verified' AND measured>?",
                                                       (stamp(now-timedelta(days=1)),)).fetchone()[0]}
    try:
        import growth_goals
        view=growth_goals.for_role(role, metrics_all.get("goals"))
        if view:
            department["growth_goals"]=view
    except Exception:
        pass
    try:
        import growth
        view=growth.for_role(role, metrics_all.get("growth"))
        if view:
            department["growth_center"]=view
    except Exception:
        pass
    try:
        import metrics as company_metrics
        view=company_metrics.for_role(role, metrics_all.get("company"))
        if view:
            department["company_metrics"]=view
    except Exception:
        pass
    if role in ("CEO","CMO","CFO","CCO","BD"):
        department["commercial_readiness"]={
            "channels":["Premium membership","advertising","direct sponsorship","media partnerships",
                        "broadcasting partnerships","analysis licensing","editorial sales","recurring contracts"],
            "advertising":"disabled pending site, content and consent review",
            "partnerships":"private research only; verified usage rights and owner approval required",
            "media_kit":"verified website and revenue evidence only",
            "outreach":"disabled",
        }
    from . import charter
    plan=charter.CHARTER[role]
    return {"objective":ROLE[role][1],
            "charter":{"version":charter.VERSION,"company_goal":charter.GOAL,"title":plan["title"],
                       "duties":plan["duties"],"kpi":plan["kpi"],"collaborators":plan["collaborators"],
                       "daily_slots":charter.slots(role)},
            "collaboration":collaboration(db,role,now),
            "findings":{"evidence":evidence,"queue":queue,"department":department,
            "overdue":late,"memory_counts":memory},"evidence":list(evidence),"data_timestamp":stamp(now),
            "limitations":[k+": "+evidence[k]["status"] for k in evidence if evidence[k]["status"]!="available"],
            "action":ACTIONS[role],"priority":"high" if late else "normal",
            "risk":"Review evidence and permissions before acting.","cost":0,"approval_required":True}


CREATIVE_ROUTES = {
    "COO": ((), "Coordinate the creative brief and evidence checks."),
    "CDO": (("COO",), "Verify football facts, freshness and provenance."),
    "CTO": (("COO",), "Review asset delivery, render feasibility and platform dimensions."),
    "CFO": (("COO",), "Review recorded spend and budget across departments."),
    "CPO": (("COO",), "Review product quality, locked assets and permitted destinations."),
    "BD": (("COO",), "Review partnership and business development opportunities privately."),
    "CMO": (("CDO","CTO","CFO","CPO","BD"), "Select a content approach from verified data and aggregate feedback."),
    "EDITOR": (("CMO","CDO"), "Verify editorial facts, photo context and relevance evidence."),
    "CCO": (("CMO","CTO"), "Review internal-use, editing and publication rights and platform compliance."),
    "CRO": (("CMO","CFO"), "Review operational risk, privacy, policy risks and evidence gaps."),
    "QA": (("EDITOR","CCO","CRO","CDO","CTO"), "Hold releases without verified facts, approved art, rights and policy review."),
    "CEO": (("QA","CMO","CFO","COO"), "Summarize departmental findings and escalate the internal planning decision."),
}
CREATIVE_TEMPLATES = (
    "Breaking News","Match Preview","Starting XI","Full Time","Transfer News","League Table",
    "Top Scorers","Daily Model Performance",
)
CREATIVE_PREFIX = "creative-plan:"


def creative_source(root, template, fixture, now, competition=None, season=None):
    """Project public facts into a private planning input, without archive predictions or media URLs."""
    import os
    import seo
    from . import core, social

    if template in ("League Table","Top Scorers"):
        result=cached_competition_source(template,competition,season,now)
        if template=="League Table" and result["status"]=="verified":
            scorers=cached_competition_source("Top Scorers",competition,season,now)
            if scorers["status"]=="verified":
                displayed={row["team_id"] for row in result["data"]["rows"][0][:10]}
                heroes={}
                for row in scorers["data"]["rows"]:
                    if row.get("team_id") in displayed and row.get("player_id"):
                        heroes.setdefault(row["team_id"],{"id":row["player_id"],"club_id":row["team_id"],"name":row["name"]})
                if len(heroes)>=2:
                    result["data"]["hero_players"]=list(heroes.values())[:2]
        return result
    if template not in ("Match Preview","Full Time","Starting XI"):
        return {"status":"unavailable","reason":{
            "Breaking News":"verified editorial source required",
            "Transfer News":"verified editorial source required",
            "Daily Model Performance":"authorized aggregate evaluation required",
        }[template]}
    if not isinstance(fixture,str) or not seo.MATCH_ID.fullmatch(fixture):
        raise core.Issue("A valid public fixture ID is required")
    if template=="Full Time":
        try:
            return {"status":"verified","source":"public settled result",
                    "data":social.verified_event(root,fixture,now,include_ids=True)}
        except core.Issue:
            return {"status":"unavailable","reason":"verified settlement required"}
    try:
        path=Path(os.environ.get("PUBLIC_DIR",str(Path(root)/"public")))/"data.json"
        if path.stat().st_size>5*1024*1024 or now.timestamp()-path.stat().st_mtime>86400:
            raise ValueError
        snapshot=json.loads(path.read_bytes())
        upcoming=[row for row in snapshot["matches"] if str(row.get("id"))==fixture
                  and core.instant(row.get("kickoff"))>core.stamp(now)]
        row,=upcoming
        teams={str(row[k]):core.short(snapshot["teams"][row[k]][0],90) for k in ("hk","ak")}
        if len(teams)!=2:
            raise ValueError
        facts={"fixture":fixture,"home":teams[str(row["hk"])],
               "away":teams[str(row["ak"])],"kickoff":core.instant(row["kickoff"]),
               "home_id":str(row["hk"]),"away_id":str(row["ak"])}
    except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError):
        return {"status":"unavailable","reason":"fresh unique upcoming public fixture required"}
    if str(row.get("league")) in snapshot.get("leagues",{}):
        facts["competition"]=str(row["league"])
    import match_data
    try:
        rows,receipt=match_data.read_observed("fixtures/lineups",{"fixture":fixture})
        if type(receipt) is not int or not 0<=now.timestamp()-receipt<=1800 or len(rows)!=2:
            raise ValueError
        lineups,formations={},{}
        for record in rows:
            team=str(record["team"]["id"])
            players=record["startXI"]
            ids=[player["player"]["id"] for player in players]
            if (team not in teams or team in lineups or len(players)!=11
                    or len(set(ids))!=11 or any(type(pid) is not int or pid<=0 for pid in ids)):
                raise ValueError
            formation=record["formation"]
            if not re.fullmatch(r"[1-5](?:-[1-5]){2,4}",formation):
                raise ValueError
            shape=[1]+[int(n) for n in formation.split("-")]
            by_grid={}
            for entry in players:
                player=entry["player"]
                grid=tuple(map(int,player["grid"].split(":")))
                if len(grid)!=2 or grid in by_grid:
                    raise ValueError
                number=player.get("number")
                by_grid[grid]={"id":player["id"],"name":core.short(player["name"],90),
                               "number":number if type(number) is int and 0<=number<=999 else None}
            required=[(r,c) for r,count in enumerate(shape,1) for c in range(1,count+1)]
            # Missing tactical grid data must not be guessed from provider list order.
            if len(required)!=11 or set(by_grid)!=set(required):
                raise ValueError
            lineups[team]=[by_grid[grid] for grid in required]
            formations[team]=formation
        facts["lineups"]={side:lineups[facts[side+"_id"]] for side in ("home","away")}
        facts["formations"]={side:formations[facts[side+"_id"]] for side in ("home","away")}
    except (ValueError,TypeError,KeyError,IndexError,AttributeError):
        if template=="Match Preview":
            return {"status":"verified","source":"public fixture snapshot","data":facts}
        return {"status":"unavailable","reason":"recent cached official lineups for both teams required"}
    if template=="Match Preview":
        lineups=facts.pop("lineups")
        facts.pop("formations")
        facts["hero_players"]=[{"id":lineups[side][-1]["id"],"club_id":facts[side+"_id"],
                                "name":lineups[side][-1]["name"]} for side in ("home","away")]
        return {"status":"verified","source":"public fixture snapshot and official lineup cache","data":facts}
    return {"status":"verified","source":"API-Football lineup cache","data":facts}


def cached_competition_source(template, competition, season, now):
    import match_data
    from . import core

    endpoint="standings" if template=="League Table" else "players/topscorers"
    unavailable={"status":"unavailable","reason":"fresh verified competition-season cache required"}
    try:
        rows,receipt=match_data.read_observed(endpoint,{"league":competition,"season":season})
        if type(receipt) is not int or not 0<=now.timestamp()-receipt<=21600:
            return unavailable
        def scoped(league):
            return str(league["id"])==competition and league["season"]==season
        if endpoint=="standings":
            league,=(row["league"] for row in rows if scoped(row["league"]))
            groups=league["standings"]
            if not groups or len(groups)>12:
                return unavailable
            values=[]
            for group in groups:
                if not 1<=len(group)<=40:
                    return unavailable
                standings=[{"rank":core.integer(team["rank"],1,100),
                            "team":core.short(team["team"]["name"],90),
                            "team_id":team["team"].get("id"),
                            "p":core.integer(team["all"]["played"],0,120),
                            "w":core.integer(team["all"]["win"],0,120),
                            "d":core.integer(team["all"]["draw"],0,120),
                            "l":core.integer(team["all"]["lose"],0,120),
                            "gd":core.integer(team["goalsDiff"],-1000,1000),
                            "points":core.integer(team["points"],-1000,1000)} for team in group]
                if (len({team["rank"] for team in standings})!=len(standings)
                        or any(r["p"]!=r["w"]+r["d"]+r["l"] for r in standings)):
                    return unavailable
                values.append(sorted(standings,key=lambda row:row["rank"]))
        else:
            if not 1<=len(rows)<=100:
                return unavailable
            values=[]
            for row in rows:
                stats,=(item for item in row["statistics"] if scoped(item["league"]))
                values.append({"name":core.short(row["player"]["name"],90),
                               "team":core.short(stats["team"]["name"],90),
                               "goals":core.integer(stats["goals"]["total"],0,200),
                               "player_id":row["player"].get("id"),"team_id":stats["team"].get("id")})
        return {"status":"verified","source":"API-Football "+endpoint+" cache",
                "data":{"competition":competition,"season":season,"rows":values}}
    except (ValueError,TypeError,KeyError,IndexError,AttributeError):
        return unavailable


def core_short(text):
    return str(text)[:90]


def editorial_evidence(payload):
    from . import core
    if payload.get("template") not in ("Breaking News","Transfer News"):
        raise core.Issue("Choose an editorial creative template")
    url=core.short(payload.get("source_url"),500)
    parsed=urlsplit(url)
    if (parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment or not parsed.path or parsed.path=="/"):
        raise core.Issue("Provide a direct HTTPS editorial source link without private parameters")
    evidence={"template":payload["template"],"source_url":url,
              "lines":[core.short(payload.get("headline"),72),core.short(payload.get("detail"),100)]}
    if payload.get("player_id") or payload.get("photo_club_id"):
        from .creative_photos import identity
        player=identity(payload.get("player_id"))
        club=identity(payload.get("photo_club_id"))
        if not player or not club:
            raise core.Issue("Provide both verified player and current club IDs")
        evidence.update(player_id=player,photo_club_id=club)
    return evidence


def create_creative_plan(db, payload, actor, root, *, approved_editorial=None):
    from . import core
    template=payload.get("template")
    if template not in CREATIVE_TEMPLATES:
        raise core.Issue("Unknown creative template")
    now=core.clock()
    fixture=core.short(payload.get("fixture") or "",32,empty=True)
    fixture_based=template in ("Match Preview","Starting XI","Full Time")
    if fixture and not fixture_based:
        raise core.Issue("This creative brief does not take a fixture")
    competition=None
    season=None
    if template in ("League Table","Top Scorers"):
        competition=core.short(payload.get("competition") or "",10,empty=True)
        if not competition.isascii() or not competition.isdecimal() or int(competition)<1:
            raise core.Issue("A valid API-Football competition ID is required")
        competition=str(int(competition))
        season=core.integer(payload.get("season"),1900,now.year+1)
    if approved_editorial and approved_editorial["template"]!=template:
        raise core.Issue("Editorial approval belongs to another creative template",409)
    key_parts=[template,fixture if fixture_based else now.date().isoformat(),competition,season]
    if approved_editorial:
        key_parts.append(approved_editorial if "player_id" in approved_editorial else approved_editorial["source_url"])
    if template=="Full Time" and payload.get("player_id"):
        key_parts.append(payload["player_id"])
    key=core.digest(key_parts)
    prior=db.execute("SELECT subject FROM audit WHERE action='creative-plan' AND json_extract(subject,'$.id')=?",
                     (key,)).fetchone()
    if prior:
        plan=core.decode(prior["subject"])
        return {"plan":key,"tasks":plan["tasks"],"existing":True}
    if not db.execute("SELECT 1 FROM audit WHERE action='creative-roadmap-recorded'").fetchone():
        roadmap=core.memory(db,{"kind":"strategy","title":"YALLA90 Football Analysis · deferred roadmap",
            "body":"Deferred. Website-first publication with Free and Premium sections. Exactly two free "
                   "detailed analyses daily. Produce professional, information-rich football analysis. "
                   "Where permitted, use short social excerpts pointing to the full website analysis. "
                   "Premium depth and frequency remain for owner decision. No implementation is authorized."},
            actor,now)
        core.audit(db,actor,"creative-roadmap-recorded",roadmap,now)
    evidence=({"status":"verified","source":"owner-verified editorial evidence",
               "source_url":approved_editorial["source_url"],"data":{
                   "lines":approved_editorial["lines"],
                   **({k:approved_editorial["photo_club_id"] for k in ("team_id","to_id")}
                      | {"player_id":approved_editorial["player_id"]} if "player_id" in approved_editorial else {})}}
              if approved_editorial else creative_source(root,template,fixture,now,competition,season))
    if template=="Full Time" and evidence["status"]=="verified" and payload.get("player_id"):
        from .creative_photos import identity
        import match_data
        selected=identity(payload["player_id"])
        if not selected:
            raise core.Issue("Invalid player ID")
        facts=evidence["data"]
        rows=match_data.read("fixtures/players",{"fixture":fixture}) or []
        matches=[str(row["team"]["id"]) for row in rows
                 if str(row.get("team",{}).get("id")) in (facts["home_id"],facts["away_id"])
                 for item in row.get("players",[]) if identity(item.get("player",{}).get("id"))==selected]
        if len(matches)!=1:
            raise core.Issue("The player is not uniquely verified in the fixture player cache",409)
        facts.update(player_id=selected,photo_club_id=matches[0])
        choices={}
        for row in rows:
            club=str(row.get("team",{}).get("id"))
            if club not in (facts["home_id"],facts["away_id"]):
                continue
            players=[item["player"] for item in row.get("players",[]) if identity(item.get("player",{}).get("id"))]
            if club==matches[0]:
                players=[p for p in players if identity(p.get("id"))==selected]
            if players:
                player=players[0]
                choices[club]={"id":player["id"],"club_id":club,"name":player.get("name")}
        if len(choices)==2:
            facts["hero_players"]=[choices[facts[side+"_id"]] for side in ("home","away")]
    tasks={}
    for role,(parents,objective) in CREATIVE_ROUTES.items():
        tasks[role]=core.create_task(db,{"role":role,"title":template+" · "+role,
            "objective":objective,"request_id":key,"sources":[CREATIVE_PREFIX+key],
            "dependencies":[tasks[parent] for parent in parents]},actor,now=now)
    core.audit(db,actor,"creative-plan",core.encode({"id":key,"template":template,"tasks":tasks,"source":evidence}),now)
    return {"plan":key,"tasks":tasks,"existing":False}


def creative_context(db, task, actor, now, report):
    from . import core
    sources=core.decode(task["sources"])
    marker=next((item for item in sources if item.startswith(CREATIVE_PREFIX)),None)
    if not marker:
        return
    ident=marker.removeprefix(CREATIVE_PREFIX)
    record=db.execute("SELECT subject FROM audit WHERE action='creative-plan' AND json_extract(subject,'$.id')=?",
                      (ident,)).fetchone()
    plan=core.decode(record["subject"]) if record else {}
    role=task["role"]
    if plan.get("tasks",{}).get(role)!=task["id"] or task["mode"]!="deterministic":
        raise core.Issue("Creative handoffs must belong to an assigned plan",409)
    policy=core.register_visual_policy(db,actor,now)
    brief={"visual_policy":policy,"plan_id":ident,"template":plan["template"],"source_status":plan["source"]["status"],
           "state":"internal review","handoffs":[]}
    for parent in CREATIVE_ROUTES[role][0]:
        upstream=db.execute("SELECT result FROM tasks WHERE id=?",(plan["tasks"][parent],)).fetchone()
        prior=core.decode(upstream["result"]) or {}
        status=prior.get("creative",{}).get("state")
        if status not in ("internal review","held"):
            raise core.Issue("Creative handoff report is unavailable",409)
        handoff={"from":parent,"to":role,"task":plan["tasks"][parent],"status":status}
        findings=prior.get("findings",{}).get("evidence",{})
        brief["handoffs"].append({**handoff,"recommendation":ACTIONS[parent],
                                  "evidence_status":{key:item["status"] for key,item in findings.items()},
                                  "upstream_visual_status":prior.get("creative",{}).get("visual_status"),
                                  "upstream_holds":prior.get("creative",{}).get("reasons",[])})
        core.audit(db,actor,"creative-handoff",core.encode({**handoff,"plan":ident,"received_by":task["id"]}),now)
    if role in ("CDO","CMO","EDITOR","CCO","QA"):
        brief["verified_input"]=plan["source"]
    if role in ("CTO","CCO","QA"):
        brief["output_requirements"]={
            "facebook_instagram_graphic":{"width":1080,"height":1350},
            "reels_tiktok_video":{"width":1080,"height":1920,"aspect_ratio":"9:16","fps":30,
                                "container":"mp4","codec":"h264","pixel_format":"yuv420p","audio_if_present":"aac"},
            "rendering":"native vertical with platform-safe positioning",
            "assets":"Provider artwork for private review. Public usage rights require separate verification.",
        }
    if role in ("QA","CEO"):
        brief.update(state="held",visual_status="NOT APPROVED",reasons=["approved references and rendered media require review",
                                          "asset usage rights and destination policy require review"])
        if plan["source"]["status"]!="verified":
            brief["reasons"].append("verified content evidence is unavailable")
    if role=="QA" and plan["source"]["status"]=="verified":
        from . import creative
        assets=creative.preview_assets(fetch=True)
        comparisons={}
        brief["validated_previews"]=creative.validate_plan(plan,assets,comparisons=comparisons)
        brief["asset_review"]=assets.records
        brief["visual_comparisons"]=comparisons
        brief["visual_status"]="READY FOR OWNER REVIEW" if brief["validated_previews"] else "NOT APPROVED"
        if not creative.photos_ready(assets):
            brief["reasons"].append("Fresh, rights-reviewed action photography or approved isolation is unavailable")
        if not brief["validated_previews"]:
            brief["reasons"].append("Exact final render has not passed comparison with the approved reference")
    if role=="CEO":
        qa_review=(core.decode(db.execute("SELECT result FROM tasks WHERE id=?",
            (plan["tasks"]["QA"],)).fetchone()[0]) or {}).get("creative",{})
        brief["visual_status"]=qa_review.get("visual_status","NOT APPROVED")
        if qa_review.get("reasons") and not qa_review.get("validated_previews"):
            brief["reasons"]=list(dict.fromkeys(brief["reasons"]+qa_review["reasons"]))
        brief["owner_approval"]=core.request_approval(db,task["id"],"proposal",{
            "category":"maintenance","action":"Review internal creative plan","plan":ident,
            "permission":"Internal proof review only. Public release is blocked.","holds":brief["reasons"],
            "qa_proofs":qa_review.get("validated_previews",{}),
            "asset_review":qa_review.get("asset_review",{}),
            "visual_status":qa_review.get("visual_status","NOT APPROVED"),
            "visual_comparisons":qa_review.get("visual_comparisons",{}),
        },actor,now)
    report["creative"]=brief


def recheck_creative_photos(db, ident, actor):
    from . import core
    from .creative_photos import PHOTO_TEMPLATES

    row=db.execute("SELECT subject FROM audit WHERE action='creative-plan' AND json_extract(subject,'$.id')=?",
                   (ident,)).fetchone()
    plan=core.decode(row["subject"]) if row else None
    if not plan or plan["template"] not in PHOTO_TEMPLATES or plan["source"]["status"]!="verified":
        raise core.Issue("A verified creative photo plan is required",409)
    qa,ceo=(plan["tasks"][role] for role in ("QA","CEO"))
    statuses=dict(db.execute("SELECT id,state FROM tasks WHERE id IN (?,?)",(qa,ceo)).fetchall())
    if statuses.get(qa)!="completed" or statuses.get(ceo) not in ("completed","pending","waiting for data"):
        raise core.Issue("The previous QA review must finish before recheck",409)
    when=core.stamp()
    db.execute("UPDATE approvals SET status='superseded' WHERE task=? AND status IN ('pending','approved')",(ceo,))
    db.execute("UPDATE tasks SET state='pending',updated=?,result=NULL WHERE id IN (?,?)",(when,qa,ceo))
    core.audit(db,actor,"creative-photo-recheck",ident)
    return {"state":"pending","qa":qa,"ceo":ceo}


def cached_marketing_metrics(db, now):
    """Latest fresh, verified observation per platform and published post; no post text or identifiers."""
    from . import core
    totals={}
    for row in db.execute(
            "SELECT m.platform,m.metrics,m.measured FROM social_metrics m JOIN social_posts p ON p.id=m.post "
            "AND p.platform=m.platform WHERE p.state='published' AND m.status='verified' AND m.measured BETWEEN ? AND ? "
            "AND m.id=(SELECT MAX(s.id) FROM social_metrics s WHERE s.platform=m.platform AND s.post=m.post)",
            (stamp(now-timedelta(days=1)),stamp(now))):
        platform=totals.setdefault(row["platform"],{})
        for key,value in (core.decode(row["metrics"]) or {}).items():
            if key in ("views","impressions","like_count","comments_count","reactions","comments","shares") and type(value) is int and value>=0:
                platform[key]=platform.get(key,0)+value
    return {"status":"available" if any(totals.values()) else "unavailable","verified_post_totals":totals,
            "conversion_attribution":"unavailable","measurement":"Latest verified observations within 24 hours. No cross-platform deduplication."}


def executive_scorecard(db):
    """Return evidence counters, with no composite rating or invented quality score."""
    result={role:{"tasks":{},"settled_cost_micro_usd":0,"unsettled_reservations_micro_usd":0,
                  "completed_on_time":0,"completed_after_deadline":0} for role in ROLE}
    for role,state,count in db.execute("SELECT role,state,COUNT(*) FROM tasks GROUP BY role,state"):
        if role in result:
            result[role]["tasks"][state]=count
    for role,on_time,late in db.execute("""SELECT role,SUM(updated<=deadline),SUM(updated>deadline)
        FROM tasks WHERE state='completed' AND deadline IS NOT NULL GROUP BY role"""):
        if role in result:
            result[role].update(completed_on_time=on_time,completed_after_deadline=late)
    for role,actual,reserved in db.execute("""SELECT role,COALESCE(SUM(actual),0),
                    COALESCE(SUM(CASE WHEN actual IS NULL THEN reserved ELSE 0 END),0)
                    FROM usage GROUP BY role"""):
        if role in result:
            result[role].update(settled_cost_micro_usd=actual,unsettled_reservations_micro_usd=reserved)
    return result


def commercial_revision(db, payload, actor):
    """Keep opportunity research in existing versioned memory; no outreach operation exists."""
    from . import core
    from urllib.parse import urlsplit

    group=payload.get("category")
    if group not in ("sponsorship","analysis-buyer","media-partnership"):
        raise core.Issue("Unsupported research category")
    status=payload.get("status")
    if status not in ("research","due-diligence","owner-review","closed"):
        raise core.Issue("Unknown research status")
    title=core.short(payload.get("title"),135)
    source=core.short(payload.get("source"),500)
    url=urlsplit(source)
    if url.scheme!="https" or not url.hostname or url.username or url.password:
        raise core.Issue("An HTTPS public evidence source is required")
    item={"kind":"proposal","role":"BD","title":f"V3 commercial research · {title}",
          "body":core.encode({"category":group,"status":status,"source":source,
                              "notes":core.short(payload.get("notes"),1000),"outreach":False})}
    if payload.get("id") is not None:
        ident=core.short(payload["id"],64)
        row=db.execute("SELECT title,body FROM memory WHERE id=? ORDER BY version DESC LIMIT 1",(ident,)).fetchone()
        if not row or not row["title"].startswith("V3 commercial research · "):
            raise core.Issue("Commercial record not found",404)
        prior=core.decode(row["body"])
        transitions={"research":{"research","due-diligence","closed"},
                     "due-diligence":{"due-diligence","owner-review","closed"},
                     "owner-review":{"owner-review","due-diligence","closed"},
                     "closed":set()}
        if prior.get("category")!=group or status not in transitions.get(prior.get("status"),set()):
            raise core.Issue("Research stage transition is not allowed",409)
        item.update(id=ident,version=core.integer(payload.get("version")))
    elif status!="research":
        raise core.Issue("Start in research")
    return core.memory(db,item,actor)
