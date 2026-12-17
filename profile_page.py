"""The public fan profile (/fan-profile/<username>): a clean card layout built only from real numbers.
A value that does not exist yet is shown as "—", never as an invented 0."""
import json
from html import escape
from pathlib import Path

COPY = json.loads((Path(__file__).parent / "langpacks" / "profile.json").read_text(encoding="utf-8"))
COLORS = {"pitch": "#00875a", "lime": "#9be22d", "gold": "#f2c14e", "blue": "#317ee7"}

CSS = """
.pf-fys{display:grid;gap:8px}.pf-fy{display:flex;align-items:center;gap:12px;padding:12px;border-radius:16px;background:var(--sf2,#f6faf7);border:1px solid var(--line,#0000001a);color:inherit;text-decoration:none}
.pf-fy i{font-style:normal;width:40px;height:40px;border-radius:12px;display:grid;place-items:center;background:linear-gradient(135deg,#16241b,#2b4a17)}
.pf-fy span{flex:1;min-width:0}.pf-fy b{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.pf-fy small{color:var(--mute,#667);font-size:12.5px}
.pf-fy em{font-style:normal;font-weight:900;font-size:20px;color:#1f7a4c}.pf-share .sc-btn{width:100%;justify-content:center}
.pf{max-width:760px;margin:0 auto;display:grid;gap:14px}
.pf-hero{position:relative;overflow:hidden;border-radius:26px;padding:26px 18px 20px;text-align:center;color:#fff;
 background:radial-gradient(120% 90% at 50% -20%,#2b4a17 0,#0e1310 62%)}
.pf-hero:before{content:"";position:absolute;inset:auto -30% -60% -30%;height:90%;background:radial-gradient(closest-side,#c6ff3d22,transparent)}
.pf-av{position:relative;width:96px;height:96px;margin:0 auto;border-radius:50%;display:grid;place-items:center;font-size:42px;font-weight:900;
 background:#ffffff10;color:var(--c);box-shadow:0 0 0 4px var(--c),0 0 32px color-mix(in srgb,var(--c) 45%,transparent)}
.pf-name{position:relative;margin:14px 0 2px;font-size:26px;font-weight:900;letter-spacing:.01em;color:#fff}
.pf-meta{position:relative;display:flex;flex-wrap:wrap;justify-content:center;gap:8px;margin-top:8px}
.pf-chip{display:inline-flex;align-items:center;gap:6px;padding:6px 12px;border-radius:999px;background:#ffffff14;border:1px solid #ffffff24;font-size:13px;font-weight:700}
.pf-chip.lv{background:#c6ff3d;color:#0e1310;border-color:#c6ff3d}.pf-chip.vip{background:linear-gradient(135deg,#f7d774,#d4a017);color:#1a1406;border:0}
.pf-big{position:relative;display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:18px}
.pf-big div{background:#ffffff0f;border:1px solid #ffffff1f;border-radius:16px;padding:12px 6px}
.pf-big b{display:block;font-size:24px;font-weight:900;color:#c6ff3d}.pf-big small{color:#ffffffb3;font-size:12px}
.pf-card{background:var(--sf,#fff);border:1px solid var(--line,#0001);border-radius:22px;padding:16px}
.pf-card h2{margin:0 0 12px;font-size:16px;display:flex;align-items:center;gap:8px}
.pf-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:10px}
@media(min-width:560px){.pf-grid{grid-template-columns:repeat(4,1fr)}}.pf-grid.three{grid-template-columns:repeat(3,1fr)}
.pf-tile{border-radius:16px;padding:12px;background:var(--sf2,#f2f4f3);border:1px solid var(--line,#0000000d)}
.pf-tile i{font-style:normal;font-size:18px}.pf-tile b{display:block;font-size:22px;font-weight:900;margin-top:4px}
.pf-tile small{display:block;color:var(--mute,#667);font-size:12px;margin-top:2px}
.pf-tile.gold{background:linear-gradient(135deg,#f2c14e26,#d4a01712);border-color:#e0b43a66}
.pf-badges{display:flex;flex-wrap:wrap;gap:8px}.pf-badges span{padding:7px 12px;border-radius:999px;background:var(--sf2,#f2f4f3);border:1px solid var(--line,#0000000f);font-size:13px;font-weight:700}
.pf-empty{color:var(--mute,#667);font-size:13px;margin:0}
"""


def strings(lang):
    return COPY.get("ku" if lang == "ckb" else lang) or COPY["en"]


def render(lang, p, extra):
    """p: the public profile payload; extra: {quiz_xp, quiz_level, leagues, votes, vip, country_label}."""
    g = strings(lang)
    color = COLORS.get(p.get("avatar"), "#00875a")
    num = lambda v: "—" if v is None else f"{v:,}" if isinstance(v, int) else str(v)
    acc = p.get("accuracy")
    champs = p.get("championships") or {}
    tile = lambda icon, value, label, cls="": (f'<div class="pf-tile {cls}"><i>{icon}</i><b>{escape(num(value))}</b>'
                                               f'<small>{escape(label)}</small></div>')
    chips = [f'<span class="pf-chip lv" id="pf-level" data-level="{int(p.get("fan_level") or 1)}">★</span>']
    if extra.get("vip"):
        chips.append('<span class="pf-chip vip">👑 VIP</span>')
    if extra.get("country_label"):
        chips.append(f'<span class="pf-chip">{escape(extra["country_label"])}</span>')
    if p.get("since"):
        chips.append(f'<span class="pf-chip">📅 {escape(g["since"])} <bdi dir="ltr">{escape(p["since"])}</bdi></span>')
    badges = escape(json.dumps(p.get("badges") or []), quote=True)
    return (
        f'<style>{CSS}</style><div class="pf">'
        f'<section class="pf-hero"><div class="pf-av" style="--c:{color}">{escape((p["username"] or "?")[0].upper())}</div>'
        f'<h1 class="pf-name">{escape(p["username"])}</h1><div class="pf-meta">{"".join(chips)}</div>'
        f'<div class="pf-big"><div><b>{escape(num(p.get("xp")))}</b><small>{escape(g["points"])}</small></div>'
        f'<div><b>{escape(num(p.get("predictions")))}</b><small>{escape(g["predictions"])}</small></div>'
        f'<div><b>{"—" if acc is None else escape(str(round(acc)))+"%"}</b><small>{escape(g["accuracy"])}</small></div></div></section>'
        f'<section class="pf-card"><h2>🎯 {escape(g["fan_card"])}</h2><div class="pf-grid three">'
        + tile("🎯", p.get("exact"), g["exact"])
        + tile("🏆", champs.get("week", 0), g["weekly"], "gold")
        + tile("👑", champs.get("month", 0), g["monthly"], "gold")
        + '</div></section>'
        f'<section class="pf-card"><h2>⚡ {escape(g["activity"])}</h2><div class="pf-grid">'
        + tile("⭐", extra.get("votes"), g["votes"])
        + tile("🧠", extra.get("quiz_xp"), g["quiz"] + (f' · {extra["quiz_level"]}' if extra.get("quiz_level") else ""))
        + tile("👥", extra.get("leagues"), g["leagues"])
        + tile("🎮", extra.get("hl_best"), extra.get("hl_label") or "Higher or Lower")
        + '</div></section>'
        + _fantasy(lang, extra.get("fantasy") or [])
        + f'<section class="pf-card"><h2>🏅 {escape(g["badges"])}</h2><div class="pf-badges" id="pf-badges" data-badges="{badges}">'
        f'{"" if p.get("badges") else "<p class=pf-empty>" + escape(g["no_badges"]) + "</p>"}</div></section>'
        + _share(lang, p["username"])
        + '</div>')


def _fantasy(lang, teams):
    """The fan's YALLA90 Fantasy teams (public: name, league, total, rank), each linking to its page."""
    import fantasy_page, site_nav
    G = fantasy_page.strings(lang)
    if not teams:
        return ""
    pre = site_nav.prefix(lang)
    rows = "".join(f'<a class="pf-fy" href="{escape(pre)}/fantasy/t/{int(t["id"])}"><i>🛡</i><span><b><bdi>{escape(t["name"])}</bdi></b>'
                   f'<small>{escape(t["league_name"])}{(" · #" + str(t["rank"])) if t.get("rank") else ""}</small></span><em>{int(t["total"])}</em></a>'
                   for t in teams)
    return f'<section class="pf-card"><h2>🛡 {escape(G["profile_title"])}</h2><div class="pf-fys">{rows}</div></section>'


def _share(lang, username):
    import sharecards
    return '<section class="pf-card pf-share">' + sharecards.widget(lang, f"/share/profile/{username}.png?lang={lang}", f"yalla90-{username}") + '</section>'
