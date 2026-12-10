"""Match Center stat and lineup labels in supported site languages."""
WORDS = {
    "en": "Wins|Draws|Losses|Both teams score|Over 1.5|Over 2.5|Under 2.5|Clean sheets|Scored|Conceded|Substitutes|Coach|Official lineups are not yet available|Played|Points|Goal difference",
    "ar": "فوز|تعادل|خسارة|يسجل الفريقان|أكثر من 1.5|أكثر من 2.5|أقل من 2.5|شباك نظيفة|سجل|استقبل|البدلاء|المدرب|التشكيلات الرسمية غير متاحة بعد|لعب|النقاط|فارق الأهداف",
    "ku": "بردنەوە|یەکسان|دۆڕان|هەردوو تیم گۆڵ دەکەن|زیاتر لە ١٫٥|زیاتر لە ٢٫٥|کەمتر لە ٢٫٥|گۆڵی لێ نەکراوە|گۆڵی کردووە|گۆڵی لێ کراوە|یەدەگەکان|ڕاهێنەر|پێکهاتە فەرمییەکان هێشتا بەردەست نین|یاری|خاڵ|جیاوازی گۆڵ",
    "es": "Victorias|Empates|Derrotas|Marcan ambos|Más de 1,5|Más de 2,5|Menos de 2,5|Porterías a cero|Marcó|Encajó|Suplentes|Entrenador|Las alineaciones oficiales aún no están disponibles|Jugados|Puntos|Diferencia de goles",
    "pt": "Vitórias|Empates|Derrotas|Ambas marcam|Mais de 1,5|Mais de 2,5|Menos de 2,5|Sem sofrer golos|Marcou|Sofreu|Suplentes|Treinador|Os onzes oficiais ainda não estão disponíveis|Jogos|Pontos|Diferença de golos",
    "fr": "Victoires|Nuls|Défaites|Les deux équipes marquent|Plus de 1,5|Plus de 2,5|Moins de 2,5|Sans but encaissé|A marqué|A encaissé|Remplaçants|Entraîneur|Les compositions officielles sont encore indisponibles|Joués|Points|Différence de buts",
    "tr": "Galibiyet|Beraberlik|Mağlubiyet|Karşılıklı gol|1,5 üstü|2,5 üstü|2,5 altı|Gol yemedi|Gol attı|Gol yedi|Yedekler|Teknik direktör|Resmî kadrolar henüz açıklanmadı|Maç|Puan|Averaj",
    "fa": "برد|مساوی|باخت|گل‌زنی هر دو تیم|بیش از ۱٫۵|بیش از ۲٫۵|کمتر از ۲٫۵|کلین‌شیت|گل زده|گل خورده|بازیکنان ذخیره|مربی|ترکیب‌های رسمی هنوز در دسترس نیستند|بازی|امتیاز|تفاضل گل",
    "id": "Menang|Seri|Kalah|Kedua tim mencetak gol|Lebih dari 1,5|Lebih dari 2,5|Kurang dari 2,5|Tanpa kebobolan|Mencetak gol|Kebobolan|Pemain cadangan|Pelatih|Susunan resmi belum tersedia|Main|Poin|Selisih gol",
    "hi": "जीत|ड्रॉ|हार|दोनों टीमें गोल करें|1.5 से अधिक|2.5 से अधिक|2.5 से कम|क्लीन शीट|गोल किया|गोल खाया|स्थानापन्न खिलाड़ी|कोच|आधिकारिक टीम संयोजन अभी उपलब्ध नहीं हैं|खेले|अंक|गोल अंतर",
}
