"""Match reports ("News"): after every finished match a report is written from the verified match record
(score, goals, cards, statistics, line-ups, ratings) and published in all 10 languages.

EDITOR writes each report, QA checks the facts (the score must match the goal events), and both steps are
recorded as Corporate Centre tasks. Every sentence comes from API-Football data: nothing is invented."""
import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from html import escape

import seo

SCHEMA = """CREATE TABLE IF NOT EXISTS news_reports(
  fixture TEXT PRIMARY KEY, league TEXT NOT NULL, kickoff TEXT NOT NULL, facts TEXT NOT NULL,
  status TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS news_kickoff ON news_reports(kickoff);"""
FINAL = {"FT", "AET", "PEN"}
LANGS = tuple(seo.LANGUAGES)

T = {
 "en": dict(news="News", hub="Match reports", hub_sub="Every finished match, reported from the official match data.",
   win="{w} beat {l} {s}", draw="{h} and {a} draw {s}", lead_win="{w} beat {l} {s} in the {lg} on {d}.",
   lead_draw="{h} and {a} drew {s} in the {lg} on {d}.", ht="It was {s} at half-time.", goals="Goals", key="Key moments",
   stats="Match statistics", info="Match facts", venue="Venue", ref="Referee", round="Round", ht_l="Half-time",
   pred="YALLA90 prediction", correct="Correct", wrong="Missed", motm="Top-rated player", related="More match reports",
   full="Open the full match page", read="Read report", goal="Goal", own="Own goal", pen="Penalty", miss="Missed penalty",
   yellow="Yellow card", red="Red card", sub="Substitution", var="VAR", poss="Possession", shots="Shots",
   sot="Shots on target", corners="Corners", fouls="Fouls", xg="Expected goals (xG)", nogoal="No goals were scored.",
   red_s="{p} ({t}) was sent off in minute {m}.", stat_s="{t} had {p} of the ball and {s} shots, {o} on target.",
   pred_s="YALLA90's pre-match prediction — {tip} — was {res}.", res_ok="correct", res_bad="not correct",
   tip_h="{t} to win", tip_d="Draw", tip_1x="Home win or draw", tip_x2="Away win or draw", tip_o="Over {n} goals",
   tip_u="Under {n} goals", lineups="Line-ups", all="All", ago="Published", scorer_s="Scorers: {list}."),
 "ar": dict(news="الأخبار", hub="تقارير المباريات", hub_sub="كل مباراة منتهية، بتقرير من بيانات المباراة الرسمية.",
   win="{w} يفوز على {l} {s}", draw="تعادل {h} و{a} {s}", lead_win="فاز {w} على {l} بنتيجة {s} في {lg} يوم {d}.",
   lead_draw="تعادل {h} و{a} بنتيجة {s} في {lg} يوم {d}.", ht="انتهى الشوط الأول بنتيجة {s}.", goals="الأهداف", key="أبرز اللحظات",
   stats="إحصائيات المباراة", info="معلومات المباراة", venue="الملعب", ref="الحكم", round="الجولة", ht_l="الشوط الأول",
   pred="توقع YALLA90", correct="صحيح", wrong="خاطئ", motm="الأعلى تقييماً", related="تقارير مباريات أخرى",
   full="افتح صفحة المباراة الكاملة", read="اقرأ التقرير", goal="هدف", own="هدف عكسي", pen="ركلة جزاء", miss="ركلة جزاء ضائعة",
   yellow="بطاقة صفراء", red="بطاقة حمراء", sub="تبديل", var="VAR", poss="الاستحواذ", shots="التسديدات",
   sot="على المرمى", corners="الركنيات", fouls="الأخطاء", xg="الأهداف المتوقعة (xG)", nogoal="لم تُسجّل أهداف.",
   red_s="طُرد {p} ({t}) في الدقيقة {m}.", stat_s="استحوذ {t} على {p} من الكرة وسدد {s} كرات، {o} منها على المرمى.",
   pred_s="توقع YALLA90 قبل المباراة — {tip} — كان {res}.", res_ok="صحيحاً", res_bad="غير صحيح",
   tip_h="فوز {t}", tip_d="تعادل", tip_1x="فوز صاحب الأرض أو التعادل", tip_x2="فوز الضيف أو التعادل", tip_o="أكثر من {n} أهداف",
   tip_u="أقل من {n} أهداف", lineups="التشكيلات", all="الكل", ago="نُشر", scorer_s="المسجلون: {list}."),
 "ku": dict(news="هەواڵ", hub="ڕاپۆرتی یارییەکان", hub_sub="هەموو یارییەکی تەواوبوو، بە ڕاپۆرتێک لە داتای فەرمیی یارییەکە.",
   win="{w} {l} ی {s} بردەوە", draw="{h} و {a} {s} یەکسان بوون", lead_win="{w} لە {lg} ـدا لە {d} بە ئەنجامی {s} {l} ی بردەوە.",
   lead_draw="{h} و {a} لە {lg} ـدا لە {d} بە ئەنجامی {s} یەکسان بوون.", ht="لە کۆتایی نیوەی یەکەمدا ئەنجام {s} بوو.", goals="گۆڵەکان", key="ساتە گرنگەکان",
   stats="ئاماری یاری", info="زانیاریی یاری", venue="یاریگا", ref="دادوەر", round="گەڕ", ht_l="نیوەی یەکەم",
   pred="پێشبینیی YALLA90", correct="ڕاست", wrong="هەڵە", motm="بەرزترین نمرە", related="ڕاپۆرتی یارییەکانی تر",
   full="پەڕەی تەواوی یارییەکە بکەرەوە", read="ڕاپۆرت بخوێنەرەوە", goal="گۆڵ", own="گۆڵی خۆیی", pen="پێنالتی", miss="پێنالتیی بەفیڕۆچوو",
   yellow="کارتی زەرد", red="کارتی سوور", sub="گۆڕینی یاریزان", var="VAR", poss="دەستگرتن بە تۆپ", shots="شوت",
   sot="شوت بۆ ناو گۆڵ", corners="کۆڕنەر", fouls="هەڵە", xg="گۆڵی چاوەڕوانکراو (xG)", nogoal="هیچ گۆڵێک تۆمار نەکرا.",
   red_s="{p} ({t}) لە خولەکی {m} دەرکرا.", stat_s="{t} {p} ی تۆپەکەی بەدەستەوە بوو و {s} شوتی کرد، {o} یان بۆ ناو گۆڵ.",
   pred_s="پێشبینیی پێش یاریی YALLA90 — {tip} — {res} بوو.", res_ok="ڕاست", res_bad="هەڵە",
   tip_h="بردنەوەی {t}", tip_d="یەکسان", tip_1x="بردنەوەی خانەخوێ یان یەکسان", tip_x2="بردنەوەی میوان یان یەکسان", tip_o="زیاتر لە {n} گۆڵ",
   tip_u="کەمتر لە {n} گۆڵ", lineups="پێکهاتەکان", all="هەموو", ago="بڵاوکرایەوە", scorer_s="گۆڵکاران: {list}."),
 "es": dict(news="Noticias", hub="Crónicas de partidos", hub_sub="Cada partido terminado, contado con los datos oficiales del encuentro.",
   win="{w} vence a {l} {s}", draw="{h} y {a} empatan {s}", lead_win="{w} venció a {l} por {s} en {lg} el {d}.",
   lead_draw="{h} y {a} empataron {s} en {lg} el {d}.", ht="Al descanso el marcador era {s}.", goals="Goles", key="Momentos clave",
   stats="Estadísticas del partido", info="Datos del partido", venue="Estadio", ref="Árbitro", round="Jornada", ht_l="Descanso",
   pred="Pronóstico de YALLA90", correct="Acierto", wrong="Fallo", motm="Mejor valorado", related="Más crónicas",
   full="Abrir la página completa del partido", read="Leer crónica", goal="Gol", own="Gol en propia", pen="Penalti", miss="Penalti fallado",
   yellow="Tarjeta amarilla", red="Tarjeta roja", sub="Cambio", var="VAR", poss="Posesión", shots="Tiros",
   sot="Tiros a puerta", corners="Córners", fouls="Faltas", xg="Goles esperados (xG)", nogoal="No hubo goles.",
   red_s="{p} ({t}) fue expulsado en el minuto {m}.", stat_s="{t} tuvo el {p} de posesión y {s} tiros, {o} a puerta.",
   pred_s="El pronóstico previo de YALLA90 — {tip} — fue {res}.", res_ok="correcto", res_bad="incorrecto",
   tip_h="Gana {t}", tip_d="Empate", tip_1x="Local o empate", tip_x2="Visitante o empate", tip_o="Más de {n} goles",
   tip_u="Menos de {n} goles", lineups="Alineaciones", all="Todas", ago="Publicado", scorer_s="Goleadores: {list}."),
 "pt": dict(news="Notícias", hub="Relatos das partidas", hub_sub="Cada jogo encerrado, relatado com os dados oficiais da partida.",
   win="{w} vence {l} por {s}", draw="{h} e {a} empatam {s}", lead_win="{w} venceu {l} por {s} pela {lg} em {d}.",
   lead_draw="{h} e {a} empataram em {s} pela {lg} em {d}.", ht="No intervalo o placar era {s}.", goals="Gols", key="Momentos-chave",
   stats="Estatísticas da partida", info="Dados da partida", venue="Estádio", ref="Árbitro", round="Rodada", ht_l="Intervalo",
   pred="Palpite do YALLA90", correct="Acertou", wrong="Errou", motm="Melhor avaliado", related="Mais relatos",
   full="Abrir a página completa do jogo", read="Ler relato", goal="Gol", own="Gol contra", pen="Pênalti", miss="Pênalti perdido",
   yellow="Cartão amarelo", red="Cartão vermelho", sub="Substituição", var="VAR", poss="Posse de bola", shots="Finalizações",
   sot="No alvo", corners="Escanteios", fouls="Faltas", xg="Gols esperados (xG)", nogoal="Não houve gols.",
   red_s="{p} ({t}) foi expulso aos {m} minutos.", stat_s="{t} teve {p} de posse e {s} finalizações, {o} no alvo.",
   pred_s="O palpite do YALLA90 antes do jogo — {tip} — estava {res}.", res_ok="certo", res_bad="errado",
   tip_h="Vitória do {t}", tip_d="Empate", tip_1x="Mandante ou empate", tip_x2="Visitante ou empate", tip_o="Mais de {n} gols",
   tip_u="Menos de {n} gols", lineups="Escalações", all="Todas", ago="Publicado", scorer_s="Gols: {list}."),
 "fr": dict(news="Actualités", hub="Comptes rendus des matchs", hub_sub="Chaque match terminé, raconté à partir des données officielles.",
   win="{w} bat {l} {s}", draw="{h} et {a} font match nul {s}", lead_win="{w} a battu {l} {s} en {lg} le {d}.",
   lead_draw="{h} et {a} ont fait match nul {s} en {lg} le {d}.", ht="À la mi-temps, le score était de {s}.", goals="Buts", key="Moments clés",
   stats="Statistiques du match", info="Infos du match", venue="Stade", ref="Arbitre", round="Journée", ht_l="Mi-temps",
   pred="Pronostic YALLA90", correct="Juste", wrong="Raté", motm="Mieux noté", related="Autres comptes rendus",
   full="Ouvrir la page complète du match", read="Lire le compte rendu", goal="But", own="But contre son camp", pen="Penalty", miss="Penalty manqué",
   yellow="Carton jaune", red="Carton rouge", sub="Remplacement", var="VAR", poss="Possession", shots="Tirs",
   sot="Tirs cadrés", corners="Corners", fouls="Fautes", xg="Buts attendus (xG)", nogoal="Aucun but n'a été marqué.",
   red_s="{p} ({t}) a été expulsé à la {m}e minute.", stat_s="{t} a eu {p} de possession et {s} tirs, dont {o} cadrés.",
   pred_s="Le pronostic d'avant-match de YALLA90 — {tip} — était {res}.", res_ok="juste", res_bad="faux",
   tip_h="Victoire de {t}", tip_d="Match nul", tip_1x="Domicile ou nul", tip_x2="Extérieur ou nul", tip_o="Plus de {n} buts",
   tip_u="Moins de {n} buts", lineups="Compositions", all="Toutes", ago="Publié", scorer_s="Buteurs : {list}."),
 "tr": dict(news="Haberler", hub="Maç raporları", hub_sub="Biten her maç, resmi maç verileriyle raporlanır.",
   win="{w}, {l} karşısında {s} kazandı", draw="{h} ile {a} {s} berabere", lead_win="{w}, {d} tarihinde {lg} maçında {l} karşısında {s} kazandı.",
   lead_draw="{h} ile {a}, {d} tarihinde {lg} maçında {s} berabere kaldı.", ht="İlk yarı {s} sona erdi.", goals="Goller", key="Önemli anlar",
   stats="Maç istatistikleri", info="Maç bilgileri", venue="Stadyum", ref="Hakem", round="Hafta", ht_l="İlk yarı",
   pred="YALLA90 tahmini", correct="Doğru", wrong="Yanlış", motm="En yüksek puan", related="Diğer maç raporları",
   full="Maçın tam sayfasını aç", read="Raporu oku", goal="Gol", own="Kendi kalesine", pen="Penaltı", miss="Kaçan penaltı",
   yellow="Sarı kart", red="Kırmızı kart", sub="Oyuncu değişikliği", var="VAR", poss="Topa sahip olma", shots="Şut",
   sot="İsabetli şut", corners="Korner", fouls="Faul", xg="Beklenen gol (xG)", nogoal="Gol atılmadı.",
   red_s="{p} ({t}) {m}. dakikada kırmızı kart gördü.", stat_s="{t} topa %{p_raw} sahip oldu ve {s} şut çekti, {o} isabetli.",
   pred_s="YALLA90'ın maç öncesi tahmini — {tip} — {res}.", res_ok="doğru çıktı", res_bad="tutmadı",
   tip_h="{t} kazanır", tip_d="Beraberlik", tip_1x="Ev sahibi veya beraberlik", tip_x2="Deplasman veya beraberlik", tip_o="{n} üstü gol",
   tip_u="{n} altı gol", lineups="Kadrolar", all="Tümü", ago="Yayınlandı", scorer_s="Golcüler: {list}."),
 "fa": dict(news="اخبار", hub="گزارش بازی‌ها", hub_sub="گزارش هر بازی تمام‌شده بر اساس داده‌های رسمی بازی.",
   win="{w} {s} {l} را برد", draw="{h} و {a} {s} مساوی کردند", lead_win="{w} در {lg} در تاریخ {d} با نتیجه {s} {l} را شکست داد.",
   lead_draw="{h} و {a} در {lg} در تاریخ {d} با نتیجه {s} مساوی کردند.", ht="نیمه اول با نتیجه {s} به پایان رسید.", goals="گل‌ها", key="لحظات کلیدی",
   stats="آمار بازی", info="اطلاعات بازی", venue="ورزشگاه", ref="داور", round="هفته", ht_l="نیمه اول",
   pred="پیش‌بینی YALLA90", correct="درست", wrong="اشتباه", motm="بالاترین نمره", related="گزارش‌های دیگر",
   full="باز کردن صفحه کامل بازی", read="خواندن گزارش", goal="گل", own="گل به خودی", pen="پنالتی", miss="پنالتی از دست رفته",
   yellow="کارت زرد", red="کارت قرمز", sub="تعویض", var="VAR", poss="مالکیت توپ", shots="شوت",
   sot="شوت در چارچوب", corners="کرنر", fouls="خطا", xg="گل مورد انتظار (xG)", nogoal="گلی به ثمر نرسید.",
   red_s="{p} ({t}) در دقیقه {m} اخراج شد.", stat_s="{t} {p} مالکیت توپ داشت و {s} شوت زد که {o} شوت در چارچوب بود.",
   pred_s="پیش‌بینی پیش از بازی YALLA90 — {tip} — {res} بود.", res_ok="درست", res_bad="نادرست",
   tip_h="برد {t}", tip_d="مساوی", tip_1x="برد میزبان یا مساوی", tip_x2="برد میهمان یا مساوی", tip_o="بیش از {n} گل",
   tip_u="کمتر از {n} گل", lineups="ترکیب‌ها", all="همه", ago="منتشر شد", scorer_s="گلزنان: {list}."),
 "id": dict(news="Berita", hub="Laporan pertandingan", hub_sub="Setiap laga yang selesai, dilaporkan dari data resmi pertandingan.",
   win="{w} kalahkan {l} {s}", draw="{h} dan {a} imbang {s}", lead_win="{w} mengalahkan {l} {s} di {lg} pada {d}.",
   lead_draw="{h} dan {a} bermain imbang {s} di {lg} pada {d}.", ht="Babak pertama berakhir {s}.", goals="Gol", key="Momen penting",
   stats="Statistik pertandingan", info="Info pertandingan", venue="Stadion", ref="Wasit", round="Pekan", ht_l="Babak pertama",
   pred="Prediksi YALLA90", correct="Tepat", wrong="Meleset", motm="Nilai tertinggi", related="Laporan lainnya",
   full="Buka halaman lengkap pertandingan", read="Baca laporan", goal="Gol", own="Gol bunuh diri", pen="Penalti", miss="Penalti gagal",
   yellow="Kartu kuning", red="Kartu merah", sub="Pergantian", var="VAR", poss="Penguasaan bola", shots="Tembakan",
   sot="Tepat sasaran", corners="Sepak pojok", fouls="Pelanggaran", xg="Gol harapan (xG)", nogoal="Tidak ada gol.",
   red_s="{p} ({t}) diusir wasit di menit {m}.", stat_s="{t} menguasai bola {p} dan melepas {s} tembakan, {o} tepat sasaran.",
   pred_s="Prediksi YALLA90 sebelum laga — {tip} — {res}.", res_ok="tepat", res_bad="meleset",
   tip_h="{t} menang", tip_d="Seri", tip_1x="Tuan rumah atau seri", tip_x2="Tamu atau seri", tip_o="Lebih dari {n} gol",
   tip_u="Kurang dari {n} gol", lineups="Susunan pemain", all="Semua", ago="Terbit", scorer_s="Pencetak gol: {list}."),
 "hi": dict(news="समाचार", hub="मैच रिपोर्ट", hub_sub="हर खत्म हुए मैच की रिपोर्ट, आधिकारिक मैच डेटा से।",
   win="{w} ने {l} को {s} से हराया", draw="{h} और {a} {s} से बराबर", lead_win="{w} ने {d} को {lg} में {l} को {s} से हराया।",
   lead_draw="{h} और {a} ने {d} को {lg} में {s} से ड्रॉ खेला।", ht="हाफ़-टाइम पर स्कोर {s} था।", goals="गोल", key="अहम पल",
   stats="मैच आँकड़े", info="मैच जानकारी", venue="स्टेडियम", ref="रेफ़री", round="राउंड", ht_l="हाफ़-टाइम",
   pred="YALLA90 भविष्यवाणी", correct="सही", wrong="गलत", motm="सर्वोच्च रेटिंग", related="और मैच रिपोर्ट",
   full="पूरा मैच पेज खोलें", read="रिपोर्ट पढ़ें", goal="गोल", own="आत्मघाती गोल", pen="पेनल्टी", miss="चूकी पेनल्टी",
   yellow="पीला कार्ड", red="लाल कार्ड", sub="बदलाव", var="VAR", poss="गेंद पर कब्ज़ा", shots="शॉट",
   sot="निशाने पर", corners="कॉर्नर", fouls="फ़ाउल", xg="अपेक्षित गोल (xG)", nogoal="कोई गोल नहीं हुआ।",
   red_s="{p} ({t}) को {m}वें मिनट में बाहर भेजा गया।", stat_s="{t} के पास {p} कब्ज़ा रहा और {s} शॉट लगाए, {o} निशाने पर।",
   pred_s="मैच से पहले YALLA90 की भविष्यवाणी — {tip} — {res} रही।", res_ok="सही", res_bad="गलत",
   tip_h="{t} जीतेगा", tip_d="ड्रॉ", tip_1x="घरेलू जीत या ड्रॉ", tip_x2="मेहमान जीत या ड्रॉ", tip_o="{n} से ज़्यादा गोल",
   tip_u="{n} से कम गोल", lineups="लाइन-अप", all="सभी", ago="प्रकाशित", scorer_s="गोल करने वाले: {list}।"),
}
STAT_KEYS = (("Ball Possession", "poss"), ("Total Shots", "shots"), ("Shots on Goal", "sot"), ("Corner Kicks", "corners"),
             ("Fouls", "fouls"), ("expected_goals", "xg"))


def ensure(c):
    c.executescript(SCHEMA)


def prefix(language):
    return "" if language == "en" else f"/lang/{language}"


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:70] or "match"


def _team_link(language, side):
    import club_pages
    return escape(club_pages.team_path(language, side["id"], side["name"]), quote=True)


def path(language, facts=None):
    if not facts:
        return prefix(language) + "/news"
    return prefix(language) + f'/news/{facts["fixture"]}-{slug(facts["home"]["name"] + " " + facts["away"]["name"])}'


# ------------------------------------------------------------------ facts from the verified match record
def _minute(e):
    t = e.get("time") or {}
    m, x = t.get("elapsed"), t.get("extra")
    return f"{m}+{x}" if m is not None and x else (str(m) if m is not None else "")


def facts_for(data, match, record):
    teams = data.get("teams", {})
    tname = lambda key: (teams.get(str(key)) or teams.get(key) or [str(key)])[0]
    tlogo = lambda key: (lambda f: f[4] if len(f) > 4 else None)(teams.get(str(key)) or teams.get(key) or [])
    rt = record.get("teams") or {}
    side = {str((rt.get("home") or {}).get("id")): "home", str((rt.get("away") or {}).get("id")): "away"}
    events = []
    for e in record.get("events") or []:
        kind, detail = e.get("type"), e.get("detail") or ""
        code = ("own" if detail == "Own Goal" else "pen" if detail == "Penalty" else "miss" if detail == "Missed Penalty" else "goal") \
            if kind == "Goal" else ("red" if "Red" in detail or "Second Yellow" in detail else "yellow") if kind == "Card" \
            else "sub" if kind == "subst" else "var" if kind == "Var" else None
        if not code:
            continue
        events.append({"min": _minute(e), "code": code, "side": side.get(str((e.get("team") or {}).get("id")), ""),
                       "player": (e.get("player") or {}).get("name") or "", "assist": (e.get("assist") or {}).get("name") or "",
                       "pid": (e.get("player") or {}).get("id"), "aid": (e.get("assist") or {}).get("id")})
    stats = {}
    for block in record.get("statistics") or []:
        s = side.get(str((block.get("team") or {}).get("id")))
        for item in block.get("statistics") or []:
            key = dict(STAT_KEYS).get(item.get("type"))
            if s and key and item.get("value") is not None:
                stats.setdefault(key, {})[s] = item["value"]
    best = None
    for block in record.get("players") or []:
        s = side.get(str((block.get("team") or {}).get("id")))
        for p in block.get("players") or []:
            try:
                rating = float(((p.get("statistics") or [{}])[0].get("games") or {}).get("rating") or 0)
            except (TypeError, ValueError):
                continue
            if rating and (not best or rating > best["rating"]):
                best = {"name": (p.get("player") or {}).get("name"), "rating": round(rating, 1), "side": s,
                        "id": (p.get("player") or {}).get("id"), "photo": (p.get("player") or {}).get("photo")}
    fx = record.get("fixture") or {}
    sc = record.get("score") or {}
    goals = record.get("goals") or {}
    lineups = [{"side": side.get(str((l.get("team") or {}).get("id")), ""), "formation": l.get("formation"),
                "coach": (l.get("coach") or {}).get("name"),
                "xi": [(p.get("player") or {}).get("name") for p in l.get("startXI") or []][:11],
                "ids": [(p.get("player") or {}).get("id") for p in l.get("startXI") or []][:11]} for l in record.get("lineups") or []]
    league = data.get("leagues", {}).get(str(match["league"]), {})
    tip = match.get("tip") or {}
    return {
        "fixture": str(match["id"]), "league": {"id": str(match["league"]), "name": league.get("name") or (record.get("league") or {}).get("name"),
                                                "country": league.get("country"), "round": (record.get("league") or {}).get("round")},
        "kickoff": match["kickoff"], "status": (fx.get("status") or {}).get("short"),
        "venue": " · ".join(x for x in ((fx.get("venue") or {}).get("name"), (fx.get("venue") or {}).get("city")) if x),
        "referee": fx.get("referee"),
        "home": {"id": str(match["hk"]), "name": tname(match["hk"]), "logo": tlogo(match["hk"])},
        "away": {"id": str(match["ak"]), "name": tname(match["ak"]), "logo": tlogo(match["ak"])},
        "score": [goals.get("home"), goals.get("away")],
        "ht": [(sc.get("halftime") or {}).get("home"), (sc.get("halftime") or {}).get("away")],
        "pen": [(sc.get("penalty") or {}).get("home"), (sc.get("penalty") or {}).get("away")],
        "events": events, "stats": stats, "best": best, "lineups": lineups,
        "tip": tip.get("k"), "tip_p": tip.get("p"),
    }


def check(f):
    """QA: the score must equal the goal events, and both teams and a final status must be present."""
    problems = []
    if f["status"] not in FINAL:
        problems.append("match not final")
    if None in f["score"]:
        problems.append("score missing")
    elif f["events"]:
        scored = {"home": 0, "away": 0}
        for e in f["events"]:
            if e["code"] in ("goal", "pen", "own"):
                scored[e["side"]] = scored.get(e["side"], 0) + 1
        if [scored["home"], scored["away"]] != f["score"] and f["status"] == "FT":
            problems.append("goal events do not add up to the score")
    return problems


def generate(c, data, now=None, record_for=None, corporate=None):
    """Write reports for matches that finished in the last three days. Returns how many were published."""
    import match_data
    from model import hit
    ensure(c)
    now = now or datetime.now(timezone.utc)
    record_for = record_for or (lambda mid: next((r for r in (match_data.read("fixtures", {"id": mid}) or [])
                                                  if str((r.get("fixture") or {}).get("id")) == mid), None))
    published = 0
    for m in data.get("past", []) or []:
        mid = str(m.get("id", ""))
        if not mid.isdecimal() or m.get("hg") is None:
            continue
        try:
            kick = datetime.fromisoformat(m["kickoff"].replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue
        if not now - timedelta(days=3) <= kick <= now:
            continue
        row = c.execute("SELECT status,updated FROM news_reports WHERE fixture=?", (mid,)).fetchone()
        if row and row[0] == "published" and row[1] < (kick + timedelta(hours=8)).isoformat() and now > kick + timedelta(hours=8):
            pass                                  # one late refresh once the record is complete
        elif row and row[0] == "published":
            continue
        record = record_for(mid)
        if not record:
            continue
        f = facts_for(data, m, record)
        if f["tip"] and None not in f["score"]:
            try:
                f["tip_hit"] = bool(hit(f["tip"], f["score"][0], f["score"][1]))
            except KeyError:
                f["tip"] = None
        problems = check(f)
        status = "published" if not problems else "held"
        stamp = now.isoformat(timespec="seconds")
        c.execute("INSERT INTO news_reports VALUES(?,?,?,?,?,?,?) ON CONFLICT(fixture) DO UPDATE SET facts=excluded.facts,"
                  "status=excluded.status,updated=excluded.updated", (mid, f["league"]["id"], m["kickoff"], json.dumps(f, ensure_ascii=False),
                                                                     status, stamp, stamp))
        if not row:
            _record_work(corporate, f, problems)
        published += status == "published" and not row
    return published


def _record_work(store, f, problems):
    """EDITOR wrote the report; QA checked it. Both are visible in the Corporate Centre."""
    if store is None:
        return
    try:
        from corporate import core
        name = f'{f["home"]["name"]} {f["score"][0]}–{f["score"][1]} {f["away"]["name"]}'
        with store.open() as db, core.atomic(db):
            for role, title, ok in (("EDITOR", "News · report written", True), ("QA", "News · facts checked", not problems)):
                task = core.create_task(db, {"role": role, "title": title, "objective": name[:300]}, "News desk",
                                        occurrence=f'news:{f["fixture"]}:{role}')
                db.execute("UPDATE tasks SET state=?,validation=?,updated=? WHERE id=?",
                           ("completed" if ok else "failed", "; ".join(problems) or "verified against API-Football",
                            core.stamp(), task))
    except Exception:
        pass


# ------------------------------------------------------------------ reading
def reports(c, limit=60, league=None, exclude=None):
    ensure(c)
    sql = "SELECT facts,updated FROM news_reports WHERE status='published'"
    args = []
    if league:
        sql += " AND league=?"
        args.append(str(league))
    if exclude:
        sql += " AND fixture<>?"
        args.append(str(exclude))
    sql += " ORDER BY kickoff DESC LIMIT ?"
    args.append(limit)
    return [dict(json.loads(f), published=u) for f, u in c.execute(sql, args)]


def report(c, fixture):
    ensure(c)
    row = c.execute("SELECT facts,updated FROM news_reports WHERE fixture=? AND status='published'", (str(fixture),)).fetchone()
    return dict(json.loads(row[0]), published=row[1]) if row else None


# ------------------------------------------------------------------ writing (all 10 languages, from facts only)
def _date(f, language):
    d = datetime.fromisoformat(f["kickoff"].replace("Z", "+00:00"))
    return d.strftime("%d %b %Y") if language == "en" else d.strftime("%d/%m/%Y")


def _score(f):
    s = f"{f['score'][0]}–{f['score'][1]}"
    if f.get("pen") and None not in f["pen"]:
        s += f" ({f['pen'][0]}–{f['pen'][1]} pen)"
    return s


def headline(f, language):
    t = T[language]
    h, a = f["home"]["name"], f["away"]["name"]
    hg, ag = f["score"]
    if hg == ag:
        return t["draw"].format(h=h, a=a, s=_score(f))
    w, l = (h, a) if hg > ag else (a, h)
    return t["win"].format(w=w, l=l, s=f"{max(hg, ag)}–{min(hg, ag)}")


def _tip(f, language):
    t, k = T[language], f.get("tip")
    if not k:
        return None
    if k in ("H", "A"):
        return t["tip_h"].format(t=f["home" if k == "H" else "away"]["name"])
    if k == "D":
        return t["tip_d"]
    if k in ("1X", "X2"):
        return t["tip_" + k.lower()]
    n = f"{int(k[1:]) / 10:.1f}"
    return t["tip_o" if k[0] == "O" else "tip_u"].format(n=n)


def story(f, language):
    """The report's paragraphs, every sentence built from the match record."""
    return [text for _, text in story_parts(f, language)]


def story_parts(f, language):
    """(kind, sentence) pairs of the report: lead, ht, scorers, nogoal, red, stat, pred."""
    t = T[language]
    h, a = f["home"]["name"], f["away"]["name"]
    hg, ag = f["score"]
    lg, d = f["league"]["name"] or "", _date(f, language)
    out = []
    if hg == ag:
        out.append(("lead", t["lead_draw"].format(h=h, a=a, s=_score(f), lg=lg, d=d)))
    else:
        w, l = (h, a) if hg > ag else (a, h)
        out.append(("lead", t["lead_win"].format(w=w, l=l, s=f"{max(hg, ag)}–{min(hg, ag)}", lg=lg, d=d)))
    if None not in f["ht"]:
        out.append(("ht", t["ht"].format(s=f"{f['ht'][0]}–{f['ht'][1]}")))
    goals = [e for e in f["events"] if e["code"] in ("goal", "pen", "own")]
    if goals:
        out.append(("scorers", t["scorer_s"].format(list=", ".join(f'{e["player"]} {e["min"]}\'' + (" (" + t["pen"] + ")" if e["code"] == "pen" else
                                                                                       " (" + t["own"] + ")" if e["code"] == "own" else "")
                                                       for e in goals))))
    elif hg == 0 and ag == 0:
        out.append(("nogoal", t["nogoal"]))
    for e in f["events"]:
        if e["code"] == "red":
            out.append(("red", t["red_s"].format(p=e["player"], t=h if e["side"] == "home" else a, m=e["min"])))
    poss, shots, sot = f["stats"].get("poss", {}), f["stats"].get("shots", {}), f["stats"].get("sot", {})
    for s in ("home", "away"):
        if s in poss and s in shots and s in sot:
            raw = str(poss[s]).rstrip("%")
            out.append(("stat", t["stat_s"].format(t=h if s == "home" else a, p=str(poss[s]), p_raw=raw, s=shots[s], o=sot[s])))
    tip = _tip(f, language)
    if tip and "tip_hit" in f:
        out.append(("pred", t["pred_s"].format(tip=tip, res=t["res_ok"] if f["tip_hit"] else t["res_bad"])))
    return out


CSS = """
.nw-hero{position:relative;overflow:hidden;border-radius:22px;padding:22px 18px 20px;color:#eafff3;
 background:radial-gradient(120% 120% at 0% 0%,#1c6b4b 0,#0d2a20 55%,#07160f 100%);box-shadow:0 14px 40px #0b2a1f33;margin:8px 0 18px}
.nw-hero::after{content:"";position:absolute;inset:auto -40px -60px auto;width:220px;height:220px;border-radius:50%;
 background:radial-gradient(circle,#c8f04a33,transparent 70%)}
.nw-comp{display:flex;align-items:center;gap:8px;font-size:13px;font-weight:700;color:#c8f04a;letter-spacing:.02em}
.nw-board{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:10px;margin:16px 0 8px}
.nw-team{display:grid;justify-items:center;gap:8px;text-align:center;font-weight:800;font-size:15px}
.nw-crest{width:64px;height:64px;border-radius:50%;background:#fff;display:grid;place-items:center;overflow:hidden;box-shadow:0 4px 14px #0005}
.nw-crest img{width:78%;height:78%;object-fit:contain}
.nw-score{font:900 44px/1 system-ui,sans-serif;font-variant-numeric:tabular-nums;letter-spacing:.02em;text-align:center}
.nw-score small{display:block;font-size:12px;font-weight:700;color:#a9d8c0;margin-top:6px;letter-spacing:0}
.nw-meta{display:flex;flex-wrap:wrap;justify-content:center;gap:6px 14px;font-size:12.5px;color:#bfe3d0}
.nw-h1{font-size:clamp(22px,4.5vw,32px);line-height:1.2;margin:4px 0 10px;font-weight:900}
.nw-lead{font-size:17px;line-height:1.7;margin:0 0 14px}
.nw-body p{line-height:1.75;margin:0 0 10px}
.nw-grid{display:grid;grid-template-columns:minmax(0,1fr);gap:14px}
@media(min-width:900px){.nw-grid{grid-template-columns:minmax(0,1.6fr) minmax(0,1fr)}}
.nw-card{background:var(--sf);border:1px solid var(--line);border-radius:16px;padding:16px}
.nw-card h2{font-size:16px;margin:0 0 12px;display:flex;align-items:center;gap:8px}
.nw-tl{list-style:none;margin:0;padding:0;display:grid;gap:8px}
.nw-tl li{display:grid;grid-template-columns:46px 26px minmax(0,1fr);align-items:center;gap:8px;font-size:14px}
.nw-tl .m{font-weight:800;font-variant-numeric:tabular-nums;color:var(--mute)}
.nw-tl .i{font-size:16px;text-align:center}
.nw-tl .away{direction:inherit}
.nw-tl small{color:var(--mute)}
.nw-stat{display:grid;gap:5px;margin-bottom:10px}
.nw-stat .l{display:flex;justify-content:space-between;font-size:13px;font-weight:700}
.nw-stat .l span:nth-child(2){color:var(--mute);font-weight:600}
.nw-bar{display:flex;height:8px;border-radius:6px;overflow:hidden;background:var(--line)}
.nw-bar i{display:block;background:var(--acc)}.nw-bar i+i{background:#e0a72e}
.nw-facts{display:grid;grid-template-columns:auto minmax(0,1fr);gap:8px 14px;font-size:14px;margin:0}
.nw-facts dt{color:var(--mute)}.nw-facts dd{margin:0;font-weight:700}
.nw-pred{display:flex;align-items:center;gap:12px;padding:12px;border-radius:12px;background:var(--sf2,#f4f7f5)}
.nw-pred b{font-size:15px}.nw-ok{color:#1f9d63}.nw-bad{color:#d0553b}
.nw-badge{display:inline-block;padding:3px 9px;border-radius:999px;font-size:12px;font-weight:800}
.nw-badge.ok{background:#1f9d6322;color:#1f9d63}.nw-badge.bad{background:#d0553b22;color:#d0553b}
.nw-xi{display:grid;grid-template-columns:1fr 1fr;gap:10px;font-size:13px}.nw-xi ol{margin:6px 0 0;padding-inline-start:18px;line-height:1.6}
.nw-cta{display:flex;flex-wrap:wrap;gap:10px;margin:14px 0}
.nw-cta a{display:inline-flex;align-items:center;gap:6px;padding:10px 16px;border-radius:999px;font-weight:800;text-decoration:none;
 background:var(--acc);color:light-dark(#fff,#0b120c)}.nw-cta a.ghost{background:transparent;color:var(--acc);border:1px solid var(--acc)}
.nw-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px}
.nw-item{display:grid;gap:10px;padding:14px;border-radius:16px;background:var(--sf);border:1px solid var(--line);text-decoration:none;color:var(--ink);
 transition:transform .15s,box-shadow .15s}
.nw-item:hover{transform:translateY(-2px);box-shadow:0 10px 26px #0b2a1f1f}
.nw-item .c{font-size:12px;font-weight:700;color:var(--acc)}
.nw-item .r{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px;align-items:center;font-weight:800;font-size:14px}
.nw-item .r span{display:flex;align-items:center;gap:8px;min-width:0}.nw-item .r bdi{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.nw-item img{width:22px;height:22px;object-fit:contain;flex:none}
.nw-item .s{font:900 18px/1 system-ui;font-variant-numeric:tabular-nums}
.nw-item .h{font-size:13.5px;line-height:1.45;color:var(--mute)}
.nw-item.feature{grid-column:1/-1;background:radial-gradient(120% 140% at 0 0,#1c6b4b,#0b2219);color:#eafff3;border:0;padding:20px}
.nw-item.feature .c{color:#c8f04a}.nw-item.feature .h{color:#cfeadc;font-size:15px}.nw-item.feature .s{font-size:26px}
.nw-chips{display:flex;gap:8px;overflow-x:auto;padding:4px 0 12px;scrollbar-width:none}
.nw-chips a{flex:none;padding:7px 13px;border-radius:999px;border:1px solid var(--line);background:var(--sf);font-weight:700;font-size:13px;
 color:var(--ink);text-decoration:none}.nw-chips a[aria-current]{background:var(--ink);color:var(--sf);border-color:var(--ink)}
.nw-sub{color:var(--mute);margin:-4px 0 14px}
.nw-card{box-shadow:0 4px 18px #0b2a1f0d}
.nw-crest{width:76px;height:76px}
.nw-ft{display:block;width:max-content;margin:0 auto 8px;padding:3px 10px;border-radius:999px;background:#c8f04a;color:#0b2219;font-size:12px;letter-spacing:.06em}
.nw-score{font-size:50px}
.nw-tl2-h{display:flex;justify-content:space-between;gap:10px;margin:-4px 0 12px;font-size:12.5px;font-weight:800;color:var(--mute)}
.nw-tl2-h span{display:flex;align-items:center;gap:6px;min-width:0}
.nw-tl2{list-style:none;margin:0;padding:0;display:grid;gap:4px;position:relative}
.nw-tl2:before{content:"";position:absolute;top:0;bottom:0;left:50%;width:2px;margin-left:-1px;background:var(--line)}
.nw-tl2 li{display:grid;grid-template-columns:minmax(0,1fr) 46px minmax(0,1fr);align-items:center;gap:8px;position:relative}
.nw-tl2 .m{justify-self:center;min-width:40px;text-align:center;padding:4px 0;border-radius:999px;background:var(--sf2,#f3f6f4);border:1px solid var(--line);
 font-weight:800;font-size:12.5px;font-variant-numeric:tabular-nums;color:var(--mute);position:relative;z-index:1}
.nw-tl2 li.g .m{background:var(--acc);border-color:var(--acc);color:#fff}
.nw-tl2 li>.ev:first-child{text-align:end;justify-items:end}
.nw-tl2 .ev{display:grid;gap:2px;padding:6px 10px;border-radius:12px;min-width:0}
.nw-tl2 .ev.big{background:linear-gradient(135deg,var(--accbg,#e3f5ec),transparent)}
.nw-tl2 li>.ev:first-child.big{background:linear-gradient(225deg,var(--accbg,#e3f5ec),transparent)}
.nw-tl2 .ev b{font-size:14px;display:flex;align-items:center;gap:8px}.nw-tl2 li>.ev:first-child b{justify-content:flex-end}
.nw-tl2 .ev b a{display:inline-flex;align-items:center;gap:8px}.nw-tl2 .ev small{color:var(--mute);font-size:12px}
.nw-tl2 a{color:inherit;text-decoration:none}
.nw-stat .l span:first-child,.nw-stat .l span:last-child{font-weight:900;font-size:14px}
.nw-motm{display:flex;align-items:center;gap:12px;padding:12px;border-radius:14px;background:linear-gradient(135deg,var(--accbg,#e3f5ec),var(--sf2,#f4f7f5))}
.nw-motm>div{display:grid;gap:4px;flex:1;min-width:0}.nw-motm b{font-size:16px}.nw-motm small{display:flex;align-items:center;gap:6px;color:var(--mute);font-weight:700}
.nw-motm a{color:inherit;text-decoration:none}
.nw-rate{flex:none;min-width:46px;text-align:center;padding:8px 6px;border-radius:12px;background:var(--acc);color:#fff;font-weight:900;font-size:18px}
.nw-xi ol{list-style:none;padding:0;margin:8px 0 0;display:grid;gap:5px}
.nw-lead{font-size:18px;font-weight:600;padding:14px 16px;border-radius:16px;background:var(--sf);border:1px solid var(--line);border-inline-start:5px solid var(--acc,#1f7a4c)}
.nw-goals .mc-face{position:relative;display:inline-grid;place-items:center;flex:none;border-radius:50%;overflow:hidden;background:var(--sf2,#eef1f4);border:2px solid var(--acc,#1f7a4c)}
.nw-goals .mc-face:before{content:attr(data-i);font-size:12px;font-weight:800;color:var(--mute,#647)}.nw-goals .mc-face img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.nw-goals{background:var(--sf);border:1px solid var(--line);border-radius:18px;padding:14px;margin:0 0 14px;box-shadow:0 4px 18px #0b2a1f0d}
.nw-goals h2{font-size:16px;margin:0 0 10px}
.nw-gcols{display:grid;grid-template-columns:1fr 1fr;gap:10px}@media(max-width:520px){.nw-gcols{grid-template-columns:1fr}}
.nw-gcol{background:var(--sf2,#f4f7f5);border-radius:14px;padding:10px}
.nw-gh{display:flex;align-items:center;gap:8px;font-weight:800;font-size:14px;margin-bottom:8px}.nw-gh b{margin-inline-start:auto;font-size:22px;font-weight:900;font-variant-numeric:tabular-nums}
.nw-gcol ol{list-style:none;margin:0;padding:0;display:grid;gap:8px}
.nw-gcol li{display:flex;align-items:center;gap:10px;padding:8px;border-radius:12px;background:var(--sf);font-size:13px}
.nw-gcol li>span{display:grid;gap:4px;flex:1;min-width:0}.nw-gcol li b{font-size:14.5px}.nw-gcol li b a{color:inherit;text-decoration:none}
.nw-gcol .mins{display:flex;flex-wrap:wrap;gap:4px}.nw-gcol .mins i{font-style:normal;font-weight:800;font-size:12px;padding:2px 8px;border-radius:999px;background:var(--acc,#1f7a4c);color:#fff}
.nw-gcol .mins em{font-style:normal;opacity:.85}.nw-none{margin:0;color:var(--mute);text-align:center;padding:6px}
.nw-tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px;margin:0 0 14px}
.nw-tile{display:flex;gap:12px;align-items:flex-start;padding:12px 14px;border-radius:16px;background:var(--sf);border:1px solid var(--line)}
.nw-tile .ic{flex:none;width:38px;height:38px;border-radius:12px;display:grid;place-items:center;font-size:18px;background:var(--sf2,#f4f7f5)}
.nw-tile p{margin:0;line-height:1.55;font-size:14.5px}
.nw-tile.k-red{border-color:#e6a49b;background:linear-gradient(135deg,#fdecea,var(--sf))}
.nw-tile.k-pred.ok{border-color:#9fd9b9;background:linear-gradient(135deg,#e3f5ec,var(--sf))}.nw-tile.k-pred.bad{border-color:#f0c2b8}.nw-xi li a,.nw-xi li{display:flex;align-items:center;gap:8px;color:inherit;text-decoration:none;font-weight:600}
"""


def _crest(url, size=64):
    st = "" if size == 64 else f' style="width:{size}px;height:{size}px;box-shadow:none;border:1px solid var(--line)"'
    if not url:
        return f'<span class="nw-crest"{st}></span>'
    from league_seo import small
    return f'<span class="nw-crest"{st}><img src="{escape(small(url))}" alt="" width="{size}" height="{size}" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()"></span>'


def _icon(code):
    return {"goal": "⚽", "pen": "⚽", "own": "⚽", "miss": "❌", "yellow": "🟨", "red": "🟥", "sub": "🔁", "var": "📺"}[code]


def card(f, language, feature=False):
    t = T[language]
    img = lambda u: (f'<img src="{escape(__import__("league_seo").small(u))}" alt="" width="22" height="22" loading="lazy" '
                     'referrerpolicy="no-referrer" onerror="this.remove()">' if u else "")
    return (f'<a class="nw-item{" feature" if feature else ""}" href="{path(language, f)}">'
            f'<span class="c">{escape(f["league"]["name"] or "")} · {_date(f, language)}</span>'
            f'<span class="r"><span>{img(f["home"]["logo"])}<bdi>{escape(f["home"]["name"])}</bdi></span><b class="s">{f["score"][0]}</b>'
            f'<span>{img(f["away"]["logo"])}<bdi>{escape(f["away"]["name"])}</bdi></span><b class="s">{f["score"][1]}</b></span>'
            f'<span class="h">{escape(headline(f, language))}</span></a>')


def _with_ids(f):
    """Older reports were saved without player ids: take them from the stored official fixture record (read-only)."""
    if any(e.get("pid") for e in f.get("events") or []) or not f.get("fixture"):
        return f
    try:
        import match_data
        rec = (match_data.read("fixtures", {"id": str(f["fixture"])}) or [{}])[0]
    except Exception:
        return f
    ids = {}
    for e in rec.get("events") or []:
        for k in ("player", "assist"):
            x = e.get(k) or {}
            if x.get("name") and x.get("id"):
                ids[x["name"]] = x["id"]
    for l in rec.get("lineups") or []:
        for item in l.get("startXI") or []:
            x = item.get("player") or {}
            if x.get("name") and x.get("id"):
                ids[x["name"]] = x["id"]
    if not ids:
        return f
    f = json.loads(json.dumps(f))
    for e in f.get("events") or []:
        e["pid"], e["aid"] = ids.get(e.get("player")), ids.get(e.get("assist"))
    for l in f.get("lineups") or []:
        l["ids"] = [ids.get(n) for n in l.get("xi") or []]
    if f.get("best") and not f["best"].get("id"):
        f["best"]["id"] = ids.get(f["best"].get("name"))
    return f


def article(f, language, related, match_page=True):
    f = _with_ids(f)
    t = T[language]
    h, a = f["home"]["name"], f["away"]["name"]
    paragraphs = story(f, language)
    board = (f'<section class="nw-hero"><div class="nw-comp">🏆 <bdi>{escape(f["league"]["name"] or "")}</bdi>'
             + (f' · <bdi>{escape(f["league"]["round"])}</bdi>' if f["league"].get("round") else "") + '</div>'
             f'<div class="nw-board"><div class="nw-team">{_crest(f["home"]["logo"])}<a href="{_team_link(language, f["home"])}" style="color:inherit;text-decoration:none"><bdi>{escape(h)}</bdi></a></div>'
             f'<div class="nw-score"><span class="nw-ft">FT</span><bdi>{f["score"][0]} – {f["score"][1]}</bdi>'
             + (f'<small>{escape(t["ht_l"])} {f["ht"][0]}–{f["ht"][1]}</small>' if None not in f["ht"] else "") +
             f'</div><div class="nw-team">{_crest(f["away"]["logo"])}<a href="{_team_link(language, f["away"])}" style="color:inherit;text-decoration:none"><bdi>{escape(a)}</bdi></a></div></div>'
             f'<div class="nw-meta"><span>📅 {_date(f, language)}</span>'
             + (f'<span>🏟️ <bdi>{escape(f["venue"])}</bdi></span>' if f.get("venue") else "")
             + (f'<span>🧑‍⚖️ <bdi>{escape(f["referee"])}</bdi></span>' if f.get("referee") else "") + '</div></section>')
    import internal_links
    ents = internal_links.news_entities(f, language)
    st = {"used": set(), "left": internal_links.MAX_PER_ARTICLE, "self": path(language, f)}
    lk = lambda p: internal_links.linkify(p, ents, st)
    import ads
    _ad = ads.unit("news_article", language)
    import club_pages
    from match_center import face
    parts = story_parts(f, language)
    goals_html = ""
    goals = [e for e in f["events"] if e["code"] in ("goal", "pen", "own")]
    if goals:                                      # who scored, as a visual board: photo, name and every minute
        cols = []
        for side_key, team in (("home", f["home"]), ("away", f["away"])):
            scorers = {}
            for e in goals:
                if e["side"] == side_key:
                    scorers.setdefault((e["player"], e.get("pid")), []).append(e)
            rows_ = "".join(
                f'<li>{face({"id": pid, "name": name}, 40)}<span><b>{club_pages.player_link(language, pid, f"<bdi>{escape(name or chr(8212))}</bdi>")}</b>'
                f'<span class="mins">' + "".join(f'<i><span dir="ltr">{escape(e["min"])}\'</span>' + (f' <em>{escape(t["pen"])}</em>' if e["code"] == "pen" else
                                                    f' <em>{escape(t["own"])}</em>' if e["code"] == "own" else "") + '</i>' for e in evs) +
                '</span></span>' + ("⚽" * len(evs) if len(evs) <= 4 else f"⚽×{len(evs)}") + '</li>'
                for (name, pid), evs in scorers.items())
            cols.append(f'<div class="nw-gcol"><div class="nw-gh">{_crest(team["logo"], 26)}<bdi>{escape(team["name"])}</bdi>'
                        f'<b>{f["score"][0] if side_key == "home" else f["score"][1]}</b></div>'
                        + (f'<ol>{rows_}</ol>' if rows_ else '<p class="nw-none">—</p>') + '</div>')
        goals_html = f'<section class="nw-goals"><h2>⚽ {escape(t["goal"])}</h2><div class="nw-gcols">{"".join(cols)}</div></section>'
    icons = {"ht": "⏱️", "red": "🟥", "stat": "📊", "pred": "🎯", "nogoal": "🧱"}
    tiles = "".join(f'<div class="nw-tile k-{k}{" ok" if k == "pred" and f.get("tip_hit") else " bad" if k == "pred" else ""}">'
                    f'<span class="ic">{icons[k]}</span><p>{lk(txt)}</p></div>' for k, txt in parts[1:] if k in icons)
    body = (f'<h1 class="nw-h1">{escape(headline(f, language))}</h1><p class="nw-lead">{lk(parts[0][1])}</p>'
            + goals_html + _ad + (f'<div class="nw-tiles">{tiles}</div>' if tiles else "") +
            '<style>a.il{color:inherit;text-decoration:underline;text-decoration-color:color-mix(in srgb,var(--acc,#1f7a4c) 60%,transparent);'
            'text-underline-offset:3px;text-decoration-thickness:2px}a.il:hover{color:var(--acc,#1f7a4c)}</style>' + internal_links.BEACON)
    key = [e for e in f["events"] if e["code"] != "sub"]
    timeline = ""
    who = lambda name, pid, size=0: club_pages.player_link(language, pid, (face({"id": pid, "name": name}, size) if size and pid else "")
                                                         + f"<bdi>{escape(name or '')}</bdi>")
    if key:
        label = {"goal": t["goal"], "pen": t["pen"], "own": t["own"], "miss": t["miss"], "yellow": t["yellow"], "red": t["red"], "var": t["var"]}
        items = []
        for e in key:
            big = e["code"] in ("goal", "pen", "own")
            cell = (f'<div class="ev{" big" if big else ""}"><b>{who(e["player"], e.get("pid"), 30 if big else 0)}</b>'
                    f'<small>{_icon(e["code"])} {escape(label[e["code"]])}'
                    + (f' · 🅰 {who(e["assist"], e.get("aid"))}' if e["code"] == "goal" and e["assist"] else "") + '</small></div>')
            home = e["side"] == "home"
            items.append(f'<li class="{"g" if big else ""}">{cell if home else "<div></div>"}<span class="m">{escape(e["min"])}\'</span>'
                         f'{cell if not home else "<div></div>"}</li>')
        timeline = (f'<section class="nw-card"><h2>⏱️ {escape(t["key"])}</h2><div class="nw-tl2-h"><span>{_crest(f["home"]["logo"], 22)}<bdi>{escape(h)}</bdi></span>'
                    f'<span>{_crest(f["away"]["logo"], 22)}<bdi>{escape(a)}</bdi></span></div><ol class="nw-tl2">{"".join(items)}</ol></section>')
    stats = ""
    rows = []
    for _, k in STAT_KEYS:
        v = f["stats"].get(k, {})
        if "home" in v and "away" in v:
            try:
                x, y = float(str(v["home"]).rstrip("%")), float(str(v["away"]).rstrip("%"))
            except ValueError:
                continue
            total = (x + y) or 1
            rows.append(f'<div class="nw-stat"><div class="l"><span>{escape(str(v["home"]))}</span><span>{escape(t[k])}</span>'
                        f'<span>{escape(str(v["away"]))}</span></div><div class="nw-bar"><i style="width:{x * 100 / total:.1f}%"></i>'
                        f'<i style="width:{y * 100 / total:.1f}%"></i></div></div>')
    if rows:
        stats = (f'<section class="nw-card"><h2>📊 {escape(t["stats"])}</h2><div class="nw-tl2-h"><span>{_crest(f["home"]["logo"], 22)}<bdi>{escape(h)}</bdi></span>'
                 f'<span>{_crest(f["away"]["logo"], 22)}<bdi>{escape(a)}</bdi></span></div>{"".join(rows)}</section>')
    side = []
    tip = _tip(f, language)
    if tip and "tip_hit" in f:
        side.append(f'<section class="nw-card"><h2>🎯 {escape(t["pred"])}</h2><div class="nw-pred"><b>{escape(tip)}</b>'
                    f'<span class="nw-badge {"ok" if f["tip_hit"] else "bad"}">{escape(t["correct"] if f["tip_hit"] else t["wrong"])}</span></div></section>')
    if f.get("best"):
        b = f["best"]
        side.append(f'<section class="nw-card"><h2>⭐ {escape(t["motm"])}</h2><div class="nw-motm">'
                    + (face({"id": b.get("id"), "photo": b.get("photo"), "name": b["name"]}, 58) if b.get("id") else "")
                    + f'<div><b>{who(b["name"], b.get("id"))}</b><small>{_crest((f["home"] if b["side"] == "home" else f["away"])["logo"], 18)}'
                    f'<bdi>{escape(h if b["side"] == "home" else a)}</bdi></small></div><span class="nw-rate">{b["rating"]}</span></div></section>')
    facts = [(t["round"], f["league"].get("round")), (t["venue"], f.get("venue")), (t["ref"], f.get("referee"))]
    facts = [(k, v) for k, v in facts if v]
    if facts:
        side.append(f'<section class="nw-card"><h2>ℹ️ {escape(t["info"])}</h2><dl class="nw-facts">'
                    + "".join(f'<dt>{escape(k)}</dt><dd><bdi>{escape(v)}</bdi></dd>' for k, v in facts) + '</dl></section>')
    if len(f.get("lineups") or []) == 2:
        sides = sorted(f["lineups"], key=lambda l: l["side"] != "home")
        side.append(f'<section class="nw-card"><h2>👥 {escape(t["lineups"])}</h2><div class="nw-xi">' + "".join(
            f'<div><b><bdi>{escape(h if l["side"] == "home" else a)}</bdi></b> <small>{escape(l.get("formation") or "")}</small>'
            '<ol>' + "".join(f'<li>{who(p, (l.get("ids") or [None] * 11)[i] if i < len(l.get("ids") or []) else None, 26)}</li>'
                             for i, p in enumerate(l["xi"])) + '</ol></div>' for l in sides) + '</div></section>')
    cta = (f'<div class="nw-cta">' + (f'<a href="{seo.path(language, f["fixture"])}">⚽ {escape(t["full"])}</a>' if match_page else "") +
           f'<a class="ghost" href="/share/analysis/{escape(f["fixture"])}.png?lang={language}" download="yalla90-{escape(f["fixture"])}.jpg">📤 Share card</a></div>')
    more = (f'<section style="margin-top:22px"><h2 style="font-size:18px">📰 {escape(t["related"])}</h2><div class="nw-list">'
            + "".join(card(r, language) for r in related) + '</div></section>') if related else ""
    return (f'<style>{CSS}</style>{board}<div class="nw-grid"><div>{body}{cta}{timeline}{stats}</div><aside class="nw-grid" style="grid-template-columns:minmax(0,1fr);align-content:start">'
            + "".join(side) + f'</aside></div>{more}')


def hub(items, language, leagues, current=None):
    t = T[language]
    chips = (f'<nav class="nw-chips"><a href="{path(language)}"{" aria-current=page" if not current else ""}>{escape(t["all"])}</a>'
             + "".join(f'<a href="{path(language)}?league={escape(lid)}"{" aria-current=page" if lid == current else ""}>{escape(name)}</a>'
                       for lid, name in leagues) + '</nav>')
    cards = "".join(card(f, language, feature=(i == 0)) for i, f in enumerate(items))
    return (f'<style>{CSS}</style><p class="nw-sub">{escape(t["hub_sub"])}</p>{chips}<div class="nw-list">{cards}</div>')


def related(c, f, limit=6):
    out, seen = [], {f["fixture"]}
    pools = (reports(c, 12, league=f["league"]["id"], exclude=f["fixture"]), reports(c, 12, exclude=f["fixture"]))
    teams = {f["home"]["id"], f["away"]["id"]}
    candidates = sorted(pools[0] + pools[1], key=lambda r: (not ({r["home"]["id"], r["away"]["id"]} & teams),
                                                          r["league"]["id"] != f["league"]["id"]))
    for r in candidates:
        if r["fixture"] not in seen:
            seen.add(r["fixture"])
            out.append(r)
        if len(out) >= limit:
            break
    return out


def json_ld(f, language, origin):
    url = origin + path(language, f)
    return {"@context": "https://schema.org", "@type": "NewsArticle", "headline": headline(f, language)[:110],
            "description": story(f, language)[0], "inLanguage": seo.language_tag(language), "mainEntityOfPage": url,
            "datePublished": f.get("published"), "dateModified": f.get("published"),
            "image": [f'{origin}/share/analysis/{f["fixture"]}.png?lang={language}'],
            "author": {"@type": "Organization", "name": "YALLA90", "url": origin + "/"},
            "publisher": {"@type": "Organization", "name": "YALLA90", "logo": {"@type": "ImageObject", "url": origin + "/pwa/icon-512.png", "width": 512, "height": 512}},
            "about": {"@type": "SportsEvent", "name": f'{f["home"]["name"]} vs {f["away"]["name"]}', "startDate": f["kickoff"],
                      "homeTeam": {"@type": "SportsTeam", "name": f["home"]["name"]}, "awayTeam": {"@type": "SportsTeam", "name": f["away"]["name"]}}}


def sitemap_groups(c, limit=300):
    out = [[(lang, path(lang)) for lang in LANGS] + [("x-default", path("en"))]]
    for f in reports(c, limit):
        out.append([(lang, path(lang, f)) for lang in LANGS] + [("x-default", path("en", f))])
    return out
