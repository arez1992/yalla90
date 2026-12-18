"""Share cards for the three intelligence pillars: Football Awards, Global Power Rankings, Wonderkids Center.

Each card is a PNG in the YALLA90 identity (black, neon lime, white), in two sizes: post 1080x1350 (Instagram/Facebook)
and story 1080x1920 (Stories/TikTok). Only data that is already public on the page is drawn; player photos and club crests
from API-Football only). Cards are cached on disk for 15 minutes. Languages the server has no font for (CJK, Thai,
Devanagari) get English labels; names are drawn as they are.
"""
import hashlib
import time
from datetime import date, datetime
from html import escape
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from share_card import LOGO, crest, fit, font

W = 1080
SIZES = {"post": 1350, "story": 1920}
TTL = 900
CARD_VERSION = "6"          # bump when a card design changes, so browsers fetch the new image
INK, LIME, GOLD, WHITE, MUTE, PANEL = (8, 11, 9), (198, 255, 61), (245, 179, 1), (246, 250, 246), (150, 164, 154), (24, 30, 26)
GREEN, RED = (47, 175, 98), (225, 72, 60)
RTL = ("ar", "ku", "fa")
NO_FONT = ("ja", "ko", "th", "hi")
TEAM_LOGO = "https://media.api-sports.io/football/teams/%s.png"
LEAGUE_LOGO = "https://media.api-sports.io/football/leagues/%s.png"
PLAYER_PHOTO = "https://media.api-sports.io/football/players/%s.png"


def card_lang(lang):
    return "en" if lang in NO_FONT else lang


def _bg(h, accent=LIME):
    img = Image.new("RGB", (W, h), INK)
    glow = Image.new("RGB", (W // 4, h // 4), (0, 0, 0))
    g = ImageDraw.Draw(glow)
    g.ellipse([150, -70, 340, 110], fill=tuple(int(c * .32) for c in accent))
    g.ellipse([-90, h // 4 - 150, 110, h // 4 + 30], fill=(14, 70, 40))
    glow = glow.filter(ImageFilter.GaussianBlur(30)).resize((W, h), Image.BILINEAR)
    img = ImageChops.add(img, glow)
    d = ImageDraw.Draw(img)
    for x in range(-h, W, 54):
        d.line([(x, h), (x + h, 0)], fill=(16, 22, 18), width=2)
    return img


def _brand(img, d, y=60):
    try:
        logo = Image.open(LOGO).convert("RGBA")
        logo.thumbnail((280, 90), Image.LANCZOS)
        img.paste(logo, ((W - logo.width) // 2, y), logo)
        return y + logo.height
    except OSError:
        d.text((W / 2, y + 40), "YALLA90", font=font(64), fill=LIME, anchor="mm")
        return y + 80


def _pill(d, cx, cy, text, f, fg=INK, bg=LIME, pad=26, h=56):
    w = d.textlength(text, font=f) + pad * 2
    d.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], radius=h // 2, fill=bg)
    d.text((cx, cy), text, font=f, fill=fg, anchor="mm")


def _footer(d, h, line):
    d.line([(80, h - 150), (W - 80, h - 150)], fill=(40, 48, 42), width=2)
    d.text((W / 2, h - 102), "YALLA90.APP", font=font(40), fill=WHITE, anchor="mm")
    d.text((W / 2, h - 58), line, font=fit(d, line, 26, W - 160, False), fill=MUTE, anchor="mm")


def _crest(img, url, cx, cy, size, cache, ring=None):
    cache = Path(cache)
    d = ImageDraw.Draw(img)
    r = size // 2
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=WHITE, outline=ring, width=6 if ring else 0)
    c = crest(url, cache, int(size * .72)) if url else None
    if c is not None:
        img.paste(c, (int(cx - c.width / 2), int(cy - c.height / 2)), c if c.mode == "RGBA" else None)


def _cached(url, cache):
    """The cached API-Football image file for url (downloaded once by share_card.crest), or None."""
    if not url:
        return None
    path = Path(cache) / ("crest-" + hashlib.sha256(url.encode()).hexdigest()[:24] + ".png")
    if not path.exists():
        crest(url, Path(cache), 8)
    return path if path.exists() else None


def prefetch(urls, cache):
    """Download the card's API-Football photos and crests in parallel (first render only)."""
    from concurrent.futures import ThreadPoolExecutor
    todo = [u for u in dict.fromkeys(urls) if u]
    if todo:
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(lambda u: _cached(u, cache), todo))


def _photo(img, url, cx, cy, size, cache, ring=LIME, badge=None):
    """A player's API-Football photo in a ring, with his club crest as a small badge; the crest alone if no photo."""
    path = _cached(url, cache)
    d = ImageDraw.Draw(img, "RGBA")
    r = size // 2
    rw = max(3, size // 18)
    if path is None:
        _crest(img, badge, cx, cy, size, cache, ring)
        return
    try:
        ph = Image.open(path).convert("RGBA")
    except Exception:
        _crest(img, badge, cx, cy, size, cache, ring)
        return
    side = min(ph.width, ph.height)
    ph = ph.crop(((ph.width - side) // 2, 0, (ph.width + side) // 2, side)).resize((size * 2, size * 2), Image.LANCZOS)
    bgc = Image.new("RGBA", ph.size, (232, 238, 233, 255))
    bgc.alpha_composite(ph)
    mask = Image.new("L", (size * 2, size * 2), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size * 2 - 1, size * 2 - 1], fill=255)
    bgc = bgc.resize((size, size), Image.LANCZOS)
    mask = mask.resize((size, size), Image.LANCZOS)
    d.ellipse([cx - r - rw, cy - r - rw, cx + r + rw, cy + r + rw], fill=ring)
    img.paste(bgc, (int(cx - r), int(cy - r)), mask)
    if badge:
        b = max(26, int(size * .4))
        bx, by = cx - r * .72, cy + r * .72
        d = ImageDraw.Draw(img, "RGBA")
        d.ellipse([bx - b / 2 - 2, by - b / 2 - 2, bx + b / 2 + 2, by + b / 2 + 2], fill=INK)
        _crest(img, badge, bx, by, b, cache)


def _out(cache, key):
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    out = cache / ("pillar-" + hashlib.sha256(key.encode()).hexdigest()[:24] + ".jpg")
    fresh = out.exists() and time.time() - out.stat().st_mtime < TTL
    return out, fresh


def _dates(a, b):
    a, b = date.fromisoformat(a), date.fromisoformat(b)
    return f"\u2066{a:%d.%m} – {b:%d.%m.%Y}\u2069"


# ---------------------------------------------------------------- Football Awards: Team of the Week
def awards_card(week, lang, fmt, cache, scope="global"):
    import awards
    h = SIZES[fmt]
    lg = card_lang(lang)
    key = f"aw4|{week['week']}|{week.get('model')}|{scope}|{awards.round_label(lg, week, scope)}|{lg}|{fmt}"
    out, fresh = _out(cache, key)
    if fresh:
        return out
    g = week["scopes"][scope]
    prefetch([PLAYER_PHOTO % p["id"] for p in g["xi"]["players"] if p.get("id")] + [p.get("logo") for p in g["xi"]["players"]]
             + [(g.get("player") or {}).get("logo"), (g.get("coach") or {}).get("logo")]
             + ([PLAYER_PHOTO % g["player"]["id"]] if (g.get("player") or {}).get("id") else []), cache)
    img = _bg(h)
    d = ImageDraw.Draw(img, "RGBA")
    y = _brand(img, d, 50 if fmt == "post" else 110) + 26
    # competition banner: league crest + name (or "Global")
    if scope == "global":
        lname, llogo = awards.tr(lg, "global"), None
    else:
        lname = ((week.get("leagues") or {}).get(scope) or {}).get("name") or scope
        llogo = LEAGUE_LOGO % scope
    nf = fit(d, lname, 46, W - 300)
    tw = d.textlength(lname, font=nf)
    bw = tw + (130 if llogo else 80)
    x0 = (W - bw) / 2
    d.rounded_rectangle([x0, y, x0 + bw, y + 84], radius=42, fill=(255, 255, 255, 22), outline=LIME + (170,), width=3)
    rtl = lang in RTL
    if llogo:
        lx = x0 + bw - 46 if rtl else x0 + 46
        _crest(img, llogo, lx, y + 42, 64, cache)
        d = ImageDraw.Draw(img, "RGBA")
        d.text((x0 + 40 + tw / 2 if rtl else x0 + 90 + tw / 2, y + 42), lname, font=nf, fill=WHITE, anchor="mm")
    else:
        d.text((W / 2, y + 42), lname, font=nf, fill=WHITE, anchor="mm")
    y += 104
    totw = awards.tr(lg, "totw").upper()
    rl = awards.round_label(lg, week, scope)
    pf = font(30)
    if rl:
        rl = rl.upper()
        w1, w2 = d.textlength(totw, font=pf) + 52, d.textlength(rl, font=pf) + 52
        gap = 14
        left = (W - w1 - w2 - gap) / 2
        a_c, b_c = (left + w2 + gap + w1 / 2, left + w2 / 2) if rtl else (left + w1 / 2, left + w1 + gap + w2 / 2)
        _pill(d, a_c, y + 24, totw, pf, h=50)
        _pill(d, b_c, y + 24, rl, pf, fg=INK, bg=GOLD, h=50)
    else:
        _pill(d, W / 2, y + 24, totw, pf, h=50)
    sub = f'{_dates(week["from"], week["to"])} · {awards.tr(lg, "matches_n", n=g.get("matches") or week["matches"])}'
    d.text((W / 2, y + 82), sub, font=fit(d, sub, 28, W - 140, False), fill=MUTE, anchor="mm")
    y -= 14
    # pitch
    top = y + 140
    ph = 600 if fmt == "post" else 900
    pitch = Image.new("RGB", (W - 120, ph), (36, 92, 52))
    pd = ImageDraw.Draw(pitch)
    for i in range(8):
        if i % 2:
            pd.rectangle([0, i * ph // 8, W, (i + 1) * ph // 8], fill=(33, 85, 48))
    pd.rectangle([18, 18, W - 138, ph - 18], outline=(255, 255, 255, 90), width=3)
    pd.arc([(W - 120) // 2 - 110, -110, (W - 120) // 2 + 110, 110], 0, 180, fill=(120, 170, 130), width=3)
    pd.rectangle([(W - 120) // 2 - 190, ph - 140, (W - 120) // 2 + 190, ph - 18], outline=(120, 170, 130), width=3)
    mask = Image.new("L", pitch.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, pitch.width, pitch.height], radius=36, fill=255)
    img.paste(pitch, (60, top), mask)
    d = ImageDraw.Draw(img, "RGBA")
    rows = {"F": [], "M": [], "D": [], "G": []}
    for p in g["xi"]["players"]:
        rows[p["pos"]].append(p)
    lines = [k for k in ("F", "M", "D", "G") if rows[k]]
    step = (ph - 60) / len(lines)
    for li, k in enumerate(lines):
        ps = rows[k]
        cy = top + 30 + step * li + step * .42
        for i, p in enumerate(ps):
            cx = 60 + (W - 120) * (i + 1) / (len(ps) + 1)
            ring = GOLD if p["score"] >= 8.5 else LIME
            cs = 80 if fmt == "post" else 116
            _photo(img, PLAYER_PHOTO % p["id"] if p.get("id") else None, cx, cy, cs, cache, ring, p.get("logo"))
            d = ImageDraw.Draw(img, "RGBA")
            rb = font(28)
            txt = f'{p["score"]:.1f}'
            bw = d.textlength(txt, font=rb) + 22
            d.rounded_rectangle([cx + cs // 4, cy - cs // 2 - 12, cx + cs // 4 + bw, cy - cs // 2 + 26], radius=12, fill=GOLD if p["score"] >= 8.5 else LIME)
            d.text((cx + cs // 4 + bw / 2, cy - cs // 2 + 7), txt, font=rb, fill=INK, anchor="mm")
            room = (W - 120) / (len(ps) + 1) - 12
            nm = p["name"]
            if d.textlength(nm, font=font(22)) > room and " " in nm:
                nm = nm.split()[-1]
            nf = fit(d, nm, 24, room)
            nw = d.textlength(nm, font=nf) + 20
            d.rounded_rectangle([cx - nw / 2, cy + cs // 2 + 6, cx + nw / 2, cy + cs // 2 + 40], radius=10, fill=(8, 11, 9, 225))
            d.text((cx, cy + cs // 2 + 23), nm, font=nf, fill=WHITE, anchor="mm")
    # bottom: team score + player of the week (+ coach on stories)
    rtl = lang in RTL
    by = top + ph + 26
    cards = [("score", None), ("player", g.get("player"))] + ([("coach", g.get("coach"))] if fmt == "story" else [])
    cards = [c for c in cards if c[0] == "score" or c[1]]
    ch = 150
    yy = by
    i = 0
    while i < len(cards):
        pair = cards[i:i + 2] if fmt == "post" or i == 0 else cards[i:i + 1]
        pair = cards[i:i + 2]
        n = len(pair)
        gap = 20
        cw = (W - 160 - gap * (n - 1)) / n
        for j, (kind, who) in enumerate(pair):
            jj = n - 1 - j if rtl else j
            x0 = 80 + jj * (cw + gap)
            d.rounded_rectangle([x0, yy, x0 + cw, yy + ch], radius=28, fill=(255, 255, 255, 20), outline=(198, 255, 61, 90) if kind == "player" else (255, 255, 255, 40), width=2)
            if kind == "score":
                lab = awards.tr(lg, "score_label")
                d.text((x0 + cw / 2, yy + 36), lab, font=fit(d, lab, 22, cw - 40, False), fill=MUTE, anchor="mm")
                d.text((x0 + cw / 2, yy + 84), f'{g["xi"]["score"]:.1f}', font=font(60), fill=LIME, anchor="mm")
                fl = awards.tr(lg, "formation", f="\u2066" + g["xi"]["formation"] + "\u2069")
                d.text((x0 + cw / 2, yy + 128), fl, font=fit(d, fl, 22, cw - 40, False), fill=WHITE, anchor="mm")
                continue
            cx = x0 + cw - 62 if rtl else x0 + 62
            if kind == "player" and who.get("id"):
                _photo(img, PLAYER_PHOTO % who["id"], cx, yy + ch / 2, 92, cache, GOLD, who.get("logo"))
            else:
                _crest(img, who.get("logo"), cx, yy + ch / 2, 84, cache, GOLD if kind == "player" else None)
            d = ImageDraw.Draw(img, "RGBA")
            tx = x0 + cw - 124 if rtl else x0 + 124
            an = "rm" if rtl else "lm"
            room = cw - 150
            lab = awards.tr(lg, kind).upper()
            d.text((tx, yy + 38), lab, font=fit(d, lab, 20, room), fill=GOLD if kind == "player" else LIME, anchor=an)
            d.text((tx, yy + 78), who["name"], font=fit(d, who["name"], 32, room), fill=WHITE, anchor=an)
            d.text((tx, yy + 120), f'{who["score"]:.1f}', font=font(34), fill=LIME, anchor=an)
        yy += ch + 20
        i += n
    _footer(d, h, awards.tr(lg, "tagline"))
    img.convert("RGB").save(out, "JPEG", quality=90)
    return out


# ---------------------------------------------------------------- ranked lists (Power Rankings, Wonderkids)
def _list_card(lang, fmt, cache, key, title, subtitle, rows, tagline, accent=LIME, hero=False, hero_label="INDEX", podium=False):
    """rows: [(rank, logo_url, name, sub, value_text, value_0_100, chip_text, chip_rgb)]"""
    h = SIZES[fmt]
    out, fresh = _out(cache, key)
    if fresh:
        return out
    rtl = lang in RTL
    img = _bg(h, accent)
    d = ImageDraw.Draw(img, "RGBA")
    y = _brand(img, d, 56 if fmt == "post" else 110) + 34
    tf = fit(d, title, 66, W - 120)
    d.text((W / 2, y + 40), title, font=tf, fill=WHITE, anchor="mm")
    _pill(d, W / 2, y + 120, subtitle, fit(d, subtitle, 28, W - 220), fg=INK, bg=accent, h=52)
    top = y + 180
    rtl = lang in RTL
    if hero and rows:                     # the No. 1 as a featured card with a large photo
        rank, logo, name, sub, val, frac, chip, chip_c = rows[0]
        hh = 230 if fmt == "post" else 280
        d.rounded_rectangle([60, top + 4, W - 60, top + hh - 10], radius=34, fill=(255, 255, 255, 26), outline=accent + (200,), width=3)
        ps = hh - 70
        px = W - 60 - 40 - ps / 2 if rtl else 60 + 40 + ps / 2
        _photo(img, logo[0], px, top + hh / 2 - 3, int(ps), cache, accent, logo[1])
        d = ImageDraw.Draw(img, "RGBA")
        tx = px - ps / 2 - 34 if rtl else px + ps / 2 + 34
        an = "rm" if rtl else "lm"
        room = W - 60 - 40 - ps - 34 - 230
        d.text((tx, top + 52), f"#{rank}", font=font(34), fill=accent, anchor=an)
        d.text((tx, top + 100), name, font=fit(d, name, 50, room), fill=WHITE, anchor=an)
        d.text((tx, top + 146), sub, font=fit(d, sub, 25, room, False), fill=MUTE, anchor=an)
        if chip:
            cf = fit(d, chip, 22, room)
            cw = d.textlength(chip, font=cf) + 26
            x0 = tx - cw if rtl else tx
            d.rounded_rectangle([x0, top + 172, x0 + cw, top + 206], radius=17, fill=chip_c)
            d.text((x0 + cw / 2, top + 189), chip, font=cf, fill=INK, anchor="mm")
        vx = 110 if rtl else W - 110
        d.text((vx, top + hh / 2 - 18), val, font=font(84), fill=accent, anchor="lm" if rtl else "rm")
        d.text((vx, top + hh / 2 + 40), hero_label, font=fit(d, hero_label, 22, 220, False), fill=MUTE, anchor="lm" if rtl else "rm")
        rows = rows[1:]
        top += hh + 6
    first = 1
    if podium and len(rows) >= 3:          # the top three as a podium: No. 1 in the middle, larger
        ph = 262 if fmt == "post" else 340
        order = (rows[2], rows[0], rows[1]) if rtl else (rows[1], rows[0], rows[2])
        colw = (W - 120 - 24) / 3
        for k, (rank, logo, name, sub, val, frac, chip, chip_c) in enumerate(order):
            x0 = 60 + k * (colw + 12)
            main = rank == 1
            y0 = top + (0 if main else 26)
            d.rounded_rectangle([x0, y0, x0 + colw, top + ph - 8], radius=30, fill=(255, 255, 255, 34 if main else 20),
                                outline=(accent + (210,)) if main else (255, 255, 255, 40), width=3 if main else 2)
            cx = x0 + colw / 2
            d.text((cx, y0 + 34), f"#{rank}", font=font(30 if main else 26), fill=accent if main else MUTE, anchor="mm")
            cs = (100 if main else 84) if fmt == "post" else (120 if main else 100)
            _crest(img, logo, cx, y0 + 56 + cs / 2, cs, cache, accent if main else None)
            d = ImageDraw.Draw(img, "RGBA")
            ny = y0 + 74 + cs
            d.text((cx, ny), name, font=fit(d, name, 32 if main else 28, colw - 28), fill=WHITE, anchor="mm")
            d.text((cx, ny + 46), val, font=font(52 if main else 42), fill=accent if main else WHITE, anchor="mm")
            if chip:                       # movement chip in the column's top corner
                cf = font(18)
                cw = d.textlength(chip, font=cf) + 18
                xr = x0 + 14 if rtl else x0 + colw - 14 - cw
                d.rounded_rectangle([xr, y0 + 20, xr + cw, y0 + 46], radius=13, fill=chip_c)
                d.text((xr + cw / 2, y0 + 33), chip, font=cf, fill=INK, anchor="mm")
        rows = rows[3:]
        first = 4
        top += ph + 4
    n = len(rows)
    rh = min(100, (h - top - 190) / max(n, 1))
    for i, (rank, logo, name, sub, val, frac, chip, chip_c) in enumerate(rows):
        i += first - 1 if (podium and first > 1) else (1 if hero else 0)
        ry = top + (i - (first - 1 if (podium and first > 1) else (1 if hero else 0))) * rh
        hi = i < 3
        d.rounded_rectangle([60, ry + 6, W - 60, ry + rh - 6], radius=24, fill=(255, 255, 255, 30 if hi else 16),
                            outline=(accent + (150,)) if i == 0 else None, width=3 if i == 0 else 0)
        cy = ry + rh / 2
        rx, lx, nx, vx = (W - 100, W - 190, W - 250, 110) if rtl else (100, 190, 250, W - 100)
        d.text((rx, cy), str(rank), font=font(40 if hi else 34), fill=accent if hi else MUTE, anchor="mm")
        if isinstance(logo, tuple):
            _photo(img, logo[0], lx, cy, int(rh * .74), cache, accent if hi else (255, 255, 255, 70), logo[1])
            d = ImageDraw.Draw(img, "RGBA")
        elif logo:
            _crest(img, logo, lx, cy, int(rh * .62), cache)
            d = ImageDraw.Draw(img, "RGBA")
        an = "rm" if rtl else "lm"
        vf = font(42)
        van = "lm" if rtl else "rm"
        d.text((vx, cy - 2), val, font=vf, fill=accent if hi else WHITE, anchor=van)
        vw = d.textlength(val, font=vf)
        room = abs(vx - nx) - vw - 30
        if chip:
            cf = fit(d, chip, 21, 230)
            cw = d.textlength(chip, font=cf) + 22
            x0 = vx + vw + 16 if rtl else vx - vw - 16 - cw
            d.rounded_rectangle([x0, cy - 16, x0 + cw, cy + 14], radius=15, fill=chip_c)
            d.text((x0 + cw / 2, cy - 1), chip, font=cf, fill=INK, anchor="mm")
            room -= cw + 16
        d.text((nx, cy - 16), name, font=fit(d, name, 34, room), fill=WHITE, anchor=an)
        d.text((nx, cy + 15), sub, font=fit(d, sub, 22, room, False), fill=MUTE, anchor=an)
        if frac is not None and not podium:
            x0, x1 = min(nx, vx), max(nx, vx)
            yb = ry + rh - 10
            d.rounded_rectangle([x0, yb, x1, yb + 4], radius=2, fill=(255, 255, 255, 26))
            span = (x1 - x0) * max(0, min(1, frac / 100))
            d.rounded_rectangle([x1 - span, yb, x1, yb + 4] if rtl else [x0, yb, x0 + span, yb + 4], radius=2, fill=accent + (220,))
    _footer(d, h, tagline)
    img.convert("RGB").save(out, "JPEG", quality=90)
    return out


def power_card(data, lang, fmt, cache):
    import power
    lg = card_lang(lang)
    rows = power.main_rows(data)[:10 if fmt == "post" else 12]
    day = data["at"][:10]
    items = []
    for r in rows:
        mv = r.get("move")
        chip, col = (None, None) if mv is None else (("=", MUTE) if mv == 0 else ((f"▲ {mv}" if mv > 0 else f"▼ {-mv}"), GREEN if mv > 0 else RED))
        items.append((r["rank"], r.get("logo") or TEAM_LOGO % r["id"], r["name"], f'{r["country"]} · {r["league_name"]}', f'{r["idx"]:.1f}', r["idx"], chip, col))
    key = f"pw2|{data['at'][:13]}|{lg}|{fmt}"
    title = power.tr(lg, "h1b")
    sub = f'{power.tr(lg, "top10")} · {day[8:10]}.{day[5:7]}.{day[:4]}'
    return _list_card(lang, fmt, cache, key, title, sub, items, power.tr(lg, "by") + " · " + power.tr(lg, "motto"), podium=True)


CLASS_RGB = {"c_gen": LIME, "c_elite": (134, 239, 172), "c_high": (147, 197, 253), "c_rising": (253, 230, 138), "c_prom": (229, 231, 235), "c_dev": (229, 231, 235)}


def wonderkids_card(rows, lang, fmt, cache):
    import wonderkids
    lg = card_lang(lang)
    off = [r for r in rows if r["official"]][:8 if fmt == "post" else 12]
    items = [(r["rank"], (PLAYER_PHOTO % r["id"] if r.get("id") else None, TEAM_LOGO % r["team"] if r.get("team") else None), r["name"],
              " · ".join(x for x in (wonderkids.tr(lg, "age_n", n=r["age"]), r["team_name"], r["nat"]) if x),
              f'{r["idx"]:.1f}', r["idx"], wonderkids.tr(lg, r["cls"]), CLASS_RGB.get(r["cls"], LIME)) for r in off]
    prefetch([x for it in items for x in it[1]], cache)
    stamp = time.strftime("%Y-%m-%d")
    key = f"wk3|{stamp}|{off[0]['idx'] if off else 0}|{lg}|{fmt}"
    title = wonderkids.tr(lg, "title").upper() if lg != "ku" and lg not in RTL else wonderkids.tr(lg, "title")
    sub = f'TOP {len(off)} · {time.strftime("%d.%m.%Y")}'
    return _list_card(lang, fmt, cache, key, title, sub, items, wonderkids.tr(lg, "tagline"), hero=True,
                      hero_label=wonderkids.tr(lg, "talent_index"))


# ---------------------------------------------------------------- page widget (button + sheet with preview, save, share)
LABELS = {"en": ("Share card", "Save image", "Share", "Post", "Story"), "ku": ("کارتی هاوبەشکردن", "پاشەکەوتکردنی وێنە", "هاوبەشکردن", "پۆست", "ستۆری"),
          "ar": ("بطاقة المشاركة", "حفظ الصورة", "مشاركة", "منشور", "ستوري"), "es": ("Tarjeta para compartir", "Guardar imagen", "Compartir", "Post", "Story"),
          "pt": ("Cartão para partilhar", "Guardar imagem", "Partilhar", "Post", "Story"), "fr": ("Carte à partager", "Enregistrer l'image", "Partager", "Post", "Story"),
          "tr": ("Paylaşım kartı", "Görseli kaydet", "Paylaş", "Gönderi", "Hikâye"), "fa": ("کارت اشتراک", "ذخیره تصویر", "اشتراک", "پست", "استوری"),
          "id": ("Kartu bagikan", "Simpan gambar", "Bagikan", "Post", "Story"), "hi": ("शेयर कार्ड", "इमेज सेव करें", "शेयर करें", "पोस्ट", "स्टोरी"),
          "de": ("Share-Karte", "Bild speichern", "Teilen", "Post", "Story"), "it": ("Card da condividere", "Salva immagine", "Condividi", "Post", "Storia"),
          "nl": ("Deelkaart", "Afbeelding opslaan", "Delen", "Post", "Story"), "ja": ("シェアカード", "画像を保存", "シェア", "投稿", "ストーリー"),
          "ko": ("공유 카드", "이미지 저장", "공유", "게시물", "스토리"), "pl": ("Karta do udostępnienia", "Zapisz obraz", "Udostępnij", "Post", "Relacja"),
          "sv": ("Delningskort", "Spara bild", "Dela", "Inlägg", "Story"), "vi": ("Thẻ chia sẻ", "Lưu ảnh", "Chia sẻ", "Bài đăng", "Story"),
          "th": ("การ์ดแชร์", "บันทึกรูป", "แชร์", "โพสต์", "สตอรี่"), "no": ("Delingskort", "Lagre bilde", "Del", "Innlegg", "Story")}

WIDGET_CSS = """
.sc-btn{display:flex;align-items:center;justify-content:center;gap:10px;width:100%;min-height:54px;border-radius:16px;border:0;cursor:pointer;
font:inherit;font-weight:900;font-size:16px;color:#0b0f0c;background:linear-gradient(90deg,#c6ff3d,#7fd34e);box-shadow:0 10px 24px #7fd34e40}
.sc-btn svg{width:20px;height:20px}
.sc-sheet{position:fixed;inset:0;z-index:90;background:#000c;display:flex;align-items:flex-end;justify-content:center}.sc-sheet[hidden]{display:none}
.sc-box{width:100%;max-width:520px;max-height:96vh;overflow:auto;background:#0b0f0c;color:#fff;border-radius:24px 24px 0 0;padding:14px 16px 22px;display:grid;gap:12px}
.sc-top{display:flex;justify-content:space-between;align-items:center}.sc-top b{font-size:16px}.sc-top button{width:40px;height:40px;border-radius:50%;border:0;background:#ffffff1a;color:#fff;font-size:20px}
.sc-fmt{display:flex;gap:6px;background:#ffffff12;border-radius:999px;padding:4px}.sc-fmt button{flex:1;min-height:38px;border-radius:999px;border:0;background:none;color:#ffffffb0;font-weight:800}
.sc-fmt button[aria-pressed=true]{background:#c6ff3d;color:#0b0f0c}
.sc-img{display:grid;place-items:center;min-height:240px;background:#ffffff08;border-radius:16px;overflow:hidden}.sc-img img{width:100%;height:auto;display:block}
.sc-acts{display:grid;grid-template-columns:1fr 1fr;gap:8px}.sc-acts a,.sc-acts button{display:flex;align-items:center;justify-content:center;min-height:50px;border-radius:14px;font-weight:900;font-size:15px;text-decoration:none;border:0;cursor:pointer}
.sc-acts a{background:#ffffff1a;color:#fff}.sc-acts button{background:#c6ff3d;color:#0b0f0c}
"""
ICON = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<rect x="3" y="3" width="18" height="18" rx="4"/><circle cx="9" cy="9" r="2"/><path d="m21 15-5-5L5 21"/></svg>')


def widget(lang, src, name):
    """Button + bottom sheet: preview the card, switch post/story, save the PNG or share it (Web Share with the file).
    window.y90card(src, name, label) switches the card (e.g. to the league the visitor picked)."""
    t = LABELS.get(lang) or LABELS["en"]
    return (f'<style>{WIDGET_CSS}</style><button class="sc-btn" type="button" id="scOpen">{ICON}<span>{escape(t[0])}<bdi id="scLbl"></bdi></span></button>'
            f'<div class="sc-sheet" id="scSheet" hidden role="dialog" aria-modal="true" aria-label="{escape(t[0], quote=True)}"><div class="sc-box">'
            f'<div class="sc-top"><b>{escape(t[0])}</b><button type="button" id="scClose" aria-label="×">×</button></div>'
            f'<div class="sc-fmt"><button type="button" data-f="post" aria-pressed="true">{escape(t[3])} · 4:5</button><button type="button" data-f="story" aria-pressed="false">{escape(t[4])} · 9:16</button></div>'
            f'<div class="sc-img"><img id="scImg" alt="" decoding="async"></div>'
            f'<div class="sc-acts"><a id="scSave" download="{escape(name, quote=True)}.jpg">↓ {escape(t[1])}</a><button type="button" id="scShare">↗ {escape(t[2])}</button></div></div></div>'
            "<script>(()=>{const S=document.getElementById('scSheet'),I=document.getElementById('scImg'),A=document.getElementById('scSave');let f='post';"
            f"let src={_js(src)},nm={_js(name)};"
            "const url=()=>src+(src.includes('?')?'&':'?')+'f='+f+'&v=" + CARD_VERSION + "';"
            "const show=()=>{I.src=url();A.href=url();A.download=nm+'-'+f+'.jpg'};"
            "window.y90card=(s,n,l)=>{src=s;nm=n;const L=document.getElementById('scLbl');if(L)L.textContent=l?' · '+l:'';if(!S.hidden)show()};"
            "document.getElementById('scOpen').onclick=()=>{S.hidden=false;show()};document.getElementById('scClose').onclick=()=>S.hidden=true;"
            "S.addEventListener('click',e=>{if(e.target===S)S.hidden=true});"
            "S.querySelectorAll('[data-f]').forEach(b=>b.onclick=()=>{f=b.dataset.f;S.querySelectorAll('[data-f]').forEach(x=>x.setAttribute('aria-pressed',x===b));show()});"
            "document.getElementById('scShare').onclick=async()=>{try{const r=await fetch(url());const bl=await r.blob();const file=new File([bl],nm+'.jpg',{type:'image/jpeg'});"
            "if(navigator.canShare&&navigator.canShare({files:[file]})){await navigator.share({files:[file],title:document.title,url:location.href});return}"
            "if(navigator.share){await navigator.share({title:document.title,url:location.href});return}A.click()}catch(e){}}})()</script>")


def _js(s):
    import json
    return json.dumps(s)


# ---------------------------------------------------------------- Full-time result card (Telegram and sharing)
def result_card(data, match, facts, pick, hit, cache):
    """A finished match: FULL TIME, crests, final score, every scorer (from the published report) and our pick ✓/✗.
    pick: the pick in words or None; hit: True/False/None. English (the Telegram channel's language)."""
    import league_seo
    ng = sum(1 for e in (facts or {}).get("events") or [] if e.get("code") in ("goal", "pen", "own"))
    hg, ag = (facts or {}).get("score") or [match.get("hg"), match.get("ag")]
    out, fresh = _out(cache, f'ft2|{match["id"]}|{hg}|{ag}|{ng}|{pick}|{hit}')
    if fresh:
        return out
    h = SIZES["post"]
    img = _bg(h, GREEN if hit else RED if hit is False else LIME)
    d = ImageDraw.Draw(img, "RGBA")
    y = _brand(img, d, 56)
    _pill(d, W / 2, y + 58, "FULL TIME", font(34))
    league = ((data.get("leagues") or {}).get(str(match["league"])) or {}).get("name", "")
    when = datetime.fromisoformat(match["kickoff"].replace("Z", "+00:00"))
    sub = f"{league}  ·  {when:%d %b %Y}".strip(" ·")
    f = fit(d, sub, 30, W - 300, False)
    tw = d.textlength(sub, font=f)
    bw, cy0 = tw + 112, y + 124
    x0 = (W - bw) / 2
    d.rounded_rectangle([x0, cy0 - 32, x0 + bw, cy0 + 32], radius=32, fill=(255, 255, 255, 20), outline=LIME + (150,), width=2)
    _crest(img, LEAGUE_LOGO % match["league"], x0 + 36, cy0, 52, cache)
    d = ImageDraw.Draw(img, "RGBA")
    d.text((x0 + 74, cy0), sub, font=f, fill=WHITE, anchor="lm")

    teams = data.get("teams") or {}
    cy = y + 300
    for team, cx in ((match["hk"], 220), (match["ak"], W - 220)):
        fields = teams.get(str(team), [team])
        _crest(img, fields[4] if len(fields) > 4 else TEAM_LOGO % team, cx, cy, 200, cache)
        name = league_seo.names(data, team)
        d.text((cx, cy + 140), name, font=fit(d, name, 38, 380), fill=WHITE, anchor="mm")
    d.text((W / 2, cy - 6), f"{hg} – {ag}", font=font(130), fill=WHITE, anchor="mm")
    if (facts or {}).get("pen") and None not in facts["pen"]:
        d.text((W / 2, cy + 80), f'({facts["pen"][0]}–{facts["pen"][1]} pens)', font=font(28, False), fill=MUTE, anchor="mm")

    scorers = {}
    for e in (facts or {}).get("events") or []:
        if e.get("code") in ("goal", "pen", "own"):
            mark = f'{e["min"]}\'' + (" (P)" if e["code"] == "pen" else " (OG)" if e["code"] == "own" else "")
            scorers.setdefault((e["side"], e["player"]), []).append(mark)
    lines = {"home": [], "away": []}
    for (side, name), mins in scorers.items():
        lines.setdefault(side, []).append(f'{name}  {" ".join(mins)}')
    top = cy + 210
    rows = max(len(lines["home"]), len(lines["away"]))
    if rows:
        lh = max(30, min(44, 300 // rows))
        fs = 30 if lh >= 40 else 25
        d.line([(80, top - 20), (W - 80, top - 20)], fill=(40, 48, 42), width=2)
        for side, x, anchor in (("home", 90, "lm"), ("away", W - 90, "rm")):
            for i, text in enumerate(lines[side]):
                yy = top + 10 + i * lh
                bx = x - 2 if anchor == "lm" else x - 12
                d.ellipse([bx, yy - 6, bx + 14, yy + 8], fill=LIME)
                tx = x + 26 if anchor == "lm" else x - 26
                d.text((tx, yy), text, font=fit(d, text, fs, 420, False), fill=WHITE, anchor=anchor)
        top += 30 + rows * lh

    if pick and hit is not None:                       # our pick, checked against the final score
        py = min(max(top + 50, cy + 300), h - 390)
        color = GREEN if hit else RED
        d.rounded_rectangle([80, py, W - 80, py + 196], radius=34, fill=PANEL, outline=color, width=4)
        d.text((W / 2, py + 40), "YALLA90 PICK", font=font(26), fill=MUTE, anchor="mm")
        d.text((W / 2, py + 90), pick, font=fit(d, pick, 42, W - 240), fill=WHITE, anchor="mm")
        verdict = "CORRECT" if hit else "MISSED"
        vf = font(30)
        vw = d.textlength(verdict, font=vf) + 110
        d.rounded_rectangle([(W - vw) / 2, py + 128, (W + vw) / 2, py + 174], radius=22, fill=color)
        ix, iy = (W - vw) / 2 + 34, py + 151
        if hit:
            d.line([(ix - 10, iy), (ix - 2, iy + 9), (ix + 13, iy - 10)], fill=WHITE, width=6, joint="curve")
        else:
            d.line([(ix - 9, iy - 9), (ix + 9, iy + 9)], fill=WHITE, width=6)
            d.line([(ix - 9, iy + 9), (ix + 9, iy - 9)], fill=WHITE, width=6)
        d.text((W / 2 + 22, iy), verdict, font=vf, fill=WHITE, anchor="mm")
    _footer(d, h, "Match reports, stats and the next predictions")
    tmp = out.with_suffix(".tmp")
    img.convert("RGB").save(tmp, "JPEG", quality=88)
    tmp.replace(out)
    return out


# ---------------------------------------------------------------- Telegram channel cards (English, post size)
def _team(data, key):
    import league_seo
    fields = (data.get("teams") or {}).get(str(key)) or [str(key)]
    return league_seo.names(data, key), (fields[4] if len(fields) > 4 and fields[4] else TEAM_LOGO % key)


def _tg_head(img, d, pill, sub, accent=LIME, lid=None, cache=None):
    y = _brand(img, d, 50)
    _pill(d, W / 2, y + 52, pill, font(32), bg=accent)
    if sub and lid and cache and str(lid).isdigit():
        # competition chip: the league's own logo on a white disc, then the line, in one glass capsule
        f = fit(d, sub, 32, W - 320)
        tw = d.textlength(sub, font=f)
        bw, cy = tw + 132, y + 128
        x0 = (W - bw) / 2
        d.rounded_rectangle([x0, cy - 40, x0 + bw, cy + 40], radius=40, fill=(255, 255, 255, 22), outline=accent + (160,), width=2)
        _crest(img, LEAGUE_LOGO % lid, x0 + 44, cy, 66, cache)
        d = ImageDraw.Draw(img, "RGBA")
        d.text((x0 + 90, cy), sub, font=f, fill=WHITE, anchor="lm")
        return y + 180
    if sub:
        d.text((W / 2, y + 112), sub, font=fit(d, sub, 28, W - 160, False), fill=MUTE, anchor="mm")
    return y + 160


def _save(img, out):
    tmp = out.with_suffix(".tmp")
    img.convert("RGB").save(tmp, "JPEG", quality=88)
    tmp.replace(out)
    return out


def match_list_card(data, title, sub, rows, footer, cache, summary=None, lid=None):
    """rows: [{"hk", "ak", "mid": "18:00" or "2–1", "tag": "FREE"/"PREMIUM"/None, "hit": True/False/None}]"""
    key = "tgl3|" + title + sub + repr(rows) + repr(summary) + repr(lid)
    out, fresh = _out(cache, key)
    if fresh:
        return out
    h = SIZES["post"]
    img = _bg(h)
    d = ImageDraw.Draw(img, "RGBA")
    y = _tg_head(img, d, title, sub, lid=lid, cache=cache)
    rows = rows[:12]
    bottom = h - 170 - (120 if summary else 0)
    rh = min(110, (bottom - y) // max(1, len(rows)))
    y += max(0, (bottom - y - rh * len(rows)) // 2)       # centre a short list
    prefetch([_team(data, r[k])[1] for r in rows for k in ("hk", "ak")], cache)
    cs = int(rh * .5)
    for i, r in enumerate(rows):
        ry = y + i * rh + rh // 2
        d.rounded_rectangle([60, ry - rh // 2 + 5, W - 60, ry + rh // 2 - 5], radius=18, fill=PANEL)
        hn, hl = _team(data, r["hk"])
        an, al = _team(data, r["ak"])
        _crest(img, hl, 110, ry, cs, cache)
        _crest(img, al, W - 110, ry, cs, cache)
        d = ImageDraw.Draw(img, "RGBA")
        fs = 28 if rh >= 80 else 23
        d.text((150, ry), hn, font=fit(d, hn, fs, 300), fill=WHITE, anchor="lm")
        d.text((W - 150, ry), an, font=fit(d, an, fs, 300), fill=WHITE, anchor="rm")
        color = GREEN if r.get("hit") else RED if r.get("hit") is False else WHITE
        d.text((W / 2, ry - (10 if r.get("tag") else 0)), r["mid"], font=font(fs + 4), fill=color, anchor="mm")
        if r.get("tag"):
            d.text((W / 2, ry + 20), r["tag"], font=font(16), fill=LIME if r["tag"] == "FREE" else GOLD, anchor="mm")
    if summary:
        sy = h - 250
        d.rounded_rectangle([140, sy, W - 140, sy + 92], radius=46, fill=LIME)
        d.text((W / 2, sy + 46), summary, font=fit(d, summary, 38, W - 340), fill=INK, anchor="mm")
    _footer(d, h, footer)
    return _save(img, out)


def lineups_card(data, m, teams, league, cache):
    """teams: [(team id, name, formation, coach, [11 names])] home first."""
    out, fresh = _out(cache, "tgx3|" + repr((m["id"], teams)))
    if fresh:
        return out
    h = SIZES["post"]
    img = _bg(h)
    d = ImageDraw.Draw(img, "RGBA")
    y = _tg_head(img, d, "CONFIRMED LINE-UPS", league, lid=m.get("league"), cache=cache)
    for i, (tid, name, formation, coach, xi) in enumerate(teams[:2]):
        cx = W // 4 if i == 0 else 3 * W // 4
        _crest(img, _team(data, m["hk"] if i == 0 else m["ak"])[1], cx, y + 70, 120, cache)
        d = ImageDraw.Draw(img, "RGBA")
        d.text((cx, y + 160), name, font=fit(d, name, 34, 460), fill=WHITE, anchor="mm")
        if formation:
            _pill(d, cx, y + 210, formation, font(24), h=40, pad=18)
        d.rounded_rectangle([cx - 245, y + 245, cx + 245, y + 245 + 11 * 54 + 20], radius=22, fill=PANEL)
        for j, p in enumerate(xi[:11]):
            yy = y + 273 + j * 54
            d.text((cx - 215, yy), str(j + 1), font=font(22), fill=LIME, anchor="lm")
            d.text((cx - 175, yy), p, font=fit(d, p, 26, 400, False), fill=WHITE, anchor="lm")
        if coach:
            d.text((cx, y + 245 + 11 * 54 + 50), f"Coach: {coach}", font=fit(d, f"Coach: {coach}", 22, 470, False), fill=MUTE, anchor="mm")
    _footer(d, h, "Predict the score and join the live discussion")
    return _save(img, out)


def kickoff_card(data, m, league, venue, cache):
    out, fresh = _out(cache, "tgk3|" + repr((m["id"], venue)))
    if fresh:
        return out
    h = SIZES["post"]
    img = _bg(h, GREEN)
    d = ImageDraw.Draw(img, "RGBA")
    y = _tg_head(img, d, "KICK-OFF", league, accent=GREEN, lid=m.get("league"), cache=cache)
    cy = y + 260
    for key, cx in ((m["hk"], 260), (m["ak"], W - 260)):
        name, logo = _team(data, key)
        _crest(img, logo, cx, cy, 260, cache)
        d = ImageDraw.Draw(img, "RGBA")
        d.text((cx, cy + 180), name, font=fit(d, name, 42, 440), fill=WHITE, anchor="mm")
    d.text((W / 2, cy), "VS", font=font(80), fill=LIME, anchor="mm")
    if venue:
        d.text((W / 2, cy + 280), venue, font=fit(d, venue, 30, W - 200, False), fill=MUTE, anchor="mm")
    by = h - 420
    d.ellipse([W / 2 - 150, by + 18, W / 2 - 126, by + 42], fill=RED)
    d.text((W / 2 + 14, by + 30), "LIVE NOW", font=font(40), fill=WHITE, anchor="mm")
    d.text((W / 2, by + 100), "Live score · Live discussion · Fan predictions", font=fit(d, "Live score · Live discussion · Fan predictions", 28, W - 200, False), fill=MUTE, anchor="mm")
    _footer(d, h, "Follow the match live on YALLA90")
    return _save(img, out)


def number_card(title, big, line, sub, cache, accent=LIME):
    out, fresh = _out(cache, "tgn1|" + repr((title, big, line, sub)))
    if fresh:
        return out
    h = SIZES["post"]
    img = _bg(h, accent)
    d = ImageDraw.Draw(img, "RGBA")
    y = _tg_head(img, d, title, sub)
    d.text((W / 2, y + 300), big, font=font(230), fill=accent, anchor="mm")
    d.text((W / 2, y + 480), line, font=fit(d, line, 44, W - 160), fill=WHITE, anchor="mm")
    d.text((W / 2, y + 560), "Every pick is published before kick-off", font=font(28, False), fill=MUTE, anchor="mm")
    d.text((W / 2, y + 600), "and checked against the official result.", font=font(28, False), fill=MUTE, anchor="mm")
    _footer(d, h, "Free predictions every day on YALLA90")
    return _save(img, out)


def fans_card(rows, sub, cache):
    """rows: [{"name", "points"}] top 3 (public names only)."""
    out, fresh = _out(cache, "tgf1|" + repr((rows, sub)))
    if fresh:
        return out
    h = SIZES["post"]
    img = _bg(h, GOLD)
    d = ImageDraw.Draw(img, "RGBA")
    y = _tg_head(img, d, "FAN LEADERBOARD", sub, accent=GOLD)
    tag = "Predict the scores · Climb the table · Win Premium days"
    d.text((W / 2, y + 10), tag, font=fit(d, tag, 26, W - 160, False), fill=MUTE, anchor="mm")
    base = h - 190
    for place, cx, hgt in ((0, W // 2, 380), (1, W // 2 - 320, 300), (2, W // 2 + 320, 250)):
        if place >= len(rows):
            continue
        r = rows[place]
        color = (GOLD, (200, 205, 210), (205, 127, 50))[place]
        top = base - hgt
        d.rounded_rectangle([cx - 145, top, cx + 145, base], radius=24, fill=PANEL, outline=color, width=4)
        d.text((cx, top + 62), str(place + 1), font=font(86), fill=color, anchor="mm")
        d.text((cx, top + 140), r["name"], font=fit(d, r["name"], 32, 260), fill=WHITE, anchor="mm")
        d.text((cx, top + 185), f'{r["points"]} pts', font=font(30), fill=color, anchor="mm")
        d.ellipse([cx - 66, top - 160, cx + 66, top - 28], fill=color)
        d.text((cx, top - 94), (r["name"] or "?")[0].upper(), font=font(68), fill=INK, anchor="mm")
        if place == 0:
            d.polygon([(cx - 50, top - 168), (cx - 56, top - 214), (cx - 26, top - 190), (cx, top - 226),
                       (cx + 26, top - 190), (cx + 56, top - 214), (cx + 50, top - 168)], fill=GOLD)
    _footer(d, h, "Fan predictions on every match at YALLA90")
    return _save(img, out)


def live_card(data, m, title, hg, ag, minute, scorer, league, cache, accent=LIME):
    """GOAL! / HALF-TIME card: crests, the live score, the minute and the scorer."""
    out, fresh = _out(cache, "tgg3|" + repr((m["id"], title, hg, ag, minute, scorer)))
    if fresh:
        return out
    h = SIZES["post"]
    img = _bg(h, accent)
    d = ImageDraw.Draw(img, "RGBA")
    y = _tg_head(img, d, title, league, accent=accent, lid=m.get("league"), cache=cache)
    cy = y + 250
    for key, cx in ((m["hk"], 190), (m["ak"], W - 190)):
        name, logo = _team(data, key)
        _crest(img, logo, cx, cy, 190, cache)
        d = ImageDraw.Draw(img, "RGBA")
        d.text((cx, cy + 145), name, font=fit(d, name, 38, 300), fill=WHITE, anchor="mm")
    d.text((W / 2, cy - 10), f"{hg} – {ag}", font=font(112), fill=WHITE, anchor="mm")
    if minute:
        _pill(d, W / 2, cy + 95, f"{minute}'", font(30), fg=WHITE, bg=RED if title != "HALF-TIME" else PANEL, h=52)
    if scorer:
        sy = cy + 300
        d.rounded_rectangle([140, sy, W - 140, sy + 110], radius=55, fill=PANEL, outline=accent, width=3)
        d.text((W / 2, sy + 55), scorer, font=fit(d, scorer, 44, W - 420), fill=WHITE, anchor="mm")
    by = h - 330
    d.text((W / 2, by), "Live score · Live discussion · Fan predictions", font=fit(d, "Live score · Live discussion · Fan predictions", 30, W - 200, False), fill=MUTE, anchor="mm")
    _footer(d, h, "Follow the match live on YALLA90")
    return _save(img, out)


def transfer_card(player, frm, frm_logo, to, to_logo, fee, cache, photo=None):
    out, fresh = _out(cache, "tgt1|" + repr((player, frm, to, fee, photo)))
    if fresh:
        return out
    h = SIZES["post"]
    img = _bg(h, GOLD)
    d = ImageDraw.Draw(img, "RGBA")
    y = _tg_head(img, d, "OFFICIAL TRANSFER", "Confirmed by the club", accent=GOLD)
    if photo:
        _photo(img, photo, W // 2, y + 170, 250, cache, ring=GOLD)
        y += 320
    else:
        y += 140
    d = ImageDraw.Draw(img, "RGBA")
    d.text((W / 2, y + 40), player, font=fit(d, player, 64, W - 140), fill=WHITE, anchor="mm")
    cy = y + 300
    for name, logo, cx in ((frm, frm_logo, 250), (to, to_logo, W - 250)):
        _crest(img, logo, cx, cy, 200, cache)
        d = ImageDraw.Draw(img, "RGBA")
        d.text((cx, cy + 150), name or "—", font=fit(d, name or "—", 34, 400), fill=WHITE, anchor="mm")
    d.polygon([(W / 2 - 50, cy - 30), (W / 2 + 20, cy - 30), (W / 2 + 20, cy - 60), (W / 2 + 80, cy), (W / 2 + 20, cy + 60),
               (W / 2 + 20, cy + 30), (W / 2 - 50, cy + 30)], fill=GOLD)
    if fee:
        _pill(d, W / 2, cy + 270, fee, font(34), bg=GOLD)
    _footer(d, h, "Every confirmed transfer on YALLA90")
    return _save(img, out)


def history_card(comp, year, winner, score, runner, host, note, cache, today=False):
    out, fresh = _out(cache, "tgh1|" + repr((comp, year, winner, score, runner, host, today)))
    if fresh:
        return out
    h = SIZES["post"]
    img = _bg(h, GOLD)
    d = ImageDraw.Draw(img, "RGBA")
    y = _tg_head(img, d, "ON THIS DAY" if today else "FOOTBALL HISTORY", f"{comp} final · {year}", accent=GOLD)
    d.text((W / 2, y + 170), str(year), font=font(200), fill=(255, 255, 255, 40), anchor="mm")
    cy = y + 420
    d.text((W / 2, cy - 125), winner, font=fit(d, winner, 70, W - 140), fill=GOLD, anchor="mm")
    d.text((W / 2, cy + 10), score or "", font=font(110), fill=WHITE, anchor="mm")
    d.text((W / 2, cy + 140), runner, font=fit(d, runner, 50, W - 140), fill=WHITE, anchor="mm")
    if host:
        line = f"Final played in {host}" + (f" · {note}" if note else "")
        d.text((W / 2, cy + 225), line, font=fit(d, line, 28, W - 160, False), fill=MUTE, anchor="mm")
    _pill(d, W / 2, h - 300, f"{winner.upper()} WIN THE {comp.upper()}", fit(d, f"{winner.upper()} WIN THE {comp.upper()}", 30, W - 260), bg=GOLD)
    _footer(d, h, "Every final, every champion on YALLA90")
    return _save(img, out)


def compare_card(a, b, league, cache, title="PLAYER COMPARISON"):
    """a, b: {"name", "photo", "team_logo", "rows": [(label, va, vb)]} — values as shown on the site.
    For "Position" the smaller number is the better one."""
    out, fresh = _out(cache, "tgc2|" + repr((a, b, league, title)))
    if fresh:
        return out
    h = SIZES["post"]
    img = _bg(h)
    d = ImageDraw.Draw(img, "RGBA")
    y = _tg_head(img, d, title, league)
    prefetch([a.get("photo"), b.get("photo"), a.get("team_logo"), b.get("team_logo")], cache)
    for p, cx in ((a, 260), (b, W - 260)):
        _photo(img, p.get("photo"), cx, y + 140, 220, cache, badge=p.get("team_logo"))
        d = ImageDraw.Draw(img, "RGBA")
        d.text((cx, y + 290), p["name"], font=fit(d, p["name"], 38, 420), fill=WHITE, anchor="mm")
    d.text((W / 2, y + 140), "VS", font=font(64), fill=LIME, anchor="mm")
    ty = y + 360
    rows = a["rows"]
    d.rounded_rectangle([70, ty, W - 70, ty + 40 + len(rows) * 96], radius=26, fill=PANEL)
    for i, (label, va, vb) in enumerate(rows):
        ry = ty + 68 + i * 96
        nums = [v for v in (va, vb) if isinstance(v, (int, float))]
        best = (min(nums) if label in ("Position",) else max(nums)) if len(nums) == 2 and va != vb else None
        for v, x, anchor in ((va, 120, "lm"), (vb, W - 120, "rm")):
            txt = "—" if v is None else (f"{v:g}" if isinstance(v, float) else str(v))
            d.text((x, ry), txt, font=font(46), fill=LIME if best is not None and v == best else WHITE, anchor=anchor)
        d.text((W / 2, ry), label, font=font(28, False), fill=MUTE, anchor="mm")
    _footer(d, h, "Compare any two players on YALLA90")
    return _save(img, out)


def leaders_card(title, league, rows, cache):
    """rows: [{"name", "photo", "team_logo", "team", "value", "unit"}] top 5."""
    out, fresh = _out(cache, "tgs1|" + repr((title, league, rows)))
    if fresh:
        return out
    h = SIZES["post"]
    img = _bg(h)
    d = ImageDraw.Draw(img, "RGBA")
    y = _tg_head(img, d, title, league)
    prefetch([r.get("photo") for r in rows] + [r.get("team_logo") for r in rows], cache)
    rh = 168
    y += max(0, (h - 200 - y - rh * len(rows)) // 2)
    for i, r in enumerate(rows[:5]):
        ry = y + i * rh + rh // 2
        d.rounded_rectangle([60, ry - 72, W - 60, ry + 72], radius=26, fill=PANEL, outline=GOLD if i == 0 else None, width=3 if i == 0 else 0)
        d.text((115, ry), str(i + 1), font=font(50), fill=GOLD if i == 0 else LIME, anchor="mm")
        _photo(img, r.get("photo"), 235, ry, 116, cache, badge=r.get("team_logo"))
        d = ImageDraw.Draw(img, "RGBA")
        d.text((320, ry - 18), r["name"], font=fit(d, r["name"], 36, 470), fill=WHITE, anchor="lm")
        d.text((320, ry + 26), r.get("team") or "", font=fit(d, r.get("team") or "", 24, 470, False), fill=MUTE, anchor="lm")
        d.text((W - 105, ry - 8), str(r["value"]), font=font(60), fill=WHITE, anchor="rm")
        d.text((W - 105, ry + 40), r.get("unit") or "", font=font(20, False), fill=MUTE, anchor="rm")
    _footer(d, h, "Advanced statistics for every league on YALLA90")
    return _save(img, out)


# ---------------------------------------------------------------- YALLA90 Fantasy: a manager's team, and a fan's profile
def _shirt(d, cx, cy, s, fill):
    """A plain football shirt (no club design) drawn as a polygon, s = width."""
    k = s / 46.0
    pts = [(15, 3), (4, 9), (8, 19), (13, 17), (13, 41), (33, 41), (33, 17), (38, 19), (42, 9), (31, 3), (27, 7), (19, 7)]
    d.polygon([(cx - s / 2 + x * k, cy - s / 2 + y * k) for x, y in pts], fill=fill, outline=INK)


def fantasy_card(team, lang, fmt, cache, G):
    """team: fantasy.view() of a team (public part). Shows the latest frozen week on a pitch with real points."""
    lg = card_lang(lang)
    live = team.get("live") or {}
    pre = None if live else (team.get("preview") or {})
    sig = json_key([(p["id"], p["slot"], p.get("captain")) for p in (pre or {}).get("picks") or []]) if pre else ""
    key = f"fy4|{team['id']}|{team['total']}|{live.get('gw')}|{live.get('pts')}|{sig}|{lg}|{fmt}"
    h = SIZES[fmt]
    out, fresh = _out(cache, key)
    if fresh:
        return out
    img = _bg(h)
    d = ImageDraw.Draw(img, "RGBA")
    y = _brand(img, d, 50 if fmt == "post" else 100) + 22
    d.text((W / 2, y + 30), "YALLA90 FANTASY", font=font(40), fill=LIME, anchor="mm")
    d.text((W / 2, y + 92), team["name"], font=fit(d, team["name"], 64, W - 140), fill=WHITE, anchor="mm")
    sub = team["league_name"] + (f" · {team['manager']}" if team.get("manager") else "")
    _pill(d, W / 2, y + 160, sub, fit(d, sub, 28, W - 240), h=52)
    ty = y + 214
    tiles = [(str(team["total"]), G["card_points"].upper() if lg not in RTL else G["card_points"]),
             ("#" + str(team["rank"]) if team.get("rank") else "—", G["card_rank"].upper() if lg not in RTL else G["card_rank"])]
    if live:
        tiles.append((str(live["pts"] - live.get("hits", 0)), f'{G["gw"]} {live["gw_no"]}'))
    elif pre and pre.get("gw_no"):
        tiles.append((str(pre["gw_no"]), G["gw"] if lg in RTL else G["gw"].upper()))
    tw = (W - 120 - 20 * (len(tiles) - 1)) / len(tiles)
    for i, (v, lbl) in enumerate(tiles):
        x0 = 60 + i * (tw + 20)
        d.rounded_rectangle([x0, ty, x0 + tw, ty + 130], radius=26, fill=(255, 255, 255, 20), outline=(255, 255, 255, 40), width=2)
        d.text((x0 + tw / 2, ty + 54), v, font=font(56), fill=LIME, anchor="mm")
        d.text((x0 + tw / 2, ty + 104), lbl, font=fit(d, lbl, 24, tw - 20, False), fill=MUTE, anchor="mm")
    py0 = ty + 160
    py1 = h - 190
    picks = [p for p in ((live or pre or {}).get("picks") or []) if p.get("slot", 99) <= 11]
    prefetch([p.get("photo") for p in picks] + [TEAM_LOGO % p["team"] for p in picks if p.get("team")], cache)
    d.rounded_rectangle([50, py0, W - 50, py1], radius=34, fill=(47, 107, 59))
    stripe = (py1 - py0) / 8
    for i in range(0, 8, 2):
        d.rectangle([54, py0 + i * stripe + 4, W - 54, py0 + (i + 1) * stripe], fill=(42, 98, 54))
    d.rounded_rectangle([70, py0 + 18, W - 70, py1 - 18], radius=10, outline=(255, 255, 255, 90), width=3)
    d.rectangle([W / 2 - 150, py0 + 18, W / 2 + 150, py0 + 120], outline=(255, 255, 255, 90), width=3)
    if picks:
        rows = [[p for p in picks if p["pos"] == k] for k in "GDMF"]
        rh = (py1 - py0 - 30) / 4
        sz = int(min(84 if fmt == "post" else 112, rh * .5))
        for ri, row in enumerate(rows):
            top = py0 + 22 + rh * ri
            cy = top + sz / 2 + 4
            n = len(row)
            for ci, p in enumerate(row):
                cx = 70 + (W - 140) * (ci + 1) / (n + 1)
                ring = (255, 215, 106) if p["pos"] == "G" else LIME
                if p.get("photo") and str(p["photo"]).startswith("https://media.api-sports.io/"):
                    _photo(img, p["photo"], cx, cy, int(sz * .95), cache, ring, TEAM_LOGO % p["team"] if p.get("team") else None)
                else:
                    _shirt(d, cx, cy, sz, ring)
                    _crest(img, TEAM_LOGO % p["team"] if p.get("team") else None, cx, cy + sz * .06, int(sz * .36), cache)
                d = ImageDraw.Draw(img, "RGBA")
                nm = p["name"].split(" ")[-1] if len(p["name"]) > 11 else p["name"]
                nf = fit(d, nm, 23, 150)
                nw = max(110, d.textlength(nm, font=nf) + 18)
                ny = cy + sz / 2 + 4
                d.rounded_rectangle([cx - nw / 2, ny, cx + nw / 2, ny + 30], radius=8, fill=(14, 19, 16, 235))
                d.text((cx, ny + 15), nm, font=nf, fill=WHITE, anchor="mm")
                val = (f'{p["price"] / 10:.1f}M' if pre else str(p["counted"] if p.get("counted") is not None else p.get("pts", 0))) + (" ©" if p.get("captain") else "")
                vw = max(84, d.textlength(val, font=font(21)) + 20)
                d.rounded_rectangle([cx - vw / 2, ny + 30, cx + vw / 2, ny + 56], radius=8, fill=LIME)
                d.text((cx, ny + 43), val, font=font(21), fill=INK, anchor="mm")
    else:
        d.text((W / 2, (py0 + py1) / 2), G["points_soon"], font=fit(d, G["points_soon"], 32, W - 200, False), fill=WHITE, anchor="mm")
    _footer(d, h, G["card_cta"])
    img.save(out, "JPEG", quality=88)
    return out


def profile_card(p, extra, lang, fmt, cache, labels):
    """A fan's public profile as a card: level, points, predictions, accuracy and activity (real counts only)."""
    lg = card_lang(lang)
    key = f"pf1|{p['username']}|{p.get('xp')}|{p.get('predictions')}|{p.get('accuracy')}|{json_key(extra)}|{lg}|{fmt}"
    h = SIZES[fmt]
    out, fresh = _out(cache, key)
    if fresh:
        return out
    img = _bg(h)
    d = ImageDraw.Draw(img, "RGBA")
    y = _brand(img, d, 60 if fmt == "post" else 130) + 40
    r = 110
    d.ellipse([W / 2 - r - 8, y - 8, W / 2 + r + 8, y + 2 * r + 8], fill=LIME)
    d.ellipse([W / 2 - r, y, W / 2 + r, y + 2 * r], fill=(31, 122, 76))
    d.text((W / 2, y + r), (p["username"] or "?")[0].upper(), font=font(120), fill=WHITE, anchor="mm")
    y += 2 * r + 60
    d.text((W / 2, y), p["username"], font=fit(d, p["username"], 72, W - 140), fill=WHITE, anchor="mm")
    lvl = f'{labels.get("level", "Level")} {int(p.get("fan_level") or 1)}' + ("  ·  👑 VIP" if extra.get("vip") else "")
    _pill(d, W / 2, y + 80, lvl, fit(d, lvl, 30, W - 240), h=56)
    y += 150
    acc = p.get("accuracy")
    num = lambda v: "—" if v is None else f"{v:,}"
    big = [(num(p.get("xp")), labels["points"]), (num(p.get("predictions")), labels["predictions"]),
           ("—" if acc is None else f"{round(acc)}%", labels["accuracy"])]
    tw = (W - 120 - 40) / 3
    for i, (v, lbl) in enumerate(big):
        x0 = 60 + i * (tw + 20)
        d.rounded_rectangle([x0, y, x0 + tw, y + 160], radius=28, fill=(255, 255, 255, 20), outline=(255, 255, 255, 40), width=2)
        d.text((x0 + tw / 2, y + 66), v, font=fit(d, v, 64, tw - 20), fill=LIME, anchor="mm")
        d.text((x0 + tw / 2, y + 124), lbl, font=fit(d, lbl, 26, tw - 20, False), fill=MUTE, anchor="mm")
    y += 200
    rows = [(lbl, v) for lbl, v in extra.get("rows") or [] if v not in (None, 0, "")]
    for lbl, v in rows[:6 if fmt == "post" else 8]:
        d.rounded_rectangle([60, y, W - 60, y + 84], radius=22, fill=(255, 255, 255, 14))
        rtl = lang in RTL
        d.text((W - 96 if rtl else 96, y + 42), lbl, font=fit(d, lbl, 30, W - 420, False), fill=WHITE, anchor="rm" if rtl else "lm")
        vs = str(v)
        d.text((96 if rtl else W - 96, y + 42), vs, font=fit(d, vs, 34, 300), fill=LIME, anchor="lm" if rtl else "rm")
        y += 100
    _footer(d, h, labels.get("cta") or "yalla90.app")
    img.save(out, "JPEG", quality=88)
    return out


def json_key(x):
    import json
    return hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:12]


def fantasy_promo_card(facts, variant, cache):
    """The daily YALLA90 Fantasy ad (English channel): one real fact of the day + what the game is."""
    key = f"fyp3|{variant}|{json_key(facts)}"
    h = SIZES["post"]
    out, fresh = _out(cache, key)
    if fresh:
        return out
    img = _bg(h)
    d = ImageDraw.Draw(img, "RGBA")
    y = _brand(img, d, 50) + 26
    _pill(d, W / 2, y + 20, "YALLA90 FANTASY", font(30), h=58)
    heads = {"deadline": ("THE DEADLINE", "IS COMING"), "totw": ("TEAM OF", "THE WEEK"), "join": ("BUILD YOUR", "DREAM TEAM")}
    a, b = heads.get(variant, heads["join"])
    d.text((W / 2, y + 112), a, font=font(84), fill=WHITE, anchor="mm")
    d.text((W / 2, y + 200), b, font=font(84), fill=LIME, anchor="mm")
    top = y + 270
    box = [70, top, W - 70, top + 430]
    d.rounded_rectangle(box, radius=40, fill=(47, 107, 59))
    for i in range(0, 6, 2):
        d.rectangle([74, top + 4 + i * 71, W - 74, top + (i + 1) * 71], fill=(42, 98, 54))
    d.rounded_rectangle([92, top + 20, W - 92, top + 410], radius=12, outline=(255, 255, 255, 80), width=3)
    d.line([(92, top + 215), (W - 92, top + 215)], fill=(255, 255, 255, 80), width=3)
    d.ellipse([W / 2 - 70, top + 145, W / 2 + 70, top + 285], outline=(255, 255, 255, 80), width=3)
    dl, tw = facts.get("deadline"), facts.get("totw")
    if variant == "deadline" and dl:
        d.rounded_rectangle([W / 2 - 250, top + 95, W / 2 + 250, top + 335], radius=36, fill=(14, 19, 16, 235))
        d.text((W / 2, top + 175), f'{dl["hours"]}h', font=font(120), fill=LIME, anchor="mm")
        line = f'{dl["league"]} · GW {dl["gw_no"]}'
        d.text((W / 2, top + 280), line, font=fit(d, line, 34, 460), fill=WHITE, anchor="mm")
    elif variant == "totw" and tw:
        prefetch([p.get("photo") for p in tw["top"]] + [TEAM_LOGO % p["team"] for p in tw["top"] if p.get("team")], cache)
        for i, p in enumerate(tw["top"]):
            cx = W / 2 + (i - 1) * 290
            _photo(img, p.get("photo"), cx, top + 165, 170, cache, (255, 215, 106) if i == 0 else LIME,
                   TEAM_LOGO % p["team"] if p.get("team") else None)
            d = ImageDraw.Draw(img, "RGBA")
            nm = p["name"]
            nf = fit(d, nm, 28, 260)
            nw = d.textlength(nm, font=nf) + 24
            d.rounded_rectangle([cx - nw / 2, top + 268, cx + nw / 2, top + 310], radius=10, fill=(14, 19, 16, 240))
            d.text((cx, top + 289), nm, font=nf, fill=WHITE, anchor="mm")
            pts = f'{p["pts"]} pts'
            d.rounded_rectangle([cx - 70, top + 316, cx + 70, top + 360], radius=10, fill=(255, 215, 106) if i == 0 else LIME)
            d.text((cx, top + 338), pts, font=font(28), fill=INK, anchor="mm")
        cap = f'{tw["league"]} · GW {tw["gw_no"]}'
        d.text((W / 2, top + 395), cap, font=fit(d, cap, 26, 600, False), fill=WHITE, anchor="mm")
    else:
        for i, (big, small) in enumerate((("100M", "BUDGET"), ("15", "PLAYERS"), ("5", "LEAGUES"))):
            cx = W / 2 + (i - 1) * 290
            d.rounded_rectangle([cx - 125, top + 120, cx + 125, top + 310], radius=30, fill=(14, 19, 16, 235))
            d.text((cx, top + 195), big, font=font(72), fill=LIME, anchor="mm")
            d.text((cx, top + 265), small, font=font(28), fill=MUTE, anchor="mm")
    ty = top + 470
    feats = ["LIVE POINTS", "MONTHLY PRIZE" if facts.get("reward_days") else "REAL PLAYERS", "PLAY WITH FRIENDS"]
    f = font(26)
    ws = [d.textlength(t, font=f) + 44 for t in feats]
    x = (W - sum(ws) - 16 * (len(ws) - 1)) / 2
    for t, w in zip(feats, ws):
        d.rounded_rectangle([x, ty, x + w, ty + 56], radius=28, fill=(255, 255, 255, 22), outline=(255, 255, 255, 50), width=2)
        d.text((x + w / 2, ty + 28), t, font=f, fill=WHITE, anchor="mm")
        x += w + 16
    cy = ty + 150
    d.rounded_rectangle([170, cy - 50, W - 170, cy + 50], radius=50, fill=LIME)
    d.text((W / 2, cy), "PLAY FREE NOW  →", font=font(44), fill=INK, anchor="mm")
    _footer(d, h, "Premier League · La Liga · Serie A · Bundesliga · Ligue 1 · FREE")
    img.save(out, "JPEG", quality=88)
    return out


def fantasy_prices_card(ch, cache):
    """YALLA90 Fantasy price changes of the day (English channel): risers in green, fallers in red, real data only."""
    up, down = ch.get("up") or [], ch.get("down") or []
    both = bool(up and down)
    up, down = up[:3 if both else 6], down[:3 if both else 6]
    key = f"fypr1|{json_key({'u': up, 'd': down, 'n': [ch.get('n_up'), ch.get('n_down')], 'day': ch.get('day')})}"
    h = SIZES["post"]
    out, fresh = _out(cache, key)
    if fresh:
        return out
    accent = GREEN if up and not down else RED if down and not up else LIME
    img = _bg(h, accent)
    d = ImageDraw.Draw(img, "RGBA")
    y = _brand(img, d, 46) + 22
    _pill(d, W / 2, y + 18, "YALLA90 FANTASY", font(28), h=54)
    d.text((W / 2, y + 100), "PRICE CHANGES", font=font(78), fill=WHITE, anchor="mm")
    try:
        sub = datetime.strptime(ch["day"], "%Y-%m-%d").strftime("%A %d %B %Y").upper()
    except Exception:
        sub = ""
    d.text((W / 2, y + 160), sub, font=font(26), fill=MUTE, anchor="mm")
    prefetch([r.get("photo") for r in up + down] + [TEAM_LOGO % r["team"] for r in up + down if r.get("team")], cache)
    yy = y + 205
    row_h = 112 if both else 120
    names = {"G": "GK", "D": "DEF", "M": "MID", "F": "FWD"}

    def section(rows, rising, total):
        nonlocal yy
        col = GREEN if rising else RED
        d = ImageDraw.Draw(img, "RGBA")
        label = ("▲  PRICE RISES" if rising else "▼  PRICE FALLS")
        d.text((80, yy + 22), label, font=font(32), fill=col, anchor="lm")
        if total > len(rows):
            more = f"+{total - len(rows)} MORE ON YALLA90.APP"
            d.text((W - 80, yy + 22), more, font=font(22), fill=MUTE, anchor="rm")
        yy += 56
        for r in rows:
            d = ImageDraw.Draw(img, "RGBA")
            d.rounded_rectangle([70, yy, W - 70, yy + row_h - 14], radius=26, fill=(255, 255, 255, 16), outline=(255, 255, 255, 34), width=2)
            d.rounded_rectangle([70, yy + 18, 78, yy + row_h - 32], radius=4, fill=col)
            cy = yy + (row_h - 14) / 2
            _photo(img, r.get("photo"), 150, cy, 78, cache, col, TEAM_LOGO % r["team"] if r.get("team") else None)
            d = ImageDraw.Draw(img, "RGBA")
            d.text((212, cy - 18), r["name"], font=fit(d, r["name"], 34, 440), fill=WHITE, anchor="lm")
            meta = f'{r["team_name"]} · {names.get(r["pos"], r["pos"])}'
            if r.get("owned") is not None:
                meta += f' · {r["owned"]:g}% owned'
            d.text((212, cy + 22), meta, font=fit(d, meta, 23, 440, False), fill=MUTE, anchor="lm")
            old, new = f'{r["old"] / 10:.1f}M', f'{r["new"] / 10:.1f}M'
            fo = font(26, False)
            d.text((W - 300, cy), old, font=fo, fill=MUTE, anchor="rm")
            ow = d.textlength(old, font=fo)
            d.line([(W - 300 - ow - 2, cy + 1), (W - 298, cy + 1)], fill=MUTE, width=2)
            fn = font(34)
            txt = ("▲ " if rising else "▼ ") + new
            pw = d.textlength(txt, font=fn) + 36
            d.rounded_rectangle([W - 96 - pw, cy - 30, W - 96, cy + 30], radius=30, fill=col)
            d.text((W - 96 - pw / 2, cy), txt, font=fn, fill=WHITE, anchor="mm")
            yy += row_h
        yy += 14

    if up:
        section(up, True, ch.get("n_up") or len(up))
    if down:
        section(down, False, ch.get("n_down") or len(down))
    note = "Buy before they rise · sell before they fall"
    d = ImageDraw.Draw(img, "RGBA")
    d.text((W / 2, h - 192), note, font=font(28), fill=LIME, anchor="mm")
    _footer(d, h, "Premier League · La Liga · Serie A · Bundesliga · Ligue 1 · FREE")
    img.save(out, "JPEG", quality=88)
    return out


def premium_promo_card(facts, variant, data, cache):
    """Daily YALLA90 Premium ad (English channel): a real 30-day record, today's matches, or the plan value."""
    import premium_ads
    t, td = facts.get("track") or {}, facts.get("today") or {}
    price, plan = premium_ads.per_day(facts["plans"])
    key = f"prm2|{variant}|{json_key({'t': t, 'n': td.get('n'), 'f': td.get('free'), 'p': price})}"
    h = SIZES["post"]
    out, fresh = _out(cache, key)
    if fresh:
        return out
    img = _bg(h, GOLD)
    d = ImageDraw.Draw(img, "RGBA")
    y = _brand(img, d, 46) + 22
    _pill(d, W / 2, y + 18, "★  YALLA90 PREMIUM", font(28), fg=INK, bg=GOLD, h=54)
    cy = y + 150
    if variant == "proof":
        d.text((W / 2, cy + 20), "OUR RECORD · LAST 30 DAYS", font=font(32), fill=MUTE, anchor="mm")
        d.text((W / 2, cy + 190), f"{t['pct']}%", font=font(260), fill=GOLD, anchor="mm")
        d.text((W / 2, cy + 360), "OF MAIN PREDICTIONS CAME TRUE", font=font(44), fill=WHITE, anchor="mm")
        sub = f"{t['hits']} of {t['n']} matches · published before kick-off"
        d.text((W / 2, cy + 420), sub, font=fit(d, sub, 30, W - 160, False), fill=MUTE, anchor="mm")
        yy = cy + 490
    elif variant == "today":
        d.text((W / 2, cy + 20), "TODAY ON YALLA90", font=font(32), fill=MUTE, anchor="mm")
        d.text((W / 2, cy + 180), str(td["n"]), font=font(240), fill=GOLD, anchor="mm")
        d.text((W / 2, cy + 340), "MATCHES WITH FULL PREDICTIONS", font=font(44), fill=WHITE, anchor="mm")
        sub = f"{td['free']} free · all {td['n']} unlocked with Premium"
        d.text((W / 2, cy + 400), sub, font=fit(d, sub, 30, W - 160, False), fill=MUTE, anchor="mm")
        yy = cy + 470
    else:
        d.text((W / 2, cy + 40), "EVERY MATCH. FULLY ANALYSED.", font=fit(d, "EVERY MATCH. FULLY ANALYSED.", 62, W - 140), fill=WHITE, anchor="mm")
        d.text((W / 2, cy + 200), price, font=font(200), fill=GOLD, anchor="mm")
        d.text((W / 2, cy + 330), f"A DAY · {plan.upper()}LY PLAN", font=font(40), fill=WHITE, anchor="mm")
        yy = cy + 440
    feats = ["Full predictions", "Match power & xG", "Fantasy · 5 leagues", "No ads"]
    fp = font(26)
    rows = [feats[:2], feats[2:]]
    for i, row in enumerate(rows):
        ws = [d.textlength(x, font=fp) + 64 for x in row]
        x = (W - sum(ws) - 16) / 2
        for txt, w in zip(row, ws):
            d.rounded_rectangle([x, yy + i * 70, x + w, yy + i * 70 + 54], radius=27, fill=(255, 255, 255, 14), outline=(245, 179, 1, 120), width=2)
            d.text((x + w / 2, yy + i * 70 + 27), txt, font=fp, fill=WHITE, anchor="mm")
            x += w + 16
    by = yy + 190
    d.rounded_rectangle([170, by, W - 170, by + 96], radius=48, fill=GOLD)
    d.text((W / 2, by + 48), "GET PREMIUM  →", font=font(42), fill=INK, anchor="mm")
    pl = facts["plans"]
    line = "  ·  ".join(f"{k.upper()} ${p['price']:g}" for k, p in sorted(pl.items(), key=lambda x: x[1]["days"]))
    d.text((W / 2, by + 150), line, font=fit(d, line, 30, W - 160), fill=GOLD, anchor="mm")
    _footer(d, h, "Paid securely in USDT · yalla90.app/accuracy")
    img.save(out, "JPEG", quality=88)
    return out


def round_wrap_card(title, sub, lid, table, scorers, assists, cache):
    """After a completed round: the top of the table, plus the season's top scorers and assist makers when known.
    table: [{"id","name","rank","pts","move"}]; scorers/assists: [{"name","team","value"}]."""
    out, fresh = _out(cache, "tgw1|" + repr((title, sub, lid, table, scorers, assists)))
    if fresh:
        return out
    h = SIZES["post"]
    img = _bg(h)
    d = ImageDraw.Draw(img, "RGBA")
    y = _tg_head(img, d, title, sub, lid=lid, cache=cache) + 10
    rows = table[:6]
    prefetch([TEAM_LOGO % r["id"] for r in rows], cache)
    d.rounded_rectangle([60, y, W - 60, y + 40 + len(rows) * 70], radius=24, fill=PANEL)
    d.text((96, y + 30), "TABLE", font=font(22), fill=MUTE, anchor="lm")
    d.text((W - 96, y + 30), "PTS", font=font(22), fill=MUTE, anchor="rm")
    for i, r in enumerate(rows):
        ry = y + 78 + i * 70
        col = GOLD if r["rank"] == 1 else WHITE
        d.text((110, ry), str(r["rank"]), font=font(32), fill=col, anchor="mm")
        _crest(img, TEAM_LOGO % r["id"], 175, ry, 50, cache)
        d = ImageDraw.Draw(img, "RGBA")
        d.text((218, ry), r["name"], font=fit(d, r["name"], 30, 560), fill=WHITE, anchor="lm")
        mv = r.get("move") or 0
        if mv:
            d.text((W - 210, ry), ("▲" if mv > 0 else "▼") + str(abs(mv)), font=font(22), fill=GREEN if mv > 0 else RED, anchor="rm")
        d.text((W - 96, ry), str(r["pts"]), font=font(34), fill=col, anchor="rm")
    y += 40 + len(rows) * 70 + 24
    cols = [(t, lst) for t, lst in (("TOP SCORERS", scorers), ("TOP ASSISTS", assists)) if lst]
    if cols:
        cw = (W - 120 - 20 * (len(cols) - 1)) / len(cols)
        for j, (t, lst) in enumerate(cols):
            x0 = 60 + j * (cw + 20)
            d.rounded_rectangle([x0, y, x0 + cw, y + 60 + len(lst[:3]) * 64], radius=24, fill=PANEL)
            d.text((x0 + 30, y + 32), t, font=font(22), fill=LIME, anchor="lm")
            for i, p in enumerate(lst[:3]):
                py = y + 88 + i * 64
                d.text((x0 + 30, py - 10), p["name"], font=fit(d, p["name"], 26, cw - 130), fill=WHITE, anchor="lm")
                d.text((x0 + 30, py + 18), p.get("team") or "", font=fit(d, p.get("team") or "", 18, cw - 130, False), fill=MUTE, anchor="lm")
                d.text((x0 + cw - 30, py), str(p["value"]), font=font(40), fill=GOLD if i == 0 else WHITE, anchor="rm")
    _footer(d, h, "Full table, statistics and the next round on YALLA90")
    return _save(img, out)



def premium_proof_card(data, m, league, tip, cache):
    """A Premium pick that came true: the final score, and what members saw before kick-off."""
    out, fresh = _out(cache, "tgp1|" + repr((m["id"], m["hg"], m["ag"], tip)))
    if fresh:
        return out
    h = SIZES["post"]
    img = _bg(h, GOLD)
    d = ImageDraw.Draw(img, "RGBA")
    y = _tg_head(img, d, "★ PREMIUM PICK CAME TRUE", league, accent=GOLD, lid=m.get("league"), cache=cache)
    cy = y + 150
    for key, cx in ((m["hk"], 200), (m["ak"], W - 200)):
        name, logo = _team(data, key)
        _crest(img, logo, cx, cy, 170, cache)
        d = ImageDraw.Draw(img, "RGBA")
        d.text((cx, cy + 125), name, font=fit(d, name, 34, 320), fill=WHITE, anchor="mm")
    d.text((W / 2, cy - 6), f"{m['hg']} – {m['ag']}", font=font(110), fill=WHITE, anchor="mm")
    d.text((W / 2, cy + 80), "FULL TIME", font=font(24), fill=MUTE, anchor="mm")
    by = cy + 210
    d.rounded_rectangle([70, by, W - 70, by + 380], radius=30, fill=PANEL, outline=GOLD + (170,), width=3)
    d.text((W / 2, by + 44), "WHAT PREMIUM MEMBERS SAW BEFORE KICK-OFF", font=fit(d, "WHAT PREMIUM MEMBERS SAW BEFORE KICK-OFF", 26, W - 200), fill=GOLD, anchor="mm")
    probs = [("HOME", m["pH"]), ("DRAW", m["pD"]), ("AWAY", m["pA"])]
    bw = (W - 220) / 3
    for i, (lab, v) in enumerate(probs):
        x = 110 + i * bw
        d.text((x + bw / 2 - 10, by + 120), f"{round(v * 100)}%", font=font(56), fill=WHITE, anchor="mm")
        d.text((x + bw / 2 - 10, by + 170), lab, font=font(22), fill=MUTE, anchor="mm")
    if m.get("xh") is not None and m.get("xa") is not None:
        xg = f"Expected goals  {m['xh']:.1f} – {m['xa']:.1f}"
        d.text((W / 2, by + 232), xg, font=fit(d, xg, 30, W - 220, False), fill=WHITE, anchor="mm")
    pk = f"OUR PICK: {tip}  ✓"
    d.rounded_rectangle([140, by + 278, W - 140, by + 350], radius=36, fill=GREEN)
    d.text((W / 2, by + 314), pk, font=fit(d, pk, 32, W - 340), fill=WHITE, anchor="mm")
    sy = by + 420
    d.rounded_rectangle([200, sy, W - 200, sy + 84], radius=42, fill=GOLD)
    d.text((W / 2, sy + 42), "GET PREMIUM  →", font=font(38), fill=INK, anchor="mm")
    _footer(d, h, "Every pick published before kick-off · yalla90.app/accuracy")
    return _save(img, out)


def premium_preview_card(data, m, p, league, cache):
    """Friday's free Premium preview: the full prediction of one big weekend match, as members see it."""
    out, fresh = _out(cache, "tgv1|" + repr((m["id"], p)))
    if fresh:
        return out
    h = SIZES["post"]
    img = _bg(h, GOLD)
    d = ImageDraw.Draw(img, "RGBA")
    y = _tg_head(img, d, "FREE PREMIUM PREVIEW", league, accent=GOLD, lid=m.get("league"), cache=cache)
    cy = y + 120
    for key, cx in ((m["hk"], 190), (m["ak"], W - 190)):
        name, logo = _team(data, key)
        _crest(img, logo, cx, cy, 150, cache)
        d = ImageDraw.Draw(img, "RGBA")
        d.text((cx, cy + 108), name, font=fit(d, name, 32, 330), fill=WHITE, anchor="mm")
    when = datetime.fromisoformat(m["kickoff"].replace("Z", "+00:00"))
    d.text((W / 2, cy - 20), "VS", font=font(60), fill=GOLD, anchor="mm")
    d.text((W / 2, cy + 40), when.strftime("%a %d %b · %H:%M GMT").upper(), font=font(22), fill=MUTE, anchor="mm")
    by = cy + 170
    d.rounded_rectangle([60, by, W - 60, by + 560], radius=30, fill=PANEL, outline=GOLD + (170,), width=3)
    bw = (W - 200) / 3
    for i, (lab, v) in enumerate((("HOME", p["pH"]), ("DRAW", p["pD"]), ("AWAY", p["pA"]))):
        x = 100 + i * bw + bw / 2
        d.text((x, by + 70), f"{round(v * 100)}%", font=font(58), fill=WHITE, anchor="mm")
        d.text((x, by + 118), lab, font=font(22), fill=MUTE, anchor="mm")
    bar_y, x0, tot = by + 150, 100, W - 200
    for v, col in ((p["pH"], LIME), (p["pD"], (150, 164, 154)), (p["pA"], GOLD)):
        w = tot * v
        d.rectangle([x0, bar_y, x0 + w, bar_y + 12], fill=col)
        x0 += w
    yy = by + 205
    if p.get("xh") is not None:
        t = f"Expected goals   {p['xh']:.1f} – {p['xa']:.1f}"
        d.text((W / 2, yy), t, font=fit(d, t, 30, W - 220, False), fill=WHITE, anchor="mm")
        yy += 62
    if p.get("top"):
        d.text((W / 2, yy), "MOST LIKELY SCORES", font=font(20), fill=MUTE, anchor="mm")
        chips = [f"{s}  {round(v * 100)}%" for s, v in p["top"]]
        f = font(28)
        ws = [d.textlength(c, font=f) + 40 for c in chips]
        x = (W - sum(ws) - 14 * (len(ws) - 1)) / 2
        for c, w in zip(chips, ws):
            d.rounded_rectangle([x, yy + 22, x + w, yy + 74], radius=26, fill=(255, 255, 255, 16), outline=GOLD + (120,), width=2)
            d.text((x + w / 2, yy + 48), c, font=f, fill=WHITE, anchor="mm")
            x += w + 14
        yy += 112
    if p.get("o25") is not None:
        t = f"Over 2.5 goals {round(p['o25'] * 100)}%   ·   Both teams score {round((p.get('btts') or 0) * 100)}%"
        d.text((W / 2, yy), t, font=fit(d, t, 26, W - 220, False), fill=WHITE, anchor="mm")
        yy += 56
    if p.get("tip"):
        t = f"OUR PICK: {p['tip']}" + (f"  ({round(p['tp'] * 100)}%)" if p.get("tp") else "")
        d.rounded_rectangle([120, yy, W - 120, yy + 70], radius=35, fill=GOLD)
        d.text((W / 2, yy + 35), t, font=fit(d, t, 30, W - 300), fill=INK, anchor="mm")
    _footer(d, h, "Every match like this with YALLA90 Premium")
    return _save(img, out)
