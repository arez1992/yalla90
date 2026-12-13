"""Analysis share card: a modern 1080x1350 image for the Analysis pages and match reports.

Before kick-off it compares the two teams over their last five matches (xG, shots, shots on target,
possession) and names each side's most dangerous player. After the final whistle it shows the score,
the scorers and the match statistics. Only public data is drawn; locked Premium content never is."""
import hashlib
import time
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

import league_seo
from share_card import LOGO, crest, fit, font

W, H = 1080, 1350
TTL = 900
INK, LIME, MINT, WHITE, MUTE = (5, 16, 12), (200, 240, 74), (64, 214, 150), (246, 250, 247), (160, 186, 172)
HOME, AWAY = (64, 214, 150), (255, 184, 77)

COPY = {
 "en": ("MATCH ANALYSIS", "MATCH REVIEW", "Last 5 matches", "Expected goals (xG)", "Shots", "Shots on target", "Possession",
        "Players to watch", "Full time", "Analysis · Stats · Live scores", "Match statistics", "Win chance", "Draw"),
 "ku": ("شیکاری یاری", "هەڵسەنگاندنی یاری", "دوایین ٥ یاری", "گۆڵی چاوەڕوانکراو (xG)", "شوت", "شوت بۆ ناو گۆڵ", "دەستگرتن بە تۆپ",
        "یاریزانانی سەرنجڕاکێش", "کۆتایی یاری", "شیکاری · ئامار · ئەنجامی ڕاستەوخۆ", "ئاماری یاری", "ئەگەری بردنەوە", "یەکسان"),
 "ar": ("تحليل المباراة", "مراجعة المباراة", "آخر 5 مباريات", "الأهداف المتوقعة (xG)", "التسديدات", "على المرمى", "الاستحواذ",
        "لاعبون للمتابعة", "نهاية المباراة", "تحليل · إحصائيات · نتائج مباشرة", "إحصائيات المباراة", "فرص الفوز", "تعادل"),
 "es": ("ANÁLISIS DEL PARTIDO", "RESUMEN DEL PARTIDO", "Últimos 5 partidos", "Goles esperados (xG)", "Tiros", "Tiros a puerta", "Posesión",
        "Jugadores a seguir", "Final", "Análisis · Estadísticas · Resultados en vivo", "Estadísticas del partido", "Probabilidad de victoria", "Empate"),
 "pt": ("ANÁLISE DA PARTIDA", "RESUMO DA PARTIDA", "Últimos 5 jogos", "Gols esperados (xG)", "Finalizações", "No alvo", "Posse de bola",
        "Jogadores para ficar de olho", "Fim de jogo", "Análise · Estatísticas · Resultados ao vivo", "Estatísticas da partida", "Chance de vitória", "Empate"),
 "fr": ("ANALYSE DU MATCH", "BILAN DU MATCH", "5 derniers matchs", "Buts attendus (xG)", "Tirs", "Tirs cadrés", "Possession",
        "Joueurs à suivre", "Fin du match", "Analyse · Stats · Scores en direct", "Statistiques du match", "Chances de victoire", "Nul"),
 "tr": ("MAÇ ANALİZİ", "MAÇ DEĞERLENDİRMESİ", "Son 5 maç", "Beklenen gol (xG)", "Şut", "İsabetli şut", "Topa sahip olma",
        "Takip edilecek oyuncular", "Maç sonu", "Analiz · İstatistik · Canlı skor", "Maç istatistikleri", "Kazanma şansı", "Beraberlik"),
 "fa": ("تحلیل بازی", "مرور بازی", "۵ بازی اخیر", "گل مورد انتظار (xG)", "شوت", "شوت در چارچوب", "مالکیت توپ",
        "بازیکنان مهم", "پایان بازی", "تحلیل · آمار · نتایج زنده", "آمار بازی", "شانس برد", "تساوی"),
 "id": ("ANALISIS LAGA", "ULASAN LAGA", "5 laga terakhir", "Gol harapan (xG)", "Tembakan", "Tepat sasaran", "Penguasaan bola",
        "Pemain yang patut diwaspadai", "Selesai", "Analisis · Statistik · Skor langsung", "Statistik laga", "Peluang menang", "Seri"),
 "hi": ("मैच विश्लेषण", "मैच समीक्षा", "पिछले 5 मैच", "अपेक्षित गोल (xG)", "शॉट", "निशाने पर", "गेंद पर कब्ज़ा",
        "इन खिलाड़ियों पर नज़र", "मैच समाप्त", "विश्लेषण · आँकड़े · लाइव स्कोर", "मैच आँकड़े", "जीत की संभावना", "ड्रॉ"),
}


def _background():
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    for y in range(H):                                   # deep green vertical gradient
        k = y / H
        mid = 1 - abs(k - .45) * 1.6
        d.line([(0, y), (W, y)], fill=(int(5 + 10 * max(0, mid)), int(16 + 46 * max(0, mid)), int(12 + 32 * max(0, mid))))
    glow = Image.new("RGB", (W // 4, H // 4), (0, 0, 0))   # soft light blobs, drawn at quarter size
    g = ImageDraw.Draw(glow)
    g.ellipse([150, -60, 330, 120], fill=(60, 90, 20))
    g.ellipse([-80, 200, 110, 380], fill=(10, 80, 55))
    glow = glow.filter(ImageFilter.GaussianBlur(28)).resize((W, H), Image.BILINEAR)
    from PIL import ImageChops
    img = ImageChops.add(img, glow)
    d = ImageDraw.Draw(img)
    for x in range(-H, W, 46):                            # faint pitch stripes
        d.line([(x, H), (x + H, 0)], fill=(14, 34, 26), width=1)
    return img


def _glass(img, box, radius=36, alpha=34):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle(box, radius=radius, fill=(255, 255, 255, alpha), outline=(255, 255, 255, 46), width=2)
    img.paste(Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB"))


def _crest(img, d, url, cx, cy, name, cache):
    ring = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse([40, 40, 260, 260], fill=(200, 240, 74, 90))
    ring = ring.filter(ImageFilter.GaussianBlur(22))
    img.paste(ring, (cx - 150, cy - 150), ring)
    d.ellipse([cx - 104, cy - 104, cx + 104, cy + 104], fill=WHITE)
    logo = crest(url, cache, 150)
    if logo:
        img.paste(logo, (cx - logo.width // 2, cy - logo.height // 2), logo)
    else:
        d.text((cx, cy), (name[:1] or "?").upper(), font=font(90), fill=INK, anchor="mm")


def _row(d, y, label, a, b, rtl, fmt=lambda v: f"{v:g}"):
    d.text((W / 2, y), label, font=font(28, False), fill=MUTE, anchor="mm")
    left, right = (b, a) if rtl else (a, b)
    d.text((120, y), fmt(left), font=font(40), fill=WHITE, anchor="lm")
    d.text((W - 120, y), fmt(right), font=font(40), fill=WHITE, anchor="rm")
    total = (left or 0) + (right or 0) or 1
    x0, x1, yb = 120, W - 120, y + 34
    split = x0 + (x1 - x0) * (left or 0) / total
    d.rounded_rectangle([x0, yb, x1, yb + 12], radius=6, fill=(255, 255, 255, 30))
    d.rounded_rectangle([x0, yb, max(x0 + 12, split - 4), yb + 12], radius=6, fill=AWAY if rtl else HOME)
    d.rounded_rectangle([min(x1 - 12, split + 4), yb, x1, yb + 12], radius=6, fill=HOME if rtl else AWAY)


def _num(v):
    try:
        return float(str(v).rstrip("%"))
    except (TypeError, ValueError):
        return None


def render(data, match, lang, cache, facts=None):
    """facts: a finished match's report facts (news.facts_for); None before kick-off."""
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    import card_backgrounds
    done = facts is not None or match.get("hg") is not None
    tag, bg = card_backgrounds.chosen(cache.parent, "report" if done else "analysis")
    key = f'a3|{match["id"]}|{lang}|{match.get("hg")}|{match.get("ag")}|{bool(facts)}|{tag}'
    out = cache / ("analysis-" + hashlib.sha256(key.encode()).hexdigest()[:24] + ".png")
    if out.exists() and time.time() - out.stat().st_mtime < TTL:
        return out
    c = COPY.get(lang, COPY["en"])
    rtl = lang in ("ar", "ku", "fa")
    img = bg if bg is not None else _background()
    d = ImageDraw.Draw(img, "RGBA")

    try:                                                  # brand
        logo = Image.open(LOGO).convert("RGBA")
        logo.thumbnail((300, 96), Image.LANCZOS)
        img.paste(logo, ((W - logo.width) // 2, 62), logo)
    except OSError:
        d.text((W / 2, 110), "YALLA90", font=font(70), fill=LIME, anchor="mm")
    title = c[1] if done else c[0]
    tf = font(34)
    tw = d.textlength(title, font=tf) + 70
    d.rounded_rectangle([(W - tw) / 2, 186, (W + tw) / 2, 242], radius=28, outline=LIME, width=3, fill=(200, 240, 74, 26))
    d.text((W / 2, 214), title, font=tf, fill=LIME, anchor="mm")
    league = ((data.get("leagues") or {}).get(str(match["league"])) or {}).get("name", "")
    when = datetime.fromisoformat(match["kickoff"].replace("Z", "+00:00"))
    sub = f"{league}  ·  {when:%d %b %Y}" + ("" if done else f"  ·  {when:%H:%M} UTC")
    d.text((W / 2, 286), sub, font=fit(d, sub, 30, W - 160, False), fill=MUTE, anchor="mm")

    teams = data.get("teams") or {}
    sides = ((match["hk"], 250), (match["ak"], W - 250))
    if rtl:
        sides = ((match["hk"], W - 250), (match["ak"], 250))
    for team, cx in sides:
        fields = teams.get(str(team), [team])
        name = league_seo.names(data, team)
        _crest(img, d, fields[4] if len(fields) > 4 else None, cx, 440, name, cache)
        d.text((cx, 580), name, font=fit(d, name, 40, 360), fill=WHITE, anchor="mm")
    if done:
        hg, ag = (facts or {}).get("score") or [match.get("hg"), match.get("ag")]
        score = f"{ag} – {hg}" if rtl else f"{hg} – {ag}"
        d.text((W / 2, 430), score, font=font(108), fill=WHITE, anchor="mm")
        d.text((W / 2, 510), c[8], font=font(28, False), fill=LIME, anchor="mm")
    else:
        d.text((W / 2, 440), "VS", font=font(84), fill=LIME, anchor="mm")

    rows, watch = [], []
    if facts:
        st = facts.get("stats") or {}
        for k, label in (("xg", c[3]), ("shots", c[4]), ("sot", c[5]), ("poss", c[6])):
            v = st.get(k) or {}
            a, b = _num(v.get("home")), _num(v.get("away"))
            if a is not None and b is not None:
                rows.append((label, a, b, (lambda x: f"{x:g}%") if k == "poss" else (lambda x: f"{x:g}")))
        for e in (facts.get("events") or []):
            if e["code"] in ("goal", "pen", "own"):
                watch.append((e["side"], f'{e["player"]}  {e["min"]}\''))
        caption = c[10]
    else:
        try:
            import analysis_v2
            names = [league_seo.names(data, match["hk"]), league_seo.names(data, match["ak"])]
            sidesv2 = analysis_v2.build(match, names) or []
        except Exception:
            sidesv2 = []
        if len(sidesv2) == 2:
            ha, aa = sidesv2[0]["avg"], sidesv2[1]["avg"]
            for k, label in (("xg", c[3]), ("sh", c[4]), ("on", c[5]), ("pos", c[6])):
                if ha.get(k) is not None and aa.get(k) is not None:
                    rows.append((label, ha[k], aa[k], (lambda x: f"{x:g}%") if k == "pos" else (lambda x: f"{x:g}")))
            for side, s in zip(("home", "away"), sidesv2):
                best = analysis_v2.danger(s["players"])
                if best:
                    watch.append((side, f'{best["name"]}  ·  {best["g"]}G  {best["a"]}A'))
        caption = c[2]
        if not rows and match.get("pH") is not None:          # public match: win chances instead
            caption = c[11]
            pct = lambda x: f"{x:g}%"
            rows = [(f'{c[12]} {round(match.get("pD", 0) * 100)}%', round(match["pH"] * 100), round(match["pA"] * 100), pct)]

    panel_h = 70 + max(1, len(rows)) * 104
    lines = max(sum(1 for s_, _ in watch if s_ == "home"), sum(1 for s_, _ in watch if s_ == "away"))
    block = panel_h + (28 + (0 if facts else 44) + 46 * lines if watch else 0)
    top = 650 + max(0, (520 - block) // 2)                # centre the content between the teams and the footer
    _glass(img, [70, top, W - 70, top + panel_h])
    d = ImageDraw.Draw(img, "RGBA")
    d.text((W / 2, top + 40), caption, font=font(30), fill=LIME, anchor="mm")
    if rows:
        for i, (label, a, b, fmt) in enumerate(rows[:4]):
            _row(d, top + 100 + i * 104, label, a, b, rtl, fmt)
    else:
        d.text((W / 2, top + 100), "yalla90.app", font=font(40), fill=WHITE, anchor="mm")
    y = top + panel_h + 28
    if watch and y < 1130:
        if not facts:
            d.text((W / 2, y + 6), c[7], font=font(28), fill=MUTE, anchor="mm")
            y += 44
        ys = {"home": y, "away": y}
        for side, text in watch[:8]:
            yy = ys.get(side, y)
            if yy > 1150:
                continue
            home_side = side == "home"
            left = home_side != rtl
            x, anchor = (130, "lm") if left else (W - 130, "rm")
            d.ellipse([x - 26 if left else x + 12, yy + 13, x - 12 if left else x + 26, yy + 27], fill=HOME if home_side else AWAY)
            d.text((x, yy + 20), text, font=fit(d, text, 30, 400, False), fill=WHITE, anchor=anchor)
            ys[side] = yy + 46

    d.rounded_rectangle([300, 1196, W - 300, 1262], radius=33, fill=LIME)
    d.text((W / 2, 1229), "yalla90.app", font=font(40), fill=INK, anchor="mm")
    d.text((W / 2, 1298), c[9], font=fit(d, c[9], 26, W - 200, False), fill=MUTE, anchor="mm")
    tmp = out.with_suffix(".tmp")
    img.save(tmp, "PNG")
    tmp.replace(out)
    return out
