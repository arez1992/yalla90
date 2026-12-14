"""Managers' learning: every measured outcome becomes a lesson in the manager's memory, and every AI task
the manager runs reads its lessons first.

Sources of lessons (all measured, none estimated):
  growth tasks   Growth Engine re-measures each finding after 7 and 28 days (improved / unchanged / worse)
  SEO rewrites   the page's click rate before and after the new title (seo_assist.evaluate)
  incidents      V2 signals that were opened and later resolved (what fixed them, how long it took)"""
from datetime import datetime, timezone

PREFIX = "📘 "
DAILY_AI_TASKS = 6          # V2 signals analysed by AI per day (inside the monthly AI budget)


def remember(store, role, title, body):
    """Write one lesson into the role's memory (kind 'decision', read by core.context in every AI task)."""
    from corporate import core
    with store.open() as db, core.atomic(db):
        core.memory(db, {"kind": "decision", "role": role, "title": (PREFIX + title)[:180], "body": body[:4000]}, f"{role} (learning)")


def lessons(store, role, limit=8):
    """The role's latest lessons as plain text, for prompts and the admin."""
    try:
        with store.open() as db:
            rows = db.execute("SELECT title,body FROM memory m WHERE role=? AND title LIKE ? AND "
                              "version=(SELECT max(version) FROM memory WHERE id=m.id) ORDER BY created DESC LIMIT ?",
                              (role, PREFIX + "%", limit)).fetchall()
    except Exception:
        return ""
    return "\n".join(f"- {t[len(PREFIX):]}: {b}" for t, b in rows)


def success_rates(c):
    """Growth Engine: share of tasks that improved their metric, per kind of task."""
    try:
        import growth_engine
        return growth_engine.learned(c)
    except Exception:
        return {}


def ai_allowed(store):
    try:
        from corporate import core, workshop
        with store.open() as db:
            return workshop.enabled(core.config(db))
    except Exception:
        return False


def ai_tasks_today(store, now=None):
    now = now or datetime.now(timezone.utc)
    try:
        with store.open() as db:
            return db.execute("SELECT COUNT(*) FROM tasks WHERE mode='assisted' AND title LIKE 'V2 AI ·%' AND substr(created,1,10)=?",
                              (now.strftime("%Y-%m-%d"),)).fetchone()[0]
    except Exception:
        return DAILY_AI_TASKS
