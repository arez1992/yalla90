"""Premium lock card shared by the deep parts of Explore sections (server decides; the client only shows the card)."""
import json
from html import escape
from pathlib import Path

_PACK = json.loads((Path(__file__).parent / "langpacks" / "premium.json").read_text(encoding="utf-8"))
ITEMS = ("i1", "i2", "i5", "i3", "i4")


def tr(lang, key, **kw):
    s = (_PACK.get(lang) or {}).get(key) or _PACK["en"][key]
    return s.format(**kw) if kw else s


def home(lang):
    return "" if lang == "en" else "/lang/" + lang


def lock(lang, what, extra=""):
    """A gold card that opens the plans on the home page (#premium)."""
    return (f'<section class="y90-pm" style="border:1px solid #f2c14e66;background:linear-gradient(135deg,#f2c14e1f,transparent);'
            f'border-radius:16px;padding:18px;margin:12px 0;text-align:center">'
            f'<span style="display:inline-block;background:#f2c14e;color:#1a1406;font-weight:800;font-size:12px;border-radius:999px;padding:3px 10px">'
            f'★ {escape(tr(lang, "badge"))}</span>'
            + (f'<p style="margin:10px 0 0;font-weight:700">{escape(extra)}</p>' if extra else "")
            + f'<h3 style="margin:10px 0 6px;font-size:18px">{escape(tr(lang, "title"))}</h3>'
            f'<p style="margin:0 auto 12px;max-width:520px;color:var(--mute,#888);font-size:14px">{escape(tr(lang, what))}</p>'
            f'<a href="{escape(home(lang))}/#premium" style="display:inline-block;background:#f2c14e;color:#1a1406;font-weight:800;'
            f'text-decoration:none;border-radius:12px;padding:11px 20px">★ {escape(tr(lang, "btn"))}</a></section>')


def labels(lang):
    keys = ("badge", "btn", "prof_free", "prof_body", "prof_active", "prof_manage")
    return {**{k: tr(lang, k) for k in keys}, "items": [tr(lang, k) for k in ITEMS]}
