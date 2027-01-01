"""Football History: finals, champions, Ballon d'Or winners, On This Day and a timeline.

All data is a small static file (history_data.json, ~22 KB) taken from Wikipedia's lists, so the section
costs no API calls, no database storage and renders from memory. Nothing is invented: a value we do not
hold is not shown."""
import datetime as dt
import json
from collections import Counter
from html import escape
from pathlib import Path

HERE = Path(__file__).parent
DATA = json.loads((HERE / "history_data.json").read_text(encoding="utf-8"))
COPY = json.loads((HERE / "langpacks" / "history.json").read_text(encoding="utf-8"))
COUNTRY = json.loads((HERE / "country-names.json").read_text(encoding="utf-8"))
NAMES = {"world-cup": "FIFA World Cup", "euro": "UEFA EURO", "champions-league": "UEFA Champions League",
         "premier-league": "Premier League", "ballon-dor": "Ballon d'Or"}
ICONS = {"world-cup": "🏆", "euro": "🇪🇺", "champions-league": "⭐", "premier-league": "🦁", "ballon-dor": "🥇"}
SLUGS = tuple(NAMES)


def tr(lang, key, **kw):
    pack = COPY.get("ku" if lang == "ckb" else lang) or COPY["en"]
    text = pack.get(key) or COPY["en"][key]
    for k, v in kw.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def prefix(lang):
    return "" if lang == "en" else f"/lang/{lang}"


def path(lang, slug=None):
    return prefix(lang) + "/history" + (f"/{slug}" if slug else "")


def flag(name):
    code = DATA["nations"].get(name)
    if not code:
        return ""
    if code.startswith("GB-"):
        sub = code[3:].lower()
        return "\U0001F3F4" + "".join(chr(0xE0000 + ord(c)) for c in "gb" + sub) + "\U000E007F"
    return "".join(chr(0x1F1E6 + ord(c) - 65) for c in code)


def nation(lang, name):
    code = DATA["nations"].get(name)
    local = (COUNTRY.get("ku" if lang == "ckb" else lang) or {}).get(code) if code and len(code) == 2 else None
    return local or name


def team(lang, comp, name):
    if comp in ("world-cup", "euro"):
        f = flag(name)
        return (f + " " if f else "") + nation(lang, name)
    return name


def finals(slug):
    return DATA["comps"][slug]["finals"] if slug in DATA["comps"] else []


def most_titles(slug):
    if slug == "ballon-dor":
        return Counter(b["name"] for b in DATA["ballon-dor"]).most_common()
    merge = {"West Germany": "Germany"} if slug in ("world-cup", "euro") else {}   # FIFA/UEFA count them as one record
    return Counter(merge.get(f["winner"], f["winner"]) for f in finals(slug)).most_common()


def note(lang, f):
    n = (f.get("note") or "").strip()
    if not n:
        return ""
    if n.startswith("pen"):
        return tr(lang, "pen", s=n[4:])
    return tr(lang, {"aet": "aet", "replay": "replay", "gg": "gg", "round": "round"}.get(n, "aet")) if n in ("aet", "replay", "gg", "round") else ""


def dated(now):
    """Finals with a known date (World Cup and EURO)."""
    out = []
    for slug in ("world-cup", "euro"):
        for f in finals(slug):
            if f.get("date"):
                out.append((slug, f))
    return out


def on_this_day(now=None):
    """(is_today, [(slug, final)]) — today's anniversaries, otherwise the next ones in the calendar."""
    now = now or dt.datetime.now(dt.timezone.utc)
    items = dated(now)
    today = now.strftime("%m-%d")
    hits = [(s, f) for s, f in items if f["date"][5:] == today]
    if hits:
        return True, hits
    upcoming = sorted(items, key=lambda x: ((x[1]["date"][5:] < today), x[1]["date"][5:]))
    first = upcoming[0][1]["date"][5:] if upcoming else None
    return False, [(s, f) for s, f in upcoming if f["date"][5:] == first]


# ---------------------------------------------------------------- links to club and player pages
import re as _re
import unicodedata as _ud


def key(s):
    s = _ud.normalize("NFKD", str(s or "")).casefold()
    s = "".join(ch for ch in s if not _ud.combining(ch))
    return _re.sub(r"\s+", " ", _re.sub(r"[^\w\s]", " ", s)).strip()


# The history lists use the clubs' common English names; API-Football uses its own. Exact matches only (after this
# table), never "contains": "Inter Miami" must never become "Inter Milan".
CLUB_ALIAS = {
    "Bayern Munich": ("Bayern München", "Bayern Munchen"), "Inter Milan": ("Inter",), "Milan": ("AC Milan",),
    "Tottenham Hotspur": ("Tottenham",), "Newcastle United": ("Newcastle",), "Leicester City": ("Leicester",),
    "Blackburn Rovers": ("Blackburn",), "Leeds United": ("Leeds",), "Porto": ("FC Porto",), "Club Brugge": ("Club Brugge KV",),
    "Red Star Belgrade": ("Crvena Zvezda", "FK Crvena Zvezda"), "Steaua București": ("FCSB",), "PSV Eindhoven": ("PSV",),
    "Malmö FF": ("Malmo",), "Partizan": ("FK Partizan",), "Marseille": ("Olympique Marseille",), "Monaco": ("AS Monaco",),
    "Reims": ("Stade de Reims",), "Benfica": ("SL Benfica",), "Ajax": ("Ajax Amsterdam",), "Roma": ("AS Roma",),
    "Atlético Madrid": ("Atletico Madrid",), "Nottingham Forest": ("Nottingham Forest",),
}
CLUB_COMPS = ("champions-league", "premier-league")


def _club_keys():
    out = {}
    for slug in CLUB_COMPS:
        for f in finals(slug):
            for side in ("winner", "runner"):
                n = f[side]
                for k in (n,) + CLUB_ALIAS.get(n, ()):
                    out.setdefault(key(k), n)
    return out


_CLUBS = _club_keys()


def history_club(api_name):
    """The club's name in the history lists, or None."""
    return _CLUBS.get(key(api_name))


def club_honours(api_name):
    """[(slug, titles, last season)] for the competitions we keep a full list of. Empty when the club has none."""
    h = history_club(api_name)
    if not h:
        return []
    out = []
    for slug in CLUB_COMPS:
        won = [f["year"] for f in finals(slug) if f["winner"] == h]
        if won:
            out.append((slug, len(won), won[-1]))
    return out


def player_awards(name, team_name=""):
    """Ballon d'Or years of a current player. A one-word name (Rodri) only counts when he is still at the club he won it
    with, so a namesake never inherits it; winners before 2005 have retired, so an old namesake (Luis Suárez, 1960) never does."""
    k = key(name)
    if not k:
        return []
    years = []
    for b in DATA["ballon-dor"]:
        if int(b["year"]) < 2005 or key(b["name"]) != k:
            continue
        if " " not in k and history_club(team_name) != b["club"]:
            continue
        years.append(b["year"])
    return years


_LM = {"at": 0.0, "key": None, "val": None}


def link_map(data):
    """Cached for 10 minutes (the player index changes hourly)."""
    import time
    k = (data.get("generated"), len(data.get("teams") or {}))
    if _LM["key"] != k or time.time() - _LM["at"] > 600 or _LM["val"] is None:
        _LM.update(val=_link_map(data), key=k, at=time.time())
    return _LM["val"]


def _link_map(data):
    """History name -> our page, built from the site's own data (clubs) and the player index (Ballon d'Or)."""
    import club_pages
    clubs = {}
    for tid, row in (data.get("teams") or {}).items():
        if str(tid).isdigit() and row and row[0]:
            h = history_club(row[0])
            if h and h not in clubs:
                clubs[h] = (str(tid), row[0])
    players = {}
    try:
        idx, _ = club_pages.index()
        for p in idx.values():
            if p.get("apps") and player_awards(p["name"], p.get("team_name") or ""):
                b = next(x["name"] for x in DATA["ballon-dor"] if key(x["name"]) == key(p["name"]))
                players.setdefault(b, (str(p["id"]), p["name"]))
    except Exception:
        pass
    return {"club": clubs, "player": players}


def _club_a(lang, name, links, label=None):
    label = escape(label if label is not None else name)
    hit = (links or {}).get("club", {}).get(name)
    if not hit:
        return f"<bdi>{label}</bdi>"
    import club_pages
    return f'<a class="hs-l" data-ln="hub" href="{escape(club_pages.team_path(lang, hit[0], hit[1]), quote=True)}"><bdi>{label}</bdi></a>'


def _player_a(lang, name, links):
    hit = (links or {}).get("player", {}).get(name)
    if not hit:
        return f"<bdi>{escape(name)}</bdi>"
    import club_pages
    return f'<a class="hs-l" data-ln="hub" href="{escape(club_pages.player_path(lang, hit[0], hit[1]), quote=True)}"><bdi>{escape(name)}</bdi></a>'


# ---------------------------------------------------------------- html
CSS = """
.hs{display:grid;gap:16px;margin-top:6px}.hs a{color:inherit}
.hs-hero{background:#111512;color:#fff;border-radius:24px;padding:26px 18px 20px;position:relative;overflow:hidden;text-align:center}
.hs-hero:before{content:"";position:absolute;inset:-40% -20% auto auto;width:320px;height:320px;background:radial-gradient(closest-side,#c6ff3d30,transparent);pointer-events:none}
.hs-hero:after{content:"";position:absolute;inset:auto auto -50% -20%;width:300px;height:300px;background:radial-gradient(closest-side,#1f7a4c55,transparent);pointer-events:none}
.hs-hero>*{position:relative;z-index:1}
.hs-badge{display:inline-flex;align-items:center;gap:8px;background:#c6ff3d1a;color:#c6ff3d;border:1px solid #c6ff3d40;border-radius:999px;padding:6px 12px;font-weight:800;font-size:12.5px;letter-spacing:.04em}
.hs-badge svg{width:16px;height:16px}
.hs-hero h1{margin:12px 0 6px;font-size:clamp(26px,7vw,36px);color:#fff;line-height:1.1;letter-spacing:-.01em}.hs-hero p{margin:0 auto 16px;color:#ffffffb8;font-size:14.5px;max-width:520px}
.hs-chips{display:grid;grid-template-columns:repeat(auto-fit,minmax(0,1fr));gap:8px;margin-top:14px}
.hs-chips span{display:grid;gap:2px;background:#ffffff12;border:1px solid #ffffff1f;border-radius:14px;padding:10px 6px;font-size:12px;color:#ffffffc8;min-width:0}.hs-chips b{color:#c6ff3d;font-size:20px;font-weight:900;line-height:1.1}
.hs-search{position:relative;z-index:3}.hs-search input{width:100%;box-sizing:border-box;min-height:52px;border-radius:16px;border:0;padding:0 16px 0 44px;font:inherit;font-size:16px;background:#fff;color:#111}
[dir=rtl] .hs-search input{padding:0 44px 0 16px}.hs-search>svg{position:absolute;inset-inline-start:15px;top:16px;width:20px;height:20px;color:#1f7a4c;z-index:1}
.hs-res{position:absolute;inset-inline:0;top:100%;margin-top:6px;background:var(--sf);color:var(--ink);border:1px solid var(--line);border-radius:16px;box-shadow:0 18px 40px #0004;max-height:340px;overflow:auto;text-align:start;padding:6px}
.hs-res a{display:block;padding:10px 12px;border-radius:12px;text-decoration:none;font-size:14px}.hs-res a:hover{background:var(--sf2)}.hs-res small{display:block;color:var(--mute)}
.hs-card{background:var(--sf);border:1px solid var(--line);border-radius:20px;padding:16px}
.hs-card h2{margin:0 0 14px;font-size:17px;display:flex;align-items:center;gap:8px}.hs-card h2 svg{width:20px;height:20px;color:var(--acc,#1f7a4c)}
.hs-ic{width:44px;height:44px;border-radius:14px;display:grid;place-items:center;flex:none;color:var(--acc,#1f7a4c);background:color-mix(in srgb,var(--acc,#1f7a4c) 13%,transparent)}
.hs-ic svg{width:22px;height:22px}
.hs-ann{display:grid;grid-template-columns:auto minmax(0,1fr);gap:14px;align-items:center;background:linear-gradient(135deg,color-mix(in srgb,var(--acc,#1f7a4c) 9%,var(--sf)),var(--sf));border:1px solid var(--line);border-radius:20px;padding:16px}
.hs-date{width:64px;border-radius:16px;overflow:hidden;text-align:center;background:var(--sf);box-shadow:0 0 0 1px var(--line),0 6px 16px #0000000f}
.hs-date small{display:block;background:#111512;color:#c6ff3d;font-weight:900;font-size:11px;letter-spacing:.08em;padding:4px 0}.hs-date b{display:block;font-size:22px;font-weight:900;padding:8px 0 6px;font-variant-numeric:tabular-nums}
.hs-ann span{display:block;color:var(--mute);font-size:12.5px;font-weight:700}.hs-ann strong{display:block;font-size:17px;line-height:1.35;margin:4px 0 8px}
.hs-more{display:inline-flex;align-items:center;gap:6px;font-weight:800;font-size:13px;text-decoration:none;color:var(--acc,#1f7a4c)!important}
[dir=rtl] .hs-more i,[dir=rtl] .hs-arr{display:inline-block;transform:scaleX(-1)}.hs-more i{font-style:normal}
.hs-comps{display:grid;gap:10px;grid-template-columns:repeat(auto-fill,minmax(min(100%,280px),1fr))}
.hs-comp{display:grid;gap:12px;padding:14px;border:1px solid var(--line);border-radius:18px;background:var(--sf);text-decoration:none;transition:border-color .15s,transform .15s,box-shadow .15s}
.hs-comp:hover{border-color:color-mix(in srgb,var(--acc,#1f7a4c) 55%,var(--line));transform:translateY(-1px);box-shadow:0 8px 20px #0000000f}
.hs-comp header{display:flex;gap:12px;align-items:center}.hs-comp header b{display:block;font-size:15.5px}.hs-comp header small{color:var(--mute);font-size:12px}
.hs-comp header .hs-arr{margin-inline-start:auto;color:var(--mute)}
.hs-kv{display:grid;grid-template-columns:1fr 1fr;gap:8px}.hs-kv div{background:var(--sf2);border-radius:12px;padding:9px 10px;min-width:0}
.hs-kv small{display:block;color:var(--mute);font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.04em}
.hs-kv b{display:block;font-size:14px;margin-top:2px;line-height:1.3;overflow-wrap:anywhere}.hs-kv em{font-style:normal;color:var(--acc,#1f7a4c);font-weight:900}
.hs-tl{list-style:none;margin:0;padding:0 0 0 0;position:relative}
.hs-tl:before{content:"";position:absolute;inset-inline-start:27px;top:8px;bottom:8px;width:2px;background:linear-gradient(var(--acc,#1f7a4c),color-mix(in srgb,var(--acc,#1f7a4c) 20%,transparent))}
.hs-tl li{display:grid;grid-template-columns:56px minmax(0,1fr);gap:12px;padding:7px 0;position:relative;align-items:start}
.hs-tl li b{justify-self:center;position:relative;z-index:1;background:var(--sf);border:2px solid var(--acc,#1f7a4c);border-radius:999px;padding:2px 7px;font-size:12.5px;color:var(--acc,#1f7a4c);font-variant-numeric:tabular-nums}
.hs-tl li span{line-height:1.5;font-size:14.5px;padding-top:2px}
.hs-top{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;text-align:center;align-items:end}
.hs-top div{background:var(--sf2);border-radius:16px;padding:12px 6px;display:grid;gap:4px;min-width:0}.hs-top div:first-child{background:#111512;color:#fff;padding:18px 6px}
.hs-top div:first-child b{color:#c6ff3d}.hs-top b{font-size:24px;font-weight:900}.hs-top span{font-size:13px;font-weight:800;overflow:hidden;text-overflow:ellipsis}
.hs-top small{color:var(--mute);font-size:11.5px}.hs-top div:first-child small{color:#ffffffa8}
.hs-list{list-style:none;margin:0;padding:0}
.hs-list li{display:grid;grid-template-columns:70px minmax(0,1fr);gap:10px;padding:12px 0;border-bottom:1px solid var(--line);align-items:start}
.hs-list li:last-child{border:0}.hs-list .y{font-weight:900;font-variant-numeric:tabular-nums;background:var(--sf2);border-radius:10px;padding:4px 6px;text-align:center;font-size:13px}
.hs-list strong{display:block;font-size:15px}.hs-list small{display:block;color:var(--mute);font-size:12.5px;line-height:1.5}
a.hs-l{text-decoration:underline;text-decoration-color:color-mix(in srgb,var(--acc,#1f7a4c) 55%,transparent);text-underline-offset:3px;text-decoration-thickness:2px}
.hs-note{color:var(--mute);font-size:12px;text-align:center;margin:10px 0 0}.hs-note a{color:var(--mute)}
.hs-lock{text-align:center}.hs-lock b{display:block;font-size:18px;margin:6px 0}.hs-lock p{color:var(--mute);margin:0 0 12px;line-height:1.5;font-size:14px}
.hs-go{display:block;width:100%;min-height:50px;border-radius:14px;background:var(--acc,#1f7a4c);color:#fff;font-weight:800;font-size:16px;border:0}
.hs-load{text-align:center;color:var(--mute);padding:30px}
"""
_SV = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
ICON = _SV + '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/></svg>'
SVG = {
    "world-cup": '<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0V4Z"/><path d="M17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3"/>',
    "euro": '<circle cx="12" cy="12" r="9"/><path d="M12 6.5v.01M15.9 8.1v.01M17.5 12v.01M15.9 15.9v.01M12 17.5v.01M8.1 15.9v.01M6.5 12v.01M8.1 8.1v.01"/>',
    "champions-league": '<path d="m12 3 2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.4l-5.2 2.7 1-5.8L3.5 9.2l5.9-.9L12 3Z"/>',
    "premier-league": '<path d="M12 3 4 6v6c0 4.5 3.4 7.9 8 9 4.6-1.1 8-4.5 8-9V6l-8-3Z"/><path d="m9 12 2 2 4-4"/>',
    "ballon-dor": '<circle cx="12" cy="9" r="6"/><path d="m8.5 14 -1.5 7 5-3 5 3-1.5-7"/>',
    "cal": '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "time": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "list": '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
    "new": '<path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
}


def svg(k):
    return _SV + SVG[k] + "</svg>"


def _latest_label(lang, slug):
    if slug == "ballon-dor":
        b = DATA["ballon-dor"][-1]
        return f'{b["year"]} · {flag(b["nat"])} {b["name"]}'
    f = finals(slug)[-1]
    return f'{f["year"]} · {team(lang, slug, f["winner"])}'


def hero(lang, title, search=True, slug=None, chips=""):
    box = (f'<div class="hs-search">{svg("search")}<input id="hsQ" type="text" autocomplete="off" enterkeyhint="search" placeholder="{escape(tr(lang, "search"), quote=True)}" '
           f'aria-label="{escape(tr(lang, "search"), quote=True)}"><div class="hs-res" id="hsRes" hidden></div></div>') if search else ""
    tail = " · " + escape(tr(lang, "title")) if slug else ""
    badge = f'<span class="hs-badge">{svg(slug) if slug else ICON} YALLA90{tail}</span>'
    return f'<section class="hs-hero">{badge}<h1>{escape(title)}</h1><p>{escape(tr(lang, "sub"))}</p>{box}{chips}</section>'


def _hub_chips(lang):
    n_finals = sum(len(finals(s)) for s in DATA["comps"])
    return (f'<div class="hs-chips"><span><b>{len(DATA["comps"])}</b>{escape(tr(lang, "comps"))}</span>'
            f'<span><b>{n_finals}</b>{escape(tr(lang, "finals_n", n="").strip())}</span>'
            f'<span><b>{len(DATA["ballon-dor"])}</b>Ballon d\'Or</span></div>')


def _end(year):
    """'2025–26' -> 2026, '2026' -> 2026."""
    return str(int(year[:4]) + 1) if len(year) > 4 else year


def _comp_card(lang, slug, links=None):
    top = most_titles(slug)
    if slug == "ballon-dor":
        b = DATA["ballon-dor"][-1]
        holder = f'{flag(b["nat"])} {b["name"]}'
        count = len(DATA["ballon-dor"])
        rec_name, rec_n = top[0]
        sub = f'{DATA["ballon-dor"][0]["year"]}–{b["year"]}'
    else:
        f = finals(slug)[-1]
        holder, count = team(lang, slug, f["winner"]), len(finals(slug))
        rec_name, rec_n = top[0]
        rec_name = team(lang, slug, rec_name)
        sub = escape(tr(lang, "finals_n", n=count))
        holder = f'{holder}'
        sub = f'{finals(slug)[0]["year"][:4]}–{_end(f["year"])} · {sub}'
    return (f'<a class="hs-comp" href="{escape(path(lang, slug), quote=True)}"><header><span class="hs-ic">{svg(slug)}</span>'
            f'<span><b>{escape(NAMES[slug])}</b><small><bdi>{escape(sub) if slug == "ballon-dor" else sub}</bdi></small></span><span class="hs-arr">→</span></header>'
            f'<div class="hs-kv"><div><small>{escape(tr(lang, "holders"))}</small><b><bdi>{escape(holder)}</bdi></b></div>'
            f'<div><small>{escape(tr(lang, "record"))}</small><b><bdi>{escape(rec_name)}</bdi> <em>{rec_n}</em></b></div></div></a>')


def categories(lang):
    comps = "".join(_comp_card(lang, s) for s in ("world-cup", "euro", "champions-league", "premier-league"))
    return (f'<section class="hs-card"><h2>{svg("world-cup")}{escape(tr(lang, "comps"))}</h2><div class="hs-comps">{comps}</div></section>'
            f'<section class="hs-card"><h2>{svg("ballon-dor")}{escape(tr(lang, "awards"))}</h2><div class="hs-comps">{_comp_card(lang, "ballon-dor")}</div></section>')


def _final_line(lang, slug, f, links=None):
    """Escaped HTML: each team and the score isolated so right-to-left pages keep the order."""
    n = note(lang, f)
    if slug in CLUB_COMPS:
        w, r = _club_a(lang, f["winner"], links), _club_a(lang, f["runner"], links)
    else:
        w, r = f'<bdi>{escape(team(lang, slug, f["winner"]))}</bdi>', f'<bdi>{escape(team(lang, slug, f["runner"]))}</bdi>'
    return f'{w} <bdi dir="ltr">{escape(f.get("score", ""))}</bdi> {r}' + (f' · <bdi>{escape(n)}</bdi>' if n else "")


MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")


def otd_html(lang, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    today, items = on_this_day(now)
    if not items:
        return ""
    cells = []
    for slug, f in items:
        d = dt.date.fromisoformat(f["date"])
        label = tr(lang, "otd" if today else "anniv")
        cells.append(f'<section class="hs-ann"><div class="hs-date"><small>{d.year}</small><b dir="ltr">{d.day:02d}.{d.month:02d}</b></div>'
                     f'<div><span>{svg("cal").replace("<svg ", "<svg width=14 height=14 ", 1)} {escape(label)} · {escape(NAMES[slug])} · '
                     f'{escape(tr(lang, "years_ago", n=now.year - d.year))}</span>'
                     f'<strong>{_final_line(lang, slug, f)}</strong>'
                     f'<a class="hs-more" href="{escape(path(lang, slug), quote=True)}">{escape(tr(lang, "view"))} <i>→</i></a></div></section>')
    return "".join(cells)


def timeline(lang):
    rows = "".join(f"<li><b>{y}</b><span>{escape(tr(lang, k))}</span></li>" for y, k in DATA["timeline"])
    return f'<section class="hs-card"><h2>{svg("time")}{escape(tr(lang, "timeline"))}</h2><ol class="hs-tl">{rows}</ol></section>'


def search_index(lang):
    """Small list for the client-side search (names and years only, no extra requests)."""
    out = []
    for slug in DATA["comps"]:
        for f in finals(slug):
            out.append([f'{f["year"]} · {f["winner"]}', f'{NAMES[slug]} · {f["winner"]} – {f["runner"]}', slug])
    for b in DATA["ballon-dor"]:
        out.append([f'{b["year"]} · {b["name"]}', f'Ballon d\'Or · {b["club"]}', "ballon-dor"])
    return out


def script(lang, with_search=True, slug=""):
    idx = json.dumps(search_index(lang), ensure_ascii=False) if with_search else "[]"
    return ("<script>(()=>{const P=" + json.dumps(prefix(lang)) + ",I=" + idx + ";"
            "const esc=s=>String(s).replace(/[&<>\"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
            "const nm=s=>s.normalize('NFKD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase();"
            "const q=document.getElementById('hsQ'),r=document.getElementById('hsRes');"
            "if(q){q.addEventListener('input',()=>{const v=nm(q.value.trim());if(v.length<2){r.hidden=true;return}"
            "const m=I.filter(x=>nm(x[0]+' '+x[1]).includes(v)).slice(0,12);"
            "r.innerHTML=m.length?m.map(x=>`<a href=\"${P}/history/${x[2]}\"><b>${esc(x[0])}</b><small>${esc(x[1])}</small></a>`).join(''):"
            + json.dumps(f'<a>{escape(tr(lang, "none"))}</a>') + ";r.hidden=false});"
            "document.addEventListener('click',e=>{if(!e.target.closest('.hs-search'))r.hidden=true})}"
            "const F=document.getElementById('hsFull');if(!F)return;let t=null;try{t=localStorage.getItem('kp_tok')}catch(e){}"
            "const lock=F.querySelector('.hs-lock');F.querySelector('[data-login]')?.addEventListener('click',()=>{"
            "try{localStorage.setItem('y90_return',location.pathname)}catch(e){}location.href=P+'/#login'});"
            "if(!t)return;lock&&(lock.hidden=true);F.insertAdjacentHTML('beforeend','<div class=hs-load>…</div>');"
            "fetch('/api/history/full?'+new URLSearchParams({c:F.dataset.c,lang:F.dataset.l}),{headers:{Authorization:'Bearer '+t}})"
            ".then(x=>x.ok?x.json():Promise.reject(x.status)).then(j=>{F.innerHTML=j.html})"
            ".catch(s=>{if(window.y90fail)return y90fail(F,lock,s);const l=F.querySelector('.hs-load');if(l)l.remove();lock&&(lock.hidden=false)})})()</script>")


def hub(lang, now=None):
    return (f"<style>{CSS}</style><div class='hs'>{hero(lang, tr(lang, 'title'), chips=_hub_chips(lang))}{otd_html(lang, now)}{categories(lang)}{timeline(lang)}"
            f"<p class='hs-note'>{escape(tr(lang, 'src'))}</p></div>{script(lang)}")


def top_html(lang, slug, links=None):
    top = most_titles(slug)[:3]
    def who(name):
        if slug == "ballon-dor":
            return _player_a(lang, name, links)
        if slug in CLUB_COMPS:
            return _club_a(lang, name, links)
        return f"<bdi>{escape(team(lang, slug, name))}</bdi>"
    cells = "".join(f'<div><b>{n}</b><span>{who(name)}</span><small>{escape(tr(lang, "titles", n=n))}</small></div>' for name, n in top)
    return f'<section class="hs-card"><h2>{svg(slug)}{escape(tr(lang, "most"))}</h2><div class="hs-top">{cells}</div></section>'


def _li(lang, slug, f, links=None):
    if slug == "ballon-dor":
        club = _club_a(lang, f["club"], links) if f["club"] in _CLUBS.values() else f"<bdi>{escape(f['club'])}</bdi>"
        return (f'<li><span class="y">{f["year"]}</span><div><strong>{_player_a(lang, f["name"], links)}</strong>'
                f'<small>{flag(f["nat"])} {escape(nation(lang, f["nat"]))} · {club}</small></div></li>')
    if slug == "premier-league":
        return (f'<li><span class="y">{escape(f["year"])}</span><div><strong>🏆 {_club_a(lang, f["winner"], links)}</strong>'
                f'<small>{escape(tr(lang, "runner"))}: {_club_a(lang, f["runner"], links)}</small></div></li>')
    place = tr(lang, "host") if slug in ("world-cup", "euro") else tr(lang, "venue")
    win = _club_a(lang, f["winner"], links) if slug in CLUB_COMPS else f"<bdi>{escape(team(lang, slug, f['winner']))}</bdi>"
    return (f'<li><span class="y">{escape(f["year"])}</span><div><strong>🏆 {win}</strong>'
            f'<small>{_final_line(lang, slug, f, links)}</small><small>{escape(place)}: <bdi>{escape(f["host"])}</bdi></small></div></li>')


def rows(slug):
    return DATA["ballon-dor"] if slug == "ballon-dor" else finals(slug)


def body(lang, slug, links=None):
    """Full list of winners (needs a free account)."""
    items = "".join(_li(lang, slug, f, links) for f in reversed(rows(slug)))
    return (f'<section class="hs-card"><h2>{svg("list")}{escape(tr(lang, "all"))}</h2><ol class="hs-list">{items}</ol>'
            f'<p class="hs-note"><a href="{escape(DATA["source"][slug], quote=True)}" rel="nofollow noopener" target="_blank">{escape(tr(lang, "src"))}</a></p></section>')


def gate(lang, slug):
    return (f'<div id="hsFull" data-c="{slug}" data-l="{escape(lang)}"><section class="hs-card hs-lock"><span style="font-size:30px">🔒</span>'
            f'<p>{escape(tr(lang, "lock"))}</p><button class="hs-go" type="button" data-login>🔓</button></section></div>')


def competition(lang, slug, links=None):
    latest = "".join(_li(lang, slug, f, links) for f in list(reversed(rows(slug)))[:3])
    import compare
    lock_btn = escape(compare.tr(lang, "lock_btn"))
    n = len(rows(slug))
    chips = (f'<div class="hs-chips"><span><b>{n}</b>{escape(tr(lang, "finals_n", n="").strip()) if slug != "ballon-dor" else "Ballon d&#x27;Or"}</span>'
             f'<span><b><bdi>{escape(_latest_label(lang, slug).split(" · ", 1)[1])}</bdi></b>{escape(tr(lang, "holders"))}</span></div>')
    return (f"<style>{CSS}</style><div class='hs'>{hero(lang, NAMES[slug], search=False, slug=slug, chips=chips)}{top_html(lang, slug, links)}"
            f'<section class="hs-card"><h2>{svg("new")}{escape(tr(lang, "latest"))}</h2><ol class="hs-list">{latest}</ol></section>'
            + gate(lang, slug).replace('data-login>🔓', f"data-login>{lock_btn}") +
            f'<p class="hs-note"><a class="hs-more" href="{escape(path(lang), quote=True)}"><i>←</i> {escape(tr(lang, "title"))}</a></p></div>'
            f'{script(lang, False, slug)}{_beacon()}')


def _beacon():
    import internal_links
    return internal_links.BEACON


def sitemap_urls(origin, langs):
    out = []
    for slug in (None,) + SLUGS:
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{"ckb" if l == "ku" else l}" href="{escape(origin + path(l, slug))}"/>' for l in langs)
        out.append(f"<url><loc>{escape(origin + path('en', slug))}</loc>{alts}<changefreq>monthly</changefreq></url>")
    return out
