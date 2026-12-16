"""Reader-friendly AdSense placements.

Rules (owner request: earn well without driving visitors away):
  * never in the hero / first screen, never next to buttons (login, Premium, predictions), never in admin, legal,
    profile, quiz questions or payment screens; Premium members see no ads at all;
  * at most MAX_PER_PAGE manual units per page, each one after real content (after the 2nd paragraph of an article,
    between content sections, or at the end before "keep exploring");
  * every unit reserves its height (no layout jump) and loads only when the reader scrolls near it;
  * every unit is labelled "Advertisement" in the page language (AdSense labelling rules);
  * a placement is rendered only when the owner has entered the AdSense ad-unit ID for it — otherwise nothing is shown
    and AdSense Auto ads (if switched on in AdSense) decide alone.
"""
from html import escape

CLIENT = "ca-pub-4912994256904634"
MAX_PER_PAGE = 3
UNITS = {        # setting key -> (format attributes, reserved min height)
    "article": ('data-ad-layout="in-article" data-ad-format="fluid"', 250),
    "display": ('data-ad-format="auto" data-full-width-responsive="true"', 280),
    "multiplex": ('data-ad-format="autorelaxed"', 300),
}
PLACEMENTS = {   # where on the site -> unit type (owner can switch each off)
    "news_article": "article", "transfer_article": "article", "match_analysis": "article",
    "analysis_center": "display", "club_page": "display", "end_of_page": "multiplex",
}
LABEL = {"en": "Advertisement", "ku": "ڕیکلام", "ar": "إعلان", "es": "Publicidad", "pt": "Publicidade", "fr": "Publicité",
         "tr": "Reklam", "fa": "تبلیغ", "id": "Iklan", "hi": "विज्ञापन", "de": "Anzeige", "it": "Pubblicità", "nl": "Advertentie",
         "ja": "広告", "ko": "광고", "pl": "Reklama", "sv": "Annons", "no": "Annonse", "vi": "Quảng cáo", "th": "โฆษณา"}
CONFIG = {"slots": {}, "off": set()}       # filled by the server from settings


def load(c):
    slots, off = {}, set()
    try:
        for k, v in c.execute("SELECT key, value FROM settings WHERE key LIKE 'ads_%'"):
            if k.startswith("ads_slot_") and v.strip().isdigit():
                slots[k[9:]] = v.strip()
            elif k == "ads_off":
                off = {x for x in v.split(",") if x in PLACEMENTS}
    except Exception:
        pass
    CONFIG.update(slots=slots, off=off)
    return CONFIG


def save(c, body):
    for unit in UNITS:
        v = str(body.get("slot_" + unit, "") or "").strip()
        if v and not (v.isdigit() and 6 <= len(v) <= 14):
            raise ValueError("ad unit ID must be the number from AdSense")
        c.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", ("ads_slot_" + unit, v))
    off = [p for p in (body.get("off") or []) if p in PLACEMENTS]
    c.execute("INSERT INTO settings(key,value) VALUES('ads_off',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (",".join(off),))
    return load(c)


# Google Publisher Policies do not allow ad code on pages whose main language AdSense does not support
# (support.google.com/adsense/answer/9727). Kurdish (Sorani) and Persian are not supported: no ad code there.
NO_ADS_LANGS = {"ku", "ckb", "fa"}


def allowed(lang):
    return lang not in NO_ADS_LANGS


def unit(placement, lang):
    """One labelled, lazy, height-reserved unit — or nothing when not configured, switched off, or the language
    is not supported by AdSense."""
    if not allowed(lang):
        return ""
    kind = PLACEMENTS.get(placement)
    slot = CONFIG["slots"].get(kind) if kind else None
    if not slot or placement in CONFIG["off"]:
        return ""
    attrs, h = UNITS[kind]
    return (f'<aside class="y90-ad" data-place="{placement}" style="min-height:{h + 22}px">'
            f'<small>{escape(LABEL.get(lang, LABEL["en"]))}</small>'
            f'<ins class="adsbygoogle" style="display:block" data-ad-client="{CLIENT}" data-ad-slot="{escape(slot)}" {attrs}></ins></aside>')


CSS = (".y90-ad{margin:18px 0;padding:8px 0 4px;border-top:1px solid var(--line);border-bottom:1px solid var(--line);text-align:center;"
       "contain:layout}.y90-ad small{display:block;color:var(--mute);font-size:10.5px;letter-spacing:.06em;text-transform:uppercase;margin-bottom:6px}"
       ".y90-ad.gone{display:none}")
# Push each unit only when it comes near the screen; remove all units for Premium members or when ads are off.
SCRIPT = ("<script>(()=>{if(window.__y90ad)return;window.__y90ad=1;const run=()=>{const A=[...document.querySelectorAll('.y90-ad')].slice(0," + str(MAX_PER_PAGE) + ");"
          "document.querySelectorAll('.y90-ad').forEach((a,i)=>{if(i>=" + str(MAX_PER_PAGE) + ")a.remove()});let prem=0;try{prem=localStorage.getItem('kp_prem')==='1'}catch(e){}"
          "if(!window.ADS_LIVE||prem){A.forEach(a=>a.remove());return}const push=a=>{if(a.dataset.on)return;a.dataset.on=1;try{(window.adsbygoogle=window.adsbygoogle||[]).push({})}catch(e){}};"
          "if(!('IntersectionObserver'in window)){A.forEach(push);return}const io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){push(e.target);io.unobserve(e.target)}}),{rootMargin:'400px 0px'});"
          "A.forEach(a=>io.observe(a))};document.readyState==='loading'?document.addEventListener('DOMContentLoaded',run):run()})()</script>")


def assets():
    return f"<style>{CSS}</style>{SCRIPT}"


def status():
    return {"slots": dict(CONFIG["slots"]), "off": sorted(CONFIG["off"]), "placements": PLACEMENTS, "units": list(UNITS),
            "max_per_page": MAX_PER_PAGE}
