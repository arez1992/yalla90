"""Visitor country from the IP address, looked up locally (no outside service sees your visitors).

Uses the free DB-IP "IP to Country Lite" database (CC BY 4.0, attribution: https://db-ip.com),
downloaded once a month into private/geo/. Only the 2-letter country code is ever stored, never the IP.
"""
import datetime as dt, gzip, os, re, shutil, sys, threading, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(os.environ.get("GEO_DIR", os.path.join(HERE, "private", "geo")))
PATH = os.path.join(DIR, "country.mmdb")
_reader, _lock, _busy = None, threading.Lock(), threading.Lock()


def _open():
    global _reader
    try:
        import maxminddb
        r = maxminddb.open_database(PATH)
        with _lock:
            old, _reader = _reader, r
        if old:
            old.close()
    except Exception as e:
        print(f"geo: cannot open database: {e}", file=sys.stderr)


def _download():
    os.makedirs(DIR, exist_ok=True)
    today = dt.date.today()
    for back in (0, 1):  # this month's file, or last month's if this one is not out yet
        y, m = today.year, today.month - back
        if m == 0:
            y, m = y - 1, 12
        url = f"https://download.db-ip.com/free/dbip-country-lite-{y}-{m:02d}.mmdb.gz"
        gz, tmp = PATH + ".gz.tmp", PATH + ".tmp"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "football-predictions/1.0"})
            with urllib.request.urlopen(req, timeout=120) as r, open(gz, "wb") as f:
                shutil.copyfileobj(r, f)
            with gzip.open(gz, "rb") as src, open(tmp, "wb") as dst:
                shutil.copyfileobj(src, dst)
            os.replace(tmp, PATH)
            os.remove(gz)
            print(f"geo: downloaded {url}")
            return True
        except Exception as e:
            print(f"geo: {url}: {e}", file=sys.stderr)
            for p in (gz, tmp):
                if os.path.exists(p):
                    os.remove(p)
    return False


def ensure():
    """Download the database if it is missing or older than 35 days (runs in the background)."""
    if not _busy.acquire(blocking=False):
        return
    try:
        fresh = os.path.exists(PATH) and time.time() - os.path.getmtime(PATH) < 35 * 86400
        if not fresh:
            _download()
        if os.path.exists(PATH) and (_reader is None or not fresh):
            _open()
    finally:
        _busy.release()


def country(ip):
    """2-letter country code for an IP address, or None."""
    if not ip or _reader is None:
        return None
    try:
        with _lock:
            rec = _reader.get(ip)
        c = (rec or {}).get("country") or {}
        code = c.get("iso_code") if isinstance(c, dict) else None
        return code.upper() if code and re.fullmatch(r"[A-Za-z]{2}", code) else None
    except Exception:
        return None


def from_language(accept_language):
    """Fallback: the region in the browser language, e.g. 'ar-IQ' -> 'IQ'."""
    m = re.match(r"\s*[a-zA-Z]{2,3}[-_]([a-zA-Z]{2})\b", accept_language or "")
    return m.group(1).upper() if m else None
