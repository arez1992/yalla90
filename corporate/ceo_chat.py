"""Owner ↔ CEO chat, answered by the owner's AI key (OpenAI, best enabled model).

The CEO sees only company-level facts: weekly goals, growth overview, alerts and opportunities, and the
managers' day (counts, collaboration, AI suggestions). No user, e-mail, payment or account details.
Every answer is budget-checked and recorded in the AI ledger. The CEO advises and plans; it cannot spend,
publish, sign or change the site — the owner decides and can save an answer as a company plan."""
import json
import re
from uuid import uuid4

from . import core, daily, providers, router, workshop

SCHEMA = """CREATE TABLE IF NOT EXISTS ceo_chat(id TEXT PRIMARY KEY, who TEXT NOT NULL, text TEXT NOT NULL,
  created TEXT NOT NULL, cost INTEGER, saved TEXT);"""
OUTPUT_LIMIT = 3000
PREFER = ("openai:gpt-6.1-terra", "openai:gpt-6-luna", "openai:gpt-5-mini")
PERSONA = ("You are the CEO of YALLA90 (yalla90.app), a football prediction website in 10 languages with free tips, "
           "a Premium membership paid in USDT, match analysis and a fan community. You lead twelve department managers: "
           "COO operations, CFO finance, CTO technology, CMO marketing, CDO data, CCO compliance, CPO product, CRO risk, "
           "EDITOR editorial, QA quality, BD business development. You talk with the owner. Answer in Sorani Kurdish "
           "(Arabic script) unless the owner writes in another language. Be direct, practical and honest; when you make a "
           "plan, give numbered steps, the responsible manager for each step and how to measure it. Use only the company "
           "facts below and the conversation; say clearly when data is missing instead of guessing. You can advise and plan, "
           "but you cannot spend money, start paid advertising, publish, sign agreements or change the website: those are "
           "the owner's decisions. Never encourage gambling or promise wins. Keep answers concise and readable on a phone.")


def ensure(db):
    db.executescript(SCHEMA)


def status(db):
    settings = core.config(db)
    try:
        model, _ = workshop._model(db, PREFER)
        ready = workshop.enabled(settings)
        reason = None if ready else ("budget_not_confirmed" if not settings.get("confirmed") else
                                    "stopped" if settings.get("stop") else "ai_disabled")
    except core.Issue:
        model, ready, reason = None, False, ("model_update_needed" if db.execute(
            "SELECT 1 FROM approvals WHERE action='openai-model-migration' AND status='pending'").fetchone() else "not_connected")
    return {"connected": ready, "reason": reason, "model": model["model_id"] if model else None}


def history(db, limit=60):
    ensure(db)
    rows = db.execute("SELECT * FROM ceo_chat ORDER BY created DESC, rowid DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in reversed(rows)]


def facts(db, metrics):
    m = metrics() or {}
    growth, goals = m.get("growth") or {}, m.get("goals") or {}
    day = daily.report(db)
    return {
        "weekly_goals": [{"kpi": k["label"], "owner": k["owner"], "now": k["now"], "target": k["target"], "status": k["status"]}
                         for k in goals.get("kpis", [])],
        "growth_overview": growth.get("overview"),
        "competitor_speed": goals.get("speed"),
        "alerts": [a.get("text") for a in growth.get("alerts", [])][:8],
        "opportunities": [{"owner": o.get("owner"), "text": o.get("text")} for o in growth.get("opportunities", [])][:10],
        "managers_today": {"totals": day["totals"], "top": day["top"], "collaboration": day["collaboration"],
                           "idle": day["idle"]},
        "ai_suggestions_today": [{"manager": j["role"], "items": (j.get("result") or {}).get("items", [])[:3]}
                                 for j in day["ai"] if j["state"] == "completed"],
        "company_plans": [{"kind": r["kind"], "title": r["title"]} for r in core.context(db, "CEO")],
    }


def ask(store, metrics, text, *, transport=providers.generate, now=None):
    now = now or core.clock()
    text = re.sub(r"[\x00-\x08\x0b-\x1f]", " ", str(text or "")).strip()[:2000]
    if not text:
        raise core.Issue("Write a message")
    with store.open() as db, core.atomic(db):
        ensure(db)
        settings = core.config(db)
        if not workshop.enabled(settings):
            raise core.Issue("The CEO is not connected to AI yet: confirm the budget in AI Models & Usage", 409)
        model, encrypted = workshop._model(db, PREFER)
        model = dict(model, output_limit=OUTPUT_LIMIT, thinking_limit=OUTPUT_LIMIT)
        past = history(db, 12)
        convo = "\n".join(("OWNER: " if r["who"] == "owner" else "CEO: ") + r["text"][:1500] for r in past)
        prompt = (PERSONA + "\n\nCOMPANY FACTS (JSON): " + json.dumps(facts(db, metrics), ensure_ascii=False, default=str)[:14000]
                  + "\n\nCONVERSATION SO FAR:\n" + convo + "\nOWNER: " + text + "\nCEO:")
        slot = "ai:chat:" + now.date().isoformat()
        task = core.create_task(db, {"role": "CEO", "title": "AI · owner chat", "objective": "Owner conversation with the CEO",
                                     "mode": "assisted", "priority": "high"}, "owner chat", now=now, occurrence=slot)
        db.execute("UPDATE tasks SET state='completed',updated=? WHERE id=?", (core.stamp(now), task))
        estimate = router.price(model, {"input": len(prompt.encode()) // 2 + 500, "cached": 0, "output": OUTPUT_LIMIT,
                                        "thinking": OUTPUT_LIMIT})
        blocked = router.budget(db, settings, {"role": "CEO", "priority": "high"}, ({"max_cost": estimate}, prompt, model), now)
        if blocked:
            raise core.Issue("AI budget reached (" + blocked + "). Raise it in AI Models & Usage or try tomorrow.", 409)
        ident = uuid4().hex
        db.execute("INSERT INTO usage VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (ident, task, model["provider"], model["registry_id"], "CEO", core.stamp(now), now.strftime("%Y-%m"),
                    now.date().isoformat(), estimate, None, "reserved", None, None))
        db.execute("INSERT INTO ceo_chat(id,who,text,created) VALUES(?,?,?,?)", (uuid4().hex, "owner", text, core.stamp(now)))
        secret = providers.decrypt(encrypted)
    answer, reason, counts = None, None, None
    try:
        raw, counts = transport(model["provider"], secret, model, prompt)
        answer = re.sub(r"<\s*/?\s*script[^>]*>", "", str(raw)).strip()[:6000] or None
        if not answer:
            reason = "empty_output"
    except providers.ProviderError as error:
        counts, reason = error.usage, error.category or "provider_error"
        if getattr(error, "detail", None):
            reason += ": " + error.detail
    except Exception:
        reason = "execution_error"
    actual = router.price(model, counts) if router.validate_usage(counts) else None
    with store.open() as db, core.atomic(db):
        db.execute("UPDATE usage SET actual=?,status=?,tokens=?,reason=? WHERE id=?",
                   (actual if actual is not None else 0 if counts is None and reason else estimate, "completed" if answer else "failed",
                    core.encode(counts) if counts else None, reason, ident))
        if not answer:
            core.audit(db, "owner chat", "ceo-chat-failed", ident)
    if not answer:     # raised only after the ledger update is committed
        raise core.Issue("The CEO could not answer (" + (reason or "error") + "). Try again.", 502)
    with store.open() as db, core.atomic(db):
        mid = uuid4().hex
        db.execute("INSERT INTO ceo_chat(id,who,text,created,cost) VALUES(?,?,?,?,?)",
                   (mid, "ceo", answer, core.stamp(), actual))
        core.audit(db, "owner chat", "ceo-chat-answer", mid)
    return {"id": mid, "text": answer, "cost": actual}


def save_plan(db, ident, actor):
    ensure(db)
    row = db.execute("SELECT * FROM ceo_chat WHERE id=? AND who='ceo'", (ident,)).fetchone()
    if not row:
        raise core.Issue("Message not found", 404)
    if row["saved"]:
        return {"memory": row["saved"]}
    first = next((line.strip(" #*-") for line in row["text"].splitlines() if line.strip()), "CEO plan")
    memory = core.memory(db, {"kind": "strategy", "role": None, "title": "پلانی CEO · " + first[:150],
                              "body": row["text"][:4000]}, actor)
    db.execute("UPDATE ceo_chat SET saved=? WHERE id=?", (memory, ident))
    return {"memory": memory}


def clear(db):
    ensure(db)
    db.execute("DELETE FROM ceo_chat")
