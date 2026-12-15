"""Versioned legal copy and shared policy URL/consent conventions."""
import json
from pathlib import Path

VERSION = "1.0"
PAGES = ("terms", "privacy", "refunds", "disclaimer", "cookies", "contact")
COPY = json.loads(Path(__file__).with_name("legal-copy.json").read_text(encoding="utf-8"))


def url(language, page):
    language = "ku" if language == "ckb" else language
    prefix = "" if language == "en" else f"/lang/{language}"
    return f"{prefix}/legal/{page}"


def validate_consent(body, version=VERSION):
    """Return a canonical language tag only for explicit current-version acceptance."""
    if not isinstance(body, dict):
        return None
    consent = body.get("consent")
    if not isinstance(consent, dict) or consent.get("accepted") is not True or consent.get("version") != version:
        return None
    language = consent.get("language")
    if not isinstance(language, str) or language not in COPY:
        return None
    return "ckb" if language == "ku" else language

FIELDS = {
    "operator_type": 16, "operator_name": 160, "controller_name": 160,
    "address": 500, "country": 120, "support_email": 200,
    "registration": 120, "licenses": 500, "jurisdiction": 200, "effective_date": 10,
}
REQUIRED = {"operator_type", "operator_name", "controller_name", "address",
            "country", "support_email", "effective_date"}
INDIVIDUAL_REQUIRED = {"operator_type", "operator_name", "country", "support_email", "effective_date"}
DRAFT_KEY = "legal_settings_draft"


def settings(body, publish=False):
    from datetime import date
    import re

    if not isinstance(body, dict) or set(body) - FIELDS.keys():
        raise ValueError("Invalid legal settings.")
    fields = {}
    for key, limit in FIELDS.items():
        value = body.get(key, "")
        if not isinstance(value, str) or len(value) > limit or any(ord(c) < 32 and c != "\n" for c in value):
            raise ValueError(f"Invalid value for {key.replace('_', ' ')}.")
        fields[key] = value.strip()
    if fields["operator_type"] not in ("", "individual", "company"):
        raise ValueError("Choose Individual or Registered Company.")
    email = fields["support_email"]
    if email and not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=_~^\x60{|}\-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", email):
        raise ValueError("Enter a valid support email.")
    if fields["effective_date"]:
        try:
            effective = date.fromisoformat(fields["effective_date"])
            if effective.isoformat() != fields["effective_date"]:
                raise ValueError
        except ValueError:
            raise ValueError("Use YYYY-MM-DD for the effective date.") from None
    if publish:
        # An individual operator is identified by name, country and a support email; the data
        # controller is the same person unless a different name was supplied. A postal address is
        # published only when supplied. A registered company must give its address and registration.
        if fields["operator_type"] == "individual" and not fields["controller_name"]:
            fields["controller_name"] = fields["operator_name"]
        required = INDIVIDUAL_REQUIRED if fields["operator_type"] == "individual" else REQUIRED | {"registration"}
        missing = [key.replace("_", " ") for key in FIELDS if key in required and not fields[key]]
        if missing:
            raise ValueError("Complete: " + ", ".join(missing) + ".")
        # Allow the owner's local calendar day (up to UTC+14) for immediate publication.
        from datetime import datetime, timedelta, timezone
        if effective > (datetime.now(timezone.utc) + timedelta(hours=14)).date():
            raise ValueError("The effective date cannot be in the future for immediate publication.")
    return fields


def draft(conn):
    row = conn.execute("SELECT value FROM settings WHERE key=?", (DRAFT_KEY,)).fetchone()
    return json.loads(row[0]) if row else {"revision": 0, "fields": settings({})}


def publication(conn, version=None):
    if version:
        row = conn.execute("SELECT * FROM legal_publications WHERE version=?", (version,)).fetchone()
    else:
        row = conn.execute("SELECT * FROM legal_publications ORDER BY id DESC LIMIT 1").fetchone()
    if row is None:
        return None
    copy = json.loads(row["copy"])
    for extra in ("de", "it", "nl", "ja", "ko", "pl", "sv", "vi", "th", "no"):
        # languages added after this version was published show the binding English text until the owner republishes
        if extra not in copy and "en" in copy:
            copy[extra] = copy["en"]
    return {**dict(row), "fields": json.loads(row["fields"]), "copy": copy}


def needs_renewal(conn, user, current):
    if not current or not current["renewal_floor"]:
        return False
    floor = current["renewal_floor"]
    registration = conn.execute("SELECT id FROM legal_publications WHERE version=?", (user["consent_version"],)).fetchone()
    if registration and registration[0] >= floor:
        return False
    return not conn.execute(
        "SELECT 1 FROM legal_renewals WHERE user_id=? AND account_created=? AND publication_id>=?",
        (user["id"], user["created"], floor),
    ).fetchone()
