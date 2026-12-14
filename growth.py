"""YALLA90 Growth Center — SEO, trends, social traffic, audience, competitor speed, opportunities and alerts.

Sources (all free):
  * our own aggregate counters (metrics.py, visits, users, payments)       — always on
  * Google Search Console API (service-account JSON, read-only scope)      — when the owner adds it
  * PageSpeed Insights API (API key)                                         — when the owner adds it
Competitors are measured only through public PageSpeed tests of their home pages: no scraping.
Keys are stored encrypted (Fernet, CORPORATE_ENCRYPTION_KEY) and never returned to the browser.
"""
import base64
import json
import re
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

SCHEMA = """CREATE TABLE IF NOT EXISTS growth_snapshots(day TEXT NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL,
  fetched TEXT NOT NULL, PRIMARY KEY(day, kind));"""
KEYS = {"gsc": "growth_gsc_sa", "site": "growth_gsc_site", "psi": "growth_psi_key", "rivals": "growth_competitors",
        "oauth_client": "growth_oauth_client", "oauth_refresh": "growth_oauth_refresh"}
OAUTH_PATH = "/api/admin/growth/oauth/callback"
GSC_SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
ADSENSE_SCOPE = "https://www.googleapis.com/auth/adsense.readonly"
UA = {"User-Agent": "YALLA90-Growth/1.0"}
# Well-known football-prediction sites, measured only by Google's public PageSpeed test of their home page.
DEFAULT_RIVALS = ["https://www.forebet.com/", "https://www.predictz.com/", "https://www.windrawwin.com/", "https://footystats.org/",
                  "https://www.fotmob.com/", "https://www.sofascore.com/", "https://www.flashscore.com/", "https://www.365scores.com/"]
INDEXNOW_KEY = "growth_indexnow_key"
INDEXNOW_SCHEMA = "CREATE TABLE IF NOT EXISTS growth_indexnow(url TEXT PRIMARY KEY, sent TEXT NOT NULL);"


# ---------------------------------------------------------------- settings
def _cipher():
    from corporate.providers import cipher
    return cipher()


def ensure(c):
    c.executescript(SCHEMA + INDEXNOW_SCHEMA)


def rivals(c):
    raw = _get(c, KEYS["rivals"])
    return json.loads(raw) if raw else list(DEFAULT_RIVALS)


def _get(c, key):
    row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else ""


def _put(c, key, value):
    if value:
        c.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
    else:
        c.execute("DELETE FROM settings WHERE key=?", (key,))


def secret(c, name):
    raw = _get(c, KEYS[name])
    if not raw:
        return ""
    try:
        return _cipher().decrypt(raw.encode()).decode()
    except Exception:
        return ""


def save_settings(c, body):
    """Validate and store. Empty string clears a value; None leaves it unchanged."""
    out = {}
    sa = body.get("gsc_json")
    if sa is not None:
        if sa.strip():
            try:
                data = json.loads(sa)
                assert data.get("type") == "service_account" and data.get("client_email") and data.get("private_key")
            except Exception:
                raise ValueError("Service-account JSON is not valid (needs type, client_email and private_key).")
            _put(c, KEYS["gsc"], _cipher().encrypt(json.dumps(data).encode()).decode())
        else:
            _put(c, KEYS["gsc"], "")
    site = body.get("gsc_site")
    if site is not None:
        site = site.strip()
        if site and not (site.startswith("sc-domain:") or site.startswith("https://")):
            raise ValueError("Property must look like sc-domain:yalla90.app or https://yalla90.app/")
        _put(c, KEYS["site"], site)
    psi = body.get("psi_key")
    if psi is not None:
        psi = psi.strip()
        if psi and (len(psi) < 20 or len(psi) > 100 or not psi.replace("-", "").replace("_", "").isalnum()):
            raise ValueError("PageSpeed API key looks wrong.")
        _put(c, KEYS["psi"], _cipher().encrypt(psi.encode()).decode() if psi else "")
    cid, csec = body.get("oauth_client_id"), body.get("oauth_client_secret")
    if cid is not None or csec is not None:
        cid, csec = (cid or "").strip(), (csec or "").strip()
        if cid or csec:
            if not cid.endswith(".apps.googleusercontent.com") or len(csec) < 10:
                raise ValueError("OAuth Client ID must end with .apps.googleusercontent.com and the secret must be filled.")
            _put(c, KEYS["oauth_client"], _cipher().encrypt(json.dumps({"id": cid, "secret": csec}).encode()).decode())
        else:
            _put(c, KEYS["oauth_client"], ""); _put(c, KEYS["oauth_refresh"], "")
    rivals = body.get("competitors")
    if rivals is not None:
        urls = []
        for u in rivals[:8]:
            u = str(u).strip()
            if not u:
                continue
            p = urllib.parse.urlsplit(u)
            if p.scheme != "https" or not p.netloc or len(u) > 200:
                raise ValueError(f"Competitor address must be a full https:// address: {u[:60]}")
            urls.append(u)
        _put(c, KEYS["rivals"], json.dumps(urls))
    return out


def status(c):
    sa = secret(c, "gsc")
    email = ""
    try:
        email = json.loads(sa).get("client_email", "") if sa else ""
    except ValueError:
        pass
    last = c.execute("SELECT MAX(fetched) FROM growth_snapshots").fetchone()[0] if _has_table(c) else None
    errors = latest(c, "errors") or {}
    client = secret(c, "oauth_client")
    oauth = {"client": bool(client), "connected": bool(secret(c, "oauth_refresh")),
             "client_id": json.loads(client)["id"] if client else ""}
    return {"gsc": bool(sa) or oauth["connected"], "gsc_mode": "google_sign_in" if oauth["connected"] else "service_account" if sa else "",
            "oauth": oauth, "gsc_email": email, "site": _get(c, KEYS["site"]) or "sc-domain:yalla90.app",
            "psi": bool(secret(c, "psi")), "competitors": rivals(c),
            "last_sync": last, "errors": errors}


def _has_table(c):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE name='growth_snapshots'").fetchone())


# ---------------------------------------------------------------- Google APIs
def _b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=")


def gsc_token(sa_json):
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    sa = json.loads(sa_json)
    now = int(time.time())
    header = _b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    claims = _b64(json.dumps({"iss": sa["client_email"], "scope": GSC_SCOPE, "aud": sa.get("token_uri") or "https://oauth2.googleapis.com/token",
                              "iat": now, "exp": now + 3000}).encode())
    key = serialization.load_pem_private_key(sa["private_key"].encode(), password=None)
    signature = _b64(key.sign(header + b"." + claims, padding.PKCS1v15(), hashes.SHA256()))
    body = urllib.parse.urlencode({"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                                   "assertion": (header + b"." + claims + b"." + signature).decode()}).encode()
    req = urllib.request.Request(sa.get("token_uri") or "https://oauth2.googleapis.com/token", data=body, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())["access_token"]


def oauth_url(c, origin, state):
    client = json.loads(secret(c, "oauth_client") or "{}")
    if not client:
        raise ValueError("Add the OAuth Client ID and secret first.")
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": client["id"], "redirect_uri": origin + OAUTH_PATH, "response_type": "code", "scope": GSC_SCOPE + " " + ADSENSE_SCOPE,
        "access_type": "offline", "prompt": "consent", "include_granted_scopes": "true", "state": state})


def _token_post(fields):
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=urllib.parse.urlencode(fields).encode(), headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())


def oauth_finish(c, origin, code):
    client = json.loads(secret(c, "oauth_client") or "{}")
    tokens = _token_post({"code": code, "client_id": client["id"], "client_secret": client["secret"],
                          "redirect_uri": origin + OAUTH_PATH, "grant_type": "authorization_code"})
    if GSC_SCOPE not in tokens.get("scope", ""):
        raise ValueError("Search Console permission was not granted.")
    if not tokens.get("refresh_token"):
        raise ValueError("Google returned no refresh token; remove YALLA90 at myaccount.google.com/permissions and sign in again.")
    _put(c, KEYS["oauth_refresh"], _cipher().encrypt(tokens["refresh_token"].encode()).decode())
    _put(c, "growth_adsense_granted", "1" if ADSENSE_SCOPE in tokens.get("scope", "") else "")


def access_token(c):
    """Search Console token: the owner's Google sign-in when present (it always has access), else the service account."""
    refresh = secret(c, "oauth_refresh")
    client = json.loads(secret(c, "oauth_client") or "{}")
    if refresh and client:
        return _token_post({"refresh_token": refresh, "client_id": client["id"], "client_secret": client["secret"],
                            "grant_type": "refresh_token"})["access_token"]
    sa = secret(c, "gsc")
    return gsc_token(sa) if sa else ""


def gsc_query(token, site, start, end, dims, limit=250):
    url = f"https://www.googleapis.com/webmasters/v3/sites/{urllib.parse.quote(site, safe='')}/searchAnalytics/query"
    body = json.dumps({"startDate": start, "endDate": end, "dimensions": dims, "rowLimit": limit}).encode()
    req = urllib.request.Request(url, data=body, headers={**UA, "Authorization": "Bearer " + token, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        rows = json.loads(r.read()).get("rows", [])
    return [{"keys": row.get("keys", []), "clicks": row.get("clicks", 0), "impressions": row.get("impressions", 0),
             "ctr": round(row.get("ctr", 0) * 100, 2), "position": round(row.get("position", 0), 1)} for row in rows]


def psi(url, key, strategy="mobile"):
    q = urllib.parse.urlencode({"url": url, "strategy": strategy, "category": "performance", **({"key": key} if key else {})})
    req = urllib.request.Request("https://www.googleapis.com/pagespeedonline/v5/runPagespeed?" + q, headers=UA)
    with urllib.request.urlopen(req, timeout=90) as r:
        d = json.loads(r.read())
    lh = d.get("lighthouseResult", {})
    a = lh.get("audits", {})
    num = lambda k: (a.get(k) or {}).get("numericValue")
    return {"url": url, "score": round((lh.get("categories", {}).get("performance", {}).get("score") or 0) * 100),
            "lcp_s": round((num("largest-contentful-paint") or 0) / 1000, 2), "cls": round(num("cumulative-layout-shift") or 0, 3),
            "tbt_ms": round(num("total-blocking-time") or 0), "fcp_s": round((num("first-contentful-paint") or 0) / 1000, 2),
            "bytes_kb": round((num("total-byte-weight") or 0) / 1024)}


# ---------------------------------------------------------------- AdSense earnings (read-only)
ADSENSE_PERIODS = ("TODAY", "YESTERDAY", "LAST_7_DAYS", "MONTH_TO_DATE", "LAST_30_DAYS")
ADSENSE_METRICS = ("ESTIMATED_EARNINGS", "PAGE_VIEWS", "IMPRESSIONS", "CLICKS", "PAGE_VIEWS_RPM")


def _adsense_get(token, path, query=None):
    url = "https://adsense.googleapis.com/v2/" + path + ("?" + urllib.parse.urlencode(query, doseq=True) if query else "")
    req = urllib.request.Request(url, headers={**UA, "Authorization": "Bearer " + token})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def adsense(c, max_age=1200):
    """Estimated earnings and traffic from the owner's AdSense account; cached for 20 minutes."""
    ensure(c)
    if not (secret(c, "oauth_refresh") and _get(c, "growth_adsense_granted")):
        return {"connected": False}
    row = c.execute("SELECT payload,fetched FROM growth_snapshots WHERE kind='adsense' ORDER BY day DESC LIMIT 1").fetchone()
    if row:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(row[1])).total_seconds()
        if age < max_age:
            return {**json.loads(row[0]), "connected": True, "fetched": row[1]}
    try:
        token = access_token(c)
        accounts = _adsense_get(token, "accounts").get("accounts", [])
        if not accounts:
            raise ValueError("No AdSense account for this Google sign-in.")
        account = accounts[0]["name"]
        periods = {}
        for period in ADSENSE_PERIODS:
            rep = _adsense_get(token, account + "/reports:generate", {"dateRange": period, "metrics": list(ADSENSE_METRICS)})
            cells = [x.get("value") for x in (rep.get("totals") or {}).get("cells", [])]
            values = dict(zip(ADSENSE_METRICS, cells))
            currency = next((h.get("currencyCode") for h in rep.get("headers", []) if h.get("currencyCode")), None)
            num = lambda k: float(values.get(k) or 0)
            periods[period.lower()] = {"earnings": round(num("ESTIMATED_EARNINGS"), 2), "currency": currency,
                                       "pageviews": int(num("PAGE_VIEWS")), "impressions": int(num("IMPRESSIONS")),
                                       "clicks": int(num("CLICKS")), "rpm": round(num("PAGE_VIEWS_RPM"), 2)}
        payload = {"account": account.split("/")[-1], "periods": periods}
        store(c, datetime.now(timezone.utc).strftime("%Y-%m-%d"), "adsense", payload)
        return {**payload, "connected": True, "fetched": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    except Exception as exc:
        return {"connected": True, "error": _clean(exc)}


# ---------------------------------------------------------------- IndexNow (Bing, Yandex, Seznam, Naver)
def indexnow_key(c):
    key = _get(c, INDEXNOW_KEY)
    if not key:
        import secrets
        key = secrets.token_hex(16)
        _put(c, INDEXNOW_KEY, key)
    return key


def indexnow_submit(c, origin, urls, now=None):
    """Tell IndexNow search engines about pages they have not been told about yet (free, no account)."""
    ensure(c)
    now = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    sent = {r[0] for r in c.execute("SELECT url FROM growth_indexnow")}
    fresh = [u for u in dict.fromkeys(urls) if u.startswith(origin) and u not in sent][:9000]
    if not fresh:
        return {"submitted": 0, "known": len(sent)}
    key = indexnow_key(c)
    if c.in_transaction:
        c.commit()            # never hold a write lock during the network call
    host = urllib.parse.urlsplit(origin).hostname
    body = json.dumps({"host": host, "key": key, "keyLocation": f"{origin}/{key}.txt", "urlList": fresh}).encode()
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body, method="POST",
                                 headers={**UA, "Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            status = r.status
    except urllib.error.HTTPError as exc:
        return {"submitted": 0, "status": exc.code, "error": exc.read(300).decode("utf-8", "replace"), "known": len(sent)}
    if status in (200, 202):
        c.executemany("INSERT OR IGNORE INTO growth_indexnow VALUES(?,?)", ((u, now) for u in fresh))
    return {"submitted": len(fresh) if status in (200, 202) else 0, "status": status, "known": len(sent)}


def psi_detail(url, key, strategy="mobile"):
    """Diagnostics for one page: the LCP element and its phases, the heaviest requests and scripts."""
    q = urllib.parse.urlencode({"url": url, "strategy": strategy, "category": "performance", **({"key": key} if key else {})})
    req = urllib.request.Request("https://www.googleapis.com/pagespeedonline/v5/runPagespeed?" + q, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.loads(r.read())
    a = d.get("lighthouseResult", {}).get("audits", {})
    shown = lambda k: (a.get(k) or {}).get("displayValue")
    lcp = {"breakdown": (a.get("lcp-breakdown-insight") or {}).get("details"),
           "element": (a.get("largest-contentful-paint-element") or {}).get("details")}
    reqs = sorted(((a.get("network-requests") or {}).get("details") or {}).get("items", []), key=lambda i: -(i.get("transferSize") or 0))
    boot = ((a.get("bootup-time") or {}).get("details") or {}).get("items", [])
    return {"score": d.get("lighthouseResult", {}).get("categories", {}).get("performance", {}).get("score"),
            "fcp": shown("first-contentful-paint"), "lcp": shown("largest-contentful-paint"), "tbt": shown("total-blocking-time"),
            "si": shown("speed-index"), "lcp_detail": lcp,
            "largest": [[i.get("url", "")[:120], round((i.get("transferSize") or 0) / 1024)] for i in reqs[:10]],
            "scripts": [[i.get("url", "")[:120], round(i.get("total") or 0), round(i.get("scripting") or 0)] for i in boot[:8]]}


# ---------------------------------------------------------------- sync
def store(c, day, kind, payload):
    c.execute("INSERT INTO growth_snapshots VALUES(?,?,?,?) ON CONFLICT(day,kind) DO UPDATE SET payload=excluded.payload,fetched=excluded.fetched",
              (day, kind, json.dumps(payload, ensure_ascii=False), datetime.now(timezone.utc).isoformat(timespec="seconds")))
    # Commit at once: sync calls Google between stores, and an open write transaction would lock the site database.
    if c.in_transaction:
        c.commit()


def latest(c, kind):
    try:
        row = c.execute("SELECT payload FROM growth_snapshots WHERE kind=? ORDER BY day DESC LIMIT 1", (kind,)).fetchone()
    except sqlite3.Error:
        return None
    return json.loads(row[0]) if row else None


def sync(c, origin, sample_match_path=None, now=None):
    """Pull Search Console and PageSpeed data once. Each source fails independently and records its error."""
    ensure(c)
    now = now or datetime.now(timezone.utc)
    day = now.strftime("%Y-%m-%d")
    errors = {}
    if secret(c, "gsc") or secret(c, "oauth_refresh"):
        try:
            token = access_token(c)
            site = _get(c, KEYS["site"]) or "sc-domain:" + (urllib.parse.urlsplit(origin).hostname or "yalla90.app")
            end = (now - timedelta(days=3)).date()                    # Search Console data lags ~2-3 days
            cur = (end - timedelta(days=27)).isoformat(), end.isoformat()
            prev = (end - timedelta(days=55)).isoformat(), (end - timedelta(days=28)).isoformat()
            store(c, day, "gsc", {
                "range": cur, "previous_range": prev, "site": site,
                "daily": gsc_query(token, site, *cur, ["date"], 100),
                "queries": gsc_query(token, site, *cur, ["query"], 500),
                "queries_prev": gsc_query(token, site, *prev, ["query"], 500),
                "pages": gsc_query(token, site, *cur, ["page"], 200),
                "pages_prev": gsc_query(token, site, *prev, ["page"], 200),
                "pages_7d": gsc_query(token, site, (end - timedelta(days=6)).isoformat(), end.isoformat(), ["page"], 300),
                "page_query": gsc_query(token, site, *cur, ["page", "query"], 1000),
                "countries": gsc_query(token, site, *cur, ["country"], 30),
                "devices": gsc_query(token, site, *cur, ["device"], 5),
                "query_country": gsc_query(token, site, *cur, ["query", "country"], 300),
            })
        except Exception as exc:
            errors["gsc"] = _clean(exc)
    key = secret(c, "psi")
    targets = [origin + "/"] + ([origin + sample_match_path] if sample_match_path else [])
    results, rival_results = [], []
    def test(url, strategy="mobile"):
        for attempt in (1, 2):          # Lighthouse sometimes fails to load a page once; one retry
            try:
                return psi(url, key, strategy)
            except Exception as exc:
                if attempt == 2:
                    raise
                time.sleep(5)

    for url in targets:
        try:
            results.append(test(url))
        except Exception as exc:
            errors["psi"] = _clean(exc)
    for url in rivals(c):
        try:
            rival_results.append(test(url))
        except Exception as exc:
            rival_results.append({"url": url, "error": _clean(exc)})
    # Desktop as well, home pages only: competitors are compared on both screens.
    desktop, rival_desktop = [], []
    for url, bucket in [(targets[0], desktop)] + [(u, rival_desktop) for u in rivals(c)]:
        try:
            bucket.append(test(url, "desktop"))
        except Exception as exc:
            bucket.append({"url": url, "error": _clean(exc)})
    if results or rival_results:
        store(c, day, "psi", {"site": results, "competitors": rival_results,
                              "site_desktop": desktop, "competitors_desktop": rival_desktop})
    store(c, day, "errors", errors)
    return errors


def _clean(exc):
    text = str(exc)
    if isinstance(exc, urllib.error.HTTPError):
        try:
            text = f"HTTP {exc.code}: " + json.loads(exc.read()).get("error", {}).get("message", "")[:200]
        except Exception:
            text = f"HTTP {exc.code}"
    return text[:240]


# ---------------------------------------------------------------- analysis
def _expected_ctr(pos):
    return {1: 28, 2: 15, 3: 10, 4: 7, 5: 5}.get(int(round(pos)), 3)


def report(c, data, now=None):
    """Everything the Growth Center shows, computed from stored snapshots and our own counters."""
    import metrics
    now = now or datetime.now(timezone.utc)
    m = metrics.summary(c, now)
    m = metrics.name_matches(m, data)
    g = latest(c, "gsc") or {}
    p = latest(c, "psi") or {}
    st = status(c) if _has_table(c) else {}

    def tot(rows):
        clicks = sum(r["clicks"] for r in rows)
        imps = sum(r["impressions"] for r in rows)
        pos = sum(r["position"] * r["impressions"] for r in rows) / imps if imps else None
        return {"clicks": clicks, "impressions": imps, "ctr": round(clicks * 100 / imps, 2) if imps else None,
                "position": round(pos, 1) if pos else None}

    queries, prev = g.get("queries", []), {r["keys"][0]: r for r in g.get("queries_prev", [])}
    seo_now, seo_prev = tot(queries), tot(g.get("queries_prev", []))

    # Opportunities from Search Console
    page2 = sorted((q for q in queries if 8 <= q["position"] <= 20 and q["impressions"] >= 30),
                   key=lambda q: -q["impressions"])[:15]
    low_ctr = sorted((q for q in queries if q["position"] <= 5 and q["impressions"] >= 50 and q["ctr"] < _expected_ctr(q["position"]) / 2),
                     key=lambda q: -q["impressions"])[:10]
    zero_click_pages = sorted((r for r in g.get("pages", []) if r["clicks"] == 0 and r["impressions"] >= 50),
                              key=lambda r: -r["impressions"])[:10]
    rising = []
    for q in queries:
        before = prev.get(q["keys"][0])
        base = before["impressions"] if before else 0
        if q["impressions"] >= 20 and q["impressions"] >= base * 1.5 + 10:
            rising.append({**q, "previous_impressions": base, "growth": None if not base else round((q["impressions"] - base) * 100 / base)})
    rising.sort(key=lambda q: -(q["impressions"] - q["previous_impressions"]))

    # Football trends: which clubs/competitions people search for (Search Console) and open (our pages)
    teams = {(v[0] if isinstance(v, list) and v else str(k)).lower(): (v[0] if isinstance(v, list) and v else str(k))
             for k, v in (data or {}).get("teams", {}).items()}
    leagues = {v.get("name", "").lower(): v.get("name", "") for v in (data or {}).get("leagues", {}).values() if v.get("name")}
    entity = {}
    for q in queries:
        text = q["keys"][0].lower()
        for low, name in list(teams.items()) + list(leagues.items()):
            if len(low) >= 4 and low in text:
                e = entity.setdefault(name, {"name": name, "impressions": 0, "clicks": 0, "queries": 0})
                e["impressions"] += q["impressions"]; e["clicks"] += q["clicks"]; e["queries"] += 1
    searched = sorted(entity.values(), key=lambda e: -e["impressions"])[:15]

    # Language demand: query language guess by script and country
    lang_demand = {}
    for row in g.get("query_country", []):
        country = row["keys"][1].upper() if len(row["keys"]) > 1 else "?"
        lang_demand[country] = lang_demand.get(country, 0) + row["impressions"]

    w = m["last_7_days"]
    social_keys = ("tiktok", "instagram", "facebook", "whatsapp", "telegram", "youtube", "x")
    social = {k: w["sources"].get(k, 0) for k in social_keys if w["sources"].get(k)}
    month = m["last_7_days"]
    site_speed = p.get("site", [])
    rivals = p.get("competitors", [])

    opportunities = []
    for q in page2[:6]:
        opportunities.append({"type": "seo", "owner": "EDITOR", "impact": "high",
                              "text": f'"{q["keys"][0]}" is on page 2 (position {q["position"]}, {q["impressions"]} impressions). '
                                      "Strengthen the matching page: better title, more analysis text, internal links.",
                              "ku": f'«{q["keys"][0]}» لە لاپەڕەی ٢ ـی گووگڵە (پلە {q["position"]}، {q["impressions"]} دەرکەوتن). '
                                    "پەڕەکە بەهێزتر بکە: ناونیشانی باشتر، دەقی شیکاری زیاتر، لینکی ناوخۆیی."})
    for q in low_ctr[:4]:
        opportunities.append({"type": "ctr", "owner": "EDITOR", "impact": "high",
                              "text": f'"{q["keys"][0]}" ranks {q["position"]} but only {q["ctr"]}% click. Rewrite the page title and description.',
                              "ku": f'«{q["keys"][0]}» پلەی {q["position"]} ـە بەڵام تەنها {q["ctr"]}٪ کلیک دەکەن. ناونیشان و وەسفی پەڕەکە دووبارە بنووسەوە.'})
    for e in searched[:3]:
        opportunities.append({"type": "trend", "owner": "CMO", "impact": "normal",
                              "text": f'People search "{e["name"]}" a lot ({e["impressions"]} impressions). Prioritise its matches in posts and analysis.',
                              "ku": f'خەڵک زۆر بەدوای «{e["name"]}» دا دەگەڕێن ({e["impressions"]} دەرکەوتن). یارییەکانی لە پۆست و شیکاریدا لە پێشەوە دابنێ.'})
    # Pages losing Google clicks (28 days against the 28 before)
    before_pages = {r["keys"][0]: r for r in g.get("pages_prev", []) if r.get("keys")}
    declining = sorted(({"page": r["keys"][0], "clicks": r["clicks"], "before": before_pages[r["keys"][0]]["clicks"]}
                        for r in g.get("pages", []) if r.get("keys") and r["keys"][0] in before_pages
                        and not re.search(r"/(match|news|analysis)/", urllib.parse.urlsplit(r["keys"][0]).path)   # match pages fade by nature
                        and before_pages[r["keys"][0]]["clicks"] >= 20 and r["clicks"] < before_pages[r["keys"][0]]["clicks"] * .6),
                       key=lambda x: x["clicks"] - x["before"])[:4]
    for d in declining:
        path = urllib.parse.urlsplit(d["page"]).path or "/"
        opportunities.append({"type": "seo", "owner": "EDITOR", "impact": "high", "page": d["page"],
                              "text": f'{path} lost Google clicks ({d["before"]} → {d["clicks"]}). Refresh its content, title and internal links.',
                              "ku": f'پەڕەی {path} کلیکی گووگڵی کەم بووەتەوە ({d["before"]} → {d["clicks"]}). ناوەڕۆک، ناونیشان و لینکی ناوخۆیی نوێ بکەرەوە.'})
    # Searched clubs: point the task at the club's own page and its next match
    by_name = {(v[0] if isinstance(v, list) and v else ""): k for k, v in (data or {}).get("teams", {}).items()}
    upcoming = sorted((data or {}).get("matches", []), key=lambda m: m.get("kickoff", ""))
    for e in searched[:3]:
        tid = by_name.get(e["name"])
        if not tid:
            continue
        nxt = next((m for m in upcoming if tid in (str(m.get("hk")), str(m.get("ak"))) and m.get("hg") is None), None)
        slug = re.sub(r"[^a-z0-9]+", "-", e["name"].lower()).strip("-")
        where = f"/team/{tid}-{slug}" + (f" · /match/{nxt['id']} ({nxt['kickoff'][:16].replace('T', ' ')} UTC)" if nxt else "")
        opportunities.append({"type": "trend", "owner": "EDITOR", "impact": "high" if nxt else "normal",
                              "text": f'Search demand for {e["name"]} ({e["impressions"]} impressions): keep its pages fresh and linked — {where}.',
                              "ku": f'داواکاری گەڕان بۆ {e["name"]} ({e["impressions"]} دەرکەوتن): پەڕەکانی نوێ و بەستراو بهێڵەوە — {where}.'})
    top_country = sorted(lang_demand.items(), key=lambda x: -x[1])[:3]
    for country, imps in top_country:
        opportunities.append({"type": "audience", "owner": "BD", "impact": "normal",
                              "text": f"Search demand from {country}: {imps} impressions. Check that its language version is complete and promoted.",
                              "ku": f"داواکاری گەڕان لە {country}: {imps} دەرکەوتن. دڵنیابە وەشانی زمانەکەی تەواوە و ناسێنراوە."})
    for s in m.get("signals", []):
        opportunities.append({"type": "funnel", "owner": s["roles"][0], "impact": s["level"], "text": s["text"], "ku": s.get("ku")})

    alerts = []
    for r in site_speed:
        if r.get("score", 100) < 50 or r.get("cls", 0) > 0.25 or r.get("lcp_s", 0) > 4:
            alerts.append({"level": "high", "owner": "CTO", "text": f'Speed problem on {r["url"]}: score {r["score"]}, LCP {r["lcp_s"]}s, CLS {r["cls"]}.',
                           "ku": f'کێشەی خێرایی لە {r["url"]}: نمرە {r["score"]}، LCP {r["lcp_s"]}s، CLS {r["cls"]}.'})
    if seo_prev["clicks"] and seo_now["clicks"] < seo_prev["clicks"] * 0.7:
        alerts.append({"level": "high", "owner": "CEO", "text": f'Google clicks fell from {seo_prev["clicks"]} to {seo_now["clicks"]} (28 days).',
                       "ku": f'کلیکی گووگڵ لە {seo_prev["clicks"]} ەوە دابەزی بۆ {seo_now["clicks"]} (٢٨ ڕۆژ).'})
    if not st.get("gsc"):
        alerts.append({"level": "setup", "owner": "CDO", "text": "Search Console is not connected yet (Settings & API).",
                       "ku": "Search Console هێشتا پەیوەست نەکراوە («ڕێکخستنەکان و API»)."})
    if not st.get("psi"):
        alerts.append({"level": "setup", "owner": "CTO", "text": "PageSpeed key not added yet; speed tests run with Google's shared quota.",
                       "ku": "کلیلی PageSpeed هێشتا زیاد نەکراوە؛ تاقیکردنەوەی خێرایی بە سنووری گشتیی گووگڵ دەکرێت."})
    for source, err in (st.get("errors") or {}).items():
        alerts.append({"level": "high", "owner": "CDO", "text": f"{source.upper()} sync error: {err}", "ku": f"هەڵەی نوێکردنەوەی {source.upper()}: {err}"})
    for r in rivals:
        mine = site_speed[0]["score"] if site_speed else None
        if mine is not None and r.get("score") and r["score"] > mine + 10:
            alerts.append({"level": "normal", "owner": "CTO", "text": f'{urllib.parse.urlsplit(r["url"]).hostname} is faster on mobile ({r["score"]} vs {mine}).',
                           "ku": f'{urllib.parse.urlsplit(r["url"]).hostname} لە مۆبایل خێراترە ({r["score"]} بەرامبەر {mine}).'})

    return {
        "generated": now.isoformat(timespec="seconds"), "status": st,
        "overview": {"visitors_7d": w["visitors"], "pageviews_7d": w["pageviews"], "registrations_7d": w["registrations"],
                     "paid_7d": w["funnel"]["paid"], "google": {"now": seo_now, "previous": seo_prev, "range": g.get("range")},
                     "daily_clicks": [{"day": r["keys"][0], "clicks": r["clicks"], "impressions": r["impressions"]} for r in g.get("daily", [])]},
        "seo": {"top_queries": queries[:25], "top_pages": g.get("pages", [])[:15], "page2": page2, "low_ctr": low_ctr,
                "zero_click_pages": zero_click_pages, "devices": g.get("devices", [])},
        "trends": {"rising_queries": rising[:15], "searched_entities": searched, "top_match_pages": m.get("top_matches_7d", [])},
        "social": {"visits_7d": social, "share_cards_7d": w["community"]["share_cards"], "referral_signups_7d": w["community"]["referral_signups"],
                   "sources_7d": w["sources"]},
        "audience": {"countries_site_7d": w["countries"], "countries_google": [{"country": r["keys"][0].upper(), "clicks": r["clicks"], "impressions": r["impressions"]} for r in g.get("countries", [])[:15]],
                     "visitor_to_signup_pct": round(w["registrations"] * 100 / w["visitors"], 2) if w["visitors"] else None},
        "competitors": {"site": site_speed, "rivals": rivals},
        "opportunities": opportunities[:25], "alerts": alerts,
    }


ROLE = {"CEO": ("overview", "alerts", "opportunities"), "CMO": ("social", "trends", "audience", "opportunities"),
        "EDITOR": ("seo", "trends", "opportunities"), "CDO": ("status", "alerts"), "CTO": ("competitors", "alerts"),
        "BD": ("audience",), "CPO": ("overview", "audience"), "CFO": ("overview",), "QA": ("alerts",), "CRO": ("alerts",),
        "COO": ("alerts",), "CCO": ()}


def for_role(role, rep):
    if not rep:
        return None
    view = {k: rep[k] for k in ROLE.get(role, ()) if k in rep}
    if "opportunities" in view:
        view["opportunities"] = [o for o in rep["opportunities"] if o["owner"] == role or role == "CEO"][:10]
    if "alerts" in view:
        view["alerts"] = [a for a in rep["alerts"] if a["owner"] == role or role in ("CEO", "QA", "CRO", "COO")][:10]
    view["mine"] = [o["text"] for o in rep["opportunities"] if o["owner"] == role][:8] + \
                   [a["text"] for a in rep["alerts"] if a["owner"] == role][:5]
    return view
