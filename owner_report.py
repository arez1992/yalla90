"""The managers' daily report and urgent alerts, sent privately to the owner by the YALLA90 bot.

* Daily at 09:00 Baghdad (06:00 UTC): yesterday's numbers next to the day before, the managers' open problems and
  the company score. Real counts only; a number that does not exist is shown as "—", never 0.
* Urgent: a new critical manager signal is sent as soon as the managers see it (at most URGENT_MAX a day).
* Only totals and the managers' own problem titles leave the site: no e-mail, name or other personal data.
* Recipient: the owner's own Telegram account (the Mini App account linked to ADMIN_EMAIL), never a group or channel.
"""
import json
import sqlite3
from datetime import timedelta, timezone

SEND_HOUR_UTC = 6               # 09:00 Baghdad
URGENT_MAX = 10
MAX_TRIES = 3
DASH = "—"
LEVEL = {"critical": "🔴", "warn": "🟠"}


def owner_chat(c, admin_email):
    try:
        row = c.execute("SELECT t.tg_id FROM tg_accounts t JOIN users u ON u.id=t.user_id WHERE lower(u.email)=lower(?)",
                        (admin_email or "",)).fetchone()
        if not row:
            row = c.execute("SELECT t.tg_id FROM tg_accounts t JOIN users u ON u.id=t.user_id WHERE u.is_admin=1 "
                            "ORDER BY u.id LIMIT 1").fetchone()
        return row[0] if row else None
    except sqlite3.Error:
        return None


def _one(c, sql, args=()):
    """A single number, or None when the table or the data does not exist."""
    try:
        r = c.execute(sql, args).fetchone()
        return r[0] if r and r[0] is not None else None
    except sqlite3.Error:
        return None


def _n(v, money=False):
    if v is None:
        return DASH
    return f"${v:,.2f}" if money else f"{int(v):,}"


def _delta(a, b):
    if a is None or b is None:
        return ""
    if b == 0:
        return " (▲)" if a > 0 else ""
    p = round((a - b) * 100 / b)
    return f" ({'▲' if p > 0 else '▼' if p < 0 else '='}{abs(p)}%)" if p else " (=)"


def numbers(c, day):
    """The site's numbers for one UTC day (YYYY-MM-DD)."""
    paid = _one(c, "SELECT COUNT(*) FROM payments WHERE credited=1 AND substr(updated,1,10)=?", (day,))
    return {
        "visits": _one(c, "SELECT COUNT(*) FROM visit_quality WHERE day=? AND js=1", (day,)),
        "raw": _one(c, "SELECT COUNT(*) FROM visits WHERE day=?", (day,)),
        "signups": _one(c, "SELECT COUNT(*) FROM users WHERE substr(created,1,10)=?", (day,)),
        "premium": paid,
        "revenue": _one(c, "SELECT COALESCE(SUM(amount),0) FROM payments WHERE credited=1 AND substr(updated,1,10)=?", (day,))
        if paid is not None else None,
        "miniapp": _one(c, "SELECT COUNT(*) FROM tg_opens WHERE day=?", (day,)),
        "posts": _one(c, "SELECT COUNT(*) FROM tg_posts WHERE substr(sent,1,10)=?", (day,)),
        "members": _one(c, "SELECT members FROM tg_channel WHERE day<=? ORDER BY day DESC LIMIT 1", (day,)),
    }


def accuracy(c, day):
    """Yesterday's main-tip hit rate from the track record (settled, pre-kick-off predictions only)."""
    try:
        import track_record
        rows = c.execute(f"SELECT {','.join(track_record.COLS)} FROM track_record WHERE substr(kickoff,1,10)=?", (day,)).fetchall()
    except (sqlite3.Error, ImportError):
        return None
    hits = n = 0
    for r in rows:
        ev = track_record.evaluate(dict(zip(track_record.COLS, r)))
        if "main" in ev:
            n += 1
            hits += ev["main"]
    return (hits, n) if n else None


def managers(store, now):
    """Open problems and the latest company score from Managers V2."""
    out = {"signals": [], "score": None, "pending": None}
    if store is None:
        return out
    try:
        with store.open() as db:
            out["signals"] = [dict(r) for r in db.execute(
                "SELECT role,level,title FROM mgr_signals WHERE resolved IS NULL AND level IN ('critical','warn') "
                "ORDER BY CASE level WHEN 'critical' THEN 0 ELSE 1 END, last_seen DESC")]
            sc = [r[0] for r in db.execute("SELECT score FROM mgr_scores WHERE day=(SELECT MAX(day) FROM mgr_scores)")]
            out["score"] = round(sum(sc) / len(sc)) if sc else None
            out["pending"] = _one(db, "SELECT COUNT(*) FROM approvals WHERE status='pending' AND expires>?",
                                  (now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),))
    except Exception:
        pass
    return out


def adsense(c):
    """The owner's AdSense numbers (yesterday and this month) from the existing Growth connection, or a reason."""
    try:
        import growth
        a = growth.adsense(c)
    except Exception:
        return {"state": "error"}
    if not a.get("connected"):
        return {"state": "off"}
    if a.get("error") or not a.get("periods"):
        return {"state": "error"}
    return {"state": "ok", **a["periods"]}


def _money(v, cur):
    if v is None:
        return DASH
    return f"${v:,.2f}" if cur in (None, "USD") else f"{v:,.2f} {cur}"


def adsense_lines(c):
    a = adsense(c)
    if a["state"] == "off":
        return [f"• AdSense: {DASH} (Google بە ئەدمین ← گەشە نەبەستراوە)"]
    if a["state"] == "error":
        return [f"• AdSense: {DASH} (ئێستا وەرنەگیرا لە Google)"]
    y, m = a.get("yesterday") or {}, a.get("last_30_days") or {}
    cur = y.get("currency") or m.get("currency")
    return [f"• AdSense دوێنێ: {_money(y.get('earnings'), cur)} · کلیک {_n(y.get('clicks'))} · RPM {_money(y.get('rpm'), cur)}",
            f"• AdSense ٣٠ ڕۆژی ڕابردوو: {_money(m.get('earnings'), cur)}"]


def daily_text(c, store, now):
    y = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    b = (now - timedelta(days=2)).strftime("%Y-%m-%d")
    a, p = numbers(c, y), numbers(c, b)
    acc = accuracy(c, y)
    m = managers(store, now)
    crit = [s for s in m["signals"] if s["level"] == "critical"]
    warn = [s for s in m["signals"] if s["level"] == "warn"]
    lines = [f"📊 ڕاپۆرتی ڕۆژانەی بەڕێوبەرەکان · {y}", ""]
    lines += ["🌐 سایت",
              f"• سەردانکەری ڕاستەقینە: {_n(a['visits'])}{_delta(a['visits'], p['visits'])} · لەگەڵ ڕۆبۆت: {_n(a['raw'])}",
              f"• خۆتۆمارکردنی نوێ: {_n(a['signups'])}{_delta(a['signups'], p['signups'])}",
              ""]
    month = y[:7]                       # the month of the day reported (on the 1st: last month, not an empty new one)
    pm = _one(c, "SELECT COALESCE(SUM(amount),0) FROM payments WHERE credited=1 AND substr(updated,1,7)=?", (month,))
    lines += ["💰 داهات",
              f"• Premium دوێنێ: {_n(a['premium'])} کڕین · {_n(a['revenue'], money=True)}",
              f"• Premium ئەم مانگە ({month}): {_n(pm, money=True)}",
              *adsense_lines(c), ""]
    growth = (a["members"] - p["members"]) if a["members"] is not None and p["members"] is not None else None
    lines += ["✈️ تەلەگرام",
              f"• بەشداربووانی چەناڵ: {_n(a['members'])}" + (f" ({growth:+d})" if growth is not None else ""),
              f"• پۆستی بڵاوکراوە: {_n(a['posts'])}",
              f"• بەکارهێنەری Mini App: {_n(a['miniapp'])}{_delta(a['miniapp'], p['miniapp'])}", ""]
    lines += ["🎯 پێشبینی",
              (f"• پێشنیاری سەرەکی: {acc[0]}/{acc[1]} ڕاست ({round(acc[0] * 100 / acc[1])}%)" if acc else f"• پێشنیاری سەرەکی: {DASH}"), ""]
    lines += [f"🧠 بەڕێوبەرەکان · نمرەی کۆمپانیا: {m['score'] if m['score'] is not None else DASH}/100"]
    if not m["signals"]:
        lines.append("✅ هیچ کێشەیەکی کراوە نییە.")
    else:
        lines.append(f"کێشە کراوەکان: {len(crit)} 🔴 گرنگ · {len(warn)} 🟠 ئاگاداری")
        for s in (crit + warn)[:6]:
            lines.append(f"{LEVEL[s['level']]} {s['role']}: {s['title']}")
        if len(m["signals"]) > 6:
            lines.append(f"… و {len(m['signals']) - 6} ی تر لە ئەدمین.")
    if m["pending"]:
        lines.append(f"📝 {m['pending']} کار چاوەڕێی ڕەزامەندی تۆن.")
    return "\n".join(lines)[:3900]


def urgent_text(s):
    return (f"🚨 ئاگاداریی خێرا · {s['role']}\n{s['title']}\n\n{str(s.get('detail') or '')[:600]}")[:1500]


def _button(origin):
    return {"inline_keyboard": [[{"text": "🛠 کردنەوەی ئەدمین", "url": f"{origin}/admin"}]]}


def _state(c):
    try:
        row = c.execute("SELECT value FROM settings WHERE key='owner_report'").fetchone()
        return json.loads(row[0]) if row else {}
    except (sqlite3.Error, ValueError):
        return {}


def _save(c, st):
    c.execute("INSERT INTO settings VALUES('owner_report',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
              (json.dumps(st),))
    c.commit()


def send(c, admin_email, text, origin, call):
    chat = owner_chat(c, admin_email)
    if not chat:
        raise LookupError("owner_not_linked")
    return call("sendMessage", {"chat_id": chat, "text": text, "disable_web_page_preview": True,
                                "reply_markup": _button(origin)})


def daily(c, store, now, admin_email, origin, call, force=False):
    """Send the daily report once a day after 09:00 Baghdad. Returns the saved state."""
    now = now.astimezone(timezone.utc)
    st = _state(c)
    day = now.strftime("%Y-%m-%d")
    if not force:
        if now.hour < SEND_HOUR_UTC or st.get("sent") == day:
            return st
        if st.get("day") == day and st.get("tries", 0) >= MAX_TRIES:
            return st
    tries = (st.get("tries", 0) if st.get("day") == day else 0) + 1
    st.update(day=day, tries=tries, at=now.isoformat())
    try:
        send(c, admin_email, daily_text(c, store, now), origin, call)
        st["sent"], st["error"] = day, None
    except LookupError:
        st["error"] = "owner_not_linked"
    except Exception as e:
        st["error"] = type(e).__name__
    _save(c, st)
    return st


def urgent(c, alerts, now, admin_email, origin, call):
    """New critical manager signals, sent at once (capped per day)."""
    crit = [s for s in alerts or [] if s.get("level") == "critical"]
    if not crit:
        return 0
    st = _state(c)
    day = now.astimezone(timezone.utc).strftime("%Y-%m-%d")
    used = st.get("urgent", 0) if st.get("urgent_day") == day else 0
    sent = 0
    for s in crit:
        if used >= URGENT_MAX:
            break
        try:
            send(c, admin_email, urgent_text(s), origin, call)
            used += 1
            sent += 1
        except Exception:
            break
    st.update(urgent_day=day, urgent=used)
    _save(c, st)
    return sent
