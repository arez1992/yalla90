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


def validate_consent(body):
    """Return a canonical language tag only for explicit current-version acceptance."""
    if not isinstance(body, dict):
        return None
    consent = body.get("consent")
    if not isinstance(consent, dict) or consent.get("accepted") is not True or consent.get("version") != VERSION:
        return None
    language = consent.get("language")
    if not isinstance(language, str) or language not in COPY:
        return None
    return "ckb" if language == "ku" else language
