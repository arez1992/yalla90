"""The YALLA90 Telegram Mini App page (served at /tg). One file: markup, style and script.

Everything shown comes from the site's own APIs (no invented numbers: an empty value is shown as "—").
No ads and no payments inside the app; Premium and the deep pages open in the phone's browser, signed in.
"""
import json

T = {
    "en": {"today": "Today", "quiz": "Quiz", "rank": "Ranking", "me": "Profile", "live": "Live now", "upcoming": "Matches",
           "missions": "Today's missions", "m_pred": "Predict 3 matches", "m_quiz": "Play the daily quiz", "streak": "day streak",
           "prize": "Top fan predictors win free Premium", "your_pick": "Your prediction", "save": "Save prediction",
           "confirm": "Predictions can't be changed once saved. Save {s}?", "saved": "Saved ✓", "closed": "Predictions are closed for this match",
           "community": "Fan predictions", "no_picks": "No fan predictions yet — be the first", "analysis": "📊 Full analysis",
           "discussion": "💬 Live discussion", "match_page": "📈 Match centre", "start_quiz": "Start today's quiz",
           "practice": "Play a practice quiz", "q_of": "Question {i} of {n}", "correct": "Correct!", "wrong": "The answer: {a}",
           "result": "{c}/{n} correct", "xp_won": "+{x} XP", "again": "Play again", "week": "This week · fan predictions",
           "you": "You", "anon": "Fan", "pts": "pts", "premium": "⭐ Premium on YALLA90.app", "premium_on": "Premium active until {d}",
           "premium_off": "Full analyses, deep statistics and more", "site": "🌐 Open YALLA90.app", "channel": "📣 Join our channel",
           "xp": "XP", "level": "Level", "rank_q": "Quiz rank", "welcome": "Football intelligence in Telegram",
           "welcome_sub": "Predict scores, play the quiz, climb the leaderboard — and win free Premium.",
           "continue": "Continue with Telegram", "country": "Country", "have_account": "I already have a YALLA90 account",
           "email": "E-mail", "password": "Password", "link": "Sign in and link", "back": "Back", "loading": "Loading…",
           "error": "Something went wrong. Try again.", "open_in_tg": "Open this page from the YALLA90 bot in Telegram.",
           "no_matches": "No matches in the next hours.", "renew": "Please accept the updated terms on YALLA90.app to keep predicting.",
           "kick": "Kick-off", "ft": "FT", "ht": "HT", "free": "FREE", "big": "BIG MATCH"},
    "ar": {"today": "اليوم", "quiz": "الاختبار", "rank": "الترتيب", "me": "حسابي", "live": "مباشر الآن", "upcoming": "المباريات",
           "missions": "مهام اليوم", "m_pred": "توقّع 3 مباريات", "m_quiz": "العب اختبار اليوم", "streak": "أيام متتالية",
           "prize": "أفضل المتوقعين يربحون Premium مجاناً", "your_pick": "توقّعك", "save": "حفظ التوقّع",
           "confirm": "لا يمكن تغيير التوقّع بعد حفظه. حفظ {s}؟", "saved": "تم الحفظ ✓", "closed": "التوقّعات مغلقة لهذه المباراة",
           "community": "توقّعات الجماهير", "no_picks": "لا توجد توقّعات بعد — كن الأول", "analysis": "📊 التحليل الكامل",
           "discussion": "💬 النقاش المباشر", "match_page": "📈 مركز المباراة", "start_quiz": "ابدأ اختبار اليوم",
           "practice": "اختبار تدريبي", "q_of": "السؤال {i} من {n}", "correct": "صحيح!", "wrong": "الإجابة: {a}",
           "result": "{c}/{n} صحيحة", "xp_won": "+{x} XP", "again": "العب مجدداً", "week": "هذا الأسبوع · توقّعات الجماهير",
           "you": "أنت", "anon": "مشجع", "pts": "نقطة", "premium": "⭐ Premium على YALLA90.app", "premium_on": "Premium فعّال حتى {d}",
           "premium_off": "تحليلات كاملة وإحصاءات متقدمة والمزيد", "site": "🌐 افتح YALLA90.app", "channel": "📣 انضم إلى قناتنا",
           "xp": "XP", "level": "المستوى", "rank_q": "ترتيب الاختبار", "welcome": "ذكاء كرة القدم داخل تيليجرام",
           "welcome_sub": "توقّع النتائج، العب الاختبار، تصدّر الترتيب — واربح Premium مجاناً.",
           "continue": "المتابعة عبر تيليجرام", "country": "الدولة", "have_account": "لدي حساب YALLA90 بالفعل",
           "email": "البريد الإلكتروني", "password": "كلمة المرور", "link": "تسجيل الدخول والربط", "back": "رجوع", "loading": "جارٍ التحميل…",
           "error": "حدث خطأ. حاول مجدداً.", "open_in_tg": "افتح هذه الصفحة من بوت YALLA90 في تيليجرام.",
           "no_matches": "لا مباريات في الساعات القادمة.", "renew": "يرجى قبول الشروط المحدّثة على YALLA90.app لمواصلة التوقّع.",
           "kick": "الانطلاق", "ft": "انتهت", "ht": "استراحة", "free": "مجاني", "big": "قمة"},
    "ku": {"today": "ئەمڕۆ", "quiz": "کویز", "rank": "ڕیزبەندی", "me": "پرۆفایل", "live": "ڕاستەوخۆ", "upcoming": "یاریەکان",
           "missions": "ئەرکەکانی ئەمڕۆ", "m_pred": "پێشبینی ٣ یاری بکە", "m_quiz": "کویزی ئەمڕۆ بکە", "streak": "ڕۆژی بەردەوام",
           "prize": "باشترین پێشبینیکەران Premium بە خۆڕایی دەبەنەوە", "your_pick": "پێشبینییەکەت", "save": "پاشەکەوتکردنی پێشبینی",
           "confirm": "دوای پاشەکەوتکردن ناگۆڕدرێت. {s} پاشەکەوت بکرێت؟", "saved": "پاشەکەوت کرا ✓", "closed": "پێشبینی بۆ ئەم یارییە داخراوە",
           "community": "پێشبینیی هاندەران", "no_picks": "هێشتا پێشبینی نییە — یەکەم کەس بە", "analysis": "📊 شیکردنەوەی تەواو",
           "discussion": "💬 گفتوگۆی ڕاستەوخۆ", "match_page": "📈 سەنتەری یاری", "start_quiz": "دەستپێکردنی کویزی ئەمڕۆ",
           "practice": "کویزی ڕاهێنان", "q_of": "پرسیاری {i} لە {n}", "correct": "ڕاستە!", "wrong": "وەڵام: {a}",
           "result": "{c}/{n} ڕاست", "xp_won": "+{x} XP", "again": "دووبارە یاری بکە", "week": "ئەم هەفتەیە · پێشبینیی هاندەران",
           "you": "تۆ", "anon": "هاندەر", "pts": "خاڵ", "premium": "⭐ Premium لە YALLA90.app", "premium_on": "Premium چالاکە تا {d}",
           "premium_off": "شیکردنەوەی تەواو، ئاماری قووڵ و زیاتر", "site": "🌐 کردنەوەی YALLA90.app", "channel": "📣 بەشداربە لە چەناڵەکەمان",
           "xp": "XP", "level": "ئاست", "rank_q": "ڕیزبەندیی کویز", "welcome": "زیرەکیی تۆپی پێ لە ناو تەلەگرام",
           "welcome_sub": "ئەنجام پێشبینی بکە، کویز بکە، لە ڕیزبەندیدا سەرکەوە — و Premium بە خۆڕایی ببەرەوە.",
           "continue": "بەردەوامبوون بە تەلەگرام", "country": "وڵات", "have_account": "پێشتر ئەکاونتی YALLA90م هەیە",
           "email": "ئیمەیڵ", "password": "وشەی نهێنی", "link": "چوونەژوورەوە و بەستنەوە", "back": "گەڕانەوە", "loading": "چاوەڕێ بکە…",
           "error": "هەڵەیەک ڕوویدا. دووبارە هەوڵ بدەوە.", "open_in_tg": "ئەم پەڕەیە لە بۆتی YALLA90 لە تەلەگرام بکەرەوە.",
           "no_matches": "لە کاتژمێرەکانی داهاتوودا یاری نییە.", "renew": "تکایە مەرجە نوێیەکان لە YALLA90.app قبووڵ بکە بۆ بەردەوامبوون.",
           "kick": "دەستپێک", "ft": "کۆتایی", "ht": "پشوو", "free": "فری", "big": "یاریی گەورە"},
    "fa": {"today": "امروز", "quiz": "کوییز", "rank": "رتبه‌بندی", "me": "پروفایل", "live": "زنده", "upcoming": "بازی‌ها",
           "missions": "مأموریت‌های امروز", "m_pred": "۳ بازی را پیش‌بینی کن", "m_quiz": "کوییز امروز را بازی کن", "streak": "روز پیاپی",
           "prize": "بهترین پیش‌بینی‌کنندگان Premium رایگان می‌برند", "your_pick": "پیش‌بینی تو", "save": "ذخیره پیش‌بینی",
           "confirm": "پیش‌بینی پس از ذخیره قابل تغییر نیست. {s} ذخیره شود؟", "saved": "ذخیره شد ✓", "closed": "پیش‌بینی این بازی بسته است",
           "community": "پیش‌بینی هواداران", "no_picks": "هنوز پیش‌بینی نیست — اولین نفر باش", "analysis": "📊 تحلیل کامل",
           "discussion": "💬 گفتگوی زنده", "match_page": "📈 مرکز بازی", "start_quiz": "شروع کوییز امروز",
           "practice": "کوییز تمرینی", "q_of": "سؤال {i} از {n}", "correct": "درست!", "wrong": "پاسخ: {a}",
           "result": "{c}/{n} درست", "xp_won": "+{x} XP", "again": "دوباره بازی کن", "week": "این هفته · پیش‌بینی هواداران",
           "you": "تو", "anon": "هوادار", "pts": "امتیاز", "premium": "⭐ Premium در YALLA90.app", "premium_on": "Premium فعال تا {d}",
           "premium_off": "تحلیل کامل، آمار پیشرفته و بیشتر", "site": "🌐 باز کردن YALLA90.app", "channel": "📣 به کانال ما بپیوند",
           "xp": "XP", "level": "سطح", "rank_q": "رتبه کوییز", "welcome": "هوش فوتبال در تلگرام",
           "welcome_sub": "نتیجه‌ها را پیش‌بینی کن، کوییز بازی کن، در رتبه‌بندی بالا برو — و Premium رایگان ببر.",
           "continue": "ادامه با تلگرام", "country": "کشور", "have_account": "حساب YALLA90 دارم",
           "email": "ایمیل", "password": "رمز عبور", "link": "ورود و اتصال", "back": "بازگشت", "loading": "در حال بارگذاری…",
           "error": "خطایی رخ داد. دوباره تلاش کن.", "open_in_tg": "این صفحه را از ربات YALLA90 در تلگرام باز کن.",
           "no_matches": "در ساعت‌های آینده بازی نیست.", "renew": "لطفاً شرایط جدید را در YALLA90.app بپذیر.",
           "kick": "شروع", "ft": "پایان", "ht": "بین دو نیمه", "free": "رایگان", "big": "بازی بزرگ"},
    "tr": {"today": "Bugün", "quiz": "Quiz", "rank": "Sıralama", "me": "Profil", "live": "Canlı", "upcoming": "Maçlar",
           "missions": "Bugünün görevleri", "m_pred": "3 maç tahmin et", "m_quiz": "Günlük quizi oyna", "streak": "gün seri",
           "prize": "En iyi tahminciler ücretsiz Premium kazanır", "your_pick": "Tahminin", "save": "Tahmini kaydet",
           "confirm": "Kaydedilen tahmin değiştirilemez. {s} kaydedilsin mi?", "saved": "Kaydedildi ✓", "closed": "Bu maç için tahminler kapandı",
           "community": "Taraftar tahminleri", "no_picks": "Henüz tahmin yok — ilk sen ol", "analysis": "📊 Tam analiz",
           "discussion": "💬 Canlı sohbet", "match_page": "📈 Maç merkezi", "start_quiz": "Günlük quizi başlat",
           "practice": "Antrenman quizi", "q_of": "Soru {i} / {n}", "correct": "Doğru!", "wrong": "Cevap: {a}",
           "result": "{c}/{n} doğru", "xp_won": "+{x} XP", "again": "Tekrar oyna", "week": "Bu hafta · taraftar tahminleri",
           "you": "Sen", "anon": "Taraftar", "pts": "puan", "premium": "⭐ YALLA90.app'te Premium", "premium_on": "Premium {d} tarihine kadar aktif",
           "premium_off": "Tam analizler, gelişmiş istatistikler ve daha fazlası", "site": "🌐 YALLA90.app'i aç", "channel": "📣 Kanalımıza katıl",
           "xp": "XP", "level": "Seviye", "rank_q": "Quiz sırası", "welcome": "Telegram'da futbol zekâsı",
           "welcome_sub": "Skorları tahmin et, quiz oyna, sıralamada yüksel — ücretsiz Premium kazan.",
           "continue": "Telegram ile devam et", "country": "Ülke", "have_account": "Zaten YALLA90 hesabım var",
           "email": "E-posta", "password": "Şifre", "link": "Giriş yap ve bağla", "back": "Geri", "loading": "Yükleniyor…",
           "error": "Bir hata oluştu. Tekrar dene.", "open_in_tg": "Bu sayfayı Telegram'da YALLA90 botundan aç.",
           "no_matches": "Önümüzdeki saatlerde maç yok.", "renew": "Devam etmek için YALLA90.app'te güncel koşulları kabul et.",
           "kick": "Başlama", "ft": "MS", "ht": "İY", "free": "ÜCRETSİZ", "big": "DEV MAÇ"},
    "es": {"today": "Hoy", "quiz": "Quiz", "rank": "Ranking", "me": "Perfil", "live": "En vivo", "upcoming": "Partidos",
           "missions": "Misiones de hoy", "m_pred": "Pronostica 3 partidos", "m_quiz": "Juega el quiz diario", "streak": "días seguidos",
           "prize": "Los mejores pronosticadores ganan Premium gratis", "your_pick": "Tu pronóstico", "save": "Guardar pronóstico",
           "confirm": "No podrás cambiarlo después. ¿Guardar {s}?", "saved": "Guardado ✓", "closed": "Pronósticos cerrados para este partido",
           "community": "Pronósticos de aficionados", "no_picks": "Aún no hay pronósticos — sé el primero", "analysis": "📊 Análisis completo",
           "discussion": "💬 Chat en vivo", "match_page": "📈 Centro del partido", "start_quiz": "Empezar el quiz de hoy",
           "practice": "Quiz de práctica", "q_of": "Pregunta {i} de {n}", "correct": "¡Correcto!", "wrong": "Respuesta: {a}",
           "result": "{c}/{n} correctas", "xp_won": "+{x} XP", "again": "Jugar otra vez", "week": "Esta semana · pronósticos de aficionados",
           "you": "Tú", "anon": "Aficionado", "pts": "pts", "premium": "⭐ Premium en YALLA90.app", "premium_on": "Premium activo hasta {d}",
           "premium_off": "Análisis completos, estadísticas avanzadas y más", "site": "🌐 Abrir YALLA90.app", "channel": "📣 Únete a nuestro canal",
           "xp": "XP", "level": "Nivel", "rank_q": "Puesto en quiz", "welcome": "Inteligencia futbolística en Telegram",
           "welcome_sub": "Pronostica, juega el quiz, sube en el ranking y gana Premium gratis.",
           "continue": "Continuar con Telegram", "country": "País", "have_account": "Ya tengo cuenta de YALLA90",
           "email": "Correo", "password": "Contraseña", "link": "Entrar y vincular", "back": "Atrás", "loading": "Cargando…",
           "error": "Algo salió mal. Inténtalo de nuevo.", "open_in_tg": "Abre esta página desde el bot de YALLA90 en Telegram.",
           "no_matches": "No hay partidos en las próximas horas.", "renew": "Acepta los términos actualizados en YALLA90.app para seguir.",
           "kick": "Inicio", "ft": "Final", "ht": "Descanso", "free": "GRATIS", "big": "PARTIDAZO"},
    "fr": {"today": "Aujourd'hui", "quiz": "Quiz", "rank": "Classement", "me": "Profil", "live": "En direct", "upcoming": "Matchs",
           "missions": "Missions du jour", "m_pred": "Pronostique 3 matchs", "m_quiz": "Joue le quiz du jour", "streak": "jours d'affilée",
           "prize": "Les meilleurs pronostiqueurs gagnent Premium", "your_pick": "Ton pronostic", "save": "Enregistrer",
           "confirm": "Impossible de modifier ensuite. Enregistrer {s} ?", "saved": "Enregistré ✓", "closed": "Pronostics fermés pour ce match",
           "community": "Pronostics des fans", "no_picks": "Aucun pronostic — sois le premier", "analysis": "📊 Analyse complète",
           "discussion": "💬 Discussion en direct", "match_page": "📈 Centre du match", "start_quiz": "Lancer le quiz du jour",
           "practice": "Quiz d'entraînement", "q_of": "Question {i} sur {n}", "correct": "Correct !", "wrong": "Réponse : {a}",
           "result": "{c}/{n} bonnes réponses", "xp_won": "+{x} XP", "again": "Rejouer", "week": "Cette semaine · pronostics des fans",
           "you": "Toi", "anon": "Fan", "pts": "pts", "premium": "⭐ Premium sur YALLA90.app", "premium_on": "Premium actif jusqu'au {d}",
           "premium_off": "Analyses complètes, statistiques avancées et plus", "site": "🌐 Ouvrir YALLA90.app", "channel": "📣 Rejoins notre chaîne",
           "xp": "XP", "level": "Niveau", "rank_q": "Rang au quiz", "welcome": "L'intelligence football dans Telegram",
           "welcome_sub": "Pronostique, joue au quiz, grimpe au classement et gagne Premium.",
           "continue": "Continuer avec Telegram", "country": "Pays", "have_account": "J'ai déjà un compte YALLA90",
           "email": "E-mail", "password": "Mot de passe", "link": "Se connecter et lier", "back": "Retour", "loading": "Chargement…",
           "error": "Une erreur s'est produite. Réessaie.", "open_in_tg": "Ouvre cette page depuis le bot YALLA90 dans Telegram.",
           "no_matches": "Aucun match dans les prochaines heures.", "renew": "Accepte les conditions mises à jour sur YALLA90.app.",
           "kick": "Coup d'envoi", "ft": "Fin", "ht": "Mi-temps", "free": "GRATUIT", "big": "CHOC"},
    "de": {"today": "Heute", "quiz": "Quiz", "rank": "Rangliste", "me": "Profil", "live": "Live", "upcoming": "Spiele",
           "missions": "Heutige Aufgaben", "m_pred": "3 Spiele tippen", "m_quiz": "Tagesquiz spielen", "streak": "Tage in Folge",
           "prize": "Die besten Tipper gewinnen Premium gratis", "your_pick": "Dein Tipp", "save": "Tipp speichern",
           "confirm": "Gespeicherte Tipps sind endgültig. {s} speichern?", "saved": "Gespeichert ✓", "closed": "Tipps für dieses Spiel geschlossen",
           "community": "Fan-Tipps", "no_picks": "Noch keine Tipps — sei der Erste", "analysis": "📊 Vollständige Analyse",
           "discussion": "💬 Live-Diskussion", "match_page": "📈 Spielzentrum", "start_quiz": "Tagesquiz starten",
           "practice": "Übungsquiz", "q_of": "Frage {i} von {n}", "correct": "Richtig!", "wrong": "Antwort: {a}",
           "result": "{c}/{n} richtig", "xp_won": "+{x} XP", "again": "Nochmal spielen", "week": "Diese Woche · Fan-Tipps",
           "you": "Du", "anon": "Fan", "pts": "Pkt", "premium": "⭐ Premium auf YALLA90.app", "premium_on": "Premium aktiv bis {d}",
           "premium_off": "Vollständige Analysen, Statistiken und mehr", "site": "🌐 YALLA90.app öffnen", "channel": "📣 Unserem Kanal beitreten",
           "xp": "XP", "level": "Level", "rank_q": "Quiz-Rang", "welcome": "Fußball-Intelligenz in Telegram",
           "welcome_sub": "Ergebnisse tippen, Quiz spielen, aufsteigen — und Premium gratis gewinnen.",
           "continue": "Mit Telegram fortfahren", "country": "Land", "have_account": "Ich habe schon ein YALLA90-Konto",
           "email": "E-Mail", "password": "Passwort", "link": "Anmelden und verknüpfen", "back": "Zurück", "loading": "Lädt…",
           "error": "Etwas ist schiefgelaufen. Bitte erneut versuchen.", "open_in_tg": "Öffne diese Seite über den YALLA90-Bot in Telegram.",
           "no_matches": "Keine Spiele in den nächsten Stunden.", "renew": "Bitte akzeptiere die neuen Bedingungen auf YALLA90.app.",
           "kick": "Anstoß", "ft": "Ende", "ht": "Halbzeit", "free": "GRATIS", "big": "TOPSPIEL"},
    "pt": {"today": "Hoje", "quiz": "Quiz", "rank": "Ranking", "me": "Perfil", "live": "Ao vivo", "upcoming": "Jogos",
           "missions": "Missões de hoje", "m_pred": "Palpite em 3 jogos", "m_quiz": "Jogue o quiz diário", "streak": "dias seguidos",
           "prize": "Os melhores palpiteiros ganham Premium grátis", "your_pick": "Seu palpite", "save": "Salvar palpite",
           "confirm": "Não dá para mudar depois. Salvar {s}?", "saved": "Salvo ✓", "closed": "Palpites encerrados para este jogo",
           "community": "Palpites dos torcedores", "no_picks": "Ainda sem palpites — seja o primeiro", "analysis": "📊 Análise completa",
           "discussion": "💬 Conversa ao vivo", "match_page": "📈 Central do jogo", "start_quiz": "Começar o quiz de hoje",
           "practice": "Quiz de treino", "q_of": "Pergunta {i} de {n}", "correct": "Certo!", "wrong": "Resposta: {a}",
           "result": "{c}/{n} certas", "xp_won": "+{x} XP", "again": "Jogar de novo", "week": "Esta semana · palpites dos torcedores",
           "you": "Você", "anon": "Torcedor", "pts": "pts", "premium": "⭐ Premium no YALLA90.app", "premium_on": "Premium ativo até {d}",
           "premium_off": "Análises completas, estatísticas avançadas e mais", "site": "🌐 Abrir YALLA90.app", "channel": "📣 Entre no nosso canal",
           "xp": "XP", "level": "Nível", "rank_q": "Posição no quiz", "welcome": "Inteligência do futebol no Telegram",
           "welcome_sub": "Dê palpites, jogue o quiz, suba no ranking e ganhe Premium grátis.",
           "continue": "Continuar com o Telegram", "country": "País", "have_account": "Já tenho conta YALLA90",
           "email": "E-mail", "password": "Senha", "link": "Entrar e vincular", "back": "Voltar", "loading": "Carregando…",
           "error": "Algo deu errado. Tente de novo.", "open_in_tg": "Abra esta página pelo bot do YALLA90 no Telegram.",
           "no_matches": "Sem jogos nas próximas horas.", "renew": "Aceite os termos atualizados no YALLA90.app para continuar.",
           "kick": "Início", "ft": "Fim", "ht": "Intervalo", "free": "GRÁTIS", "big": "CLÁSSICO"},
}

HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex"><title>YALLA90</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
:root{--bg:#0a0d0b;--sf:#141a16;--sf2:#1c241f;--line:#26302a;--ink:#f3f7f3;--mute:#93a197;--lime:#c6ff3d;--gold:#f5b301;--red:#e1483c;--green:#2faf62}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}html,body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
body{padding:0 0 calc(74px + env(safe-area-inset-bottom))}button{font:inherit;color:inherit;border:0;background:none;cursor:pointer}
.top{position:sticky;top:0;z-index:5;display:flex;align-items:center;gap:10px;padding:12px 16px;background:linear-gradient(var(--bg) 70%,#0a0d0b00)}
.logo{font-weight:900;font-size:20px;letter-spacing:-.5px}.logo b{color:var(--lime)}.chips{margin-inline-start:auto;display:flex;gap:6px}
.chip{background:var(--sf);border:1px solid var(--line);border-radius:999px;padding:5px 10px;font-size:13px;font-weight:700;white-space:nowrap}
main{padding:0 14px}.card{background:var(--sf);border:1px solid var(--line);border-radius:18px;padding:14px;margin:0 0 12px}
h2{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--mute);margin:18px 4px 8px}
.mis{display:grid;gap:10px}.mi{display:flex;align-items:center;gap:10px}.mi i{font-style:normal;width:26px;height:26px;border-radius:50%;display:grid;place-items:center;background:var(--sf2);font-size:13px}
.mi.ok i{background:var(--lime);color:#0a0d0b;font-weight:900}.mi span{flex:1}.bar{height:6px;border-radius:9px;background:var(--sf2);overflow:hidden}.bar b{display:block;height:100%;background:var(--lime)}
.prize{margin-top:10px;font-size:13px;color:var(--gold);font-weight:700}
.m{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:8px;padding:12px;border-radius:16px;background:var(--sf);border:1px solid var(--line);margin-bottom:8px;width:100%;text-align:start}
.m .t{display:flex;align-items:center;gap:8px;min-width:0}.m .t.a{flex-direction:row-reverse;text-align:end}
.m .t span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:700;font-size:14px}
.cr{width:30px;height:30px;border-radius:50%;background:#fff;display:grid;place-items:center;flex:none;overflow:hidden}.cr img{width:76%;height:76%;object-fit:contain}
.mid{text-align:center;min-width:64px}.mid b{display:block;font-size:17px}.mid small{color:var(--mute);font-size:11.5px}
.lv{color:var(--red);font-weight:800}.tag{display:inline-block;font-size:10px;font-weight:900;padding:1px 6px;border-radius:6px;margin-top:2px}
.tag.f{background:#c6ff3d22;color:var(--lime)}.tag.b{background:#f5b30122;color:var(--gold)}
.lg{grid-column:1/-1;font-size:11.5px;color:var(--mute);margin-bottom:-2px}
.btn{display:block;width:100%;padding:14px;border-radius:14px;background:var(--lime);color:#0a0d0b;font-weight:800;font-size:15.5px;text-align:center;margin-top:10px}
.btn.g{background:var(--sf2);color:var(--ink);border:1px solid var(--line)}.btn.gold{background:var(--gold)}.btn:disabled{opacity:.5}
.nav{position:fixed;inset:auto 0 0 0;display:grid;grid-template-columns:repeat(4,1fr);background:#0d110edd;backdrop-filter:blur(14px);border-top:1px solid var(--line);padding:6px 6px calc(6px + env(safe-area-inset-bottom));z-index:9}
.nav button{display:grid;justify-items:center;gap:2px;padding:6px;font-size:11.5px;color:var(--mute);font-weight:700}.nav button svg{width:23px;height:23px}
.nav button[aria-current]{color:var(--lime)}
.sheet{position:fixed;inset:0;background:var(--bg);z-index:20;overflow:auto;padding:16px 16px 40px;display:none}.sheet.on{display:block}
.hero{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;text-align:center;gap:6px;margin:8px 0 14px}
.hero .cr{width:64px;height:64px;margin:0 auto 6px}.hero b{font-size:15px}.hero .sc{font-size:34px;font-weight:900}
.step{display:flex;justify-content:center;align-items:center;gap:18px;margin:6px 0}.step div{display:grid;gap:6px;justify-items:center}
.step button{width:46px;height:38px;border-radius:12px;background:var(--sf2);border:1px solid var(--line);font-size:18px;font-weight:900}
.step output{font-size:40px;font-weight:900;color:var(--lime);min-width:40px;text-align:center}.colon{font-size:30px;color:var(--mute)}
.pct{display:flex;gap:4px;margin:10px 0 4px}.pct b{height:8px;border-radius:9px}.pl{display:flex;justify-content:space-between;font-size:12.5px;color:var(--mute)}
.opt{display:block;width:100%;text-align:start;padding:14px;border-radius:14px;background:var(--sf2);border:1px solid var(--line);margin-top:8px;font-weight:700}
.opt.ok{background:#2faf6233;border-color:var(--green)}.opt.no{background:#e1483c33;border-color:var(--red)}
.qh{display:flex;justify-content:space-between;color:var(--mute);font-size:13px}.qt{font-size:19px;font-weight:800;margin:12px 0}
.timer{height:6px;border-radius:9px;background:var(--sf2);overflow:hidden;margin-top:8px}.timer b{display:block;height:100%;background:var(--lime);transition:width .25s linear}
.row{display:flex;align-items:center;gap:10px;padding:10px 4px;border-bottom:1px solid var(--line)}.row:last-child{border:0}
.row .n{width:26px;text-align:center;color:var(--mute);font-weight:800}.row .p{margin-inline-start:auto;font-weight:900}.row.me{background:#c6ff3d14;border-radius:12px}
.av{width:30px;height:30px;border-radius:50%;background:var(--sf2);display:grid;place-items:center;font-weight:900;color:var(--lime);overflow:hidden}.av img{width:100%;height:100%;object-fit:cover}
.kv{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;text-align:center}.kv div{background:var(--sf2);border-radius:14px;padding:10px 4px}.kv b{display:block;font-size:19px}.kv small{color:var(--mute);font-size:11.5px}
.muted{color:var(--mute)}.center{text-align:center}.err{color:#ff8a80;margin-top:8px;font-size:13.5px}
input,select{width:100%;padding:13px;border-radius:12px;border:1px solid var(--line);background:var(--sf2);color:var(--ink);font:inherit;margin-top:6px}
label.ck{display:flex;gap:10px;align-items:flex-start;margin-top:12px;font-size:14px}label.ck input{width:22px;height:22px;margin:2px 0 0;flex:none;accent-color:var(--lime)}
a{color:var(--lime)}.big{font-size:24px;font-weight:900;margin:24px 0 6px}
</style></head><body>
<div class="top"><div class="logo">YALLA<b>90</b></div><div class="chips" id="chips"></div></div>
<main id="view"><p class="center muted" style="margin-top:40vh" id="boot">…</p></main>
<div class="sheet" id="sheet"></div>
<nav class="nav" id="nav" hidden></nav>
<script>
const T=__T__;
const tg=window.Telegram&&Telegram.WebApp;const O=location.origin;
const user=tg&&tg.initDataUnsafe&&tg.initDataUnsafe.user;
let lc=String((user&&user.language_code)||navigator.language||'en').split('-')[0].toLowerCase();if(lc==='ckb')lc='ku';
const L=T[lc]||T.en, lang=T[lc]?lc:'en', apiLang=['en','ar','ku','fa','tr','es','fr','de','pt','id','hi','it','nl','ja','ko','pl','sv','vi','th','no'].includes(lc)?lc:'en';
if(['ar','ku','fa'].includes(lang))document.documentElement.dir='rtl';document.documentElement.lang=lang==='ku'?'ckb':lang;
const $=s=>document.querySelector(s);const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const f=(s,o)=>String(s).replace(/\\{(\\w+)\\}/g,(_,k)=>o[k]);
let TOK=null,ME=null,HAND=null,TAB='today',DATA=[];
function beacon(k){try{navigator.sendBeacon('/api/m',new Blob([JSON.stringify({k:'tg_app',s:k})],{type:'application/json'}))}catch(e){}}
async function api(p,o={}){const h={'Content-Type':'application/json'};if(TOK)h.Authorization='Bearer '+TOK;
  const r=await fetch(p,Object.assign({headers:h},o));let j=null;try{j=await r.json()}catch(e){}
  if(!r.ok){const e=new Error((j&&j.detail)||r.status);e.status=r.status;throw e}return j}
function haptic(t){try{tg.HapticFeedback.notificationOccurred(t)}catch(e){}}
function crest(u,n){return '<span class="cr">'+(u?'<img loading="lazy" src="'+esc(u)+'" alt="">':'<b style="color:#0a0d0b;font-size:11px">'+esc((n||'?').slice(0,3))+'</b>')+'</span>'}
function hhmm(iso){try{return new Date(iso).toLocaleTimeString(lang==='ku'?'ckb':lang,{hour:'2-digit',minute:'2-digit'})}catch(e){return ''}}
function dayname(iso){try{return new Date(iso).toLocaleDateString(lang==='ku'?'ckb':lang,{weekday:'short',day:'numeric',month:'short'})}catch(e){return ''}}
const LIVE=s=>s&&!['NS','TBD','FT','AET','PEN','PST','CANC'].includes(s);
/* ---------- hand-off: deep pages open in the phone's browser, already signed in ---------- */
async function refreshHand(){try{const r=await api('/api/tg/handoff',{method:'POST',body:'{}'});HAND={code:r.code,at:Date.now()}}catch(e){HAND=null}}
function openSite(path){const ok=HAND&&Date.now()-HAND.at<150000;const u=ok?O+'/go/'+HAND.code+'?to='+encodeURIComponent(path):O+path+(path.includes('?')?'&':'?')+'utm_source=telegram&utm_medium=miniapp';
  HAND=null;beacon('out');try{tg.openLink(u)}catch(e){location.href=u}setTimeout(refreshHand,400)}
/* ---------- sign-in ---------- */
async function start(){
  if(!tg||!tg.initData){$('#view').innerHTML='<div class="card center" style="margin-top:30vh"><p>'+esc(L.open_in_tg)+'</p><a href="/">YALLA90.app</a></div>';return}
  tg.ready();tg.expand();try{tg.setHeaderColor('#0a0d0b');tg.setBackgroundColor('#0a0d0b')}catch(e){}
  $('#boot').textContent=L.loading;
  try{const r=await api('/api/tg/auth',{method:'POST',body:JSON.stringify({initData:tg.initData})});
    if(r.need==='consent')return welcome(r);signedIn(r)}catch(e){$('#view').innerHTML='<p class="err center" style="margin-top:30vh">'+esc(L.error)+'</p>'}}
async function welcome(r){
  let pol=null,cc=null;try{pol=await api('/api/legal/policies?lang='+apiLang)}catch(e){}
  if(r.country_required){try{cc=await api('/api/account/countries')}catch(e){}}
  const link=k=>pol&&pol.links&&pol.links[k]?'<a href="#" data-out="'+esc(pol.links[k][0])+'">'+esc(pol.links[k][1])+'</a>':k;
  const text=pol?esc(pol.register).replace('{terms}',link('terms')).replace('{privacy}',link('privacy')).replace('{refunds}',link('refunds')):'';
  let sel='';if(cc&&cc.codes){const sug=r.suggested||'';sel='<label class="muted" style="display:block;margin-top:14px">'+esc(L.country)+'<select id="cty">'+
    (()=>{const nm=(cc.names&&(cc.names[lang]||cc.names.en))||{};return cc.codes.slice().filter(c=>nm[c]||c===sug).sort((a,b)=>String(nm[a]||a).localeCompare(String(nm[b]||b))).map(c=>'<option value="'+c+'"'+(c===sug?' selected':'')+'>'+esc(nm[c]||c)+'</option>').join('')})()+'</select></label>'}
  $('#view').innerHTML='<div style="padding-top:8vh"><div class="big">'+esc(L.welcome)+'</div><p class="muted">'+esc(L.welcome_sub)+'</p>'+
    '<div class="card">'+sel+'<label class="ck"><input type="checkbox" id="ok"><span>'+text+'</span></label>'+
    '<button class="btn" id="go" disabled>'+esc(L.continue)+'</button><p class="err" id="er"></p></div>'+
    '<button class="btn g" id="have">'+esc(L.have_account)+'</button></div>';
  document.querySelectorAll('[data-out]').forEach(a=>a.onclick=e=>{e.preventDefault();try{tg.openLink(O+a.dataset.out)}catch(_){}});
  $('#ok').onchange=()=>$('#go').disabled=!$('#ok').checked;
  $('#go').onclick=async()=>{$('#go').disabled=true;try{const body={initData:tg.initData,consent:{accepted:true,version:pol&&pol.version,language:apiLang}};
      if($('#cty'))body.country=$('#cty').value;signedIn(await api('/api/tg/auth',{method:'POST',body:JSON.stringify(body)}))}
    catch(e){$('#er').textContent=L.error;$('#go').disabled=false}};
  $('#have').onclick=linkForm}
function linkForm(){
  $('#view').innerHTML='<div style="padding-top:8vh"><div class="big">YALLA90</div><div class="card"><input id="em" type="email" autocomplete="email" placeholder="'+esc(L.email)+'">'+
    '<input id="pw" type="password" autocomplete="current-password" placeholder="'+esc(L.password)+'"><button class="btn" id="go">'+esc(L.link)+'</button><p class="err" id="er"></p></div>'+
    '<button class="btn g" id="bk">'+esc(L.back)+'</button></div>';
  $('#bk').onclick=start;
  $('#go').onclick=async()=>{$('#go').disabled=true;try{signedIn(await api('/api/tg/link',{method:'POST',body:JSON.stringify({initData:tg.initData,email:$('#em').value,password:$('#pw').value})}))}
    catch(e){$('#er').textContent=e.message==='wrong email or password'?e.message:L.error;$('#go').disabled=false}}}
async function signedIn(r){TOK=r.token;try{localStorage.setItem('kp_tok',TOK)}catch(e){}
  $('#nav').hidden=false;nav();refreshHand();setInterval(refreshHand,140000);await loadMe();show(TAB)}
async function loadMe(){try{ME=await api('/api/tg/me')}catch(e){ME=null}chips()}
function chips(){if(!ME){$('#chips').innerHTML='';return}const q=ME.quiz||{};
  $('#chips').innerHTML=(q.streak?'<span class="chip">🔥 '+q.streak+'</span>':'')+'<span class="chip">⚡ '+(q.xp??'—')+' XP</span>'+(ME.premium?'<span class="chip" style="color:var(--gold)">⭐</span>':'')}
/* ---------- navigation ---------- */
const ICON={today:'<path d="M3 10.5 12 3l9 7.5V21H3z"/>',quiz:'<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 .9-1 1.7M12 17h.01"/>',
  rank:'<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0zM17 6h3a3 3 0 0 1-3 4M7 6H4a3 3 0 0 0 3 4"/>',me:'<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>'};
function nav(){$('#nav').innerHTML=['today','quiz','rank','me'].map(k=>'<button data-t="'+k+'"'+(k===TAB?' aria-current="page"':'')+'><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'+ICON[k]+'</svg>'+esc(L[k])+'</button>').join('');
  document.querySelectorAll('#nav button').forEach(b=>b.onclick=()=>show(b.dataset.t))}
function show(t){TAB=t;nav();window.scrollTo(0,0);beacon('tab_'+t);({today:today,quiz:quiz,rank:rank,me:profile})[t]()}
/* ---------- today ---------- */
async function today(){
  const v=$('#view');const p=ME?ME.picks_today||0:0, qd=ME&&ME.quiz_today;
  const mis='<div class="card"><div style="font-weight:800;margin-bottom:10px">🎯 '+esc(L.missions)+'</div><div class="mis">'+
    '<div class="mi'+(p>=3?' ok':'')+'"><i>'+(p>=3?'✓':Math.min(p,3)+'/3')+'</i><span>'+esc(L.m_pred)+'</span></div>'+
    '<div class="mi'+(qd?' ok':'')+'"><i>'+(qd?'✓':'0/1')+'</i><span>'+esc(L.m_quiz)+'</span></div>'+
    '<div class="bar"><b style="width:'+Math.round((Math.min(p,3)+(qd?1:0))*25)+'%"></b></div></div><div class="prize">🏆 '+esc(L.prize)+'</div></div>';
  v.innerHTML=mis+(ME&&ME.legal_renewal?'<div class="card err">'+esc(L.renew)+'</div>':'')+'<p class="muted center">'+esc(L.loading)+'</p>';
  try{DATA=(await api('/api/tg/today?lang='+apiLang)).matches||[]}catch(e){DATA=[]}
  const live=DATA.filter(m=>LIVE(m.st)),rest=DATA.filter(m=>!LIVE(m.st));
  let h=mis;if(live.length)h+='<h2>🔴 '+esc(L.live)+'</h2>'+live.map(row).join('');
  let day='';h+='<h2>'+esc(L.upcoming)+'</h2>';
  for(const m of rest){const d=dayname(m.kickoff);if(d!==day){day=d;h+='<p class="muted" style="margin:10px 4px 6px;font-size:12.5px">'+esc(d)+'</p>'}h+=row(m)}
  if(!DATA.length)h+='<div class="card muted center">'+esc(L.no_matches)+'</div>';
  v.innerHTML=h;v.querySelectorAll('[data-m]').forEach(b=>b.onclick=()=>openMatch(DATA.find(x=>x.id===b.dataset.m)))}
function mid(m){if(LIVE(m.st))return '<b>'+(m.hg??'—')+' – '+(m.ag??'—')+'</b><small class="lv">'+(m.st==='HT'?esc(L.ht):(m.el?m.el+"'":'LIVE'))+'</small>';
  if(['FT','AET','PEN'].includes(m.st))return '<b>'+(m.hg??'—')+' – '+(m.ag??'—')+'</b><small>'+esc(L.ft)+'</small>';
  return '<b>'+hhmm(m.kickoff)+'</b>'+(m.free?'<span class="tag f">'+esc(L.free)+'</span>':m.big?'<span class="tag b">'+esc(L.big)+'</span>':'')}
function row(m){return '<button class="m" data-m="'+esc(m.id)+'"><span class="lg">'+esc(m.league)+'</span><span class="t">'+crest(m.hl,m.home)+'<span>'+esc(m.home)+'</span></span><span class="mid">'+mid(m)+'</span><span class="t a">'+crest(m.al,m.away)+'<span>'+esc(m.away)+'</span></span></button>'}
/* ---------- match sheet: fan prediction + community + deep links ---------- */
function closeSheet(){$('#sheet').classList.remove('on');try{tg.BackButton.hide()}catch(e){}document.body.style.overflow=''}
async function openMatch(m){if(!m)return;beacon('match');const s=$('#sheet');s.classList.add('on');document.body.style.overflow='hidden';
  try{tg.BackButton.show();tg.BackButton.onClick(closeSheet)}catch(e){}
  s.innerHTML='<p class="muted center" style="font-size:12.5px">'+esc(m.league)+'</p><div class="hero"><div>'+crest(m.hl,m.home)+'<b>'+esc(m.home)+'</b></div><div class="sc">'+
    (LIVE(m.st)||['FT','AET','PEN'].includes(m.st)?(m.hg??'—')+'–'+(m.ag??'—'):'<span style="font-size:20px">'+hhmm(m.kickoff)+'</span>')+'</div><div>'+crest(m.al,m.away)+'<b>'+esc(m.away)+'</b></div></div>'+
    '<div class="card" id="pk"><p class="muted center">'+esc(L.loading)+'</p></div>'+
    (m.analysis?'<button class="btn" id="an">'+esc(L.analysis)+'</button>':'')+'<button class="btn g" id="dc">'+esc(L.discussion)+'</button>'+
    '<button class="btn g" id="x">'+esc(L.back)+'</button>';
  $('#x').onclick=closeSheet;$('#dc').onclick=()=>openSite('/match/'+m.id);if($('#an'))$('#an').onclick=()=>openSite('/analysis/match/'+m.id);
  let c=null;try{c=await api('/api/community/fan/'+encodeURIComponent(m.id)+'/community')}catch(e){}
  const pk=$('#pk');let h='';
  if(c&&c.mine){h+='<p class="center"><b>'+esc(L.your_pick)+': '+c.mine.home+' – '+c.mine.away+'</b> ✓</p>'}
  else if(c&&c.window==='open'){h+='<p class="center muted" style="margin:0 0 6px">'+esc(L.your_pick)+'</p><div class="step"><div><button data-s="h" data-d="1">＋</button><output id="h">0</output><button data-s="h" data-d="-1">－</button></div><span class="colon">:</span><div><button data-s="a" data-d="1">＋</button><output id="a">0</output><button data-s="a" data-d="-1">－</button></div></div><button class="btn" id="sv">'+esc(L.save)+'</button><p class="err" id="er"></p>'}
  else h+='<p class="center muted">'+esc(L.closed)+'</p>';
  h+='<div style="margin-top:14px;font-weight:800">'+esc(L.community)+'</div>';
  if(c&&c.total){const P=c.percent;h+='<div class="pct"><b style="flex:'+(P.home||0)+';background:#3d7bd9"></b><b style="flex:'+(P.draw||0)+';background:#777"></b><b style="flex:'+(P.away||0)+';background:var(--lime)"></b></div>'+
    '<div class="pl"><span>'+esc(m.home)+' '+Math.round(P.home||0)+'%</span><span>X '+Math.round(P.draw||0)+'%</span><span>'+esc(m.away)+' '+Math.round(P.away||0)+'%</span></div><p class="muted" style="font-size:12px">'+c.total+' · '+esc(L.community)+'</p>'}
  else h+='<p class="muted">'+esc(L.no_picks)+'</p>';
  pk.innerHTML=h;
  pk.querySelectorAll('[data-s]').forEach(b=>b.onclick=()=>{const o=$('#'+b.dataset.s);o.textContent=Math.max(0,Math.min(15,+o.textContent+(+b.dataset.d)));try{tg.HapticFeedback.selectionChanged()}catch(e){}});
  if($('#sv'))$('#sv').onclick=()=>{const H=+$('#h').textContent,A=+$('#a').textContent,msg=f(L.confirm,{s:m.home+' '+H+' – '+A+' '+m.away});
    const go=async ok=>{if(!ok)return;$('#sv').disabled=true;try{await api('/api/community/fan/'+encodeURIComponent(m.id),{method:'POST',body:JSON.stringify({kind:'score',home:H,away:A,confirmed:true})});
        haptic('success');beacon('pick');await loadMe();openMatch(m)}catch(e){haptic('error');$('#er').textContent=e.message==='legal_renewal_required'?L.renew:L.error;$('#sv').disabled=false}};
    try{tg.showConfirm(msg,go)}catch(e){go(confirm(msg))}}}
/* ---------- quiz ---------- */
let QZ=null,QT=null;
function quiz(){const v=$('#view');const done=ME&&ME.quiz_today;
  v.innerHTML='<div class="card center" style="margin-top:10px"><div style="font-size:44px">🧠</div><div class="big" style="margin-top:4px">'+esc(L.quiz)+'</div>'+
    (ME&&ME.quiz?'<div class="kv" style="margin:12px 0"><div><b>'+(ME.quiz.xp??'—')+'</b><small>'+esc(L.xp)+'</small></div><div><b>'+(ME.quiz.level??'—')+'</b><small>'+esc(L.level)+'</small></div><div><b>🔥 '+(ME.quiz.streak??0)+'</b><small>'+esc(L.streak)+'</small></div></div>':'')+
    '<button class="btn" id="qs">'+esc(done?L.practice:L.start_quiz)+'</button></div>';
  $('#qs').onclick=()=>qStart(done?'classic':'daily')}
async function qStart(mode){beacon('quiz');try{QZ=await api('/api/quiz/start',{method:'POST',body:JSON.stringify({mode,lang:apiLang})})}
  catch(e){if(mode==='daily')return qStart('classic');$('#view').innerHTML='<p class="err">'+esc(L.error)+'</p>';return}qShow()}
function qShow(){clearInterval(QT);const q=QZ,v=$('#view');let left=q.left;
  v.innerHTML='<div class="card" style="margin-top:10px"><div class="qh"><span>'+esc(f(L.q_of,{i:q.i+1,n:q.n}))+'</span><span id="tl">'+Math.ceil(left)+'s</span></div><div class="timer"><b id="tb" style="width:'+(left/q.seconds*100)+'%"></b></div>'+
    '<div class="qt">'+esc(q.text)+'</div>'+q.options.map((o,i)=>'<button class="opt" data-i="'+i+'">'+esc(o)+'</button>').join('')+'<p class="muted" id="fb"></p></div>';
  QT=setInterval(()=>{left-=.25;if(left<=0){left=0;clearInterval(QT);qAnswer(-1)}const tl=$('#tl'),tb=$('#tb');if(tl)tl.textContent=Math.ceil(left)+'s';if(tb)tb.style.width=(left/q.seconds*100)+'%'},250);
  v.querySelectorAll('.opt').forEach(b=>b.onclick=()=>qAnswer(+b.dataset.i))}
async function qAnswer(i){clearInterval(QT);const v=$('#view');v.querySelectorAll('.opt').forEach(b=>b.disabled=true);let r;
  try{r=await api('/api/quiz/answer',{method:'POST',body:JSON.stringify({sid:QZ.sid,i:QZ.i,choice:i,lang:apiLang})})}catch(e){$('#fb').textContent=L.error;return}
  const bs=v.querySelectorAll('.opt');if(bs[r.answer])bs[r.answer].classList.add('ok');if(i>=0&&i!==r.answer&&bs[i])bs[i].classList.add('no');
  haptic(r.correct?'success':'error');$('#fb').textContent=r.correct?L.correct:f(L.wrong,{a:r.answer_text});
  setTimeout(async()=>{if(r.result)return qDone(r.result);try{QZ=await api('/api/quiz/question',{method:'POST',body:JSON.stringify({sid:QZ.sid,lang:apiLang})});qShow()}catch(e){$('#fb').textContent=L.error}},1100)}
async function qDone(res){await loadMe();$('#view').innerHTML='<div class="card center" style="margin-top:10px"><div style="font-size:44px">'+(res.correct>=7?'🏆':'⚽')+'</div><div class="big">'+esc(f(L.result,{c:res.correct,n:res.total}))+'</div>'+
  (res.xp?'<p style="color:var(--lime);font-weight:900;font-size:20px">'+esc(f(L.xp_won,{x:res.xp}))+'</p>':'')+(res.streak?'<p>🔥 '+res.streak+' '+esc(L.streak)+'</p>':'')+
  '<button class="btn" id="ag">'+esc(L.again)+'</button><button class="btn g" id="hm">'+esc(L.today)+'</button></div>';
  $('#ag').onclick=()=>qStart('classic');$('#hm').onclick=()=>show('today')}
/* ---------- ranking ---------- */
async function rank(){const v=$('#view');v.innerHTML='<p class="muted center">'+esc(L.loading)+'</p>';let r=null;
  try{r=await api('/api/community/fan-rank/week')}catch(e){}
  const rows=(r&&r.rankings)||[];const top=rows.filter(x=>x.position<=20||x.is_me);
  v.innerHTML='<h2>🏆 '+esc(L.week)+'</h2><div class="card">'+(top.length?top.map(x=>'<div class="row'+(x.is_me?' me':'')+'"><span class="n">'+(x.position<=3?['🥇','🥈','🥉'][x.position-1]:x.position)+'</span><span class="av">'+
    (x.avatar&&/^https?:|^\\//.test(x.avatar)?'<img src="'+esc(x.avatar)+'" alt="">':esc(((x.name||L.anon)[0]||'?').toUpperCase()))+'</span><span>'+esc(x.is_me?L.you:(x.name||L.anon))+'</span><span class="p">'+x.points+' '+esc(L.pts)+'</span></div>').join(''):'<p class="muted center">—</p>')+
    '</div><div class="prize center">🏆 '+esc(L.prize)+'</div>'}
/* ---------- profile ---------- */
function profile(){const v=$('#view');const q=(ME&&ME.quiz)||{};
  v.innerHTML='<div class="card center" style="margin-top:10px"><div class="av" style="width:64px;height:64px;margin:0 auto 8px;font-size:26px">'+esc(((user&&user.first_name)||'Y')[0])+'</div><b>'+esc((user&&user.first_name)||'')+'</b>'+
    '<div class="kv" style="margin-top:12px"><div><b>'+(q.xp??'—')+'</b><small>'+esc(L.xp)+'</small></div><div><b>'+(q.level??'—')+'</b><small>'+esc(L.level)+'</small></div><div><b>'+(q.rank?'#'+q.rank:'—')+'</b><small>'+esc(L.rank_q)+'</small></div></div></div>'+
    '<div class="card"><b>⭐ Premium</b><p class="muted" style="margin:4px 0 0">'+esc(ME&&ME.premium?f(L.premium_on,{d:String(ME.until||'').slice(0,10)}):L.premium_off)+'</p><button class="btn gold" id="pr">'+esc(L.premium)+'</button></div>'+
    '<button class="btn g" id="st">'+esc(L.site)+'</button><button class="btn g" id="ch">'+esc(L.channel)+'</button>';
  $('#pr').onclick=()=>{beacon('premium');openSite('/#premium')};$('#st').onclick=()=>openSite('/');
  $('#ch').onclick=()=>{beacon('channel');try{tg.openTelegramLink('https://t.me/YALLA90Global')}catch(e){}}}
start();
</script></body></html>""".replace("__T__", json.dumps(T, ensure_ascii=False))
