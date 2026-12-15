"""Internal linking for YALLA90.

1. entity links  — the first mention of a club, player or league inside article text becomes a link, only to a page that
                   exists, at most MAX_PER_ARTICLE per article, never to the page itself;
2. click tracking — links carry data-ln="<context>"; a small beacon counts views and clicks per context (metric_counts);
3. learning      — "keep exploring" / club-hub tiles are ordered by what visitors actually clicked in the last 28 days;
4. audit         — a crawl of our own pages (from the server itself) finds broken internal links and orphan pages.
No AI is used and nothing is guessed: every number shown comes from the counters or from the crawl."""
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from html import escape

MAX_PER_ARTICLE = 6
CONTEXTS = ("text", "hub", "related", "nav", "search")
_W = {"at": 0.0, "weights": {}}
_LOCK = threading.Lock()


# ---------------------------------------------------------------- 1. entity links
def linkify(text, entities, state=None, ctx="text"):
    """Escape text and turn the first mention of each entity into a link.
    entities: [(name, href)]; state: {"used": set(hrefs), "left": int, "self": current path} shared across paragraphs."""
    state = state if state is not None else {"used": set(), "left": MAX_PER_ARTICLE, "self": None}
    ents = [(n.strip(), h) for n, h in entities if n and h and len(n.strip()) >= 3 and h != state.get("self")]
    ents.sort(key=lambda x: -len(x[0]))
    if not ents or state["left"] <= 0:
        return escape(text)
    by_name = {}
    for n, h in ents:
        by_name.setdefault(n.casefold(), h)
    pat = re.compile(r"(?<![\w])(" + "|".join(re.escape(n) for n, _ in ents) + r")(?![\w])", re.IGNORECASE)
    out, pos = [], 0
    for m in pat.finditer(text):
        href = by_name.get(m.group(1).casefold())
        if not href or href in state["used"] or state["left"] <= 0:
            continue
        out.append(escape(text[pos:m.start()]))
        out.append(f'<a class="il" data-ln="{ctx}" href="{escape(href, quote=True)}">{escape(m.group(1))}</a>')
        state["used"].add(href)
        state["left"] -= 1
        pos = m.end()
    out.append(escape(text[pos:]))
    return "".join(out)


def _players_by_name():
    import club_pages
    players, _ = club_pages.index()
    seen = {}
    for p in players.values():
        k = (p.get("name") or "").casefold()
        if k:
            seen[k] = None if k in seen else p
    return {k: v for k, v in seen.items() if v}


def news_entities(f, lang):
    import club_pages, league_seo
    ents = []
    for side in (f.get("home") or {}, f.get("away") or {}):
        if side.get("id") and side.get("name"):
            ents.append((side["name"], club_pages.team_path(lang, side["id"], side["name"])))
    for e in f.get("events") or []:
        for name, pid in ((e.get("player"), e.get("pid")), (e.get("assist"), e.get("aid"))):
            if name and pid and club_pages.has_player(pid):
                ents.append((name, club_pages.player_path(lang, pid, name)))
    lg = f.get("league") or {}
    try:
        if lg.get("id") and lg.get("name"):
            ents.append((lg["name"], league_seo.path(lang, str(lg["id"]))))
    except Exception:
        pass
    return ents


def transfer_entities(s, lang, data):
    import club_pages
    teams = (data or {}).get("teams") or {}
    ents = []
    for club in (s.get("from_name"), s.get("to_name")):
        if not club:
            continue
        ids = [k for k, row in teams.items() if row and str(row[0]).casefold() == club.casefold()]
        if len(ids) == 1:
            ents.append((club, club_pages.team_path(lang, ids[0], club)))
    p = _players_by_name().get((s.get("player") or "").casefold())
    if p and club_pages.has_player(p["id"]):
        ents.append((s["player"], club_pages.player_path(lang, p["id"], p["name"])))
    return ents


# ---------------------------------------------------------------- 2. click tracking
BEACON = ("<script>(()=>{if(window.__ln)return;window.__ln=1;const s=(b)=>{try{navigator.sendBeacon('/api/ln',new Blob([JSON.stringify(b)],"
          "{type:'application/json'}))}catch(e){}};const v=[...new Set([...document.querySelectorAll('a[data-ln]')].map(a=>a.dataset.ln))];"
          "if(v.length)s({v});document.addEventListener('click',e=>{const a=e.target.closest&&e.target.closest('a[data-ln]');"
          "if(a)s({c:a.dataset.ln,to:a.getAttribute('href')})},true)})()</script>")


def route_key(href):
    """Group a link target by page type, e.g. /lang/ku/analysis/team/50 -> analysis/team."""
    p = urllib.parse.urlsplit(href or "").path
    p = re.sub(r"^/lang/[a-z]{2,3}", "", p)
    parts = [x for x in p.split("/") if x]
    if not parts:
        return "home"
    if parts[0] == "analysis" and len(parts) > 1:
        return "analysis/" + parts[1]
    return parts[0]


def record(c, body):
    import metrics
    if isinstance(body.get("v"), list):
        for ctx in body["v"][:6]:
            if ctx in CONTEXTS:
                metrics.bump(c, "ilink_view", ctx)
    ctx = body.get("c")
    if ctx in CONTEXTS:
        metrics.bump(c, "ilink_click", ctx)
        to = route_key(str(body.get("to") or ""))[:40]
        metrics.bump(c, "ilink_to", to)


def refresh_weights(c, since):
    """Clicks per target page type over the last weeks (re-read at most every 30 minutes)."""
    if time.time() - _W["at"] < 1800:
        return _W["weights"]
    try:
        w = {k: n for k, n in c.execute("SELECT key, SUM(n) FROM metric_counts WHERE kind='ilink_to' AND day>=? GROUP BY key", (since,))}
    except Exception:
        w = {}
    _W.update(at=time.time(), weights=w)
    return w


def order(items, href_of):
    """Most-clicked page types first; ties keep the editorial order."""
    w = _W["weights"]
    if not w:
        return list(items)
    return [x for _, x in sorted(enumerate(items), key=lambda t: (-w.get(route_key(href_of(t[1])), 0), t[0]))]


def stats(c, since):
    def counts(kind):
        try:
            return {k: n for k, n in c.execute("SELECT key, SUM(n) FROM metric_counts WHERE kind=? AND day>=? GROUP BY key", (kind, since))}
        except Exception:
            return {}
    v, k, to = counts("ilink_view"), counts("ilink_click"), counts("ilink_to")
    rows = [{"ctx": x, "views": v.get(x, 0), "clicks": k.get(x, 0),
             "ctr": round(k.get(x, 0) * 100 / v[x], 1) if v.get(x) else None} for x in CONTEXTS]
    return {"contexts": rows, "targets": sorted(to.items(), key=lambda kv: -kv[1])[:12],
            "views": sum(v.values()), "clicks": sum(k.values())}


# ---------------------------------------------------------------- 4. audit (crawl of our own pages)
HREF = re.compile(r'<a\b[^>]*?\bhref="([^"#]+)', re.IGNORECASE)
SKIP = re.compile(r"^/(api|admin|assets|static|pwa|brand|share|og-|legal/.+\.pdf)|\.(png|jpg|webp|svg|ico|xml|txt|js|css|json)$")
AUDIT = {"running": False}


def _fetch(base, path, timeout=10):
    req = urllib.request.Request(base + path, headers={"User-Agent": "YALLA90-LinkAudit/1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            ctype = r.headers.get("content-type", "")
            body = r.read(1_500_000).decode("utf-8", "replace") if "html" in ctype else ""
            return r.status, body
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:
        return 0, ""


def _internal(href, origin):
    u = urllib.parse.urlsplit(href)
    if u.scheme and u.netloc and u.netloc not in (urllib.parse.urlsplit(origin).netloc,):
        return None
    if u.scheme and u.scheme not in ("http", "https"):
        return None
    path = u.path or "/"
    if not path.startswith("/") or SKIP.search(path):
        return None
    return path


def sitemap_paths(base, origin, limit=400):
    out = []
    for sm in ("/sitemap.xml", "/sitemap-compare.xml", "/sitemap-teams.xml"):
        status, _ = 0, ""
        req = urllib.request.Request(base + sm, headers={"User-Agent": "YALLA90-LinkAudit/1"})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                xml = r.read(3_000_000).decode("utf-8", "replace")
        except Exception:
            continue
        for loc in re.findall(r"<loc>([^<]+)</loc>", xml):
            p = _internal(loc.replace("&amp;", "&"), origin)
            if p and p not in out:
                out.append(p)
            if len(out) >= limit:
                return out
    return out


def audit(base, origin, seeds, max_pages=250, max_checks=1200, now=None):
    """Crawl from the seeds (English pages), check every internal link once, then compare with the sitemaps."""
    pages, inbound, sources = {}, {}, {}
    queue, seen = list(dict.fromkeys(seeds)), set()
    checks = 0
    total_links = 0
    while queue and len(pages) < max_pages:
        path = queue.pop(0)
        if path in seen:
            continue
        seen.add(path)
        status, body = _fetch(base, path)
        checks += 1
        pages[path] = status
        if status != 200 or not body:
            continue
        links = {p for p in (_internal(h, origin) for h in HREF.findall(body)) if p}
        total_links += len(links)
        for p in links:
            inbound[p] = inbound.get(p, 0) + 1
            sources.setdefault(p, path)
            if p not in seen and not p.startswith("/lang/") and len(queue) < max_pages * 4:
                queue.append(p)
    # check link targets we did not crawl (other languages, deep pages) up to the budget
    status_of = dict(pages)
    for p in list(inbound):
        if p in status_of:
            continue
        if checks >= max_checks:
            break
        status_of[p], _ = _fetch(base, p)
        checks += 1
    broken = [{"path": p, "status": s, "from": sources.get(p)} for p, s in status_of.items() if s in (404, 410) or s >= 500]
    sm = sitemap_paths(base, origin)
    orphans = [p for p in sm if p not in inbound and p != "/"]
    return {"at": (now or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())), "pages": len(pages), "links": total_links,
            "targets": len(inbound), "checked": len(status_of), "broken": broken[:100], "broken_n": len(broken),
            "sitemap": len(sm), "orphans": orphans[:100], "orphans_n": len(orphans),
            "per_page": round(total_links / max(1, sum(1 for s in pages.values() if s == 200)), 1),
            "unreachable": [p for p, s in status_of.items() if s == 0][:20]}


def save(c, result):
    c.execute("INSERT INTO settings(key,value) VALUES('link_audit',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
              (json.dumps(result, ensure_ascii=False),))


def load(c):
    try:
        row = c.execute("SELECT value FROM settings WHERE key='link_audit'").fetchone()
        return json.loads(row[0]) if row else None
    except Exception:
        return None
