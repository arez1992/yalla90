"""EDITOR's SEO assistant: better Google titles and descriptions for pages that people see but rarely click.

  find      Search Console pages with many impressions and a low click rate (or stuck on page 2)
  write     the AI writes a new <title> and meta description in the page's own language, guided by past lessons
  check     QA validates length, language, brand, entity names and that no new facts or numbers were invented
  approve   the owner approves or rejects each proposal in the admin (nothing goes live without approval)
  apply     approved texts replace the page's title and description (middleware, no template changes)
  measure   7 and 28 days later the page's click rate is compared with the baseline; a change that made
            things worse after 28 days is reverted automatically to the original text
  learn     every outcome becomes a lesson that the next prompt reads"""
import json
import re
import sqlite3
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from html import escape, unescape

PER_DAY = 5
SKIP = re.compile(r"/(match|news|analysis/match|share|api|admin|legal)/")
LANG_NAMES = {"en": "English", "ku": "Kurdish (Sorani, Arabic script)", "ar": "Arabic", "es": "Spanish", "pt": "Portuguese",
              "fr": "French", "tr": "Turkish", "fa": "Persian", "id": "Indonesian", "hi": "Hindi"}
SCRIPT = {"ar": r"[؀-ۿ]", "ku": r"[؀-ۿ]", "fa": r"[؀-ۿ]", "hi": r"[ऀ-ॿ]"}
BANNED = re.compile(r"guarantee|100\s*%|sure\s*win|free\s*bet|betting\s*tips|odds\s*boost|ضمان|مضمون|گەرەنتی", re.I)

SCHEMA = """CREATE TABLE IF NOT EXISTS seo_overrides(
  path TEXT PRIMARY KEY, lang TEXT NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL,
  old_title TEXT, old_description TEXT, why TEXT, status TEXT NOT NULL, qa TEXT,
  created TEXT NOT NULL, decided TEXT, baseline TEXT, eval7 TEXT, eval28 TEXT, outcome TEXT);"""

_LIVE = {"at": 0.0, "map": {}}


def ensure(c):
    c.executescript(SCHEMA)


def lang_of(path):
    m = re.match(r"^/lang/([a-z]{2})(/|$)", path)
    return m.group(1) if m else "en"


# ------------------------------------------------------------------ find
def candidates(c, now):
    import growth
    g = growth.latest(c, "gsc") or {}
    taken = {r[0] for r in c.execute("SELECT path FROM seo_overrides WHERE status IN ('proposed','live') OR created>=?",
                                      ((now - timedelta(days=28)).isoformat(timespec="seconds"),))}
    out = []
    for r in g.get("pages", []):
        if not r.get("keys"):
            continue
        path = urllib.parse.urlsplit(r["keys"][0]).path or "/"
        if path in taken or SKIP.search(path) or r.get("impressions", 0) < 80:
            continue
        pos, ctr = r.get("position") or 99, r.get("ctr") or 0
        low_ctr = pos <= 10 and ctr < growth._expected_ctr(pos) / 2
        page_two = 8 <= pos <= 20
        if low_ctr or page_two:
            out.append({"path": path, "url": r["keys"][0], "impressions": r["impressions"], "clicks": r["clicks"],
                        "ctr": ctr, "position": pos, "why": "low click rate" if low_ctr else "page 2"})
    out.sort(key=lambda x: -x["impressions"])
    return out


def page_queries(c, url, limit=8):
    import growth
    g = growth.latest(c, "gsc") or {}
    rows = [r for r in g.get("page_query", []) if len(r.get("keys") or []) > 1 and r["keys"][0] == url]
    return [{"q": r["keys"][1], "impressions": r["impressions"], "position": r.get("position")}
            for r in sorted(rows, key=lambda r: -r["impressions"])[:limit]]


def current_head(base, path):
    req = urllib.request.Request(base + path, headers={"User-Agent": "YALLA90-QA/1"})
    with urllib.request.urlopen(req, timeout=10) as r:
        html = r.read(400_000).decode("utf-8", "replace")
    title = re.search(r"<title>(.*?)</title>", html, re.S)
    desc = re.search(r'<meta name="description" content="([^"]*)"', html)
    return unescape(title.group(1).strip()) if title else "", unescape(desc.group(1).strip()) if desc else ""


# ------------------------------------------------------------------ write
def prompt(cand, lang, title, desc, queries, lessons):
    return f"""You are the SEO editor of YALLA90, a multilingual football site (scores, match analysis, news, club and player pages).
Rewrite the Google title and meta description of ONE page so that more searchers click it.

Page: {cand["url"]}
Language of the page: {LANG_NAMES.get(lang, lang)} — write ONLY in this language.
Search Console (last 28 days): {cand["impressions"]} impressions, {cand["clicks"]} clicks, CTR {cand["ctr"]}%, average position {cand["position"]}. Problem: {cand["why"]}.
Searches that show this page: {json.dumps(queries, ensure_ascii=False)}
Current title: {title}
Current description: {desc}

Lessons from earlier rewrites on this site (what worked and what did not):
{lessons or "No lessons yet."}

Rules:
- Title 30-62 characters, must end with " | YALLA90" or contain "YALLA90". Description 90-155 characters.
- Keep every club, player and competition name from the current title. Use the searchers' own words when natural.
- Do NOT invent facts, numbers, scores, dates, odds or promises. Do not use words like guaranteed, sure win, betting.
- Plain text, no emojis, no quotes around the text.
Answer with JSON only: {{"title": "...", "description": "...", "why": "one sentence in English"}}"""


def parse(answer):
    m = re.search(r"\{.*\}", answer or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    if not isinstance(d.get("title"), str) or not isinstance(d.get("description"), str):
        return None
    return {"title": re.sub(r"\s+", " ", d["title"]).strip(), "description": re.sub(r"\s+", " ", d["description"]).strip(),
            "why": str(d.get("why") or "")[:300]}


# ------------------------------------------------------------------ check (QA)
def qa(new, old_title, old_desc, lang):
    problems = []
    t, d = new["title"], new["description"]
    if not 25 <= len(t) <= 70:
        problems.append(f"title length {len(t)}")
    if not 70 <= len(d) <= 170:
        problems.append(f"description length {len(d)}")
    if "YALLA90" not in t:
        problems.append("brand missing")
    if re.search(r"<|>|https?://", t + d):
        problems.append("markup or link")
    if BANNED.search(t + " " + d):
        problems.append("forbidden promise")
    if lang in SCRIPT and not re.search(SCRIPT[lang], t + d):
        problems.append("wrong language")
    if lang not in SCRIPT and re.search(r"[؀-ۿऀ-ॿ]", t + d):
        problems.append("wrong script")
    # every number in the new text must already be in the old text (no invented scores, dates or figures)
    known = set(re.findall(r"\d+", old_title + " " + old_desc))
    invented = [n for n in re.findall(r"\d+", t + " " + d) if n not in known and n != "90"]
    if invented:
        problems.append("new numbers: " + ",".join(invented[:5]))
    # keep the page's main names (capitalised words of the old title, Latin script only)
    names = [w for w in re.findall(r"\b[A-Z][\w.'-]{2,}", old_title.split("|")[0]) if w not in ("YALLA90", "Football", "Match")]
    missing = [w for w in names[:4] if w.lower() not in (t + " " + d).lower()]
    if missing and lang not in SCRIPT:
        problems.append("names dropped: " + ",".join(missing))
    return problems


# ------------------------------------------------------------------ learn
def lessons(c, limit=8):
    rows = c.execute("SELECT path,old_title,title,outcome,eval7,eval28 FROM seo_overrides WHERE outcome IS NOT NULL "
                     "ORDER BY decided DESC LIMIT ?", (limit,)).fetchall()
    out = []
    for path, old, new, outcome, e7, e28 in rows:
        ev = json.loads(e28 or e7 or "{}")
        out.append(f'- {path}: "{old}" -> "{new}" => {outcome} (CTR {ev.get("ctr_before")}% -> {ev.get("ctr_after")}%)')
    stats = c.execute("SELECT outcome,COUNT(*) FROM seo_overrides WHERE outcome IS NOT NULL GROUP BY outcome").fetchall()
    if stats:
        out.insert(0, "Results so far: " + ", ".join(f"{k} {n}" for k, n in stats))
    return "\n".join(out)


# ------------------------------------------------------------------ daily run
def run(c, store, base, call, now=None):
    """Propose up to PER_DAY rewrites. `call(prompt)` returns the AI answer (budgeted by the caller)."""
    now = now or datetime.now(timezone.utc)
    ensure(c)
    today = now.strftime("%Y-%m-%d")
    done = c.execute("SELECT COUNT(*) FROM seo_overrides WHERE substr(created,1,10)=?", (today,)).fetchone()[0]
    made = []
    for cand in candidates(c, now)[: max(0, PER_DAY - done)]:
        lang = lang_of(cand["path"])
        try:
            title, desc = current_head(base, cand["path"])
        except Exception:
            continue
        if not title:
            continue
        new = parse(call(prompt(cand, lang, title, desc, page_queries(c, cand["url"]), lessons(c))))
        if not new:
            continue
        problems = qa(new, title, desc, lang)
        status = "proposed" if not problems else "rejected_qa"
        c.execute("INSERT OR REPLACE INTO seo_overrides(path,lang,title,description,old_title,old_description,why,status,qa,created,baseline) "
                  "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                  (cand["path"], lang, new["title"], new["description"], title, desc, new["why"], status,
                   json.dumps(problems), now.isoformat(timespec="seconds"),
                   json.dumps({k: cand[k] for k in ("impressions", "clicks", "ctr", "position")})))
        made.append((cand["path"], status))
    c.commit()
    return made


def decide(c, path, approve, now=None):
    now = now or datetime.now(timezone.utc)
    ensure(c)
    row = c.execute("SELECT status FROM seo_overrides WHERE path=?", (path,)).fetchone()
    if not row or row[0] != "proposed":
        raise ValueError("not a pending proposal")
    base = _page_stats(c, path)
    c.execute("UPDATE seo_overrides SET status=?,decided=?,baseline=COALESCE(?,baseline) WHERE path=?",
              ("live" if approve else "rejected", now.isoformat(timespec="seconds"), json.dumps(base) if base else None, path))
    c.commit()
    _LIVE["at"] = 0


def _page_stats(c, path):
    """The page's click rate over the most recent 7 days of Search Console data."""
    import growth
    g = growth.latest(c, "gsc") or {}
    for r in g.get("pages_7d", []) or g.get("pages", []):
        if r.get("keys") and (urllib.parse.urlsplit(r["keys"][0]).path or "/") == path:
            return {"impressions": r["impressions"], "clicks": r["clicks"], "ctr": r["ctr"], "position": r.get("position")}
    return None


def evaluate(c, store=None, now=None):
    """7 and 28 days after going live: compare the click rate; revert if it got worse after 28 days."""
    now = now or datetime.now(timezone.utc)
    ensure(c)
    for path, decided, baseline, e7, title in c.execute(
            "SELECT path,decided,baseline,eval7,title FROM seo_overrides WHERE status='live'").fetchall():
        age = now - datetime.fromisoformat(decided)
        due = "eval28" if age >= timedelta(days=28) else "eval7" if age >= timedelta(days=7) and not e7 else None
        if not due:
            continue
        before, after = json.loads(baseline or "{}"), _page_stats(c, path)
        if not after or before.get("ctr") is None:
            continue
        ctr_b, ctr_a = before["ctr"], after["ctr"]
        outcome = "improved" if ctr_a > ctr_b * 1.1 else "worse" if ctr_a < ctr_b * 0.9 else "unchanged"
        ev = json.dumps({"ctr_before": ctr_b, "ctr_after": ctr_a, "clicks_after": after["clicks"], "at": now.isoformat(timespec="seconds")})
        status = "reverted" if due == "eval28" and outcome == "worse" else "kept" if due == "eval28" else "live"
        c.execute(f"UPDATE seo_overrides SET {due}=?,outcome=?,status=? WHERE path=?", (ev, outcome, status, path))
        _lesson(store, f"SEO · {path}: {outcome}",
                f'Title "{title}". CTR {ctr_b}% → {ctr_a}% after {"28" if due == "eval28" else "7"} days.'
                + (" Reverted to the original text." if status == "reverted" else ""))
    c.commit()
    _LIVE["at"] = 0


def _lesson(store, title, body):
    if store is None:
        return
    try:
        import learning
        learning.remember(store, "EDITOR", title, body)
    except Exception:
        pass


# ------------------------------------------------------------------ apply
def live(db_path):
    if time.time() - _LIVE["at"] > 60:
        try:
            with sqlite3.connect(db_path, timeout=2) as c:
                ensure(c)
                _LIVE["map"] = {p: (t, d) for p, t, d in c.execute(
                    "SELECT path,title,description FROM seo_overrides WHERE status IN ('live','kept')")}
        except sqlite3.Error:
            pass
        _LIVE["at"] = time.time()
    return _LIVE["map"]


def apply(html, title, description):
    t, d = escape(title, quote=True), escape(description, quote=True)
    html = re.sub(r"<title>.*?</title>", f"<title>{t}</title>", html, count=1, flags=re.S)
    html = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + d + m.group(2), html, count=1)
    html = re.sub(r'(<meta property="og:title" content=")[^"]*(")', lambda m: m.group(1) + t + m.group(2), html, count=1)
    html = re.sub(r'(<meta property="og:description" content=")[^"]*(")', lambda m: m.group(1) + d + m.group(2), html, count=1)
    return html


def listing(c, limit=60):
    ensure(c)
    cols = ("path", "lang", "title", "description", "old_title", "old_description", "why", "status", "qa", "created",
            "decided", "baseline", "eval7", "eval28", "outcome")
    return [dict(zip(cols, r)) for r in c.execute(
        f"SELECT {','.join(cols)} FROM seo_overrides ORDER BY CASE status WHEN 'proposed' THEN 0 WHEN 'live' THEN 1 ELSE 2 END, created DESC LIMIT ?",
        (limit,))]
