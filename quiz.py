"""Football Quiz: daily challenge, classic and topic quizzes, XP, levels, achievements, leaderboard and rewards.

Questions are generated from verified data (history_data.json, taken from Wikipedia's lists) so no question is
invented and no paid AI is needed. Answers never leave the server before the player answers; the timer runs on
the server; XP has daily limits; rewards go through the owner's reward policy and its monthly cap."""
import datetime as dt
import hashlib
import json
import random
import secrets
from collections import Counter
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

import history

HERE = Path(__file__).parent
COPY = json.loads((HERE / "langpacks" / "quiz.json").read_text(encoding="utf-8"))
ZONE = ZoneInfo("Asia/Baghdad")
N_QUESTIONS = 10
SECONDS = 20                 # per question, checked on the server
GRACE = 2.5                  # network allowance
FAST = 5.0                   # answers within this many seconds earn the speed bonus
XP = {"easy": 10, "medium": 20, "hard": 30}
FAST_BONUS = 5
DAILY_CAP = 400              # XP per day
COUNTED_PER_DAY = 3          # quizzes per day that earn XP besides the daily challenge
STREAK_STEP, STREAK_MAX = 5, 50
STARTS_PER_DAY = 40
BOT_SECONDS, BOT_LIMIT = 0.8, 5      # 5+ answers under 0.8 s in one quiz -> no XP, flagged
LEVELS = ((0, "Football Rookie"), (500, "Football Fan"), (2000, "Football Expert"), (5000, "Football Master"),
          (10000, "Football Legend"), (25000, "Football GOAT"))
MONTHLY_MIN_DAILIES, MONTHLY_MIN_XP, MONTHLY_DAYS = 20, 2000, 7
LEGEND_XP, LEGEND_DAYS = 10000, 7
MODES = ("daily", "classic", "world-cup", "champions-league", "euro", "premier-league", "ballon-dor", "friend")
TOPIC_OF = {"world-cup": "wc", "champions-league": "ucl", "euro": "euro", "premier-league": "pl", "ballon-dor": "bd"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS quiz_sessions (
 id TEXT PRIMARY KEY, user_id INT NOT NULL, account_created TEXT NOT NULL, mode TEXT NOT NULL, day TEXT NOT NULL,
 created TEXT NOT NULL, questions TEXT NOT NULL, idx INT NOT NULL DEFAULT 0, served_at TEXT, answers TEXT NOT NULL DEFAULT '[]',
 counted INT NOT NULL, ref TEXT, done INT NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS quiz_sessions_user ON quiz_sessions(user_id, day);
CREATE TABLE IF NOT EXISTS quiz_results (
 session TEXT PRIMARY KEY, user_id INT NOT NULL, account_created TEXT NOT NULL, mode TEXT NOT NULL, day TEXT NOT NULL,
 correct INT NOT NULL, total INT NOT NULL, fast INT NOT NULL, xp INT NOT NULL, flagged INT NOT NULL DEFAULT 0, finished TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS quiz_results_user ON quiz_results(user_id, account_created, day);
CREATE INDEX IF NOT EXISTS quiz_results_day ON quiz_results(day);
CREATE TABLE IF NOT EXISTS quiz_reward_ledger (
 kind TEXT NOT NULL, key TEXT NOT NULL, user_id INT NOT NULL, account_created TEXT NOT NULL, days INT NOT NULL,
 prior TEXT, until TEXT NOT NULL, granted TEXT NOT NULL, PRIMARY KEY(kind, key, user_id, account_created));
"""
_READY = []


def migrate(c):
    if not _READY:
        c.executescript(SCHEMA)
        _READY.append(True)


def tr(lang, key, **kw):
    pack = COPY.get("ku" if lang == "ckb" else lang) or COPY["en"]
    text = pack.get(key) or COPY["en"][key]
    for k, v in kw.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def prefix(lang):
    return "" if lang == "en" else f"/lang/{lang}"


def day_of(now):
    return now.astimezone(ZONE).strftime("%Y-%m-%d")


# ---------------------------------------------------------------- question bank (built once from verified data)
def _diff_year(y, easy, hard):
    y = int(str(y)[:4])
    return "easy" if y >= easy else "hard" if y < hard else "medium"


def _bank():
    q = {}
    D = history.DATA
    wc, eu = history.finals("world-cup"), history.finals("euro")
    ucl, pl, bd = history.finals("champions-league"), history.finals("premier-league"), D["ballon-dor"]
    nations = sorted({f[k] for f in wc + eu for k in ("winner", "runner")})
    hosts = sorted({f["host"] for f in wc})
    clubs_ucl = sorted({f[k] for f in ucl for k in ("winner", "runner")})
    cities = sorted({f["host"] for f in ucl})
    clubs_pl = sorted({f[k] for f in pl for k in ("winner", "runner")})
    players = sorted({b["name"] for b in bd})
    clubs_bd = sorted({b["club"] for b in bd})

    def add(qid, t, args, ans, kind, pool, diff, topic):
        q[qid] = {"id": qid, "t": t, "args": args, "ans": ans, "kind": kind, "pool": pool, "diff": diff, "topic": topic}

    for f in wc:
        add(f"wc_win:{f['year']}", "t_wc_win", {"year": f["year"]}, f["winner"], "nation", nations, _diff_year(f["year"], 1990, 1970), "wc")
        add(f"wc_host:{f['year']}", "t_wc_host", {"year": f["year"]}, f["host"], "text", hosts, _diff_year(f["year"], 1994, 1974), "wc")
        add(f"wc_run:{f['year']}", "t_wc_run", {"year": f["year"]}, f["runner"], "nation", nations, "medium" if int(f["year"]) >= 1998 else "hard", "wc")
    titles = Counter(("Germany" if f["winner"] == "West Germany" else f["winner"]) for f in wc)
    for nation, n in titles.items():
        add(f"wc_count:{nation}", "t_wc_count", {"nation": nation}, n, "num", None, "medium" if n >= 4 else "hard", "wc")
    for f in eu:
        add(f"euro_win:{f['year']}", "t_euro_win", {"year": f["year"]}, f["winner"], "nation", nations, _diff_year(f["year"], 2004, 1984), "euro")
    for f in ucl:
        add(f"ucl_win:{f['year']}", "t_ucl_win", {"season": f["year"]}, f["winner"], "text", clubs_ucl, _diff_year(f["year"], 2012, 1990), "ucl")
        if int(f["year"][:4]) >= 1990:
            add(f"ucl_city:{f['year']}", "t_ucl_city", {"season": f["year"]}, f["host"], "text", cities, "hard", "ucl")
    add("ucl_most", "t_most_ucl", {}, history.most_titles("champions-league")[0][0], "text", clubs_ucl, "easy", "ucl")
    for f in pl:
        add(f"pl_win:{f['year']}", "t_pl_win", {"season": f["year"]}, f["winner"], "text", clubs_pl, _diff_year(f["year"], 2014, 2000), "pl")
    for b in bd:
        add(f"bd_win:{b['year']}", "t_bd_win", {"year": b["year"]}, b["name"], "text", players, _diff_year(b["year"], 2008, 1985), "bd")
        if int(b["year"]) >= 1990:
            add(f"bd_club:{b['year']}", "t_bd_club", {"year": b["year"], "player": b["name"]}, b["club"], "text", clubs_bd, "hard", "bd")
    return q


BANK = _bank()


def options(qd, rng):
    """Four choices including the right one, deterministic for a given rng."""
    ans = qd["ans"]
    if qd["kind"] == "num":
        pool = sorted({v for v in range(max(1, ans - 3), ans + 4) if v != ans})
    else:
        pool = [v for v in qd["pool"] if v != ans and not (qd["kind"] == "nation" and {v, ans} == {"Germany", "West Germany"})]
    opts = rng.sample(pool, 3) + [ans]
    rng.shuffle(opts)
    return opts


def show(lang, qd, value):
    if qd["kind"] == "nation":
        return history.team(lang, "world-cup", value)
    return str(value)


def text(lang, qd):
    args = dict(qd["args"])
    if "nation" in args:
        args["nation"] = history.nation(lang, args["nation"])
    return tr(lang, qd["t"], **args)


def pick(mode, seed, n=N_QUESTIONS):
    """Question ids for a quiz: a fixed easy/medium/hard mix."""
    rng = random.Random(seed)
    topic = TOPIC_OF.get(mode)
    pool = [q for q in BANK.values() if not topic or q["topic"] == topic]
    want = {"easy": 3, "medium": 4, "hard": 3}
    out = []
    for diff, k in want.items():
        group = [q["id"] for q in pool if q["diff"] == diff]
        out += rng.sample(group, min(k, len(group)))
    rest = [q["id"] for q in pool if q["id"] not in out]
    out += rng.sample(rest, max(0, min(n - len(out), len(rest))))
    rng.shuffle(out)
    return out[:n]


# ---------------------------------------------------------------- sessions
class QuizError(Exception):
    def __init__(self, status, detail):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _iso(t):
    return t.isoformat()


def _parse(s):
    return dt.datetime.fromisoformat(s) if s else None


def _account(user):
    return user["id"], user["created"]


def _earned_today(c, account, day):
    row = c.execute("""SELECT COALESCE(SUM(xp),0), COALESCE(SUM(CASE WHEN mode!='daily' AND xp>0 THEN 1 ELSE 0 END),0)
                       FROM quiz_results WHERE user_id=? AND account_created=? AND day=?""", (*account, day)).fetchone()
    return row[0], row[1]


def start(c, user, mode, now, ref=None):
    migrate(c)
    if mode not in MODES:
        raise QuizError(400, "unknown mode")
    account, day = _account(user), day_of(now)
    started = c.execute("SELECT COUNT(*) FROM quiz_sessions WHERE user_id=? AND account_created=? AND day=?", (*account, day)).fetchone()[0]
    if started >= STARTS_PER_DAY:
        raise QuizError(429, "too many quizzes today")
    if mode == "daily":
        if c.execute("SELECT 1 FROM quiz_results WHERE user_id=? AND account_created=? AND day=? AND mode='daily'", (*account, day)).fetchone():
            raise QuizError(409, "daily_done")
        open_ = c.execute("SELECT id FROM quiz_sessions WHERE user_id=? AND account_created=? AND day=? AND mode='daily' AND done=0",
                          (*account, day)).fetchone()
        if open_:      # resume: the daily challenge can not be restarted for new questions
            return open_[0]
        ids, seed = pick("daily", "daily:" + day), "daily:" + day
    elif mode == "friend":
        row = c.execute("SELECT questions FROM quiz_sessions WHERE id=? AND done=1 AND mode!='daily'", (ref or "",)).fetchone()
        if not row:
            raise QuizError(404, "challenge not found")
        stored = json.loads(row[0])
        ids, seed = [x["id"] for x in stored], ref
    else:
        seed = secrets.token_hex(8)
        ids = pick(mode, seed)
    rng = random.Random(seed or secrets.token_hex(8))
    questions = [{"id": qid, "opts": options(BANK[qid], rng)} for qid in ids if qid in BANK]
    xp_today, counted_today = _earned_today(c, account, day)
    counted = int(xp_today < DAILY_CAP and (mode == "daily" or counted_today < COUNTED_PER_DAY))
    if mode == "friend":       # a challenge earns XP once, and never for replaying your own questions
        owner = c.execute("SELECT user_id, account_created FROM quiz_sessions WHERE id=?", (ref,)).fetchone()
        again = c.execute("SELECT 1 FROM quiz_sessions WHERE user_id=? AND account_created=? AND ref=?", (*account, ref)).fetchone()
        if tuple(owner) == account or again:
            counted = 0
    sid = secrets.token_urlsafe(12)
    c.execute("UPDATE quiz_sessions SET done=2 WHERE user_id=? AND account_created=? AND done=0 AND mode!='daily'", account)
    c.execute("INSERT INTO quiz_sessions(id,user_id,account_created,mode,day,created,questions,counted,ref) VALUES(?,?,?,?,?,?,?,?,?)",
              (sid, *account, mode, day, _iso(now), json.dumps(questions), counted, ref if mode == "friend" else None))
    return sid


def _session(c, user, sid):
    row = c.execute("SELECT * FROM quiz_sessions WHERE id=? AND user_id=? AND account_created=?", (sid, *_account(user))).fetchone()
    if not row:
        raise QuizError(404, "quiz not found")
    return row


def serve(c, user, sid, lang, now):
    """The current question (without its answer); starts its timer."""
    s = _session(c, user, sid)
    qs = json.loads(s["questions"])
    if s["done"] or s["idx"] >= len(qs):
        raise QuizError(409, "quiz finished")
    if not s["served_at"]:
        c.execute("UPDATE quiz_sessions SET served_at=? WHERE id=?", (_iso(now), sid))
        served = now
    else:
        served = _parse(s["served_at"])
    cur = qs[s["idx"]]
    qd = BANK[cur["id"]]
    left = max(0, SECONDS - (now - served).total_seconds())
    return {"sid": sid, "mode": s["mode"], "i": s["idx"], "n": len(qs), "text": text(lang, qd), "diff": qd["diff"],
            "options": [show(lang, qd, v) for v in cur["opts"]], "seconds": SECONDS, "left": round(left, 1),
            "practice": not s["counted"]}


def answer(c, user, sid, i, choice, lang, now):
    s = _session(c, user, sid)
    qs = json.loads(s["questions"])
    if s["done"] or i != s["idx"] or not s["served_at"]:
        raise QuizError(409, "out of order")
    cur = qs[i]
    qd = BANK[cur["id"]]
    elapsed = (now - _parse(s["served_at"])).total_seconds()
    timeout = elapsed > SECONDS + GRACE
    right = cur["opts"].index(qd["ans"])
    ok = (not timeout) and isinstance(choice, int) and choice == right
    answers = json.loads(s["answers"])
    answers.append({"ok": ok, "t": round(elapsed, 2), "diff": qd["diff"]})
    nxt = i + 1
    moved = c.execute("UPDATE quiz_sessions SET idx=?, served_at=NULL, answers=? WHERE id=? AND idx=? AND done=0",
                      (nxt, json.dumps(answers), sid, i)).rowcount
    if not moved:                              # a second answer to the same question
        raise QuizError(409, "out of order")
    out = {"correct": ok, "timeout": timeout, "answer": right, "answer_text": show(lang, qd, qd["ans"])}
    if nxt >= len(qs):
        out["result"] = finish(c, user, s, answers, now)
    return out


def streak(c, account, day):
    days = {r[0] for r in c.execute("SELECT day FROM quiz_results WHERE user_id=? AND account_created=? AND mode='daily'", account)}
    n, d = 0, dt.date.fromisoformat(day)
    if day not in days:
        d -= dt.timedelta(days=1)
    while d.isoformat() in days:
        n += 1
        d -= dt.timedelta(days=1)
    return n


def finish(c, user, s, answers, now):
    account, day = _account(user), s["day"]
    correct = sum(a["ok"] for a in answers)
    fast = sum(a["ok"] and a["t"] <= FAST for a in answers)
    flagged = int(sum(a["t"] < BOT_SECONDS for a in answers) >= BOT_LIMIT)
    xp = sum(XP[a["diff"]] + (FAST_BONUS if a["t"] <= FAST else 0) for a in answers if a["ok"])
    bonus = 0
    if s["mode"] == "daily":
        bonus = min(STREAK_STEP * (streak(c, account, day) + 1), STREAK_MAX)
    earned = 0
    if s["counted"] and not flagged:
        xp_today, _ = _earned_today(c, account, day)
        earned = max(0, min(xp + bonus, DAILY_CAP - xp_today))
    c.execute("UPDATE quiz_sessions SET done=1 WHERE id=?", (s["id"],))
    c.execute("INSERT OR IGNORE INTO quiz_results VALUES(?,?,?,?,?,?,?,?,?,?,?)",
              (s["id"], *account, s["mode"], day, correct, len(answers), fast, earned, flagged, _iso(now)))
    rewards(c, now, account)
    ref = None
    if s["ref"]:
        r = c.execute("SELECT correct,total FROM quiz_results WHERE session=?", (s["ref"],)).fetchone()
        ref = {"correct": r[0], "total": r[1]} if r else None
    return {"correct": correct, "total": len(answers), "xp": earned, "practice": not s["counted"] or flagged,
            "streak": streak(c, account, day) if s["mode"] == "daily" else None, "ref": ref,
            "share": s["id"] if s["mode"] not in ("daily",) else None}


# ---------------------------------------------------------------- profile, levels, achievements, leaderboard
def level(xp):
    lv = sum(xp >= start for start, _ in LEVELS)
    nxt = LEVELS[lv][0] if lv < len(LEVELS) else None
    return lv, LEVELS[lv - 1][1], nxt


def stats(c, user, now):
    migrate(c)
    account, day = _account(user), day_of(now)
    row = c.execute("""SELECT COALESCE(SUM(xp),0), COUNT(*), COALESCE(SUM(correct),0), COALESCE(SUM(total),0), COALESCE(SUM(fast),0),
                       COALESCE(SUM(mode='daily' AND correct=total AND total=10),0)
                       FROM quiz_results WHERE user_id=? AND account_created=? AND flagged=0""", account).fetchone()
    xp, played, correct, total, fast, perfect = row
    lv, title, nxt = level(xp)
    st = streak(c, account, day)
    best = 0
    days = sorted({r[0] for r in c.execute("SELECT day FROM quiz_results WHERE user_id=? AND account_created=? AND mode='daily'", account)})
    run, prev = 0, None
    for d in days:
        cur = dt.date.fromisoformat(d)
        run = run + 1 if prev and cur - prev == dt.timedelta(days=1) else 1
        best, prev = max(best, run), cur
    champs = c.execute("SELECT COUNT(*) FROM quiz_reward_ledger WHERE kind='month' AND user_id=? AND account_created=?", account).fetchone()[0]
    ach = [k for k, ok in (("a_first", played > 0), ("a_perfect", perfect > 0), ("a_fire", best >= 7), ("a_historian", correct >= 500),
                          ("a_speed", fast >= 50), ("a_veteran", played >= 100), ("a_champion", champs > 0)) if ok]
    rank = None
    if xp > 0:
        rank = 1 + c.execute("""SELECT COUNT(*) FROM (SELECT SUM(xp) s FROM quiz_results WHERE flagged=0
                               GROUP BY user_id, account_created HAVING s>?)""", (xp,)).fetchone()[0]
    xp_today, counted = _earned_today(c, account, day)
    daily_done = bool(c.execute("SELECT 1 FROM quiz_results WHERE user_id=? AND account_created=? AND day=? AND mode='daily'", (*account, day)).fetchone())
    return {"xp": xp, "level": lv, "level_title": title, "next_level": nxt, "played": played, "correct": correct,
            "accuracy": round(correct * 100 / total) if total else None, "streak": st, "best_streak": best, "rank": rank,
            "achievements": ach, "xp_today": xp_today, "xp_cap": DAILY_CAP, "counted_today": counted, "daily_done": daily_done,
            "champion": champs}


def _since(period, now):
    local = now.astimezone(ZONE)
    if period == "week":
        start = (local - dt.timedelta(days=local.weekday())).date()
    elif period == "month":
        start = local.date().replace(day=1)
    else:
        return None
    return start.isoformat()


def leaderboard(c, period, now, limit=20):
    migrate(c)
    since = _since(period, now)
    where, args = ("AND r.day>=?", (since,)) if since else ("", ())
    has_identity = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='fan_profile_identity'").fetchone()
    ident = ("p.username, p.public, p.avatar", "LEFT JOIN fan_profile_identity p ON p.user_id=r.user_id AND p.account_created=r.account_created") \
        if has_identity else ("NULL username, 0 public, NULL avatar", "")
    rows = c.execute(f"""SELECT r.user_id, r.account_created, SUM(r.xp) xp, SUM(r.correct) c, {ident[0]} FROM quiz_results r
                         {ident[1]} WHERE r.flagged=0 {where} GROUP BY r.user_id, r.account_created HAVING xp>0
                         ORDER BY xp DESC, c DESC LIMIT ?""", (*args, limit)).fetchall()
    out = []
    for i, r in enumerate(rows, 1):
        public = bool(r["public"]) and r["username"]
        tag = hashlib.sha256(f"{r['user_id']}:{r['account_created']}".encode()).hexdigest()[:4].upper()
        out.append({"rank": i, "name": r["username"] if public else None, "tag": None if public else tag, "xp": r["xp"],
                    "level": level(r["xp"])[0] if not since else None, "avatar": r["avatar"] if public else None})
    return out


def public_stats(c, user_id, created):
    migrate(c)
    xp = c.execute("SELECT COALESCE(SUM(xp),0) FROM quiz_results WHERE user_id=? AND account_created=? AND flagged=0",
                   (user_id, created)).fetchone()[0]
    lv, title, _ = level(xp)
    return {"xp": xp, "level": lv, "level_title": title}


# ---------------------------------------------------------------- rewards (owner switch + shared monthly cap)
def _grant(c, kind, key, account, days, now):
    import archive_policy
    if c.execute("SELECT 1 FROM quiz_reward_ledger WHERE kind=? AND key=? AND user_id=? AND account_created=?", (kind, key, *account)).fetchone():
        return False
    row = c.execute("SELECT premium_until FROM users WHERE id=? AND created=?", account).fetchone()
    if not row:
        return False
    prior = row[0]
    until = (max(now, archive_policy.instant(prior) or now) + dt.timedelta(days=days)).isoformat()
    c.execute("UPDATE users SET premium_until=? WHERE id=? AND created=?", (until, *account))
    c.execute("INSERT INTO quiz_reward_ledger VALUES(?,?,?,?,?,?,?,?)", (kind, key, *account, days, prior, until, _iso(now)))
    return True


def rewards(c, now, account=None):
    """Legend milestone for this player, and the champion of the last closed month (once, idempotent)."""
    import rewards_policy
    if account:
        xp = c.execute("SELECT COALESCE(SUM(xp),0) FROM quiz_results WHERE user_id=? AND account_created=? AND flagged=0", account).fetchone()[0]
        if xp >= LEGEND_XP and rewards_policy.allow(c, "quiz", LEGEND_DAYS, now):
            _grant(c, "legend", "legend", account, LEGEND_DAYS, now)
    local = now.astimezone(ZONE)
    first = local.date().replace(day=1)
    if local - dt.datetime.combine(first, dt.time(), ZONE) < dt.timedelta(hours=12):
        return                                   # let late results settle
    prev_end = first
    prev_start = (first - dt.timedelta(days=1)).replace(day=1)
    key = prev_start.strftime("%Y-%m")
    if c.execute("SELECT 1 FROM quiz_reward_ledger WHERE kind='month' AND key=?", (key,)).fetchone():
        return
    rows = c.execute("""SELECT user_id, account_created, SUM(xp) xp, SUM(mode='daily') dailies FROM quiz_results
                        WHERE flagged=0 AND day>=? AND day<? GROUP BY user_id, account_created ORDER BY xp DESC LIMIT 2""",
                     (prev_start.isoformat(), prev_end.isoformat())).fetchall()
    if not rows:
        return
    top = rows[0]
    if len(rows) > 1 and rows[1][2] == top[2]:
        return                                   # a tie gets no automatic reward
    if top[2] >= MONTHLY_MIN_XP and top[3] >= MONTHLY_MIN_DAILIES and rewards_policy.allow(c, "quiz", MONTHLY_DAYS, now):
        _grant(c, "month", key, (top[0], top[1]), MONTHLY_DAYS, now)


def days_granted(c, since):
    try:
        return c.execute("SELECT COALESCE(SUM(days),0) FROM quiz_reward_ledger WHERE granted>?", (since,)).fetchone()[0] or 0
    except Exception:
        return 0


# ---------------------------------------------------------------- page
CSS = """
.qz{display:grid;gap:16px;margin-top:6px}
.qz-hero{background:#111512;color:#fff;border-radius:22px;padding:22px 18px;position:relative;overflow:hidden;text-align:center}
.qz-hero:after{content:"";position:absolute;inset:auto -30% -60% -30%;height:120%;background:radial-gradient(closest-side,#c6ff3d22,transparent);pointer-events:none}
.qz-hero svg{width:40px;height:40px;color:#c6ff3d}.qz-hero>b{display:block;color:#c6ff3d;font-size:26px;font-weight:900}
.qz-hero h1{margin:4px 0;font-size:clamp(22px,6vw,30px);color:#fff}.qz-hero p{margin:0;color:#ffffffb3;font-size:14px}
.qz-me{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:14px;position:relative;z-index:1}
.qz-me div{background:#ffffff14;border-radius:14px;padding:10px 6px}.qz-me b{display:block;font-size:20px;color:#fff}.qz-me span{font-size:12px;color:#ffffffb3}
.qz-lv{margin-top:10px;position:relative;z-index:1;font-size:13px;color:#ffffffcc}.qz-bar{height:6px;border-radius:9px;background:#ffffff22;margin-top:6px;overflow:hidden}
.qz-bar i{display:block;height:100%;background:#c6ff3d;border-radius:9px}
.qz-card{background:var(--sf);border:1px solid var(--line);border-radius:18px;padding:16px}
.qz-card h2{margin:0 0 12px;font-size:17px}
.qz-daily{display:grid;gap:10px}.qz-daily small{color:var(--mute)}
.qz-go{display:block;width:100%;min-height:50px;border-radius:14px;background:var(--acc,#1f7a4c);color:#fff;font-weight:800;font-size:16px}
.qz-go[disabled]{opacity:.55}
.qz-modes{display:grid;grid-template-columns:1fr 1fr;gap:10px}@media(min-width:760px){.qz-modes{grid-template-columns:repeat(3,1fr)}}
.qz-modes button{display:grid;gap:4px;justify-items:center;padding:14px 8px;border:1px solid var(--line);border-radius:16px;background:var(--sf2);color:inherit;font:inherit;text-align:center}
.qz-modes i{font-style:normal;font-size:24px}.qz-modes b{font-size:14px}.qz-modes small{color:var(--mute);font-size:11.5px}
.qz-tabs{display:flex;gap:6px;background:var(--sf2);border-radius:999px;padding:4px;margin-bottom:10px}
.qz-tabs button{flex:1;min-height:36px;border-radius:999px;font-weight:700;font-size:13px;color:var(--mute)}
.qz-tabs button[aria-pressed=true]{background:var(--sf);color:var(--ink);box-shadow:0 1px 4px #0002}
.qz-lb{list-style:none;margin:0;padding:0}.qz-lb li{display:grid;grid-template-columns:30px 1fr auto;gap:10px;align-items:center;padding:9px 0;border-bottom:1px solid var(--line)}
.qz-lb li:last-child{border:0}.qz-lb i{font-style:normal;text-align:center;font-weight:800}.qz-lb b{font-variant-numeric:tabular-nums}
.qz-ach{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.qz-ach div{border:1px solid var(--line);border-radius:14px;padding:10px 6px;text-align:center;font-size:12px;opacity:.45}
.qz-ach div.on{opacity:1;border-color:var(--acc,#1f7a4c)}.qz-ach i{display:block;font-style:normal;font-size:22px}
.qz-levels{list-style:none;margin:0;padding:0}.qz-levels li{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid var(--line);font-size:14px}
.qz-levels li:last-child{border:0}.qz-levels li.on{font-weight:800;color:var(--acc,#1f7a4c)}
.qz-rules{margin:0;padding-inline-start:20px;display:grid;gap:6px;line-height:1.5;font-size:14px}
.qz-note{color:var(--mute);font-size:12px;margin:8px 0 0}
.qz-play{position:fixed;inset:0;z-index:80;background:#0c100d;color:#fff;display:flex;flex-direction:column;padding:18px;overflow:auto}
.qz-play[hidden]{display:none}.qz-top{display:flex;justify-content:space-between;align-items:center;font-size:13px;color:#ffffffb3}
.qz-top button{color:#fff;font-size:22px;width:40px;height:40px}
.qz-time{height:6px;border-radius:9px;background:#ffffff1f;margin:10px 0 18px;overflow:hidden}.qz-time i{display:block;height:100%;background:#c6ff3d;transition:width .25s linear}
.qz-q{font-size:clamp(19px,5vw,24px);font-weight:800;line-height:1.35;margin:0 0 18px}
.qz-opts{display:grid;gap:10px}.qz-opts button{min-height:56px;border-radius:14px;background:#ffffff12;color:#fff;font:inherit;font-size:16px;text-align:start;padding:10px 14px;border:2px solid transparent}
.qz-opts button.ok{background:#1f7a4c;border-color:#c6ff3d}.qz-opts button.bad{background:#7a1f1f}
.qz-msg{min-height:24px;margin:14px 0 0;font-weight:700}.qz-diff{display:inline-block;padding:2px 10px;border-radius:999px;background:#ffffff1a;font-size:12px}
.qz-res{text-align:center;margin:auto 0;display:grid;gap:12px}.qz-res b{font-size:48px;color:#c6ff3d}.qz-res .qz-go{background:#c6ff3d;color:#111}
.qz-res button.ghost{background:transparent;border:1px solid #ffffff55;color:#fff}
"""
ICON = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M9.5 2A2.5 2.5 0 0 1 12 4.5v15a2.5 2.5 0 0 1-4.96.44 2.5 2.5 0 0 1-2.96-3.08 3 3 0 0 1-.34-5.58 2.5 2.5 0 0 1 1.32-4.24A2.5 2.5 0 0 1 9.5 2z"/>'
        '<path d="M14.5 2A2.5 2.5 0 0 0 12 4.5v15a2.5 2.5 0 0 0 4.96.44 2.5 2.5 0 0 0 2.96-3.08 3 3 0 0 0 .34-5.58 2.5 2.5 0 0 0-1.32-4.24A2.5 2.5 0 0 0 14.5 2z"/></svg>')
MODE_UI = (("classic", "🧠", "classic", "classic_sub"), ("world-cup", "🏆", "wc", None), ("champions-league", "⭐", "ucl", None),
           ("euro", "🇪🇺", "euro", None), ("premier-league", "🦁", "pl", None), ("ballon-dor", "🥇", "bd", None))
ACH_ICON = {"a_first": "🎯", "a_perfect": "💯", "a_fire": "🔥", "a_historian": "📜", "a_speed": "⚡", "a_veteran": "🎖️", "a_champion": "👑"}


def page(lang, board):
    keys = ("q_of correct wrong timeout score earned practice done_today next again share lock you fan result days challenge "
            "a_first a_perfect a_fire a_historian a_speed a_veteran a_champion level xp").split()
    T = {k: tr(lang, k) for k in keys}
    import compare
    T["login"] = compare.tr(lang, "lock_btn")
    modes = "".join(f'<button type="button" data-mode="{m}"><i>{ic}</i><b>{escape(tr(lang, t))}</b>'
                    f'{f"<small>{escape(tr(lang, s))}</small>" if s else ""}</button>' for m, ic, t, s in MODE_UI)
    lb = "".join(f'<li><i>{["🥇", "🥈", "🥉"][r["rank"] - 1] if r["rank"] <= 3 else r["rank"]}</i>'
                 f'<span><bdi>{escape(r["name"] or tr(lang, "fan") + " #" + r["tag"])}</bdi></span><b>{r["xp"]:,} XP</b></li>' for r in board)
    levels = "".join(f'<li data-lv="{i}"><span>{escape(name)}</span><b>{start:,} XP</b></li>' for i, (start, name) in enumerate(LEVELS, 1))
    ach = "".join(f'<div data-a="{k}"><i>{ACH_ICON[k]}</i>{escape(tr(lang, k))}</div>' for k in ACH_ICON)
    rules = "".join(f"<li>{escape(tr(lang, k))}</li>" for k in ("r1", "r2", "r3", "r4", "r5"))
    stat = lambda k, label: f'<div><b data-s="{k}">—</b><span>{escape(label)}</span></div>'
    return (f"<style>{CSS}</style><div class='qz'>"
            f'<section class="qz-hero">{ICON}<b>YALLA90</b><h1>{escape(tr(lang, "title"))}</h1><p>{escape(tr(lang, "sub"))}</p>'
            f'<div class="qz-me">{stat("rank", tr(lang, "rank"))}{stat("streak", tr(lang, "streak"))}{stat("xp", "XP")}</div>'
            f'<div class="qz-lv" id="qzLv" hidden><span></span><div class="qz-bar"><i style="width:0"></i></div></div></section>'
            f'<section class="qz-card qz-daily"><h2>📅 {escape(tr(lang, "daily"))}</h2><small>{escape(tr(lang, "daily_sub"))}</small>'
            f'<button class="qz-go" type="button" data-mode="daily">{escape(tr(lang, "play"))}</button><small id="qzDaily"></small></section>'
            f'<section class="qz-card"><h2>🎮 {escape(tr(lang, "topics"))}</h2><div class="qz-modes">{modes}</div>'
            f'<p class="qz-note">{escape(tr(lang, "bank"))} · {len(BANK)}</p></section>'
            f'<section class="qz-card"><h2>🏆 {escape(tr(lang, "leaderboard"))}</h2><div class="qz-tabs">'
            + "".join(f'<button type="button" data-p="{p}" aria-pressed="{"true" if p == "week" else "false"}">{escape(tr(lang, p))}</button>'
                      for p in ("week", "month", "all")) +
            f'</div><ol class="qz-lb" id="qzLb">{lb}</ol></section>'
            f'<section class="qz-card"><h2>🎖️ {escape(tr(lang, "achievements"))}</h2><div class="qz-ach" id="qzAch">{ach}</div></section>'
            f'<section class="qz-card"><h2>📈 {escape(tr(lang, "level"))}</h2><ol class="qz-levels" id="qzLevels">{levels}</ol></section>'
            f'<section class="qz-card"><h2>ℹ️ {escape(tr(lang, "rules_t"))}</h2><ul class="qz-rules">{rules}</ul>'
            f'<p class="qz-note">{escape(tr(lang, "reward_note"))}</p></section></div>'
            f'<div class="qz-play" id="qzPlay" hidden role="dialog" aria-modal="true"></div>'
            + script(lang, T))


def script(lang, T):
    return ("<script>(()=>{const L=" + json.dumps(lang) + ",P=" + json.dumps(prefix(lang)) + ",T=" + json.dumps(T, ensure_ascii=False) + ";"
            "const $=s=>document.querySelector(s),esc=s=>String(s).replace(/[&<>\"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
            "const f=(s,o)=>s.replace(/\\{(\\w+)\\}/g,(m,k)=>o[k]??m);const fmt=n=>{try{return new Intl.NumberFormat(L==='ku'?'ckb':L).format(n)}catch(e){return n}};"
            "let tok=null;try{tok=localStorage.getItem('kp_tok')}catch(e){}"
            "const api=(u,b)=>fetch(u,{method:b?'POST':'GET',headers:Object.assign({'Content-Type':'application/json'},tok?{Authorization:'Bearer '+tok}:{}),body:b?JSON.stringify(b):undefined})"
            ".then(async r=>{const j=await r.json().catch(()=>({}));if(!r.ok)throw Object.assign(new Error(j.detail||r.status),{status:r.status});return j});"
            "const login=()=>{try{localStorage.setItem('y90_return',location.pathname+location.search)}catch(e){}location.href=P+'/#login'};"
            "const me=async()=>{if(!tok)return;try{const s=await api('/api/quiz/me');document.querySelector('[data-s=rank]').textContent=s.rank?'#'+fmt(s.rank):'—';"
            "document.querySelector('[data-s=streak]').textContent=fmt(s.streak);document.querySelector('[data-s=xp]').textContent=fmt(s.xp);"
            "const lv=$('#qzLv');lv.hidden=false;lv.querySelector('span').textContent=T.level+' '+s.level+' · '+s.level_title+(s.next_level?' · '+fmt(s.xp)+' / '+fmt(s.next_level)+' XP':'');"
            "lv.querySelector('i').style.width=(s.next_level?Math.min(100,s.xp*100/s.next_level):100)+'%';"
            "document.querySelectorAll('#qzLevels li').forEach(li=>li.classList.toggle('on',+li.dataset.lv===s.level));"
            "document.querySelectorAll('#qzAch div').forEach(d=>d.classList.toggle('on',s.achievements.includes(d.dataset.a)));"
            "if(s.daily_done){const b=document.querySelector('.qz-daily .qz-go');b.disabled=true;$('#qzDaily').textContent=T.done_today}}catch(e){}};"
            "document.querySelectorAll('.qz-tabs button').forEach(b=>b.onclick=async()=>{document.querySelectorAll('.qz-tabs button').forEach(x=>x.setAttribute('aria-pressed',x===b));"
            "try{const j=await api('/api/quiz/leaderboard?p='+b.dataset.p);$('#qzLb').innerHTML=j.map(r=>`<li><i>${r.rank<=3?['🥇','🥈','🥉'][r.rank-1]:r.rank}</i><span><bdi>${esc(r.name||T.fan+' #'+r.tag)}</bdi></span><b>${fmt(r.xp)} XP</b></li>`).join('')}catch(e){}});"
            "const box=$('#qzPlay');let S=null,timer=null,t0=0,left=0;"
            "const close=()=>{clearInterval(timer);box.hidden=true;document.body.style.overflow='';me()};"
            "const show=q=>{S=q;left=q.left;t0=Date.now();box.innerHTML=`<div class=qz-top><span>${esc(f(T.q_of,{i:q.i+1,n:q.n}))} · <span class=qz-diff>${({easy:'★',medium:'★★',hard:'★★★'})[q.diff]||''}</span></span><button type=button aria-label=× data-x>×</button></div>"
            "<div class=qz-time><i style=\"width:${left*100/q.seconds}%\"></i></div><p class=qz-q>${esc(q.text)}</p><div class=qz-opts>${q.options.map((o,i)=>`<button type=button data-i=${i}>${esc(o)}</button>`).join('')}</div>"
            "${q.practice?`<p class=qz-note style=color:#ffffffaa>${esc(T.practice)}</p>`:''}<p class=qz-msg></p>`;box.querySelector('[data-x]').onclick=close;"
            "const bar=box.querySelector('.qz-time i');clearInterval(timer);timer=setInterval(()=>{const l=Math.max(0,left-(Date.now()-t0)/1000);bar.style.width=(l*100/q.seconds)+'%';if(l<=0){clearInterval(timer);pick(-1)}},250);"
            "box.querySelectorAll('.qz-opts button').forEach(b=>b.onclick=()=>pick(+b.dataset.i))};"
            "let busy=false;const pick=async i=>{if(busy)return;busy=true;clearInterval(timer);const btns=[...box.querySelectorAll('.qz-opts button')];btns.forEach(b=>b.disabled=true);"
            "try{const r=await api('/api/quiz/answer',{sid:S.sid,i:S.i,choice:i,lang:L});btns[r.answer]&&btns[r.answer].classList.add('ok');if(!r.correct&&btns[i])btns[i].classList.add('bad');"
            "box.querySelector('.qz-msg').textContent=r.correct?T.correct:f(r.timeout||i<0?T.timeout:T.wrong,{a:r.answer_text});"
            "setTimeout(async()=>{busy=false;if(r.result)return result(r.result);try{show(await api('/api/quiz/question',{sid:S.sid,lang:L}))}catch(e){close()}},1300)}catch(e){busy=false;close()}};"
            "const result=r=>{const ch=r.share?location.origin+P+'/quiz?c='+r.share:null;box.innerHTML=`<div class=qz-top><span>${esc(T.result)}</span><button type=button data-x>×</button></div><div class=qz-res>"
            "<span style=font-size:44px>🏆</span><b>${r.correct} / ${r.total}</b><p>${esc(f(T.score,{c:r.correct,n:r.total}))}</p><p style=\"font-size:22px;font-weight:800\">${r.practice?esc(T.practice):esc(f(T.earned,{x:r.xp}))}</p>"
            "${r.ref?`<p>${esc(T.challenge)}: ${r.ref.correct} / ${r.ref.total} · ${esc(T.you)}: ${r.correct} / ${r.total}</p>`:''}"
            "${r.streak?`<p>🔥 ${esc(f(T.days,{n:r.streak}))}</p>`:''}${ch?`<button class=qz-go type=button data-sh>${esc(T.challenge)}</button>`:''}<button class=\"qz-go ghost\" type=button data-x>${esc(T.next)}</button></div>`;"
            "box.querySelectorAll('[data-x]').forEach(b=>b.onclick=close);const sh=box.querySelector('[data-sh]');if(sh)sh.onclick=async()=>{try{if(navigator.share){await navigator.share({title:document.title,url:ch});return}await navigator.clipboard.writeText(ch);sh.textContent='✓'}catch(e){}}};"
            "const play=async(mode,ref)=>{if(!tok)return login();try{const q=await api('/api/quiz/start',{mode,ref,lang:L});box.hidden=false;document.body.style.overflow='hidden';show(q)}"
            "catch(e){if(e.status===401)return login();$('#qzDaily').textContent=String(e.message)==='daily_done'?T.done_today:String(e.message)}};"
            "document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>play(b.dataset.mode));"
            "const c=new URLSearchParams(location.search).get('c');if(c)play('friend',c);"
            "if(!tok){const d=$('.qz-daily .qz-go');d.textContent=T.login;$('#qzDaily').textContent=" + json.dumps(tr(lang, "lock")) + "}me()})()</script>")


def sitemap_urls(origin, langs):
    alts = "".join(f'<xhtml:link rel="alternate" hreflang="{"ckb" if l == "ku" else l}" href="{escape(origin + prefix(l) + "/quiz")}"/>' for l in langs)
    return [f"<url><loc>{escape(origin + '/quiz')}</loc>{alts}<changefreq>daily</changefreq></url>"]
