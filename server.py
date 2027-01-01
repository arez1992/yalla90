#!/usr/bin/env python3
"""Website server: serves the site, member accounts, USDT payments through NOWPayments, premium predictions.

Run:        uvicorn server:app --host 0.0.0.0 --port 8000
Admin page: https://your-site/admin   (log in with an administrator account)
CLI:        python server.py create-admin someone@example.com
            python server.py make-admin someone@example.com
            python server.py grant someone@example.com 30      (give 30 premium days by hand)
            python server.py users                             (list members)

Environment (see .env.example): SECRET_KEY, PUBLIC_URL, ADMIN_EMAIL. API keys and prices can be set in .env
or later on the admin page (admin page values win).
"""
import asyncio, base64, logging, datetime as dt, hashlib, hmac, json, os, re, secrets, sqlite3, sys, threading, time, urllib.error, urllib.parse, urllib.request
from contextlib import closing
from pathlib import Path

import config
import archive_policy
import seo
import league_seo
import legal
import geo
import community
import analysis_release

HERE_ = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("PUBLIC_DIR", os.path.join(HERE_, "private", "public"))   # built pages live on the volume

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(HERE, "private", "site.db"))
os.environ.setdefault("DB_PATH", DB_PATH)        # the Corporate Centre reads published News reports from here
PREMIUM_FILE = os.path.join(HERE, "private", "premium.json")
SECRET_KEY = os.environ.get("SECRET_KEY", "")
PUBLIC_URL = os.environ.get("PUBLIC_URL", "http://localhost:8000").rstrip("/")
NP_BASE = os.environ.get("NOWPAYMENTS_BASE", "https://api.nowpayments.io/v1").rstrip("/")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "").strip().lower()
STATUS_FILE = os.path.join(HERE, "private", "status.json")
TOKEN_DAYS = 60


# --------------------------------------------------------------- database
def db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c


# ISO 3166-1 alpha-2, from the Debian iso-codes dataset. No inference from IP.
ACCOUNT_COUNTRIES = frozenset(("AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW").split())


def country_selection_enabled():
    return community.release_enabled() or os.environ.get("YALLA90_V31_COUNTRY") == "1"


def selected_country(body):
    value = body.get("country") if isinstance(body, dict) else None
    if not isinstance(value, str) or value not in ACCOUNT_COUNTRIES:
        raise HTTPException(400, "country_required")
    return value


def init_db():
    with closing(db()) as c, c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, pw TEXT NOT NULL,
          premium_until TEXT, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS payments(
          order_id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, plan TEXT NOT NULL, amount REAL NOT NULL,
          invoice_id TEXT, payment_id TEXT, status TEXT NOT NULL, credited INTEGER NOT NULL DEFAULT 0,
          created TEXT NOT NULL, updated TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS analysis_media(fixture TEXT PRIMARY KEY, url TEXT NOT NULL, added_by INTEGER NOT NULL, added TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS visits(day TEXT NOT NULL, h TEXT NOT NULL, lang TEXT, PRIMARY KEY(day, h));
        CREATE TABLE IF NOT EXISTS visit_quality(day TEXT NOT NULL, h TEXT NOT NULL, pages INTEGER NOT NULL DEFAULT 0,
                                                 js INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(day, h));
        CREATE TABLE IF NOT EXISTS pageviews(day TEXT PRIMARY KEY, n INTEGER NOT NULL);
        """)
        import metrics, referral
        metrics.ensure(c)
        referral.ensure(c)
        cols = [r[1] for r in c.execute("PRAGMA table_info(users)")]
        if "is_admin" not in cols:
            c.execute("ALTER TABLE users ADD COLUMN is_admin INTEGER NOT NULL DEFAULT 0")
        if "plan" not in cols:
            c.execute("ALTER TABLE users ADD COLUMN plan TEXT")        # week / month / year / custom / gift
        if "note" not in cols:
            c.execute("ALTER TABLE users ADD COLUMN note TEXT")
        if "account_country" not in cols:
            c.execute("ALTER TABLE users ADD COLUMN account_country TEXT")
        if "account_country_at_registration" not in cols:
            c.execute("ALTER TABLE users ADD COLUMN account_country_at_registration TEXT")
        if "country" not in cols:
            c.execute("ALTER TABLE users ADD COLUMN country TEXT")
        if "country" not in [r[1] for r in c.execute("PRAGMA table_info(visits)")]:
            c.execute("ALTER TABLE visits ADD COLUMN country TEXT")
        c.executescript("""
        CREATE TABLE IF NOT EXISTS chats(
          id TEXT PRIMARY KEY, secret TEXT NOT NULL, user_id INTEGER, name TEXT, email TEXT, lang TEXT,
          status TEXT NOT NULL DEFAULT 'open', unread_admin INTEGER NOT NULL DEFAULT 0, unread_user INTEGER NOT NULL DEFAULT 0,
          created TEXT NOT NULL, updated TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS messages(
          id INTEGER PRIMARY KEY, chat_id TEXT NOT NULL, sender TEXT NOT NULL, body TEXT NOT NULL, created TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS messages_chat ON messages(chat_id, id);
        CREATE TABLE IF NOT EXISTS legal_publications(
          id INTEGER PRIMARY KEY, version TEXT NOT NULL UNIQUE, fields TEXT NOT NULL,
          copy TEXT NOT NULL, published_at TEXT NOT NULL, published_by INTEGER NOT NULL,
          renewal_floor INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS legal_renewals(
          user_id INTEGER NOT NULL, account_created TEXT NOT NULL, publication_id INTEGER NOT NULL,
          accepted_at TEXT NOT NULL, language TEXT NOT NULL,
          PRIMARY KEY(user_id, account_created, publication_id));
        """)
        if (os.environ.get("YALLA90_V3_PRIVATE_TEST") == "1" or analysis_release.enabled()
                or os.environ.get("YALLA90_V3_PUBLIC_PROFILE_RELEASE")=="1" or community.release_enabled()):
            c.executescript(community.SCHEMA)
            community.migrate(c)
        # Serialize additive migrations so concurrent startups cannot add the same column.
        c.execute("BEGIN IMMEDIATE")
        for table in ("users", "payments"):
            columns = {row["name"] for row in c.execute(f"PRAGMA table_info({table})")}
            for column in ("consent_at", "consent_version", "consent_language"):
                if column not in columns:
                    c.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")
        if "provider" not in {row["name"] for row in c.execute("PRAGMA table_info(payments)")}:
            c.execute("ALTER TABLE payments ADD COLUMN provider TEXT")      # NULL = NOWPayments (USDT), 'paypal'



# --------------------------------------------------------------- settings (admin page values override .env)
ENV_DEFAULTS = {
    "api_football_key": lambda: os.environ.get("API_FOOTBALL_KEY", ""),
    "np_api_key": lambda: os.environ.get("NOWPAYMENTS_API_KEY", ""),
    "np_ipn_secret": lambda: os.environ.get("NOWPAYMENTS_IPN_SECRET", ""),
    "pay_currency": lambda: config.PAY_CURRENCY,
    "plans": lambda: json.dumps(config.PLANS),
    "free_per_day": lambda: str(config.FREE_PER_DAY),
    "build_every_hours": lambda: os.environ.get("BUILD_EVERY_HOURS", "6"),
    "live_every_min": lambda: str(config.LIVE_EVERY_MIN),
    "tg_token": lambda: os.environ.get("TELEGRAM_BOT_TOKEN", ""),
    "tg_chat": lambda: os.environ.get("TELEGRAM_CHAT_ID", ""),
    "paypal_client_id": lambda: os.environ.get("PAYPAL_CLIENT_ID", ""),
    "paypal_secret": lambda: os.environ.get("PAYPAL_CLIENT_SECRET", ""),
    "paypal_webhook_id": lambda: os.environ.get("PAYPAL_WEBHOOK_ID", ""),
    "paypal_mode": lambda: os.environ.get("PAYPAL_MODE", "live"),
    "free_mode": lambda: os.environ.get("FREE_MODE", "0"),          # production: FREE_MODE=1 (Railway variable)
    "blog_author": lambda: os.environ.get("BLOG_AUTHOR", ""),
    "blog_author_bio": lambda: os.environ.get("BLOG_AUTHOR_BIO", ""),
}
SECRET_SETTINGS = {"api_football_key", "np_api_key", "np_ipn_secret", "tg_token", "paypal_client_id", "paypal_secret", "paypal_webhook_id"}


def free_mode():
    """The whole site is free (AdSense pays for it): every prediction and Explore section for everyone, no account
    needed, no payment screens. Premium code stays in place; the admin switch brings it back."""
    return setting("free_mode") != "0"


def paypal_cfg():
    """PayPal keys from the admin page, or None while PayPal is not set up."""
    cid, sec = setting("paypal_client_id"), setting("paypal_secret")
    if not cid or not sec:
        return None
    mode = setting("paypal_mode")
    return {"client_id": cid, "secret": sec, "webhook_id": setting("paypal_webhook_id"),
            "mode": mode if mode in ("live", "sandbox") else "live"}


def setting(key):
    try:
        with closing(db()) as c:
            r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        if r and r["value"] != "":
            return r["value"]
    except sqlite3.Error:
        pass
    return ENV_DEFAULTS[key]()


def plans():
    try:
        p = json.loads(setting("plans"))
        return {k: {"days": int(v["days"]), "price": round(float(v["price"]), 2)} for k, v in p.items()
                if k in ("week", "month", "year")}
    except Exception:
        return config.PLANS


def now_utc():
    return dt.datetime.now(dt.timezone.utc)


def iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


# --------------------------------------------------------------- passwords and tokens
def hash_pw(pw):
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(h).decode()


def check_pw(pw, stored):
    try:
        _, s, h = stored.split("$")
        got = hashlib.scrypt(pw.encode(), salt=base64.b64decode(s), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(got, base64.b64decode(h))
    except Exception:
        return False


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def make_token(uid):
    body = _b64(json.dumps({"u": uid, "e": int(time.time()) + TOKEN_DAYS * 86400}).encode())
    sig = _b64(hmac.new(SECRET_KEY.encode(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}"


def read_token(tok):
    try:
        body, sig = tok.split(".")
        good = _b64(hmac.new(SECRET_KEY.encode(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, good):
            return None
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        return data["u"] if data["e"] > time.time() else None
    except Exception:
        return None


# --------------------------------------------------------------- NOWPayments
def js_stringify(o):
    """JSON exactly as JavaScript's JSON.stringify writes it, keys sorted (NOWPayments signs it this way)."""
    if isinstance(o, dict):
        return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + js_stringify(o[k]) for k in sorted(o)) + "}"
    if isinstance(o, list):
        return "[" + ",".join(js_stringify(v) for v in o) + "]"
    if isinstance(o, bool) or o is None:
        return json.dumps(o)
    if isinstance(o, float):
        if o != o or o in (float("inf"), float("-inf")):
            return "null"
        if o.is_integer() and abs(o) < 1e21:
            return str(int(o))
        r = repr(o)
        if "e" in r:  # JS writes 1e-7 / 1.5e+21
            m, e = r.split("e")
            r = f"{m}e{'+' if int(e) > 0 else '-'}{abs(int(e))}"
        return r
    if isinstance(o, int):
        return str(o)
    return json.dumps(o, ensure_ascii=False)


def verify_ipn(raw, sig):
    secret = setting("np_ipn_secret")
    if not secret or not sig:
        return False
    try:
        payload = json.loads(raw)
    except Exception:
        return False
    want = hmac.new(secret.strip().encode(), js_stringify(payload).encode(), hashlib.sha512).hexdigest()
    return hmac.compare_digest(want, sig.strip().lower())


def np_create_invoice(order_id, amount, description):
    body = {
        "price_amount": amount, "price_currency": "usd", "pay_currency": setting("pay_currency"),
        "order_id": order_id, "order_description": description,
        "ipn_callback_url": f"{PUBLIC_URL}/api/ipn",
        "success_url": f"{PUBLIC_URL}/#paid", "cancel_url": f"{PUBLIC_URL}/",
    }
    req = urllib.request.Request(f"{NP_BASE}/invoice", data=json.dumps(body).encode(), method="POST",
                                 headers={"x-api-key": setting("np_api_key"), "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def np_min_usd():
    """Smallest payment NOWPayments accepts for our coin, in USD (None if unknown)."""
    cur = setting("pay_currency")
    try:
        d = _get_json(f"{NP_BASE}/min-amount?currency_from={cur}&currency_to={cur}&fiat_equivalent=usd",
                      {"x-api-key": setting("np_api_key")})
        v = d.get("fiat_equivalent")
        return float(v) if v is not None else None
    except Exception as e:
        print(f"NOWPayments min-amount check failed: {e}", file=sys.stderr)
        return None


def credit(c, order):
    """Add the plan's days to the member's premium time (from now, or from the current end if still active)."""
    plan = plans().get(order["plan"]) or config.PLANS.get(order["plan"])
    if not plan or order["credited"]:
        return
    # claim the order first: two IPNs arriving together (confirmed + finished) can never add the days twice
    if not c.execute("UPDATE payments SET credited=1 WHERE order_id=? AND credited=0", (order["order_id"],)).rowcount:
        return
    u = c.execute("SELECT premium_until FROM users WHERE id=?", (order["user_id"],)).fetchone()
    start = max(now_utc(), parse(u["premium_until"]) or now_utc())
    c.execute("UPDATE users SET premium_until=?, plan=? WHERE id=?", (iso(start + dt.timedelta(days=plan["days"])), order["plan"], order["user_id"]))
    try:     # which Telegram post (if any) this purchase came from
        c.execute(TG_ORDER)
        row = c.execute("SELECT kind FROM tg_order WHERE order_id=?", (order["order_id"],)).fetchone()
        if row:
            import metrics
            metrics.bump(c, "tg_premium", row[0])
    except sqlite3.Error:
        pass


# --------------------------------------------------------------- daily prediction builds
_build_lock = threading.Lock()


PUBLIC_INDEX = os.path.join(os.environ["PUBLIC_DIR"], "index.html")


def build_due():
    """Rebuild when predictions are old, the built page is missing, or the site's code/design changed."""
    try:
        built = min(os.path.getmtime(PREMIUM_FILE), os.path.getmtime(PUBLIC_INDEX))
        hours = float(setting("build_every_hours") or 6)
    except (OSError, ValueError):
        return True
    code = max(os.path.getmtime(os.path.join(HERE, f)) for f in ("template.html", "i18n.js", "model.py", "predict.py"))
    return time.time() - built > hours * 3600 or code > built


def read_status():
    try:
        with open(STATUS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def write_status(st):
    os.makedirs(os.path.dirname(STATUS_FILE), exist_ok=True)
    with open(STATUS_FILE, "w", encoding="utf-8") as f:
        json.dump(st, f)


def build_now():
    if not _build_lock.acquire(blocking=False):
        return
    st = read_status()
    st.update({"running": True, "started": iso(now_utc())})
    write_status(st)
    t0 = time.time()
    try:
        import predict
        os.environ["API_FOOTBALL_KEY"] = setting("api_football_key")
        config.FREE_PER_DAY = int(setting("free_per_day") or config.FREE_PER_DAY)
        config.PLANS = plans()
        info = predict.run()
        st.update({"ok": True, "error": None, "info": info, "last_ok": iso(now_utc())})
    except Exception as e:
        print(f"build failed: {e}", file=sys.stderr)
        st.update({"ok": False, "error": f"{type(e).__name__}: {e}"[:500]})
    finally:
        st.update({"running": False, "finished": iso(now_utc()), "seconds": round(time.time() - t0, 1)})
        write_status(st)
        _build_lock.release()


BACKUP_DIR = os.path.join(os.path.dirname(DB_PATH), "backups")


def snapshot_db(dest):
    """Consistent copy of the live database (safe while the site is running)."""
    with closing(db()) as src, closing(sqlite3.connect(dest)) as dst:
        src.backup(dst)


def daily_backup():
    """Daily copies of the site and Corporate Centre databases (7 days kept), then a restore drill."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    day = f"{now_utc():%Y-%m-%d}"
    name = os.path.join(BACKUP_DIR, f"site-{day}.db")
    if not os.path.exists(name):
        snapshot_db(name)
        corp = Path(DB_PATH).parent / "corporate-v1.sqlite"
        if corp.exists():
            with closing(sqlite3.connect(corp, timeout=30)) as src, closing(sqlite3.connect(os.path.join(BACKUP_DIR, f"corporate-{day}.db"))) as dst:
                src.backup(dst)
        for prefix in ("site-", "corporate-"):
            old = sorted(f for f in os.listdir(BACKUP_DIR) if f.startswith(prefix) and f.endswith(".db"))
            for f in old[:-7]:                 # keep the last 7 days
                os.remove(os.path.join(BACKUP_DIR, f))
        restore_drill(name)


def restore_drill(backup):
    """OPS-01: prove the backup can be restored. Copy it to a scratch file, open it as a database, run SQLite's
    integrity check and compare the key tables with the live site. The result is kept for the CTO's monitor."""
    import shutil, tempfile
    result = {"at": iso(now_utc()), "file": os.path.basename(backup), "ok": False}
    try:
        result["size_mb"] = round(os.path.getsize(backup) / 1e6, 1)
        with tempfile.TemporaryDirectory(dir=BACKUP_DIR) as tmp:
            scratch = os.path.join(tmp, "restore-test.db")
            shutil.copyfile(backup, scratch)
            with closing(sqlite3.connect(scratch)) as r, closing(db()) as live:
                result["integrity"] = r.execute("PRAGMA integrity_check").fetchone()[0]
                tables = {}
                for t in ("users", "payments", "settings", "news_reports", "fan_picks"):
                    try:
                        tables[t] = [r.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0],
                                     live.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]]
                    except sqlite3.Error:
                        pass
                result["tables"] = tables
                # a restored copy may be a day older, never larger than live and never empty where live has data
                result["ok"] = result["integrity"] == "ok" and all(b <= l and (b > 0 or l == 0) or l - b < 50
                                                                    for b, l in tables.values())
    except Exception as e:
        result["error"] = type(e).__name__
    with closing(db()) as c, c:
        c.execute("INSERT INTO settings VALUES('backup_check',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                  (json.dumps(result),))
    return result


# --------------------------------------------------------------- live scores
def _public_kickoffs():
    """Kick-off times of every match on the site (upcoming list + prediction archive)."""
    out = {}
    try:
        with open(os.path.join(os.environ["PUBLIC_DIR"], "data.json"), encoding="utf-8") as f:
            pub = json.load(f)
        out.update({str(m["id"]): m["kickoff"] for m in pub.get("matches", [])})
        leagues = set(pub.get("leagues", {}))
    except (OSError, ValueError):
        leagues = set()
    import predict
    for mid, a in predict.load_archive().items():
        if a.get("hg") is None:
            out[mid] = a["kickoff"]
            leagues.add(a["league"])
    return out, leagues


def live_tick(now=None, fetch=None):
    """One request per UTC day that has a match in play (or just finished); nothing when no match is on."""
    import predict, sources
    now = now or now_utc()
    key = setting("api_football_key")
    if not key and fetch is None:
        return {"skipped": "no key"}
    kick, leagues = _public_kickoffs()
    live = sources.load_live()
    lo, hi = iso(now - dt.timedelta(hours=6)), iso(now + dt.timedelta(minutes=3))
    active = [k for mid, k in kick.items() if lo <= k <= hi and not (live.get(mid) or {}).get("ft")]
    st = read_status().get("live", {})
    today = now.strftime("%Y-%m-%d")
    if st.get("day") != today:
        st = {"day": today, "calls": 0}
    if not active:
        st.update({"last_check": iso(now), "active": 0})
        _save_live_status(st)
        return {"active": 0}
    days = sorted({k[:10] for k in active})
    if fetch is None:
        api = sources.ApiFootball(key)
        fetch = lambda d: sources.fetch_live(api, d, leagues)
    try:
        fresh = fetch(days)
    except Exception as e:
        st.update({"last_check": iso(now), "error": str(e)[:200]})
        _save_live_status(st)
        return {"error": str(e)}
    before = {k: dict(live.get(k) or {}) for k in fresh}
    live.update(fresh)
    threading.Thread(target=_push_live, args=(before, fresh), daemon=True).start()
    cutoff = iso(now - dt.timedelta(days=3))
    live = {k: v for k, v in live.items() if (v.get("ko") or "") >= cutoff}
    sources.save_live(live)
    # finished matches: attach the final score to the published prediction right away
    if _build_lock.acquire(blocking=False):
        try:
            arch, changed = predict.load_archive(), False
            for mid, v in fresh.items():
                if mid in arch:
                    previous = arch[mid].copy()
                    archive_policy.settle_live(arch[mid], v, now)
                    changed |= previous != arch[mid]
            if changed:
                predict.save_archive(arch)
        finally:
            _build_lock.release()
    st.update({"last_check": iso(now), "last_fetch": iso(now), "active": len(active), "calls": st.get("calls", 0) + len(days), "error": None})
    _save_live_status(st)
    return {"active": len(active), "days": days, "updated": len(fresh)}


def _save_live_status(st):
    s = read_status()
    s["live"] = st
    write_status(s)


def telegram_channel_loop():
    """YALLA90 Telegram channel: due posts every 2 minutes (live goals need it) (off unless TELEGRAM_CHANNEL_POSTS=1, see telegram_channel.py)."""
    import telegram_channel
    time.sleep(90)
    while True:
        if telegram_channel.enabled():
            try:
                data, _ = public_snapshot()
                with closing(db()) as c:
                    telegram_channel.FREE = free_mode()
                    telegram_channel.tick(c, data, now_utc(), PUBLIC_URL, Path(DB_PATH).parent / "share-cards")
                    try:
                        import tgapp
                        tgapp.notify_tick(c, data or {}, now_utc(), PUBLIC_URL, telegram_channel._call)
                    except Exception as e:
                        print(f"telegram notifications: {e}", file=sys.stderr)
                    try:
                        telegram_channel.setup_menu(PUBLIC_URL)
                    except Exception as e:
                        print(f"telegram menu button: {e}", file=sys.stderr)
                    try:
                        telegram_channel.record_members(c, now_utc())
                    except Exception as e:
                        print(f"telegram channel members: {e}", file=sys.stderr)
            except Exception as e:
                print(f"telegram channel: {e}", file=sys.stderr)
        time.sleep(120)


_FANTASY_LIVE = [0.0]


def match_live_loop():
    """Fast pass for live matches (between the 10-minute scheduler runs): their full records (goal events,
    line-ups, statistics) are refreshed every ~2.5 minutes with one batched API request per 20 matches."""
    import match_data
    time.sleep(60)
    while True:
        try:
            data, _ = public_snapshot()
            rows = match_data.live_window(seo.fixtures(data or {}).values(), now_utc())
            if rows:
                n = match_data.collect(setting("api_football_key"), rows, batch_only=True)
                if not n:
                    print(f"match live pass: {len(rows)} live/near matches, nothing refreshed {match_data.LAST.get('skip') or ''}",
                          file=sys.stderr)
            if time.time() - _FANTASY_LIVE[0] >= 300:      # YALLA90 Fantasy: provisional points every 5 minutes
                _FANTASY_LIVE[0] = time.time()
                import fantasy
                with closing(db()) as c, c:
                    fantasy.live_pass(c, now_utc())
        except Exception as e:
            print(f"match live pass: {e}", file=sys.stderr)
        time.sleep(match_data.LIVE_EVERY)


def live_loop():
    while True:
        try:
            every = int(setting("live_every_min") or 0)
        except ValueError:
            every = 5
        if every > 0:
            try:
                live_tick()
            except Exception as e:
                print(f"live: {e}", file=sys.stderr)
        time.sleep(max(every, 1) * 60)


def instagram_embeds(data):
    """Every two hours: attach the clubs' own Instagram posts (official embed) to the daily analyses.
    Turn off with setting analysis_instagram_auto=0."""
    def stored(key):
        with closing(db()) as c:
            row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row[0] if row else ""
    if stored("analysis_instagram_auto") == "0":
        return
    last = stored("analysis_instagram_last")
    now = now_utc()
    if last and last > iso(now - dt.timedelta(hours=2)):
        return
    import auto_analysis, instagram_auto
    with closing(db()) as c, c:
        c.execute("INSERT OR REPLACE INTO settings VALUES('analysis_instagram_last',?)", (iso(now),))
        n = instagram_auto.run(c, data, auto_analysis.picked_ids(data), Path(DB_PATH).parent / "corporate-v1.sqlite", now)
    if n:
        print(f"analysis: {n} Instagram embeds attached", file=sys.stderr)


_NEWS_LAST = [0.0]


_TRANSFERS_LAST = [0.0]


_SEO_LAST = [0.0]


def _seo_tick(force=False):
    """EDITOR's SEO assistant: once a day propose better Google titles (AI, budgeted) and measure live ones."""
    if not force and time.time() - _SEO_LAST[0] < 6 * 3600:
        return {"skipped": True}
    _SEO_LAST[0] = time.time()
    try:
        import seo_assist, learning, transfers
        from corporate import core as corporate_core
        corp = Path(DB_PATH).parent / "corporate-v1.sqlite"
        store = corporate_core.Store(corp) if corp.exists() else None
        base = f"http://127.0.0.1:{os.environ.get('PORT', '8000')}"
        with closing(db()) as c:
            seo_assist.ensure(c)
            seo_assist.evaluate(c, store)
            if store is None or not learning.ai_allowed(store):
                return {"made": [], "ai": False}
            now = now_utc()
            call = lambda prompt: transfers.ai_call(store, prompt, now, role="EDITOR", title="SEO · title rewritten",
                                                    objective="SEO assistant", output=2000, thinking=2000, occurrence="seo:ai:")
            made = seo_assist.run(c, store, base, call)
        if made:
            print(f"seo: {len(made)} proposals", file=sys.stderr)
        return {"made": made, "ai": True}
    except Exception as e:
        print(f"seo: {type(e).__name__}", file=sys.stderr)
        return {"error": type(e).__name__}


_ROUNDS_LAST = [0.0]


def _rounds_tick(data):
    """Weekly round reports: check hourly whether a league round has just been completed."""
    if time.time() - _ROUNDS_LAST[0] < 3600:
        return
    _ROUNDS_LAST[0] = time.time()
    try:
        import round_reports
        with closing(db()) as c, c:
            made = round_reports.run(c, data)
        if made:
            print(f"rounds: {made} round reports published", file=sys.stderr)
    except Exception as e:
        print(f"rounds: {type(e).__name__}", file=sys.stderr)


def _push_match(data, mid):
    m = seo.fixtures(data).get(str(mid))
    if not m:
        return None
    teams = data.get("teams") or {}
    return str(m["hk"]), str(m["ak"]), (teams.get(str(m["hk"])) or [m.get("home", "")])[0], (teams.get(str(m["ak"])) or [m.get("away", "")])[0]


def _tg_follow_dispatch(items):
    """The same club events, as YALLA90 bot messages to people who follow the club in the Telegram Mini App."""
    if not items or not os.environ.get("TELEGRAM_CHANNEL_BOT_TOKEN"):
        return
    try:
        import tg_follow, telegram_channel
        with closing(db()) as c:
            tg_follow.dispatch(c, items, PUBLIC_URL, iso(now_utc()), telegram_channel._call)
    except Exception as e:
        print(f"tg follows: {type(e).__name__}: {e}", file=sys.stderr)


def _push_live(before, fresh):
    """Kick-off / goal / full-time notifications for followed clubs."""
    try:
        import webpush, club_pages
        data, _ = public_snapshot()
        if not data:
            return
        items = []
        for mid, kind, hg, ag in webpush.events(before, fresh):
            info = _push_match(data, mid)
            if not info:
                continue
            hk, ak, home, away = info
            icon = club_pages.crest_url(hk, data)
            build = (lambda kind, home, away, hg, ag, mid, icon: lambda lang: webpush.message(
                lang, kind, home, away, hg, ag, seo.path(lang, mid), icon))(kind, home, away, hg, ag, mid, icon)
            items.append((f"{mid}|{kind}|{hg}-{ag}", (hk, ak), build))
        webpush.dispatch(DB_PATH, items, PUBLIC_URL, iso(now_utc()))
        _tg_follow_dispatch(items)
    except Exception as e:
        print(f"push: {type(e).__name__}", file=sys.stderr)


def _push_analysis(data):
    """A new pre-match analysis for a followed club: one notification per match."""
    try:
        import webpush, auto_analysis, club_pages
        now = now_utc()
        items = []
        for mid in auto_analysis.picked_ids(data):
            m = seo.fixtures(data).get(str(mid))
            if not m or m.get("hg") is not None or not (iso(now) < m["kickoff"] <= iso(now + dt.timedelta(hours=30))):
                continue
            hk, ak, home, away = _push_match(data, mid)
            build = (lambda home, away, mid, icon: lambda lang: webpush.message(
                lang, "analysis", home, away, 0, 0, ("" if lang == "en" else f"/lang/{lang}") + f"/analysis/match/{mid}", icon))(
                home, away, mid, club_pages.crest_url(hk, data))
            items.append((f"{mid}|analysis", (hk, ak), build))
        webpush.dispatch(DB_PATH, items, PUBLIC_URL, iso(now))
        _tg_follow_dispatch(items)
    except Exception as e:
        print(f"push analysis: {type(e).__name__}", file=sys.stderr)


def _transfers_tick(data):
    """Transfer News desk: every 10 minutes check whether sources, official data or the editor are due."""
    import transfers
    if time.time() - _TRANSFERS_LAST[0] < 600:
        return
    _TRANSFERS_LAST[0] = time.time()
    try:
        from corporate import core as corporate_core
        corp = Path(DB_PATH).parent / "corporate-v1.sqlite"
        with closing(db()) as c:
            out = transfers.run(c, data or {}, corporate_core.Store(corp) if corp.exists() else None)
            c.commit()
        if out["published"]:
            print(f"transfers: {len(out['published'])} stories published", file=sys.stderr)
    except Exception:
        logging.getLogger("yalla90").exception("transfer desk failed")


_INTEL_DAY = [None]


def _intel_tick(data):
    """Football Intelligence desk: once a day CDO audits the data, QA checks the figures, EDITOR confirms publication."""
    import intel
    day = now_utc().date().isoformat()
    if _INTEL_DAY[0] == day or now_utc().hour < 6:
        return
    _INTEL_DAY[0] = day
    try:
        from corporate import core as corporate_core
        corp = Path(DB_PATH).parent / "corporate-v1.sqlite"
        if corp.exists():
            intel.desk(corporate_core.Store(corp), data or {}, auto_analysis.premium_loader(PREMIUM_FILE)(), now_utc())
    except Exception:
        logging.getLogger("yalla90").exception("intelligence desk failed")


_V2_LAST = [0.0]


_WK_DAY = [""]
_PW_STATE = {"gen": None, "at": 0.0}


def _awards_tick():
    """YALLA90 Football Awards: score newly finished matches (kept beyond the 7-day cache) and publish complete weeks."""
    import awards, match_data, predict
    with closing(db()) as c, c:
        awards.ingest(c, match_data.path(), predict.load_archive())
        awards.publish_due(c, now_utc())


TEAM_REGISTRY = "CREATE TABLE IF NOT EXISTS team_registry(tid TEXT PRIMARY KEY, row TEXT NOT NULL, league TEXT, lmeta TEXT, seen TEXT NOT NULL)"


def _remember_teams(data):
    """Keep every team we have shown (name, crest, last league) so its pages don't turn into 404s later."""
    import club_pages
    teams, leagues = (data or {}).get("teams") or {}, (data or {}).get("leagues") or {}
    if not teams:
        return
    t = iso(now_utc())
    with closing(db()) as c, c:
        c.execute(TEAM_REGISTRY)
        for tid in club_pages.known_teams(data):
            lid, _ = club_pages.team_league(data, tid)
            c.execute("INSERT INTO team_registry(tid,row,league,lmeta,seen) VALUES(?,?,?,?,?) ON CONFLICT(tid) DO UPDATE SET "
                      "row=excluded.row,league=COALESCE(excluded.league,team_registry.league),lmeta=COALESCE(excluded.lmeta,team_registry.lmeta),seen=excluded.seen",
                      (tid, json.dumps(teams[tid], ensure_ascii=False), lid, json.dumps(leagues.get(lid)) if lid and leagues.get(lid) else None, t))


def _registered_team(tid):
    """(row, league id, league meta) for a team that is no longer in the current data, or None."""
    try:
        with closing(db()) as c:
            c.execute(TEAM_REGISTRY)
            r = c.execute("SELECT row,league,lmeta FROM team_registry WHERE tid=?", (str(tid),)).fetchone()
    except sqlite3.Error:
        return None
    return (json.loads(r[0]), r[1], json.loads(r[2]) if r[2] else None) if r else None


_ARCHIVE_CACHE = {"at": 0.0, "data": {}}


def _old_match_target(language, match_id):
    """A match that left the data window and has no report: its home club's page (then the away club's), never a 404."""
    import club_pages, predict
    if time.time() - _ARCHIVE_CACHE["at"] > 600:
        _ARCHIVE_CACHE.update(at=time.time(), data=predict.load_archive() or {})
    row = _ARCHIVE_CACHE["data"].get(str(match_id)) or {}
    data, _ = public_snapshot()
    teams = (data or {}).get("teams") or {}
    for k in ("hk", "ak"):
        tid = str(row.get(k) or "")
        if not tid.isdigit():
            continue
        team = teams.get(tid) or (_registered_team(tid) or [None])[0]
        if team:
            return club_pages.team_path(language, tid, team[0])
    return None


def _fantasy_tick(data):
    """YALLA90 Fantasy: fixtures and deadlines, frozen squads, real points, team scores, daily prices, monthly rewards."""
    import fantasy
    matches = list((data or {}).get("matches") or []) + list((data or {}).get("past") or [])
    with closing(db()) as c, c:
        out = fantasy.tick(c, matches, now_utc())
    if any(out.values()):
        print(f"[fantasy] {out}", flush=True)


_DIAG = [False]


def _v2_tick(data):
    """Managers V2: every 30 minutes each manager checks its part of YALLA90 from real data."""
    import managers_v2
    if time.time() - _V2_LAST[0] < 1800:
        return
    _V2_LAST[0] = time.time()
    _storage_guard()
    if not _DIAG[0]:
        _DIAG[0] = True
        _blog_nav()
    try:
        _remember_teams(data)
    except Exception as e:
        print(f"team registry: {e}", file=sys.stderr)
    try:
        _awards_tick()
    except Exception:
        pass
    try:
        # Power Rankings: recompute when the site's data has new results (a new build), at most every 2 hours
        gen = (data or {}).get("generated") or ""
        if gen != _PW_STATE["gen"] and time.time() - _PW_STATE["at"] >= 7200:
            _PW_STATE.update(gen=gen, at=time.time())
            _power_tick()
    except Exception:
        pass
    try:
        if _WK_DAY[0] != now_utc().strftime("%Y-%m-%d"):
            _wonderkids_tick()
            _WK_DAY[0] = now_utc().strftime("%Y-%m-%d")
    except Exception:
        pass
    try:
        if os.environ.get("TELEGRAM_CHANNEL_ID") and os.environ.get("TELEGRAM_CHANNEL_BOT_TOKEN"):
            import tg_stats, telegram_channel
            with closing(db()) as c, c:
                tg_stats.channel_snapshot(c, now_utc(), telegram_channel._call, os.environ.get("TELEGRAM_CHANNEL_ID"))
    except Exception as e:
        print(f"tg channel count: {e}", file=sys.stderr)
    try:
        _fantasy_tick(data)
    except Exception as e:
        print(f"fantasy tick: {e}", file=sys.stderr)
    _security_flush()
    try:   # the permanent track record: newly settled pre-kick-off predictions
        import predict, track_record
        with closing(db()) as c:
            track_record.sync(c, predict.load_archive(), now_utc())
    except Exception as e:
        print(f"track record: {e}", file=sys.stderr)
    try:
        import internal_links
        with closing(db()) as c:
            last = (internal_links.load(c) or {}).get("at") or ""
            internal_links._W["at"] = 0
            internal_links.refresh_weights(c, (now_utc() - dt.timedelta(days=28)).strftime("%Y-%m-%d"))
        if last[:10] < (now_utc() - dt.timedelta(hours=24)).strftime("%Y-%m-%d"):
            _link_audit_run()
    except Exception:
        pass
    try:
        from corporate import core as corporate_core
        corp = Path(DB_PATH).parent / "corporate-v1.sqlite"
        if not corp.exists():
            return
        base = f"http://127.0.0.1:{os.environ.get('PORT', '8000')}"
        paths = ["/", "/analysis", "/news", "/transfers", "/leaderboard", "/latest", "/accuracy", "/about", "/sitemap.xml", "/ads.txt",
                 "/news-sitemap.xml", "/sitemap-teams.xml", "/manifest.webmanifest", "/sw.js", "/compare", "/compare/teams", "/stats", "/history", "/quiz", "/market", "/analysis/center", "/awards", "/power-rankings", "/wonderkids", "/sitemap-compare.xml"]
        # one club, one player and one round report, so the profile pages are checked too
        try:
            import club_pages, round_reports
            teams = club_pages.known_teams(data or {})
            if teams:
                paths.append(f"/team/{teams[0]}")
            ps = [p for p in club_pages._INDEX["players"].values() if p.get("apps")]
            if ps:
                paths.append(f"/player/{ps[0]['id']}")
            with closing(db()) as c:
                rr = round_reports.recent(c, 1)
            if rr:
                paths.append(round_reports.path("en", rr[0]))
        except Exception:
            pass
        pages = managers_v2.check_pages(base, paths)
        ctx = {"pages": pages, "ticks": {"News": (_NEWS_LAST[0], 300), "Transfers": (_TRANSFERS_LAST[0], 600),
                                         "Round reports": (_ROUNDS_LAST[0], 3600)}}
        try:
            from corporate import social as corporate_social
            gone, closed = corporate_social.expire_stale(corporate_core.Store(corp))
            if gone or closed:
                print(f"social housekeeping: {gone} expired posts cancelled, {closed} finished tasks closed", file=sys.stderr)
        except Exception as e:
            print(f"social housekeeping: {type(e).__name__} {e}", file=sys.stderr)
        with closing(db()) as c:
            out = managers_v2.run(c, corporate_core.Store(corp), data or {}, ctx)
        if out["opened"] or out["closed"]:
            print(f"managers v2: {out['opened']} new signals, {out['closed']} resolved", file=sys.stderr)
        _owner_report(corporate_core.Store(corp), out.get("alerts"))
    except Exception:
        logging.getLogger("yalla90").exception("managers v2 failed")


def _owner_report(store, alerts=None, force=False):
    """Managers' daily report (09:00 Baghdad) and urgent critical alerts, to the owner's own Telegram via the bot."""
    import owner_report, telegram_channel
    if not os.environ.get("TELEGRAM_CHANNEL_BOT_TOKEN"):
        return {"error": "no_bot"}
    try:
        with closing(db()) as c:
            owner_report.urgent(c, alerts, now_utc(), ADMIN_EMAIL, PUBLIC_URL, telegram_channel._call)
            st = owner_report.daily(c, store, now_utc(), ADMIN_EMAIL, PUBLIC_URL, telegram_channel._call, force=force)
        if st.get("error"):
            print(f"owner report: {st['error']}", file=sys.stderr)
        return st
    except Exception:
        logging.getLogger("yalla90").exception("owner report failed")
        return {"error": "failed"}


def _news_tick(data):
    """Match reports: every 5 minutes, write reports for newly finished matches (EDITOR writes, QA checks)."""
    import news
    if time.time() - _NEWS_LAST[0] < 300:
        return
    _NEWS_LAST[0] = time.time()
    try:
        from corporate import core as corporate_core
        corp = Path(DB_PATH).parent / "corporate-v1.sqlite"
        with closing(db()) as c, c:
            n = news.generate(c, data, corporate=corporate_core.Store(corp) if corp.exists() else None)
        if n:
            print(f"news: {n} match reports published", file=sys.stderr)
    except Exception:
        logging.getLogger("yalla90").exception("news generation failed")


def match_collection_loop():
    import forecast_evidence
    import match_data

    while True:
        try:
            data, _ = public_snapshot()
            if data:
                try:
                    import auto_analysis
                    match_data.PLAYER_FIXTURES = auto_analysis.picked_ids(data)
                except Exception:
                    match_data.PLAYER_FIXTURES = set()
                try:
                    import home_slides
                    match_data.LEAGUE_SEASONS = home_slides.seasons(data)
                except Exception:
                    match_data.LEAGUE_SEASONS = {}
                try:
                    import team_compare
                    if time.time() - _TEAM_WARM[0] > 6 * 3600:      # Team Comparison: queue the famous pairs' data
                        _TEAM_WARM[0] = time.time()
                        team_compare.prewarm(data)
                except Exception:
                    pass
                match_data.collect(setting("api_football_key"), seo.fixtures(data).values())
                _news_tick(data)
                _transfers_tick(data)
                _intel_tick(data)
                _v2_tick(data)
                _push_analysis(data)
                _rounds_tick(data)
                _seo_tick()
                if forecast_evidence.enabled():
                    forecast_evidence.reconcile(forecast_evidence.default_path(), match_data.path())
                instagram_embeds(data)
        except Exception:
            # Never log credential or provider bodies.
            print("Match Center collection paused", file=sys.stderr)
        time.sleep(90)


def scheduler():
    while True:
        try:
            daily_backup()
        except Exception as e:
            print(f"backup failed: {e}", file=sys.stderr)
        if build_due():
            build_now()
        if os.environ.get("DISABLE_GEO") != "1":
            geo.ensure()
        time.sleep(600)


# --------------------------------------------------------------- web app
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from zoneinfo import ZoneInfo
from fastapi.middleware.gzip import GZipMiddleware

from contextlib import asynccontextmanager


def _storage_guard(report=False):
    """Free regenerable cache files and truncate oversized SQLite WAL files on the data volume."""
    try:
        import sources, storage_guard
        roots = [os.path.dirname(DB_PATH), sources.CACHE]
        storage_guard.trim_cards(os.path.join(os.path.dirname(DB_PATH), "share-cards"))
        storage_guard.checkpoint(roots)
        if report:
            storage_guard.report(roots)
    except Exception as e:
        print(f"[storage] guard failed: {e}", flush=True)


@asynccontextmanager
async def lifespan(_app):
    if not SECRET_KEY or len(SECRET_KEY) < 32:
        raise SystemExit("Set SECRET_KEY to a random string of at least 32 characters")
    _storage_guard(report=True)
    init_db()
    if os.environ.get("DISABLE_SCHEDULER") != "1":
        threading.Thread(target=scheduler, daemon=True).start()
    if os.environ.get("DISABLE_GEO") != "1":
        threading.Thread(target=geo.ensure, daemon=True).start()
    if os.environ.get("DISABLE_LIVE") != "1":
        threading.Thread(target=live_loop, daemon=True).start()
    if os.environ.get("DISABLE_SCHEDULER") != "1":
        threading.Thread(target=telegram_channel_loop, daemon=True).start()
        threading.Thread(target=match_live_loop, daemon=True).start()
    if os.environ.get("ENABLE_MATCH_DATA") == "1":
        threading.Thread(target=match_collection_loop, daemon=True).start()
    if os.environ.get("DISABLE_SCHEDULER") != "1":
        threading.Thread(target=_warm_logos, daemon=True).start()
        threading.Thread(target=growth_loop, daemon=True).start()
    corporate_stop = threading.Event()
    corporate_thread = None
    if os.environ.get("CORPORATE_SCHEDULER") == "1":
        corporate_thread = threading.Thread(target=corporate_worker, args=(corporate_stop,),daemon=True)
        corporate_thread.start()
    v3_stop = threading.Event()
    v3_thread = None
    if ((community.release_enabled() or (os.environ.get("YALLA90_V3_PRIVATE_TEST")=="1"
            and os.environ.get("YALLA90_V3_TEST_BACKGROUND")=="1"))
            and os.environ.get("DISABLE_SCHEDULER")!="1"):
        v3_thread=threading.Thread(target=community.run_maintenance,
                                   args=(v3_stop,db,public_snapshot,now_utc),daemon=True)
        v3_thread.start()
    try:
        yield
    finally:
        v3_stop.set()
        if v3_thread:
            v3_thread.join(timeout=1)
        corporate_stop.set()
        if corporate_thread:
            corporate_thread.join(timeout=1)


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=5)
EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
_attempts = {}


_attempts_swept = [0.0]


def limited(key, n=10, per=600):
    t = time.time()
    if t - _attempts_swept[0] > 300 or len(_attempts) > 200_000:   # keep memory bounded against key-flooding
        _attempts_swept[0] = t
        for k in [k for k, v in list(_attempts.items()) if not v or t - v[-1] > 3600]:
            _attempts.pop(k, None)
    hits = [x for x in _attempts.get(key, []) if t - x < per][-(n + 5):]
    hits.append(t)
    _attempts[key] = hits
    if len(hits) == n + 1:
        _security_event("rate_limit", key.split(":", 1)[0])
    return len(hits) > n


_sec_pending = {}
_sec_lock = threading.Lock()


def _security_event(kind, key=""):
    """Counted in memory (never blocks a request, never personal data) and written by the background tick;
    the managers' security monitor reads the totals."""
    with _sec_lock:
        k = ("sec_" + kind, str(key)[:24])
        _sec_pending[k] = _sec_pending.get(k, 0) + 1


def _security_flush():
    with _sec_lock:
        items = list(_sec_pending.items())
        _sec_pending.clear()
    if not items:
        return
    try:
        import metrics
        with closing(db()) as c, c:
            for (kind, key), n in items:
                metrics.bump(c, kind, key, n=n)
    except Exception as e:
        print(f"security flush: {type(e).__name__}", file=sys.stderr)


def user_from(auth):
    if not auth or not auth.lower().startswith("bearer "):
        raise HTTPException(401, "login required")
    uid = read_token(auth[7:].strip())
    if not uid:
        raise HTTPException(401, "login required")
    with closing(db()) as c:
        u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not u:
        raise HTTPException(401, "login required")
    return u


def me(u):
    with closing(db()) as c:
        current = legal.publication(c)
        renewal = legal.needs_renewal(c, u, current)
    until = parse(u["premium_until"])
    return {"email": u["email"], "premium": bool(until and until > now_utc()), "until": u["premium_until"],
            "plan": u["plan"] if until and until > now_utc() else None, "admin": bool(u["is_admin"]),
            "legal_renewal": renewal, "account_country": u["account_country"]}


@app.middleware("http")
async def headers(request: Request, call_next):
    r = await call_next(request)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    path = request.url.path
    # who may frame us: Telegram (web/desktop) for the Mini App, nobody else (clickjacking of the admin and account pages)
    if "content-security-policy" not in r.headers:
        r.headers["Content-Security-Policy"] = ("frame-ancestors https://web.telegram.org https://*.telegram.org"
                                                 if path == "/tg" or path.startswith("/tg/") else "frame-ancestors 'self'")
    if path != "/tg" and not path.startswith("/tg/"):
        r.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    if request.headers.get("x-forwarded-proto", request.url.scheme) == "https":
        r.headers["Strict-Transport-Security"] = "max-age=15552000"
    r.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
    if request.url.path.startswith("/api/"):
        r.headers["Cache-Control"] = "no-store"
    if os.environ.get("SEO_NOINDEX") == "1":
        r.headers["X-Robots-Tag"] = "noindex"
    elif request.method == "GET" and r.status_code == 200:
        ctype = r.headers.get("content-type", "")
        if ctype.startswith("text/html"):
            m = re.match(r"^/lang/([a-z]{2,3})(?:/|$)", path)
            if m and m.group(1) not in SEO_CORE_LANGS:
                r.headers["X-Robots-Tag"] = "noindex, follow"
            elif _THIN_PATHS.match(re.sub(r"^/lang/[a-z]{2,3}", "", path)):
                body = b"".join([chunk async for chunk in r.body_iterator])
                if _visible_words(_plain(body, r.headers)) < THIN_WORDS:
                    r.headers["X-Robots-Tag"] = "noindex, follow"
                r = Response(content=body, status_code=r.status_code, headers=dict(r.headers), media_type=ctype)
        elif "xml" in ctype and "sitemap" in path:
            body = _plain(b"".join([chunk async for chunk in r.body_iterator]), r.headers)
            r = Response(content=_sitemap_core(body), status_code=r.status_code,
                         headers={k: v for k, v in r.headers.items() if k.lower() not in ("content-length", "content-encoding")},
                         media_type=ctype)
    return r


def _plain(body, headers):
    """The response body as sent before compression (GZip runs inside this middleware)."""
    if (headers.get("content-encoding") or "").lower() == "gzip":
        import gzip
        try:
            return gzip.decompress(body)
        except OSError:
            return body
    return body


# ---- what Google indexes (AdSense "low-value content"): the main languages, and no near-empty pages
SEO_CORE_LANGS = set((os.environ.get("SEO_CORE_LANGS") or "ar,ku,es,pt,fr").split(","))   # English is the root
THIN_WORDS = 180
_THIN_PATHS = re.compile(r"^/player/[^/]+")   # server-rendered; match/team pages fill in with JS, so words are not counted there
_TAGS = re.compile(rb"<(script|style|noscript|svg)\b.*?</\1>|<[^>]+>", re.S | re.I)


def _visible_words(body):
    return len(_TAGS.sub(b" ", body).split())


def _sitemap_core(body):
    """Sitemaps list only the languages Google should index (the others stay on the site for readers)."""
    other = "|".join(sorted(set(seo.LANGUAGES) - SEO_CORE_LANGS - {"en"}))
    if not other:
        return body
    t = body.decode("utf-8", "replace")
    lang = r'/lang/(?:' + other + r')(?:/[^<]*)?</loc>'
    t = re.sub(r'<url>\s*<loc>[^<]*' + lang + r'.*?</url>', "", t, flags=re.S)
    t = re.sub(r'<sitemap>\s*<loc>[^<]*' + lang + r'.*?</sitemap>', "", t, flags=re.S)
    t = re.sub(r'<xhtml:link rel="alternate" hreflang="(?:' + other + r')" href="[^"]*"\s*/>', "", t)
    return t.encode()


@app.get("/api/plans")
def get_plans():
    nets = {"usdtbsc": "BNB Smart Chain (BEP20)", "usdttrc20": "TRON (TRC20)", "usdterc20": "Ethereum (ERC20)",
            "usdtsol": "Solana", "usdtmatic": "Polygon"}
    return {"google": __import__("google_auth").client_id(), "plans": plans(), "currency": "USDT", "network": nets.get(setting("pay_currency"), ""),
            "payments": bool(setting("np_api_key")) and not free_mode(), "paypal": bool(paypal_cfg()) and not free_mode(),
            "free": free_mode()}


def require_policy(conn, body):
    current = legal.publication(conn)
    if current is None:
        raise HTTPException(503, "policies_unpublished")
    language = legal.validate_consent(body, current["version"])
    if language is None:
        raise HTTPException(400, "consent_required")
    return current, language


@app.post("/api/legal/renew")
async def renew_legal(request: Request, authorization: str = Header(None)):
    user = user_from(authorization)
    body = await request.json()
    with closing(db()) as c, c:
        c.execute("BEGIN IMMEDIATE")
        current, language = require_policy(c, body)
        if legal.needs_renewal(c, user, current):
            c.execute("INSERT INTO legal_renewals VALUES(?,?,?,?,?)",
                      (user["id"], user["created"], current["id"], iso(now_utc()), language))
    return me(user)


@app.get("/api/account/countries")
def account_countries(request: Request):
    cc = client_country(request) if country_selection_enabled() else None
    return JSONResponse({"enabled":country_selection_enabled(), "suggested": cc if cc in ACCOUNT_COUNTRIES else None,
            "codes":sorted(ACCOUNT_COUNTRIES) if country_selection_enabled() else [],
            "names":json.loads(Path(HERE,"country-names.json").read_text()) if country_selection_enabled() else {}},
            headers={"Cache-Control": "private, max-age=3600"})


@app.put("/api/account/country")
async def update_account_country(request: Request, authorization: str = Header(None)):
    if not country_selection_enabled():
        raise HTTPException(404)
    user=user_from(authorization)
    country=selected_country(await request.json())
    with closing(db()) as c,c:
        c.execute("UPDATE users SET account_country=? WHERE id=? AND created=?",
                  (country,user["id"],user["created"]))
    return {"account_country":country}


def _fx(request, step, mode="", reason=""):
    """Registration funnel counter from the server side (aggregate only; see conversion.py)."""
    ua = request.headers.get("user-agent", "")
    if is_bot(ua):
        return
    try:
        import conversion
        with closing(db()) as c, c:
            conversion.record(c, step, mode, conversion.device(ua), reason=reason)
    except Exception:
        pass


REG_REASON = {"invalid email": "email_invalid", "password must be at least 8 characters": "pw_short",
              "email already registered": "email_exists", "email unavailable": "email_exists", "too many attempts": "rate_limited",
              "consent_required": "consent_missing", "policies_unpublished": "policies_unpublished",
              "wrong email or password": "wrong_password", "google sign-in failed": "google_failed",
              "google sign-in is not configured": "google_off"}


@app.post("/api/register")
async def register(request: Request):
    try:
        out = await _register(request)
    except HTTPException as e:
        _fx(request, "error", "signup", REG_REASON.get(str(e.detail), "server_error"))
        raise
    except Exception:
        _fx(request, "error", "signup", "server_error")
        raise
    _fx(request, "ok", "signup")
    return out


async def _register(request: Request):
    if limited("reg:" + client_ip(request), 5, 3600):
        raise HTTPException(429, "too many attempts")
    b = await request.json()
    if not isinstance(b, dict):
        raise HTTPException(400, "consent_required")
    email, pw = str(b.get("email", "")).strip().lower(), str(b.get("password", ""))
    if not EMAIL.match(email) or len(email) > 200:
        raise HTTPException(400, "invalid email")
    if ADMIN_EMAIL and email == ADMIN_EMAIL:
        raise HTTPException(409, "email unavailable")
    if len(pw) < 8 or len(pw) > 200:
        raise HTTPException(400, "password must be at least 8 characters")
    try:
        with closing(db()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            policy, language = require_policy(c, b)
            t = iso(now_utc())
            country=selected_country(b) if country_selection_enabled() else None
            cur = c.execute(
                "INSERT INTO users(email,pw,created,is_admin,country,consent_at,consent_version,consent_language,account_country,account_country_at_registration) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (email, hash_pw(pw), t, 0,
                 client_country(request), t, policy["version"], language,country,country),
            )
            uid = cur.lastrowid
            try:
                import referral
                referral.attach(c, uid, t, b.get("ref"), client_ip(request), now_utc())
            except Exception:
                pass
            _signup_source(c, request)
            u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    except sqlite3.IntegrityError:
        raise HTTPException(409, "email already registered")
    return {"token": make_token(uid), "me": me(u)}


@app.post("/api/google")
async def google_signin(request: Request):
    """Sign in or create a free account with a verified Google e-mail. New accounts still need the policy consent."""
    try:
        out = await _google_signin(request)
    except HTTPException as e:
        _fx(request, "error", "google", REG_REASON.get(str(e.detail), "server_error"))
        raise
    except Exception:
        _fx(request, "error", "google", "server_error")
        raise
    _fx(request, "ok", "google" if out.get("created") else "login")
    return out


async def _google_signin(request: Request):
    import google_auth
    if not google_auth.client_id():
        raise HTTPException(404, "google sign-in is not configured")
    if limited("g:" + client_ip(request), 20, 3600):
        raise HTTPException(429, "too many attempts")
    b = await request.json()
    if not isinstance(b, dict):
        raise HTTPException(400, "invalid request")
    email = google_auth.verify(b.get("credential"))
    if not email:
        raise HTTPException(401, "google sign-in failed")
    if ADMIN_EMAIL and email == ADMIN_EMAIL:
        raise HTTPException(409, "email unavailable")
    try:
        with closing(db()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            u = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
            if u:
                return {"token": make_token(u["id"]), "me": me(u), "created": False}
            policy, language = require_policy(c, b)
            t = iso(now_utc())
            country = selected_country(b) if country_selection_enabled() else None
            cur = c.execute(
                "INSERT INTO users(email,pw,created,is_admin,country,consent_at,consent_version,consent_language,account_country,account_country_at_registration) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (email, "google!" + secrets.token_hex(16), t, 0,
                 client_country(request), t, policy["version"], language, country, country),
            )
            uid = cur.lastrowid
            try:
                import referral
                referral.attach(c, uid, t, b.get("ref"), client_ip(request), now_utc())
            except Exception:
                pass
            try:
                import metrics
                metrics.bump(c, "google_signup")
            except Exception:
                pass
            _signup_source(c, request)
            u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    except sqlite3.IntegrityError:
        raise HTTPException(409, "email already registered")
    return {"token": make_token(uid), "me": me(u), "created": True}


@app.post("/api/login")
async def login(request: Request):
    try:
        out = await _login(request)
    except HTTPException as e:
        _fx(request, "error", "login", REG_REASON.get(str(e.detail), "server_error"))
        raise
    except Exception:
        _fx(request, "error", "login", "server_error")
        raise
    _fx(request, "ok", "login")
    return out


async def _login(request: Request):
    b = await request.json()
    email, pw = str(b.get("email", "")).strip().lower(), str(b.get("password", ""))
    if limited("login:" + client_ip(request)) or limited("login:" + email):
        raise HTTPException(429, "too many attempts")
    with closing(db()) as c:
        u = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if not u or not check_pw(pw, u["pw"]):
        _security_event("login_fail")
        raise HTTPException(401, "wrong email or password")
    return {"token": make_token(u["id"]), "me": me(u)}


@app.post("/api/m")
async def metric_event(request: Request):
    """Aggregate client counters (Premium opened, card shared). No identity is stored."""
    import metrics
    try:
        body = await request.json()
        kind = str(body.get("k", ""))
    except Exception:
        body, kind = {}, ""
    ua = request.headers.get("user-agent", "")
    if kind == "fx" and isinstance(body, dict):              # registration funnel step (see conversion.py)
        if not is_bot(ua) and not limited("fx:" + client_ip(request), 120, 3600):
            try:
                import conversion
                with closing(db()) as c, c:
                    conversion.record(c, str(body.get("s", "")), str(body.get("m", "")), conversion.device(ua),
                                      str(body.get("l", "")), str(body.get("p", "")), str(body.get("r", "")))
            except Exception:
                pass
        return Response(status_code=204)
    if kind == "tg_app" and isinstance(body, dict):          # Telegram Mini App events (aggregate counts only)
        step = str(body.get("s", ""))[:20]
        if re.fullmatch(r"[a-z_]{2,20}", step) and not is_bot(ua) and not limited("tga:" + client_ip(request), 300, 3600):
            try:
                with closing(db()) as c, c:
                    metrics.bump(c, "tg_app", step)
            except sqlite3.Error:
                pass
        return Response(status_code=204)
    if kind in metrics.CLIENT_KINDS and not is_bot(ua) and not limited("m:" + client_ip(request) + kind, 20, 3600):
        try:
            with closing(db()) as c, c:
                metrics.bump(c, kind)
        except sqlite3.Error:
            pass
    return Response(status_code=204)


GROWTH_LOCK = threading.Lock()


def _growth_sample_path():
    data, _ = public_snapshot()
    ids = list(seo.fixtures(data or {}))
    return seo.path("en", ids[0]) if ids else None


def _growth_sync():
    import growth
    if not GROWTH_LOCK.acquire(blocking=False):
        return
    try:
        with closing(db()) as c, c:
            growth.sync(c, PUBLIC_URL, _growth_sample_path())
    except Exception:
        logging.getLogger("yalla90").exception("growth sync failed")
    try:
        _indexnow_push()
    except Exception:
        logging.getLogger("yalla90").exception("IndexNow submission failed")
    try:
        _growth_engine_run()
    except Exception:
        logging.getLogger("yalla90").exception("Growth Engine run failed")
    finally:
        GROWTH_LOCK.release()


def _sitemap_urls():
    """Every page URL in both sitemaps (all languages)."""
    import xml.etree.ElementTree as ET
    _, raw = public_snapshot()
    with closing(db()) as c:
        published = legal.publication(c) is not None
        groups = analysis_release.sitemap_groups(c)
    urls = []
    import news
    import transfers
    with closing(db()) as c, c:
        news_groups = news.sitemap_groups(c) + _round_groups(c)
        transfer_groups = transfers.sitemap_groups(c)
    for body in (seo.sitemap(PUBLIC_URL, raw, published, groups), seo.sitemap_sections(PUBLIC_URL, raw, now_utc().strftime("%Y-%m-%d")),
                 seo.urlset(PUBLIC_URL, news_groups), seo.urlset(PUBLIC_URL, transfer_groups),
                 __import__("club_pages").sitemap(PUBLIC_URL, json.loads(raw) if raw else {}, "teams")):
        for loc in ET.fromstring(body).iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc"):
            urls.append(loc.text)
    return urls


def _indexnow_push():
    import growth
    if os.environ.get("SEO_NOINDEX") == "1" or not PUBLIC_URL.startswith("https://"):
        return None
    urls = _sitemap_urls()
    with closing(db()) as c, c:
        result = growth.indexnow_submit(c, PUBLIC_URL, urls)
        growth.store(c, now_utc().strftime("%Y-%m-%d"), "indexnow", {**result, "total": len(urls)})
    return result


def _growth_engine_run():
    import growth_engine
    from corporate import core as corporate_core
    corp = Path(DB_PATH).parent / "corporate-v1.sqlite"
    store = corporate_core.Store(corp) if corp.exists() else None
    with closing(db()) as c, c:
        return growth_engine.run(c, store, public_snapshot()[0] or {})


@app.get("/api/admin/growth/engine")
def growth_engine_report(authorization: str = Header(None)):
    import growth_engine
    admin_from(authorization)
    from corporate import core as corporate_core
    corp = Path(DB_PATH).parent / "corporate-v1.sqlite"
    with closing(db()) as c, c:
        return JSONResponse(growth_engine.report(c, store=corporate_core.Store(corp) if corp.exists() else None),
                            headers={"Cache-Control": "no-store"})


@app.get("/indexnow/{name}", include_in_schema=False)
def indexnow_key_file(name: str):
    import growth
    with closing(db()) as c, c:
        growth.ensure(c)
        key = growth.indexnow_key(c)
    if name != key + ".txt":
        raise HTTPException(404)
    return Response(key, media_type="text/plain")


@app.get("/api/admin/growth/goals")
def growth_goals_report(authorization: str = Header(None)):
    import growth, growth_goals
    admin_from(authorization)
    corp = Path(DB_PATH).parent / "corporate-v1.sqlite"
    with closing(db()) as c:
        growth.ensure(c)
        corporate = sqlite3.connect(corp.resolve().as_uri() + "?mode=ro", uri=True, timeout=2) if corp.exists() else None
        try:
            goals = growth_goals.compute(c, corporate)
        finally:
            if corporate is not None:
                corporate.close()
        rep = growth.report(c, public_snapshot()[0] or {})
        goals["indexnow"] = growth.latest(c, "indexnow")
    goals["opportunities"] = rep["opportunities"]
    goals["alerts"] = rep["alerts"]
    goals["google"] = rep["overview"]["google"]
    return JSONResponse(goals, headers={"Cache-Control": "no-store"})


def growth_loop():
    """Once a day (and 5 minutes after start-up if today's data is missing) pull Search Console and PageSpeed."""
    import growth
    time.sleep(300)
    while True:
        try:
            with closing(db()) as c:
                growth.ensure(c)
                done = c.execute("SELECT 1 FROM growth_snapshots WHERE day=? AND kind='errors'",
                                 (now_utc().strftime("%Y-%m-%d"),)).fetchone()
            if not done:
                _growth_sync()
        except Exception:
            pass
        time.sleep(3600)


@app.get("/api/admin/growth")
def growth_report(authorization: str = Header(None)):
    import growth
    admin_from(authorization)
    data, _ = public_snapshot()
    with closing(db()) as c:
        growth.ensure(c)
        return JSONResponse(growth.report(c, data or {}), headers={"Cache-Control": "no-store"})


@app.get("/api/admin/growth/settings")
def growth_settings(authorization: str = Header(None)):
    import growth
    admin_from(authorization)
    with closing(db()) as c:
        growth.ensure(c)
        return JSONResponse(growth.status(c), headers={"Cache-Control": "no-store"})


@app.put("/api/admin/growth/settings")
async def growth_settings_save(request: Request, authorization: str = Header(None)):
    import growth
    admin_from(authorization)
    try:
        body = await request.json()
        with closing(db()) as c, c:
            growth.ensure(c)
            growth.save_settings(c, body if isinstance(body, dict) else {})
            result = growth.status(c)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    threading.Thread(target=_growth_sync, daemon=True).start()
    return JSONResponse(result)


def _oauth_state(uid):
    body = _b64(json.dumps({"u": uid, "e": int(time.time()) + 600, "n": secrets.token_hex(8)}).encode())
    return body + "." + _b64(hmac.new(SECRET_KEY.encode(), b"growth-oauth:" + body.encode(), hashlib.sha256).digest())


def _oauth_state_ok(state):
    try:
        body, sig = state.split(".")
        good = _b64(hmac.new(SECRET_KEY.encode(), b"growth-oauth:" + body.encode(), hashlib.sha256).digest())
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        return hmac.compare_digest(sig, good) and data["e"] > time.time()
    except Exception:
        return False


@app.get("/api/admin/growth/psi-detail")
def growth_psi_detail(path: str = "/", strategy: str = "mobile", authorization: str = Header(None)):
    import growth
    admin_from(authorization)
    if not path.startswith("/") or strategy not in ("mobile", "desktop"):
        raise HTTPException(400)
    with closing(db()) as c:
        key = growth.secret(c, "psi")
    try:
        return growth.psi_detail(PUBLIC_URL + path, key, strategy)
    except Exception as exc:
        raise HTTPException(502, growth._clean(exc))


@app.get("/api/admin/adsense")
def adsense_earnings(authorization: str = Header(None)):
    import growth
    admin_from(authorization)
    with closing(db()) as c, c:
        return JSONResponse(growth.adsense(c), headers={"Cache-Control": "no-store"})


@app.get("/api/admin/analysis-engine")
def admin_analysis_engine(authorization: str = Header(None)):
    import analysis_engine
    admin_from(authorization)
    data, _ = public_snapshot()
    premium = _ENGINE_PREMIUM()
    if not data or not premium:
        return JSONResponse({"ready": False}, headers={"Cache-Control": "no-store"})
    cap = _engine_ready(data)
    out = analysis_engine.report(data, premium, now_utc(), cap)
    return JSONResponse({"ready": True, **out}, headers={"Cache-Control": "no-store"})


@app.post("/api/admin/analysis-engine")
async def admin_analysis_engine_cap(request: Request, authorization: str = Header(None)):
    import analysis_engine
    admin_from(authorization)
    try:
        cap = int((await request.json()).get("cap"))
    except (TypeError, ValueError, AttributeError):
        raise HTTPException(400, "invalid cap")
    if not 5 <= cap <= 50:
        raise HTTPException(400, "cap must be 5-50")
    with closing(db()) as c, c:
        c.execute("INSERT INTO settings(key,value) VALUES('analysis_cap',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(cap),))
    analysis_engine._STATE.update(cap=cap, plan=None, plan_key=None)
    return {"ok": True, "cap": cap}


@app.post("/api/ln", include_in_schema=False)
async def internal_link_beacon(request: Request):
    """Internal-link views and clicks (anonymous counters only; no user id, no IP stored)."""
    import internal_links
    ua = request.headers.get("user-agent", "")
    if is_bot(ua) or limited("ln:" + client_ip(request), 120, 3600):
        return Response(status_code=204)
    try:
        body = await request.json()
    except Exception:
        return Response(status_code=204)
    if isinstance(body, dict):
        with closing(db()) as c, c:
            internal_links.record(c, body)
    return Response(status_code=204)


def _link_seeds(data):
    import club_pages, stats_centre
    seeds = ["/", "/analysis", "/analysis/center", "/news", "/transfers", "/latest", "/accuracy", "/leaderboard", "/compare", "/compare/teams",
             "/stats", "/history", "/quiz", "/market", "/about"]
    try:
        seeds += [f"/team/{t}" for t in club_pages.known_teams(data or {})[:20]]
        seeds += [f"/analysis/competition/{l}" for l in list(stats_centre.leagues(data or {}))[:6]]
    except Exception:
        pass
    return seeds


def _link_audit_run():
    import internal_links
    if internal_links.AUDIT["running"]:
        return False
    internal_links.AUDIT["running"] = True

    def job():
        try:
            base = f"http://127.0.0.1:{os.environ.get('PORT', '8000')}"
            res = internal_links.audit(base, PUBLIC_URL, _link_seeds(public_snapshot()[0] or {}))
            with closing(db()) as c, c:
                internal_links.save(c, res)
        except Exception:
            logging.getLogger("yalla90").exception("link audit failed")
        finally:
            internal_links.AUDIT["running"] = False
    threading.Thread(target=job, daemon=True).start()
    return True


@app.get("/api/admin/links")
def admin_links(authorization: str = Header(None)):
    import internal_links
    admin_from(authorization)
    since = (now_utc() - dt.timedelta(days=28)).strftime("%Y-%m-%d")
    with closing(db()) as c:
        audit = internal_links.load(c)
        st = internal_links.stats(c, since)
        internal_links.refresh_weights(c, since)
        import site_search
        srch = site_search.stats(c, since)
    return JSONResponse({"audit": audit, "stats": st, "search": srch, "running": internal_links.AUDIT["running"],
                         "max_per_article": internal_links.MAX_PER_ARTICLE}, headers={"Cache-Control": "no-store"})


@app.post("/api/admin/links/scan")
def admin_links_scan(authorization: str = Header(None)):
    admin_from(authorization)
    return {"started": _link_audit_run()}


_ADS_ON = {"at": 0.0, "on": False}


def _ads_on():
    """Ads run once the published privacy policy discloses AdSense (same rule as the home page); re-checked every 10 minutes."""
    if time.time() - _ADS_ON["at"] > 600:
        try:
            with closing(db()) as c:
                _ADS_ON["on"] = seo.ads_disclosed(legal.publication(c))
                import ads
                ads.load(c)
        except Exception:
            pass
        _ADS_ON["at"] = time.time()
    return _ADS_ON["on"]


analysis_release.ADS_ON = _ads_on


@app.get("/api/admin/ads")
def admin_ads(authorization: str = Header(None)):
    import ads
    admin_from(authorization)
    with closing(db()) as c:
        ads.load(c)
    _ADS_ON["at"] = 0
    return {**ads.status(), "live": _ads_on()}


@app.post("/api/admin/ads")
async def admin_ads_save(request: Request, authorization: str = Header(None)):
    import ads
    admin_from(authorization)
    try:
        body = await request.json()
        with closing(db()) as c, c:
            ads.save(c, body if isinstance(body, dict) else {})
    except (ValueError, TypeError) as e:
        raise HTTPException(400, str(e))
    return {**ads.status(), "live": _ads_on()}


@app.get("/api/admin/revenue")
def admin_revenue(authorization: str = Header(None)):
    import revenue
    admin_from(authorization)
    with closing(db()) as c, c:
        out = revenue.report(c, Path(DB_PATH).parent / "corporate-v1.sqlite", dt.datetime.now(dt.timezone.utc))
    return JSONResponse(out, headers={"Cache-Control": "no-store"})


@app.post("/api/admin/revenue/expenses")
async def admin_revenue_expenses(request: Request, authorization: str = Header(None)):
    import revenue
    admin_from(authorization)
    try:
        body = await request.json()
        with closing(db()) as c, c:
            revenue.save_expenses(c, body or {})
    except (TypeError, ValueError):
        raise HTTPException(400, "invalid amount")
    return {"ok": True}


@app.post("/api/admin/growth/oauth/url")
def growth_oauth_url(authorization: str = Header(None)):
    import growth
    u = admin_from(authorization)
    with closing(db()) as c:
        try:
            return {"url": growth.oauth_url(c, PUBLIC_URL, _oauth_state(u["id"]))}
        except ValueError as exc:
            raise HTTPException(400, str(exc))


@app.get("/api/admin/growth/oauth/callback", include_in_schema=False)
def growth_oauth_callback(state: str = "", code: str = "", error: str = ""):
    """Google sends the owner back here after 'Sign in with Google'. The signed state proves an admin started it."""
    import growth
    if not _oauth_state_ok(state):
        return RedirectResponse("/admin#growth-oauth=expired", status_code=303)
    if error or not code:
        return RedirectResponse("/admin#growth-oauth=cancelled", status_code=303)
    try:
        with closing(db()) as c, c:
            growth.oauth_finish(c, PUBLIC_URL, code)
    except Exception as exc:
        logging.getLogger("yalla90").warning("growth oauth failed: %s", exc)
        return RedirectResponse("/admin#growth-oauth=failed", status_code=303)
    threading.Thread(target=_growth_sync, daemon=True).start()
    return RedirectResponse("/admin#growth-oauth=ok", status_code=303)


@app.post("/api/admin/growth/sync")
def growth_sync_now(authorization: str = Header(None)):
    u = admin_from(authorization)
    if limited("growth-sync:" + str(u["id"]), 3, 600):
        raise HTTPException(429, "Please wait a few minutes before syncing again.")
    threading.Thread(target=_growth_sync, daemon=True).start()
    return {"started": True}


@app.get("/api/admin/company-metrics")
def company_metrics(authorization: str = Header(None)):
    import metrics
    admin_from(authorization)
    import conversion, google_auth
    with closing(db()) as c:
        summary = metrics.summary(c, now_utc())
        summary["conversion"] = conversion.summary(c, now_utc())
        try:
            import telegram_channel
            summary["telegram"] = telegram_channel.intelligence(c, now_utc())
        except Exception:
            summary["telegram"] = None
    summary["conversion"]["google_on"] = bool(google_auth.client_id())
    summary["signals"] = conversion.signals(summary["conversion"], summary["conversion"]["google_on"]) + summary.get("signals", [])
    try:
        import telegram_channel
        summary["signals"] = telegram_channel.signals(summary.get("telegram")) + summary["signals"]
    except Exception:
        pass
    data, _ = public_snapshot()
    return JSONResponse(metrics.name_matches(summary, data), headers={"Cache-Control": "no-store"})


@app.middleware("http")
async def analysis_counter(request: Request, call_next):
    response = await call_next(request)
    try:
        import metrics
        ua = request.headers.get("user-agent", "")
        if (request.method == "GET" and response.status_code == 200 and metrics.ANALYSIS.match(request.url.path)
                and not is_bot(ua)):
            with closing(db()) as c, c:
                metrics.page(c, request.url.path, request.headers.get("referer", ""), request.url.query,
                             urllib.parse.urlsplit(PUBLIC_URL).hostname or "", now_utc().strftime("%Y-%m-%d"))
    except Exception:
        pass
    return response


@app.get("/api/referral")
def referral_status(authorization: str = Header(None)):
    import referral
    user = user_from(authorization)
    with closing(db()) as c, c:
        return JSONResponse(referral.status(c, user, PUBLIC_URL), headers={"Cache-Control": "no-store"})


@app.get("/api/admin/corporate/v2")
def corporate_v2(authorization: str = Header(None)):
    import managers_v2
    from corporate import core as corporate_core
    admin_from(authorization)
    corp = Path(DB_PATH).parent / "corporate-v1.sqlite"
    if not corp.exists():
        raise HTTPException(503, "Corporate Centre is not set up")
    return JSONResponse(managers_v2.report(corporate_core.Store(corp)), headers={"Cache-Control": "no-store"})


@app.get("/api/admin/rewards")
def admin_rewards(authorization: str = Header(None)):
    import rewards_policy
    admin_from(authorization)
    with closing(db()) as c:
        return rewards_policy.status(c, now_utc())


@app.post("/api/admin/rewards")
async def admin_rewards_save(request: Request, authorization: str = Header(None)):
    import rewards_policy
    admin_from(authorization)
    b = await request.json()
    rows = []
    for key in ("premium_rewards", "fan_auto_rewards", "referral_rewards"):
        if isinstance(b.get(key), bool):
            rows.append((key, "1" if b[key] else "0"))
    if b.get("cap_days") is not None:
        try:
            cap = int(b["cap_days"])
        except (TypeError, ValueError):
            raise HTTPException(400, "invalid cap")
        if not 0 <= cap <= 3650:
            raise HTTPException(400, "invalid cap")
        rows.append(("premium_rewards_cap", str(cap)))
    with closing(db()) as c, c:
        c.executemany("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", rows)
        return rewards_policy.status(c, now_utc())


@app.get("/api/admin/seo")
def admin_seo_list(authorization: str = Header(None)):
    import seo_assist
    admin_from(authorization)
    with closing(db()) as c:
        return JSONResponse({"items": seo_assist.listing(c), "lessons": seo_assist.lessons(c)}, headers={"Cache-Control": "no-store"})


@app.post("/api/admin/seo/decide")
async def admin_seo_decide(request: Request, authorization: str = Header(None)):
    import seo_assist
    admin_from(authorization)
    body = await request.json()
    if not isinstance(body, dict) or not isinstance(body.get("path"), str) or type(body.get("approve")) is not bool:
        raise HTTPException(400)
    with closing(db()) as c:
        try:
            seo_assist.decide(c, body["path"], body["approve"])
        except ValueError as e:
            raise HTTPException(409, str(e))
    return {"ok": True}


@app.post("/api/admin/seo/run")
async def admin_seo_run(authorization: str = Header(None)):
    admin_from(authorization)
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(_seo_tick, True)


@app.get("/api/admin/card-backgrounds")
def card_backgrounds_list(authorization: str = Header(None)):
    import card_backgrounds
    admin_from(authorization)
    return JSONResponse(card_backgrounds.listing(Path(DB_PATH).parent), headers={"Cache-Control": "no-store"})


@app.post("/api/admin/card-backgrounds/{action}")
async def card_backgrounds_action(action: str, request: Request, authorization: str = Header(None)):
    """generate: one paid OpenAI image (checked against the AI budget); select / delete: no cost."""
    from starlette.concurrency import run_in_threadpool
    admin_from(authorization)
    try:
        body = await request.json()
    except ValueError:
        raise HTTPException(400, "JSON body required") from None
    if not isinstance(body, dict):
        raise HTTPException(400, "JSON body required")
    return await run_in_threadpool(_card_background_action, action, body)


def _card_background_action(action, body):
    import card_backgrounds
    from corporate import core as corporate_core
    base, kind = Path(DB_PATH).parent, str(body.get("kind") or "")
    try:
        if action == "generate":
            corp = base / "corporate-v1.sqlite"
            if not corp.exists():
                raise RuntimeError("Corporate Centre is not set up")
            variant = body.get("variant")
            return card_backgrounds.generate(base, corporate_core.Store(corp), kind,
                                             variant if isinstance(variant, int) else None)
        if action == "select":
            return {"selected": card_backgrounds.select(base, kind, body.get("name") or None)}
        if action == "delete":
            card_backgrounds.remove(base, kind, str(body.get("name") or ""))
            return {"deleted": True}
    except ValueError as error:
        raise HTTPException(400, str(error)) from None
    except RuntimeError as error:
        raise HTTPException(409, str(error)) from None
    raise HTTPException(404)


@app.get("/card-bg/{name}")
def card_background_file(name: str):
    import card_backgrounds
    if not re.fullmatch(r"(match|analysis|report)-[0-9a-f]{12}\.jpg", name):
        raise HTTPException(404)
    path = card_backgrounds.folder(Path(DB_PATH).parent) / name
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/share/pillar/{kind}.png")
def pillar_share_card(request: Request, kind: str, lang: str = "en", f: str = "post", w: str = "", s: str = "global"):
    """Share cards of Football Awards, Global Power Rankings and Wonderkids (post 4:5 or story 9:16)."""
    card_request_ok(request)
    import sharecards
    if kind not in ("awards", "power", "wonderkids") or lang not in seo.LANGUAGES or f not in sharecards.SIZES \
            or (w and not re.fullmatch(r"\d{4}-W\d{2}", w)) or not re.fullmatch(r"[a-z0-9]{1,12}", s or ""):
        raise HTTPException(404)
    cache = Path(DB_PATH).parent / "share-cards"
    with closing(db()) as c, c:
        if kind == "awards":
            import awards
            week = awards.load(c, w or None)
            if not week or not (week.get("scopes", {}).get(s) or {}).get("xi"):
                raise HTTPException(404)
            path = sharecards.awards_card(week, lang, f, cache, s)
        elif kind == "power":
            import power
            d = power.load(c)
            if not d or not power.main_rows(d):
                raise HTTPException(404)
            path = sharecards.power_card(d, lang, f, cache)
        else:
            import wonderkids
            rows = wonderkids.data(c)
            if not any(r["official"] for r in rows or []):
                raise HTTPException(404)
            path = sharecards.wonderkids_card(rows, lang, f, cache)
    try:
        import metrics
        with closing(db()) as c, c:
            metrics.bump(c, "share_card_" + kind, f)
    except Exception:
        pass
    return FileResponse(path, media_type="image/jpeg" if str(path).endswith(".jpg") else "image/png", headers={"Cache-Control": "public, max-age=600"})


@app.get("/share/analysis/{mid}.png")
def analysis_share_card(request: Request, mid: str, lang: str = "en"):
    """The modern analysis card: last-5 comparison before kick-off, score, scorers and statistics afterwards."""
    card_request_ok(request)
    import analysis_card, news
    if not re.fullmatch(r"[\w-]{1,40}", mid) or lang not in seo.LANGUAGES:
        raise HTTPException(404)
    data, _ = public_snapshot()
    match = seo.fixtures(data or {}).get(mid)
    if not match:
        raise HTTPException(404)
    facts = None
    if match.get("hg") is not None:
        with closing(db()) as c, c:
            facts = news.report(c, mid)
    path = analysis_card.render(data, match, lang, Path(DB_PATH).parent / "share-cards", facts=facts)
    return FileResponse(path, media_type="image/jpeg" if str(path).endswith(".jpg") else "image/png", headers={"Cache-Control": "public, max-age=900"})


@app.get("/share/ft/{mid}.png")
def ft_share_card(request: Request, mid: str):
    """Full-time result card: final score, scorers from the published report and our pick checked ✓/✗ (English)."""
    card_request_ok(request)
    import news, predict, sharecards, telegram_channel
    if not re.fullmatch(r"\d{1,12}", mid):
        raise HTTPException(404)
    data, _ = public_snapshot()
    arch = predict.load_archive().get(mid)
    match = dict(arch, id=mid) if arch and arch.get("hg") is not None else None
    if not match:
        raise HTTPException(404)
    with closing(db()) as c, c:
        facts = news.report(c, mid)
    h, a = telegram_channel.names(data or {}, match)
    k = (match.get("tip") or {}).get("k")
    path = sharecards.result_card(data or {}, match, facts, telegram_channel.tip_text(k, h, a),
                                  telegram_channel.tip_hit(k, match["hg"], match["ag"]), Path(DB_PATH).parent / "share-cards")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=900"})


@app.get("/share/{mid}.png")
def share_card(request: Request, mid: str, lang: str = "en"):
    card_request_ok(request)
    import share_card as sc
    if not re.fullmatch(r"[\w-]{1,40}", mid) or lang not in seo.LANGUAGES:
        raise HTTPException(404)
    data, _ = public_snapshot()
    match = seo.fixtures(data or {}).get(mid)
    if not match:
        raise HTTPException(404)
    path = sc.render(data, match, lang, Path(DB_PATH).parent / "share-cards")
    return FileResponse(path, media_type="image/jpeg" if str(path).endswith(".jpg") else "image/png", headers={"Cache-Control": "public, max-age=600"})


@app.get("/api/me")
def get_me(authorization: str = Header(None)):
    return me(user_from(authorization))


def _premium_user(u):
    """Premium members and the site's admins see the deep parts of Explore sections (everyone, while the site is free)."""
    return free_mode() or bool(u["is_admin"]) or me(u)["premium"]


@app.get("/api/premium/card")
def premium_card(lang: str = "en", authorization: str = Header(None)):
    """What the signed-in member's profile shows about Premium (status + what it unlocks)."""
    import premium_gate
    u = user_from(authorization)
    if lang not in seo.LANGUAGES:
        raise HTTPException(400, "invalid language")
    m = me(u)
    return JSONResponse({"premium": m["premium"], "until": m["until"] if m["premium"] else None,
                         "labels": premium_gate.labels(lang)}, headers={"Cache-Control": "private, no-store"})


@app.get("/api/premium")
def premium(authorization: str = Header(None)):
    if not free_mode():
        u = user_from(authorization)
        if not me(u)["premium"]:
            raise HTTPException(402, "premium required")
    if not os.path.exists(PREMIUM_FILE):
        raise HTTPException(503, "predictions not built yet")
    return FileResponse(PREMIUM_FILE, media_type="application/json")


@app.post("/api/pay")
async def pay(request: Request, authorization: str = Header(None)):
    if free_mode():
        raise HTTPException(410, "the site is free")
    u = user_from(authorization)
    b = await request.json()
    with closing(db()) as c:
        policy, language = require_policy(c, b)
        if legal.needs_renewal(c, u, policy):
            raise HTTPException(409, "legal_renewal_required")
    if not setting("np_api_key"):
        raise HTTPException(503, "payments not configured")
    plan = plans().get(b.get("plan"))
    if not plan:
        raise HTTPException(400, "unknown plan")
    mn = np_min_usd()
    if mn is not None and float(plan["price"]) < mn:
        print(f"NOWPayments: plan {b['plan']} ${plan['price']} is below the minimum ${mn:.2f} for {setting('pay_currency')}", file=sys.stderr)
        raise HTTPException(400, f"below minimum {mn:.2f}")
    order_id = f"{u['id']}-{b['plan']}-{secrets.token_hex(6)}"
    t = iso(now_utc())
    with closing(db()) as c, c:
        c.execute("BEGIN IMMEDIATE")
        policy, language = require_policy(c, b)
        if legal.needs_renewal(c, u, policy):
            raise HTTPException(409, "legal_renewal_required")
        c.execute(
            "INSERT INTO payments(order_id,user_id,plan,amount,status,created,updated,"
            "consent_at,consent_version,consent_language) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (order_id, u["id"], b["plan"], plan["price"], "created", t, t,
             t, policy["version"], language),
        )
        try:
            kind = _tg_kind(c, request)
            if kind:
                c.execute(TG_ORDER)
                c.execute("INSERT OR IGNORE INTO tg_order(order_id,kind) VALUES(?,?)", (order_id, kind))
        except sqlite3.Error:
            pass
    try:
        inv = np_create_invoice(order_id, plan["price"], f"Premium {b['plan']} ({plan['days']} days)")
    except urllib.error.HTTPError as e:
        print(f"NOWPayments invoice error {e.code}: {e.read()[:500]!r}", file=sys.stderr)
        raise HTTPException(502, "payment provider error")
    except Exception as e:
        print(f"NOWPayments invoice error: {e}", file=sys.stderr)
        raise HTTPException(502, "payment provider error")
    print(f"NOWPayments invoice {inv.get('id')} for {order_id}: ${plan['price']} pay_currency={inv.get('pay_currency')} "
          f"min=${mn} url={inv.get('invoice_url')}", file=sys.stderr)
    with closing(db()) as c, c:
        c.execute("UPDATE payments SET invoice_id=?, status='waiting', updated=? WHERE order_id=?",
                  (str(inv.get("id")), iso(now_utc()), order_id))
    return {"invoice_url": inv.get("invoice_url"), "order_id": order_id}


@app.post("/api/ipn")
async def ipn(request: Request):
    raw = (await request.body()).decode("utf-8", "replace")
    if not verify_ipn(raw, request.headers.get("x-nowpayments-sig", "")):
        print("IPN rejected: bad signature (check the IPN Secret on the admin page)", file=sys.stderr)
        _security_event("ipn_bad_sig")
        raise HTTPException(400, "bad signature")
    p = json.loads(raw)
    print(f"IPN {p.get('order_id')}: {p.get('payment_status')} paid={p.get('actually_paid')} {p.get('pay_currency')}", file=sys.stderr)
    order_id, status = str(p.get("order_id", "")), str(p.get("payment_status", ""))
    with closing(db()) as c, c:
        order = c.execute("SELECT * FROM payments WHERE order_id=?", (order_id,)).fetchone()
        if not order:
            return {"ok": True}
        c.execute("UPDATE payments SET status=?, payment_id=?, updated=? WHERE order_id=?",
                  (status, str(p.get("payment_id", "")), iso(now_utc()), order_id))
        amount_ok = float(p.get("price_amount") or 0) + 1e-9 >= float(order["amount"]) and \
            str(p.get("price_currency", "usd")).lower() == "usd"
        if status in ("confirmed", "sending", "finished") and amount_ok:
            credit(c, order)            # premium starts as soon as the payment is confirmed on the blockchain
        elif status in ("confirmed", "sending", "finished"):
            print(f"IPN amount mismatch for {order_id}: {p.get('price_amount')} {p.get('price_currency')}", file=sys.stderr)
            _security_event("ipn_amount")
    return {"ok": True}


# --------------------------------------------------------------- PayPal (Premium)
def _paypal_settle(c, order, pp_order, cfg):
    """Capture (or read back) a PayPal order and add Premium only when PayPal says the exact money arrived."""
    import paypal
    result = paypal.capture(cfg, pp_order)
    ok, info = paypal.paid(result, order["order_id"], order["amount"])
    c.execute("UPDATE payments SET status=?, payment_id=?, updated=? WHERE order_id=?",
              ("finished" if ok else str(result.get("status") or "failed").lower(), info if ok else order["payment_id"],
               iso(now_utc()), order["order_id"]))
    if ok:
        credit(c, order)
    elif info in ("order_mismatch", "amount_mismatch"):
        print(f"PayPal {info} for {order['order_id']}", file=sys.stderr)
        _security_event("ipn_amount")
    return ok


@app.post("/api/pay/paypal")
async def pay_paypal(request: Request, authorization: str = Header(None)):
    """Premium with PayPal: create the order and send the buyer to paypal.com to approve it."""
    import paypal
    if free_mode():
        raise HTTPException(410, "the site is free")
    u = user_from(authorization)
    b = await request.json()
    cfg = paypal_cfg()
    if not cfg:
        raise HTTPException(503, "payments not configured")
    plan = plans().get(b.get("plan"))
    if not plan:
        raise HTTPException(400, "unknown plan")
    order_id = f"{u['id']}-{b['plan']}-{secrets.token_hex(6)}"
    t = iso(now_utc())
    with closing(db()) as c, c:
        c.execute("BEGIN IMMEDIATE")
        policy, language = require_policy(c, b)
        if legal.needs_renewal(c, u, policy):
            raise HTTPException(409, "legal_renewal_required")
        c.execute(
            "INSERT INTO payments(order_id,user_id,plan,amount,status,created,updated,"
            "consent_at,consent_version,consent_language,provider) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (order_id, u["id"], b["plan"], plan["price"], "created", t, t, t, policy["version"], language, "paypal"),
        )
        try:
            kind = _tg_kind(c, request)
            if kind:
                c.execute(TG_ORDER)
                c.execute("INSERT OR IGNORE INTO tg_order(order_id,kind) VALUES(?,?)", (order_id, kind))
        except sqlite3.Error:
            pass
    try:
        pp_id, approve = paypal.create_order(cfg, order_id, plan["price"], f"YALLA90 Premium {b['plan']} ({plan['days']} days)",
                                             f"{PUBLIC_URL}/pay/paypal/return", f"{PUBLIC_URL}/pay/paypal/cancel")
    except Exception as e:
        print(f"PayPal order error: {type(e).__name__} {str(e)[:120]}", file=sys.stderr)
        raise HTTPException(502, "payment provider error")
    with closing(db()) as c, c:
        c.execute("UPDATE payments SET invoice_id=?, status='waiting', updated=? WHERE order_id=?", (pp_id, iso(now_utc()), order_id))
    return {"invoice_url": approve, "order_id": order_id}


@app.get("/pay/paypal/return", include_in_schema=False)
def paypal_return(token: str = ""):
    """The buyer comes back from PayPal: capture now, then show the site (Premium is on if the money arrived)."""
    cfg = paypal_cfg()
    if not cfg or not re.fullmatch(r"[A-Z0-9]{5,40}", token or ""):
        return RedirectResponse(f"{PUBLIC_URL}/", status_code=303)
    with closing(db()) as c, c:
        order = c.execute("SELECT * FROM payments WHERE invoice_id=? AND provider='paypal'", (token,)).fetchone()
        if not order:
            return RedirectResponse(f"{PUBLIC_URL}/", status_code=303)
        try:
            ok = bool(order["credited"]) or _paypal_settle(c, order, token, cfg)
        except Exception as e:
            print(f"PayPal capture error for {order['order_id']}: {type(e).__name__} {str(e)[:120]}", file=sys.stderr)
            ok = False
    return RedirectResponse(f"{PUBLIC_URL}/#paid" if ok else f"{PUBLIC_URL}/#payfail", status_code=303)


@app.get("/pay/paypal/cancel", include_in_schema=False)
def paypal_cancel():
    return RedirectResponse(f"{PUBLIC_URL}/", status_code=303)


@app.post("/api/paypal/webhook", include_in_schema=False)
async def paypal_webhook(request: Request):
    """Backup for buyers who close the tab after approving: verified by PayPal, then the same capture checks."""
    import paypal
    cfg = paypal_cfg()
    raw = await request.body()
    try:
        event = json.loads(raw)
    except ValueError:
        raise HTTPException(400, "bad json")
    if not cfg or not paypal.verify_webhook(cfg, {k.lower(): v for k, v in request.headers.items()}, event):
        _security_event("ipn_bad_sig")
        raise HTTPException(400, "bad signature")
    kind, res = event.get("event_type"), event.get("resource") or {}
    pp_order = res.get("id") if kind == "CHECKOUT.ORDER.APPROVED" else \
        ((res.get("supplementary_data") or {}).get("related_ids") or {}).get("order_id") if kind == "PAYMENT.CAPTURE.COMPLETED" else None
    if pp_order:
        with closing(db()) as c, c:
            order = c.execute("SELECT * FROM payments WHERE invoice_id=? AND provider='paypal'", (pp_order,)).fetchone()
            if order and not order["credited"]:
                try:
                    _paypal_settle(c, order, pp_order, cfg)
                except Exception as e:
                    print(f"PayPal webhook settle error: {type(e).__name__} {str(e)[:120]}", file=sys.stderr)
                    raise HTTPException(500, "retry")      # PayPal retries the webhook later
    return {"ok": True}


@app.api_route("/api/admin/test/paypal", methods=["GET", "POST"])
async def admin_test_paypal(request: Request, authorization: str = Header(None)):
    import paypal
    admin_from(authorization)
    t = await _typed(request)
    cid, sec = t.get("client_id") or setting("paypal_client_id"), t.get("secret") or setting("paypal_secret")
    mode = t.get("mode") if t.get("mode") in ("live", "sandbox") else setting("paypal_mode")
    if not cid or not sec:
        return {"ok": False, "error": "no key"}
    try:
        paypal.token(cid, sec, mode)
        return {"ok": True, "mode": mode, "webhook": bool(t.get("webhook_id") or setting("paypal_webhook_id"))}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}


@app.get("/api/live")
def get_live(match_id: str | None = None):
    """Live scores + finished predictions for the page. Served from the server's own files: no API cost per visitor."""
    import predict, sources
    now = now_utc()
    recent = iso(now - dt.timedelta(hours=36))
    evidence = archive_policy.live_evidence(sources.LIVE_FILE)
    live = {k: {x: v.get(x) for x in ("st", "el", "hg", "ag", "ko")} for k, v in evidence.items()
            if (v.get("ko") or "") >= recent and v.get("st") not in ("NS", "TBD", None)}
    keep = ("league", "kickoff", "hk", "ak", "free", "bf", "pH", "pD", "pA", "score", "o25", "btts", "xh", "xa", "tip", "hg", "ag")
    done = [dict({k: a.get(k) for k in keep}, id=mid) for mid, a in predict.load_archive().items()
            if a["kickoff"] >= recent and archive_policy.eligible(a, now, evidence.get(mid))]
    payload = {"t": iso(now), "live": live, "done": done}
    if match_id and seo.MATCH_ID.fullmatch(match_id):
        import match_state
        data, _ = public_snapshot()
        fixture = seo.fixtures(data).get(match_id)
        payload["mc"] = match_state.state(fixture, now) if fixture else None
    body = json.dumps(payload, ensure_ascii=False)
    return Response(body, media_type="application/json", headers={"Cache-Control": "no-store"})


# --------------------------------------------------------------- live support chat
def _chat_auth(c, cid, secret):
    ch = c.execute("SELECT * FROM chats WHERE id=?", (cid,)).fetchone()
    if not ch or not hmac.compare_digest(ch["secret"], str(secret or "")):
        raise HTTPException(404, "chat not found")
    return ch


def notify_telegram(text):
    """Forward a support message to the admin's Telegram (optional; set on the admin page)."""
    tok, chat = setting("tg_token"), setting("tg_chat")
    if not tok or not chat:
        return
    def send():
        try:
            req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage",
                                         data=json.dumps({"chat_id": chat, "text": text[:3500]}).encode(),
                                         headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(req, timeout=15).read()
        except Exception as e:
            print(f"telegram: {e}", file=sys.stderr)
    threading.Thread(target=send, daemon=True).start()


def _messages(c, cid, after):
    return [dict(r) for r in c.execute("SELECT id, sender, body, created FROM messages WHERE chat_id=? AND id>? ORDER BY id LIMIT 200",
                                        (cid, int(after or 0)))]


@app.post("/api/chat/start")
async def chat_start(request: Request, authorization: str = Header(None)):
    if limited("chat:" + (client_ip(request) or "?"), 5, 3600):
        raise HTTPException(429, "too many attempts")
    b = await request.json()
    uid, email, name = None, str(b.get("email", "")).strip().lower()[:200], str(b.get("name", "")).strip()[:80]
    if authorization:
        try:
            u = user_from(authorization); uid, email = u["id"], u["email"]
        except HTTPException:
            pass
    if not uid and not EMAIL.match(email):
        raise HTTPException(400, "invalid email")
    cid, secret, t = secrets.token_hex(8), secrets.token_urlsafe(24), iso(now_utc())
    with closing(db()) as c, c:
        c.execute("INSERT INTO chats(id,secret,user_id,name,email,lang,created,updated) VALUES(?,?,?,?,?,?,?,?)",
                  (cid, secret, uid, name or email.split("@")[0], email, str(b.get("lang", ""))[:8], t, t))
    return {"id": cid, "secret": secret}


@app.get("/api/chat/{cid}")
def chat_get(cid: str, secret: str = "", after: int = 0):
    with closing(db()) as c, c:
        ch = _chat_auth(c, cid, secret)
        msgs = _messages(c, cid, after)
        if ch["unread_user"]:
            c.execute("UPDATE chats SET unread_user=0 WHERE id=?", (cid,))
    return {"messages": msgs, "status": ch["status"]}


@app.post("/api/chat/{cid}/send")
async def chat_send(cid: str, request: Request):
    b = await request.json()
    body = str(b.get("body", "")).strip()[:2000]
    if not body:
        raise HTTPException(400, "empty message")
    if limited("msg:" + cid, 12, 60):
        raise HTTPException(429, "slow down")
    t = iso(now_utc())
    with closing(db()) as c, c:
        ch = _chat_auth(c, cid, b.get("secret"))
        c.execute("INSERT INTO messages(chat_id,sender,body,created) VALUES(?,?,?,?)", (cid, "user", body, t))
        c.execute("UPDATE chats SET unread_admin=unread_admin+1, status='open', updated=? WHERE id=?", (t, cid))
    notify_telegram(f"💬 {ch['name']} <{ch['email']}>\n{body}\n\n{PUBLIC_URL}/admin")
    return {"ok": True}


# --------------------------------------------------------------- admin API
def admin_from(auth):
    u = user_from(auth)
    if not u["is_admin"]:
        _security_event("admin_denied")
        raise HTTPException(403, "admin only")
    return u


def mask(v):
    return "" if not v else ("•" * 8 + v[-4:] if len(v) > 8 else "•" * len(v))


@app.get("/api/admin/overview")
def admin_overview(authorization: str = Header(None)):
    admin_from(authorization)
    now = now_utc()
    days = [(now - dt.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(29, -1, -1)]
    since = days[0]
    with closing(db()) as c:
        q = lambda sql, *a: c.execute(sql, a).fetchone()[0]
        v = dict(c.execute("SELECT day, COUNT(*) FROM visits WHERE day>=? GROUP BY day", (since,)).fetchall())
        pv = dict(c.execute("SELECT day, n FROM pageviews WHERE day>=?", (since,)).fetchall())
        su = dict(c.execute("SELECT substr(created,1,10) d, COUNT(*) FROM users WHERE created>=? GROUP BY d", (since,)).fetchall())
        rv = dict(c.execute("SELECT substr(updated,1,10) d, SUM(amount) FROM payments WHERE credited=1 AND updated>=? GROUP BY d", (since,)).fetchall())
        langs = c.execute("SELECT lang, COUNT(*) n FROM visits WHERE day>=? GROUP BY lang ORDER BY n DESC LIMIT 8", (since,)).fetchall()
        real = dict(c.execute("SELECT day, COUNT(*) FROM visit_quality WHERE day>=? AND js=1 GROUP BY day", (since,)).fetchall())
        out = {
            "real_today": real.get(days[-1], 0), "real_yday": real.get(days[-2], 0), "real_30": sum(real.values()),
            "users": q("SELECT COUNT(*) FROM users"),
            "premium": q("SELECT COUNT(*) FROM users WHERE premium_until>?", iso(now)),
            "signups_today": su.get(days[-1], 0),
            "revenue_total": round(q("SELECT COALESCE(SUM(amount),0) FROM payments WHERE credited=1"), 2),
            "revenue_30": round(sum(rv.values()), 2),
            "visitors_today": v.get(days[-1], 0), "visitors_yday": v.get(days[-2], 0),
            "visitors_30": q("SELECT COUNT(*) FROM visits WHERE day>=?", since),
            "pageviews_today": pv.get(days[-1], 0),
            "series": [{"d": d, "v": v.get(d, 0), "pv": pv.get(d, 0), "s": su.get(d, 0), "r": round(rv.get(d, 0) or 0, 2)} for d in days],
            "langs": [{"lang": r["lang"], "n": r["n"]} for r in langs],
        }
    out["status"] = read_status()
    with closing(db()) as c:
        out["support_unread"] = c.execute("SELECT COALESCE(SUM(unread_admin),0) FROM chats").fetchone()[0]
    return out


@app.get("/api/admin/countries")
def admin_countries(days: int = 30, authorization: str = Header(None)):
    """Visitors, new accounts, active premium members and revenue per country for the last N days."""
    admin_from(authorization)
    days = max(1, min(int(days), 365))
    now = now_utc()
    since_day = (now - dt.timedelta(days=days - 1)).strftime("%Y-%m-%d")
    since = since_day + "T00:00:00Z"
    with closing(db()) as c:
        vis = dict(c.execute("SELECT COALESCE(country,'?'), COUNT(*) FROM visits WHERE day>=? GROUP BY 1", (since_day,)).fetchall())
        real = dict(c.execute("SELECT COALESCE(v.country,'?'), COUNT(*) FROM visits v JOIN visit_quality q ON q.day=v.day AND q.h=v.h "
                              "WHERE v.day>=? AND q.js=1 GROUP BY 1", (since_day,)).fetchall())
        sig = dict(c.execute("SELECT COALESCE(country,'?'), COUNT(*) FROM users WHERE created>=? GROUP BY 1", (since,)).fetchall())
        prem = dict(c.execute("SELECT COALESCE(country,'?'), COUNT(*) FROM users WHERE premium_until>? GROUP BY 1", (iso(now),)).fetchall())
        rev = dict(c.execute("""SELECT COALESCE(u.country,'?'), SUM(p.amount) FROM payments p JOIN users u ON u.id=p.user_id
                                WHERE p.credited=1 AND p.updated>=? GROUP BY 1""", (since,)).fetchall())
    keys = set(vis) | set(sig) | set(prem) | set(rev)
    rows = sorted(({"cc": k, "visitors": vis.get(k, 0), "real": real.get(k, 0), "signups": sig.get(k, 0), "premium": prem.get(k, 0),
                    "revenue": round(rev.get(k, 0) or 0, 2)} for k in keys),
                  key=lambda r: (-r["visitors"], -r["revenue"], -r["signups"]))
    return {"days": days, "total": sum(vis.values()), "real_total": sum(real.values()), "countries": rows, "geo_ready": geo._reader is not None}


@app.get("/api/admin/users")
def admin_users(q: str = "", page: int = 0, authorization: str = Header(None)):
    admin_from(authorization)
    with closing(db()) as c:
        rows = c.execute("""SELECT u.id, u.email, u.created, u.premium_until, u.is_admin, u.plan, u.note,
                              (SELECT COALESCE(SUM(amount),0) FROM payments p WHERE p.user_id=u.id AND p.credited=1) paid
                            FROM users u WHERE u.email LIKE ? ORDER BY u.id DESC LIMIT 50 OFFSET ?""",
                         (f"%{q.strip().lower()}%", max(0, page) * 50)).fetchall()
        total = c.execute("SELECT COUNT(*) FROM users WHERE email LIKE ?", (f"%{q.strip().lower()}%",)).fetchone()[0]
    now = now_utc()
    return {"total": total, "users": [dict(r, premium=bool(parse(r["premium_until"]) and parse(r["premium_until"]) > now)) for r in rows]}


@app.post("/api/admin/users/grant")
async def admin_grant(request: Request, authorization: str = Header(None)):
    admin_from(authorization)
    b = await request.json()
    days = int(b.get("days", 0))
    with closing(db()) as c, c:
        u = c.execute("SELECT * FROM users WHERE id=?", (int(b.get("id", 0)),)).fetchone()
        if not u:
            raise HTTPException(404, "no such user")
        if days <= 0:
            c.execute("UPDATE users SET premium_until=NULL WHERE id=?", (u["id"],))
        else:
            start = max(now_utc(), parse(u["premium_until"]) or now_utc())
            c.execute("UPDATE users SET premium_until=? WHERE id=?", (iso(start + dt.timedelta(days=days)), u["id"]))
    return {"ok": True}


@app.post("/api/admin/users/edit")
async def admin_edit_user(request: Request, authorization: str = Header(None)):
    """Change a member's plan (presets, custom days or an exact end date), gift premium, note, password."""
    me_ = admin_from(authorization)
    b = await request.json()
    with closing(db()) as c, c:
        u = c.execute("SELECT * FROM users WHERE id=?", (int(b.get("id", 0)),)).fetchone()
        if not u:
            raise HTTPException(404, "no such user")
        mode = b.get("mode")                       # none | week | month | year | days | date | keep
        plan_label = b.get("plan") or u["plan"]
        until = u["premium_until"]
        if mode == "none":
            until, plan_label = None, None
        elif mode in ("week", "month", "year", "days"):
            days = {"week": 7, "month": 30, "year": 365}.get(mode) or int(b.get("days") or 0)
            if not 1 <= days <= 3650:
                raise HTTPException(400, "days must be 1-3650")
            cur = parse(u["premium_until"])
            start = cur if (b.get("extend") and cur and cur > now_utc()) else now_utc()
            until = iso(start + dt.timedelta(days=days))
            plan_label = "custom" if mode == "days" else mode
        elif mode == "date":
            try:
                d = dt.datetime.fromisoformat(str(b.get("date"))[:10]).replace(hour=20, minute=59, tzinfo=dt.timezone.utc)  # 23:59 Baghdad time
            except ValueError:
                raise HTTPException(400, "invalid date")
            until, plan_label = iso(d), "custom"
        if b.get("gift") and until:
            plan_label = "gift"
        note = str(b.get("note") if b.get("note") is not None else (u["note"] or ""))[:500]
        c.execute("UPDATE users SET premium_until=?, plan=?, note=? WHERE id=?", (until, plan_label, note, u["id"]))
        pw = str(b.get("password") or "")
        if pw:
            if len(pw) < 8:
                raise HTTPException(400, "password must be at least 8 characters")
            c.execute("UPDATE users SET pw=? WHERE id=?", (hash_pw(pw), u["id"]))
        if b.get("admin") is not None and u["id"] != me_["id"]:
            c.execute("UPDATE users SET is_admin=? WHERE id=?", (1 if b["admin"] else 0, u["id"]))
    return {"ok": True}


@app.post("/api/admin/users/delete")
async def admin_delete_user(request: Request, authorization: str = Header(None)):
    me_ = admin_from(authorization)
    b = await request.json()
    uid = int(b.get("id", 0))
    if uid == me_["id"]:
        raise HTTPException(400, "you cannot delete your own account")
    with closing(db()) as c, c:
        u = c.execute("SELECT email FROM users WHERE id=?", (uid,)).fetchone()
        if not u or str(b.get("confirm", "")).lower() != u["email"]:
            raise HTTPException(400, "type the email to confirm")
        c.execute("DELETE FROM users WHERE id=?", (uid,))
    return {"ok": True}


@app.get("/api/admin/chats")
def admin_chats(authorization: str = Header(None)):
    admin_from(authorization)
    with closing(db()) as c:
        rows = c.execute("""SELECT ch.id, ch.name, ch.email, ch.lang, ch.status, ch.unread_admin, ch.updated, ch.user_id,
                              (SELECT body FROM messages m WHERE m.chat_id=ch.id ORDER BY m.id DESC LIMIT 1) last,
                              (SELECT sender FROM messages m WHERE m.chat_id=ch.id ORDER BY m.id DESC LIMIT 1) last_sender,
                              (SELECT premium_until FROM users u WHERE u.id=ch.user_id) premium_until
                            FROM chats ch WHERE EXISTS(SELECT 1 FROM messages m WHERE m.chat_id=ch.id)
                            ORDER BY ch.status='closed', ch.updated DESC LIMIT 200""").fetchall()
    return {"chats": [dict(r) for r in rows], "unread": sum(r["unread_admin"] for r in rows)}


@app.get("/api/admin/chats/{cid}")
def admin_chat(cid: str, after: int = 0, authorization: str = Header(None)):
    admin_from(authorization)
    with closing(db()) as c, c:
        ch = c.execute("SELECT id, name, email, status, user_id, lang FROM chats WHERE id=?", (cid,)).fetchone()
        if not ch:
            raise HTTPException(404)
        msgs = _messages(c, cid, after)
        c.execute("UPDATE chats SET unread_admin=0 WHERE id=?", (cid,))
    return {"chat": dict(ch), "messages": msgs}


@app.post("/api/admin/chats/{cid}/reply")
async def admin_reply(cid: str, request: Request, authorization: str = Header(None)):
    admin_from(authorization)
    b = await request.json()
    body = str(b.get("body", "")).strip()[:4000]
    if not body:
        raise HTTPException(400, "empty message")
    t = iso(now_utc())
    with closing(db()) as c, c:
        if not c.execute("SELECT 1 FROM chats WHERE id=?", (cid,)).fetchone():
            raise HTTPException(404)
        c.execute("INSERT INTO messages(chat_id,sender,body,created) VALUES(?,?,?,?)", (cid, "admin", body, t))
        c.execute("UPDATE chats SET unread_user=unread_user+1, updated=? WHERE id=?", (t, cid))
    return {"ok": True}


@app.post("/api/admin/chats/{cid}/status")
async def admin_chat_status(cid: str, request: Request, authorization: str = Header(None)):
    admin_from(authorization)
    st = (await request.json()).get("status")
    if st not in ("open", "closed"):
        raise HTTPException(400)
    with closing(db()) as c, c:
        c.execute("UPDATE chats SET status=? WHERE id=?", (st, cid))
    return {"ok": True}


async def _typed(request):
    """Values typed on the admin page but not saved yet (masked or empty values mean: use the saved one)."""
    try:
        b = await request.json() if request.method == "POST" else {}
    except Exception:
        b = {}
    return {k: str(v).strip() for k, v in (b or {}).items() if v and "•" not in str(v)}


# --------------------------------------------------------------- Telegram Mini App (tgapp.py, page /tg)
def _tg_user(b):
    import tgapp
    user = tgapp.check_init_data(str((b or {}).get("initData") or ""), tgapp.token())
    if not user:
        _security_event("tg_auth_fail")
        raise HTTPException(401, "telegram_auth_failed")
    return user


def _tg_lang(user):
    code = str(user.get("language_code") or "en").split("-")[0].lower()
    code = "ku" if code in ("ckb", "ku") else code
    return code if code in seo.LANGUAGES else "en"


def _tg_open(c, user, b, request):
    """Admin/managers numbers: unique daily Mini App users, launch source and connection country (totals only)."""
    try:
        import tg_stats
        cc = geo.country(client_ip(request)) if geo._reader is not None else None     # no guess: unknown stays unknown
        tg_stats.record_open(c, user["id"], cc, str((b or {}).get("initData") or ""), now_utc())
    except Exception as e:
        print(f"tg stats: {e}", file=sys.stderr)


def _tg_metric(kind, key=""):
    try:
        import metrics
        with closing(db()) as c, c:
            metrics.bump(c, kind, key)
    except Exception:
        pass


@app.post("/api/tg/auth")
async def tg_auth(request: Request):
    """Mini App sign-in with Telegram. Known Telegram user: a session at once. New one: needs consent (+ country)."""
    import tgapp
    if limited("tga:" + client_ip(request), 60, 3600):
        raise HTTPException(429, "too many attempts")
    b = await request.json()
    user = _tg_user(b)
    lang = _tg_lang(user)
    with closing(db()) as c, c:
        uid = tgapp.linked_user(c, user["id"])
        if uid:
            u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
            if u:
                _tg_metric("tg_app", "signin")
                _tg_open(c, user, b, request)
                return {"token": make_token(u["id"]), "me": me(u), "lang": lang}
        if not b.get("consent"):
            cc = client_country(request) if country_selection_enabled() else None
            return {"need": "consent", "lang": lang, "country_required": country_selection_enabled(),
                    "suggested": cc if cc in ACCOUNT_COUNTRIES else None}
        c.execute("BEGIN IMMEDIATE")
        policy, language = require_policy(c, b)
        country = selected_country(b) if country_selection_enabled() else None
        t = iso(now_utc())
        try:
            cur = c.execute(
                "INSERT INTO users(email,pw,created,is_admin,country,consent_at,consent_version,consent_language,account_country,account_country_at_registration) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (f"tg{user['id']}@telegram.yalla90.app", "telegram!" + secrets.token_hex(16), t, 0,
                 client_country(request), t, policy["version"], language, country, country))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "account_exists")
        uid = cur.lastrowid
        tgapp.link(c, user["id"], uid, lang, t)
        try:
            import metrics
            metrics.bump(c, "signup_source", "telegram")
            metrics.bump(c, "tg_app", "signup")
        except Exception:
            pass
        _tg_open(c, user, b, request)
        u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    return {"token": make_token(uid), "me": me(u), "lang": lang, "created": True}


@app.post("/api/tg/link")
async def tg_link(request: Request):
    """Use an existing YALLA90 account (e-mail + password) in the Mini App."""
    import tgapp
    b = await request.json()
    user = _tg_user(b)
    email, pw = str(b.get("email", "")).strip().lower(), str(b.get("password", ""))
    if limited("login:" + client_ip(request)) or limited("login:" + email):
        raise HTTPException(429, "too many attempts")
    with closing(db()) as c, c:
        u = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not u or not check_pw(pw, u["pw"]):
            raise HTTPException(401, "wrong email or password")
        if not tgapp.link(c, user["id"], u["id"], _tg_lang(user), iso(now_utc())):
            raise HTTPException(409, "already_linked")
    _tg_metric("tg_app", "link")
    return {"token": make_token(u["id"]), "me": me(u)}


@app.get("/api/tg/today")
def tg_today(lang: str = "en"):
    import auto_analysis, tgapp, telegram_channel
    data, _ = public_snapshot()
    data = data or {}
    lang = "ku" if lang == "ckb" else lang
    lang = lang if lang in seo.LANGUAGES else "en"
    out = tgapp.today(data, telegram_channel._live(), auto_analysis.picked_ids(data), auto_analysis.free_ids(data), now_utc(), lang)
    return JSONResponse({"matches": out, "t": iso(now_utc())}, headers={"Cache-Control": "no-store"})


@app.get("/api/tg/explore")
def tg_explore(lang: str = "en"):
    import tgapp
    lang = "ku" if lang == "ckb" else lang
    lang = lang if lang in seo.LANGUAGES else "en"
    with closing(db()) as c, c:
        out = tgapp.explore(c, lang)
    return JSONResponse(out, headers={"Cache-Control": "public, max-age=300"})


@app.get("/api/tg/quiz")
def tg_quiz(lang: str = "en"):
    """The site's own quiz page (same design and engine), shown inside the Mini App."""
    import quiz
    lang = "ku" if lang == "ckb" else lang
    lang = lang if lang in seo.LANGUAGES else "en"
    with closing(db()) as c, c:
        board = quiz.leaderboard(c, "week", now_utc(), 10)
    return JSONResponse({"html": quiz.page(lang, board)}, headers={"Cache-Control": "no-store"})


# ------------------------------------------------------------------ Higher or Lower (real season stats)
def _hl_call(fn):
    import higher_lower
    if not community.release_enabled():
        raise HTTPException(404)
    try:
        with closing(db()) as c, c:
            return fn(c)
    except higher_lower.HLError as e:
        raise HTTPException(e.status, e.key)


@app.post("/api/hl/start")
def hl_start(authorization: str = Header(None)):
    import compare, higher_lower
    u = user_from(authorization)
    out = _hl_call(lambda c: {**higher_lower.start(c, u, compare.data()[0], now_utc()), "best": higher_lower.best(c, u)})
    return JSONResponse(out, headers={"Cache-Control": "private, no-store"})


@app.post("/api/hl/{sid}/guess")
def hl_guess(sid: str, body: dict, authorization: str = Header(None)):
    import compare, higher_lower
    u = user_from(authorization)
    out = _hl_call(lambda c: higher_lower.guess(c, sid, u, (body or {}).get("pick"), compare.data()[0], now_utc()))
    return JSONResponse(out, headers={"Cache-Control": "private, no-store"})


@app.get("/api/hl/top")
def hl_top(period: str = "week", authorization: str = Header(None)):
    import higher_lower
    u = None
    if authorization:
        try:
            u = user_from(authorization)
        except HTTPException:
            u = None
    today = now_utc().date()   # scores are stored by UTC day
    since = (today - dt.timedelta(days=today.weekday())).isoformat() if period == "week" else None
    out = _hl_call(lambda c: {"top": higher_lower.top(c, since, 20, u), "best": higher_lower.best(c, u) if u else None})
    return JSONResponse(out, headers={"Cache-Control": "no-store"})


# ------------------------------------------------------------------ Fans' Player of the Week (vote among the published Awards top 5)
@app.get("/api/potw")
def potw_get(authorization: str = Header(None)):
    import potw
    u = None
    if authorization:
        try:
            u = user_from(authorization)
        except HTTPException:
            u = None
    with closing(db()) as c, c:
        out = potw.state(c, u)
    return JSONResponse(out, headers={"Cache-Control": "private, no-store"})


# --------------------------------------------------------------- YALLA90 Fantasy
_FANTASY_POOL = {}


def _fantasy_call(fn):
    import fantasy
    try:
        with closing(db()) as c, c:
            return fn(c)
    except fantasy.FantasyError as e:
        raise HTTPException(e.status, e.key)


def _optional_user(authorization):
    if not authorization:
        return None
    try:
        return user_from(authorization)
    except HTTPException:
        return None


def _fantasy_key(u):
    return {"id": u["id"], "created": u["created"]} if u else None


@app.get("/api/fantasy/leagues")
def fantasy_leagues():
    import fantasy
    def run(c):
        fantasy.ensure(c)
        out = []
        for lid in fantasy.LEAGUES:
            gw, dl = fantasy.open_gw(c, lid, now_utc())
            out.append({"id": lid, "name": fantasy.LEAGUE_NAMES[lid], "gw": gw, "gw_no": fantasy.gw_number(gw) if gw else None,
                        "deadline": dl.isoformat() if dl else None,
                        "teams": c.execute("SELECT COUNT(*) FROM fantasy_teams WHERE league=?", (lid,)).fetchone()[0],
                        "players": c.execute("SELECT COUNT(*) FROM fantasy_players WHERE league=?", (lid,)).fetchone()[0]})
        return out
    return JSONResponse({"leagues": _fantasy_call(run), "budget": fantasy.BUDGET, "squad": fantasy.SQUAD, "per_club": fantasy.PER_CLUB,
                         "chips": fantasy.CHIPS}, headers={"Cache-Control": "public, max-age=60"})


@app.get("/api/fantasy/players/{league}")
def fantasy_players(league: str, authorization: str = Header(None)):
    """The league's players with real prices, season numbers and ownership; Premium members also get expected points."""
    import fantasy
    hit = _FANTASY_POOL.get(league)
    if not hit or time.time() - hit[0] > 300:
        rows = _fantasy_call(lambda c: fantasy.players(c, league))
        _FANTASY_POOL[league] = hit = (time.time(), rows)
    out = {"players": hit[1], "xpts": None}
    u = _optional_user(authorization)
    if u and _premium_user(u):
        def xp(c):
            gw, _ = fantasy.open_gw(c, league, now_utc())
            return fantasy.expected(c, league, gw, _ENGINE_PREMIUM() or {}) if gw else {}
        out["xpts"] = _fantasy_call(xp)
    return JSONResponse(out, headers={"Cache-Control": "private, no-store"})


@app.get("/api/fantasy/me")
def fantasy_me(authorization: str = Header(None)):
    import fantasy
    u = user_from(authorization)
    k = _fantasy_key(u)
    def run(c):
        fantasy.ensure(c)
        return {"teams": fantasy.mine(c, k, now_utc()), "can_create": fantasy.can_create(c, k, now_utc()), "premium": _premium_user(u)}
    return JSONResponse(_fantasy_call(run), headers={"Cache-Control": "private, no-store"})


@app.post("/api/fantasy/teams")
def fantasy_create(body: dict, authorization: str = Header(None)):
    import fantasy
    _leagues_on()
    u = user_from(authorization)
    tid = _fantasy_call(lambda c: fantasy.create(c, _fantasy_key(u), str((body or {}).get("league") or ""), (body or {}).get("name"), now_utc()))
    _fantasy_metric("team_new")
    return JSONResponse({"id": tid}, headers={"Cache-Control": "private, no-store"})


@app.get("/api/fantasy/team/{team_id}")
def fantasy_team(team_id: int, authorization: str = Header(None)):
    import fantasy
    u = _optional_user(authorization)
    return JSONResponse(_fantasy_call(lambda c: fantasy.view(c, team_id, _fantasy_key(u), now_utc())),
                        headers={"Cache-Control": "private, no-store"})


@app.get("/api/fantasy/team/{team_id}/summary")
def fantasy_summary(team_id: int):
    import fantasy
    return JSONResponse(_fantasy_call(lambda c: fantasy.summary(c, team_id)), headers={"Cache-Control": "public, max-age=120"})


@app.post("/api/fantasy/team/{team_id}/save")
def fantasy_save(team_id: int, body: dict, dry: int = 0, authorization: str = Header(None)):
    import fantasy
    _leagues_on()
    u = user_from(authorization)
    out = _fantasy_call(lambda c: fantasy.save(c, _fantasy_key(u), team_id, body or {}, now_utc(), dry=bool(dry)))
    if not dry:
        _FANTASY_POOL.clear()
        if out.get("transfers"):
            _fantasy_metric("transfer", out["transfers"])
        if (body or {}).get("chip"):
            _fantasy_metric("chip_" + str(body["chip"])[:3])
    return JSONResponse(out, headers={"Cache-Control": "private, no-store"})


@app.post("/api/fantasy/team/{team_id}/chip/cancel")
def fantasy_chip_cancel(team_id: int, authorization: str = Header(None)):
    import fantasy
    u = user_from(authorization)
    return JSONResponse({"ok": _fantasy_call(lambda c: fantasy.cancel_chip(c, _fantasy_key(u), team_id, now_utc()))})


@app.get("/api/fantasy/table/{league}")
def fantasy_table(league: str, period: str = "season"):
    import fantasy
    if league not in fantasy.LEAGUES or period not in ("season", "month", "week"):
        raise HTTPException(404)
    rows = _fantasy_call(lambda c: (fantasy.ensure(c), fantasy.table(c, league, period, now_utc()))[1])
    return JSONResponse({"rows": rows}, headers={"Cache-Control": "public, max-age=120"})


@app.get("/api/fantasy/insights/{league}")
def fantasy_insights(league: str):
    import fantasy
    if league not in fantasy.LEAGUES:
        raise HTTPException(404)
    def run(c):
        out = fantasy.insights(c, league)
        g = c.execute("SELECT gw FROM fantasy_gws WHERE league=? AND final=1 ORDER BY gw DESC LIMIT 1", (league,)).fetchone()
        out["totw"] = {"gw_no": fantasy.gw_number(g[0]), "xi": fantasy.team_of_week(c, league, g[0])} if g else None
        return out
    return JSONResponse(_fantasy_call(run), headers={"Cache-Control": "public, max-age=300"})


def _fantasy_metric(kind, n=1):
    try:
        import metrics
        with closing(db()) as c, c:
            metrics.bump(c, "fantasy", kind, n=max(1, min(int(n), 15)))
    except Exception:
        pass


@app.post("/api/potw")
def potw_vote(body: dict, authorization: str = Header(None)):
    import potw
    if not community.release_enabled():
        raise HTTPException(404)
    u = user_from(authorization)
    try:
        with closing(db()) as c, c:
            out = potw.vote(c, u, (body or {}).get("player"), now_utc())
    except potw.VoteError as e:
        raise HTTPException(e.status, e.key)
    return JSONResponse(out, headers={"Cache-Control": "private, no-store"})


# ------------------------------------------------------------------ friends leagues
def _leagues_on():
    if not community.release_enabled():
        raise HTTPException(404)


def _league_links(code):
    import telegram_channel
    try:
        tg = telegram_channel.app_link("lg_" + code)
    except Exception:
        tg = None
    return {"web": PUBLIC_URL + "/leagues/" + code, "telegram": tg}


def _league_call(fn):
    import friends
    try:
        with closing(db()) as c, c:
            return fn(c)
    except friends.LeagueError as e:
        raise HTTPException(e.status, e.key)


@app.get("/api/leagues")
def leagues_mine(authorization: str = Header(None)):
    _leagues_on()
    import friends
    u = user_from(authorization)
    rows = _league_call(lambda c: friends.mine(c, u))
    for r in rows:
        r["links"] = _league_links(r["code"])
    until = parse(u["premium_until"])
    premium = bool(until and until > now_utc())
    owned = sum(1 for r in rows if r["owner"])
    joined = len(rows)
    can_join = joined < (friends.MAX_JOINED if premium else friends.FREE_JOINED)
    return JSONResponse({"leagues": rows, "max_owned": friends.MAX_OWNED if premium else friends.FREE_OWNED, "premium": premium,
                         "can_create": owned < (friends.MAX_OWNED if premium else friends.FREE_OWNED) and can_join,
                         "can_join": can_join, "max_joined": friends.MAX_JOINED if premium else friends.FREE_JOINED},
                        headers={"Cache-Control": "private, no-store"})


@app.post("/api/leagues")
def leagues_create(body: dict, authorization: str = Header(None)):
    _leagues_on()
    import friends
    u = user_from(authorization)
    until = parse(u["premium_until"])
    code = _league_call(lambda c: friends.create(c, u, (body or {}).get("name"), now_utc(), premium=free_mode() or bool(until and until > now_utc()),
                                                 public=(body or {}).get("public") is True))
    return JSONResponse({"code": code, "links": _league_links(code)}, headers={"Cache-Control": "private, no-store"})


@app.get("/api/leagues/{code}/fantasy")
def league_fantasy(code: str, league: str = "39", authorization: str = Header(None)):
    """A friends league's members who play YALLA90 Fantasy in one big league, best first (members only)."""
    _leagues_on()
    import fantasy, friends
    u = user_from(authorization)
    if league not in fantasy.LEAGUES:
        raise HTTPException(404)
    def run(c):
        cd = friends.valid_code(code)
        if not friends.is_member(c, cd, u):
            raise friends.LeagueError(403, "not_member")
        members = [tuple(r) for r in c.execute("SELECT user_id, account_created FROM fan_league_members WHERE code=?", (cd,))]
        fantasy.ensure(c)
        rows = fantasy.for_members(c, members, league)
        mine = {r[0] for r in c.execute("SELECT id FROM fantasy_teams WHERE user_id=? AND account_created=?", (u["id"], u["created"]))}
        for r in rows:
            r["is_me"] = r["id"] in mine
        return rows
    return JSONResponse({"rows": _league_call(run)}, headers={"Cache-Control": "private, no-store"})


@app.get("/api/me/activity")
def me_activity(lang: str = "en", authorization: str = Header(None)):
    """The signed-in fan's activity numbers for the profile page (real counts only)."""
    import friends, higher_lower, profile_page, hl_page
    u = user_from(authorization)
    lang = "ku" if lang == "ckb" else lang
    lang = lang if lang in seo.LANGUAGES else "en"
    out = {"votes": 0, "leagues": 0, "hl_best": 0}
    with closing(db()) as c, c:
        try:
            out["votes"] = c.execute("SELECT COUNT(*) FROM potw_votes WHERE user_id=? AND account_created=?", (u["id"], u["created"])).fetchone()[0]
        except sqlite3.Error:
            pass
        out["leagues"] = friends.count_for(c, u["id"], u["created"])
        out["hl_best"] = higher_lower.best(c, u)
    hg = hl_page.strings(lang)
    out["labels"] = {**profile_page.strings(lang), "hl": hg["title"] + " · " + hg["best"]}
    return JSONResponse(out, headers={"Cache-Control": "private, no-store"})


@app.get("/api/leagues/results")
def leagues_results(lang: str = "en"):
    """Recent final scores for the league page (same real data as the site's results)."""
    import tgapp
    data, _ = public_snapshot()
    lang = "ku" if lang == "ckb" else lang
    lang = lang if lang in seo.LANGUAGES else "en"
    return JSONResponse({"matches": tgapp.results(data or {}, now_utc(), lang)}, headers={"Cache-Control": "public, max-age=120"})


@app.get("/api/leagues/ranking")
def leagues_ranking(period: str = "week", authorization: str = Header(None)):
    _leagues_on()
    import friends
    u = None
    if authorization:
        try:
            u = user_from(authorization)
        except HTTPException:
            u = None
    today = now_utc().astimezone(ZoneInfo("Asia/Baghdad"))
    start = today.replace(hour=0, minute=0, second=0, microsecond=0) - dt.timedelta(days=today.weekday())
    since = start.astimezone(dt.timezone.utc).isoformat() if period == "week" else ""
    return JSONResponse({"leagues": _league_call(lambda c: friends.ranking(c, since, u)), "period": period},
                        headers={"Cache-Control": "no-store"})


def _fixture_info(fid):
    """Teams and kick-off of a match: the current data first, then the prediction archive (real names only)."""
    import auto_analysis, predict
    data, _ = public_snapshot()
    m = seo.fixtures(data or {}).get(str(fid))
    if m:
        try:
            return {"home": auto_analysis.team(data, m["hk"])[0], "away": auto_analysis.team(data, m["ak"])[0], "kickoff": m["kickoff"]}
        except Exception:
            pass
    if time.time() - _ARCHIVE_CACHE["at"] > 600:
        _ARCHIVE_CACHE.update(at=time.time(), data=predict.load_archive() or {})
    a = _ARCHIVE_CACHE["data"].get(str(fid)) or {}
    return {"home": a["home"], "away": a["away"], "kickoff": a["kickoff"]} if a.get("home") and a.get("away") and a.get("kickoff") else None


@app.get("/api/leagues/{code}/chat")
def leagues_chat(code: str, after: int = 0, authorization: str = Header(None)):
    _leagues_on()
    import friends
    u = user_from(authorization)
    def run(c):
        now = now_utc()
        # members' activity is shown as day counts on their names (owner-approved), not as separate cards
        return {"messages": friends.chat(c, code, u, now, after), "activity": [], "activity_on": friends.activity_on(c, code)}
    return JSONResponse(_league_call(run), headers={"Cache-Control": "private, no-store"})


@app.post("/api/leagues/{code}/activity")
def leagues_activity(code: str, body: dict, authorization: str = Header(None)):
    _leagues_on()
    import friends
    u = user_from(authorization)
    on = (body or {}).get("on") is True
    return JSONResponse({"on": _league_call(lambda c: friends.set_activity(c, code, u, on))}, headers={"Cache-Control": "private, no-store"})


@app.post("/api/leagues/{code}/chat")
def leagues_chat_post(code: str, body: dict, authorization: str = Header(None)):
    _leagues_on()
    import friends
    u = user_from(authorization)
    return JSONResponse({"id": _league_call(lambda c: friends.post(c, code, u, (body or {}).get("body"), now_utc()))},
                        headers={"Cache-Control": "private, no-store"})


@app.post("/api/leagues/{code}/chat/{mid}/delete")
def leagues_chat_delete(code: str, mid: int, authorization: str = Header(None)):
    _leagues_on()
    import friends
    u = user_from(authorization)
    _league_call(lambda c: friends.delete_message(c, code, u, mid))
    return JSONResponse({"ok": True}, headers={"Cache-Control": "private, no-store"})


@app.get("/api/leagues/{code}/vote")
def leagues_vote(code: str, authorization: str = Header(None)):
    """The Fans' Player of the Week inside a league: the same vote, plus how this league's members voted."""
    _leagues_on()
    import friends, potw
    u = user_from(authorization)
    def run(c):
        st = potw.state(c, u)
        if st.get("week") and st.get("mine"):
            tally = friends.vote_tally(c, code, u, st["week"])
            total = sum(tally.values())
            st["league_total"] = total
            for p in st["candidates"]:
                n = tally.get(p["id"], 0)
                p["league_votes"], p["league_pct"] = n, round(n * 100 / total) if total else 0
        else:
            friends.vote_tally(c, code, u, st.get("week") or "")      # membership check only
        return st
    return JSONResponse(_league_call(run), headers={"Cache-Control": "private, no-store"})


@app.get("/api/leagues/public")
def leagues_public(authorization: str = Header(None)):
    _leagues_on()
    import friends
    u = None
    if authorization:
        try:
            u = user_from(authorization)
        except HTTPException:
            u = None
    return JSONResponse({"leagues": _league_call(lambda c: friends.public_list(c, u))}, headers={"Cache-Control": "no-store"})


@app.post("/api/leagues/{code}/visibility")
def leagues_visibility(code: str, body: dict, authorization: str = Header(None)):
    _leagues_on()
    import friends
    u = user_from(authorization)
    on = (body or {}).get("public") is True
    return JSONResponse({"public": _league_call(lambda c: friends.set_public(c, code, u, on))}, headers={"Cache-Control": "private, no-store"})


@app.get("/api/leagues/{code}")
def leagues_one(code: str, authorization: str = Header(None)):
    """Members see the table; anyone else sees only the name and member count (the invite preview)."""
    _leagues_on()
    import friends
    u = user_from(authorization) if authorization else None
    def run(c):
        p = friends.preview(c, code, u)
        return friends.detail(c, code, u) if p["member"] else p
    out = _league_call(run)
    out["links"] = _league_links(out["code"])
    return JSONResponse(out, headers={"Cache-Control": "private, no-store"})


@app.post("/api/leagues/{code}/join")
def leagues_join(code: str, authorization: str = Header(None)):
    _leagues_on()
    import friends
    u = user_from(authorization)
    until = parse(u["premium_until"])
    code = _league_call(lambda c: friends.join(c, code, u, now_utc(), premium=free_mode() or bool(until and until > now_utc())))
    return JSONResponse({"code": code}, headers={"Cache-Control": "private, no-store"})


@app.post("/api/leagues/{code}/leave")
def leagues_leave(code: str, authorization: str = Header(None)):
    _leagues_on()
    import friends
    u = user_from(authorization)
    return JSONResponse({"status": _league_call(lambda c: friends.leave(c, code, u))}, headers={"Cache-Control": "private, no-store"})


@app.get("/api/tg/room/{fixture}")
def tg_room_count(fixture: str, lang: str = "en"):
    """Read-only: how many people are in the site's live discussion room right now (nobody is added by asking)."""
    if not re.fullmatch(r"\d{1,12}", fixture) or lang not in seo.LANGUAGES:
        raise HTTPException(404)
    cutoff = (now_utc() - dt.timedelta(minutes=2)).isoformat()
    try:
        with closing(db()) as c:
            n = c.execute("SELECT COUNT(*) FROM fan_room_presence WHERE fixture=? AND language=? AND heartbeat>=?",
                          (fixture, lang, cutoff)).fetchone()[0]
    except sqlite3.Error:
        n = None
    return JSONResponse({"active": n}, headers={"Cache-Control": "no-store"})


@app.get("/api/tg/me")
def tg_me(authorization: str = Header(None), lang: str = "en"):
    """What the app's header and missions need: Premium, quiz XP/streak, today's predictions, quiz done today."""
    import quiz
    u = user_from(authorization)
    day = now_utc().astimezone(ZoneInfo("Asia/Baghdad")).strftime("%Y-%m-%d")
    with closing(db()) as c, c:
        q = quiz.stats(c, u, now_utc(), lang if lang in seo.LANGUAGES else "en")
        try:
            picks = c.execute("SELECT COUNT(*) FROM fan_picks WHERE user_id=? AND account_created=? AND substr(submitted,1,10)>=?",
                              (u["id"], u["created"], (now_utc() - dt.timedelta(hours=20)).strftime("%Y-%m-%d"))).fetchone()[0]
        except sqlite3.Error:
            picks = 0
        quiz_today = c.execute("SELECT 1 FROM quiz_results WHERE user_id=? AND account_created=? AND day=? AND mode='daily'",
                               (u["id"], u["created"], quiz.day_of(now_utc()))).fetchone() is not None
    m = me(u)
    try:
        import tgapp
        with closing(db()) as c, c:
            notify = tgapp.notify_on(c, u["id"])
    except Exception:
        notify = False
    return JSONResponse({"premium": m["premium"], "until": m["until"] if m["premium"] else None, "legal_renewal": m["legal_renewal"], "notify": notify,
                         "quiz": {k: q.get(k) for k in ("xp", "level", "level_title", "streak", "rank", "xp_today") if k in q},
                         "picks_today": picks, "quiz_today": quiz_today, "day": day},
                        headers={"Cache-Control": "private, no-store"})


@app.post("/api/tg/notify")
async def tg_notify(request: Request, authorization: str = Header(None)):
    """Opt in/out of bot messages: prediction results and the evening streak reminder."""
    import tgapp
    u = user_from(authorization)
    b = await request.json()
    with closing(db()) as c, c:
        n = tgapp.set_notify(c, u["id"], bool(b.get("on")))
    if not n:
        raise HTTPException(404, "not_linked")
    _tg_metric("tg_app", "notify_on" if b.get("on") else "notify_off")
    return {"notify": bool(b.get("on"))}


@app.post("/api/admin/telegram/stop")
def admin_tg_stop(body: dict, authorization: str = Header(None)):
    """Emergency stop / resume for automatic channel posts (owner only)."""
    import telegram_channel
    admin_from(authorization)
    on = bool((body or {}).get("stop"))
    with closing(db()) as c, c:
        c.execute("INSERT INTO settings VALUES('tg_channel_stop',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", ("1" if on else "0",))
        stopped = telegram_channel.stopped(c)
    print(f"telegram channel: emergency stop {'ON' if stopped else 'off'}", file=sys.stderr)
    return {"stopped": stopped}


@app.post("/api/admin/owner-report/send")
def admin_owner_report_send(authorization: str = Header(None)):
    """Owner: send the managers' daily report to my Telegram now (to check it arrives)."""
    from corporate import core as corporate_core
    admin_from(authorization)
    corp = Path(DB_PATH).parent / "corporate-v1.sqlite"
    st = _owner_report(corporate_core.Store(corp) if corp.exists() else None, force=True)
    return {"sent": st.get("sent") == f"{now_utc():%Y-%m-%d}" and not st.get("error"), "error": st.get("error")}


@app.get("/api/tg/challenge/{fixture}")
def tg_challenge(fixture: str, authorization: str = Header(None)):
    """Link for 'Challenge a friend': opens this match in the YALLA90 Mini App (the website match page if the app link is off)."""
    import telegram_channel
    user_from(authorization)
    if not seo.MATCH_ID.fullmatch(fixture):
        raise HTTPException(404)
    link = telegram_channel.startapp_link("m_" + fixture) or (PUBLIC_URL + seo.path("en", fixture))
    _tg_metric("tg_app", "challenge")
    return JSONResponse({"link": link}, headers={"Cache-Control": "private, no-store"})


@app.get("/api/tg/follows")
def tg_follows(authorization: str = Header(None)):
    import tg_follow
    u = user_from(authorization)
    with closing(db()) as c, c:
        return JSONResponse({"teams": tg_follow.ids(c, u["id"])}, headers={"Cache-Control": "private, no-store"})


@app.post("/api/tg/follow")
async def tg_follow_set(request: Request, authorization: str = Header(None)):
    """Follow / unfollow a club from the Mini App: the bot then sends its kick-off, goals, full time and new analysis."""
    import tg_follow
    u = user_from(authorization)
    if limited("tgf:" + str(u["id"]), 120, 3600):
        raise HTTPException(429, "too many requests")
    try:
        b = await request.json()
        team = str(b.get("team") or "")
    except Exception:
        raise HTTPException(400, "invalid request")
    if not re.fullmatch(r"[0-9]{1,9}", team):
        raise HTTPException(400, "invalid team")
    with closing(db()) as c, c:
        if not c.execute("SELECT 1 FROM tg_accounts WHERE user_id=?", (u["id"],)).fetchone():
            raise HTTPException(404, "not_linked")
        try:
            teams = tg_follow.set_follow(c, u["id"], team, bool(b.get("on")), iso(now_utc()))
        except ValueError:
            raise HTTPException(400, "follow limit reached")
    _tg_metric("tg_app", "follow_on" if b.get("on") else "follow_off")
    return {"teams": teams}


@app.post("/api/tg/handoff")
async def tg_handoff(request: Request, authorization: str = Header(None)):
    """A one-time, 3-minute link that opens a YALLA90 page in the phone's browser, already signed in."""
    import tgapp
    u = user_from(authorization)
    if limited("tgh:" + str(u["id"]), 120, 3600):
        raise HTTPException(429, "too many attempts")
    with closing(db()) as c, c:
        code = tgapp.new_handoff(c, u["id"])
    return JSONResponse({"code": code, "ttl": tgapp.HANDOFF_SECONDS}, headers={"Cache-Control": "no-store"})


@app.get("/go/{code}", include_in_schema=False)
def tg_go(code: str, to: str = "/"):
    import tgapp
    target = tgapp.safe_target(to)
    with closing(db()) as c, c:
        uid = tgapp.use_handoff(c, code)
    if uid:
        _tg_metric("tg_handoff", (target.split("#")[0].split("?")[0].strip("/").split("/") or ["home"])[0] or "home")
    sep = "&" if "?" in target.split("#")[0] else "?"
    path, _, frag = target.partition("#")
    dest = path + sep + "utm_source=telegram&utm_medium=miniapp" + ("#" + frag if frag else "")
    tok = make_token(uid) if uid else ""
    body = ("<!doctype html><meta charset=utf-8><meta name=robots content=noindex><meta name=viewport content='width=device-width'>"
            "<title>YALLA90</title><script>try{" + (f"localStorage.setItem('kp_tok',{json.dumps(tok)});" if tok else "")
            + f"}}catch(e){{}}location.replace({json.dumps(dest)})</script>")
    return HTMLResponse(body, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


@app.get("/tg", include_in_schema=False)
def tg_page():
    import tgapp_page
    _tg_metric("tg_app", "open")
    html = tgapp_page.HTML.replace("<head>", "<head><script>window.Y90_FREE=1</script>", 1) if free_mode() else tgapp_page.HTML
    return HTMLResponse(html, headers={"Cache-Control": "no-cache", "X-Robots-Tag": "noindex"})


@app.get("/api/admin/telegram-channel")
def telegram_channel_status(authorization: str = Header(None)):
    """Admin: is the channel on, what was sent today, and what would be posted now (preview, nothing is sent)."""
    import telegram_channel
    admin_from(authorization)
    data, _ = public_snapshot()
    now = now_utc()
    with closing(db()) as c:
        c.execute(telegram_channel.SCHEMA)
        sent = [dict(zip(("key", "sent", "kind"), r)) for r in
                c.execute("SELECT key,sent,kind FROM tg_posts ORDER BY sent DESC LIMIT 40")]
        sent_keys = {r["key"] for r in sent}
    preview = [{"key": p["key"], "text": p["text"], "photo": p.get("photo"), "card": bool(p.get("card")), "button": p.get("button")}
               for p in telegram_channel.due(data or {}, now, PUBLIC_URL) if p["key"] not in sent_keys]
    return {"enabled": telegram_channel.enabled(), "channel": os.environ.get("TELEGRAM_CHANNEL_ID", ""),
            "sent": sent, "due_now": preview}


@app.api_route("/api/admin/test/telegram", methods=["GET", "POST"])
async def admin_test_tg(request: Request, authorization: str = Header(None)):
    admin_from(authorization)
    t = await _typed(request)
    tok, chat = t.get("token") or setting("tg_token"), t.get("chat") or setting("tg_chat")
    if not tok or not chat:
        return {"ok": False, "error": "no token or chat id"}
    try:
        req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage",
                                     data=json.dumps({"chat_id": chat, "text": "✅ Football Predictions: Telegram notifications work."}).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        d = json.load(urllib.request.urlopen(req, timeout=15))
        return {"ok": bool(d.get("ok"))} if d.get("ok") else {"ok": False, "error": str(d)[:300]}
    except Exception as e:
        return {"ok": False, "error": str(e)[:300]}


@app.get("/api/admin/payments")
def admin_payments(authorization: str = Header(None)):
    admin_from(authorization)
    with closing(db()) as c:
        rows = c.execute("""SELECT p.order_id, u.email, p.plan, p.amount, p.status, p.credited, p.created, p.updated
                            FROM payments p LEFT JOIN users u ON u.id=p.user_id ORDER BY p.created DESC LIMIT 100""").fetchall()
    return {"payments": [dict(r) for r in rows]}


@app.get("/api/admin/legal")
def admin_legal(authorization: str = Header(None)):
    admin_from(authorization)
    with closing(db()) as c:
        history = [dict(row) for row in c.execute(
            "SELECT version,published_at,renewal_floor=id AS renewal_required FROM legal_publications ORDER BY id DESC"
        )]
        return {"draft": legal.draft(c), "history": history}


@app.put("/api/admin/legal")
async def save_legal(request: Request, authorization: str = Header(None)):
    admin_from(authorization)
    body = await request.json()
    if not isinstance(body, dict):
        raise HTTPException(400, "Invalid draft.")
    try:
        fields = legal.settings(body.get("fields"))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    with closing(db()) as c, c:
        c.execute("BEGIN IMMEDIATE")
        revision = legal.draft(c)["revision"]
        if type(body.get("revision")) is not int or body["revision"] != revision:
            raise HTTPException(409, "Draft changed. Reload Legal Settings.")
        updated = {"revision": revision + 1, "fields": fields}
        c.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (legal.DRAFT_KEY, json.dumps(updated)))
    return updated


@app.post("/api/admin/legal/publish")
async def publish_legal(request: Request, authorization: str = Header(None)):
    admin = admin_from(authorization)
    body = await request.json()
    if not isinstance(body, dict) or body.get("approved") is not True or type(body.get("renewal_required")) is not bool:
        raise HTTPException(400, "Explicitly approve publication and choose whether renewal is required.")
    with closing(db()) as c, c:
        c.execute("BEGIN IMMEDIATE")
        draft = legal.draft(c)
        if type(body.get("revision")) is not int or body["revision"] != draft["revision"]:
            raise HTTPException(409, "Draft changed. Reload Legal Settings.")
        try:
            fields = legal.settings(draft["fields"], publish=True)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        previous = legal.publication(c)
        if previous and previous["fields"] == fields and previous["copy"] == legal.COPY:
            raise HTTPException(409, "These policies are already published.")
        next_id = previous["id"] + 1 if previous else 1
        version = f"{legal.VERSION.split('.')[0]}.{next_id}"
        floor = next_id if body["renewal_required"] else previous["renewal_floor"] if previous else 0
        c.execute("INSERT INTO legal_publications VALUES(?,?,?,?,?,?,?)",
                  (next_id, version, json.dumps(fields), json.dumps(legal.COPY), iso(now_utc()), admin["id"], floor))
    return {"version": version}


@app.get("/api/admin/settings")
def admin_settings(authorization: str = Header(None)):
    admin_from(authorization)
    out = {k: (mask(setting(k)) if k in SECRET_SETTINGS else setting(k)) for k in ENV_DEFAULTS}
    out["plans"] = plans()
    out["set"] = {k: bool(setting(k)) for k in SECRET_SETTINGS}
    return out


@app.post("/api/admin/settings")
async def admin_save_settings(request: Request, authorization: str = Header(None)):
    admin_from(authorization)
    b = await request.json()
    rows = []
    for k in SECRET_SETTINGS:
        v = str(b.get(k) or "").strip()
        if v and "•" not in v:                      # empty or masked = keep the current value
            rows.append((k, v))
    if b.get("tg_chat") is not None:
        rows.append(("tg_chat", re.sub(r"[^0-9\-@A-Za-z_]", "", str(b["tg_chat"]))[:64]))
    if b.get("pay_currency") in ("usdttrc20", "usdterc20", "usdtbsc", "usdtsol", "usdtmatic"):
        rows.append(("pay_currency", b["pay_currency"]))
    if b.get("paypal_mode") in ("live", "sandbox"):
        rows.append(("paypal_mode", b["paypal_mode"]))
    if b.get("free_mode") in ("0", "1"):
        rows.append(("free_mode", b["free_mode"]))
    for k, n in (("blog_author", 80), ("blog_author_bio", 300)):
        if isinstance(b.get(k), str):
            rows.append((k, b[k].strip()[:n]))
    if isinstance(b.get("plans"), dict):
        p = {}
        for k in ("week", "month", "year"):
            v = b["plans"].get(k) or {}
            price, days = float(v.get("price", 0)), int(v.get("days", 0))
            if not (0.5 <= price <= 10000 and 1 <= days <= 3650):
                raise HTTPException(400, f"invalid plan {k}")
            p[k] = {"days": days, "price": round(price, 2)}
        rows.append(("plans", json.dumps(p)))
    if b.get("free_per_day") is not None:
        n = int(b["free_per_day"])
        if not 0 <= n <= 20:
            raise HTTPException(400, "free_per_day must be 0-20")
        rows.append(("free_per_day", str(n)))
    if b.get("live_every_min") is not None:
        n = int(b["live_every_min"])
        if not 0 <= n <= 60:
            raise HTTPException(400, "live_every_min must be 0-60")
        rows.append(("live_every_min", str(n)))
    if b.get("build_every_hours") is not None:
        h = float(b["build_every_hours"])
        if not 1 <= h <= 48:
            raise HTTPException(400, "build_every_hours must be 1-48")
        rows.append(("build_every_hours", str(h)))
    with closing(db()) as c, c:
        c.executemany("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", rows)
    return {"saved": [k for k, _ in rows]}


@app.post("/api/admin/rebuild")
def admin_rebuild(authorization: str = Header(None)):
    admin_from(authorization)
    threading.Thread(target=build_now, daemon=True).start()
    return {"started": True}


def _get_json(url, headers):
    req = urllib.request.Request(url, headers={"User-Agent": "predict-admin", **headers})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


@app.api_route("/api/admin/test/api-football", methods=["GET", "POST"])
async def admin_test_api(request: Request, authorization: str = Header(None)):
    """Uses the /status endpoint, which does not count against the daily quota. Tests the typed key if there is one."""
    admin_from(authorization)
    key = (await _typed(request)).get("key") or setting("api_football_key")
    if not key:
        return {"ok": False, "error": "no key"}
    try:
        d = _get_json(f"{config.API_FOOTBALL_BASE.rstrip('/')}/status", {"x-apisports-key": key})
        r = d.get("response") or {}
        if d.get("errors"):
            return {"ok": False, "error": str(d["errors"])[:300]}
        return {"ok": True, "plan": (r.get("subscription") or {}).get("plan"), "end": (r.get("subscription") or {}).get("end"),
                "used": (r.get("requests") or {}).get("current"), "limit": (r.get("requests") or {}).get("limit_day")}
    except Exception as e:
        return {"ok": False, "error": str(e)[:300]}


@app.api_route("/api/admin/test/nowpayments", methods=["GET", "POST"])
async def admin_test_np(request: Request, authorization: str = Header(None)):
    admin_from(authorization)
    t = await _typed(request)
    key = t.get("key") or setting("np_api_key")
    if not key:
        return {"ok": False, "error": "no key"}
    try:
        st = _get_json(f"{NP_BASE}/status", {})
        coins = _get_json(f"{NP_BASE}/merchant/coins", {"x-api-key": key})
        sel = coins.get("selectedCurrencies") or []
        cur = setting("pay_currency")
        mn = None
        try:
            d = _get_json(f"{NP_BASE}/min-amount?currency_from={cur}&currency_to={cur}&fiat_equivalent=usd", {"x-api-key": key})
            mn = round(float(d["fiat_equivalent"]), 2) if d.get("fiat_equivalent") is not None else None
        except Exception as e:
            print(f"NOWPayments min-amount (admin test) failed: {e}", file=sys.stderr)
        cheapest = min((float(p["price"]) for p in plans().values()), default=None)
        print(f"NOWPayments test: coins={sel} currency={cur} min=${mn} cheapest=${cheapest}", file=sys.stderr)
        return {"ok": True, "api": st.get("message"), "currency": cur, "min_usd": mn, "cheapest": cheapest, "coins": sel[:40],
                "currency_enabled": (cur in [x.lower() for x in sel]) if sel else None, "ipn_secret": bool(t.get("secret") or setting("np_ipn_secret"))}
    except Exception as e:
        return {"ok": False, "error": str(e)[:300]}


@app.get("/api/admin/backup")
def admin_backup(authorization: str = Header(None)):
    """Download the whole database (members, payments, settings) as one file."""
    admin_from(authorization)
    os.makedirs(BACKUP_DIR, exist_ok=True)
    fp = os.path.join(BACKUP_DIR, "download.db")
    snapshot_db(fp)
    return FileResponse(fp, media_type="application/octet-stream", filename=f"backup-{now_utc():%Y-%m-%d}.db")


@app.post("/api/admin/backup/verify")
def admin_backup_verify(authorization: str = Header(None)):
    """Run the restore drill now on the newest daily backup."""
    admin_from(authorization)
    files = sorted(f for f in os.listdir(BACKUP_DIR) if f.startswith("site-") and f.endswith(".db")) if os.path.isdir(BACKUP_DIR) else []
    if not files:
        daily_backup()
        files = sorted(f for f in os.listdir(BACKUP_DIR) if f.startswith("site-") and f.endswith(".db"))
    return restore_drill(os.path.join(BACKUP_DIR, files[-1]))


@app.get("/api/admin/users.csv")
def admin_users_csv(authorization: str = Header(None)):
    admin_from(authorization)
    import csv, io
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["email", "created", "premium_until", "paid_usd", "admin"])
    with closing(db()) as c:
        for r in c.execute("""SELECT u.email, u.created, u.premium_until, u.is_admin,
                              (SELECT COALESCE(SUM(amount),0) FROM payments p WHERE p.user_id=u.id AND p.credited=1) paid
                              FROM users u ORDER BY u.id"""):
            w.writerow([r["email"], r["created"], r["premium_until"] or "", r["paid"], r["is_admin"]])
    return Response("\ufeff" + out.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="members-{now_utc():%Y-%m-%d}.csv"'})


@app.get("/admin")
def admin_page():
    if community.release_enabled():
        page=Path(HERE,"admin.html").read_text().replace('</body>',
                                     '<script defer src="/assets/moderation.js"></script><script defer src="/assets/analysis-media.js"></script><script defer src="/assets/approvals.js"></script></body>',1)
        return Response(page,media_type="text/html",headers={"Cache-Control":"no-store"})
    return FileResponse(os.path.join(HERE, "admin.html"), media_type="text/html", headers={"Cache-Control": "no-cache"})


@app.post("/api/rebuild")
def rebuild(authorization: str = Header(None)):
    if not hmac.compare_digest((authorization or ""), f"Bearer {SECRET_KEY}"):
        raise HTTPException(401)
    threading.Thread(target=build_now, daemon=True).start()
    return {"started": True}


DOCS = os.path.join(HERE, "docs")
os.makedirs(DOCS, exist_ok=True)


def client_ip(request):
    """The visitor's IP as Railway's edge saw it. X-Real-IP is set by the edge; the left-most X-Forwarded-For entry is
    whatever the client typed, so it is never trusted (it let anyone dodge the per-IP limits)."""
    import ipaddress
    for raw in (request.headers.get("x-real-ip", ""),
                (request.headers.get("x-forwarded-for", "").split(",") or [""])[-1]):
        raw = raw.strip()
        try:
            return str(ipaddress.ip_address(raw))
        except ValueError:
            continue
    return request.client.host if request.client else ""


def client_country(request):
    if geo._reader is not None:          # real lookup; unknown IPs stay unknown
        return geo.country(client_ip(request))
    return geo.from_language(request.headers.get("accept-language", ""))   # rough guess until the database is ready


BOT = re.compile(r"bot|crawl|spider|slurp|preview|monitor|curl|wget|python|headless|yalla90-qa|lighthouse|pagespeed|"
                 r"externalagent|webindexer|externalhit|indexer|scrap|fetcher|httpclient|okhttp|go-http|java/|axios", re.I)
_CHROME = re.compile(r"(?:Chrome|Chromium)/(\d+)\.")
OLD_CHROME = 140          # Jan 2027: Chrome is at 159; scrapers rotate cloud IPs (e.g. Alibaba Singapore) with 132/133


def is_bot(ua):
    """Crawlers and scrapers: named bots, plus browsers so old that real people no longer run them."""
    if not ua or BOT.search(ua):
        return True
    m = _CHROME.search(ua)
    return bool(m and int(m.group(1)) < OLD_CHROME)
CARD_CRAWLERS = ("ClaudeBot", "anthropic-ai", "GPTBot", "CCBot", "Googlebot-Image", "Bytespider", "Amazonbot", "PerplexityBot",
                 "meta-externalagent", "Applebot", "bingbot", "AhrefsBot", "SemrushBot", "DotBot", "MJ12bot", "PetalBot", "YandexBot")
SOCIAL_PREVIEW = re.compile(r"facebookexternalhit|facebookcatalog|Twitterbot|WhatsApp|TelegramBot|Slackbot|Discordbot|LinkedInBot|"
                            r"Pinterest|redditbot|SkypeUriPreview|vkShare|Viber|Snapchat|iMessage|Iframely|Embedly", re.I)


def card_request_ok(request):
    """Share cards are made for people and for social link previews; other crawlers get 403 (they otherwise fetch
    every card in every language). Also trims the card folder now and then."""
    try:
        import storage_guard
        storage_guard.trim_cards_soon(os.path.join(os.path.dirname(DB_PATH), "share-cards"))
    except Exception:
        pass
    ua = request.headers.get("user-agent", "")
    if ua and BOT.search(ua) and not SOCIAL_PREVIEW.search(ua):
        raise HTTPException(403)


def visitor_hash(request, day):
    ua = request.headers.get("user-agent", "")
    return hashlib.sha256(f"{day}|{client_ip(request)}|{ua}|{SECRET_KEY}".encode()).hexdigest()[:20]


def count_visit(request):
    """Privacy-friendly counting: no cookies, IP is only used inside a daily hash that cannot be reversed."""
    ua = request.headers.get("user-agent", "")
    if is_bot(ua):
        return
    day = now_utc().strftime("%Y-%m-%d")
    ip = client_ip(request)
    h = visitor_hash(request, day)
    lang = (request.headers.get("accept-language", "").split(",")[0].split(";")[0].strip() or "?")[:12]
    cc = client_country(request)
    try:
        with closing(db()) as c, c:
            c.execute("INSERT OR IGNORE INTO visits(day,h,lang,country) VALUES(?,?,?,?)", (day, h, lang, cc))
            c.execute("INSERT INTO visit_quality(day,h,pages,js) VALUES(?,?,1,0) "
                      "ON CONFLICT(day,h) DO UPDATE SET pages=pages+1", (day, h))
            c.execute("INSERT INTO pageviews(day,n) VALUES(?,1) ON CONFLICT(day) DO UPDATE SET n=n+1", (day,))
            import metrics
            metrics.page(c, request.url.path, request.headers.get("referer", ""), request.url.query,
                         urllib.parse.urlsplit(PUBLIC_URL).hostname or "", day)
            src = metrics.source(request.headers.get("referer", ""), request.url.query, urllib.parse.urlsplit(PUBLIC_URL).hostname or "")
            if src and src != "direct":                      # where today's visitor came from (same daily hash, no cookie)
                c.execute(VISIT_SOURCE)
                c.execute("INSERT OR IGNORE INTO visit_source(day,h,src) VALUES(?,?,?)", (day, h, src))
            if src == "telegram":
                q = urllib.parse.parse_qs(request.url.query or "")
                kind = (q.get("utm_content") or [""])[0].lower()
                kind = kind if re.fullmatch(r"[a-z0-9_]{1,24}", kind) else ("miniapp" if (q.get("utm_medium") or [""])[0] == "miniapp" else "other")
                c.execute(TG_VISIT)
                if c.execute("INSERT OR IGNORE INTO tg_visit(day,h,kind) VALUES(?,?,?)", (day, h, kind)).rowcount:
                    metrics.bump(c, "tg_click", kind)
                    metrics.bump(c, "tg_click_hour", now_utc().astimezone(ZoneInfo("Asia/Baghdad")).strftime("%H"))
    except sqlite3.Error:
        pass


VISIT_SOURCE = "CREATE TABLE IF NOT EXISTS visit_source(day TEXT NOT NULL, h TEXT NOT NULL, src TEXT NOT NULL, PRIMARY KEY(day,h))"
TG_VISIT = "CREATE TABLE IF NOT EXISTS tg_visit(day TEXT NOT NULL, h TEXT NOT NULL, kind TEXT NOT NULL, PRIMARY KEY(day,h))"
TG_ORDER = "CREATE TABLE IF NOT EXISTS tg_order(order_id TEXT PRIMARY KEY, kind TEXT NOT NULL)"


def _tg_kind(c, request):
    """The kind of Telegram post today's visitor came from (or None): for sign-up and Premium attribution."""
    day = now_utc().strftime("%Y-%m-%d")
    c.execute(TG_VISIT)
    row = c.execute("SELECT kind FROM tg_visit WHERE day=? AND h=?", (day, visitor_hash(request, day))).fetchone()
    return row[0] if row else None


def _signup_source(c, request):
    """New account: count it under the source this visitor arrived from today (telegram, google, facebook ...)."""
    try:
        import metrics
        day = now_utc().strftime("%Y-%m-%d")
        c.execute(VISIT_SOURCE)
        row = c.execute("SELECT src FROM visit_source WHERE day=? AND h=?", (day, visitor_hash(request, day))).fetchone()
        metrics.bump(c, "signup_source", row[0] if row else "direct")
        kind = _tg_kind(c, request) if row and row[0] == "telegram" else None
        if kind:
            metrics.bump(c, "tg_signup", kind)
    except sqlite3.Error:
        pass


@app.middleware("http")
async def _count_html_pages(request: Request, call_next):
    """Every human HTML page view counts (home, matches, analysis, news, transfers, teams, players, leagues ...),
    so the managers' visitor, section and language figures cover the whole site."""
    response = await call_next(request)
    try:
        if request.method == "GET" and response.status_code == 200 and response.headers.get("content-type", "").startswith("text/html"):
            import seo_assist
            override = seo_assist.live(DB_PATH).get(request.url.path)
            if override:
                # owner-approved SEO title and description (EDITOR's SEO assistant)
                body = b"".join([chunk async for chunk in response.body_iterator])
                html = seo_assist.apply(body.decode("utf-8", "replace"), *override)
                headers = {k: v for k, v in response.headers.items() if k.lower() not in ("content-length", "content-encoding")}
                response = Response(html, status_code=200, headers=headers, media_type="text/html")
    except Exception:
        pass
    try:
        if (request.method == "GET" and response.status_code == 200
                and response.headers.get("content-type", "").startswith("text/html")
                and not request.url.path.startswith(("/admin", "/api", "/private", "/offline"))):
            from starlette.concurrency import run_in_threadpool
            await run_in_threadpool(count_visit, request)
    except Exception:
        pass
    return response


def public_snapshot():
    import sources

    data, raw = seo.public_snapshot(os.path.dirname(PUBLIC_INDEX), DOCS)
    if data is None:
        return data, raw
    past = data.get("past", [])
    eligible = archive_policy.public_past(past, archive_policy.live_evidence(sources.LIVE_FILE), now_utc())
    if len(past) == len(eligible):
        return data, raw
    filtered = {**data, "past": eligible}
    return filtered, seo.script_json(filtered).encode()


@app.head("/", include_in_schema=False)
@app.head("/healthz", include_in_schema=False)
def head_ok():
    return Response(status_code=200)


@app.get("/healthz", include_in_schema=False)
def health():
    try:
        uri = Path(DB_PATH).resolve().as_uri() + "?mode=rw"
        with closing(sqlite3.connect(uri, uri=True, timeout=2)) as c:
            c.execute("SELECT 1 FROM users LIMIT 1").fetchone()
            c.execute("SELECT 1 FROM payments LIMIT 1").fetchone()
    except sqlite3.Error:
        raise HTTPException(503, "database unavailable")
    data, _ = public_snapshot()
    if data is None:
        raise HTTPException(503, "public predictions unavailable")
    return {"status": "ok"}


@app.get("/index.html")
def legacy_index():
    return RedirectResponse("/", status_code=308)


@app.get("/data.json")
def public_data():
    _, raw = public_snapshot()
    if raw is None:
        raise HTTPException(503)
    return Response(raw, media_type="application/json", headers={"Cache-Control": "no-store"})


@app.get("/news")
@app.get("/lang/{language}/news")
def news_hub(language: str = "en", league: str | None = None):
    import news
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    data, _ = public_snapshot()
    with closing(db()) as c, c:
        items = news.reports(c, 60, league=league if league and league.isdecimal() else None)
        everything = news.reports(c, 200)
        import round_reports
        rounds = round_reports.recent(c, 6, league=league if league and league.isdecimal() else None)
    names = {}
    for f in everything:
        names.setdefault(f["league"]["id"], f["league"]["name"] or f["league"]["id"])
    t = news.T[language]
    canonical = PUBLIC_URL + news.path(language)
    alts = [(l, PUBLIC_URL + news.path(l)) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + news.path("en"))]
    content = news.hub(items, language, list(names.items())[:14], league) if items else analysis_release.empty_state(t["hub_sub"])
    if rounds:
        strip = round_reports.strip(rounds, language)
        content = content.replace("<!--ROUNDS-->", strip, 1) if "<!--ROUNDS-->" in content else strip + content
    return analysis_release.page(language, t["hub"], canonical, content, alts, active="news", description=t["hub_sub"])


@app.get("/news/round/{key}")
@app.get("/lang/{language}/news/round/{key}")
def round_report_page(key: str, language: str = "en"):
    import news, round_reports, auto_analysis
    if language not in seo.LANGUAGES or not re.fullmatch(r"[\w-]{3,80}", key):
        raise HTTPException(404)
    data, _ = public_snapshot()
    with closing(db()) as c, c:
        r = round_reports.get(c, key)
        if not r:
            raise HTTPException(404)
        ids = [g["id"] for g in r["facts"]["games"]]
        published = {}
        for f in news.reports(c, 400, league=r["league"]):
            if str(f["fixture"]) in ids:
                published[str(f["fixture"])] = f
    picked = {str(x) for x in auto_analysis.picked_ids(data or {})}
    body = round_reports.page(r, language, data or {}, published, picked)
    canonical = PUBLIC_URL + round_reports.path(language, r)
    alts = [(l, PUBLIC_URL + round_reports.path(l, r)) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + round_reports.path("en", r))]
    head = f'<script type="application/ld+json">{seo.script_json(round_reports.json_ld(r, language, PUBLIC_URL))}</script>'
    return analysis_release.page(language, round_reports.title(r, language), canonical, body, alts, active="news", show_title=False,
                                 description=round_reports.t(language, "desc", l=r["facts"]["league_name"], r=round_reports.round_name(r["round"], language)),
                                 head=head)


@app.get("/news/{ident}")
@app.get("/lang/{language}/news/{ident}")
def news_article(ident: str, language: str = "en"):
    import news
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    fixture = ident.split("-", 1)[0]
    if not fixture.isdecimal():
        raise HTTPException(404)
    with closing(db()) as c, c:
        f = news.report(c, fixture)
        if not f:
            raise HTTPException(404)
        related = news.related(c, f)
    if ident != news.path("en", f).rsplit("/", 1)[1]:
        return RedirectResponse(news.path(language, f), status_code=308)
    canonical = PUBLIC_URL + news.path(language, f)
    alts = [(l, PUBLIC_URL + news.path(l, f)) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + news.path("en", f))]
    head = f'<script type="application/ld+json">{seo.script_json(news.json_ld(f, language, PUBLIC_URL))}</script>'
    return analysis_release.page(language, news.headline(f, language), canonical, news.article(f, language, related, str(f["fixture"]) in seo.fixtures(public_snapshot()[0] or {})), alts,
                                 active="news", show_title=False, description=news.story(f, language)[0], head=head,
                                 image=f"{PUBLIC_URL}/share/analysis/{f['fixture']}.png?lang={language}")


@app.get("/transfers")
@app.get("/lang/{language}/transfers")
def transfers_hub(language: str = "en", status: str | None = None):
    import transfers
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    status = status if status in ("official", "reported", "rumour") else None
    with closing(db()) as c, c:
        items = transfers.fill_logos(transfers.stories(c, 60, status=status), public_snapshot()[0] or {})
        press = transfers.press(c, 20)
        counts = dict(c.execute("SELECT status, COUNT(*) FROM transfer_stories GROUP BY status").fetchall())
    t = transfers.T[language]
    canonical = PUBLIC_URL + transfers.path(language)
    alts = [(l, PUBLIC_URL + transfers.path(l)) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + transfers.path("en"))]
    return analysis_release.page(language, t["hub"], canonical, transfers.hub(items, press, language, status, counts=counts), alts,
                                 active="transfers", show_title=False, description=t["sub"])


@app.get("/transfers/{ident}")
@app.get("/lang/{language}/transfers/{ident}")
def transfers_article(ident: str, language: str = "en"):
    import transfers
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    sid = ident.split("-", 1)[0]
    if not re.fullmatch(r"[0-9a-f]{10}", sid):
        raise HTTPException(404)
    with closing(db()) as c, c:
        s = transfers.story(c, sid)
        if not s:
            raise HTTPException(404)
        related = transfers.fill_logos(transfers.stories(c, 20, exclude=sid), public_snapshot()[0] or {})
        transfers.fill_logos([s], public_snapshot()[0] or {})
        press_more = transfers.press(c, 12)
    if ident != transfers.path("en", s).rsplit("/", 1)[1]:
        return RedirectResponse(transfers.path(language, s), status_code=308)
    canonical = PUBLIC_URL + transfers.path(language, s)
    alts = [(l, PUBLIC_URL + transfers.path(l, s)) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + transfers.path("en", s))]
    tx = transfers.text(s, language)
    head = f'<script type="application/ld+json">{seo.script_json(transfers.json_ld(s, language, PUBLIC_URL))}</script>'
    return analysis_release.page(language, tx["headline"], canonical, transfers.article(s, language, related, public_snapshot()[0] or {}, press_more), alts,
                                 active="transfers", show_title=False, description=(tx.get("body") or [""])[0], head=head)


@app.get("/team/{ident}")
@app.get("/lang/{language}/team/{ident}")
def team_page(ident: str, language: str = "en"):
    import club_pages
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    tid = ident.split("-", 1)[0]
    data, _ = public_snapshot()
    data = data or {}
    row = (data.get("teams") or {}).get(tid)
    fallback = None
    if tid.isdecimal() and not row:
        reg = _registered_team(tid)
        if reg:
            row, lid, lmeta = reg
            data = dict(data, teams={**(data.get("teams") or {}), tid: row},
                        leagues={**(data.get("leagues") or {}), **({lid: lmeta} if lid and lmeta and lid not in (data.get("leagues") or {}) else {})})
            fallback = lid
    if not tid.isdecimal() or not row:
        raise HTTPException(404)
    if ident != club_pages.team_path("en", tid, row[0]).rsplit("/", 1)[1]:
        return RedirectResponse(club_pages.team_path(language, tid, row[0]), status_code=308)
    with closing(db()) as c:
        body = club_pages.team_page(data, language, tid, c, follow_html=_follow_button(language, tid), league=fallback)
    canonical = PUBLIC_URL + club_pages.team_path(language, tid, row[0])
    alts = [(l, PUBLIC_URL + club_pages.team_path(l, tid, row[0])) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + club_pages.team_path("en", tid, row[0]))]
    head = f'<script type="application/ld+json">{seo.script_json(club_pages.team_schema(data, language, tid, PUBLIC_URL))}</script>'
    return analysis_release.page(language, club_pages.t(language, "team_t", t=row[0]), canonical, body, alts, active="home",
                                 show_title=False, description=club_pages.t(language, "team_d", t=row[0]), head=head)


@app.get("/player/{ident}")
@app.get("/lang/{language}/player/{ident}")
def player_page(ident: str, language: str = "en"):
    import club_pages
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    pid = ident.split("-", 1)[0]
    if not pid.isdecimal():
        raise HTTPException(404)
    data, _ = public_snapshot()
    body, p = club_pages.player_page(data or {}, language, pid)
    if not p:
        raise HTTPException(404)
    if ident != club_pages.player_path("en", p["id"], p["name"]).rsplit("/", 1)[1]:
        return RedirectResponse(club_pages.player_path(language, p["id"], p["name"]), status_code=308)
    canonical = PUBLIC_URL + club_pages.player_path(language, p["id"], p["name"])
    alts = [(l, PUBLIC_URL + club_pages.player_path(l, p["id"], p["name"])) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + club_pages.player_path("en", p["id"], p["name"]))]
    head = f'<script type="application/ld+json">{seo.script_json(club_pages.player_schema(data or {}, language, p, PUBLIC_URL))}</script>'
    return analysis_release.page(language, club_pages.t(language, "player_t", p=p["name"]), canonical, body, alts, active="home",
                                 show_title=False, description=club_pages.t(language, "player_t", p=p["name"]), head=head,
                                 image=p.get("photo"))


def _compare_views(days=7):
    """Most viewed comparison pairs (real human page views, counted below) for the trending list."""
    try:
        with closing(db()) as c:
            since = (now_utc() - dt.timedelta(days=days)).strftime("%Y-%m-%d")
            rows = c.execute("SELECT key, SUM(n) FROM metric_counts WHERE kind='compare_pair' AND day>=? GROUP BY key "
                             "ORDER BY 2 DESC LIMIT 12", (since,)).fetchall()
        return tuple(k for k, n in rows if n >= 3)
    except sqlite3.Error:
        return ()


@app.get("/compare")
@app.get("/lang/{language}/compare")
def compare_home(language: str = "en"):
    import compare
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    pop = compare.popular(_compare_views())
    canonical = PUBLIC_URL + compare.prefix(language) + "/compare"
    alts = [(l, PUBLIC_URL + compare.prefix(l) + "/compare") for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + "/compare")]
    return analysis_release.page(language, compare.tr(language, "title"), canonical, compare.landing(language, pop), alts,
                                 active="home", show_title=False, description=compare.tr(language, "sub"))


_TEAM_WARM = [0.0]


def _team_views(days=7):
    try:
        with closing(db()) as c:
            since = (now_utc() - dt.timedelta(days=days)).strftime("%Y-%m-%d")
            rows = c.execute("SELECT key, SUM(n) FROM metric_counts WHERE kind='compare_team' AND day>=? GROUP BY key "
                             "ORDER BY 2 DESC LIMIT 12", (since,)).fetchall()
        return tuple(k for k, n in rows if n >= 3)
    except sqlite3.Error:
        return ()


@app.get("/compare/teams")
@app.get("/lang/{language}/compare/teams")
def compare_teams_home(language: str = "en"):
    import compare, team_compare
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    data, _ = public_snapshot()
    canonical = PUBLIC_URL + compare.prefix(language) + "/compare/teams"
    alts = [(l, PUBLIC_URL + compare.prefix(l) + "/compare/teams") for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + "/compare/teams")]
    return analysis_release.page(language, compare.tr(language, "t_title"), canonical, team_compare.landing(language, data or {}, _team_views()),
                                 alts, active="home", show_title=False, description=compare.tr(language, "t_card_sub"))


@app.get("/compare/teams/{ident}")
@app.get("/lang/{language}/compare/teams/{ident}")
def compare_teams_pair(ident: str, request: Request, language: str = "en", season: int | None = None):
    import compare, team_compare
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    ids = compare.parse_pair(ident)
    if not ids or ids[0] == ids[1]:
        raise HTTPException(404)
    data, _ = public_snapshot()
    a, b = team_compare.team(ids[0], data or {}, season), team_compare.team(ids[1], data or {}, season)
    if not a or not b:
        raise HTTPException(404)
    path = team_compare.team_path(language, a, b)
    if ident != path.rsplit("/", 1)[1]:
        return RedirectResponse(path + (f"?season={season}" if season else ""), status_code=308)
    views = _team_views()
    first, second = sorted((a, b), key=lambda t: t["id"])
    canonical = PUBLIC_URL + team_compare.team_path(language, first, second)
    alts = [(l, PUBLIC_URL + team_compare.team_path(l, first, second)) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + team_compare.team_path("en", first, second))]
    head = "" if (team_compare.indexable(a["id"], b["id"], data or {}, views) and not season) else '<meta name="robots" content="noindex,follow">'
    ua = request.headers.get("user-agent", "")
    if not is_bot(ua) and not limited("tcmp:" + client_ip(request) + ident, 3, 3600):
        try:
            import metrics
            with closing(db()) as c, c:
                metrics.bump(c, "compare_team", f"{first['id']}-vs-{second['id']}")
        except Exception:
            pass
    title = compare.tr(language, "h1", a=a["name"], b=b["name"])
    return analysis_release.page(language, title, canonical, team_compare.page(language, a, b, data or {}, views), alts, active="home",
                                 show_title=False, description=compare.tr(language, "t_desc", a=a["name"], b=b["name"]),
                                 head=head, image=a.get("logo") or "")


@app.get("/api/compare/teams/search")
def compare_teams_search(q: str = ""):
    import team_compare
    return JSONResponse(team_compare.search(q[:60], public_snapshot()[0] or {}), headers={"Cache-Control": "public, max-age=600"})


# ------------------------------------------------ Explore sections open to everyone (AdSense / Google can read them)
_EXPLORE_BOX = re.compile(r'<div id="(stFull|hsFull|pwFull|wkFull|mkFull|awFull|acFull|pcFull)"([^>]*)>'
                          r'(<section class="[a-z]+-card [a-z]+-lock">.*?</section>)', re.S)
_EXPLORE_CACHE = {}
import html as html_lib


def _explore_full(fid, a, lang):
    """The same full content the signed-in view loads, rendered without an account (free level, never Premium)."""
    site = public_snapshot()[0] or {}
    if fid == "stFull":
        import stats_centre
        return stats_centre.body(lang, site, a.get("league") or None, free_mode())
    if fid == "hsFull":
        import history
        return history.body(lang, a["c"], history.link_map(site)) if a.get("c") in history.SLUGS else None
    if fid == "pwFull":
        import power
        d, l = _power_data(), a.get("list") or "hub"
        if not d:
            return None
        hist = None
        if l == "history":
            with closing(db()) as c, c:
                hist = power.history(c)
        return power.full(lang, d, l, hist)
    if fid == "wkFull":
        import wonderkids
        with closing(db()) as c, c:
            rows = wonderkids.data(c)
        return wonderkids.full(lang, rows, a.get("list") or "hub")
    if fid == "awFull":
        import awards
        with closing(db()) as c, c:
            data, archive = awards.load(c, a.get("w", "")), awards.weeks(c)
        return awards.full(lang, data, archive) if data else None
    if fid == "mkFull":
        import market
        with closing(db()) as c, c:
            return market.body(lang, c, site, now_utc(), free_mode())
    if fid == "acFull":
        return (_ac_article(a.get("k", ""), a.get("i", ""), lang) or {}).get("full")
    if fid == "pcFull":
        import compare, team_compare
        x, y = int(a.get("a") or 0), int(a.get("b") or 0)
        if a.get("k") == "player":
            pa, pb = compare.player(x, site), compare.player(y, site)
            return compare.body(lang, pa, pb) if pa and pb else None
        season = int(a["s"]) if (a.get("s") or "").isdigit() else None
        ta, tb = team_compare.team(x, site, season), team_compare.team(y, site, season)
        return team_compare.body(lang, ta, tb, site, free_mode()) if ta and tb else None
    return None


def _open_explore(content, lang):
    def fill(m):
        attrs = dict(re.findall(r'data-([a-z]+)="([^"]*)"', m.group(2)))
        key = (m.group(1), tuple(sorted(attrs.items())), lang)
        hit = _EXPLORE_CACHE.get(key)
        if hit and time.time() - hit[0] < 600:
            html = hit[1]
        else:
            try:
                html = _explore_full(m.group(1), {k: html_lib.unescape(v) for k, v in attrs.items()}, lang)
            except HTTPException:
                html = None
            if len(_EXPLORE_CACHE) > 600:
                _EXPLORE_CACHE.clear()
            _EXPLORE_CACHE[key] = (time.time(), html)
        return m.group(0) if not html else f'<div id="{m.group(1)}"{m.group(2)}>{html}'
    return _EXPLORE_BOX.sub(fill, content, count=1)


import analysis_release as _ar
_ar.OPEN = _open_explore


@app.get("/api/compare/full")
def compare_full(k: str = "", a: int = 0, b: int = 0, s: str = "", lang: str = "en", authorization: str = Header(None)):
    """The full comparison is free but needs an account (login required)."""
    import compare, team_compare
    premium = _premium_user(user_from(authorization))
    if lang not in seo.LANGUAGES or a <= 0 or b <= 0 or a == b or k not in ("player", "team"):
        raise HTTPException(400, "invalid comparison")
    data, _ = public_snapshot()
    if k == "player":
        pa, pb = compare.player(a, data or {}), compare.player(b, data or {})
        if not pa or not pb:
            raise HTTPException(404)
        html = compare.body(lang, pa, pb)
    else:
        season = int(s) if s.isdigit() else None
        ta, tb = team_compare.team(a, data or {}, season), team_compare.team(b, data or {}, season)
        if not ta or not tb:
            raise HTTPException(404)
        html = team_compare.body(lang, ta, tb, data or {}, premium)
    return JSONResponse({"html": html}, headers={"Cache-Control": "private, no-store"})


@app.get("/compare/{ident}")
@app.get("/lang/{language}/compare/{ident}")
def compare_pair(ident: str, request: Request, language: str = "en"):
    import compare
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    ids = compare.parse_pair(ident)
    if not ids or ids[0] == ids[1]:
        raise HTTPException(404)
    data, _ = public_snapshot()
    a, b = compare.player(ids[0], data or {}), compare.player(ids[1], data or {})
    if not a or not b:
        raise HTTPException(404)
    path = compare.pair_path(language, a, b)
    if ident != path.rsplit("/", 1)[1]:
        return RedirectResponse(path, status_code=308)
    pop = compare.popular(_compare_views())
    indexed = compare.popular(_compare_views(), limit=SITEMAP_PAIRS)   # same list as sitemap-compare.xml
    first, second = sorted((a, b), key=lambda p: p["id"])
    canonical = PUBLIC_URL + compare.pair_path(language, first, second)
    alts = [(l, PUBLIC_URL + compare.pair_path(l, first, second)) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + compare.pair_path("en", first, second))]
    head = "" if compare.indexable(a["id"], b["id"], indexed) else '<meta name="robots" content="noindex,follow">'
    ua = request.headers.get("user-agent", "")
    if not is_bot(ua) and not limited("cmp:" + client_ip(request) + ident, 3, 3600):
        try:
            import metrics
            with closing(db()) as c, c:
                metrics.bump(c, "compare_pair", f"{first['id']}-vs-{second['id']}")
        except Exception:
            pass
    title = compare.tr(language, "h1", a=a["name"], b=b["name"])
    return analysis_release.page(language, title, canonical, compare.comparison(language, a, b, pop), alts, active="home",
                                 show_title=False, description=compare.tr(language, "desc", a=a["name"], b=b["name"]),
                                 head=head, image=a.get("photo") or "")


@app.get("/api/compare/search")
def compare_search(q: str = ""):
    import compare
    return JSONResponse(compare.search(q[:60]), headers={"Cache-Control": "public, max-age=600"})


@app.get("/stats")
@app.get("/lang/{language}/stats")
@app.get("/stats/{lid}")
@app.get("/lang/{language}/stats/{lid}")
def stats_page(request: Request, language: str = "en", lid: int | None = None):
    import stats_centre
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    data, _ = public_snapshot()
    site = data or {}
    meta = stats_centre.leagues(site).get(str(lid)) if lid else None
    if lid and not meta:
        raise HTTPException(404)
    canonical = PUBLIC_URL + stats_centre.path(language, lid)
    alts = [(l, PUBLIC_URL + stats_centre.path(l, lid)) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + stats_centre.path("en", lid))]
    ua = request.headers.get("user-agent", "")
    if not is_bot(ua) and not limited("stv:" + client_ip(request) + str(lid), 3, 3600):
        try:
            import metrics
            with closing(db()) as c, c:
                metrics.bump(c, "stats_view", str(lid or "all"))
        except Exception:
            pass
    title = stats_centre.tr(language, "title") + (f" · {meta['name']}" if meta else "")
    desc = stats_centre.tr(language, "desc", league=meta["name"]) if meta else stats_centre.tr(language, "card_sub")
    return analysis_release.page(language, title, canonical, stats_centre.page(language, site, lid), alts, active="home",
                                 show_title=False, description=desc)


@app.get("/history")
@app.get("/lang/{language}/history")
@app.get("/history/{slug}")
@app.get("/lang/{language}/history/{slug}")
def history_page(request: Request, language: str = "en", slug: str = ""):
    import history
    if language not in seo.LANGUAGES or (slug and slug not in history.SLUGS):
        raise HTTPException(404)
    canonical = PUBLIC_URL + history.path(language, slug or None)
    alts = [(l, PUBLIC_URL + history.path(l, slug or None)) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + history.path("en", slug or None))]
    ua = request.headers.get("user-agent", "")
    if not is_bot(ua) and not limited("hst:" + client_ip(request) + slug, 3, 3600):
        try:
            import metrics
            with closing(db()) as c, c:
                metrics.bump(c, "history_view", slug or "hub")
        except Exception:
            pass
    if slug:
        title = history.NAMES[slug] + " · " + history.tr(language, "title")
        content = history.competition(language, slug, history.link_map(public_snapshot()[0] or {}))
    else:
        title, content = history.tr(language, "title"), history.hub(language)
    return analysis_release.page(language, title, canonical, content, alts, active="home", show_title=False,
                                 description=history.tr(language, "card_sub"))


@app.get("/quiz")
@app.get("/lang/{language}/quiz")
def quiz_page(request: Request, language: str = "en"):
    import quiz
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    with closing(db()) as c, c:
        board = quiz.leaderboard(c, "week", now_utc(), 10)
    ua = request.headers.get("user-agent", "")
    if not is_bot(ua) and not limited("qzv:" + client_ip(request), 3, 3600):
        try:
            import metrics
            with closing(db()) as c, c:
                metrics.bump(c, "quiz_view", "page")
        except Exception:
            pass
    canonical = PUBLIC_URL + quiz.prefix(language) + "/quiz"
    alts = [(l, PUBLIC_URL + quiz.prefix(l) + "/quiz") for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + "/quiz")]
    return analysis_release.page(language, quiz.tr(language, "title"), canonical, quiz.page(language, board), alts, active="home",
                                 show_title=False, description=quiz.tr(language, "card_sub"))


def _quiz_call(fn):
    import quiz
    try:
        return fn()
    except quiz.QuizError as e:
        raise HTTPException(e.status, e.detail)


@app.post("/api/quiz/start")
async def quiz_start(request: Request, authorization: str = Header(None)):
    import quiz
    u = user_from(authorization)
    b = await request.json()
    lang = b.get("lang") if b.get("lang") in seo.LANGUAGES else "en"
    if limited("qzs:" + str(u["id"]), 20, 3600):
        raise HTTPException(429, "too many quizzes")
    def run():
        with closing(db()) as c, c:
            sid = quiz.start(c, u, str(b.get("mode") or ""), now_utc(), (str(b.get("ref") or "")[:40] or None))
            return quiz.serve(c, u, sid, lang, now_utc())
    out = _quiz_call(run)
    try:
        import metrics
        with closing(db()) as c, c:
            metrics.bump(c, "quiz_start", str(b.get("mode") or ""))
    except Exception:
        pass
    return JSONResponse(out, headers={"Cache-Control": "private, no-store"})


@app.post("/api/quiz/question")
async def quiz_question(request: Request, authorization: str = Header(None)):
    import quiz
    u = user_from(authorization)
    b = await request.json()
    lang = b.get("lang") if b.get("lang") in seo.LANGUAGES else "en"
    def run():
        with closing(db()) as c, c:
            return quiz.serve(c, u, str(b.get("sid") or ""), lang, now_utc())
    return JSONResponse(_quiz_call(run), headers={"Cache-Control": "private, no-store"})


@app.post("/api/quiz/answer")
async def quiz_answer(request: Request, authorization: str = Header(None)):
    import quiz
    u = user_from(authorization)
    b = await request.json()
    lang = b.get("lang") if b.get("lang") in seo.LANGUAGES else "en"
    if limited("qza:" + str(u["id"]), 120, 600):
        raise HTTPException(429, "too many answers")
    try:
        i, choice = int(b.get("i")), int(b.get("choice"))
    except (TypeError, ValueError):
        raise HTTPException(400, "invalid answer")
    def run():
        with closing(db()) as c, c:
            return quiz.answer(c, u, str(b.get("sid") or ""), i, choice, lang, now_utc())
    return JSONResponse(_quiz_call(run), headers={"Cache-Control": "private, no-store"})


@app.get("/api/quiz/me")
def quiz_me(authorization: str = Header(None), lang: str = "en"):
    import quiz
    u = user_from(authorization)
    lang = lang if lang in seo.LANGUAGES else "en"
    with closing(db()) as c, c:
        out = quiz.stats(c, u, now_utc(), lang)
    out["labels"] = {k: quiz.tr(lang, k) for k in ("title", "level", "streak", "rank", "play")}
    return JSONResponse(out, headers={"Cache-Control": "private, no-store"})


@app.get("/api/quiz/leaderboard")
def quiz_leaderboard(p: str = "week"):
    import quiz
    if p not in ("week", "month", "all"):
        raise HTTPException(400, "invalid period")
    with closing(db()) as c, c:
        return JSONResponse(quiz.leaderboard(c, p, now_utc()), headers={"Cache-Control": "public, max-age=60"})


def _ac_bump(request, kind):
    ua = request.headers.get("user-agent", "")
    if not is_bot(ua) and not limited("acv:" + client_ip(request) + kind, 6, 3600):
        try:
            import metrics
            with closing(db()) as c, c:
                metrics.bump(c, "analysis_center", kind)
        except Exception:
            pass


@app.get("/analysis/center")
@app.get("/lang/{language}/analysis/center")
def analysis_center_hub(request: Request, language: str = "en"):
    import analysis_center, analysis_engine
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    data, _ = public_snapshot()
    try:
        topics = analysis_engine.topics(data or {})
    except Exception:
        topics = []
    _ac_bump(request, "center")
    canonical = PUBLIC_URL + analysis_center.path(language)
    alts = [(l, PUBLIC_URL + analysis_center.path(l)) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + analysis_center.path("en"))]
    return analysis_release.page(language, analysis_center.tr(language, "hub_title"), canonical,
                                 analysis_center.hub(language, data or {}, topics), alts, active="home", show_title=False,
                                 description=analysis_center.tr(language, "hub_sub"))


def _ac_sitemap():
    """Analysis-centre URLs for the sitemap: a league's transfers page only when it has moves (no redirects listed)."""
    import analysis_center
    site = public_snapshot()[0] or {}
    try:
        with closing(db()) as c:
            has = lambda lid: bool(analysis_center.build("transfers", "en", site, lid, c, now_utc()))
            return analysis_center.sitemap_urls(PUBLIC_URL, list(seo.LANGUAGES), site, has_transfers=has)
    except Exception:
        return analysis_center.sitemap_urls(PUBLIC_URL, list(seo.LANGUAGES), site)


def _ac_article(kind, ident, language):
    import analysis_center
    if language not in seo.LANGUAGES or kind not in analysis_center.KINDS or not re.fullmatch(r"[\w-]{1,40}", ident or ""):
        raise HTTPException(404)
    data, _ = public_snapshot()
    if kind == "transfers":
        with closing(db()) as c, c:
            art = analysis_center.build(kind, language, data or {}, ident, c, now_utc())
    else:
        art = analysis_center.build(kind, language, data or {}, ident)
    if not art:
        if kind == "tactics":                  # no provider statistics for this team (yet): the team analysis or the club page
            if analysis_center.build("team", language, data or {}, ident):
                raise _Moved(analysis_center.path(language, "team", ident))
        if kind in ("team", "tactics") and ident.isdecimal():
            import club_pages
            row = ((data or {}).get("teams") or {}).get(ident) or (_registered_team(ident) or [None])[0]
            if row:
                raise _Moved(club_pages.team_path(language, ident, row[0]))
        # A league with no transfer moves in the current window, or one no longer in the data: send readers (and the
        # managers' link check) to the nearest real page instead of a dead link.
        if kind in ("transfers", "stats") and analysis_center.build("competition", language, data or {}, ident):
            raise _Moved(analysis_center.path(language, "competition", ident))
        raise HTTPException(404)
    return art


class _Moved(Exception):
    def __init__(self, path):
        self.path = path


@app.exception_handler(_Moved)
async def _moved(request: Request, exc: _Moved):
    return RedirectResponse(exc.path, status_code=301)


def _ac_route(kind):
    def view(request: Request, ident: str, language: str = "en"):
        import analysis_center
        art = _ac_article(kind, ident, language)
        _ac_bump(request, kind)
        canonical = PUBLIC_URL + analysis_center.path(language, kind, ident)
        alts = [(l, PUBLIC_URL + analysis_center.path(l, kind, ident)) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + analysis_center.path("en", kind, ident))]
        return analysis_release.page(language, art["title"], canonical, analysis_center.page(language, kind, ident, art, public_snapshot()[0] or {}), alts,
                                     active="home", show_title=False, description=art["desc"][:300])
    app.get(f"/analysis/{kind}/{{ident}}")(view)
    app.get(f"/lang/{{language}}/analysis/{kind}/{{ident}}")(view)


for _k in ("competition", "team", "tactics", "player", "transfers", "stats"):
    _ac_route(_k)


@app.get("/api/analysis-center/full")
def analysis_center_full(k: str = "", i: str = "", lang: str = "en", authorization: str = Header(None)):
    """The full analysis needs an account (site rule for Explore sections)."""
    user_from(authorization)
    art = _ac_article(k, i, lang)
    import ads
    html, ad = art["full"], ads.unit("analysis_center", lang)
    if ad:
        cut = [m.end() for m in re.finditer(r"</section>", html)]
        if len(cut) >= 3:
            html = html[:cut[1]] + ad + html[cut[1]:] + ads.assets()
    return JSONResponse({"html": html}, headers={"Cache-Control": "private, no-store"})


def _power_data():
    import power
    with closing(db()) as c, c:
        return power.load(c)


def _power_card(lang, tid):
    import power
    d = _power_data()
    r = power.by_team(d, tid)
    if not r:
        return ""
    with closing(db()) as c, c:
        return power.club_card(lang, r, power.history(c, tid))


def _power_compare(lang, a, b):
    import power
    d = _power_data()
    return power.compare_card(lang, power.by_team(d, a), power.by_team(d, b))


__import__("club_pages").POWER_CARD = _power_card
__import__("team_compare").POWER_COMPARE = _power_compare


def _power_tick():
    """Power Rankings: recompute from the cached results (no API calls) and keep this week's snapshot."""
    import power
    data, _ = public_snapshot()
    with closing(db()) as c, c:
        power.refresh(c, data or {}, now_utc())


@app.get("/power-rankings")
@app.get("/lang/{language}/power-rankings")
@app.get("/power-rankings/{key}")
@app.get("/lang/{language}/power-rankings/{key}")
def power_page(request: Request, language: str = "en", key: str = ""):
    import power
    if language not in seo.LANGUAGES or (key and key not in power.LISTS):
        raise HTTPException(404)
    d = _power_data()
    if d is None:
        threading.Thread(target=_power_tick, daemon=True).start()
    if key:
        title = power.list_title(language, key, d)
        if not title:
            raise HTTPException(404)
        content = power.list_page(language, d, key, title)
    else:
        title = power.tr(language, "title")
        content = power.hub(language, d)
    ua = request.headers.get("user-agent", "")
    if not is_bot(ua) and not limited("pwv:" + client_ip(request), 3, 3600):
        try:
            import metrics
            with closing(db()) as c, c:
                metrics.bump(c, "power_view", key or "hub")
        except Exception:
            pass
    canonical = PUBLIC_URL + power.path(language, key or None)
    alts = [(l, PUBLIC_URL + power.path(l, key or None)) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + power.path("en", key or None))]
    return analysis_release.page(language, "YALLA90 " + title, canonical, content, alts, active="home", show_title=False,
                                 description=power.tr(language, "card_sub"))


@app.get("/api/power/full")
def power_full(l: str = "hub", lang: str = "en", authorization: str = Header(None)):
    """Top 100, league rankings, risers/fallers and full lists: free, but needs an account."""
    import power
    user_from(authorization)
    if lang not in seo.LANGUAGES or (l != "hub" and l not in power.LISTS):
        raise HTTPException(400, "invalid request")
    d = _power_data()
    if not d:
        raise HTTPException(404)
    hist = None
    if l == "history":
        with closing(db()) as c, c:
            hist = power.history(c)
    return JSONResponse({"html": power.full(lang, d, l, hist)}, headers={"Cache-Control": "private, no-store"})


def _talent_card(lang, pid):
    import wonderkids
    with closing(db()) as c, c:
        rows = wonderkids.data(c)
        r = wonderkids.by_id(rows, pid)
        return wonderkids.profile_card(lang, r, wonderkids.history(c, pid)) if r else ""


__import__("club_pages").TALENT_CARD = _talent_card


def _wonderkids_tick():
    """Daily refresh of the Talent Index and this week's development snapshot (frozen when the week ends);
    fans following a player who rose get a notification."""
    import wonderkids, wk_follow
    with closing(db()) as c, c:
        rows = wonderkids.data(c, force=True)
        if rows:
            wonderkids.snapshot(c, rows, now_utc())
            try:
                wk_follow.notify(c, rows, PUBLIC_URL, PUBLIC_URL)
            except Exception as e:
                print(f"wonderkids follow notify failed: {e}", flush=True)


@app.get("/api/wonderkids/follows")
def wonderkids_follows(lang: str = "en", authorization: str = Header(None)):
    """The signed-in fan's followed young players (ids + "My followed talents")."""
    import wonderkids, wk_follow
    u = user_from(authorization)
    if lang not in seo.LANGUAGES:
        lang = "en"
    with closing(db()) as c, c:
        ids = wk_follow.ids(c, u["id"])
        html = wk_follow.mine_html(lang, c, u["id"], wonderkids.data(c)) if ids else ""
    return JSONResponse({"ids": ids, "html": html}, headers={"Cache-Control": "private, no-store"})


@app.post("/api/wonderkids/follow")
async def wonderkids_follow(request: Request, authorization: str = Header(None)):
    """Follow / unfollow a young player; optionally remember the browser's push subscription for rise alerts."""
    import wonderkids, wk_follow
    u = user_from(authorization)
    raw = await request.body()
    if len(raw) > 4096:
        raise HTTPException(413)
    if limited("wkf:" + str(u["id"]), 60, 3600):
        raise HTTPException(429, "too many requests")
    try:
        body = json.loads(raw)
        pid = int(body.get("player"))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(400, "invalid request")
    lang = body.get("lang") if body.get("lang") in seo.LANGUAGES else "en"
    with closing(db()) as c, c:
        r = wonderkids.by_id(wonderkids.data(c), pid)
        if body.get("on") and not r:
            raise HTTPException(404)
        try:
            ids = wk_follow.set_follow(c, u["id"], pid, bool(body.get("on")), r["idx"] if r else None, iso(now_utc()))
        except ValueError:
            raise HTTPException(400, "follow limit reached")
        if body.get("sub"):
            wk_follow.set_push(c, u["id"], body["sub"], lang)
    return JSONResponse({"ok": True, "ids": ids}, headers={"Cache-Control": "private, no-store"})


@app.get("/wonderkids")
@app.get("/lang/{language}/wonderkids")
@app.get("/wonderkids/{key}")
@app.get("/lang/{language}/wonderkids/{key}")
def wonderkids_page(request: Request, language: str = "en", key: str = ""):
    import awards, wonderkids
    if language not in seo.LANGUAGES or (key and not re.fullmatch(r"[a-z0-9-]{2,60}", key)):
        raise HTTPException(404)
    with closing(db()) as c, c:
        rows = wonderkids.data(c)
        week = awards.load(c)
    if key:
        title = wonderkids.list_title(language, key, rows)
        if not title or (key == "rising" and not any(r["delta"] for r in rows)):
            raise HTTPException(404)
        content = wonderkids.list_page(language, rows, key, title)
    else:
        title = wonderkids.tr(language, "title")
        young = ((week or {}).get("scopes") or {}).get("global", {}).get("young")
        content = wonderkids.hub(language, rows, wonderkids.by_id(rows, young["id"]) if young else None)
    ua = request.headers.get("user-agent", "")
    if not is_bot(ua) and not limited("wkv:" + client_ip(request), 3, 3600):
        try:
            import metrics
            with closing(db()) as c, c:
                metrics.bump(c, "wonderkids_view", key or "hub")
        except Exception:
            pass
    canonical = PUBLIC_URL + wonderkids.path(language, key or None)
    alts = [(l, PUBLIC_URL + wonderkids.path(l, key or None)) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + wonderkids.path("en", key or None))]
    return analysis_release.page(language, "YALLA90 Wonderkids · " + title, canonical, content, alts, active="home",
                                 show_title=False, description=wonderkids.tr(language, "sub"))


@app.get("/api/wonderkids/full")
def wonderkids_full(l: str = "hub", lang: str = "en", authorization: str = Header(None)):
    """Full rankings, hidden gems, watchlist and league/country lists: free, but needs an account."""
    import wonderkids
    user_from(authorization)
    if lang not in seo.LANGUAGES or not re.fullmatch(r"[a-z0-9-]{2,60}", l or ""):
        raise HTTPException(400, "invalid request")
    with closing(db()) as c, c:
        rows = wonderkids.data(c)
    if l != "hub" and not wonderkids.list_title(lang, l, rows):
        raise HTTPException(404)
    return JSONResponse({"html": wonderkids.full(lang, rows, l)}, headers={"Cache-Control": "private, no-store"})


@app.get("/awards")
@app.get("/lang/{language}/awards")
@app.get("/awards/{week}")
@app.get("/lang/{language}/awards/{week}")
def awards_page(request: Request, language: str = "en", week: str = ""):
    import awards
    if language not in seo.LANGUAGES or (week and not re.fullmatch(r"\d{4}-W\d{2}", week)):
        raise HTTPException(404)
    with closing(db()) as c, c:
        data = awards.load(c, week or None)
        progress = awards.current(c, now_utc())
    if week and not data:
        raise HTTPException(404)
    ua = request.headers.get("user-agent", "")
    if not is_bot(ua) and not limited("awv:" + client_ip(request), 3, 3600):
        try:
            import metrics
            with closing(db()) as c, c:
                metrics.bump(c, "awards_view", "page")
        except Exception:
            pass
    canonical = PUBLIC_URL + awards.path(language, week or None)
    alts = [(l, PUBLIC_URL + awards.path(l, week or None)) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + awards.path("en", week or None))]
    title = awards.tr(language, "title") + (f" · {awards.tr(language, 'week', n=int(week[-2:]))} {week[:4]}" if week else "")
    return analysis_release.page(language, title, canonical, (_potw_card(language) if not week else "") + awards.page(language, data, progress),
                                 alts, active="home", show_title=False, description=awards.tr(language, "sub"))


def _potw_card(language):
    """The fans' vote on the Awards page (the candidates are this page's own top 5)."""
    import potw, site_nav
    lang = "ku" if language == "ckb" else language
    g = potw.strings(lang)
    boot = ("(()=>{const G=" + json.dumps(g, ensure_ascii=False).replace("<", "\\u003c") + ",P=" + json.dumps(site_nav.prefix(lang)) + ";"
            "const tok=()=>{try{return localStorage.getItem('kp_tok')}catch(e){return null}};"
            "const api=(u,b)=>fetch(u,{method:b?'POST':'GET',headers:Object.assign({'Content-Type':'application/json'},tok()?{Authorization:'Bearer '+tok()}:{}),body:b?JSON.stringify(b):undefined})"
            ".then(async r=>{const j=await r.json().catch(()=>({}));if(!r.ok)throw Object.assign(new Error(j.detail||r.status),{status:r.status});return j});"
            "Y90POTW(document.getElementById('potw'),G,{api,signedIn:()=>!!tok(),login:()=>{try{localStorage.setItem('y90_return',location.pathname)}catch(e){}location.href=P+'/#login'}})})();")
    return ('<style>' + potw.CSS + '</style><section class="aw-card" id="potw" hidden style="margin-bottom:16px"></section>'
            '<script>' + potw.JS + boot + '</script>')


@app.get("/api/home/showcase")
def home_showcase(lang: str = "en"):
    """The home "Discover YALLA90" slider: one real example from each Explore section (cached 10 minutes per language)."""
    import showcase
    if lang not in seo.LANGUAGES:
        raise HTTPException(400, "invalid language")
    data, _ = public_snapshot()
    with closing(db()) as c, c:
        html = showcase.cached(lang, c, data or {}, now_utc(), _compare_views(), _team_views())
    return JSONResponse({"html": html}, headers={"Cache-Control": "public, max-age=300"})


@app.get("/api/awards/full")
def awards_full(w: str = "", lang: str = "en", authorization: str = Header(None)):
    """Every award, the league teams, the top 10 and the archive: free, but needs an account."""
    import awards
    user_from(authorization)
    if lang not in seo.LANGUAGES or not re.fullmatch(r"\d{4}-W\d{2}", w or ""):
        raise HTTPException(400, "invalid request")
    with closing(db()) as c, c:
        data = awards.load(c, w)
        archive = awards.weeks(c)
    if not data:
        raise HTTPException(404)
    return JSONResponse({"html": awards.full(lang, data, archive)}, headers={"Cache-Control": "private, no-store"})


@app.get("/market")
@app.get("/lang/{language}/market")
def market_page(request: Request, language: str = "en"):
    import market
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    data, _ = public_snapshot()
    with closing(db()) as c, c:
        content = market.page(language, c, data or {}, now_utc())
    ua = request.headers.get("user-agent", "")
    if not is_bot(ua) and not limited("mkv:" + client_ip(request), 3, 3600):
        try:
            import metrics
            with closing(db()) as c, c:
                metrics.bump(c, "market_view", "page")
        except Exception:
            pass
    canonical = PUBLIC_URL + market.path(language)
    alts = [(l, PUBLIC_URL + market.path(l)) for l in seo.LANGUAGES] + [("x-default", PUBLIC_URL + "/market")]
    return analysis_release.page(language, market.tr(language, "title"), canonical, content, alts, active="home",
                                 show_title=False, description=market.tr(language, "card_sub"))


@app.get("/api/market/full")
def market_full(lang: str = "en", authorization: str = Header(None)):
    """Every transfer, club spending and the Value Index: free, but needs an account."""
    import market
    premium = _premium_user(user_from(authorization))
    if lang not in seo.LANGUAGES:
        raise HTTPException(400, "invalid language")
    data, _ = public_snapshot()
    with closing(db()) as c, c:
        html = market.body(lang, c, data or {}, now_utc(), premium)
    return JSONResponse({"html": html}, headers={"Cache-Control": "private, no-store"})


@app.get("/api/history/full")
def history_full(c: str = "", lang: str = "en", authorization: str = Header(None)):
    """The full history is free but needs an account (login required)."""
    import history
    user_from(authorization)
    if lang not in seo.LANGUAGES or c not in history.SLUGS:
        raise HTTPException(400, "invalid request")
    return JSONResponse({"html": history.body(lang, c, history.link_map(public_snapshot()[0] or {}))}, headers={"Cache-Control": "private, no-store"})


@app.get("/api/stats/full")
def stats_full(league: str = "", lang: str = "en", authorization: str = Header(None)):
    """Advanced statistics are free but need an account (login required)."""
    import stats_centre
    premium = _premium_user(user_from(authorization))
    if lang not in seo.LANGUAGES or (league and not league.isdecimal()):
        raise HTTPException(400, "invalid request")
    data, _ = public_snapshot()
    return JSONResponse({"html": stats_centre.body(lang, data or {}, league or None, premium)}, headers={"Cache-Control": "private, no-store"})


def _power_sitemap():
    import power
    try:
        return power.sitemap_urls(PUBLIC_URL, list(seo.LANGUAGES), _power_data())
    except Exception:
        return []


def _wonderkids_sitemap():
    import wonderkids
    try:
        with closing(db()) as c, c:
            return wonderkids.sitemap_urls(PUBLIC_URL, list(seo.LANGUAGES), wonderkids.data(c))
    except Exception:
        return []


def _awards_sitemap():
    import awards
    try:
        with closing(db()) as c, c:
            return awards.sitemap_urls(PUBLIC_URL, list(seo.LANGUAGES), awards.weeks(c))
    except Exception:
        return []


SITEMAP_PAIRS = 40   # player comparisons that are indexed (sitemap and page must agree, or Google reports noindex-in-sitemap)


@app.get("/sitemap-compare.xml", include_in_schema=False)
def compare_sitemap():
    import compare
    import team_compare
    xml = compare.sitemap(PUBLIC_URL, list(seo.LANGUAGES), compare.popular(_compare_views(), limit=SITEMAP_PAIRS))
    import stats_centre
    xml = xml.replace("</urlset>", team_compare.sitemap_urls(PUBLIC_URL, list(seo.LANGUAGES), public_snapshot()[0] or {}, _team_views())
                      + "".join(stats_centre.sitemap_urls(PUBLIC_URL, list(seo.LANGUAGES), public_snapshot()[0] or {}))
                      + "".join(__import__("history").sitemap_urls(PUBLIC_URL, list(seo.LANGUAGES)))
                      + "".join(__import__("quiz").sitemap_urls(PUBLIC_URL, list(seo.LANGUAGES)))
                      + "".join(__import__("market").sitemap_urls(PUBLIC_URL, list(seo.LANGUAGES)))
                      + "".join(_awards_sitemap())
                      + "".join(_wonderkids_sitemap())
                      + "".join(_power_sitemap())
                      + "".join(_ac_sitemap()) + "</urlset>")
    return Response(xml,
                    media_type="application/xml", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/sitemap-teams.xml", include_in_schema=False)
@app.get("/sitemap-players.xml", include_in_schema=False)
def club_sitemaps(request: Request):
    import club_pages
    kind = "teams" if "teams" in request.url.path else "players"
    return Response(club_pages.sitemap(PUBLIC_URL, public_snapshot()[0] or {}, kind), media_type="application/xml",
                    headers={"Cache-Control": "public, max-age=3600"})


def _follow_button(language, tid):
    return f'<button type="button" class="y9-follow cp-follow" data-follow="{tid}">🔕 <span></span></button>'


PWA_EVENTS = ("installed", "launch", "prompt", "accepted", "dismissed")


@app.post("/api/pwa/event", include_in_schema=False)
async def pwa_event(request: Request):
    """Home-screen app counters. No id, no cookie: each device reports its first launch once and at most one launch a day."""
    ua = request.headers.get("user-agent", "")
    if is_bot(ua) or limited("pwa:" + client_ip(request), 20, 3600):
        return Response(status_code=204)
    try:
        b = await request.json()
    except Exception:
        return Response(status_code=204)
    e, p = (b or {}).get("e"), (b or {}).get("p")
    if e not in PWA_EVENTS or p not in ("ios", "android", "desktop"):
        return Response(status_code=204)
    import metrics
    with closing(db()) as c, c:
        metrics.bump(c, "pwa", f"{e}:{p}")
        if e == "launch" and b.get("first") is True:
            metrics.bump(c, "pwa", f"new:{p}")
    return Response(status_code=204)


@app.get("/api/admin/pwa")
def admin_pwa(authorization: str = Header(None)):
    """Devices that added YALLA90 to the home screen (counted from their first launch from the icon)."""
    admin_from(authorization)
    today = now_utc().strftime("%Y-%m-%d")
    d7 = (now_utc() - dt.timedelta(days=6)).strftime("%Y-%m-%d")
    d30 = (now_utc() - dt.timedelta(days=29)).strftime("%Y-%m-%d")

    def sums(since=None, day=None):
        q, a = "SELECT key, SUM(n) FROM metric_counts WHERE kind='pwa'", []
        if day:
            q += " AND day=?"; a.append(day)
        elif since:
            q += " AND day>=?"; a.append(since)
        try:
            with closing(db()) as c:
                return dict(c.execute(q + " GROUP BY key", a).fetchall())
        except sqlite3.Error:
            return {}
    allt, m30, m7, t = sums(), sums(d30), sums(d7), sums(day=today)
    plat = ("ios", "android", "desktop")
    g = lambda d, e: {p: d.get(f"{e}:{p}", 0) for p in plat}
    with closing(db()) as c:
        try:
            first = c.execute("SELECT MIN(day) FROM metric_counts WHERE kind='pwa'").fetchone()[0]
            series = dict(c.execute("SELECT day, SUM(n) FROM metric_counts WHERE kind='pwa' AND key LIKE 'new:%' AND day>=? GROUP BY day", (d30,)).fetchall())
        except sqlite3.Error:
            first, series = None, {}
    return JSONResponse({"since": first, "devices": g(allt, "new"), "new_7": sum(g(m7, "new").values()), "new_30": sum(g(m30, "new").values()),
                         "active_today": sum(g(t, "launch").values()), "active_7": sum(g(m7, "launch").values()),
                         "installs": g(allt, "installed"),
                         "prompt": {k: sum(g(allt, k).values()) for k in ("prompt", "accepted", "dismissed")},
                         "series": series}, headers={"Cache-Control": "no-store"})


@app.get("/assets/search.js", include_in_schema=False)
def search_asset():
    import site_search
    js = (Path(HERE) / "search.js").read_text(encoding="utf-8").replace("__L__", json.dumps(site_search.L, ensure_ascii=False))
    return Response(js, media_type="text/javascript", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/api/search")
def site_search_api(request: Request, q: str = "", lang: str = "en"):
    """Players, clubs and leagues with a YALLA90 page (public, cached index in memory)."""
    import site_search
    if lang not in seo.LANGUAGES:
        lang = "en"
    if limited("srch:" + client_ip(request), 240, 3600):
        raise HTTPException(429, "too many searches")
    data, _ = public_snapshot()
    return JSONResponse(site_search.search(data or {}, q[:60], lang), headers={"Cache-Control": "public, max-age=60"})


@app.post("/api/search/log", include_in_schema=False)
async def site_search_log(request: Request):
    """What people searched for (normalised text only) — demand and content gaps for the managers."""
    import site_search
    ua = request.headers.get("user-agent", "")
    if is_bot(ua) or limited("srchl:" + client_ip(request), 60, 3600):
        return Response(status_code=204)
    try:
        b = await request.json()
        with closing(db()) as c, c:
            site_search.log(c, str(b.get("q") or "")[:60], int(b.get("n") or 0), b.get("pick"))
    except Exception:
        pass
    return Response(status_code=204)


@app.post("/api/v/seen", include_in_schema=False)
def visit_seen(request: Request):
    """A real browser showed the page for a few seconds (sent by pwa.js). Scripts and most bots never send this,
    so 'real visitors' = visitors confirmed by this signal. No cookie, no data stored beyond the daily hash."""
    ua = request.headers.get("user-agent", "")
    if is_bot(ua):
        return Response(status_code=204)
    day = now_utc().strftime("%Y-%m-%d")
    h = visitor_hash(request, day)
    try:
        with closing(db()) as c, c:
            c.execute("UPDATE visit_quality SET js=1 WHERE day=? AND h=?", (day, h))
    except sqlite3.Error:
        pass
    return Response(status_code=204)


@app.get("/api/legal/policies", include_in_schema=False)
def legal_policies(lang: str = "en"):
    """Current terms version, consent text and links (used by the fan pages to renew consent in place)."""
    import legal
    lang = "ku" if lang == "ckb" else lang
    if lang not in seo.LANGUAGES:
        lang = "en"
    with closing(db()) as c:
        published = legal.publication(c)
    copy = (published["copy"] if published else legal.COPY)[lang]
    return JSONResponse(seo.policy_client(lang, published, copy), headers={"Cache-Control": "no-store"})


@app.get("/api/home/slides", include_in_schema=False)
def home_slides_api(request: Request, lang: str = "en"):
    import home_slides
    lang = "ku" if lang == "ckb" else lang
    if lang not in seo.LANGUAGES:
        lang = "en"
    html = home_slides.slides(lang, public_snapshot()[0] or {}, client_country(request) or "")
    return JSONResponse({"html": html, "labels": home_slides.labels(lang)[:3]}, headers={"Cache-Control": "private, max-age=300"})


@app.get("/news-sitemap.xml", include_in_schema=False)
def google_news_sitemap():
    import gnews
    with closing(db()) as c, c:
        body = gnews.sitemap(PUBLIC_URL, c)
    return Response(body, media_type="application/xml", headers={"Cache-Control": "public, max-age=600"})


@app.get("/about")
@app.get("/editorial-policy")
def editorial_page():
    import gnews
    body = gnews.EDITORIAL.replace("{contact}", legal.url("en", "contact"))
    org = {"@context": "https://schema.org", "@type": "NewsMediaOrganization", "name": "YALLA90", "url": PUBLIC_URL + "/",
           "logo": PUBLIC_URL + "/pwa/icon-512.png", "publishingPrinciples": PUBLIC_URL + "/about",
           "correctionsPolicy": PUBLIC_URL + "/about", "ethicsPolicy": PUBLIC_URL + "/about"}
    return analysis_release.page("en", "About YALLA90 & editorial standards", PUBLIC_URL + "/about", body, [], active="home",
                                 show_title=False, description="Who writes YALLA90, how we check match data and transfer news, and how corrections work.",
                                 head=f'<script type="application/ld+json">{seo.script_json(org)}</script>')


@app.get("/sitemap-transfers.xml", include_in_schema=False)
def transfers_sitemap():
    import transfers
    with closing(db()) as c, c:
        groups = transfers.sitemap_groups(c)
    return Response(seo.urlset(PUBLIC_URL, groups), media_type="application/xml", headers={"Cache-Control": "no-cache"})


@app.get("/sitemap-news.xml", include_in_schema=False)
def news_sitemap():
    import news
    with closing(db()) as c, c:
        groups = news.sitemap_groups(c) + _round_groups(c)
    return Response(seo.urlset(PUBLIC_URL, groups), media_type="application/xml", headers={"Cache-Control": "no-cache"})


def _round_groups(c):
    import round_reports
    return [[(l, round_reports.path(l, r)) for l in seo.LANGUAGES] + [("x-default", round_reports.path("en", r))]
            for r in round_reports.recent(c, 300)]


# ------------------------------------------------------------------ articles (blog)
def _blog_nav():
    """Show «Articles» in the menu of each language that has a published article."""
    import blog
    try:
        with closing(db()) as c, c:
            _site_nav_mod.BLOG_LANGS = {p["lang"] for p in blog.listing(c, None, True, 1000)}
    except Exception:
        pass


import site_nav as _site_nav_mod


def _blog_author():
    return setting("blog_author") or "YALLA90", setting("blog_author_bio")


@app.get("/blog")
@app.get("/lang/{language}/blog")
def blog_index(language: str = "en"):
    import blog
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    with closing(db()) as c, c:
        posts = blog.listing(c, language)
    author, bio = _blog_author()
    canonical = PUBLIC_URL + blog.path(language)
    page = analysis_release.page(language, blog.t(language, 0) + " · YALLA90", canonical, blog.index_page(language, posts, author, bio),
                                 [(language, canonical)], active="home", show_title=False, description=blog.t(language, 1),
                                 head="" if posts else '<meta name="robots" content="noindex,follow">')
    return page


@app.get("/blog/{slug}")
@app.get("/lang/{language}/blog/{slug}")
def blog_article(slug: str, language: str = "en"):
    import ads, blog
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    with closing(db()) as c, c:
        p = blog.get(c, slug)
        more = blog.listing(c, p["lang"], True, 7) if p else []
    if not p:
        raise HTTPException(404)
    if p["lang"] != language:
        return RedirectResponse(blog.path(p["lang"], slug), status_code=301)
    author, bio = _blog_author()
    canonical = PUBLIC_URL + blog.path(language, slug)
    head = f'<script type="application/ld+json">{seo.script_json(blog.schema(p, PUBLIC_URL, bio))}</script>'
    return analysis_release.page(language, p["title"], canonical, blog.article_page(language, p, bio, more, ads.unit("news_article", language)),
                                 [(language, canonical)], active="home", show_title=False, description=p["summary"] or p["title"],
                                 head=head)


@app.get("/sitemap-blog.xml", include_in_schema=False)
def blog_sitemap():
    import blog
    with closing(db()) as c, c:
        urls = blog.sitemap_urls(c, PUBLIC_URL)
    return Response('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                    + "".join(urls) + "</urlset>", media_type="application/xml", headers={"Cache-Control": "no-cache"})


@app.get("/api/admin/blog")
def admin_blog_list(authorization: str = Header(None)):
    import blog
    admin_from(authorization)
    with closing(db()) as c, c:
        posts = blog.listing(c, None, False, 200)
    author, bio = _blog_author()
    return {"posts": posts, "author": setting("blog_author"), "bio": bio, "langs": blog.LANG_NAMES}


@app.post("/api/admin/blog")
async def admin_blog_save(request: Request, authorization: str = Header(None)):
    import blog
    admin_from(authorization)
    b = await request.json()
    author, _ = _blog_author()
    try:
        with closing(db()) as c, c:
            p = blog.save(c, b, iso(now_utc()), author)
        _blog_nav()
    except ValueError as e:
        raise HTTPException(400, str(e))
    except LookupError:
        raise HTTPException(404)
    return {"post": p, "url": PUBLIC_URL + blog.path(p["lang"], p["slug"])}


@app.delete("/api/admin/blog/{ident}")
def admin_blog_delete(ident: int, authorization: str = Header(None)):
    import blog
    admin_from(authorization)
    with closing(db()) as c, c:
        blog.ensure(c)
        c.execute("DELETE FROM blog_posts WHERE id=?", (ident,))
    _blog_nav()
    return {"ok": True}


def _blog_facts():
    """Real upcoming matches with the site's own probabilities, for the writing assistant (no personal data)."""
    data, _ = public_snapshot()
    d = data or {}
    teams, out = d.get("teams") or {}, []
    leagues = d.get("leagues") or {}
    for m in (d.get("matches") or [])[:400]:
        lid = str(m.get("league") or "")
        if lid not in ("39", "140", "135", "78", "61", "2", "3"):
            continue
        name = lambda k: (teams.get(str(m.get(k))) or [str(m.get(k))])[0]
        lg = leagues.get(lid)
        row = {"competition": (lg.get("name") if isinstance(lg, dict) else None) or lid, "kickoff": m.get("kickoff"),
               "home": name("hk"), "away": name("ak")}
        if m.get("pH") is not None:
            row.update(yalla90_home_win=m.get("pH"), yalla90_draw=m.get("pD"), yalla90_away_win=m.get("pA"))
        out.append(row)
        if len(out) >= 12:
            break
    res = []
    for m in sorted((d.get("past") or []), key=lambda x: x.get("kickoff") or "", reverse=True):
        lid = str(m.get("league") or "")
        if lid in ("39", "140", "135", "78", "61", "2", "3") and m.get("hg") is not None:
            name = lambda k: (teams.get(str(m.get(k))) or [str(m.get(k))])[0]
            lg = leagues.get(lid)
            res.append({"competition": (lg.get("name") if isinstance(lg, dict) else None) or lid, "date": (m.get("kickoff") or "")[:10],
                        "result": f"{name('hk')} {m.get('hg')}-{m.get('ag')} {name('ak')}"})
            if len(res) >= 15:
                break
    if not out and not res:
        return ""
    return json.dumps({"upcoming_matches": out, "recent_results": res}, ensure_ascii=False)


@app.post("/api/admin/blog/ai")
async def admin_blog_ai(request: Request, authorization: str = Header(None)):
    """Writing help inside the owner's AI budget: a draft, an edit, a summary or headlines. The owner edits and publishes."""
    import blog, transfers
    from corporate import core as corporate_core
    admin_from(authorization)
    b = await request.json()
    mode = b.get("mode") if b.get("mode") in blog.AI_MODES else "draft"
    lang = b.get("lang") if b.get("lang") in blog.T else "en"
    topic, text = str(b.get("topic") or "")[:600], str(b.get("text") or "")[:20000]
    if mode == "draft" and len(topic.strip()) < 5:
        raise HTTPException(400, "topic")
    if mode in ("improve", "summary") and len(text.strip()) < 40:
        raise HTTPException(400, "text")
    author, _ = _blog_author()
    prompt = blog.ai_prompt(mode, lang, topic, text, author, _blog_facts() if mode in ("draft", "full") else "")
    corp = Path(DB_PATH).parent / "corporate-v1.sqlite"
    try:
        answer = await asyncio.to_thread(transfers.ai_call, corporate_core.Store(corp), prompt, now_utc(), role="EDITOR",
                                         title="Blog · writing help", objective="Owner article: " + mode,
                                         output=7000 if mode in ("draft", "improve", "full") else 800, thinking=1500, occurrence="blog:ai:")
    except RuntimeError as e:
        msg = str(e)
        raise HTTPException(409, "ai_off" if "paid AI is off" in msg else "budget" if "budget" in msg else "ai_failed")
    if mode == "full":
        try:
            return {"article": blog.parse_full(str(answer))}
        except ValueError:
            raise HTTPException(502, "ai_format")
    return {"text": str(answer).strip()}


@app.get("/ads.txt", include_in_schema=False)
def ads_txt():
    """Authorised digital sellers (Google AdSense publisher ID of the owner)."""
    return Response("google.com, pub-4912994256904634, DIRECT, f08c47fec0942fa0\n", media_type="text/plain",
                    headers={"Cache-Control": "public, max-age=86400"})


@app.get("/robots.txt")
def seo_robots():
    base = "Disallow: /admin\nDisallow: /api/\nDisallow: /private/\n"
    rules = "User-agent: *\n" + base
    # Share-card images are for social previews; AI and image crawlers fetching every card in every language filled the disk.
    rules += "".join(f"\nUser-agent: {ua}\n" for ua in CARD_CRAWLERS) + base + "Disallow: /share/\n\n"
    if os.environ.get("SEO_NOINDEX") != "1":
        rules += f"Sitemap: {PUBLIC_URL}/sitemap-blog.xml\nSitemap: {PUBLIC_URL}/sitemap.xml\nSitemap: {PUBLIC_URL}/sitemap-analysis.xml\nSitemap: {PUBLIC_URL}/sitemap-news.xml\nSitemap: {PUBLIC_URL}/sitemap-transfers.xml\nSitemap: {PUBLIC_URL}/sitemap-teams.xml\nSitemap: {PUBLIC_URL}/sitemap-players.xml\nSitemap: {PUBLIC_URL}/sitemap-compare.xml\nSitemap: {PUBLIC_URL}/news-sitemap.xml\n"
    return Response(rules, media_type="text/plain")


@app.get("/sitemap-analysis.xml")
def seo_sitemap_sections():
    """Latest, Leaderboard, the analysis hub, the 5 daily analyses and recent reviews, in 10 languages."""
    _, raw = public_snapshot()
    return Response(seo.sitemap_sections(PUBLIC_URL, raw, now_utc().strftime("%Y-%m-%d")), media_type="application/xml",
                    headers={"Cache-Control": "no-cache"})


@app.get("/sitemap.xml")
def seo_sitemap():
    _, raw = public_snapshot()
    with closing(db()) as c:
        published = legal.publication(c) is not None
        analysis_groups=analysis_release.sitemap_groups(c)
    return Response(seo.sitemap(PUBLIC_URL, raw, published, analysis_groups), media_type="application/xml",
                    headers={"Cache-Control": "no-cache"})


@app.get("/")
@app.get("/lang/{language}")
@app.get("/match/{match_id}")
@app.get("/lang/{language}/match/{match_id}")
def seo_page(request: Request, language: str = "en", match_id: str | None = None, tab: str = "prematch"):
    if language == "ckb":
        language = "ku"
    if language not in seo.LANGUAGES or (match_id and not seo.MATCH_ID.fullmatch(match_id)):
        raise HTTPException(404)
    canonical_path = seo.path(language, match_id)
    if request.url.path != canonical_path:
        suffix = f"?tab={tab}" if match_id and tab in {"summary","predictions","power","success-rate","lineups","h2h","table"} else ""
        return RedirectResponse(canonical_path + suffix, status_code=308)
    data, _ = public_snapshot()
    if data is None:
        return Response("Building predictions, please refresh in a minute.", media_type="text/plain",
                        status_code=503, headers={"Retry-After": "60"})
    with closing(db()) as c:
        published = legal.publication(c)
    tracked = None
    if match_id:
        import match_state
        fixture = seo.fixtures(data).get(match_id)
        tracked = match_state.state(fixture, now_utc()) if fixture else None
    page = seo.render(PUBLIC_URL, language, data, match_id, os.environ.get("GOOGLE_SITE_VERIFICATION", ""),
                      published=published, tab=tab,
                      live=tracked)
    if page is None:
        if match_id:
            # Older matches drop out of the live window: send visitors to the match report when we have one.
            import news
            with closing(db()) as c, c:
                f = news.report(c, match_id)
            if f:
                return RedirectResponse(news.path(language, f), status_code=301)
            moved = _old_match_target(language, match_id)
            if moved:
                return RedirectResponse(moved, status_code=301)
        raise HTTPException(404)
    if community.release_enabled():
        page=page.replace('<body', '<body data-fan-enabled="1"',1)
        page=page.replace('</body>', '<script defer src="/assets/fan.js?v='+ASSET_VERSION+'"></script></body>',1)
        if not match_id:   # home: top-3 fans instead of the model accuracy card
            page=page.replace('<section class="card" id="acc"','<section class="card" id="acc" style="display:none!important"',1)
            # Top fans and the league ranking sit under the "Discover YALLA90" slider
            page=page.replace('<section class="card sc" id="showcase" hidden></section>',
                              '<section class="card sc" id="showcase" hidden></section><section class="card" id="fan-top3" aria-live="polite"></section>'
                              + _top_leagues_card(language) + _fantasy_home(language),1)
        if match_id and match_id.isascii() and match_id.isdecimal() and len(match_id)<=20 and seo.fixtures(data).get(match_id):
            from html import escape as _esc
            home,away,_=seo.match_names(data,seo.fixtures(data)[match_id],language)
            page=page.replace('<footer>',f'<div class="w" id="fan-match" data-fixture="{match_id}" '
                              f'data-home="{_esc(str(home),quote=True)}" data-away="{_esc(str(away),quote=True)}"></div><footer>',1)
    import site_nav
    label = analysis_release.LABELS[language] if analysis_release.enabled() else None
    page = re.sub(r'(<header class="top".*?</header>)',
                  lambda m: m.group(1) + site_nav.nav(language, "" if match_id else "home", label), page, count=1, flags=re.S)
    return Response(page, media_type="text/html", headers={"Cache-Control": "no-store"})


def _fan_shell(language, active, title, inner):
    import site_nav
    if language == "ckb":
        language = "ku"
    if language not in seo.LANGUAGES or not community.release_enabled():
        raise HTTPException(404)
    path = site_nav.prefix(language) + "/" + active
    return analysis_release.page(language, title, PUBLIC_URL + path, inner, active=active, auto_alternates=True,
                                 description=f"{title} · YALLA90 — football predictions, fan rankings and weekly champions.",
                                 body_attrs=' data-fan-enabled="1"', show_title=active != "leaderboard",
                                 tail='<script defer src="/assets/fan.js?v='+ASSET_VERSION+'"></script>')


_LEAGUES_CSS = """
#lg-app{max-width:760px;margin:0 auto}
:is(#lg-app,#lg-profile,#lg-top) .x-card{background:var(--sf,#fff);border:1px solid var(--line,#0000001a);border-radius:22px;padding:16px;margin:12px 0;box-shadow:0 4px 18px #0000000a}
:is(#lg-app,#lg-profile,#lg-top) .x-h{font-weight:900;font-size:17px;display:flex;align-items:center;gap:8px}:is(#lg-app,#lg-profile,#lg-top) .x-sub{color:var(--mute,#667);font-size:13.5px;margin:4px 0 12px}
:is(#lg-app,#lg-profile,#lg-top) .x-btn{display:block;width:100%;margin-top:10px;padding:13px;border-radius:16px;border:0;background:#c6ff3d;color:#0e1310;font:inherit;font-weight:900;font-size:15px;cursor:pointer;text-align:center;text-decoration:none}
:is(#lg-app,#lg-profile,#lg-top) .x-btn.g{background:var(--sf,#fff);color:inherit;border:1px solid var(--line,#0000001f)}:is(#lg-app,#lg-profile,#lg-top) .x-btn.red{color:#c0392b}:is(#lg-app,#lg-profile,#lg-top) .x-btn.gold{background:#f2c14e;color:#1a1406}
:is(#lg-app,#lg-profile,#lg-top) .x-in{width:100%;box-sizing:border-box;padding:13px 14px;border-radius:14px;border:1px solid var(--line,#0000001f);background:var(--sf2,#f2f4f3);color:inherit;font:inherit}
:is(#lg-app,#lg-profile,#lg-top) .x-ck{display:flex;gap:10px;align-items:flex-start;margin-top:10px;font-size:14px}
:is(#lg-app,#lg-profile,#lg-top) .lgl{display:grid;gap:10px}
:is(#lg-app,#lg-profile,#lg-top) .lgc{display:flex;align-items:center;gap:12px;width:100%;padding:12px;border-radius:18px;border:1px solid var(--line,#0000001a);background:var(--sf2,#f6faf7);color:inherit;text-decoration:none;box-shadow:0 2px 10px #0000000a}
:is(#lg-app,#lg-profile,#lg-top) .lgi{width:46px;height:46px;border-radius:14px;display:grid;place-items:center;flex:none;font-weight:900;font-size:20px;color:#c6ff3d;background:linear-gradient(135deg,#16241b,#2b4a17)}
:is(#lg-app,#lg-profile,#lg-top) .lgi.pub{color:#16241b;background:linear-gradient(135deg,#c6ff3d,#8fdc3f)}:is(#lg-app,#lg-profile,#lg-top) .lgi.rk{font-size:16px}
:is(#lg-app,#lg-profile,#lg-top) .lgt{flex:1;min-width:0}:is(#lg-app,#lg-profile,#lg-top) .lgt b{display:block;font-size:16px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}:is(#lg-app,#lg-profile,#lg-top) .lgt small{display:block;color:var(--mute,#667);font-size:12.5px;margin-top:2px}
:is(#lg-app,#lg-profile,#lg-top) .lgo{flex:none;padding:9px 14px;border-radius:999px;background:#16241b;color:#c6ff3d;font-weight:900;font-size:13.5px}:is(#lg-app,#lg-profile,#lg-top) .lgo.j{background:#c6ff3d;color:#16241b}
:is(#lg-app,#lg-profile,#lg-top) .lgtabs{display:flex;gap:8px;overflow-x:auto;margin:0 0 12px;scrollbar-width:none}:is(#lg-app,#lg-profile,#lg-top) .lgtabs::-webkit-scrollbar{display:none}
:is(#lg-app,#lg-profile,#lg-top) .lgtabs button{flex:1 0 auto;display:flex;flex-direction:column;align-items:center;gap:2px;padding:9px 14px;border-radius:16px;border:1px solid var(--line,#0000001a);background:var(--sf,#fff);font:inherit;font-size:13px;font-weight:800;color:inherit;cursor:pointer}
:is(#lg-app,#lg-profile,#lg-top) .lgtabs button[aria-pressed=true]{background:#16241b;color:#c6ff3d;border-color:#16241b}
:is(#lg-app,#lg-profile,#lg-top) .lg-head{display:flex;align-items:center;gap:12px;margin:6px 0 14px}:is(#lg-app,#lg-profile,#lg-top) .lg-head .lgi{width:56px;height:56px;font-size:24px;border-radius:16px}
:is(#lg-app,#lg-profile,#lg-top) .lg-head h2{margin:0;font-size:24px}:is(#lg-app,#lg-profile,#lg-top) .lg-head small{color:var(--mute,#667)}
:is(#lg-app,#lg-profile,#lg-top) .row{display:flex;align-items:center;gap:10px;padding:11px 8px;border-bottom:1px solid var(--line,#0000000f)}:is(#lg-app,#lg-profile,#lg-top) .row:last-child{border:0}
:is(#lg-app,#lg-profile,#lg-top) .row .n{width:26px;text-align:center;color:var(--mute,#667);font-weight:900}:is(#lg-app,#lg-profile,#lg-top) .row .p{margin-inline-start:auto;font-weight:900;text-align:end}
:is(#lg-app,#lg-profile,#lg-top) .row .p small{display:block;font-weight:600;color:var(--mute,#667);font-size:11.5px}:is(#lg-app,#lg-profile,#lg-top) .row.me{background:#c6ff3d26;border-radius:12px}
:is(#lg-app,#lg-profile,#lg-top) .m{display:block;padding:12px 14px;border-radius:18px;border:1px solid var(--line,#0000001a);background:var(--sf,#fff);color:inherit;text-decoration:none;margin-top:10px}
:is(#lg-app,#lg-profile,#lg-top) .m .lg{display:block;color:var(--mute,#667);font-size:12.5px;margin-bottom:8px}
:is(#lg-app,#lg-profile,#lg-top) .m .g{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:8px}
:is(#lg-app,#lg-profile,#lg-top) .m .t{display:flex;align-items:center;gap:8px;min-width:0;font-weight:800}:is(#lg-app,#lg-profile,#lg-top) .m .t span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
:is(#lg-app,#lg-profile,#lg-top) .m .t.a{flex-direction:row-reverse;text-align:end}
:is(#lg-app,#lg-profile,#lg-top) .cr{width:36px;height:36px;border-radius:50%;flex:none;display:grid;place-items:center;background:#fff;border:1px solid var(--line,#0000001a);font-size:11px;font-weight:900;color:#0a0d0b;overflow:hidden}
:is(#lg-app,#lg-profile,#lg-top) .cr img{width:26px;height:26px;object-fit:contain}
:is(#lg-app,#lg-profile,#lg-top) .mid{text-align:center;font-weight:900;font-size:18px;min-width:70px}:is(#lg-app,#lg-profile,#lg-top) .mid small{display:block;font-size:11px;color:#c9930f;font-weight:900}
"""

_LEAGUES_JS = r"""(()=>{const G=__G__,FY=__FY__,PW=__PW__,LANG=__LANG__,P=__P__,CODE=__CODE__,$=s=>document.querySelector(s),root=$('#lg-app');
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const f=(s,o)=>String(s).replace(/\{(\w+)\}/g,(m,k)=>o[k]??m);
let tok=null;try{tok=localStorage.getItem('kp_tok')}catch(e){}
const api=(u,b)=>fetch(u,{method:b?'POST':'GET',headers:Object.assign({'Content-Type':'application/json'},tok?{Authorization:'Bearer '+tok}:{}),body:b?JSON.stringify(b):undefined})
 .then(async r=>{const j=await r.json().catch(()=>({}));if(!r.ok)throw Object.assign(new Error(j.detail||r.status),{status:r.status});return j});
const gerr=e=>{const k=String(e&&e.message||'');return G[k.startsWith('too_many')?'too_many':k]||G.error};
const login=()=>{try{localStorage.setItem('y90_return',location.pathname)}catch(e){}location.href=P+'/#login'};
const nm=x=>x.is_me?G.you:(x.name||(G.fan+' #'+x.tag));
const card=h=>'<section class="x-card">'+h+'</section>';
const btn=(id,t,cls)=>'<button type="button" id="'+id+'" class="x-btn '+(cls||'')+'">'+esc(t)+'</button>';
const ini=n=>esc((String(n||'?').trim()[0]||'?').toUpperCase());
const lcard=(href,name,meta,label,cls,icls)=>'<a class="lgc" href="'+href+'"><span class="lgi '+(icls||'')+'">'+ini(name)+'</span><span class="lgt"><b>'+esc(name)+'</b><small>'+meta+'</small></span><span class="lgo '+(cls||'')+'">'+esc(label)+'</span></a>';
const crest=(u,n)=>'<span class="cr">'+(u?'<img loading="lazy" src="'+esc(u)+'" alt="">':esc(String(n||'?').slice(0,3)))+'</span>';
const hhmm=iso=>{try{return new Date(iso).toLocaleTimeString(document.documentElement.lang||'en',{hour:'2-digit',minute:'2-digit'})}catch(e){return ''}};
const mcard=(m,mid,href)=>'<a class="m" href="'+href+'"><span class="lg">'+esc(m.league)+'</span><span class="g"><span class="t">'+crest(m.hl,m.home)+'<span>'+esc(m.home)+'</span></span><span class="mid">'+mid+'</span><span class="t a">'+crest(m.al,m.away)+'<span>'+esc(m.away)+'</span></span></span></a>';
async function list(){if(!tok){root.innerHTML=card('<div class="x-h">👥 '+esc(G.title)+'</div><p class="x-sub">'+esc(G.sub)+'</p>'+btn('li',G.login));$('#li').onclick=login;return}
 let r=null;try{r=await api('/api/leagues')}catch(e){if(e.status===401){tok=null;return list()}}
 const rows=(r&&r.leagues)||[];
 root.innerHTML=card('<div class="x-h">👥 '+esc(G.title)+'</div><p class="x-sub">'+esc(G.sub)+'</p>'+
   (rows.length?'<div class="lgl">'+rows.map(x=>lcard(P+'/leagues/'+esc(x.code),x.name,'👥 '+esc(f(G.members,{n:x.members}))+' · '+(x.position?'#'+x.position:'—')+' · '+x.points+' '+esc(G.pts),G.open_league)).join('')+'</div>':'<p class="x-sub">'+esc(G.empty)+'</p>')
  +(r&&r.can_create===false?'<p class="x-sub" style="margin-top:14px">'+esc(r.can_join===false?G.premium_join:G.premium_required)+'</p><a class="x-btn gold" href="'+P+'/#premium">'+esc(G.go_premium)+'</a>'
   :'<div style="margin-top:14px"><input class="x-in" id="lgn" maxlength="30" placeholder="'+esc(G.name_ph)+'"><label class="x-ck"><input type="checkbox" id="lgpub"><span><b>'+esc(G.public)+'</b> · '+esc(G.public_hint)+'</span></label>'+btn('lgc',G.create)+'<p id="lge" style="color:#d33;margin:8px 0 0"></p></div>'))
  +card('<div class="x-h">🔎 '+esc(G.discover)+'</div><div style="display:flex;gap:8px;margin-top:10px"><input class="x-in" id="lgcode" maxlength="8" dir="ltr" placeholder="'+esc(G.code_ph)+'" style="flex:1;min-width:0;text-transform:uppercase"><button type="button" id="lgj" class="x-btn" style="width:auto;margin:0;padding:0 18px;white-space:nowrap">'+esc(G.join_code)+'</button></div><div id="lgpl" class="lgl" style="margin-top:12px"></div>')
  +'<div id="lgrk"></div>';
 $('#lgj').onclick=()=>{const c=String($('#lgcode').value||'').trim().toUpperCase();if(/^[A-Z0-9]{8}$/.test(c))location.href=P+'/leagues/'+c;else $('#lgcode').focus()};
 api('/api/leagues/public').then(p=>{const l=(p&&p.leagues)||[];$('#lgpl').innerHTML=l.length?l.map(x=>lcard(P+'/leagues/'+esc(x.code),x.name,'👥 '+esc(f(G.members,{n:x.members}))+' · '+esc(G.public),x.member?G.open_league:G.join,x.member?'':'j','pub')).join(''):'<p class="x-sub">'+esc(G.none_public)+'</p>'}).catch(()=>{});
 api('/api/leagues/ranking').then(r=>{const l=(r&&r.leagues)||[];if(!l.length)return;
  $('#lgrk').innerHTML=card('<div class="x-h">🏅 '+esc(G.ranking)+'</div><p class="x-sub">'+esc(G.ranking_hint)+'</p><div class="lgl">'+l.map(x=>'<a class="lgc" href="'+P+'/leagues/'+esc(x.code)+'"><span class="lgi rk pub">'+(['🥇','🥈','🥉'][x.position-1]||x.position)+'</span><span class="lgt"><b>'+esc(x.name)+'</b><small>👥 '+esc(f(G.members,{n:x.members}))+' · '+x.points+' '+esc(G.pts)+'</small></span><span class="lgo">'+x.avg+' '+esc(G.avg)+'</span></a>').join('')+'</div>')}).catch(()=>{});
 if(!$('#lgc'))return;
 $('#lgc').onclick=async()=>{$('#lgc').disabled=true;try{const r=await api('/api/leagues',{name:$('#lgn').value,public:$('#lgpub').checked});location.href=P+'/leagues/'+r.code}catch(e){if(e.message==='premium_required'||e.message==='premium_join')return list();$('#lge').textContent=gerr(e);$('#lgc').disabled=false}}}
async function one(){let d=null;try{d=await api('/api/leagues/'+CODE)}catch(e){if(e.status===401&&tok){tok=null;return one()}root.innerHTML=card('<p>'+esc(gerr(e))+'</p>'+btn('bk',G.back,'g'));$('#bk').onclick=()=>location.href=P+'/leagues';return}
 if(!d.member){root.innerHTML=card('<div style="text-align:center;padding:10px 0"><span class="lgi" style="width:72px;height:72px;font-size:30px;border-radius:22px;margin:0 auto">'+ini(d.name)+'</span><p class="x-sub" style="margin-top:12px">'+esc(G.invited)+'</p><h2 style="margin:4px 0">'+esc(d.name)+'</h2><p class="x-sub">👥 '+esc(f(G.members,{n:d.members}))+' · '+esc(d.public?G.public:G.private)+'</p><p>'+esc(G.sub)+'</p></div>'
   +(d.full?'<p style="color:#d33">'+esc(G.full)+'</p>':btn('lj',tok?G.join:G.login))+'<p id="lje" style="color:#d33"></p>'+btn('bk',G.back,'g'));
  $('#bk').onclick=()=>location.href=P+'/leagues';
  if($('#lj'))$('#lj').onclick=async()=>{if(!tok)return login();$('#lj').disabled=true;try{await api('/api/leagues/'+CODE+'/join',{});one()}catch(e){$('#lje').textContent=gerr(e);$('#lj').disabled=false;if(e.message==='premium_join'){$('#lj').textContent=G.go_premium;$('#lj').className='x-btn gold';$('#lj').onclick=()=>location.href=P+'/#premium'}}};return}
 const link=(d.links&&d.links.web)||location.href,tl=(d.links&&d.links.telegram)||link,text=f(G.invite_text,{name:d.name});
 const T5=[['table','🏆',G.t_table],['chat','💬',G.t_chat],['predict','🎯',G.t_predict],['results','⚽',G.t_results],['vote','⭐',G.t_vote],['fantasy','🛡',FY.league_tab]];
 root.innerHTML='<div class="lg-head"><span class="lgi'+(d.public?' pub':'')+'">'+ini(d.name)+'</span><div><h2>'+esc(d.name)+'</h2><small>👥 '+esc(f(G.members,{n:d.members}))+' · '+esc(d.public?G.public:G.private)+'</small></div></div>'+
  '<div class="lgtabs">'+T5.map(([k,i,t])=>'<button type="button" data-lt="'+k+'"><span>'+i+'</span><span>'+esc(t)+'</span></button>').join('')+'</div><div id="lgpanel"></div>'+btn('bk',G.back,'g');
 $('#bk').onclick=()=>location.href=P+'/leagues';
 const show=k=>{root.querySelectorAll('[data-lt]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.lt===k)));
  try{history.replaceState(null,'',location.pathname+'#'+k)}catch(e){}({table,chat,predict,results,vote,fantasy})[k]($('#lgpanel'))};
 async function fantasy(box,lg){lg=lg||'39';box.innerHTML='<p class="x-sub" style="text-align:center">…</p>';let r=null;try{r=await api('/api/leagues/'+CODE+'/fantasy?league='+lg)}catch(e){}
  const rows=(r&&r.rows)||[],LS=[['39','Premier League'],['140','La Liga'],['135','Serie A'],['78','Bundesliga'],['61','Ligue 1']];
  box.innerHTML='<div class="fy-pills">'+LS.map(x=>'<button class="fy-pill" data-fl="'+x[0]+'" aria-pressed="'+(x[0]===lg)+'">'+esc(x[1])+'</button>').join('')+'</div>'+
   card(rows.length?rows.map(x=>'<a class="row'+(x.is_me?' me':'')+'" href="'+P+'/fantasy/t/'+x.id+'" style="color:inherit;text-decoration:none"><span class="n">'+x.position+'</span><span><b>'+esc(x.name)+'</b><br><small style="color:var(--mute,#667)">'+esc(x.manager||FY.manager)+'</small></span><span class="p">'+x.total+' '+esc(FY.pts)+'</span></a>').join(''):'<p class="x-sub">'+esc(FY.league_none)+'</p>')+
   '<a class="x-btn" href="'+P+'/fantasy">🛡 '+esc(FY.home_cta)+'</a>';
  box.querySelectorAll('[data-fl]').forEach(b=>b.onclick=()=>fantasy(box,b.dataset.fl))}
 function table(box){box.innerHTML=card(d.table.map(x=>'<div class="row'+(x.is_me?' me':'')+'"><span class="n">'+x.position+'</span><span><b>'+esc(nm(x))+'</b>'+(x.owner?' <small style="color:var(--mute,#667)">· '+esc(G.owner)+'</small>':'')+'</span><span class="p">'+x.points+' '+esc(G.pts)+'<small>🎯 '+x.exact+' · '+(x.accuracy==null?'—':x.accuracy+'%')+'</small></span></div>').join('')
   +'<p class="x-sub" style="margin:10px 0 0;font-size:12.5px">'+esc(G.since)+'</p>')
  +btn('ltg','📨 '+G.share_tg)+btn('lcp',G.copy,'g')+(navigator.share?btn('lsh','↗ '+G.invite,'g'):'')
  +(d.owner?btn('lpub',d.public?G.make_private:G.make_public,'g'):'')+btn('llv',d.owner?G.delete:G.leave,'g red');
  $('#lcp').onclick=async()=>{try{await navigator.clipboard.writeText(link);$('#lcp').textContent=G.copied}catch(e){$('#lcp').textContent=link}};
  $('#ltg').onclick=()=>window.open('https://t.me/share/url?url='+encodeURIComponent(tl)+'&text='+encodeURIComponent(text),'_blank','noopener');
  if($('#lsh'))$('#lsh').onclick=()=>navigator.share({title:d.name,text:text,url:link}).catch(()=>{});
  if($('#lpub'))$('#lpub').onclick=async()=>{try{await api('/api/leagues/'+CODE+'/visibility',{public:!d.public});one()}catch(e){$('#lpub').textContent=gerr(e)}};
  let sure=false;$('#llv').onclick=async()=>{if(!sure){sure=true;$('#llv').textContent=d.owner?G.confirm_delete:G.confirm_leave;return}
   try{await api('/api/leagues/'+CODE+'/leave',{});location.href=P+'/leagues'}catch(e){$('#llv').textContent=gerr(e)}}}
 function chat(box){box.innerHTML='<div id="lgwa"></div>';
  Y90LGChat($('#lgwa'),G,{api,code:CODE,owner:d.owner,openMatch:fx=>location.href=P+'/match/'+fx+'#fan-matches-picks'})}
 async function predict(box){box.innerHTML='<p class="x-sub" style="text-align:center">…</p>';let r=null;try{r=await api('/api/tg/today?lang='+LANG)}catch(e){}
  const ms=((r&&r.matches)||[]).filter(m=>!m.st||m.st==='NS'||m.st==='TBD').slice(0,25);
  box.innerHTML='<p class="x-sub">'+esc(G.predict_hint)+'</p>'+(ms.length?ms.map(m=>mcard(m,hhmm(m.kickoff)+(m.big?'<small>★</small>':''),P+'/match/'+m.id+'#fan-matches-picks')).join(''):'<p class="x-sub">'+esc(G.no_matches)+'</p>')}
 async function results(box){box.innerHTML='<p class="x-sub" style="text-align:center">…</p>';let r=null;try{r=await api('/api/leagues/results?lang='+LANG)}catch(e){}
  const ms=(r&&r.matches)||[];box.innerHTML=ms.length?ms.map(m=>mcard(m,m.hg+' – '+m.ag,P+'/match/'+m.id)).join(''):'<p class="x-sub">'+esc(G.no_matches)+'</p>'}
 async function vote(box){box.innerHTML='<section class="x-card" id="lgpw"></section><section class="x-card" id="lgpt" hidden></section>';
  const url='/api/leagues/'+CODE+'/vote';
  const tally=st=>{const t=$('#lgpt');if(!t||!st||!st.mine)return;t.hidden=false;t.innerHTML='<div class="x-h">👥 '+esc(G.league_votes)+'</div>'+st.candidates.map(p=>'<div class="row"><span><bdi>'+esc(p.name)+'</bdi></span><span class="p">'+(p.league_pct||0)+'%</span></div>').join('')+'<p class="x-sub" style="margin:6px 0 0">'+esc(f(PW.votes,{n:st.league_total||0}))+'</p>'};
  Y90POTW($('#lgpw'),PW,{api:async(u,b)=>{if(b)await api('/api/potw',b);const st=await api(url);tally(st);return st},signedIn:()=>!!tok,login,awards:()=>location.href=P+'/awards'})}
 root.querySelectorAll('[data-lt]').forEach(b=>b.onclick=()=>show(b.dataset.lt));
 show(['table','chat','predict','results','vote','fantasy'].includes(location.hash.slice(1))?location.hash.slice(1):'table')}
CODE?one():list()})();"""


@app.get("/leagues")
@app.get("/lang/{language}/leagues")
@app.get("/leagues/{code}")
@app.get("/lang/{language}/leagues/{code}")
def leagues_page(language: str = "en", code: str | None = None):
    import site_nav
    if language == "ckb":
        language = "ku"
    if language not in seo.LANGUAGES or not community.release_enabled():
        raise HTTPException(404)
    if code is not None and not re.fullmatch(r"[A-Za-z0-9]{8}", code):
        raise HTTPException(404)
    packs = json.loads((Path(HERE) / "langpacks" / "leagues.json").read_text(encoding="utf-8"))
    g = packs.get(language) or packs["en"]
    import potw, league_chat, fantasy_page
    js = (_LEAGUES_JS.replace("__G__", json.dumps(g, ensure_ascii=False).replace("<", "\\u003c"))
          .replace("__FY__", json.dumps(fantasy_page.strings(language), ensure_ascii=False).replace("<", "\\u003c"))
          .replace("__PW__", json.dumps(potw.strings(language), ensure_ascii=False).replace("<", "\\u003c")).replace("__LANG__", json.dumps(language))
          .replace("__P__", json.dumps(site_nav.prefix(language))).replace("__CODE__", json.dumps(code.upper() if code else None)))
    path = site_nav.prefix(language) + "/leagues" + (f"/{code.upper()}" if code else "")
    html = analysis_release.page(language, g["title"], PUBLIC_URL + path, '<div id="lg-app"><p style="opacity:.6">…</p></div>',
                                 active="leaderboard", description=g["sub"],
                                 tail="<style>" + potw.CSS + _LEAGUES_CSS + league_chat.CSS + fantasy_page.CSS + "</style><script>" + potw.JS + league_chat.JS + "</script><script>" + js + "</script>")
    # Private, sign-in pages: never indexed (invite codes must not end up in search results)
    html.headers["Cache-Control"] = "no-store"
    html.headers["X-Robots-Tag"] = "noindex, nofollow"
    return html


@app.get("/fantasy")
@app.get("/lang/{language}/fantasy")
def fantasy_page_route(language: str = "en"):
    """YALLA90 Fantasy on the website: the same widget as in the Telegram Mini App."""
    import fantasy_page, site_nav
    lang = "ku" if language == "ckb" else language
    g = fantasy_page.strings(lang)
    boot = ("(()=>{const G=" + json.dumps(g, ensure_ascii=False).replace("<", "\\u003c") + ",P=" + json.dumps(site_nav.prefix(lang)) + ";"
            "const tok=()=>{try{return localStorage.getItem('kp_tok')}catch(e){return null}};"
            "const api=(u,b)=>fetch(u,{method:b?'POST':'GET',headers:Object.assign({'Content-Type':'application/json'},tok()?{Authorization:'Bearer '+tok()}:{}),body:b?JSON.stringify(b):undefined})"
            ".then(async r=>{const j=await r.json().catch(()=>({}));if(!r.ok)throw Object.assign(new Error(j.detail||r.status),{status:r.status});return j});"
            "const login=()=>{try{localStorage.setItem('y90_return',location.pathname)}catch(e){}location.href=P+'/#login'};"
            "const share=(url,text)=>{if(navigator.share){navigator.share({title:'YALLA90 Fantasy',text,url}).catch(()=>{});return}"
            "try{navigator.clipboard.writeText(text+' '+url)}catch(e){}window.open('https://wa.me/?text='+encodeURIComponent(text+' '+url),'_blank','noopener')};"
            "Y90Fantasy(document.getElementById('fy-app'),G,{api,login,signedIn:()=>!!tok(),premium:()=>location.href=P+'/#premium',share,"
            "sitePath:p=>location.href=P+p,leagues:async()=>{try{const r=await api('/api/leagues');return r.leagues||r.mine||[]}catch(e){return []}},"
            "origin:location.origin,prefix:P,lang:" + json.dumps(lang) + ","
            "onEvent:k=>{try{navigator.sendBeacon('/api/m',new Blob([JSON.stringify({k:k})],{type:'application/json'}))}catch(e){}}})})();")
    inner = ('<style>' + fantasy_page.CSS + '</style><div id="fy-app"></div><script>' + fantasy_page.JS + boot + '</script>')
    return _fan_shell(language, "fantasy", g["page_title"], inner)


@app.get("/fantasy/t/{team_id}")
@app.get("/lang/{language}/fantasy/t/{team_id}")
def fantasy_team_page(team_id: int, language: str = "en"):
    """A Fantasy team's public page (the link people share): its card, total, rank and a way in."""
    from html import escape
    import fantasy, fantasy_page, site_nav
    lang = "ku" if language == "ckb" else language
    if lang not in seo.LANGUAGES:
        raise HTTPException(404)
    g = fantasy_page.strings(lang)
    t = _fantasy_call(lambda c: fantasy.summary(c, team_id))
    pre = site_nav.prefix(lang)
    card = f"/share/fantasy/{team_id}.png?lang={lang}"
    title = f'{t["name"]} · {g["page_title"]}'
    inner = ('<style>' + fantasy_page.CSS + '</style><div class="fy">'
             f'<div class="fy-dark"><div class="fy-brand"><div><b>YALLA90 FANTASY</b><small>{escape(t["league_name"])}</small></div></div>'
             f'<div style="font-size:24px;font-weight:900;margin-top:10px"><bdi>{escape(t["name"])}</bdi></div>'
             + (f'<p class="fy-sub"><bdi>{escape(t["manager"])}</bdi></p>' if t.get("manager") else "") +
             f'<div class="fy-tiles t3"><div class="fy-tile"><span>{escape(g["total"])}</span><b>{t["total"]}</b></div>'
             f'<div class="fy-tile"><span>{escape(g["rank"])}</span><b>{"#" + str(t["rank"]) if t.get("rank") else "—"}</b></div>'
             f'<div class="fy-tile"><span>{escape(g["gw"] + " " + str(t["gw_no"]) if t.get("gw_no") else g["gw_pts"])}</span><b>{t["gw_pts"] if t.get("gw_pts") is not None else "—"}</b></div></div></div>'
             f'<img src="{card}" alt="" style="width:100%;border-radius:22px;margin-top:12px" loading="lazy">'
             f'<a class="fy-btn" href="{escape(pre)}/fantasy">{escape(g["home_cta"])}</a></div>')
    r = analysis_release.page(lang, title, PUBLIC_URL + pre + f"/fantasy/t/{team_id}", inner, active="fantasy", show_title=False,
                              description=g["page_desc"], image=PUBLIC_URL + card, head='<meta name="robots" content="noindex">')
    return r


@app.get("/share/fantasy/{team_id}.png")
def fantasy_share_card(request: Request, team_id: int, lang: str = "en", f: str = "post"):
    card_request_ok(request)
    import fantasy, fantasy_page, sharecards
    if lang not in seo.LANGUAGES or f not in sharecards.SIZES:
        raise HTTPException(404)
    v = _fantasy_call(lambda c: fantasy.view(c, team_id, None, now_utc()))
    g = fantasy_page.strings(sharecards.card_lang(lang))
    path = sharecards.fantasy_card(v, lang, f, Path(DB_PATH).parent / "share-cards", g)
    _fantasy_metric("card_" + f)
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=300"})


@app.get("/higher-lower")
@app.get("/lang/{language}/higher-lower")
def higher_lower_page(language: str = "en"):
    import hl_page, site_nav
    lang = "ku" if language == "ckb" else language
    g = hl_page.strings(lang)
    boot = ("(()=>{const G=" + json.dumps(g, ensure_ascii=False).replace("<", "\\u003c") + ",P=" + json.dumps(site_nav.prefix(lang)) + ";"
            "const tok=()=>{try{return localStorage.getItem('kp_tok')}catch(e){return null}};"
            "const api=(u,b)=>fetch(u,{method:b?'POST':'GET',headers:Object.assign({'Content-Type':'application/json'},tok()?{Authorization:'Bearer '+tok()}:{}),body:b?JSON.stringify(b):undefined})"
            ".then(async r=>{const j=await r.json().catch(()=>({}));if(!r.ok)throw Object.assign(new Error(j.detail||r.status),{status:r.status});return j});"
            "const login=()=>{try{localStorage.setItem('y90_return',location.pathname)}catch(e){}location.href=P+'/#login'};"
            "const bd=Y90HLBoard(document.getElementById('hl-board'),G,{api});"
            "Y90HL(document.getElementById('hl-game'),G,{api,login,signedIn:()=>!!tok(),ranking:()=>{bd.load('week');document.getElementById('hl-board').scrollIntoView({behavior:'smooth'})},"
            "onEvent:k=>{try{navigator.sendBeacon('/api/m',new Blob([JSON.stringify({k:k})],{type:'application/json'}))}catch(e){}}})})();")
    inner = ('<style>' + hl_page.CSS + '.hl-card{--hl-card:var(--card,#fff)}</style>'
             '<section class="fan-card" style="max-width:560px;margin:0 auto"><div id="hl-game"></div></section>'
             '<section class="fan-card" style="max-width:560px;margin:14px auto"><div id="hl-board"></div></section>'
             '<script>' + hl_page.JS + boot + '</script>')
    return _fan_shell(language, "higher-lower", g["title"], inner)


@app.get("/leaderboard")
@app.get("/lang/{language}/leaderboard")
def leaderboard_page(language: str = "en"):
    import site_nav
    lang = "ku" if language == "ckb" else language
    return _fan_shell(language, "leaderboard", site_nav.LEADER.get(lang, "Leaderboard"),
                      '<div id="fan-leaderboard-page"></div>' + _leagues_teaser(lang))


_LEAGUES_PROFILE_JS = r"""(()=>{const G=__G__,P=__P__,box=document.getElementById('lg-profile');let tok=null;try{tok=localStorage.getItem('kp_tok')}catch(e){}
if(!box||!tok)return;const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
fetch('/api/leagues',{headers:{Authorization:'Bearer '+tok},cache:'no-store'}).then(r=>r.ok?r.json():Promise.reject()).then(r=>{const rows=r.leagues||[];
 box.innerHTML='<section class="fan-card" style="max-width:1000px;margin:14px auto"><h2>👥 '+esc(G.title)+'</h2><p class="fan-lead"><b>'+esc(G.member_of.replace('{n}',rows.length))+'</b> · '+esc(G.sub)+'</p>'+
  (rows.length?'<div class="lgl">'+rows.map(x=>'<a class="lgc" href="'+P+'/leagues/'+esc(x.code)+'"><span class="lgi">'+esc((String(x.name||'?').trim()[0]||'?').toUpperCase())+'</span><span class="lgt"><b>'+esc(x.name)+'</b><small>👥 '+esc(G.members.replace('{n}',x.members))+' · '+(x.position?'#'+x.position:'—')+' · '+x.points+' '+esc(G.pts)+'</small></span><span class="lgo">'+esc(G.open_league)+'</span></a>').join('')+'</div>':'<p style="opacity:.75">'+esc(G.empty)+'</p>')+
  '<div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px"><a class="x-btn" style="margin:0" href="'+P+'/leagues">＋ '+esc(G.create)+'</a><a class="x-btn g" style="margin:0" href="'+P+'/leagues">🔎 '+esc(G.discover)+'</a></div></section>';box.hidden=false}).catch(()=>{})})();"""


def _leagues_profile(lang):
    import site_nav
    try:
        packs = json.loads((Path(HERE) / "langpacks" / "leagues.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    g = packs.get(lang) or packs["en"]
    js = (_LEAGUES_PROFILE_JS.replace("__G__", json.dumps(g, ensure_ascii=False).replace("<", "\\u003c"))
          .replace("__P__", json.dumps(site_nav.prefix(lang))))
    return '<style>' + _LEAGUES_CSS + '</style><div id="lg-profile" hidden></div><script>' + js + '</script>'


_TOP_LEAGUES_JS = r"""(()=>{const G=__G__,P=__P__,box=document.getElementById('lg-top');if(!box)return;
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
fetch('/api/leagues/ranking').then(r=>r.ok?r.json():Promise.reject()).then(r=>{const l=(r.leagues||[]).slice(0,5);
 box.innerHTML='<h2 style="margin:0 0 4px">🏅 '+esc(G.ranking)+'</h2><p style="opacity:.75;font-size:13px;margin:0 0 10px">'+esc(G.ranking_hint)+'</p>'+
  (l.length?'<div class="lgl">'+l.map(x=>'<a class="lgc" href="'+P+'/leagues/'+esc(x.code)+'"><span class="lgi rk pub">'+(['🥇','🥈','🥉'][x.position-1]||x.position)+'</span><span class="lgt"><b>'+esc(x.name)+'</b><small>👥 '+esc(G.members.replace('{n}',x.members))+'</small></span><span class="lgo">'+x.avg+' '+esc(G.avg)+'</span></a>').join('')+'</div>'
   :'<p style="opacity:.8">'+esc(G.rank_empty)+'</p>')+
  '<a href="'+P+'/leagues" style="display:block;text-align:center;margin-top:12px;padding:12px;border-radius:12px;background:#2faf621f;color:var(--acc,#1f7a4c);font-weight:800;text-decoration:none">👥 '+esc(G.title)+' ›</a>';box.hidden=false}).catch(()=>{})})();"""


def _fantasy_home(language):
    import fantasy_page, site_nav
    lang = "ku" if language == "ckb" else language
    return fantasy_page.home_card(lang, site_nav.prefix(lang))


def _fantasy_profile(lang):
    import fantasy_page, site_nav
    return fantasy_page.profile_block(lang, site_nav.prefix(lang))


def _top_leagues_card(language):
    """Home: the public league ranking right under "Top fans this week"."""
    import site_nav
    lang = "ku" if language == "ckb" else language
    try:
        packs = json.loads((Path(HERE) / "langpacks" / "leagues.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    g = packs.get(lang) or packs["en"]
    js = (_TOP_LEAGUES_JS.replace("__G__", json.dumps(g, ensure_ascii=False).replace("<", "\\u003c"))
          .replace("__P__", json.dumps(site_nav.prefix(lang))))
    return '<style>' + _LEAGUES_CSS + '</style><section class="card" id="lg-top" hidden></section><script>' + js + '</script>'


def _leagues_teaser(lang):
    """Leaderboard page: Friends leagues and Higher or Lower as cards in the Mini App design."""
    import hl_page, site_nav
    from html import escape as _e
    try:
        g = json.loads((Path(HERE) / "langpacks" / "leagues.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    g = g.get(lang) or g["en"]
    h = hl_page.strings(lang)
    import fantasy_page
    fy = fantasy_page.strings(lang)
    pre = site_nav.prefix(lang)
    card = lambda href, icon, title, sub, btn, cls: (
        f'<a class="lgc" href="{href}" style="padding:16px"><span class="lgi {cls}" style="font-size:24px">{icon}</span>'
        f'<span class="lgt"><b>{_e(title)}</b><small style="white-space:normal">{_e(sub)}</small></span><span class="lgo">{_e(btn)} ›</span></a>')
    return ('<style>' + _LEAGUES_CSS + '</style><div id="lg-top" style="max-width:1000px;margin:18px auto"><div class="lgl">'
            + card(pre + "/leagues", "👥", g["title"], g["sub"], g["open_league"].replace("›", "").strip(), "")
            + card(pre + "/higher-lower", "🎮", h["title"], h["sub"], h["play"], "pub")
            + '</div><div style="margin-top:12px"><style>' + fantasy_page.PROMO_CSS + '[dir=rtl] .fyp{--fy-dir:-1}</style>'
            + fantasy_page.promo(fy, "a", f'href="{pre}/fantasy"') + '</div></div>')


@app.get("/profile")
@app.get("/lang/{language}/profile")
def profile_page(language: str = "en"):
    import site_nav
    lang = "ku" if language == "ckb" else language
    response = _fan_shell(language, "profile", site_nav.PROFILE.get(lang, "Profile"), '<div id="fan-profile-page"></div>' + _leagues_profile(lang) + _fantasy_profile(lang))
    response.headers["X-Robots-Tag"] = "noindex"
    return response


@app.get("/latest")
@app.get("/lang/{language}/latest")
def latest_page(request: Request, language: str = "en"):
    """Latest predictions on their own page: our pick for every finished match against the real result."""
    import site_nav
    if language == "ckb":
        language = "ku"
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    data, _ = public_snapshot()
    if data is None:
        return Response("Building predictions, please refresh in a minute.", media_type="text/plain",
                        status_code=503, headers={"Retry-After": "60"})
    with closing(db()) as c:
        published = legal.publication(c)
    page = seo.render(PUBLIC_URL, language, data, None, os.environ.get("GOOGLE_SITE_VERIFICATION", ""),
                      published=published)
    if page is None:
        raise HTTPException(404)
    title = site_nav.LATEST[language]
    url = PUBLIC_URL + site_nav.latest_path(language)
    page = re.sub(r"<title>.*?</title>", f"<title>{title} | YALLA90</title>", page, count=1, flags=re.S)
    page = re.sub(r'<link rel="canonical" href="[^"]*"', f'<link rel="canonical" href="{url}"', page, count=1)
    page = page.replace("<body", '<body data-view="latest"', 1)
    page = page.replace("<head>", "<head><script>window.__LATEST=1</script>", 1)
    label = analysis_release.LABELS[language] if analysis_release.enabled() else None
    page = re.sub(r'(<header class="top".*?</header>)',
                  lambda m: m.group(1) + site_nav.nav(language, "latest", label), page, count=1, flags=re.S)
    from html import escape as _esc
    style = ('<style>body[data-view=latest] .layout{grid-template-columns:minmax(0,1fr);max-width:760px}'
             'body[data-view=latest] main,body[data-view=latest] aside>section:not([aria-labelledby=rH]){display:none!important}'
             'body[data-view=latest] #rH,body[data-view=latest] #rH+p,body[data-view=latest] nav.strip,body[data-view=latest] #more,body[data-view=latest] .more.acc{display:none!important}</style>')
    import track_record
    _trs = track_record.strings(language)
    head = (f'<h1 style="margin:0 0 4px;font-size:24px">{_esc(title)}</h1>'
            f'<p style="margin:0 0 12px;color:var(--mute)">{_esc(site_nav.LATEST_SUB[language])}</p>'
            f'<a href="{site_nav.prefix(language)}/accuracy" style="display:inline-flex;align-items:center;gap:8px;margin:0 0 14px;'
            f'padding:9px 14px;border-radius:999px;background:var(--accbg);color:var(--acc);font-weight:800;font-size:14px;text-decoration:none">'
            f'📊 {_esc(_trs["link"])} ›</a>')
    style = style.replace("</style>", "body[data-view=latest] #hsTop,body[data-view=latest] #hsDots{display:none!important}"
                          "body[data-view=latest] .hs{height:auto!important;overflow:visible}</style>")
    marker = re.search(r'<section class="card[^"]*" aria-labelledby="rH">', page)
    if marker:
        page = page[:marker.start()] + style + marker.group(0) + head + page[marker.end():]
    return Response(page, media_type="text/html", headers={"Cache-Control": "no-store"})


_TR_CACHE = {}


@app.get("/accuracy")
@app.get("/lang/{language}/accuracy")
def accuracy_page(language: str = "en", days: int | None = None):
    """The public track record of every prediction published before kick-off."""
    import site_nav, track_record
    if language == "ckb":
        language = "ku"
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    period = "30" if days == 30 else "all"
    key = (period,)
    hit = _TR_CACHE.get(key)
    if not hit or time.time() - hit[0] > 300:
        with closing(db()) as c:
            st = track_record.stats(c, now_utc(), 30 if period == "30" else None)
        _TR_CACHE[key] = hit = (time.time(), st)
    st = hit[1]
    data, _ = public_snapshot()
    teams, leagues = (data or {}).get("teams") or {}, (data or {}).get("leagues") or {}
    t = track_record.strings(language)
    base = site_nav.prefix(language) + "/accuracy"
    body = track_record.render(language, st, data, base, period,
                               lambda k, fb: (teams.get(str(k)) or [fb or k])[0],
                               lambda lid: (leagues.get(str(lid)) or {}).get("name") or str(lid),
                               lambda mid: seo.path(language, mid))
    desc = t["desc"]
    m = st["markets"].get("main")
    if m and m["pct"] is not None:
        desc = f'{t["main"]}: {m["pct"]}% ({m["hits"]}/{m["n"]}). ' + desc
    return analysis_release.page(language, t["title"], PUBLIC_URL + base, "<style>" + track_record.CSS + "</style>" + body,
                                 active="latest", auto_alternates=True, description=desc)


@app.get("/api/match-center/{match_id}/power")
def match_power(match_id: str, language: str = "en", authorization: str = Header(None)):
    import match_center

    if not free_mode() and not me(user_from(authorization))["premium"]:
        raise HTTPException(402, "premium required")
    if language not in seo.LANGUAGES:
        raise HTTPException(404)
    data, _ = public_snapshot()
    match = seo.fixtures(data).get(match_id)
    if not match:
        raise HTTPException(404)
    return Response(match_center.power(data, match, language), media_type="text/html",
                    headers={"Cache-Control": "private, no-store", "X-Robots-Tag": "noindex"})


@app.get("/league/{league_id}")
@app.get("/lang/{language}/league/{league_id}")
def league_page(request: Request, league_id: str, language: str = "en"):
    if language == "ckb":
        language = "ku"
    if language not in seo.LANGUAGES or not league_seo.LEAGUE_ID.fullmatch(league_id):
        raise HTTPException(404)
    canonical = league_seo.path(language, league_id)
    data, _ = public_snapshot()
    if data is None:
        raise HTTPException(503, headers={"Retry-After": "60"})
    matches = league_seo.grouped(data).get(league_id)
    if not matches:
        raise HTTPException(404)
    if request.url.path != canonical:
        return RedirectResponse(canonical, status_code=308)
    import site_nav
    page = league_seo.render(PUBLIC_URL, data, language, league_id, matches)
    label = analysis_release.LABELS[language] if analysis_release.enabled() else None
    home = seo.path(language, None)
    bar = (f'<header class="top"><div class="w"><a class="brand" href="{home}"><img src="/brand/yalla90-sm.webp" alt="YALLA90" '
           f'width="103" height="30"></a></div></header>' + site_nav.nav(language, "", label))
    page = re.sub(r'(<body[^>]*>)', lambda m: m.group(1) + bar, page, count=1)
    return Response(page, media_type="text/html", headers={"Cache-Control": "no-cache"})


@app.get("/legal/{page}")
@app.get("/lang/{language}/legal/{page}")
def legal_page(request: Request, page: str, language: str = "en", v: str | None = None):
    if language == "ckb":
        language = "ku"
    if language not in legal.COPY or page not in legal.PAGES:
        raise HTTPException(404)
    canonical = legal.url(language, page)
    if request.url.path != canonical:
        suffix = "?" + request.url.query if v else ""
        return RedirectResponse(canonical + suffix, status_code=308)
    with closing(db()) as c:
        published = legal.publication(c, v)
        current = legal.publication(c) if v else None
    if v and published is None:
        raise HTTPException(404)
    if v and current and current.get("version") == published.get("version"):
        # The current version has one address: no indexable duplicates (and no noindex pages in Search Console)
        return RedirectResponse(canonical, status_code=301)
    headers = {"Cache-Control": "no-cache"}
    if v or published is None:
        headers["X-Robots-Tag"] = "noindex"
    return Response(seo.render_legal(PUBLIC_URL, language, page, published), media_type="text/html", headers=headers)


@app.get("/apple-touch-icon.png", include_in_schema=False)
@app.get("/apple-touch-icon-precomposed.png", include_in_schema=False)
@app.get("/apple-touch-icon-{size}.png", include_in_schema=False)
def apple_touch_icon(size: str = ""):
    return FileResponse(Path(HERE) / "pwa" / "apple-touch-icon.png", media_type="image/png", headers={"Cache-Control": "public, max-age=604800"})


@app.get("/favicon.ico", include_in_schema=False)
def seo_favicon():
    return FileResponse(Path(HERE) / "pwa" / "favicon.ico", media_type="image/x-icon", headers={"Cache-Control": "public, max-age=604800"})


@app.get("/favicon.svg", include_in_schema=False)
def seo_favicon_svg():
    """Older links: the same round YALLA90 logo, embedded."""
    import base64
    png = base64.b64encode((Path(HERE) / "pwa" / "favicon-192.png").read_bytes()).decode()
    return Response(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 192 192"><image width="192" height="192" href="data:image/png;base64,{png}"/></svg>',
                    media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=604800"})


from corporate.web import install as install_corporate

corporate_worker = install_corporate(
    app, authenticate=admin_from, owner_email=lambda:ADMIN_EMAIL, secret=lambda:SECRET_KEY,
    account_path=lambda:DB_PATH, origin=lambda:PUBLIC_URL, health_root=lambda:Path(DB_PATH).parent,
)

analysis_release.install(app, db, public_snapshot, now_utc, lambda:PUBLIC_URL)

import pwa as _pwa
_pwa.install(app, lambda: DB_PATH, PUBLIC_URL, seo.LANGUAGES)


def _analysis_premium(authorization):
    try:
        return free_mode() or (bool(authorization) and me(user_from(authorization))["premium"])
    except HTTPException:
        return False


import auto_analysis, site_nav as _site_nav


def _analysis_media(fixture):
    try:
        with closing(db()) as c:
            row = c.execute("SELECT url FROM analysis_media WHERE fixture=?", (str(fixture),)).fetchone()
        return row[0] if row else None
    except sqlite3.Error:
        return None


auto_analysis.MEDIA = _analysis_media
def _feature_bg():
    import card_backgrounds
    name = card_backgrounds._state(Path(DB_PATH).parent).get("analysis")
    return f"/card-bg/{name}" if name else None


def _transfer_items(language):
    import transfers
    with closing(db()) as c:
        rows = transfers.fill_logos(transfers.stories(c, limit=12), public_snapshot()[0] or {})
    out = []
    for s in rows:
        from html import escape
        logo = lambda u: (f'<img src="{escape(u, quote=True)}" alt="" loading="lazy" referrerpolicy="no-referrer">'
                          if u and str(u).startswith("https://") else "")
        out.append({"title": transfers.text(s, language).get("headline") or s.get("player") or "",
                    "sub": (s.get("updated") or "")[:10], "href": transfers.path(language, s),
                    "crests": [logo(s.get("from_logo")), logo(s.get("to_logo"))]})
    return out


_ENGINE_PREMIUM = auto_analysis.premium_loader(PREMIUM_FILE)


def _engine_cap(c):
    try:
        row = c.execute("SELECT value FROM settings WHERE key='analysis_cap'").fetchone()
        return max(5, min(50, int(row[0]))) if row else analysis_engine.DEFAULT_CAP
    except (sqlite3.Error, ValueError, TypeError):
        return analysis_engine.DEFAULT_CAP


def _engine_ready(data):
    """Refresh the engine's measured signals (page views, Search Console, pick accuracy) at most every 30 minutes."""
    st = analysis_engine._STATE
    if not st.get("signals") or time.time() - st.get("at", 0) > 1800:
        with closing(db()) as c:
            st["cap"] = _engine_cap(c)
            analysis_engine.refresh(c, data, now_utc())
    return st.get("cap") or analysis_engine.DEFAULT_CAP


def _analysis_planner(data):
    premium = _ENGINE_PREMIUM()
    if not premium or not data:
        return {}
    cap = _engine_ready(data)
    return analysis_engine.picks_by_day(analysis_engine.cached_plan(data, premium, now_utc(), cap))


import analysis_engine
auto_analysis.PLANNER = _analysis_planner
auto_analysis.FEATURE_BG = _feature_bg
auto_analysis.TRANSFERS = _transfer_items
analysis_release.AUTO_INDEX = auto_analysis.install(
    app, analysis_release.page, _site_nav.prefix, public_snapshot, auto_analysis.premium_loader(PREMIUM_FILE),
    _analysis_premium, lambda: PUBLIC_URL, analysis_release.enabled, now_utc)
community.install(app, db, user_from, admin_from, lambda user: free_mode() or me(user)["premium"], public_snapshot, now_utc)
import hashlib as _hashlib
import lang_pack as _lang_pack
_lang_pack.install()                     # German and Italian for every page


def _fan_source():
    src = (Path(HERE) / "fan.js").read_text(encoding="utf-8")
    cut = src.find("\n(() => {")
    return src if cut < 0 else src[:cut] + _lang_pack.js("fan-extra.js") + src[cut:]


FAN_JS = _fan_source()
ASSET_VERSION = _hashlib.sha256(FAN_JS.encode()).hexdigest()[:10]


@app.get("/brand/yalla90.png", include_in_schema=False)
def original_brand():
    return FileResponse(Path(HERE)/"corporate"/"creative_assets"/"yalla90-logo.png",media_type="image/png")


@app.get("/og-image.png", include_in_schema=False)
def public_og_image():
    return FileResponse(Path(DOCS)/"og-image.png",media_type="image/png")


@app.get("/api/admin/social-drafts")
def social_drafts(lang: str = "ku", authorization: str = Header(None)):
    """Captions prepared for the coming five daily analyses (first-comment link included). Review only."""
    admin_from(authorization)
    import auto_analysis
    data, _ = public_snapshot()
    premium = {}
    try:
        premium = auto_analysis.premium_loader(PREMIUM_FILE)()
    except Exception:
        pass
    return {"drafts": auto_analysis.social_drafts(data or {}, PUBLIC_URL, lang if lang in ("ku", "en", "ar") else "ku", premium)}


@app.get("/social/{name}", include_in_schema=False)
def social_media_file(name: str):
    """Generated YALLA90 result graphics fetched by Instagram/Facebook when publishing."""
    if not re.fullmatch(r"[a-z0-9-]{1,60}\.(jpg|mp4)", name):
        raise HTTPException(404)
    item = Path(DB_PATH).parent / "corporate-docs" / "social" / name
    if not item.is_file():
        item = Path(DOCS) / "social" / name
    if not item.is_file():
        raise HTTPException(404)
    return FileResponse(item, media_type="image/jpeg" if name.endswith(".jpg") else "video/mp4",
                        headers={"Cache-Control": "public, max-age=86400"})


LOGO_CACHE = Path(DB_PATH).parent / "logo-cache"
ASSET_MAX_AGE = "public, max-age=31536000, immutable"


@app.get("/logo/{kind}/{ident}.webp", include_in_schema=False)
def small_logo(kind: str, ident: str):
    """API-Football crests re-encoded once as small WebP (128 px) and cached for a year.

    The originals are 150 px PNGs with a short CDN cache; on a phone this was most of the page weight."""
    if kind not in ("teams", "leagues") or not ident.isdecimal() or len(ident) > 9:
        raise HTTPException(404)
    target = _make_logo(kind, ident)
    if target is None:
        return RedirectResponse(f"https://media.api-sports.io/football/{kind}/{ident}.png", status_code=302,
                                headers={"Cache-Control": "public, max-age=3600"})
    return FileResponse(target, media_type="image/webp", headers={"Cache-Control": ASSET_MAX_AGE})


def _make_logo(kind, ident):
    target = LOGO_CACHE / kind / f"{ident}.webp"
    if not target.is_file():
        source = f"https://media.api-sports.io/football/{kind}/{ident}.png"
        try:
            from PIL import Image
            import io as _io
            req = urllib.request.Request(source, headers={"User-Agent": "YALLA90/1.0"})
            with urllib.request.urlopen(req, timeout=6) as r:
                raw = r.read(2_000_000)
            img = Image.open(_io.BytesIO(raw)).convert("RGBA")
            img.thumbnail((128, 128), Image.LANCZOS)
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_suffix(".tmp")
            img.save(tmp, "WEBP", quality=82, method=6)
            tmp.replace(target)
        except Exception:
            return None
    return target


def _warm_logos():
    """Prepare every crest shown on the site once, slowly, so first visitors never wait for the conversion."""
    time.sleep(60)
    try:
        data, _ = public_snapshot()
        urls = [v[4] for v in (data or {}).get("teams", {}).values() if isinstance(v, list) and len(v) > 4 and v[4]]
        urls += [v.get("logo") for v in (data or {}).get("leagues", {}).values() if isinstance(v, dict) and v.get("logo")]
        for url in urls:
            m = league_seo.LOGO.match(str(url))
            if m and not (LOGO_CACHE / m.group(1) / f"{m.group(2)}.webp").is_file():
                _make_logo(m.group(1), m.group(2))
                time.sleep(0.3)
    except Exception:
        pass


@app.get("/brand/yalla90-sm.webp", include_in_schema=False)
def small_brand():
    """Header logo at 2x its display size (206x60) instead of the 800 px original."""
    target = LOGO_CACHE / "brand-206.webp"
    if not target.is_file():
        from PIL import Image
        img = Image.open(Path(HERE)/"corporate"/"creative_assets"/"yalla90-logo.png").convert("RGBA")
        img.thumbnail((206, 60), Image.LANCZOS)
        target.parent.mkdir(parents=True, exist_ok=True)
        img.save(target, "WEBP", quality=90, method=6)
    return FileResponse(target, media_type="image/webp", headers={"Cache-Control": "public, max-age=604800"})


@app.get("/assets/ceo-chat.js", include_in_schema=False)
def ceo_chat_asset():
    return FileResponse(Path(HERE)/"ceo_chat.js", media_type="text/javascript")


@app.get("/assets/managers.js", include_in_schema=False)
def managers_asset():
    return FileResponse(Path(HERE)/"managers.js", media_type="text/javascript")


@app.get("/api/admin/telegram")
def admin_telegram(authorization: str = Header(None)):
    """Telegram channel and Mini App numbers (real totals only)."""
    admin_from(authorization)
    import tg_stats
    with closing(db()) as c, c:
        c.execute("CREATE TABLE IF NOT EXISTS tg_posts(key TEXT PRIMARY KEY, sent TEXT NOT NULL, kind TEXT, message_id INTEGER)")
        try:
            import tgapp
            tgapp.ensure_notify(c)
        except Exception:
            pass
        out = tg_stats.summary(c, now_utc())
        import telegram_channel
        out["stopped"] = telegram_channel.stopped(c)
        import owner_report
        st = owner_report._state(c)
        out["owner_report"] = {"linked": bool(owner_report.owner_chat(c, ADMIN_EMAIL)), "sent": st.get("sent"),
                               "error": st.get("error"), "bot": bool(os.environ.get("TELEGRAM_CHANNEL_BOT_TOKEN"))}
    out["channel_configured"] = bool(os.environ.get("TELEGRAM_CHANNEL_ID"))
    return JSONResponse(out, headers={"Cache-Control": "no-store"})


@app.get("/assets/telegram-admin.js", include_in_schema=False)
def telegram_admin_asset():
    return FileResponse(Path(HERE)/"telegram_admin.js", media_type="text/javascript")


@app.get("/assets/blog-admin.js", include_in_schema=False)
def blog_admin_asset():
    return FileResponse(Path(HERE)/"blog_admin.js", media_type="text/javascript")


@app.get("/assets/links-admin.js", include_in_schema=False)
def links_admin_asset():
    return FileResponse(Path(HERE)/"links_admin.js", media_type="text/javascript")


@app.get("/assets/analysis-engine-admin.js", include_in_schema=False)
def analysis_engine_admin_asset():
    return FileResponse(Path(HERE)/"analysis_engine_admin.js", media_type="text/javascript")


@app.get("/assets/revenue-admin.js", include_in_schema=False)
def revenue_admin_asset():
    return FileResponse(Path(HERE)/"revenue_admin.js", media_type="text/javascript")


@app.get("/assets/growth.js", include_in_schema=False)
def growth_asset():
    return FileResponse(Path(HERE)/"growth.js", media_type="text/javascript")


@app.get("/assets/approvals.js", include_in_schema=False)
def approvals_asset():
    return FileResponse(Path(HERE)/"approvals.js",media_type="text/javascript")


@app.get("/assets/analysis-media.js", include_in_schema=False)
def analysis_media_asset():
    return FileResponse(Path(HERE)/"analysis_media.js",media_type="text/javascript")


INSTAGRAM_POST = re.compile(r"https://www\.instagram\.com/(?:[A-Za-z0-9_.]{1,30}/)?(p|reel)/([A-Za-z0-9_-]{5,40})/?")


@app.get("/api/admin/analysis-media")
def analysis_media_list(authorization: str = Header(None)):
    """The coming days' analysed fixtures with their Instagram post (official embed)."""
    admin_from(authorization)
    import auto_analysis
    data, _ = public_snapshot()
    data = data or {}
    rows = {str(m["id"]): m for m in data.get("matches", [])}
    teams = data.get("teams") or {}
    name = lambda k: ((teams.get(str(k)) or [str(k)])[0])
    with closing(db()) as c:
        media = dict(c.execute("SELECT fixture,url FROM analysis_media").fetchall())
    free = auto_analysis.free_ids(data)
    out = []
    for day, ids in sorted(auto_analysis.daily_picks(data).items()):
        for i in ids:
            m = rows[i]
            if m["kickoff"] < iso(now_utc() - dt.timedelta(hours=3)):
                continue
            out.append({"fixture": i, "match": f'{name(m["hk"])} – {name(m["ak"])}', "kickoff": m["kickoff"],
                        "free": i in free, "url": media.get(i, "")})
    return {"fixtures": out}


@app.put("/api/admin/analysis-media/{fixture}")
async def analysis_media_save(fixture: str, request: Request, authorization: str = Header(None)):
    u = admin_from(authorization)
    if not re.fullmatch(r"[0-9]{1,20}", fixture):
        raise HTTPException(404)
    url = str((await request.json()).get("url") or "").strip()
    with closing(db()) as c, c:
        if not url:
            c.execute("DELETE FROM analysis_media WHERE fixture=?", (fixture,))
            return {"saved": True, "url": ""}
        m = INSTAGRAM_POST.fullmatch(url.split("?")[0])
        if not m:
            raise HTTPException(400, "Use the link of an Instagram post or reel, e.g. https://www.instagram.com/p/XXXX/")
        clean = f"https://www.instagram.com/{m.group(1)}/{m.group(2)}/"
        c.execute("INSERT OR REPLACE INTO analysis_media VALUES(?,?,?,?)", (fixture, clean, u["id"], iso(now_utc())))
    return {"saved": True, "url": clean}


@app.get("/assets/moderation.js", include_in_schema=False)
def moderation_asset():
    if not community.release_enabled():
        raise HTTPException(404)
    return FileResponse(Path(HERE)/"moderation.js",media_type="text/javascript")


@app.get("/assets/fan.js", include_in_schema=False)
def fan_asset(v: str = ""):
    return Response(FAN_JS, media_type="text/javascript",
                    headers={"Cache-Control": ASSET_MAX_AGE if v == ASSET_VERSION else "no-cache"})


# --------------------------------------------------------------- admin commands
if __name__ == "__main__":
    init_db()
    if len(sys.argv) >= 4 and sys.argv[1] == "grant":
        with closing(db()) as c, c:
            u = c.execute("SELECT * FROM users WHERE email=?", (sys.argv[2].lower(),)).fetchone()
            if not u:
                sys.exit("no such user")
            start = max(now_utc(), parse(u["premium_until"]) or now_utc())
            c.execute("UPDATE users SET premium_until=? WHERE id=?", (iso(start + dt.timedelta(days=int(sys.argv[3]))), u["id"]))
        print("ok")
    elif len(sys.argv) == 3 and sys.argv[1] == "create-admin":
        from getpass import getpass

        email = sys.argv[2].lower().strip()
        if not EMAIL.fullmatch(email) or len(email) > 200:
            sys.exit("invalid email")
        password = getpass("Password: ")
        if not 12 <= len(password) <= 200 or getpass("Confirm password: ") != password:
            sys.exit("password must be 12–200 characters and match confirmation")
        try:
            with closing(db()) as c, c:
                c.execute("INSERT INTO users(email,pw,created,is_admin) VALUES(?,?,?,1)",
                          (email, hash_pw(password), iso(now_utc())))
        except sqlite3.IntegrityError:
            sys.exit("account already exists")
        print("ok")
    elif len(sys.argv) >= 3 and sys.argv[1] == "make-admin":
        with closing(db()) as c, c:
            n = c.execute("UPDATE users SET is_admin=1 WHERE email=?", (sys.argv[2].lower(),)).rowcount
        print("ok" if n else "no such user (create the account on the website first)")
    elif len(sys.argv) >= 2 and sys.argv[1] == "users":
        with closing(db()) as c:
            for u in c.execute("SELECT email, premium_until, created FROM users ORDER BY id"):
                print(u["email"], u["premium_until"] or "-", u["created"])
    elif len(sys.argv) >= 2 and sys.argv[1] == "build":
        build_now()
    else:
        print(__doc__)


@app.get("/{name}.txt", include_in_schema=False)
def indexnow_root_key(name: str):
    """IndexNow key file at the site root (registered last, so robots.txt and every other route win)."""
    import growth
    if not re.fullmatch(r"[0-9a-f]{32}", name):
        raise HTTPException(404)
    with closing(db()) as c, c:
        growth.ensure(c)
        key = growth.indexnow_key(c)
    if name != key:
        raise HTTPException(404)
    return Response(key, media_type="text/plain")
