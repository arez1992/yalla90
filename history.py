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


# ---------------------------------------------------------------- html
CSS = """
.hs{display:grid;gap:16px;margin-top:6px}
.hs-hero{background:#111512;color:#fff;border-radius:22px;padding:22px 18px;position:relative;overflow:hidden;text-align:center}
.hs-hero:after{content:"";position:absolute;inset:auto -30% -60% -30%;height:120%;background:radial-gradient(closest-side,#c6ff3d22,transparent);pointer-events:none}
.hs-hero svg{width:40px;height:40px;color:#c6ff3d}.hs-hero b{display:block;color:#c6ff3d;font-size:26px;font-weight:900}
.hs-hero h1{margin:4px 0;font-size:clamp(22px,6vw,30px);color:#fff}.hs-hero p{margin:0 0 14px;color:#ffffffb3;font-size:14px}
.hs-search{position:relative;z-index:2}.hs-search input{width:100%;min-height:48px;border-radius:14px;border:0;padding:0 14px;font:inherit;font-size:15px;background:#fff;color:#111}
.hs-res{position:absolute;inset-inline:0;top:100%;margin-top:6px;background:var(--sf);color:var(--ink);border:1px solid var(--line);border-radius:14px;box-shadow:0 12px 30px #0003;max-height:320px;overflow:auto;text-align:start}
.hs-res a{display:block;padding:10px 12px;border-bottom:1px solid var(--line);color:inherit;text-decoration:none;font-size:14px}.hs-res small{display:block;color:var(--mute)}
.hs-card{background:var(--sf);border:1px solid var(--line);border-radius:18px;padding:16px}
.hs-card h2{margin:0 0 12px;font-size:17px}
.hs-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}@media(min-width:760px){.hs-grid{grid-template-columns:repeat(3,1fr)}}
.hs-grid a{display:grid;gap:4px;padding:14px;border:1px solid var(--line);border-radius:16px;background:var(--sf2);color:inherit;text-decoration:none}
.hs-grid i{font-style:normal;font-size:26px}.hs-grid b{font-size:15px}.hs-grid small{color:var(--mute);font-size:12px}
.hs-otd{display:grid;gap:10px}.hs-otd div{background:var(--sf2);border-radius:14px;padding:12px}
.hs-otd span{display:block;color:var(--mute);font-size:12px}.hs-otd b{display:block;font-size:16px;margin:4px 0}
.hs-tl{list-style:none;margin:0;padding:0;position:relative}
.hs-tl li{display:grid;grid-template-columns:58px 1fr;gap:12px;padding:8px 0;position:relative}
.hs-tl li b{font-size:16px;color:var(--acc,#1f7a4c);font-variant-numeric:tabular-nums}.hs-tl li span{line-height:1.5;font-size:14.5px}
.hs-top{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;text-align:center}
.hs-top div{background:var(--sf2);border-radius:14px;padding:12px 6px}.hs-top b{display:block;font-size:22px}.hs-top span{font-size:13px;font-weight:700}
.hs-top small{display:block;color:var(--mute);font-size:11.5px}
.hs-list{list-style:none;margin:0;padding:0}
.hs-list li{display:grid;grid-template-columns:62px 1fr;gap:10px;padding:10px 0;border-bottom:1px solid var(--line)}
.hs-list li:last-child{border:0}.hs-list .y{font-weight:800;font-variant-numeric:tabular-nums}
.hs-list strong{display:block;font-size:15px}.hs-list small{display:block;color:var(--mute);font-size:12.5px;line-height:1.45}
.hs-note{color:var(--mute);font-size:12px;text-align:center;margin:10px 0 0}
.hs-lock{text-align:center}.hs-lock b{display:block;font-size:18px;margin:6px 0}.hs-lock p{color:var(--mute);margin:0 0 12px;line-height:1.5;font-size:14px}
.hs-go{display:block;width:100%;min-height:50px;border-radius:14px;background:var(--acc,#1f7a4c);color:#fff;font-weight:800;font-size:16px}
.hs-load{text-align:center;color:var(--mute);padding:30px}
"""
ICON = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/></svg>')


def _latest_label(lang, slug):
    if slug == "ballon-dor":
        b = DATA["ballon-dor"][-1]
        return f'{b["year"]} · {flag(b["nat"])} {b["name"]}'
    f = finals(slug)[-1]
    return f'{f["year"]} · {team(lang, slug, f["winner"])}'


def hero(lang, title, search=True):
    box = (f'<div class="hs-search"><input id="hsQ" type="search" autocomplete="off" placeholder="{escape(tr(lang, "search"), quote=True)}" '
           f'aria-label="{escape(tr(lang, "search"), quote=True)}"><div class="hs-res" id="hsRes" hidden></div></div>') if search else ""
    return f'<section class="hs-hero">{ICON}<b>YALLA90</b><h1>{escape(title)}</h1><p>{escape(tr(lang, "sub"))}</p>{box}</section>'


def categories(lang):
    def card(slug):
        return (f'<a href="{escape(path(lang, slug), quote=True)}"><i>{ICONS[slug]}</i><b>{escape(NAMES[slug])}</b>'
                f'<small><bdi>{escape(_latest_label(lang, slug))}</bdi></small></a>')
    comps = "".join(card(s) for s in ("world-cup", "euro", "champions-league", "premier-league"))
    return (f'<section class="hs-card"><h2>{escape(tr(lang, "comps"))}</h2><div class="hs-grid">{comps}</div></section>'
            f'<section class="hs-card"><h2>{escape(tr(lang, "awards"))}</h2><div class="hs-grid">{card("ballon-dor")}</div></section>')


def _final_line(lang, slug, f):
    """Escaped HTML: each team and the score isolated so right-to-left pages keep the order."""
    n = note(lang, f)
    return (f'<bdi>{escape(team(lang, slug, f["winner"]))}</bdi> <bdi dir="ltr">{escape(f["score"])}</bdi> '
            f'<bdi>{escape(team(lang, slug, f["runner"]))}</bdi>' + (f' · <bdi>{escape(n)}</bdi>' if n else ""))


def otd_html(lang, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    today, items = on_this_day(now)
    if not items:
        return ""
    cells = []
    for slug, f in items:
        y = int(f["date"][:4])
        d = dt.date.fromisoformat(f["date"])
        cells.append(f'<div><span>{escape(NAMES[slug])} · {escape(d.strftime("%d/%m/%Y"))} · {escape(tr(lang, "years_ago", n=now.year - y))}</span>'
                     f'<b>{_final_line(lang, slug, f)}</b><a href="{escape(path(lang, slug), quote=True)}">{escape(NAMES[slug])} →</a></div>')
    return f'<section class="hs-card"><h2>📅 {escape(tr(lang, "otd" if today else "otd_next"))}</h2><div class="hs-otd">{"".join(cells)}</div></section>'


def timeline(lang):
    rows = "".join(f"<li><b>{y}</b><span>{escape(tr(lang, k))}</span></li>" for y, k in DATA["timeline"])
    return f'<section class="hs-card"><h2>🕰️ {escape(tr(lang, "timeline"))}</h2><ol class="hs-tl">{rows}</ol></section>'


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
            "const q=document.getElementById('hsQ'),r=document.getElementById('hsRes');"
            "if(q)q.addEventListener('input',()=>{const v=q.value.trim().toLowerCase();if(v.length<2){r.hidden=true;return}"
            "const m=I.filter(x=>(x[0]+' '+x[1]).toLowerCase().includes(v)).slice(0,12);"
            "r.innerHTML=m.length?m.map(x=>`<a href=\"${P}/history/${x[2]}\"><b>${esc(x[0])}</b><small>${esc(x[1])}</small></a>`).join(''):"
            + json.dumps(f'<a>{escape(tr(lang, "none"))}</a>') + ";r.hidden=false});"
            "const F=document.getElementById('hsFull');if(!F)return;let t=null;try{t=localStorage.getItem('kp_tok')}catch(e){}"
            "const lock=F.querySelector('.hs-lock');F.querySelector('[data-login]').addEventListener('click',()=>{"
            "try{localStorage.setItem('y90_return',location.pathname)}catch(e){}location.href=P+'/#login'});"
            "if(!t)return;lock.hidden=true;F.insertAdjacentHTML('beforeend','<div class=hs-load>…</div>');"
            "fetch('/api/history/full?'+new URLSearchParams({c:F.dataset.c,lang:F.dataset.l}),{headers:{Authorization:'Bearer '+t}})"
            ".then(x=>x.ok?x.json():Promise.reject(x.status)).then(j=>{F.innerHTML=j.html})"
            ".catch(()=>{const l=F.querySelector('.hs-load');if(l)l.remove();lock.hidden=false})})()</script>")


def hub(lang, now=None):
    return (f"<style>{CSS}</style><div class='hs'>{hero(lang, tr(lang, 'title'))}{otd_html(lang, now)}{categories(lang)}{timeline(lang)}"
            f"<p class='hs-note'>{escape(tr(lang, 'src'))}</p></div>{script(lang)}")


def top_html(lang, slug):
    top = most_titles(slug)[:3]
    cells = "".join(f'<div><b>{n}</b><span><bdi>{escape(team(lang, slug, name) if slug != "ballon-dor" else name)}</bdi></span>'
                    f'<small>{escape(tr(lang, "titles", n=n))}</small></div>' for name, n in top)
    return f'<section class="hs-card"><h2>🏅 {escape(tr(lang, "most"))}</h2><div class="hs-top">{cells}</div></section>'


def _li(lang, slug, f):
    if slug == "ballon-dor":
        return (f'<li><span class="y">{f["year"]}</span><div><strong><bdi>{escape(f["name"])}</bdi></strong>'
                f'<small>{flag(f["nat"])} {escape(nation(lang, f["nat"]))} · {escape(f["club"])}</small></div></li>')
    if slug == "premier-league":
        return (f'<li><span class="y">{escape(f["year"])}</span><div><strong><bdi>🏆 {escape(f["winner"])}</bdi></strong>'
                f'<small>{escape(tr(lang, "runner"))}: <bdi>{escape(f["runner"])}</bdi></small></div></li>')
    place = tr(lang, "host") if slug in ("world-cup", "euro") else tr(lang, "venue")
    return (f'<li><span class="y">{escape(f["year"])}</span><div><strong><bdi>🏆 {escape(team(lang, slug, f["winner"]))}</bdi></strong>'
            f'<small>{_final_line(lang, slug, f)}</small><small>{escape(place)}: <bdi>{escape(f["host"])}</bdi></small></div></li>')


def rows(slug):
    return DATA["ballon-dor"] if slug == "ballon-dor" else finals(slug)


def body(lang, slug):
    """Full list of winners (needs a free account)."""
    items = "".join(_li(lang, slug, f) for f in reversed(rows(slug)))
    return (f'<section class="hs-card"><h2>📜 {escape(tr(lang, "all"))}</h2><ol class="hs-list">{items}</ol>'
            f'<p class="hs-note"><a href="{escape(DATA["source"][slug], quote=True)}" rel="nofollow noopener" target="_blank">{escape(tr(lang, "src"))}</a></p></section>')


def gate(lang, slug):
    return (f'<div id="hsFull" data-c="{slug}" data-l="{escape(lang)}"><section class="hs-card hs-lock"><span style="font-size:30px">🔒</span>'
            f'<p>{escape(tr(lang, "lock"))}</p><button class="hs-go" type="button" data-login>🔓</button></section></div>')


def competition(lang, slug):
    latest = "".join(_li(lang, slug, f) for f in list(reversed(rows(slug)))[:3])
    import compare
    lock_btn = escape(compare.tr(lang, "lock_btn"))
    return (f"<style>{CSS}</style><div class='hs'>{hero(lang, NAMES[slug], search=False)}{top_html(lang, slug)}"
            f'<section class="hs-card"><h2>🆕 {escape(tr(lang, "latest"))}</h2><ol class="hs-list">{latest}</ol></section>'
            + gate(lang, slug).replace('data-login>🔓', f"data-login>{lock_btn}") +
            f'<p class="hs-note"><a href="{escape(path(lang), quote=True)}">← {escape(tr(lang, "title"))}</a></p></div>{script(lang, False, slug)}')


def sitemap_urls(origin, langs):
    out = []
    for slug in (None,) + SLUGS:
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{"ckb" if l == "ku" else l}" href="{escape(origin + path(l, slug))}"/>' for l in langs)
        out.append(f"<url><loc>{escape(origin + path('en', slug))}</loc>{alts}<changefreq>monthly</changefreq></url>")
    return out
