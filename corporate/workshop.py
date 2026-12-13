"""AI workshop: once a day each manager uses the owner's AI key for one concrete growth job.

  EDITOR  — SEO titles and descriptions for the pages Google shows most (or that sit on page 2)
  CMO     — post captions in Kurdish, Arabic and English for today's biggest fixtures
  CPO     — three Premium conversion experiments from the real funnel numbers
  BD      — the countries and languages to focus on, and how to reach new customers there
  CEO     — today's three growth priorities from the weekly goals

Only aggregate, public or site-level facts go to the provider: no user, e-mail, payment or account
details. Every call is budget-checked and recorded in the same AI ledger as the daily reviews.
Results are suggestions for the managers and the owner; nothing is applied to the site by itself."""
import json
import os
import re
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import core, providers, router

MODEL = "openai:gpt-5-mini"
INPUT_LIMIT, OUTPUT_LIMIT = 6000, 2500
START = time(10, 0)          # local time; after the morning reviews
BANNED = re.compile(r"https?://|guarantee|sure win|100%|bet now|password|api key|<script", re.I)
JOBS = ("CEO", "EDITOR", "CMO", "CPO", "BD")
TITLES = {"CEO": "AI · growth priorities", "EDITOR": "AI · SEO titles", "CMO": "AI · post captions",
          "CPO": "AI · premium experiments", "BD": "AI · markets and customers"}
KU = {"CEO": "سێ ئەولەویەتی گەشەی ئەمڕۆ", "EDITOR": "ناونیشان و وەسفی SEO بۆ پەڕەکان",
      "CMO": "کاپشنی پۆست بە ئینگلیزی، پورتوگالی، ئیسپانی، عەرەبی و کوردی", "CPO": "تاقیکردنەوەی زیادکردنی پرێمیەم",
      "BD": "وڵات و بازاڕ و ڕێگای دۆزینەوەی مشتەری"}
FRAME = ("You work for YALLA90 (yalla90.app), a football prediction website in 10 languages with free tips, "
         "a Premium membership paid in USDT, match analysis and a fan community. Company goal: grow every day "
         "— more visitors from Google and social media, more registrations and more Premium members. "
         "Use only the facts given. Never invent statistics, results, injuries or quotes. No betting encouragement, "
         "no guaranteed wins. Reply with one JSON object only. ")


def enabled(settings):
    return bool(settings.get("enabled")) and bool(settings.get("confirmed")) and not settings.get("stop") \
        and os.environ.get("CORPORATE_PAID_AI") == "1"


def _clip(value, n):
    text = re.sub(r"[\x00-\x1f]+", " ", str(value or "")).strip()
    return text[:n]


# ------------------------------------------------------------------ inputs (aggregate, public facts only)
def _fixtures(public_dir, now):
    try:
        import tiers
        data = json.loads((Path(public_dir) / "data.json").read_bytes())
    except (OSError, ValueError, ImportError):
        return []
    teams, leagues = data.get("teams") or {}, data.get("leagues") or {}
    soon, out = now + timedelta(hours=30), []
    for m in sorted(data.get("matches", []), key=lambda r: r.get("kickoff", "")):
        try:
            kick = datetime.fromisoformat(m["kickoff"].replace("Z", "+00:00"))
            if not now <= kick <= soon or tiers.match(data, m) > 1:
                continue
        except (KeyError, ValueError, TypeError):
            continue
        name = lambda k: (teams.get(k) or [k])[0]
        out.append({"fixture": str(m["id"]), "home": name(m["hk"]), "away": name(m["ak"]),
                    "competition": (leagues.get(str(m["league"])) or {}).get("name", ""),
                    "kickoff_baghdad": kick.astimezone(ZoneInfo("Asia/Baghdad")).strftime("%a %H:%M")})
        if len(out) >= 4:
            break
    return out


def inputs(role, metrics, public_dir, now):
    growth = metrics.get("growth") or {}
    goals = metrics.get("goals") or {}
    if role == "CEO":
        return {"weekly_goals": [{"kpi": k["label"], "owner": k["owner"], "now": k["now"], "target": k["target"],
                                  "status": k["status"]} for k in goals.get("kpis", [])],
                "alerts": [a.get("text") for a in growth.get("alerts", [])][:6]}
    if role == "EDITOR":
        seo = growth.get("seo") or {}
        pages = [{"page": r["keys"][0], "clicks": r["clicks"], "impressions": r["impressions"], "position": r["position"]}
                 for r in (seo.get("top_pages") or [])[:6]]
        queries = [{"query": r["keys"][0], "position": r["position"], "impressions": r["impressions"], "ctr": r["ctr"]}
                   for r in (seo.get("page2") or [])[:5] + (seo.get("low_ctr") or [])[:3]]
        matches = [{"match": r.get("match"), "page": f'/match/{r["fixture"]}', "views_7d": r["views"]}
                   for r in ((growth.get("trends") or {}).get("top_match_pages") or [])[:5] if r.get("match")]
        return {"google_pages": pages, "page2_or_low_ctr_queries": queries, "most_read_match_pages": matches}
    if role == "CMO":
        return {"fixtures": _fixtures(public_dir, now),
                "social_sources_7d": (growth.get("social") or {}).get("visits_7d", {})}
    if role == "CPO":
        over = growth.get("overview") or {}
        company = (metrics.get("company") or {}).get("last_7_days") or {}
        return {"visitors_7d": over.get("visitors_7d"), "registrations_7d": over.get("registrations_7d"),
                "paid_7d": over.get("paid_7d"), "funnel_7d": company.get("funnel"),
                "community_7d": company.get("community"), "premium_price": "Premium from 4.99 USDT"}
    if role == "BD":
        aud = growth.get("audience") or {}
        return {"site_countries_7d": aud.get("countries_site_7d"), "google_countries": (aud.get("countries_google") or [])[:10],
                "languages_offered": ["en", "ku", "ar", "es", "pt", "fr", "tr", "fa", "id", "hi"],
                "visitor_to_signup_pct": aud.get("visitor_to_signup_pct")}
    raise core.Issue("Unknown workshop role")


ASK = {
    "CEO": 'Return {"priorities":[{"owner":"ROLE","step":"..."}]} with exactly three steps in Sorani Kurdish, each one '
           "concrete action for this week aimed at the goals marked behind, owner one of CMO, EDITOR, CPO, CFO, CTO, BD, COO.",
    "EDITOR": 'Return {"pages":[{"page":"/path","language":"en","title":"...","description":"...","why":"..."}]} '
              "for up to five pages: an SEO title of at most sixty characters and a meta description of at most one hundred "
              "fifty-five characters in the page language (default English), plus why in Sorani Kurdish. Use the match names given.",
    "CMO": 'Return {"captions":[{"fixture":"id","en":"...","pt":"...","es":"...","ar":"...","ku":"...","hashtags":["#..."]}]} for each fixture: '
           "a short engaging preview caption inviting fans to see the free prediction and analysis on YALLA90, at most "
           "two hundred characters each, with up to four hashtags. Mention only the teams, competition and kick-off time given.",
    "CPO": 'Return {"experiments":[{"name":"...","change":"...","why":"...","measure":"..."}]} with three Premium '
           "conversion experiments in Sorani Kurdish that need no money and no new service, based on the funnel given.",
    "BD": 'Return {"markets":[{"country":"..","language":"..","why":"...","how_to_reach":"..."}],"customer_ideas":["..."]} '
          "in Sorani Kurdish: three countries to focus on and three free ways to find new customers there "
          "(SEO, communities, partnerships with fan pages, social media), without paid advertising or spam.",
}


def validate(role, raw):
    try:
        body = json.loads(raw)
    except (TypeError, ValueError):
        m = re.search(r"\{.*\}", raw or "", re.S)
        if not m:
            raise providers.ProviderError("output is not JSON", category="malformed_output") from None
        body = json.loads(m.group(0))
    key = {"CEO": "priorities", "EDITOR": "pages", "CMO": "captions", "CPO": "experiments", "BD": "markets"}[role]
    items = body.get(key) if isinstance(body, dict) else None
    if not isinstance(items, list) or not items:
        raise providers.ProviderError("missing items", category="malformed_output")
    limits = {"title": 70, "description": 170, "ku": 260, "ar": 260, "en": 260, "pt": 260, "es": 260}
    clean = []
    for item in items[:6]:
        if not isinstance(item, dict):
            continue
        row = {}
        for k, v in item.items():
            if isinstance(v, list):
                row[_clip(k, 20)] = [_clip(x, 40) for x in v[:4] if isinstance(x, str)]
            elif isinstance(v, (str, int, float)):
                row[_clip(k, 20)] = _clip(v, limits.get(k, 400))
        if BANNED.search(json.dumps(row, ensure_ascii=False)):
            continue
        clean.append(row)
    if not clean:
        raise providers.ProviderError("no usable items", category="malformed_output")
    out = {"items": clean}
    if role == "BD" and isinstance(body.get("customer_ideas"), list):
        out["customer_ideas"] = [_clip(x, 300) for x in body["customer_ideas"][:5]
                                 if isinstance(x, str) and not BANNED.search(x)]
    return out


# ------------------------------------------------------------------ execution
PREFER = ("openai:gpt-6-luna", "openai:gpt-6.1-terra", "openai:gpt-5-mini")


def _model(db, prefer=PREFER):
    """The first enabled, available OpenAI model in order of preference."""
    for ident in prefer:
        row = db.execute("SELECT m.config,p.enabled,p.ciphertext,p.status FROM models m JOIN providers p ON p.name=m.provider "
                         "WHERE m.id=?", (ident,)).fetchone()
        if not row or not row["enabled"] or not row["ciphertext"] or row["status"] != "connected":
            continue
        model = core.decode(row["config"])
        if not model.get("enabled") or model.get("availability") != "available" or any(model.get(k) is None for k in router.PRICE):
            continue
        model = dict(model, input_limit=INPUT_LIMIT, output_limit=OUTPUT_LIMIT, thinking_limit=OUTPUT_LIMIT, registry_id=ident)
        return model, row["ciphertext"]
    raise core.Issue("No enabled OpenAI model: approve the OpenAI model update in Approvals", 409)


def due(db, now):
    zone = ZoneInfo(core.config(db).get("zone") or "Asia/Baghdad")
    local = now.astimezone(zone)
    if local.time() < START:
        return None
    for role in JOBS:
        slot = f"ai:{role}:{local.date().isoformat()}"
        if not db.execute("SELECT 1 FROM schedule_occurrences WHERE slot=?", (slot,)).fetchone():
            return role, slot
    return None


def run(store, metrics, public_dir, *, transport=providers.generate, now=None):
    """Do at most one AI job per call. Returns the job's state or None when nothing is due."""
    now = now or core.clock()
    with store.open() as db, core.atomic(db):
        settings = core.config(db)
        if not enabled(settings):
            return None
        job = due(db, now)
        if not job:
            return None
        role, slot = job
        task = core.create_task(db, {"role": role, "title": TITLES[role], "objective": KU[role], "mode": "assisted"},
                                "AI workshop", now=now, occurrence=slot)
        db.execute("INSERT INTO schedule_occurrences VALUES(?,?)", (slot, task))
        if not db.execute("SELECT enabled FROM roles WHERE id=?", (role,)).fetchone()[0]:
            db.execute("UPDATE tasks SET state='cancelled',validation='role disabled',updated=? WHERE id=?", (core.stamp(now), task))
            return {"role": role, "state": "cancelled"}
        try:
            model, encrypted = _model(db)
        except core.Issue as issue:
            db.execute("UPDATE tasks SET state='failed',validation=?,updated=? WHERE id=?", (str(issue), core.stamp(now), task))
            return {"role": role, "state": "failed"}
        facts = inputs(role, metrics(), public_dir, now)
        facts["growth_engine_tasks_this_week"] = [r[0][:300] for r in db.execute(
            "SELECT objective FROM tasks WHERE role=? AND title LIKE 'Growth · %' AND created>=? ORDER BY created DESC LIMIT 5",
            (role, core.stamp(now - timedelta(days=7))))]
        prompt = FRAME + ASK[role] + " Also address the growth-engine tasks assigned to you, if any. Facts: " + json.dumps(facts, ensure_ascii=False, default=str)
        prompt = prompt[:INPUT_LIMIT * 3]
        estimate = router.price(model, {"input": INPUT_LIMIT, "cached": 0, "output": OUTPUT_LIMIT, "thinking": OUTPUT_LIMIT})
        row = dict(db.execute("SELECT * FROM tasks WHERE id=?", (task,)).fetchone())
        blocked = router.budget(db, settings, row, ({"max_cost": estimate}, prompt, model), now)
        if blocked:
            db.execute("UPDATE tasks SET state='deferred by budget',validation=?,updated=? WHERE id=?", (blocked, core.stamp(now), task))
            core.audit(db, "AI workshop", "budget-deferred", task, now)
            return {"role": role, "state": "deferred by budget", "reason": blocked}
        ident = core.digest([task, "workshop"])[:32]
        db.execute("INSERT INTO usage VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (ident, task, model["provider"], model["registry_id"], role, core.stamp(now), now.strftime("%Y-%m"),
                    now.date().isoformat(), estimate, None, "reserved", None, None))
        db.execute("UPDATE tasks SET state='running',estimate=?,model=?,updated=? WHERE id=?", (estimate, model["registry_id"], core.stamp(now), task))
        secret = providers.decrypt(encrypted)
    result, reason, counts = None, None, None
    try:
        raw, counts = transport(model["provider"], secret, model, prompt)
        result = validate(role, raw)
    except providers.ProviderError as error:
        counts = counts or error.usage
        reason = (error.category or "provider_error") + (": " + error.detail if getattr(error, "detail", None) else "")
    except Exception:
        reason = "execution_error"
    actual = router.price(model, counts) if router.validate_usage(counts) else None
    state = "completed" if result else "failed"
    with store.open() as db, core.atomic(db):
        db.execute("UPDATE usage SET actual=?,status=?,tokens=?,reason=? WHERE id=?",
                   (actual if actual is not None else 0 if counts is None and reason else estimate, state, core.encode(counts) if counts else None, reason, ident))
        db.execute("UPDATE tasks SET state=?,actual=?,result=?,validation=?,updated=? WHERE id=?",
                   (state, actual, core.encode({"workshop": role, "title_ku": KU[role], **result}) if result else None,
                    reason or "validated AI suggestion", core.stamp(now), task))
        core.audit(db, "AI workshop", "ai-" + state, task)
    return {"role": role, "state": state, "cost": actual}


def today(db, start, end):
    out = []
    for row in db.execute("SELECT role,result,actual,updated,state,validation FROM tasks WHERE title LIKE 'AI · %' "
                          "AND updated>=? AND updated<? ORDER BY updated", (start, end)):
        body = core.decode(row["result"]) if row["result"] else None
        out.append({"role": row["role"], "title": KU.get(row["role"], row["role"]), "state": row["state"],
                    "cost_micro_usd": row["actual"], "reason": row["validation"], "result": body})
    return out
