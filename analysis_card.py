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
        "Players to watch", "Full time", "Analysis · Stats · Live scores", "Match statistics", "Win chance", "Draw", "Goals scored (avg)", "Goals conceded (avg)", "Head-to-head", "WDL"),
 "ku": ("شیکاری یاری", "هەڵسەنگاندنی یاری", "دوایین ٥ یاری", "گۆڵی چاوەڕوانکراو (xG)", "شوت", "شوت بۆ ناو گۆڵ", "دەستگرتن بە تۆپ",
        "یاریزانانی سەرنجڕاکێش", "کۆتایی یاری", "شیکاری · ئامار · ئەنجامی ڕاستەوخۆ", "ئاماری یاری", "ئەگەری بردنەوە", "یەکسان", "گۆڵی کراو (تێکڕا)", "گۆڵی لێکراو (تێکڕا)", "ڕووبەڕووبوونەوەکان", "بید"),
 "ar": ("تحليل المباراة", "مراجعة المباراة", "آخر 5 مباريات", "الأهداف المتوقعة (xG)", "التسديدات", "على المرمى", "الاستحواذ",
        "لاعبون للمتابعة", "نهاية المباراة", "تحليل · إحصائيات · نتائج مباشرة", "إحصائيات المباراة", "فرص الفوز", "تعادل", "الأهداف المسجلة (معدل)", "الأهداف المستقبلة (معدل)", "المواجهات المباشرة", "فتخ"),
 "es": ("ANÁLISIS DEL PARTIDO", "RESUMEN DEL PARTIDO", "Últimos 5 partidos", "Goles esperados (xG)", "Tiros", "Tiros a puerta", "Posesión",
        "Jugadores a seguir", "Final", "Análisis · Estadísticas · Resultados en vivo", "Estadísticas del partido", "Probabilidad de victoria", "Empate", "Goles a favor (media)", "Goles en contra (media)", "Cara a cara", "VED"),
 "pt": ("ANÁLISE DA PARTIDA", "RESUMO DA PARTIDA", "Últimos 5 jogos", "Gols esperados (xG)", "Finalizações", "No alvo", "Posse de bola",
        "Jogadores para ficar de olho", "Fim de jogo", "Análise · Estatísticas · Resultados ao vivo", "Estatísticas da partida", "Chance de vitória", "Empate", "Gols marcados (média)", "Gols sofridos (média)", "Confronto direto", "VED"),
 "fr": ("ANALYSE DU MATCH", "BILAN DU MATCH", "5 derniers matchs", "Buts attendus (xG)", "Tirs", "Tirs cadrés", "Possession",
        "Joueurs à suivre", "Fin du match", "Analyse · Stats · Scores en direct", "Statistiques du match", "Chances de victoire", "Nul", "Buts marqués (moy.)", "Buts encaissés (moy.)", "Face-à-face", "VND"),
 "tr": ("MAÇ ANALİZİ", "MAÇ DEĞERLENDİRMESİ", "Son 5 maç", "Beklenen gol (xG)", "Şut", "İsabetli şut", "Topa sahip olma",
        "Takip edilecek oyuncular", "Maç sonu", "Analiz · İstatistik · Canlı skor", "Maç istatistikleri", "Kazanma şansı", "Beraberlik", "Atılan gol (ort.)", "Yenilen gol (ort.)", "Aralarındaki maçlar", "GBM"),
 "fa": ("تحلیل بازی", "مرور بازی", "۵ بازی اخیر", "گل مورد انتظار (xG)", "شوت", "شوت در چارچوب", "مالکیت توپ",
        "بازیکنان مهم", "پایان بازی", "تحلیل · آمار · نتایج زنده", "آمار بازی", "شانس برد", "تساوی", "گل زده (میانگین)", "گل خورده (میانگین)", "رو در رو", "بمش"),
 "id": ("ANALISIS LAGA", "ULASAN LAGA", "5 laga terakhir", "Gol harapan (xG)", "Tembakan", "Tepat sasaran", "Penguasaan bola",
        "Pemain yang patut diwaspadai", "Selesai", "Analisis · Statistik · Skor langsung", "Statistik laga", "Peluang menang", "Seri", "Gol dicetak (rata-rata)", "Gol kebobolan (rata-rata)", "Head-to-head", "MSK"),
 "hi": ("मैच विश्लेषण", "मैच समीक्षा", "पिछले 5 मैच", "अपेक्षित गोल (xG)", "शॉट", "निशाने पर", "गेंद पर कब्ज़ा",
        "इन खिलाड़ियों पर नज़र", "मैच समाप्त", "विश्लेषण · आँकड़े · लाइव स्कोर", "मैच आँकड़े", "जीत की संभावना", "ड्रॉ", "किए गए गोल (औसत)", "खाए गोल (औसत)", "आमने-सामने", "जडह"),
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
    logo = crest(url, cache, 168)
    if logo:
        img.paste(logo, (cx - logo.width // 2, cy - logo.height // 2), logo)
    else:
        d.text((cx, cy), (name[:1] or "?").upper(), font=font(90), fill=INK, anchor="mm")


def _row(d, y, label, a, b, rtl, fmt=lambda v: f"{v:g}"):
    d.text((W / 2, y), label, font=font(28, False), fill=MUTE, anchor="mm")
    left, right = (b, a) if rtl else (a, b)
    d.text((120, y), fmt(left), font=font(40), fill=WHITE, anchor="lm")
    d.text((W - 120, y), fmt(right), font=font(40), fill=WHITE, anchor="rm")
    total = (left or 0) + (right or 0)
    if not total:                       # nothing to compare: an even split
        left, right, total = 1, 1, 2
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


def form(data, team, kickoff, n=5):
    """The club's last n results we know of before kick-off, newest first: [(gf, ga), ...]."""
    rows = []
    for m in data.get("past") or []:
        if m.get("hg") is None or m.get("kickoff", "") >= kickoff:
            continue
        if str(m.get("hk")) == str(team):
            rows.append((m["kickoff"], m["hg"], m["ag"]))
        elif str(m.get("ak")) == str(team):
            rows.append((m["kickoff"], m["ag"], m["hg"]))
    rows.sort(reverse=True)
    return [(gf, ga) for _, gf, ga in rows[:n]]


def h2h(data, home, away, kickoff):
    """(home wins, draws, away wins) in earlier meetings we know of."""
    out = [0, 0, 0]
    for m in data.get("past") or []:
        if m.get("hg") is None or m.get("kickoff", "") >= kickoff:
            continue
        pair = (str(m.get("hk")), str(m.get("ak")))
        if pair not in ((str(home), str(away)), (str(away), str(home))):
            continue
        gh, ga = (m["hg"], m["ag"]) if pair[0] == str(home) else (m["ag"], m["hg"])
        out[0 if gh > ga else 1 if gh == ga else 2] += 1
    return out


def _form_dots(d, cx, results, letters, rtl=False):
    size, gap = 46, 10
    x = cx - (len(results) * (size + gap) - gap) / 2
    for gf, ga in (results if rtl else list(reversed(results))):   # newest last in reading order
        k = 0 if gf > ga else 1 if gf == ga else 2
        col = ((64, 214, 150), (150, 166, 158), (240, 90, 90))[k]
        d.rounded_rectangle([x, 614, x + size, 614 + size], radius=12, fill=col)
        d.text((x + size / 2, 614 + size / 2), letters[k], font=font(26), fill=INK, anchor="mm")
        x += size + gap


def render(data, match, lang, cache, facts=None):
    """facts: a finished match's report facts (news.facts_for); None before kick-off."""
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    import card_backgrounds
    done = facts is not None or match.get("hg") is not None
    tag, bg = card_backgrounds.chosen(cache.parent, "report" if done else "analysis")
    ng = sum(1 for e in (facts or {}).get("events") or [] if e.get("code") in ("goal", "pen", "own"))
    key = f'a6|{match["id"]}|{lang}|{match.get("hg")}|{match.get("ag")}|{bool(facts)}|{ng}|{tag}'
    out = cache / ("analysis-" + hashlib.sha256(key.encode()).hexdigest()[:24] + ".jpg")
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
        scorers = {}                                   # one line per scorer: "Lewandowski  12' 45' (P)"
        for e in (facts.get("events") or []):
            if e["code"] in ("goal", "pen", "own"):
                mark = f'{e["min"]}\'' + (" (P)" if e["code"] == "pen" else " (OG)" if e["code"] == "own" else "")
                scorers.setdefault((e["side"], e["player"]), []).append(mark)
        watch = [(side, f'{name}  {" ".join(mins)}') for (side, name), mins in scorers.items()]
        caption = c[10]
    else:
        try:
            import analysis_v2
            names = [league_seo.names(data, match["hk"]), league_seo.names(data, match["ak"])]
            sidesv2 = analysis_v2.build(match, names) or []
        except Exception:
            sidesv2 = []
        caption = c[2]
        pct = lambda x: f"{x:g}%"
        num = lambda x: f"{x:g}"
        if match.get("pH") is not None:                     # free match: our public win chances
            rows.append((f'{c[11]} · {c[12]} \u2066{round(match.get("pD", 0) * 100)}%\u2069',
                         round(match["pH"] * 100), round(match["pA"] * 100), pct))
        fh, fa = form(data, match["hk"], match["kickoff"]), form(data, match["ak"], match["kickoff"])
        if len(sidesv2) == 2:                                # fall back to the competition's own results
            for i, side in enumerate(sidesv2):
                if len([fh, fa][i]) < 3 and side.get("games"):
                    (fh if i == 0 else fa)[:] = [(g["gf"], g["ga"]) for g in side["games"][:5]]
        for team, cx in sides:
            res = fh if str(team) == str(match["hk"]) else fa
            if res:
                _form_dots(d, cx, res, c[16], rtl)
        if fh and fa:
            avg = lambda res, i: round(sum(r[i] for r in res) / len(res), 1)
            rows.append((c[13], avg(fh, 0), avg(fa, 0), num))
            rows.append((c[14], avg(fh, 1), avg(fa, 1), num))
        if len(sidesv2) == 2:
            ha, aa = sidesv2[0]["avg"], sidesv2[1]["avg"]
            for k, label in (("xg", c[3]), ("on", c[5]), ("pos", c[6]), ("sh", c[4])):
                if len(rows) < 4 and ha.get(k) is not None and aa.get(k) is not None:
                    rows.append((label, ha[k], aa[k], pct if k == "pos" else num))
            for side, sv in zip(("home", "away"), sidesv2):
                best = analysis_v2.danger(sv["players"])
                if best:
                    watch.append((side, f'{best["name"]}  ·  {best["g"]}G  {best["a"]}A'))
        meet = h2h(data, match["hk"], match["ak"], match["kickoff"])
        if sum(meet) and len(rows) < 4:
            rows.append((f"{c[15]} · {c[12]} {meet[1]}", meet[0], meet[2], num))

    if watch and not facts:
        rows = rows[:3]
    lines = max(sum(1 for s_, _ in watch if s_ == "home"), sum(1 for s_, _ in watch if s_ == "away"))
    start = 650 if done else 690
    if facts and lines:                                # every scorer must fit: drop statistic rows before any goal
        while len(rows) > 2 and start + 70 + len(rows) * 104 + 28 + lines * 34 > 1180:
            rows = rows[:-1]
    panel_h = 70 + max(1, len(rows)) * 104
    avail = 1180 - (start + panel_h + 28 + (0 if facts else 44))
    lh = max(30, min(46, avail // max(lines, 1))) if lines else 46
    block = panel_h + (28 + (0 if facts else 44) + lh * lines if watch else 0)
    top = start + max(0, (1170 - start - block) // 2)                # centre the content between the teams and the footer
    _glass(img, [70, top, W - 70, top + panel_h])
    d = ImageDraw.Draw(img, "RGBA")
    d.text((W / 2, top + 40), caption, font=font(30), fill=LIME, anchor="mm")
    if rows:
        for i, (label, a, b, fmt) in enumerate(rows[:4]):
            _row(d, top + 100 + i * 104, label, a, b, rtl, fmt)
    else:
        d.text((W / 2, top + 100), "yalla90.app", font=font(40), fill=WHITE, anchor="mm")
    y = top + panel_h + 28
    if watch:
        if not facts:
            d.text((W / 2, y + 6), c[7], font=font(28), fill=MUTE, anchor="mm")
            y += 44
        ys = {"home": y, "away": y}
        fs = 30 if lh >= 40 else 26 if lh >= 34 else 23
        for side, text in watch:
            yy = ys.get(side, y)
            home_side = side == "home"
            left = home_side != rtl
            x, anchor = (130, "lm") if left else (W - 130, "rm")
            c_ = lh // 2 - 3
            d.ellipse([x - 26 if left else x + 12, yy + c_ - 7, x - 12 if left else x + 26, yy + c_ + 7], fill=HOME if home_side else AWAY)
            d.text((x, yy + c_), text, font=fit(d, text, fs, 400, False), fill=WHITE, anchor=anchor)
            ys[side] = yy + lh

    d.rounded_rectangle([300, 1196, W - 300, 1262], radius=33, fill=LIME)
    d.text((W / 2, 1229), "yalla90.app", font=font(40), fill=INK, anchor="mm")
    d.text((W / 2, 1298), c[9], font=fit(d, c[9], 26, W - 200, False), fill=MUTE, anchor="mm")
    tmp = out.with_suffix(".tmp")
    img.convert("RGB").save(tmp, "JPEG", quality=88)
    tmp.replace(out)
    return out
