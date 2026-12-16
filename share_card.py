"""Shareable match card: a 1080x1350 PNG with both crests, the model's probabilities and the YALLA90 brand.

Only data that is already public on the match page is drawn. Locked (Premium) predictions are never
revealed: the card shows a "prediction on yalla90.app" teaser instead. Crests come from API-Football
(media.api-sports.io) and are cached on disk; a neutral initial badge is drawn when one is unavailable.
"""
import hashlib
import io
import time
import urllib.request
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import league_seo

HERE = Path(__file__).resolve().parent
LOGO = HERE / "corporate" / "creative_assets" / "yalla90-logo.png"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
W, H = 1080, 1350
DARK, GREEN, LIME, WHITE, MUTE, PANEL = (8, 19, 16), (0, 135, 90), (200, 240, 74), (244, 247, 242), (150, 166, 156), (18, 36, 30)
BLUE, GREY = (49, 126, 231), (120, 132, 140)
TTL = 600

COPY = {   # no "prediction" wording: the card is made to be posted on social media
 "en": ("Match preview", "Home win", "Draw", "Away win", "Most likely", "Full match analysis on", "Football analysis, stats and live scores", "Final"),
 "ku": ("پێش یاری", "بردنەوەی خانەخوێ", "یەکسان", "بردنەوەی میوان", "ئەگەری زۆرتر", "شیکاری تەواوی یاری لە", "شیکاری، ئامار و ئەنجامی ڕاستەوخۆی تۆپی پێ", "کۆتایی"),
 "ar": ("قبل المباراة", "فوز صاحب الأرض", "تعادل", "فوز الضيف", "الأكثر ترجيحاً", "التحليل الكامل على", "تحليل وإحصائيات ونتائج مباشرة لكرة القدم", "النهاية"),
 "es": ("Previa del partido", "Gana local", "Empate", "Gana visitante", "Más probable", "Análisis completo en", "Análisis, estadísticas y resultados en vivo", "Final"),
 "pt": ("Pré-jogo", "Vitória do mandante", "Empate", "Vitória do visitante", "Mais provável", "Análise completa em", "Análises, estatísticas e resultados ao vivo", "Final"),
 "fr": ("Avant-match", "Victoire domicile", "Nul", "Victoire extérieur", "Le plus probable", "Analyse complète sur", "Analyses, stats et scores en direct", "Fin"),
 "tr": ("Maç önü", "Ev sahibi kazanır", "Beraberlik", "Deplasman kazanır", "En olası", "Tam maç analizi", "Futbol analizi, istatistik ve canlı skor", "Bitti"),
 "fa": ("پیش از بازی", "برد میزبان", "تساوی", "برد میهمان", "محتمل‌ترین", "تحلیل کامل در", "تحلیل، آمار و نتایج زنده فوتبال", "پایان"),
 "id": ("Jelang laga", "Tuan rumah menang", "Seri", "Tamu menang", "Paling mungkin", "Analisis lengkap di", "Analisis, statistik, dan skor langsung", "Selesai"),
 "hi": ("मैच से पहले", "मेज़बान जीत", "ड्रॉ", "मेहमान जीत", "सबसे संभावित", "पूरा विश्लेषण", "फ़ुटबॉल विश्लेषण, आँकड़े और लाइव स्कोर", "समाप्त"),
}


def font(size, bold=True):
    try:
        return ImageFont.truetype(BOLD if bold else REGULAR, size)
    except OSError:
        return ImageFont.load_default(size)


def fit(d, text, size, width, bold=True):
    while size > 22:
        f = font(size, bold)
        if d.textlength(text, font=f) <= width:
            return f
        size -= 2
    return font(size, bold)


def crest(url, cache, size):
    if not url or not str(url).startswith("https://media.api-sports.io/"):
        return None
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / ("crest-" + hashlib.sha256(url.encode()).hexdigest()[:24] + ".png")
    try:
        if not path.exists():
            req = urllib.request.Request(url, headers={"User-Agent": "YALLA90/1.0"})
            with urllib.request.urlopen(req, timeout=6) as r:
                raw = r.read(2_000_000)
            Image.open(io.BytesIO(raw)).convert("RGBA").save(path)
        img = Image.open(path).convert("RGBA")
        box = img.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
        if box:                                   # API logos carry transparent margins: trim them
            img = img.crop(box)
        scale = size / max(img.width, img.height)  # then fill the space (upscaling small logos too)
        return img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.LANCZOS)
    except Exception:
        return None


def badge(d, cx, cy, r, name):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=PANEL, outline=GREEN, width=6)
    d.text((cx, cy), (name[:1] or "?").upper(), font=font(int(r * .9)), fill=WHITE, anchor="mm")


def render(data, match, lang, cache):
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    pub = match.get("pH") is not None
    done = match.get("hg") is not None
    import card_backgrounds
    tag, bg = card_backgrounds.chosen(cache.parent, "match")
    key = f'{match["id"]}|{lang}|{pub}|{match.get("hg")}|{match.get("ag")}|{match.get("pH")}|v4|{tag}'
    out = cache / ("card-" + hashlib.sha256(key.encode()).hexdigest()[:24] + ".jpg")
    if out.exists() and time.time() - out.stat().st_mtime < TTL:
        return out
    c = COPY.get(lang, COPY["en"])
    img = bg if bg is not None else Image.new("RGB", (W, H), DARK)
    d = ImageDraw.Draw(img)
    for y in range(H if bg is None else 0):
        k = max(0, 1 - abs(y - H * .42) / (H * .6))
        d.line([(0, y), (W, y)], fill=tuple(int(DARK[i] + (GREEN[i] - DARK[i]) * .32 * k) for i in range(3)))
    d.rounded_rectangle([40, 40, W - 40, H - 40], radius=40, outline=(36, 72, 56), width=3)

    try:
        logo = Image.open(LOGO).convert("RGBA")
        logo.thumbnail((380, 130), Image.LANCZOS)
        img.paste(logo, ((W - logo.width) // 2, 80), logo)
    except OSError:
        d.text((W / 2, 140), "YALLA90", font=font(80), fill=LIME, anchor="mm")

    league = (data.get("leagues") or {}).get(match["league"], {})
    d.text((W / 2, 250), league.get("name", ""), font=fit(d, league.get("name", ""), 40, W - 200), fill=MUTE, anchor="mm")
    title = c[7] if done else c[0]                    # a finished match is a result card, not a preview
    d.text((W / 2, 305), title.upper() if lang == "en" else title, font=font(34), fill=LIME, anchor="mm")

    teams = data.get("teams") or {}
    for side, team, cx in (("h", match["hk"], 270), ("a", match["ak"], W - 270)):
        fields = teams.get(str(team), [team])
        name = league_seo.names(data, team)
        logo_img = crest(fields[4] if len(fields) > 4 else None, cache, 230)
        if logo_img:
            img.paste(logo_img, (cx - logo_img.width // 2, 500 - logo_img.height // 2), logo_img)
        else:
            badge(d, cx, 500, 110, name)
        d.text((cx, 665), name, font=fit(d, name, 44, 400), fill=WHITE, anchor="mm")

    when = datetime.fromisoformat(match["kickoff"].replace("Z", "+00:00"))
    if done:
        d.text((W / 2, 480), f'{match["hg"]} – {match["ag"]}', font=font(110), fill=WHITE, anchor="mm")
        d.text((W / 2, 570), when.strftime("%d %b %Y"), font=font(30, False), fill=MUTE, anchor="mm")
    else:
        d.text((W / 2, 470), "VS", font=font(72), fill=WHITE, anchor="mm")
        d.text((W / 2, 545), when.strftime("%d %b %Y"), font=font(30, False), fill=MUTE, anchor="mm")
        d.text((W / 2, 590), when.strftime("%H:%M UTC"), font=font(34), fill=WHITE, anchor="mm")

    top = 740
    if pub:
        probs = ((c[1], match.get("pH") or 0, GREEN), (c[2], match.get("pD") or 0, GREY), (c[3], match.get("pA") or 0, BLUE))
        for i, (label, p, color) in enumerate(probs):
            y = top + i * 100
            rtl = lang in ("ar", "ku", "fa")
            d.text((W - 100, y) if rtl else (100, y), label, font=font(32, False), fill=WHITE, anchor="rm" if rtl else "lm")
            d.text((100, y) if rtl else (W - 100, y), f"{round(p * 100)}%", font=font(38), fill=WHITE, anchor="lm" if rtl else "rm")
            d.rounded_rectangle([100, y + 30, W - 100, y + 52], radius=11, fill=PANEL)
            span = max(22, int((W - 200) * p))
            d.rounded_rectangle([W - 100 - span, y + 30, W - 100, y + 52] if rtl else [100, y + 30, 100 + span, y + 52],
                                radius=11, fill=color)
        tip = match.get("tip") or {}
        if tip.get("k"):
            import auto_analysis
            h, a = league_seo.names(data, match["hk"]), league_seo.names(data, match["ak"])
            label = f'{c[4]}: {auto_analysis.tip_label(lang, tip["k"], h, a)}'
            pct = f'{round((tip.get("p") or 0) * 100)}%' if tip.get("p") else ""
            d.rounded_rectangle([100, 1060, W - 100, 1150], radius=45, fill=LIME)
            d.text((W / 2, 1105), f"{label}  {pct}".strip(), font=fit(d, f"{label}  {pct}", 38, W - 260), fill=DARK, anchor="mm")
    else:
        d.rounded_rectangle([100, top, W - 100, top + 300], radius=30, fill=PANEL, outline=GREEN, width=3)
        cx, cy = W // 2, top + 90                         # padlock
        d.arc([cx - 30, cy - 62, cx + 30, cy - 2], 180, 360, fill=LIME, width=10)
        d.rounded_rectangle([cx - 44, cy - 30, cx + 44, cy + 40], radius=10, fill=LIME)
        d.text((W / 2, top + 180), c[5], font=fit(d, c[5], 40, W - 300), fill=WHITE, anchor="mm")
        d.text((W / 2, top + 240), "yalla90.app", font=font(48), fill=LIME, anchor="mm")

    d.text((W / 2, 1215), "yalla90.app", font=font(58), fill=LIME, anchor="mm")
    d.text((W / 2, 1275), c[6], font=fit(d, c[6], 28, W - 200, False), fill=MUTE, anchor="mm")
    tmp = out.with_suffix(".tmp")
    img.convert("RGB").save(tmp, "JPEG", quality=88)
    tmp.replace(out)
    return out
