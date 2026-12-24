"""Data-driven match analysis pages, built from the model output (no AI, no extra cost).

Pre-match:  /analysis/match/{id}   two per day are free, the rest open for Premium members.
Post-match: /analysis/review/{id}  free for everyone: our pick against the real final score.
Images are only the club crests already licensed through API-Football.
"""
from datetime import datetime, timedelta, timezone
from html import escape
import seo
import analysis_release as analysis_ex
import json
import os
import re

from fastapi import Header, HTTPException
from fastapi.responses import JSONResponse, RedirectResponse

FREE_PER_DAY = 3
LANGS = ("en", "ar", "ku", "es", "pt", "fr", "tr", "fa", "id", "hi", "de", "it", "nl", "ja", "ko", "pl", "sv", "vi", "th", "no")

# 0 pre-match 1 post-match 2 match analysis & prediction 3 post-match review 4 favourite home 5 favourite away
# 6 balanced 7 win probability 8 home win 9 draw 10 away win 11 expected goals 12 most likely score
# 13 over 2.5 goals 14 both teams score 15 form (last 5) 16 league position 17 last 10 matches 18 scored per match
# 19 conceded per match 20 clean sheets 21 head to head 22 absences 23 none reported 24 tactical read
# 25 attack edge 26 tight defence 27 open game 28 our main pick 29 free 30 premium 31 unlock 32 locked note
# 33 result 34 pick correct 35 pick missed 36 kick-off 37 free per day note 38 no analyses 39 predicted score
# 40 {h} or draw 41 {a} or draw 42 over {n} goals 43 under {n} goals 44 log in 45 read 46 cautious game
T = {
"en": ["Pre-match analysis","Post-match analysis","{h} vs {a}: analysis & prediction","{h} {s} {a}: post-match review",
 "{h} are favourites with a {p} chance of winning.","{a} are favourites with a {p} chance of winning.",
 "A balanced match: neither side passes 45%, and the draw is at {p}.","Win probability","{h} win","Draw","{a} win",
 "Expected goals","Most likely score","Over 2.5 goals","Both teams to score","Form (last 5)","League position",
 "Last 10 matches","Scored per match","Conceded per match","Clean sheets","Head to head","Absences","None reported",
 "Tactical read","{t} has the sharper attack: {gf} goals per match against a defence that concedes {ga}.",
 "{t} is solid at the back, conceding only {ga} per match.","Both teams score and concede freely, so an open game is likely.",
 "Our main pick","Free","Premium","Unlock all analyses","The full analysis of this match is for Premium members.",
 "Final score","Our main pick was correct","Our main pick missed","Kick-off",
 "Ten analyses every day on the biggest clubs and key players. Three are free; post-match reviews are always free.","No analyses for these days yet.",
 "Predicted score","{h} or draw","{a} or draw","Over {n} goals","Under {n} goals","Log in","Read",
 "Few goals are expected; expect a cautious, tactical match."],
"ar": ["تحليل ما قبل المباراة","تحليل ما بعد المباراة","{h} ضد {a}: تحليل وتوقع","{h} {s} {a}: مراجعة بعد المباراة",
 "{h} المرشح الأوفر بفرصة فوز {p}.","{a} المرشح الأوفر بفرصة فوز {p}.",
 "مباراة متوازنة: لا يتجاوز أي فريق 45٪، وفرصة التعادل {p}.","احتمالات الفوز","فوز {h}","تعادل","فوز {a}",
 "الأهداف المتوقعة","النتيجة الأرجح","أكثر من 2.5 هدف","تسجيل الفريقين","الأداء (آخر 5)","الترتيب في الدوري",
 "آخر 10 مباريات","أهداف مسجلة لكل مباراة","أهداف مستقبلة لكل مباراة","شباك نظيفة","المواجهات المباشرة","الغيابات","لا توجد غيابات مسجلة",
 "قراءة تكتيكية","هجوم {t} أكثر فاعلية: {gf} هدف لكل مباراة أمام دفاع يستقبل {ga}.",
 "دفاع {t} صلب ويستقبل {ga} هدف فقط لكل مباراة.","الفريقان يسجلان ويستقبلان كثيرًا، لذا يُتوقع لقاء مفتوح.",
 "توقعنا الرئيسي","مجاني","بريميوم","افتح كل التحليلات","التحليل الكامل لهذه المباراة لأعضاء بريميوم.",
 "النتيجة النهائية","توقعنا الرئيسي كان صحيحًا","توقعنا الرئيسي لم يصب","موعد الانطلاق",
 "عشرة تحليلات يوميًا لأكبر الأندية واللاعبين المؤثرين. ثلاثة منها مجانية، ومراجعات ما بعد المباراة مجانية دائمًا.","لا توجد تحليلات لهذه الأيام بعد.",
 "النتيجة المتوقعة","فوز {h} أو تعادل","فوز {a} أو تعادل","أكثر من {n} هدف","أقل من {n} هدف","تسجيل الدخول","اقرأ",
 "يُتوقع عدد قليل من الأهداف ومباراة تكتيكية حذرة."],
"ku": ["شیکاری پێش یاری","شیکاری دوای یاری","{h} بەرامبەر {a}: شیکاری و پێشبینی","{h} {s} {a}: پێداچوونەوەی دوای یاری",
 "{h} پاڵێوراوی سەرەکییە بە {p} ئەگەری بردنەوە.","{a} پاڵێوراوی سەرەکییە بە {p} ئەگەری بردنەوە.",
 "یارییەکی هاوسەنگە: هیچ تیپێک لە ٤٥٪ تێناپەڕێت و ئەگەری یەکسانبوون {p}ـە.","ئەگەری بردنەوە","بردنەوەی {h}","یەکسان","بردنەوەی {a}",
 "گۆڵی چاوەڕوانکراو","ئەگەرترین ئەنجام","زیاتر لە ٢.٥ گۆڵ","هەردوو تیپ گۆڵ دەکەن","فۆڕم (دوایین ٥)","پلە لە خولدا",
 "دوایین ١٠ یاری","گۆڵی تۆمارکراو بۆ هەر یارییەک","گۆڵی وەرگیراو بۆ هەر یارییەک","یاری بێ گۆڵ وەرگرتن","ڕووبەڕووبوونەوەکان","غیابەکان","هیچ غیابێک تۆمار نەکراوە",
 "خوێندنەوەی تاکتیکی","هێرشی {t} بەهێزترە: {gf} گۆڵ لە هەر یارییەکدا بەرامبەر بەرگرییەک کە {ga} گۆڵ وەردەگرێت.",
 "بەرگریی {t} بەهێزە و تەنها {ga} گۆڵ لە هەر یارییەکدا وەردەگرێت.","هەردوو تیپ زۆر گۆڵ دەکەن و وەردەگرن، بۆیە یارییەکی کراوە چاوەڕوان دەکرێت.",
 "پێشبینیی سەرەکیمان","بەخۆڕایی","پریمیەم","کردنەوەی هەموو شیکارییەکان","شیکاریی تەواوی ئەم یارییە بۆ ئەندامانی پریمیەمە.",
 "ئەنجامی کۆتایی","پێشبینیی سەرەکیمان ڕاست بوو","پێشبینیی سەرەکیمان هەڵە بوو","کاتی دەستپێکردن",
 "ڕۆژانە دە شیکاری لەسەر یانە گەورەکان و یاریزانە کاریگەرەکان. سیانیان بەخۆڕایین، و پێداچوونەوەی دوای یاری هەمیشە بەخۆڕاییە.","هێشتا هیچ شیکارییەک بۆ ئەم ڕۆژانە نییە.",
 "ئەنجامی پێشبینیکراو","بردنەوەی {h} یان یەکسان","بردنەوەی {a} یان یەکسان","زیاتر لە {n} گۆڵ","کەمتر لە {n} گۆڵ","چوونەژوورەوە","خوێندنەوە",
 "گۆڵی کەم چاوەڕوان دەکرێت؛ یارییەکی وریا و تاکتیکی دەبێت."],
"es": ["Análisis previo","Análisis posterior","{h} vs {a}: análisis y pronóstico","{h} {s} {a}: análisis del partido",
 "{h} es favorito con un {p} de probabilidad de ganar.","{a} es favorito con un {p} de probabilidad de ganar.",
 "Partido equilibrado: nadie supera el 45% y el empate está en {p}.","Probabilidad de victoria","Gana {h}","Empate","Gana {a}",
 "Goles esperados","Resultado más probable","Más de 2,5 goles","Ambos marcan","Forma (últimos 5)","Posición en liga",
 "Últimos 10 partidos","Goles a favor por partido","Goles en contra por partido","Porterías a cero","Cara a cara","Bajas","Sin bajas",
 "Lectura táctica","{t} tiene el ataque más afilado: {gf} goles por partido ante una defensa que recibe {ga}.",
 "{t} es sólido atrás y solo recibe {ga} por partido.","Ambos marcan y reciben mucho: se espera un partido abierto.",
 "Nuestro pronóstico","Gratis","Premium","Desbloquear todos los análisis","El análisis completo es para miembros Premium.",
 "Resultado final","Nuestro pronóstico acertó","Nuestro pronóstico falló","Inicio",
 "Diez análisis cada día sobre los grandes clubes y jugadores clave. Tres son gratis; las crónicas post-partido siempre son gratis.","Aún no hay análisis para estos días.",
 "Marcador previsto","{h} o empate","{a} o empate","Más de {n} goles","Menos de {n} goles","Iniciar sesión","Leer",
 "Se esperan pocos goles: partido táctico y prudente."],
"pt": ["Análise pré-jogo","Análise pós-jogo","{h} x {a}: análise e palpite","{h} {s} {a}: análise pós-jogo",
 "{h} é favorito com {p} de chance de vencer.","{a} é favorito com {p} de chance de vencer.",
 "Jogo equilibrado: ninguém passa de 45% e o empate está em {p}.","Probabilidade de vitória","Vitória do {h}","Empate","Vitória do {a}",
 "Gols esperados","Placar mais provável","Mais de 2,5 gols","Ambas marcam","Forma (últimos 5)","Posição na liga",
 "Últimos 10 jogos","Gols marcados por jogo","Gols sofridos por jogo","Jogos sem sofrer gols","Confronto direto","Desfalques","Nenhum desfalque",
 "Leitura tática","{t} tem o ataque mais forte: {gf} gols por jogo contra uma defesa que sofre {ga}.",
 "{t} é sólido atrás e sofre só {ga} por jogo.","Os dois marcam e sofrem muito: jogo aberto à vista.",
 "Nosso palpite","Grátis","Premium","Desbloquear todas as análises","A análise completa é para membros Premium.",
 "Placar final","Nosso palpite acertou","Nosso palpite errou","Início",
 "Dez análises por dia sobre os maiores clubes e jogadores-chave. Três são grátis; as análises pós-jogo são sempre grátis.","Ainda não há análises para estes dias.",
 "Placar previsto","{h} ou empate","{a} ou empate","Mais de {n} gols","Menos de {n} gols","Entrar","Ler",
 "Poucos gols esperados: jogo tático e cauteloso."],
"fr": ["Analyse d’avant-match","Analyse d’après-match","{h} – {a} : analyse et pronostic","{h} {s} {a} : bilan du match",
 "{h} est favori avec {p} de chances de gagner.","{a} est favori avec {p} de chances de gagner.",
 "Match équilibré : aucune équipe ne dépasse 45 % et le nul est à {p}.","Probabilité de victoire","Victoire de {h}","Match nul","Victoire de {a}",
 "Buts attendus","Score le plus probable","Plus de 2,5 buts","Les deux équipes marquent","Forme (5 derniers)","Classement",
 "10 derniers matchs","Buts marqués par match","Buts encaissés par match","Clean sheets","Confrontations","Absents","Aucun absent signalé",
 "Lecture tactique","{t} a l’attaque la plus tranchante : {gf} buts par match face à une défense qui en encaisse {ga}.",
 "{t} est solide derrière et n’encaisse que {ga} par match.","Les deux équipes marquent et encaissent beaucoup : match ouvert attendu.",
 "Notre pronostic","Gratuit","Premium","Débloquer toutes les analyses","L’analyse complète est réservée aux membres Premium.",
 "Score final","Notre pronostic était juste","Notre pronostic a échoué","Coup d’envoi",
 "Dix analyses par jour sur les plus grands clubs et les joueurs clés. Trois sont gratuites ; les bilans d'après-match le sont toujours.","Pas encore d’analyses pour ces jours.",
 "Score prévu","{h} ou nul","{a} ou nul","Plus de {n} buts","Moins de {n} buts","Connexion","Lire",
 "Peu de buts attendus : match tactique et prudent."],
"tr": ["Maç öncesi analiz","Maç sonrası analiz","{h} - {a}: analiz ve tahmin","{h} {s} {a}: maç sonrası değerlendirme",
 "{h} %{p} kazanma şansıyla favori.","{a} %{p} kazanma şansıyla favori.",
 "Dengeli maç: kimse %45'i geçmiyor, beraberlik %{p}.","Kazanma olasılığı","{h} kazanır","Beraberlik","{a} kazanır",
 "Beklenen goller","En olası skor","2,5 üst","Karşılıklı gol","Form (son 5)","Lig sırası",
 "Son 10 maç","Maç başı atılan gol","Maç başı yenilen gol","Gol yememe","Aralarındaki maçlar","Eksikler","Eksik bildirilmedi",
 "Taktik değerlendirme","{t} daha etkili hücum ediyor: maç başı {gf} gol, rakip savunma ise {ga} gol yiyor.",
 "{t} savunmada sağlam, maç başı yalnızca {ga} gol yiyor.","İki takım da çok gol atıp yiyor: açık bir maç bekleniyor.",
 "Ana tahminimiz","Ücretsiz","Premium","Tüm analizleri aç","Bu maçın tam analizi Premium üyeler içindir.",
 "Maç sonucu","Ana tahminimiz tuttu","Ana tahminimiz tutmadı","Başlama",
 "Her gün en büyük kulüpler ve kilit oyuncular üzerine on analiz. Üçü ücretsiz; maç sonu değerlendirmeleri her zaman ücretsiz.","Bu günler için henüz analiz yok.",
 "Tahmini skor","{h} veya beraberlik","{a} veya beraberlik","{n} üst","{n} alt","Giriş","Oku",
 "Az gol bekleniyor: temkinli, taktik bir maç."],
"fa": ["تحلیل پیش از بازی","تحلیل پس از بازی","{h} - {a}: تحلیل و پیش‌بینی","{h} {s} {a}: مرور پس از بازی",
 "{h} با {p} شانس برد، مدعی اصلی است.","{a} با {p} شانس برد، مدعی اصلی است.",
 "بازی متعادل: هیچ تیمی از ۴۵٪ بالاتر نیست و شانس تساوی {p} است.","احتمال برد","برد {h}","تساوی","برد {a}",
 "گل‌های مورد انتظار","محتمل‌ترین نتیجه","بیش از ۲.۵ گل","گلزنی هر دو تیم","فرم (۵ بازی آخر)","رتبه در لیگ",
 "۱۰ بازی اخیر","گل زده در هر بازی","گل خورده در هر بازی","کلین‌شیت","رودررو","غایبان","غایبی گزارش نشده",
 "خوانش تاکتیکی","حمله {t} برنده‌تر است: {gf} گل در هر بازی در برابر دفاعی که {ga} گل می‌خورد.",
 "دفاع {t} محکم است و فقط {ga} گل در هر بازی می‌خورد.","هر دو تیم زیاد گل می‌زنند و می‌خورند؛ بازی باز است.",
 "پیش‌بینی اصلی ما","رایگان","پریمیوم","باز کردن همه تحلیل‌ها","تحلیل کامل این بازی برای اعضای پریمیوم است.",
 "نتیجه نهایی","پیش‌بینی اصلی ما درست بود","پیش‌بینی اصلی ما اشتباه بود","زمان شروع",
 "هر روز ده تحلیل درباره بزرگ‌ترین باشگاه‌ها و بازیکنان کلیدی. سه تحلیل رایگان است و مرور پس از بازی همیشه رایگان است.","هنوز تحلیلی برای این روزها نیست.",
 "نتیجه پیش‌بینی‌شده","برد {h} یا تساوی","برد {a} یا تساوی","بیش از {n} گل","کمتر از {n} گل","ورود","خواندن",
 "گل کمی انتظار می‌رود؛ بازی محتاط و تاکتیکی."],
"id": ["Analisis pra-laga","Analisis pasca-laga","{h} vs {a}: analisis & prediksi","{h} {s} {a}: ulasan pasca-laga",
 "{h} unggulan dengan peluang menang {p}.","{a} unggulan dengan peluang menang {p}.",
 "Laga seimbang: tak ada tim di atas 45% dan peluang seri {p}.","Peluang menang","{h} menang","Seri","{a} menang",
 "Gol harapan","Skor paling mungkin","Lebih dari 2,5 gol","Kedua tim mencetak gol","Performa (5 terakhir)","Posisi klasemen",
 "10 laga terakhir","Gol dicetak per laga","Gol kebobolan per laga","Clean sheet","Head to head","Absen","Tidak ada yang absen",
 "Bacaan taktik","{t} punya serangan lebih tajam: {gf} gol per laga melawan pertahanan yang kebobolan {ga}.",
 "{t} solid di belakang, hanya kebobolan {ga} per laga.","Kedua tim sering mencetak dan kebobolan: laga terbuka.",
 "Pilihan utama kami","Gratis","Premium","Buka semua analisis","Analisis lengkap laga ini untuk anggota Premium.",
 "Skor akhir","Pilihan utama kami tepat","Pilihan utama kami meleset","Kick-off",
 "Sepuluh analisis setiap hari tentang klub terbesar dan pemain kunci. Tiga gratis; ulasan pascalaga selalu gratis.","Belum ada analisis untuk hari-hari ini.",
 "Skor prediksi","{h} atau seri","{a} atau seri","Lebih dari {n} gol","Kurang dari {n} gol","Masuk","Baca",
 "Diprediksi sedikit gol: laga taktis dan hati-hati."],
"hi": ["मैच से पहले विश्लेषण","मैच के बाद विश्लेषण","{h} बनाम {a}: विश्लेषण और पूर्वानुमान","{h} {s} {a}: मैच के बाद समीक्षा",
 "{h} {p} जीत की संभावना के साथ पसंदीदा है।","{a} {p} जीत की संभावना के साथ पसंदीदा है।",
 "संतुलित मुकाबला: कोई टीम 45% से ऊपर नहीं, ड्रॉ की संभावना {p}।","जीत की संभावना","{h} जीत","ड्रॉ","{a} जीत",
 "अपेक्षित गोल","सबसे संभावित स्कोर","2.5 से अधिक गोल","दोनों टीमें गोल करेंगी","फ़ॉर्म (पिछले 5)","लीग स्थिति",
 "पिछले 10 मैच","प्रति मैच गोल किए","प्रति मैच गोल खाए","क्लीन शीट","आमने-सामने","अनुपस्थित","कोई अनुपस्थिति नहीं",
 "रणनीतिक विश्लेषण","{t} का आक्रमण ज़्यादा धारदार है: {gf} गोल प्रति मैच, सामने की रक्षा {ga} गोल खाती है।",
 "{t} की रक्षा मज़बूत है, प्रति मैच सिर्फ़ {ga} गोल खाती है।","दोनों टीमें खूब गोल करती और खाती हैं: खुला मैच संभव।",
 "हमारा मुख्य पूर्वानुमान","मुफ़्त","प्रीमियम","सभी विश्लेषण खोलें","इस मैच का पूरा विश्लेषण प्रीमियम सदस्यों के लिए है।",
 "अंतिम स्कोर","हमारा मुख्य पूर्वानुमान सही रहा","हमारा मुख्य पूर्वानुमान चूक गया","किक-ऑफ़",
 "हर दिन सबसे बड़े क्लबों और अहम खिलाड़ियों पर दस विश्लेषण। तीन मुफ़्त हैं; मैच के बाद की समीक्षा हमेशा मुफ़्त है।","इन दिनों के लिए अभी कोई विश्लेषण नहीं।",
 "पूर्वानुमानित स्कोर","{h} या ड्रॉ","{a} या ड्रॉ","{n} से अधिक गोल","{n} से कम गोल","लॉग इन","पढ़ें",
 "कम गोल की उम्मीद: सतर्क, रणनीतिक मैच।"],
}

CSS = """
.aa-hero{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:10px;padding:18px;border-radius:18px;
 background:var(--sf);border:1px solid var(--line);margin-bottom:14px}
.aa-team{display:flex;flex-direction:column;align-items:center;gap:6px;font-weight:800;text-align:center;min-width:0}
.aa-crest{width:56px;height:56px;border-radius:14px;background:var(--sf2);display:grid;place-items:center;font-weight:800}
.aa-crest img{width:42px;height:42px;object-fit:contain}
.aa-mid{text-align:center;font-weight:900;font-size:26px;display:flex;flex-direction:column;gap:4px}
.aa-mid small{font-size:12px;color:var(--mute);font-weight:600}
.aa-card{background:var(--sf);border:1px solid var(--line);border-radius:16px;padding:16px;margin-bottom:12px}
.aa-card h2{font-size:17px;margin:0 0 10px}
.aa-lead{font-size:16px;line-height:1.6;margin:0}
.aa-bar{display:flex;height:12px;border-radius:999px;overflow:hidden;background:var(--sf2);margin:8px 0}
.aa-bar i{display:block}
.aa-legend{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;font-size:13px}
.aa-legend b{display:block;font-size:18px}
.aa-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.aa-kv{background:var(--sf2);border-radius:12px;padding:10px}
.aa-kv span{display:block;font-size:12px;color:var(--mute);font-weight:700}.aa-kv b{font-size:18px}
.aa-form{display:flex;gap:4px}.aa-form i{width:24px;height:24px;border-radius:6px;display:grid;place-items:center;
 font-style:normal;font-size:12px;font-weight:800;color:#fff}
.aa-form .W{background:#1f9d55}.aa-form .D{background:#8a94a0}.aa-form .L{background:#e5484d}
.aa-table{width:100%;border-collapse:collapse;font-size:14px}.aa-table td{padding:8px 4px;border-bottom:1px solid var(--line)}
.aa-table td:last-child{text-align:end;font-weight:800}
.aa-pick{display:flex;align-items:center;justify-content:space-between;gap:10px;background:var(--accbg,var(--sf2));
 border:1px solid var(--acc);border-radius:14px;padding:14px;font-weight:800}
.aa-ok{color:#1f9d55}.aa-bad{color:#e5484d}
.aa-lock{text-align:center;padding:22px 16px}.aa-lock button,.aa-lock a.btn{margin-top:10px;min-height:44px;padding:0 20px;border-radius:999px;
 border:0;background:var(--gold,#c99a1e);color:#fff;font-weight:800;font-size:15px;cursor:pointer;text-decoration:none;display:inline-flex;align-items:center}
.aa-list{list-style:none;margin:0 0 16px;padding:0;display:grid;gap:8px}
.aa-list a{display:grid;grid-template-columns:auto 1fr auto;gap:10px;align-items:center;padding:12px 14px;background:var(--sf);
 border:1px solid var(--line);border-radius:14px;text-decoration:none;color:var(--ink)}
.aa-list .crests{display:flex}.aa-list .crests span{width:28px;height:28px;border-radius:8px;background:var(--sf2);display:grid;place-items:center;font-size:9px;font-weight:800}
.aa-list .crests span+span{margin-inline-start:-6px}.aa-list img{width:22px;height:22px;object-fit:contain}
.aa-list b{display:block;font-size:14px}.aa-list small{color:var(--mute);font-size:12px}
.aa-tag{font-size:11px;font-weight:800;padding:3px 8px;border-radius:999px;background:var(--sf2)}
.aa-tag.free{background:#1f9d551a;color:#1f9d55}.aa-tag.prem{background:#c99a1e1f;color:#a8801a}
.aa-note{color:var(--mute);font-size:13px;margin:0 0 14px}
"""


def t(lang, i, **kw):
    text = T.get(lang, T["en"])[i]
    for k, v in kw.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def pct(x):
    return f"{round((x or 0) * 100)}%"


def team(data, k):
    row = (data.get("teams") or {}).get(str(k)) or (data.get("teams") or {}).get(k) or [str(k), str(k)[:3].upper(), "#888", "#fff", None]
    return row[0], row[1], row[4] if len(row) > 4 else None


def crest(data, k, cls="aa-crest"):
    _, code, logo = team(data, k)
    img = f'<img src="{escape(logo, quote=True)}" alt="" loading="lazy" referrerpolicy="no-referrer">' if logo and str(logo).startswith("https://") else escape(code)
    return f'<span class="{cls}">{img}</span>'


def tip_label(lang, k, h, a):
    if k in ("H", "D", "A"):
        return t(lang, {"H": 8, "D": 9, "A": 10}[k], h=h, a=a)
    if k in ("1X", "X2"):
        return t(lang, 40 if k == "1X" else 41, h=h, a=a)
    if k and k[0] in "OU":
        return t(lang, 42 if k[0] == "O" else 43, n=f"{k[1]}.{k[2]}")
    if k == "BTTS":
        return t(lang, 14)
    return k or "—"


def kickoff_text(iso):
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return d.strftime("%Y-%m-%d · %H:%M UTC")
    except Exception:
        return iso or ""


MEDIA = None   # fixture -> Instagram post URL (official embed), set by the server


def instagram(ident):
    url = MEDIA(ident) if MEDIA else None
    if not url:
        return ""
    return (f'<div class="aa-card" style="display:flex;justify-content:center"><blockquote class="instagram-media" '
            f'data-instgrm-permalink="{escape(url, quote=True)}" data-instgrm-version="14" style="width:100%;max-width:540px;margin:0">'
            f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener">Instagram</a></blockquote></div>'
            '<script async src="https://www.instagram.com/embed.js"></script>')


DAILY = 10   # analyses per day, strongest clubs first (cost control)


PLANNER = None   # (data) -> {day: [ids]} from the Smart Analysis Engine, set by the server


def daily_picks(data):
    """{day: [match ids]}: the Smart Analysis Engine's picks; days it cannot plan keep the classic tier ranking."""
    legacy = _legacy_picks(data)
    if PLANNER:
        try:
            smart = PLANNER(data) or {}
            return {day: (smart.get(day) or ids) for day, ids in legacy.items()}
        except Exception:
            pass
    return legacy


def _legacy_picks(data):
    """{day: [match ids]} — the strongest fixtures of each day (DAILY) by club tier, elite clubs and table rank."""
    import tiers
    teams = data.get("teams") or {}
    name = lambda k: ((teams.get(str(k)) or [""])[0])
    def score(m):
        pos = ((m.get("det") or {}).get("pos")) or [None, None]
        rank = lambda i: ((pos[i] or {}).get("rank")) or 99
        club = [tiers.club(name(m["hk"]), m["league"], rank(0)), tiers.club(name(m["ak"]), m["league"], rank(1))]
        return (min(club), -sum(c == 1 for c in club), rank(0) + rank(1), m["kickoff"])
    by_day = {}
    for m in data.get("matches", []):
        by_day.setdefault(m["kickoff"][:10], []).append(m)
    return {day: [str(m["id"]) for m in sorted(ms, key=score)[:DAILY]] for day, ms in by_day.items()}


def picked_ids(data):
    return {i for ids in daily_picks(data).values() for i in ids}


def free_ids(data):
    """FREE_PER_DAY of each day's analyses are free: public free picks first, then the strongest fixtures."""
    rows = {str(m["id"]): m for m in data.get("matches", [])}
    out = set()
    for ids in daily_picks(data).values():
        ranked = sorted(ids, key=lambda i: (not rows[i].get("free"), ids.index(i)))
        out |= set(ranked[:FREE_PER_DAY])
    return out


def hero(data, m, lang, middle):
    h, _, _ = team(data, m["hk"])
    a, _, _ = team(data, m["ak"])
    import club_pages
    link = lambda k, n: club_pages.team_link(lang, k, n, escape(n))   # plain name when the team has no numeric id
    return (f'<div class="aa-hero"><div class="aa-team">{crest(data, m["hk"])}<span>{link(m["hk"], h)}</span></div>'
            f'<div class="aa-mid">{middle}</div>'
            f'<div class="aa-team">{crest(data, m["ak"])}<span>{link(m["ak"], a)}</span></div></div>')


def form_html(s):
    return '<span class="aa-form">' + "".join(f'<i class="{c}">{c}</i>' for c in (s or "")) + "</span>" if s else "—"


def pre_body(data, m, p, lang):
    """Full pre-match analysis from the model output p (with det when available)."""
    h, _, _ = team(data, m["hk"])
    a, _, _ = team(data, m["ak"])
    pH, pD, pA = p.get("pH", 0), p.get("pD", 0), p.get("pA", 0)
    if pH >= 0.45 and pH > pA:
        lead = t(lang, 4, h=h, p=pct(pH))
    elif pA >= 0.45 and pA > pH:
        lead = t(lang, 5, a=a, p=pct(pA))
    else:
        lead = t(lang, 6, p=pct(pD))
    tip = p.get("tip") or {}
    out = [f'<div class="aa-card"><h2>{escape(t(lang, 0))}</h2><p class="aa-lead">{escape(lead)}</p></div>']
    out.append(f'<div class="aa-pick"><span>{escape(t(lang, 28))}: {escape(tip_label(lang, tip.get("k"), h, a))}</span>'
               f'<span>{pct(tip.get("p"))}</span></div><div style="height:12px"></div>')
    out.append(f'<div class="aa-card"><h2>{escape(t(lang, 7))}</h2><div class="aa-bar">'
               f'<i style="width:{pH*100:.1f}%;background:var(--acc)"></i><i style="width:{pD*100:.1f}%;background:#8a94a0"></i>'
               f'<i style="width:{pA*100:.1f}%;background:#317ee7"></i></div><div class="aa-legend">'
               f'<span>{escape(t(lang, 8, h=h))}<b>{pct(pH)}</b></span><span>{escape(t(lang, 9))}<b>{pct(pD)}</b></span>'
               f'<span>{escape(t(lang, 10, a=a))}<b>{pct(pA)}</b></span></div></div>')
    xh, xa = p.get("xh"), p.get("xa")
    out.append('<div class="aa-card"><div class="aa-grid">'
               f'<div class="aa-kv"><span>{escape(t(lang, 11))}</span><b>{xh if xh is not None else "—"} – {xa if xa is not None else "—"}</b></div>'
               f'<div class="aa-kv"><span>{escape(t(lang, 12))}</span><b dir="ltr">{escape(str(p.get("score") or "—"))}</b></div>'
               f'<div class="aa-kv"><span>{escape(t(lang, 13))}</span><b>{pct(p.get("o25"))}</b></div>'
               f'<div class="aa-kv"><span>{escape(t(lang, 14))}</span><b>{pct(p.get("btts"))}</b></div></div></div>')
    det = p.get("det") or {}
    form = det.get("form") or [None, None]
    pos = det.get("pos") or [None, None]
    avg = det.get("avg") or [None, None]
    rows = [(t(lang, 15), form_html(form[0]), form_html(form[1]))]
    if pos[0] or pos[1]:
        rk = lambda x: f'{x["rank"]} / {x["of"]} · {x["pts"]}' if x else "—"
        rows.append((t(lang, 16), rk(pos[0]), rk(pos[1])))
    if avg[0] or avg[1]:
        g = lambda x, k: (str(x.get(k)) if x and x.get(k) is not None else "—")
        rows += [(t(lang, 18), g(avg[0], "gf"), g(avg[1], "gf")), (t(lang, 19), g(avg[0], "ga"), g(avg[1], "ga")),
                 (t(lang, 20), pct(avg[0]["cs"]) if avg[0] else "—", pct(avg[1]["cs"]) if avg[1] else "—")]
        if avg[0] and avg[0].get("xgf") is not None and avg[1] and avg[1].get("xgf") is not None:
            rows.append((t(lang, 11), f'{avg[0]["xgf"]} / {avg[0]["xga"]}', f'{avg[1]["xgf"]} / {avg[1]["xga"]}'))
    trs = "".join(f'<tr><td>{v1}</td><td style="text-align:center;color:var(--mute)">{escape(k)}</td><td style="text-align:end">{v2}</td></tr>'
                  for k, v1, v2 in rows)
    out.append(f'<div class="aa-card"><h2>{escape(t(lang, 17))}</h2><table class="aa-table">'
               f'<tr><td><b>{escape(h)}</b></td><td></td><td style="text-align:end"><b>{escape(a)}</b></td></tr>{trs}</table></div>')
    # tactical read from the numbers
    notes = []
    if avg[0] and avg[1]:
        if avg[0]["gf"] - avg[1]["ga"] >= 0.3 and avg[0]["gf"] >= avg[1]["gf"]:
            notes.append(t(lang, 25, t=h, gf=avg[0]["gf"], ga=avg[1]["ga"]))
        elif avg[1]["gf"] - avg[0]["ga"] >= 0.3:
            notes.append(t(lang, 25, t=a, gf=avg[1]["gf"], ga=avg[0]["ga"]))
        for name, s in ((h, avg[0]), (a, avg[1])):
            if s["ga"] <= 0.9:
                notes.append(t(lang, 26, t=name, ga=s["ga"]))
    if (xh or 0) + (xa or 0) >= 3.0 or (p.get("btts") or 0) >= 0.6:
        notes.append(t(lang, 27))
    elif (xh or 0) + (xa or 0) <= 2.1:
        notes.append(t(lang, 46))
    if notes:
        out.append(f'<div class="aa-card"><h2>{escape(t(lang, 24))}</h2>' + "".join(f'<p class="aa-lead">{escape(n)}</p>' for n in notes) + "</div>")
    h2h = det.get("h2h") or []
    if h2h:
        trs = "".join(f'<tr><td>{escape(x["d"])}</td><td>{escape(x["h"])} – {escape(x["a"])}</td><td dir="ltr">{x["hg"]}-{x["ag"]}</td></tr>' for x in h2h)
        out.append(f'<div class="aa-card"><h2>{escape(t(lang, 21))}</h2><table class="aa-table">{trs}</table></div>')
    inj = det.get("inj") or [[], []]
    if det:
        lst = lambda xs: "<br>".join(escape(i["n"]) + (f' <small style="color:var(--mute)">· {escape(i["r"])}</small>' if i.get("r") else "") for i in xs) or escape(t(lang, 23))
        out.append(f'<div class="aa-card"><h2>{escape(t(lang, 22))}</h2><div class="aa-grid">'
                   f'<div class="aa-kv"><span>{escape(h)}</span>{lst(inj[0])}</div><div class="aa-kv"><span>{escape(a)}</span>{lst(inj[1])}</div></div></div>')
    try:
        import analysis_v2
        out.append(analysis_v2.section(lang, m, (h, a)))
    except Exception:
        pass
    try:
        import analysis_players
        out.append(analysis_players.pre_section(lang, m["id"], (m["hk"], h), (m["ak"], a)))
    except Exception:
        pass
    return "".join(out)


def post_body(data, m, lang):
    from model import hit
    h, _, _ = team(data, m["hk"])
    a, _, _ = team(data, m["ak"])
    tip = m.get("tip") or {}
    ok = None
    try:
        ok = hit(tip["k"], m["hg"], m["ag"]) if tip.get("k") else None
    except Exception:
        ok = None
    verdict = "" if ok is None else (f'<span class="aa-ok">✓ {escape(t(lang, 34))}</span>' if ok else f'<span class="aa-bad">✕ {escape(t(lang, 35))}</span>')
    out = [f'<div class="aa-card"><h2>{escape(t(lang, 1))}</h2><p class="aa-lead">{verdict}</p></div>',
           f'<div class="aa-pick"><span>{escape(t(lang, 28))}: {escape(tip_label(lang, tip.get("k"), h, a))}</span><span>{pct(tip.get("p"))}</span></div><div style="height:12px"></div>',
           '<div class="aa-card"><div class="aa-grid">'
           f'<div class="aa-kv"><span>{escape(t(lang, 33))}</span><b dir="ltr">{m["hg"]}-{m["ag"]}</b></div>'
           f'<div class="aa-kv"><span>{escape(t(lang, 39))}</span><b dir="ltr">{escape(str(m.get("score") or "—"))}</b></div>'
           f'<div class="aa-kv"><span>{escape(t(lang, 11))}</span><b>{m.get("xh", "—")} – {m.get("xa", "—")}</b></div>'
           f'<div class="aa-kv"><span>{escape(t(lang, 13))}</span><b>{pct(m.get("o25"))}</b></div></div></div>',
           f'<div class="aa-card"><h2>{escape(t(lang, 7))}</h2><div class="aa-legend">'
           f'<span>{escape(t(lang, 8, h=h))}<b>{pct(m.get("pH"))}</b></span><span>{escape(t(lang, 9))}<b>{pct(m.get("pD"))}</b></span>'
           f'<span>{escape(t(lang, 10, a=a))}<b>{pct(m.get("pA"))}</b></span></div></div>']
    try:
        import analysis_players
        out.insert(3, analysis_players.post_section(lang, str(m["id"]).lstrip("p"), (m["hk"], h), (m["ak"], a)))
    except Exception:
        pass
    return "".join(out)


LINK = {"en": "Match page: predictions, line-ups and stats", "ku": "پەڕەی یاری: پێشبینی، لاین‌ئەپ و ئامار",
        "ar": "صفحة المباراة: التوقعات والتشكيلات والإحصاءات", "es": "Página del partido: pronósticos, alineaciones y estadísticas",
        "pt": "Página da partida: palpites, escalações e estatísticas", "fr": "Page du match : pronostics, compositions et stats",
        "tr": "Maç sayfası: tahminler, kadrolar ve istatistikler", "fa": "صفحه بازی: پیش‌بینی، ترکیب و آمار",
        "id": "Halaman laga: prediksi, susunan pemain dan statistik", "hi": "मैच पेज: भविष्यवाणी, लाइन-अप और आँकड़े"}


LINK_BACK = {"en": "Read the full match analysis", "ku": "شیکاری تەواوی یارییەکە بخوێنەوە", "ar": "اقرأ التحليل الكامل للمباراة",
             "es": "Lee el análisis completo del partido", "pt": "Leia a análise completa da partida", "fr": "Lire l'analyse complète du match",
             "tr": "Maçın tam analizini oku", "fa": "تحلیل کامل بازی را بخوانید", "id": "Baca analisis lengkap laga", "hi": "मैच का पूरा विश्लेषण पढ़ें"}


def _post_intel(data, m, lang):
    try:
        import intel
        return intel.post_page(lang, data, m)
    except Exception:
        return ""


FEATURE_BG = None    # () -> URL of the chosen AI analysis background, set by the server
TRANSFERS = None     # (lang) -> [{title, sub, href, crests}] latest transfer stories, set by the server


def install(app, page, prefix, snapshot, premium_matches, is_premium, origin, enabled, clock):
    """page(language,title,canonical,content) renders the site shell."""

    def base(lang):
        return prefix(lang) + "/analysis"

    def list_item(data, m, href, tag, sub):
        h, _, _ = team(data, m["hk"])
        a, _, _ = team(data, m["ak"])
        crests = crest(data, m["hk"], "") + crest(data, m["ak"], "")
        return (f'<li><a href="{href}"><span class="crests">{crests}</span>'
                f'<span><b>{escape(h)} – {escape(a)}</b><small>{escape(sub)}</small></span>{tag}</a></li>')

    def index_html(lang):
        data = snapshot()[0] or {}
        now = clock()
        horizon = (now + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        now_s = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        free = free_ids(data)
        import tiers
        chosen = picked_ids(data)
        upcoming = sorted((m for m in data.get("matches", []) if now_s <= m["kickoff"] <= horizon and str(m["id"]) in chosen),
                          key=lambda m: (m["kickoff"][:10], tiers.match(data, m), m["kickoff"]))
        tier_name = lambda k: __import__("analysis_players").p(lang, 13 + k)
        items = "".join(list_item(data, m, f'{base(lang)}/match/{m["id"]}',
                                  f'<span class="aa-tag free">{escape(t(lang, 29))}</span>' if str(m["id"]) in free
                                  else f'<span class="aa-tag prem">★ {escape(t(lang, 30))}</span>',
                                  ("🔥 " if tiers.match(data, m) == 1 else "") + tier_name(tiers.match(data, m)) + " · " + kickoff_text(m["kickoff"]))
                        for m in upcoming[:60])
        past = sorted((m for m in data.get("past", []) if m.get("hg") is not None and m.get("tip")),
                      key=lambda m: m["kickoff"], reverse=True)[:40]
        from model import hit
        def tag(m):
            try:
                good = hit(m["tip"]["k"], m["hg"], m["ag"])
            except Exception:
                return ""
            return f'<span class="aa-tag {"free" if good else ""}" style="{"" if good else "color:#e5484d"}">{"✓" if good else "✕"} {m["hg"]}-{m["ag"]}</span>'
        reviews = "".join(list_item(data, m, f'{base(lang)}/review/{str(m["id"]).lstrip("p")}', tag(m), kickoff_text(m["kickoff"])) for m in past)
        import intel
        def entry(m, href, kind, prem, sub):
            h, _, _ = team(data, m["hk"])
            a, _, _ = team(data, m["ak"])
            title = t(lang, 2, h=h, a=a) if kind == "pre" else t(lang, 3, h=h, a=a, s=f'{m["hg"]}-{m["ag"]}')
            return {"kind": kind, "prem": prem, "title": title, "sub": sub, "href": href,
                    "crests": [intel.crest(data, m["hk"]), intel.crest(data, m["ak"])]}
        pre = [entry(m, f'{base(lang)}/match/{m["id"]}', "pre", str(m["id"]) not in free,
                     ("🔥 " if tiers.match(data, m) == 1 else "") + tier_name(tiers.match(data, m)) + " · " + kickoff_text(m["kickoff"]))
               for m in upcoming[:60]]
        post = [entry(m, f'{base(lang)}/review/{str(m["id"]).lstrip("p")}', "post", False, kickoff_text(m["kickoff"])) for m in past]
        trans = []
        try:
            trans = [dict(it, kind="transfer", prem=False) for it in (TRANSFERS(lang) if TRANSFERS else [])][:12]
        except Exception:
            trans = []
        featured = next((it for it in pre if not it["prem"]), pre[0] if pre else None)
        items = [it for it in pre if it is not featured]
        merged, queues = [], [items, post, trans]
        while any(queues):                       # mix the kinds so the list reads like a magazine
            for q in queues:
                if q:
                    merged.append(q.pop(0))
        bg = None
        try:
            bg = FEATURE_BG() if FEATURE_BG else None
        except Exception:
            bg = None
        try:
            import analysis_center
            center = analysis_center.strip(lang, data)
        except Exception:
            center = ""
        return center + intel.hub(lang, featured, merged, bg) + f'<p class="aa-note" style="margin-top:14px">{escape(t(lang, 37))}</p>'

    def match_link(language, m):
        """Internal link back to the full match page (predictions, line-ups, stats)."""
        href = seo.path(language, str(m["id"]).lstrip("p"))
        return (f'<p style="text-align:center;margin:18px 0"><a class="btn" href="{escape(href, quote=True)}">'
                f'⚽ {escape(LINK.get(language, LINK["en"]))}</a></p>')

    def seo_extras(data, m, language, title, url, h, a, done):
        league = ((data.get("leagues") or {}).get(m["league"]) or {}).get("name", "")
        when = m["kickoff"][:10]
        site = origin()
        image = f'{site}/share/analysis/{str(m["id"]).lstrip("p")}.png?lang={language}'
        desc = f"{title} · {league} · {when}. " + analysis_ex.INDEX_DESC.get(language, analysis_ex.INDEX_DESC["en"])
        event = {"@type": "SportsEvent", "name": f"{h} vs {a}", "startDate": m["kickoff"], "sport": "Soccer",
                 "eventStatus": "https://schema.org/EventScheduled",
                 "homeTeam": {"@type": "SportsTeam", "name": h}, "awayTeam": {"@type": "SportsTeam", "name": a},
                 "location": seo.event_location(data, m, h),
                 "url": site + seo.path(language, str(m["id"]).lstrip("p"))}
        graph = [{"@type": "Article", "headline": title[:110], "inLanguage": seo.language_tag(language), "url": url,
                  "mainEntityOfPage": url, "image": [image], "datePublished": (m["kickoff"][:10] if done else clock().strftime("%Y-%m-%d")),
                  "author": {"@type": "Organization", "name": "YALLA90", "url": site + "/"},
                  "publisher": {"@type": "Organization", "name": "YALLA90", "logo": {"@type": "ImageObject", "url": site + "/brand/yalla90.png"}},
                  "about": event, "isAccessibleForFree": str(m["id"]).lstrip("p") in free_ids(data) or done},
                 {"@type": "BreadcrumbList", "itemListElement": [
                     {"@type": "ListItem", "position": 1, "name": "YALLA90", "item": site + (prefix(language) or "/")},
                     {"@type": "ListItem", "position": 2, "name": analysis_ex.LABELS.get(language, "Analysis"), "item": site + base(language)},
                     {"@type": "ListItem", "position": 3, "name": title[:110], "item": url}]}]
        head = f'<script type="application/ld+json">{seo.script_json({"@context": "https://schema.org", "@graph": graph})}</script>'
        return {"auto_alternates": True, "description": desc, "image": image, "head": head}

    def find(data, ident):
        return next((m for m in data.get("matches", []) if str(m["id"]) == ident), None)

    @app.get("/analysis/match/{ident}")
    @app.get("/lang/{language}/analysis/match/{ident}")
    def pre_page(ident: str, language: str = "en"):
        if not enabled() or language not in LANGS or not re.fullmatch(r'[\w-]{1,40}', ident):
            raise HTTPException(404)
        data = snapshot()[0] or {}
        m = find(data, ident)
        if not m:
            return review_page(ident, language)
        if ident not in picked_ids(data):
            raise HTTPException(404)
        h, _, _ = team(data, m["hk"])
        a, _, _ = team(data, m["ak"])
        title = t(language, 2, h=h, a=a)
        top = hero(data, m, language, f'<span>VS</span><small>{escape(kickoff_text(m["kickoff"]))}</small>')
        import intel
        full = premium_matches().get(ident) or {}
        free = ident in free_ids(data)
        if free:
            p = dict(full, **{k: v for k, v in m.items() if k in ("pH", "pD", "pA", "tip") and v is not None}) if full else m
        else:      # free tier: facts only (form, table, goals, head to head, absences) — no model output
            p = {"det": full.get("det") or m.get("det") or {}}
        body = intel.pre_page(language, data, m, p, free, f'{prefix(language) or "/"}#premium', t(language, 31))
        url = origin() + f"{base(language)}/match/{ident}"
        share = __import__("league_seo").share_button(language, m, "/share/analysis/")
        import ads
        _ad = ads.unit("match_analysis", language) if free else ""
        return page(language, title, url, f"<style>{CSS}</style>{top}{share}{instagram(ident)}{body}{_ad}{match_link(language, m)}",
                    **seo_extras(data, m, language, title, url, h, a, False))

    @app.get("/analysis/review/{ident}")
    @app.get("/lang/{language}/analysis/review/{ident}")
    def review_page(ident: str, language: str = "en"):
        if not enabled() or language not in LANGS or not re.fullmatch(r'[\w-]{1,40}', ident):
            raise HTTPException(404)
        data = snapshot()[0] or {}
        m = next((x for x in data.get("past", []) if str(x["id"]).lstrip("p") == ident and x.get("hg") is not None), None)
        if not m:
            # An analysis that dropped out of the data window: the match address knows where the match lives now
            # (its report, or 404 when nothing is left), so readers and Google land on the match, not on a dead page.
            if ident.isdecimal():
                return RedirectResponse(seo.path(language, ident), status_code=301)
            raise HTTPException(404)
        h, _, _ = team(data, m["hk"])
        a, _, _ = team(data, m["ak"])
        title = t(language, 3, h=h, a=a, s=f'{m["hg"]}-{m["ag"]}')
        top = hero(data, m, language, f'<span style="display:flex;gap:8px;justify-content:center"><span>{m["hg"]}</span><span>–</span><span>{m["ag"]}</span></span><small>{escape(kickoff_text(m["kickoff"]))}</small>')
        url = origin() + f"{base(language)}/review/{ident}"
        share = __import__("league_seo").share_button(language, m, "/share/analysis/")
        import ads
        return page(language, title, url, f"<style>{CSS}</style>{top}{share}{_post_intel(data, m, language)}{instagram(ident)}{post_body(data, m, language)}{ads.unit("match_analysis", language)}{match_link(language, m)}",
                    **seo_extras(data, m, language, title, url, h, a, True))

    @app.get("/api/analysis/match/{ident}")
    def premium_part(ident: str, lang: str = "en", authorization: str = Header(None)):
        if not enabled() or lang not in LANGS:
            raise HTTPException(404)
        if not is_premium(authorization):
            raise HTTPException(402, "premium required")
        data = snapshot()[0] or {}
        m = find(data, ident)
        p = premium_matches().get(ident)
        if not m or not p or ident not in picked_ids(data):
            raise HTTPException(404)
        import intel
        return JSONResponse({"html": intel.premium_html(lang, data, m, p)}, headers={"Cache-Control": "no-store"})

    return index_html


def premium_loader(path):
    cache = {"mtime": None, "data": {}}

    def load():
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            return {}
        if mtime != cache["mtime"]:
            with open(path, encoding="utf-8") as f:
                cache["data"] = json.load(f).get("matches", {})
            cache["mtime"] = mtime
        return cache["data"]
    return load


SOCIAL = {
    "en": ("{h} vs {a}: preview", "Win chance", "Draw", "Our main pick", "Full analysis on YALLA90", "Free analysis", "Premium analysis",
           "Full analysis here"),
    "ku": ("{h} بەرامبەر {a}: شیکاری پێش یاری", "ئەگەری بردنەوە", "یەکسان", "پێشبینیی سەرەکیمان", "شیکاریی تەواو لە YALLA90",
           "شیکاریی بەخۆڕایی", "شیکاریی Premium", "شیکاریی تەواو لێرەیە"),
    "ar": ("{h} ضد {a}: تحليل ما قبل المباراة", "فرصة الفوز", "تعادل", "توقعنا الرئيسي", "التحليل الكامل على YALLA90",
           "تحليل مجاني", "تحليل بريميوم", "التحليل الكامل هنا"),
}


def social_drafts(data, origin, lang="ku", premium=None, now=None):
    """Ready-to-review social captions for the coming analysed fixtures, with the analysis link for the first comment."""
    w = SOCIAL.get(lang, SOCIAL["en"])
    now_s = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = {str(m["id"]): m for m in data.get("matches", [])}
    free = free_ids(data)
    out = []
    for day, ids in sorted(daily_picks(data).items()):
        for ident in ids:
            m = rows[ident]
            if m["kickoff"] < now_s:
                continue
            h, _, _ = team(data, m["hk"])
            a, _, _ = team(data, m["ak"])
            p = m if m.get("pH") is not None else ((premium or {}).get(ident) or {})
            prefix = "" if lang == "en" else f"/lang/{lang}"
            url = f"{origin}{prefix}/analysis/match/{ident}"
            lines = ["🔥 " + w[0].replace("{h}", h).replace("{a}", a)]
            if p.get("pH") is not None:
                lines.append(f"📊 {w[1]}: {h} {pct(p['pH'])} · {w[2]} {pct(p['pD'])} · {a} {pct(p['pA'])}")
            if ident in free and (p.get("tip") or {}).get("k"):
                lines.append(f"🎯 {w[3]}: {tip_label(lang if lang in T else 'en', p['tip']['k'], h, a)}")
            lines.append(("🆓 " + w[5]) if ident in free else ("⭐ " + w[6]))
            lines.append("👇 " + w[4])
            lines.append("#YALLA90 #football")
            out.append({"fixture": ident, "match": f"{h} – {a}", "kickoff": m["kickoff"], "free": ident in free,
                        "caption": "\n".join(lines), "comment": f"{w[7]}: {url}", "url": url,
                        "instagram": MEDIA(ident) if MEDIA else None})
    return out
