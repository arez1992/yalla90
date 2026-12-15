"""Extra languages (de, it, nl, ja, ko, pl, sv, vi, th, no) for every page of the site.

Each module keeps its copy in dicts keyed by language ("en", "ar", ...). Instead of editing dozens of tables by hand,
this installer walks those dicts once at start-up and adds "de" and "it" by translating the English entry with the
reviewed language packs in langpacks/{lang}-pack.json (English source -> translation, placeholders checked).
Anything not in a pack stays in English, so a page never breaks."""
import json
from pathlib import Path

EXTRA = ("de", "it", "nl", "ja", "ko", "pl", "sv", "vi", "th", "no")
HERE = Path(__file__).with_name("langpacks")
MODULES = ("seo", "site_nav", "analysis_release", "league_seo", "match_center", "news", "club_pages", "round_reports",
           "home_slides", "webpush", "pwa", "intel_text", "auto_analysis", "analysis_v2", "analysis_players", "share_card",
           "analysis_card", "transfers", "intel", "i18n_match", "legal")
SKIP = {("market_intel", "LANG_KU"), ("seo_assist", "LANG_NAMES")}
BASE = {"en", "ar", "ku", "es", "pt", "fr", "tr", "fa", "id", "hi"}
_PACKS = {}
_DONE = []


def pack(lang):
    if lang not in _PACKS:
        try:
            _PACKS[lang] = json.loads((HERE / f"{lang}-pack.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _PACKS[lang] = {}
    return _PACKS[lang]


def tr(value, lang):
    if isinstance(value, str):
        return pack(lang).get(value, value)
    if isinstance(value, tuple):
        return tuple(tr(v, lang) for v in value)
    if isinstance(value, list):
        return [tr(v, lang) for v in value]
    if isinstance(value, dict):
        return {k: tr(v, lang) for k, v in value.items()}
    return value


def _walk(obj, seen, out):
    if id(obj) in seen:
        return
    seen.add(id(obj))
    if isinstance(obj, dict):
        keys = {k for k in obj if isinstance(k, str)}
        if {"en", "fr", "es"} <= keys and len(keys & BASE) >= 8:
            out.append(obj)
            return
        for v in list(obj.values()):
            if isinstance(v, (dict, list, tuple)):
                _walk(v, seen, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            if isinstance(v, (dict, list, tuple)):
                _walk(v, seen, out)


def install():
    """Add every extra language to every language table of the site (idempotent)."""
    if _DONE:
        return
    import importlib
    for name in MODULES:
        try:
            mod = importlib.import_module(name)
        except Exception:
            continue
        found, seen = [], set()
        for attr, value in list(vars(mod).items()):
            if attr.startswith("__") or (name, attr) in SKIP or not isinstance(value, (dict, list, tuple)):
                continue
            _walk(value, seen, found)
        for table in found:
            for lang in EXTRA:
                if lang not in table:
                    table[lang] = tr(table["en"], lang)
    # tables whose values are not English text
    try:
        import market_intel
        market_intel.LANG_KU.update({"de": "ئەڵمانی", "it": "ئیتاڵی", "nl": "هۆڵەندی", "ja": "ژاپۆنی", "ko": "کۆری", "pl": "پۆڵەندی", "sv": "سویدی", "vi": "ڤێتنامی", "th": "تایلەندی", "no": "نەرویجی"})
    except Exception:
        pass
    try:
        import seo_assist
        seo_assist.LANG_NAMES.update({"de": "German", "it": "Italian", "nl": "Dutch", "ja": "Japanese", "ko": "Korean", "pl": "Polish", "sv": "Swedish", "vi": "Vietnamese", "th": "Thai", "no": "Norwegian"})
    except Exception:
        pass
    try:
        import site_nav
        site_nav.HOME.update({"de": "Start", "it": "Home", "nl": "Start", "ja": "ホーム", "ko": "홈", "pl": "Start", "sv": "Start", "vi": "Trang chủ", "th": "หน้าแรก", "no": "Forside"})
    except Exception:
        pass
    _DONE.append(True)


def js(name):
    """The generated browser copy (i18n-extra.js / fan-extra.js)."""
    try:
        return (HERE / name).read_text(encoding="utf-8")
    except OSError:
        return ""
