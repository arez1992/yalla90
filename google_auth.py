"""Sign in with Google (Google Identity Services ID tokens).

Active only when the owner sets GOOGLE_CLIENT_ID (a public OAuth *client ID*, no secret is needed).
The ID token is checked with Google's tokeninfo endpoint: audience, issuer, expiry and a verified e-mail.
"""
import json
import os
import time
import urllib.parse
import urllib.request

ISSUERS = {"accounts.google.com", "https://accounts.google.com"}
TOKENINFO = "https://oauth2.googleapis.com/tokeninfo?id_token="


def client_id():
    return os.environ.get("GOOGLE_CLIENT_ID", "").strip()


def _fetch(credential):
    url = TOKENINFO + urllib.parse.quote(credential, safe="")
    with urllib.request.urlopen(url, timeout=8) as r:
        return json.loads(r.read(65536).decode())


def verify(credential, fetch=None, now=None):
    """Return the verified, lower-cased e-mail address, or None."""
    cid = client_id()
    if not cid or not isinstance(credential, str) or not 20 < len(credential) < 4096:
        return None
    try:
        claims = (fetch or _fetch)(credential)
    except Exception:
        return None
    if not isinstance(claims, dict):
        return None
    try:
        exp = int(claims.get("exp", 0))
    except (TypeError, ValueError):
        return None
    if claims.get("aud") != cid or claims.get("iss") not in ISSUERS or exp < (now or time.time()):
        return None
    if str(claims.get("email_verified", "")).lower() != "true":
        return None
    email = str(claims.get("email", "")).strip().lower()
    return email if "@" in email and len(email) <= 200 else None
