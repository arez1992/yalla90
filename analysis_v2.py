"""Analysis v2 — opposition scouting report from API-Football match data.

For each club in an analysed fixture it reads that club's last five finished competition matches
(fixtures/players, fixtures/lineups, fixtures/statistics, collected by match_data) and builds:
top players by role, the most dangerous player, recent formations on a pitch, a team-stat table
and rule-based observations. No paid AI; every number comes from the provider payloads.
"""
from html import escape

import match_data

RECENT = 5
FORMS = 3

S = {
 "en": ["Scouting report", "Last {n} matches", "Top players", "Creators (key passes)", "Shooters", "Duels won",
        "Dribbles", "Defensive actions", "Most dangerous player", "{p} — {g} goals, {a} assists, {s} shots ({o} on target) and {k} key passes in the last {n} matches.",
        "Impact substitute: {p} comes off the bench and still takes {s} shots.", "Recent formations",
        "{k}/11 starters unchanged from the previous match", "Team numbers (average per match)", "Possession",
        "Passes", "Pass accuracy", "Shots", "Shots on target", "Shots allowed", "xG for", "xG against",
        "Corners", "Fouls", "Goals", "Goals conceded", "Observations",
        "{t} controls the ball ({v}% average possession) and builds attacks patiently.",
        "{t} plays without the ball ({v}% possession) and looks for quick transitions.",
        "{t} is precise in possession: {v}% of passes find a team-mate.",
        "{t} plays direct: only {v}% pass accuracy, many long or risky balls.",
        "{t} takes many shots ({s}) but only {o} hit the target — finishing is wasteful.",
        "{t} scores above expectation ({g} goals vs {x} xG per match) — that pace may cool down.",
        "{t} creates more than it scores ({x} xG vs {g} goals per match) — goals may be coming.",
        "{t} concedes many shots ({v} per match); the defence is exposed.",
        "{t} defends well: only {v} shots allowed per match.",
        "{t} has a settled XI — the same starters week after week.",
        "{t} rotates heavily; expect changes to the starting XI.",
        "Key battle: {a} against {b}.", "The data pack is still being collected; it appears about a day before kick-off.",
        "vs"],
 "ku": ["ڕاپۆرتی ناسینی ڕکابەر", "کۆتا {n} یاری", "باشترین یاریزانەکان", "دروستکەری هەل (پاسی کلیلی)", "شوتکەرەکان", "ململانێی بردراوە",
        "دریبل", "کاری بەرگری", "مەترسیدارترین یاریزان", "{p} — {g} گۆڵ، {a} ئەسیست، {s} شوت ({o} لە گۆڵ) و {k} پاسی کلیلی لە کۆتا {n} یاریدا.",
        "یەدەگی کاریگەر: {p} لە کورسی یەدەگەوە دێت و هێشتا {s} شوت دەکات.", "پلانی یاری لە یارییەکانی کۆتاییدا",
        "{k}/11 لە یاریزانە سەرەکییەکان وەک یاری پێشوو ماونەتەوە", "ژمارەکانی تیپ (تێکڕای هەر یارییەک)", "دەستگرتن بە تۆپ",
        "پاس", "ڕێژەی پاسی دروست", "شوت", "شوت لە گۆڵ", "شوتی ڕکابەر", "xG بۆ", "xG دژ",
        "کۆرنەر", "فاوڵ", "گۆڵ", "گۆڵی خواردوو", "تێبینییەکان",
        "{t} تۆپەکە کۆنترۆڵ دەکات ({v}% دەستگرتن) و بە ئارامی هێرش دروست دەکات.",
        "{t} بێ تۆپ یاری دەکات ({v}% دەستگرتن) و بەدوای هێرشی خێرادا دەگەڕێت.",
        "{t} لە پاسدا وردە: {v}% ی پاسەکانی دەگەنە هاوتیپ.",
        "{t} ڕاستەوخۆ یاری دەکات: تەنها {v}% پاسی دروست، تۆپی درێژ و مەترسیداری زۆرە.",
        "{t} شوتی زۆر دەکات ({s}) بەڵام تەنها {o} دەچنە گۆڵ — تەواوکردنی هێرش لاوازە.",
        "{t} زیاتر لە چاوەڕوانی گۆڵ دەکات ({g} گۆڵ بەرامبەر {x} xG) — لەوانەیە ئەم ڕیتمە کەم ببێتەوە.",
        "{t} هەلی زیاتر دروست دەکات لەوەی گۆڵی دەکات ({x} xG بەرامبەر {g} گۆڵ) — گۆڵ لە ڕێگادایە.",
        "{t} شوتی زۆر لێ دەکرێت ({v} لە هەر یارییەک)؛ بەرگرییەکەی کراوەیە.",
        "{t} بەرگرییەکی باشی هەیە: تەنها {v} شوت لە هەر یارییەک.",
        "{t} یانزەیەکی جێگیری هەیە — هەمان یاریزانە سەرەکییەکان.",
        "{t} زۆر یاریزان دەگۆڕێت؛ چاوەڕێی گۆڕانکاری لە یانزەکەدا بکە.",
        "ململانێی سەرەکی: {a} بەرامبەر {b}.", "داتاکانی ئەم ڕاپۆرتە هێشتا کۆ دەکرێنەوە؛ نزیکەی ڕۆژێک پێش یارییەکە دەردەکەون.",
        "بەرامبەر"],
 "ar": ["تقرير استكشاف المنافس", "آخر {n} مباريات", "أبرز اللاعبين", "صانعو الفرص (تمريرات مفتاحية)", "المسددون", "الالتحامات المكسوبة",
        "المراوغات", "الأفعال الدفاعية", "اللاعب الأخطر", "{p} — {g} أهداف، {a} تمريرات حاسمة، {s} تسديدات ({o} على المرمى) و{k} تمريرات مفتاحية في آخر {n} مباريات.",
        "بديل مؤثر: {p} يدخل من الدكة ويسدد {s} مرات.", "التشكيلات الأخيرة",
        "{k}/11 من الأساسيين لم يتغيروا عن المباراة السابقة", "أرقام الفريق (متوسط كل مباراة)", "الاستحواذ",
        "التمريرات", "دقة التمرير", "التسديدات", "على المرمى", "تسديدات المنافس", "xG له", "xG عليه",
        "الركنيات", "الأخطاء", "الأهداف", "الأهداف المستقبلة", "ملاحظات",
        "{t} يسيطر على الكرة ({v}% استحواذ) ويبني هجماته بصبر.",
        "{t} يلعب دون كرة ({v}% استحواذ) ويبحث عن التحولات السريعة.",
        "{t} دقيق في الاستحواذ: {v}% من تمريراته صحيحة.",
        "{t} يلعب بشكل مباشر: دقة تمرير {v}% فقط مع كرات طويلة كثيرة.",
        "{t} يسدد كثيراً ({s}) لكن {o} فقط على المرمى — إنهاء ضعيف.",
        "{t} يسجل فوق المتوقع ({g} هدف مقابل {x} xG) — قد يتراجع هذا المعدل.",
        "{t} يصنع أكثر مما يسجل ({x} xG مقابل {g} هدف) — الأهداف قادمة.",
        "{t} يسمح بتسديدات كثيرة ({v} في المباراة)؛ الدفاع مكشوف.",
        "{t} يدافع جيداً: {v} تسديدات فقط في المباراة.",
        "{t} يملك تشكيلة ثابتة — نفس الأساسيين.",
        "{t} يدوّر كثيراً؛ توقع تغييرات في التشكيلة.",
        "المواجهة الأهم: {a} ضد {b}.", "بيانات التقرير قيد الجمع؛ تظهر قبل المباراة بيوم تقريباً.", "ضد"],
 "es": ["Informe del rival", "Últimos {n} partidos", "Jugadores clave", "Creadores (pases clave)", "Rematadores", "Duelos ganados",
        "Regates", "Acciones defensivas", "Jugador más peligroso", "{p} — {g} goles, {a} asistencias, {s} tiros ({o} a puerta) y {k} pases clave en los últimos {n} partidos.",
        "Suplente de impacto: {p} sale del banquillo y aun así remata {s} veces.", "Formaciones recientes",
        "{k}/11 titulares repiten respecto al partido anterior", "Números del equipo (media por partido)", "Posesión",
        "Pases", "Precisión de pase", "Tiros", "Tiros a puerta", "Tiros concedidos", "xG a favor", "xG en contra",
        "Córners", "Faltas", "Goles", "Goles encajados", "Observaciones",
        "{t} domina el balón ({v}% de posesión) y construye con paciencia.",
        "{t} juega sin balón ({v}% de posesión) y busca transiciones rápidas.",
        "{t} es preciso: {v}% de pases acertados.",
        "{t} juega directo: solo {v}% de precisión, muchos balones largos.",
        "{t} remata mucho ({s}) pero solo {o} van a puerta: definición pobre.",
        "{t} marca por encima de lo esperado ({g} goles frente a {x} xG): puede bajar.",
        "{t} genera más de lo que marca ({x} xG frente a {g} goles): llegarán goles.",
        "{t} concede muchos tiros ({v} por partido); defensa expuesta.",
        "{t} defiende bien: solo {v} tiros concedidos por partido.",
        "{t} tiene un once estable.", "{t} rota mucho; habrá cambios en el once.",
        "Duelo clave: {a} contra {b}.", "Los datos se están recopilando; aparecen un día antes del partido.", "vs"],
 "pt": ["Relatório do adversário", "Últimos {n} jogos", "Jogadores-chave", "Criadores (passes decisivos)", "Finalizadores", "Duelos ganhos",
        "Dribles", "Ações defensivas", "Jogador mais perigoso", "{p} — {g} gols, {a} assistências, {s} chutes ({o} no alvo) e {k} passes decisivos nos últimos {n} jogos.",
        "Reserva de impacto: {p} sai do banco e ainda finaliza {s} vezes.", "Formações recentes",
        "{k}/11 titulares iguais ao jogo anterior", "Números da equipe (média por jogo)", "Posse",
        "Passes", "Precisão de passe", "Chutes", "Chutes no alvo", "Chutes sofridos", "xG a favor", "xG contra",
        "Escanteios", "Faltas", "Gols", "Gols sofridos", "Observações",
        "{t} controla a bola ({v}% de posse) e constrói com paciência.",
        "{t} joga sem a bola ({v}% de posse) e busca transições rápidas.",
        "{t} é preciso: {v}% dos passes certos.",
        "{t} joga direto: só {v}% de precisão, muitas bolas longas.",
        "{t} chuta muito ({s}) mas só {o} no alvo: finalização fraca.",
        "{t} marca acima do esperado ({g} gols vs {x} xG): pode cair.",
        "{t} cria mais do que marca ({x} xG vs {g} gols): os gols devem vir.",
        "{t} sofre muitos chutes ({v} por jogo); defesa exposta.",
        "{t} defende bem: só {v} chutes sofridos por jogo.",
        "{t} tem um time-base estável.", "{t} roda muito; espere mudanças no time.",
        "Duelo-chave: {a} contra {b}.", "Os dados ainda estão sendo coletados; aparecem um dia antes do jogo.", "x"],
 "fr": ["Rapport sur l'adversaire", "{n} derniers matchs", "Joueurs clés", "Créateurs (passes clés)", "Tireurs", "Duels gagnés",
        "Dribbles", "Actions défensives", "Joueur le plus dangereux", "{p} — {g} buts, {a} passes décisives, {s} tirs ({o} cadrés) et {k} passes clés sur les {n} derniers matchs.",
        "Remplaçant décisif : {p} entre en jeu et tire encore {s} fois.", "Systèmes récents",
        "{k}/11 titulaires inchangés depuis le match précédent", "Chiffres d'équipe (moyenne par match)", "Possession",
        "Passes", "Précision des passes", "Tirs", "Tirs cadrés", "Tirs concédés", "xG pour", "xG contre",
        "Corners", "Fautes", "Buts", "Buts encaissés", "Observations",
        "{t} contrôle le ballon ({v}% de possession) et construit patiemment.",
        "{t} joue sans ballon ({v}% de possession) et cherche les transitions rapides.",
        "{t} est précis : {v}% de passes réussies.",
        "{t} joue direct : seulement {v}% de précision, beaucoup de longs ballons.",
        "{t} tire beaucoup ({s}) mais seulement {o} cadrés : finition gaspilleuse.",
        "{t} marque au-dessus des attentes ({g} buts pour {x} xG) : cela peut ralentir.",
        "{t} crée plus qu'il ne marque ({x} xG pour {g} buts) : les buts arrivent.",
        "{t} concède beaucoup de tirs ({v} par match) ; défense exposée.",
        "{t} défend bien : seulement {v} tirs concédés par match.",
        "{t} a un onze stable.", "{t} fait beaucoup tourner ; attendez des changements.",
        "Duel clé : {a} contre {b}.", "Les données sont en cours de collecte ; elles apparaissent la veille du match.", "vs"],
 "tr": ["Rakip analizi", "Son {n} maç", "Öne çıkan oyuncular", "Yaratıcılar (kilit pas)", "Şut atanlar", "Kazanılan ikili mücadele",
        "Çalım", "Savunma aksiyonları", "En tehlikeli oyuncu", "{p} — son {n} maçta {g} gol, {a} asist, {s} şut ({o} isabetli) ve {k} kilit pas.",
        "Etkili yedek: {p} kenardan gelip yine {s} şut çekiyor.", "Son dizilişler",
        "İlk 11'in {k}/11'i önceki maçla aynı", "Takım rakamları (maç başı ortalama)", "Topa sahip olma",
        "Pas", "Pas isabeti", "Şut", "İsabetli şut", "Rakip şutları", "Lehine xG", "Aleyhine xG",
        "Korner", "Faul", "Gol", "Yenen gol", "Gözlemler",
        "{t} topu kontrol ediyor (%{v} topa sahip olma) ve sabırla oyun kuruyor.",
        "{t} topsuz oynuyor (%{v}) ve hızlı geçişler arıyor.",
        "{t} paslarda isabetli: %{v} isabet.",
        "{t} direkt oynuyor: sadece %{v} pas isabeti, çok uzun top.",
        "{t} çok şut çekiyor ({s}) ama sadece {o} isabetli: bitiricilik zayıf.",
        "{t} beklentinin üstünde gol atıyor ({g} gol / {x} xG): bu tempo düşebilir.",
        "{t} attığından fazla üretiyor ({x} xG / {g} gol): goller gelebilir.",
        "{t} çok şut yiyor (maç başı {v}); savunma açık.",
        "{t} iyi savunuyor: maç başı sadece {v} şut.",
        "{t} oturmuş bir ilk 11'e sahip.", "{t} çok rotasyon yapıyor; ilk 11'de değişiklik beklenir.",
        "Kilit düello: {a} - {b}.", "Veriler toplanıyor; maçtan yaklaşık bir gün önce görünür.", "-"],
 "fa": ["گزارش شناخت حریف", "{n} بازی اخیر", "بازیکنان برتر", "سازندگان (پاس کلیدی)", "شوت‌زنان", "نبردهای برده",
        "دریبل", "اقدامات دفاعی", "خطرناک‌ترین بازیکن", "{p} — {g} گل، {a} پاس گل، {s} شوت ({o} در چارچوب) و {k} پاس کلیدی در {n} بازی اخیر.",
        "تعویضی تأثیرگذار: {p} از نیمکت می‌آید و باز هم {s} شوت می‌زند.", "ترکیب‌های اخیر",
        "{k}/11 بازیکن اصلی مانند بازی قبل", "آمار تیم (میانگین هر بازی)", "مالکیت توپ",
        "پاس", "دقت پاس", "شوت", "شوت در چارچوب", "شوت حریف", "xG به سود", "xG به زیان",
        "کرنر", "خطا", "گل", "گل خورده", "نکته‌ها",
        "{t} توپ را در اختیار دارد ({v}% مالکیت) و با حوصله حمله می‌سازد.",
        "{t} بدون توپ بازی می‌کند ({v}% مالکیت) و دنبال ضدحمله است.",
        "{t} در پاس دقیق است: {v}% پاس صحیح.",
        "{t} مستقیم بازی می‌کند: فقط {v}% دقت پاس با توپ‌های بلند زیاد.",
        "{t} زیاد شوت می‌زند ({s}) اما فقط {o} در چارچوب: ضعف در زدن ضربه آخر.",
        "{t} بیش از انتظار گل می‌زند ({g} گل در برابر {x} xG): ممکن است افت کند.",
        "{t} بیشتر از گل‌هایش موقعیت می‌سازد ({x} xG در برابر {g} گل): گل در راه است.",
        "{t} شوت زیادی می‌خورد ({v} در هر بازی)؛ دفاع آسیب‌پذیر است.",
        "{t} خوب دفاع می‌کند: فقط {v} شوت در هر بازی.",
        "{t} ترکیب ثابتی دارد.", "{t} زیاد تغییر می‌دهد؛ منتظر تغییر در ترکیب باشید.",
        "نبرد کلیدی: {a} در برابر {b}.", "داده‌ها در حال جمع‌آوری است؛ حدود یک روز پیش از بازی نمایش داده می‌شود.", "مقابل"],
 "id": ["Laporan lawan", "{n} laga terakhir", "Pemain kunci", "Kreator (umpan kunci)", "Penembak", "Duel dimenangkan",
        "Dribel", "Aksi bertahan", "Pemain paling berbahaya", "{p} — {g} gol, {a} assist, {s} tembakan ({o} tepat sasaran) dan {k} umpan kunci dalam {n} laga terakhir.",
        "Pemain pengganti berdampak: {p} masuk dari bangku dan tetap melepas {s} tembakan.", "Formasi terbaru",
        "{k}/11 starter sama dengan laga sebelumnya", "Angka tim (rata-rata per laga)", "Penguasaan bola",
        "Umpan", "Akurasi umpan", "Tembakan", "Tepat sasaran", "Tembakan lawan", "xG untuk", "xG kebobolan",
        "Sepak pojok", "Pelanggaran", "Gol", "Kebobolan", "Catatan",
        "{t} menguasai bola ({v}% penguasaan) dan membangun serangan dengan sabar.",
        "{t} bermain tanpa bola ({v}% penguasaan) dan mencari transisi cepat.",
        "{t} akurat: {v}% umpan sukses.",
        "{t} bermain langsung: hanya {v}% akurasi, banyak bola panjang.",
        "{t} banyak menembak ({s}) tetapi hanya {o} tepat sasaran: penyelesaian boros.",
        "{t} mencetak di atas harapan ({g} gol vs {x} xG): bisa menurun.",
        "{t} menciptakan lebih dari yang dicetak ({x} xG vs {g} gol): gol akan datang.",
        "{t} kebobolan banyak tembakan ({v} per laga); pertahanan terbuka.",
        "{t} bertahan baik: hanya {v} tembakan per laga.",
        "{t} punya starter yang stabil.", "{t} sering rotasi; perkirakan perubahan starter.",
        "Duel kunci: {a} melawan {b}.", "Data sedang dikumpulkan; muncul sekitar sehari sebelum laga.", "vs"],
 "hi": ["प्रतिद्वंद्वी रिपोर्ट", "पिछले {n} मैच", "मुख्य खिलाड़ी", "मौके बनाने वाले (की पास)", "शॉट लेने वाले", "जीते द्वंद्व",
        "ड्रिबल", "रक्षात्मक कार्य", "सबसे खतरनाक खिलाड़ी", "{p} — पिछले {n} मैचों में {g} गोल, {a} असिस्ट, {s} शॉट ({o} निशाने पर) और {k} की पास।",
        "असरदार सब्स्टीट्यूट: {p} बेंच से आकर भी {s} शॉट लेता है।", "हाल की फॉर्मेशन",
        "{k}/11 शुरुआती खिलाड़ी पिछले मैच जैसे", "टीम के आँकड़े (प्रति मैच औसत)", "कब्ज़ा",
        "पास", "पास सटीकता", "शॉट", "निशाने पर शॉट", "विरोधी शॉट", "xG पक्ष में", "xG विपक्ष में",
        "कॉर्नर", "फ़ाउल", "गोल", "खाए गोल", "टिप्पणियाँ",
        "{t} गेंद पर नियंत्रण रखता है ({v}% कब्ज़ा) और धैर्य से हमला बनाता है।",
        "{t} बिना गेंद खेलता है ({v}% कब्ज़ा) और तेज़ जवाबी हमले खोजता है।",
        "{t} पास में सटीक है: {v}% पास सफल।",
        "{t} सीधा खेलता है: केवल {v}% सटीकता, कई लंबी गेंदें।",
        "{t} बहुत शॉट लेता है ({s}) पर केवल {o} निशाने पर: फ़िनिशिंग कमज़ोर।",
        "{t} उम्मीद से ज़्यादा गोल कर रहा है ({g} गोल बनाम {x} xG): यह रफ़्तार घट सकती है।",
        "{t} जितना बनाता है उतना स्कोर नहीं करता ({x} xG बनाम {g} गोल): गोल आ सकते हैं।",
        "{t} बहुत शॉट खाता है ({v} प्रति मैच); रक्षा कमज़ोर।",
        "{t} अच्छी रक्षा करता है: प्रति मैच केवल {v} शॉट।",
        "{t} की प्लेइंग XI स्थिर है।", "{t} बहुत रोटेशन करता है; XI में बदलाव संभव।",
        "मुख्य मुकाबला: {a} बनाम {b}।", "डेटा जुटाया जा रहा है; मैच से लगभग एक दिन पहले दिखेगा।", "बनाम"],
}


def s(lang, i, **kw):
    out = S.get(lang, S["en"])[i]
    for k, v in kw.items():
        out = out.replace("{" + k + "}", f"{v:g}" if isinstance(v, float) else str(v))
    return out


def _num(value):
    try:
        return float(str(value).rstrip("%"))
    except (TypeError, ValueError):
        return None


def recent(team, lid, season, kickoff, n=RECENT):
    """Ids and results of the club's last n finished matches in this competition, newest first."""
    import league_seo
    rows = []
    for item in league_seo.cache_response("fixtures", league=str(lid), season=season) or []:
        try:
            fx, teams, goals = item["fixture"], item["teams"], item["goals"]
            if fx["status"]["short"] not in {"FT", "AET", "PEN"} or fx["date"] >= kickoff:
                continue
            side = "home" if str(teams["home"]["id"]) == str(team) else "away" if str(teams["away"]["id"]) == str(team) else None
            if side and type(goals["home"]) is int and type(goals["away"]) is int:
                other = "away" if side == "home" else "home"
                rows.append({"id": str(fx["id"]), "date": fx["date"], "opp": teams[other]["name"],
                             "gf": goals[side], "ga": goals[other]})
        except (KeyError, TypeError):
            continue
    rows.sort(key=lambda r: r["date"], reverse=True)
    return rows[:n]


def season_of(mid):
    for f in match_data.read("fixtures", {"id": str(mid)}) or []:
        if str((f.get("fixture") or {}).get("id")) == str(mid):
            return (f.get("league") or {}).get("season")
    return None


def needed(match):
    """(fixture id) list whose details the scouting report needs — used by the collector."""
    season = season_of(match["id"])
    if type(season) is not int:
        return []
    out = []
    for team in (match["hk"], match["ak"]):
        out += [r["id"] for r in recent(team, match["league"], season, match["kickoff"])]
    return list(dict.fromkeys(out))


def team_pack(team, games):
    players, stats, forms, seen = {}, [], [], set()
    for g in games:
        fid = {"fixture": g["id"]}
        for block in match_data.read("fixtures/players", fid) or []:
            if str((block.get("team") or {}).get("id")) != str(team):
                continue
            for item in block.get("players") or []:
                pl = item.get("player") or {}
                st = (item.get("statistics") or [{}])[0]
                games_ = st.get("games") or {}
                if not pl.get("id") or not games_.get("minutes"):
                    continue
                seen.add(g["id"])
                row = players.setdefault(pl["id"], {"name": pl.get("name") or "", "no": games_.get("number"), "id": pl["id"],
                                                   "photo": pl.get("photo") or f'https://media.api-sports.io/football/players/{pl["id"]}.png',
                                                   "apps": 0, "starts": 0, "g": 0, "a": 0, "sh": 0, "on": 0,
                                                   "kp": 0, "duels": 0, "drb": 0, "def": 0})
                row["apps"] += 1
                row["starts"] += 0 if games_.get("substitute") else 1
                row["no"] = row["no"] or games_.get("number")
                v = lambda grp, key: (st.get(grp) or {}).get(key) or 0
                row["g"] += v("goals", "total"); row["a"] += v("goals", "assists")
                row["sh"] += v("shots", "total"); row["on"] += v("shots", "on")
                row["kp"] += v("passes", "key"); row["duels"] += v("duels", "won")
                row["drb"] += v("dribbles", "success"); row["def"] += v("tackles", "total") + v("tackles", "interceptions")
        for block in match_data.read("fixtures/statistics", fid) or []:
            mine = str((block.get("team") or {}).get("id")) == str(team)
            values = {x.get("type"): _num(x.get("value")) for x in block.get("statistics") or []}
            stats.append((g["id"], mine, values))
        for block in match_data.read("fixtures/lineups", fid) or []:
            if str((block.get("team") or {}).get("id")) == str(team) and block.get("startXI"):
                forms.append({"game": g, "formation": block.get("formation") or "",
                              "xi": [(p.get("player") or {}) for p in block["startXI"]]})
    return players, stats, forms, len(seen)


def averages(stats):
    def mean(rows, key):
        vals = [v[key] for _, _, v in rows if v.get(key) is not None]
        return round(sum(vals) / len(vals), 1) if vals else None
    mine = [r for r in stats if r[1]]
    theirs = [r for r in stats if not r[1]]
    return {"pos": mean(mine, "Ball Possession"), "pas": mean(mine, "Total passes"), "acc": mean(mine, "Passes %"),
            "sh": mean(mine, "Total Shots"), "on": mean(mine, "Shots on Goal"), "sa": mean(theirs, "Total Shots"),
            "xg": mean(mine, "expected_goals"), "xga": mean(theirs, "expected_goals"),
            "cor": mean(mine, "Corner Kicks"), "fou": mean(mine, "Fouls"), "n": len(mine)}


def danger(players):
    score = lambda r: r["g"] * 4 + r["a"] * 3 + r["on"] + r["kp"] * .8 + r["drb"] * .3
    best = max(players.values(), key=score, default=None)
    return best if best and score(best) > 0 else None


def _pl(lang, row, inner):
    import club_pages
    return club_pages.player_link(lang, row.get("id"), inner)


def face(row, size=30):
    """The player's photo (API-Football image service, same as the other analysis sections), or initials."""
    url = row.get("photo") or (f'https://media.api-sports.io/football/players/{row["id"]}.png' if row.get("id") else "")
    initials = "".join(w[0] for w in (row.get("name") or "?").replace(".", " ").split()[:2]).upper()
    if url.startswith("https://media.api-sports.io/"):
        return (f'<img class="v2-face" src="{escape(url, quote=True)}" alt="" width="{size}" height="{size}" loading="lazy" '
                f'referrerpolicy="no-referrer" style="width:{size}px;height:{size}px">')
    return f'<i class="v2-face" style="width:{size}px;height:{size}px">{escape(initials)}</i>'


def label(row):
    # First-strong isolate keeps "#9 Name" readable inside right-to-left sentences.
    return "\u2068" + (f'#{row["no"]} ' if row.get("no") else "") + row["name"] + "\u2069"


def pitch(form, team_name):
    lines = {}
    for p in form["xi"]:
        try:
            r, c = (int(x) for x in str(p.get("grid") or "").split(":"))
        except ValueError:
            return ""
        lines.setdefault(r, []).append((c, p))
    rows = "".join('<div class="v2-line">' + "".join(
        f'<span title="{escape(p.get("name") or "", quote=True)}">{escape(str(p.get("number") or ""))}</span>'
        for _, p in sorted(lines[r], key=lambda x: x[0])) + "</div>" for r in sorted(lines, reverse=True))
    g = form["game"]
    return (f'<figure class="v2-pitch"><div class="v2-field">{rows}</div>'
            f'<figcaption><b dir="ltr">{escape(form["formation"])}</b><small>{escape(g["opp"])} · '
            f'<bdi dir="ltr">{g["gf"]}-{g["ga"]}</bdi> · {escape(g["date"][:10])}</small></figcaption></figure>')


def notes(lang, name, av, forms, games):
    out = []
    if av["pos"] is not None:
        if av["pos"] >= 58: out.append(s(lang, 27, t=name, v=round(av["pos"])))
        elif av["pos"] <= 42: out.append(s(lang, 28, t=name, v=round(av["pos"])))
    if av["acc"] is not None:
        if av["acc"] >= 86: out.append(s(lang, 29, t=name, v=round(av["acc"])))
        elif av["acc"] <= 76: out.append(s(lang, 30, t=name, v=round(av["acc"])))
    if av["sh"] and av["on"] is not None and av["sh"] >= 10 and av["on"] / av["sh"] < .3:
        out.append(s(lang, 31, t=name, s=av["sh"], o=av["on"]))
    if games and av["xg"] is not None:
        gpm = round(sum(g["gf"] for g in games) / len(games), 1)
        if gpm - av["xg"] >= .5: out.append(s(lang, 32, t=name, g=gpm, x=av["xg"]))
        elif av["xg"] - gpm >= .5: out.append(s(lang, 33, t=name, g=gpm, x=av["xg"]))
    if av["sa"] is not None:
        if av["sa"] >= 14: out.append(s(lang, 34, t=name, v=av["sa"]))
        elif av["sa"] <= 8: out.append(s(lang, 35, t=name, v=av["sa"]))
    k = stability(forms)
    if k is not None:
        if k >= 9: out.append(s(lang, 36, t=name))
        elif k <= 6: out.append(s(lang, 37, t=name))
    return out


def stability(forms):
    if len(forms) < 2:
        return None
    a = {p.get("id") for p in forms[0]["xi"]}
    b = {p.get("id") for p in forms[1]["xi"]}
    return len(a & b)


def build(match, names):
    """Everything the report and the Corporate Centre need, or None when the season is unknown."""
    season = season_of(match["id"])
    if type(season) is not int:
        return None
    sides = []
    for team, name in zip((match["hk"], match["ak"]), names):
        games = recent(team, match["league"], season, match["kickoff"])
        players, stats, forms, with_players = team_pack(team, games)
        sides.append({"team": team, "name": name, "games": games, "players": players,
                      "avg": averages(stats), "forms": forms[:FORMS],
                      "ready": {"games": len(games), "with_players": with_players,
                                "with_stats": len({fid for fid, _, _ in stats}), "with_lineups": len(forms)}})
    return sides


def section(lang, match, names, pitches=True):
    sides = build(match, names)
    if not sides:
        return ""
    if not any(sd["players"] or sd["forms"] for sd in sides):
        return f'<div class="aa-card"><h2>{escape(s(lang, 0))}</h2><p class="aa-note">{escape(s(lang, 40))}</p></div>'
    out = [f'<style>{CSS}</style><div class="aa-card v2"><h2>{escape(s(lang, 0))}</h2>'
           f'<p class="aa-note">{escape(s(lang, 1, n=RECENT))}</p>']
    cats = ((3, "kp"), (4, "sh"), (5, "duels"), (6, "drb"), (7, "def"))
    for sd in sides:
        if not sd["players"]:
            continue
        out.append(f'<h3 class="v2-team">{escape(sd["name"])} · {escape(s(lang, 2))}</h3><div class="v2-cats">')
        for i, key in cats:
            top = sorted((r for r in sd["players"].values() if r[key] > 0), key=lambda r: -r[key])[:3]
            if top:
                out.append(f'<div class="v2-cat"><b>{escape(s(lang, i))}</b>' + "".join(
                    f'<p class="{"top" if n == 0 else ""}">' + _pl(lang, r, f'{face(r, 30)}<bdi>{escape(r["name"])}'
                    + (f' <small>#{r["no"]}</small>' if r.get("no") else "") + '</bdi>') + f'<span>{r[key]}</span></p>'
                    for n, r in enumerate(top)) + "</div>")
        out.append("</div>")
        best = danger(sd["players"])
        if best:
            chips = "".join(f'<span><b>{v}</b>{escape(t_)}</span>' for v, t_ in
                            ((best["g"], "⚽"), (best["a"], "🅰"), (best["sh"], s(lang, 4)), (best["kp"], s(lang, 3).split(" (")[0])))
            out.append(f'<div class="v2-star"><div class="v2-star-h">{_pl(lang, best, face(best, 64))}<div><small>⚠️ {escape(s(lang, 8))}</small>'
                       f'<strong>{_pl(lang, best, "<bdi>" + escape(best["name"]) + "</bdi>")}' + (f' <em>#{best["no"]}</em>' if best.get("no") else "")
                       + f'</strong></div></div><div class="v2-chips">{chips}</div>'
                       f'<p>{escape(s(lang, 9, p=label(best), g=best["g"], a=best["a"], s=best["sh"], o=best["on"], k=best["kp"], n=len(sd["games"])))}</p>')
            sub = max((r for r in sd["players"].values() if r["apps"] >= 2 and r["starts"] * 2 <= r["apps"] and r["sh"] >= 3),
                      key=lambda r: r["sh"], default=None)
            if sub:
                out.append(f'<p class="v2-sub">{face(sub, 30)}<span>{escape(s(lang, 10, p=label(sub), s=sub["sh"]))}</span></p>')
            out.append("</div>")
    for sd in (sides if pitches else ()):
        if sd["forms"]:
            k = stability(sd["forms"])
            out.append(f'<h3 class="v2-team">{escape(sd["name"])} · {escape(s(lang, 11))}</h3>'
                       f'<div class="v2-pitches">{"".join(pitch(f, sd["name"]) for f in sd["forms"])}</div>'
                       + (f'<p class="aa-note">{escape(s(lang, 12, k=k))}</p>' if k is not None else ""))
    a, b = sides[0]["avg"], sides[1]["avg"]
    if a["n"] or b["n"]:
        rows = ((14, "pos", "%"), (15, "pas", ""), (16, "acc", "%"), (17, "sh", ""), (18, "on", ""),
                (19, "sa", ""), (20, "xg", ""), (21, "xga", ""), (22, "cor", ""), (23, "fou", ""))
        fmt = lambda v, u: "—" if v is None else f"{v:g}{u}"
        trs = "".join(f'<tr><td>{fmt(a[k], u)}</td><th>{escape(s(lang, i))}</th><td>{fmt(b[k], u)}</td></tr>'
                      for i, k, u in rows if a[k] is not None or b[k] is not None)
        gl = lambda sd, key: fmt(round(sum(g[key] for g in sd["games"]) / len(sd["games"]), 1), "") if sd["games"] else "—"
        trs += f'<tr><td>{gl(sides[0], "gf")}</td><th>{escape(s(lang, 24))}</th><td>{gl(sides[1], "gf")}</td></tr>'
        trs += f'<tr><td>{gl(sides[0], "ga")}</td><th>{escape(s(lang, 25))}</th><td>{gl(sides[1], "ga")}</td></tr>'
        out.append(f'<h3 class="v2-team">{escape(s(lang, 13))}</h3><table class="v2-table"><tr><td><b>{escape(names[0])}</b></td>'
                   f'<th></th><td><b>{escape(names[1])}</b></td></tr>{trs}</table>')
    obs = []
    for sd in sides:
        obs += notes(lang, sd["name"], sd["avg"], sd["forms"], sd["games"])[:3]
    da, db = danger(sides[0]["players"]), danger(sides[1]["players"])
    wall = lambda sd: max(sd["players"].values(), key=lambda r: r["def"], default=None)
    if da and wall(sides[1]) and wall(sides[1])["def"] > 0:
        obs.append(s(lang, 38, a=f'{label(da)} ({names[0]})', b=f'{label(wall(sides[1]))} ({names[1]})'))
    if db and wall(sides[0]) and wall(sides[0])["def"] > 0:
        obs.append(s(lang, 38, a=f'{label(db)} ({names[1]})', b=f'{label(wall(sides[0]))} ({names[0]})'))
    if obs:
        out.append(f'<h3 class="v2-team">{escape(s(lang, 26))}</h3><ul class="v2-obs">' +
                   "".join(f"<li>{escape(o)}</li>" for o in obs) + "</ul>")
    out.append("</div>")
    return "".join(out)


def desk(data, now=None):
    """Corporate Centre brief: per analysed fixture, data readiness and the story lines."""
    import auto_analysis
    teams = data.get("teams") or {}
    name = lambda k: (teams.get(str(k)) or [str(k)])[0]
    picked = auto_analysis.picked_ids(data)
    out = []
    for m in sorted((m for m in data.get("matches", []) if str(m.get("id")) in picked), key=lambda m: m["kickoff"])[:10]:
        names = (name(m["hk"]), name(m["ak"]))
        try:
            sides = build(m, names) or []
        except Exception:
            sides = []
        story = []
        for sd in sides:
            best = danger(sd["players"])
            if best:
                story.append(s("en", 9, p=label(best) + f" ({sd['name']})", g=best["g"], a=best["a"], s=best["sh"],
                               o=best["on"], k=best["kp"], n=len(sd["games"])))
            story += notes("en", sd["name"], sd["avg"], sd["forms"], sd["games"])[:2]
        ready = {sd["name"]: sd["ready"] for sd in sides}
        complete = bool(sides) and all(r["games"] >= 3 and r["with_players"] >= 3 and r["with_stats"] >= 3 and r["with_lineups"] >= 2 for r in ready.values())
        out.append({"fixture": str(m["id"]), "match": f"{names[0]} - {names[1]}", "kickoff": m["kickoff"],
                    "data_ready": ready, "complete": complete, "story_lines": story[:5]})
    return out


CSS = """
.v2 h3.v2-team{font-size:16px;margin:20px 0 10px;color:var(--ink);display:flex;align-items:center;gap:8px}
.v2 h3.v2-team:before{content:"";width:4px;height:18px;border-radius:4px;background:var(--acc)}
.v2-cats{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px}
.v2-cat{background:var(--sf2);border:1px solid var(--line);border-radius:16px;padding:12px 12px 6px}
.v2-cat>b{display:block;font-size:11.5px;letter-spacing:.06em;text-transform:uppercase;color:var(--acc);margin-bottom:8px;font-weight:900}
.v2-cat p a.y9-pl{display:contents}.v2-cat p{display:grid;grid-template-columns:auto 1fr auto;align-items:center;gap:10px;margin:0 0 6px;font-size:14px;padding:6px 8px;border-radius:12px}
.v2-cat p.top{background:var(--sf);box-shadow:0 1px 0 var(--line)}
.v2-cat p bdi{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:600}
.v2-cat p bdi small{color:var(--mute);font-weight:700;font-size:11px}
.v2-cat p span{font-weight:900;color:var(--acc);font-size:16px;min-width:28px;text-align:end}
.v2-face{border-radius:50%;background:var(--sf);object-fit:cover;flex:none;display:grid;place-items:center;font-style:normal;
 font-size:11px;font-weight:900;color:var(--mute);border:2px solid var(--line)}
.v2-star{margin-top:12px;border:1px solid var(--gold,#c99a1e);background:linear-gradient(160deg,var(--goldbg,#fff4dc),var(--sf));
 border-radius:18px;padding:14px 16px}
.v2-star-h{display:flex;align-items:center;gap:14px}.v2-star-h .v2-face{border-color:var(--gold,#c99a1e);border-width:3px}
.v2-star small{display:block;font-weight:900;color:var(--gold,#a06600);font-size:12px;letter-spacing:.04em}
.v2-star strong{display:block;font-size:19px;margin-top:2px}.v2-star strong em{font-style:normal;color:var(--mute);font-size:13px}
.v2-chips{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0 4px}
.v2-chips span{display:inline-flex;align-items:baseline;gap:5px;background:var(--sf);border:1px solid var(--line);border-radius:999px;
 padding:5px 11px;font-size:12px;color:var(--mute);font-weight:700}.v2-chips b{color:var(--ink);font-size:15px}
.v2-star p{margin:8px 0 0;font-size:14px;line-height:1.6}
.v2-star p.v2-sub{display:flex;align-items:center;gap:10px;border-top:1px dashed var(--line);padding-top:10px}
.v2-pitches{display:flex;gap:10px;overflow-x:auto;padding-bottom:4px}
.v2-pitch{margin:0;flex:0 0 150px}
.v2-field{background:linear-gradient(#2f7d3b,#2a7035);border-radius:10px;border:2px solid #cfe8d3;height:200px;
 display:flex;flex-direction:column;justify-content:space-around;padding:6px 2px}
.v2-line{display:flex;justify-content:space-around}
.v2-line span{width:24px;height:24px;border-radius:50%;background:#132018;color:#fff;font-size:11px;font-weight:800;
 display:grid;place-items:center;border:1.5px solid #fff}
.v2-pitch figcaption{text-align:center;margin-top:6px;font-size:12px;display:grid;gap:2px}
.v2-pitch figcaption small{color:var(--mute)}
.v2-table{width:100%;border-collapse:collapse;font-size:14px}
.v2-table td,.v2-table th{padding:9px 6px;border-bottom:1px solid var(--line);text-align:center}
.v2-table td{font-weight:800}.v2-table th{color:var(--mute);font-weight:600;font-size:12px}
.v2-obs{margin:0;padding:0;list-style:none;display:grid;gap:8px;line-height:1.55}
.v2-obs li{background:var(--sf2);border-radius:12px;padding:10px 12px;border-inline-start:3px solid var(--acc)}
"""
