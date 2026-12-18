const challengeCopy={"en": ["⚔️ Challenge a friend", "I predicted {p} for {m}. Can you beat me? 🎯", "Link copied"], "ar": ["⚔️ تحدَّ صديقًا", "توقعت {p} في مباراة {m}. هل تستطيع التفوق علي؟ 🎯", "تم نسخ الرابط"], "ku": ["⚔️ هاوڕێیەک بانگ بکە بۆ ڕکابەری", "من پێشبینیم کرد {p} بۆ {m}. دەتوانیت لێم ببەیتەوە؟ 🎯", "لینکەکە کۆپی کرا"], "es": ["⚔️ Reta a un amigo", "Pronostiqué {p} en {m}. ¿Puedes superarme? 🎯", "Enlace copiado"], "pt": ["⚔️ Desafie um amigo", "Eu palpitei {p} em {m}. Consegue me superar? 🎯", "Link copiado"], "fr": ["⚔️ Défie un ami", "J'ai pronostiqué {p} pour {m}. Tu peux faire mieux ? 🎯", "Lien copié"], "tr": ["⚔️ Bir arkadaşına meydan oku", "{m} için {p} tahmin ettim. Beni geçebilir misin? 🎯", "Bağlantı kopyalandı"], "fa": ["⚔️ دوستت را به چالش بکش", "من برای {m} پیش‌بینی کردم {p}. می‌توانی از من بهتر باشی؟ 🎯", "لینک کپی شد"], "id": ["⚔️ Tantang teman", "Aku memprediksi {p} untuk {m}. Bisa mengalahkanku? 🎯", "Tautan disalin"], "hi": ["⚔️ दोस्त को चुनौती दो", "मैंने {m} के लिए {p} की भविष्यवाणी की। क्या तुम मुझे हरा सकते हो? 🎯", "लिंक कॉपी हो गया"], "de": ["⚔️ Fordere einen Freund heraus", "Ich tippe {p} bei {m}. Kannst du mich schlagen? 🎯", "Link kopiert"], "it": ["⚔️ Sfida un amico", "Ho pronosticato {p} per {m}. Riesci a battermi? 🎯", "Link copiato"], "nl": ["⚔️ Daag een vriend uit", "Ik voorspelde {p} voor {m}. Kun jij me verslaan? 🎯", "Link gekopieerd"], "ja": ["⚔️ 友だちに挑戦", "{m}で{p}と予想しました。勝てるかな？🎯", "リンクをコピーしました"], "ko": ["⚔️ 친구에게 도전하기", "{m} 경기를 {p}(으)로 예측했어요. 이길 수 있나요? 🎯", "링크를 복사했어요"], "pl": ["⚔️ Wyzwij znajomego", "Obstawiłem {p} w meczu {m}. Pokonasz mnie? 🎯", "Link skopiowany"], "sv": ["⚔️ Utmana en vän", "Jag tippade {p} i {m}. Kan du slå mig? 🎯", "Länken kopierad"], "vi": ["⚔️ Thách đấu bạn bè", "Mình dự đoán {p} cho trận {m}. Bạn có thắng được mình không? 🎯", "Đã sao chép liên kết"], "th": ["⚔️ ท้าเพื่อน", "ฉันทาย {p} ในเกม {m} คุณจะชนะฉันได้ไหม? 🎯", "คัดลอกลิงก์แล้ว"], "no": ["⚔️ Utfordre en venn", "Jeg tippet {p} i {m}. Klarer du å slå meg? 🎯", "Lenken er kopiert"]};
const profileCopy={"en": {"labels": ["Profile settings", "Username", "Avatar color", "Share public profile", "Show notifications", "Share country on public profile", "Save profile", "Profile saved", "Prediction history", "Pending", "Points", "Favorites", "Club IDs", "Competition IDs", "Share aggregate profile", "Save preferences", "Preferences saved", "Download achievement card", "Personalized fixtures", "Notification Center", "Fixture", "Level", "Settled", "No badges yet", "Pitch green", "Lime", "Gold", "Blue"], "levels": ["Beginner", "Bronze Fan", "Silver Fan", "Gold Fan", "Platinum Fan", "Elite Analyst", "Football Legend"], "badges": ["First Prediction", "Exact Master", "Century Club", "Hat-Trick", "Football Expert", "Legend", "Veteran", "Weekly King", "Monthly King"]}, "ar": {"labels": ["إعدادات الملف", "اسم المستخدم", "لون الصورة الرمزية", "مشاركة الملف العام", "عرض الإشعارات", "عرض البلد في الملف العام", "حفظ الملف", "تم حفظ الملف", "سجل التوقعات", "قيد الانتظار", "نقاط", "المفضلة", "معرّفات الأندية", "معرّفات البطولات", "مشاركة الإحصاءات المجمّعة", "حفظ التفضيلات", "تم حفظ التفضيلات", "تنزيل بطاقة الإنجاز", "مباريات مخصصة", "مركز الإشعارات", "المباراة", "المستوى", "تمت تسويتها", "لا توجد شارات بعد", "أخضر الملعب", "ليموني", "ذهبي", "أزرق"], "levels": ["مبتدئ", "مشجع برونزي", "مشجع فضي", "مشجع ذهبي", "مشجع بلاتيني", "محلل نخبة", "أسطورة كرة القدم"], "badges": ["أول توقع", "خبير النتائج الدقيقة", "نادي المئة", "ثلاثية", "خبير كرة القدم", "أسطورة", "مخضرم", "بطل الأسبوع", "بطل الشهر"]}, "ku": {"labels": ["ڕێکخستنەکانی پرۆفایل", "ناوی بەکارهێنەر", "ڕەنگی وێنۆچکە", "هاوبەشکردنی پرۆفایلی گشتی", "پیشاندانی ئاگادارکردنەوەکان", "پیشاندانی وڵات لە پرۆفایلی گشتی", "پاشەکەوتکردنی پرۆفایل", "پرۆفایل پاشەکەوت کرا", "مێژووی پێشبینییەکان", "چاوەڕوان", "خاڵ", "دڵخوازەکان", "ناسێنەری یانەکان", "ناسێنەری پاڵەوانێتییەکان", "هاوبەشکردنی ئاماری گشتی", "پاشەکەوتکردنی هەڵبژاردەکان", "هەڵبژاردەکان پاشەکەوت کران", "داگرتنی کارتی دەستکەوت", "یارییە تایبەتەکان", "ناوەندی ئاگادارکردنەوە", "یاری", "ئاست", "یەکلایی کراوە", "هێشتا هیچ نیشانێک نییە", "سەوزی یاریگا", "سەوزی ڕوون", "زێڕی", "شین"], "levels": ["دەستپێکەر", "هاندەری برۆنزی", "هاندەری زیوی", "هاندەری زێڕی", "هاندەری پلاتینی", "شیکەرەوەی نایاب", "ئەفسانەی تۆپی پێ"], "badges": ["یەکەم پێشبینی", "مامۆستای ئەنجامی ورد", "یانەی سەد", "هاتریک", "شارەزای تۆپی پێ", "ئەفسانە", "کۆنەکار", "پاڵەوانی هەفتە", "پاڵەوانی مانگ"]}, "fa": {"labels": ["تنظیمات نمایه", "نام کاربری", "رنگ آواتار", "اشتراک نمایه عمومی", "نمایش اعلان‌ها", "نمایش کشور در نمایه عمومی", "ذخیره نمایه", "نمایه ذخیره شد", "تاریخچه پیش‌بینی", "در انتظار", "امتیاز", "علاقه‌مندی‌ها", "شناسه باشگاه‌ها", "شناسه رقابت‌ها", "اشتراک آمار کلی", "ذخیره ترجیحات", "ترجیحات ذخیره شد", "دانلود کارت دستاورد", "مسابقات شخصی‌سازی‌شده", "مرکز اعلان‌ها", "مسابقه", "سطح", "تسویه‌شده", "هنوز نشانی ندارید", "سبز زمین", "سبز لیمویی", "طلایی", "آبی"], "levels": ["تازه‌کار", "هوادار برنزی", "هوادار نقره‌ای", "هوادار طلایی", "هوادار پلاتینی", "تحلیلگر نخبه", "اسطوره فوتبال"], "badges": ["اولین پیش‌بینی", "استاد نتیجه دقیق", "باشگاه صدتایی", "هت‌تریک", "کارشناس فوتبال", "اسطوره", "باتجربه", "قهرمان هفته", "قهرمان ماه"]}, "tr": {"labels": ["Profil ayarları", "Kullanıcı adı", "Avatar rengi", "Herkese açık profili paylaş", "Bildirimleri göster", "Profilde ülkeyi göster", "Profili kaydet", "Profil kaydedildi", "Tahmin geçmişi", "Bekliyor", "puan", "Favoriler", "Kulüp kimlikleri", "Turnuva kimlikleri", "Özet profili paylaş", "Tercihleri kaydet", "Tercihler kaydedildi", "Başarı kartını indir", "Kişiselleştirilmiş maçlar", "Bildirim merkezi", "Maç", "Seviye", "sonuçlandı", "Henüz rozet yok", "Saha yeşili", "Limon yeşili", "Altın", "Mavi"], "levels": ["Başlangıç", "Bronz Taraftar", "Gümüş Taraftar", "Altın Taraftar", "Platin Taraftar", "Seçkin Analist", "Futbol Efsanesi"], "badges": ["İlk Tahmin", "Tam Skor Ustası", "Yüzler Kulübü", "Hat-trick", "Futbol Uzmanı", "Efsane", "Kıdemli", "Haftanın Şampiyonu", "Ayın Şampiyonu"]}, "fr": {"labels": ["Paramètres du profil", "Nom d’utilisateur", "Couleur de l’avatar", "Partager le profil public", "Afficher les notifications", "Afficher le pays sur le profil public", "Enregistrer le profil", "Profil enregistré", "Historique des pronostics", "En attente", "points", "Favoris", "Identifiants de clubs", "Identifiants de compétitions", "Partager les statistiques agrégées", "Enregistrer les préférences", "Préférences enregistrées", "Télécharger la carte de réussite", "Matchs personnalisés", "Centre de notifications", "Match", "Niveau", "réglés", "Aucun badge pour le moment", "Vert pelouse", "Vert citron", "Or", "Bleu"], "levels": ["Débutant", "Supporter bronze", "Supporter argent", "Supporter or", "Supporter platine", "Analyste d’élite", "Légende du football"], "badges": ["Premier pronostic", "Maître du score exact", "Club des cent", "Triplé", "Expert du football", "Légende", "Vétéran", "Champion de la semaine", "Champion du mois"]}, "es": {"labels": ["Ajustes del perfil", "Nombre de usuario", "Color del avatar", "Compartir perfil público", "Mostrar notificaciones", "Mostrar país en el perfil público", "Guardar perfil", "Perfil guardado", "Historial de pronósticos", "Pendiente", "puntos", "Favoritos", "Identificadores de clubes", "Identificadores de competiciones", "Compartir estadísticas agregadas", "Guardar preferencias", "Preferencias guardadas", "Descargar tarjeta de logro", "Partidos personalizados", "Centro de notificaciones", "Partido", "Nivel", "resueltos", "Aún no hay insignias", "Verde césped", "Verde lima", "Oro", "Azul"], "levels": ["Principiante", "Aficionado de bronce", "Aficionado de plata", "Aficionado de oro", "Aficionado de platino", "Analista de élite", "Leyenda del fútbol"], "badges": ["Primer pronóstico", "Maestro del marcador exacto", "Club de los cien", "Triplete", "Experto en fútbol", "Leyenda", "Veterano", "Campeón semanal", "Campeón mensual"]}, "pt": {"labels": ["Configurações do perfil", "Nome de usuário", "Cor do avatar", "Compartilhar perfil público", "Mostrar notificações", "Mostrar país no perfil público", "Salvar perfil", "Perfil salvo", "Histórico de palpites", "Pendente", "pontos", "Favoritos", "Identificadores dos clubes", "Identificadores das competições", "Compartilhar estatísticas agregadas", "Salvar preferências", "Preferências salvas", "Baixar cartão de conquista", "Jogos personalizados", "Central de notificações", "Partida", "Nível", "concluídos", "Ainda sem distintivos", "Verde gramado", "Verde-limão", "Dourado", "Azul"], "levels": ["Iniciante", "Torcedor bronze", "Torcedor prata", "Torcedor ouro", "Torcedor platina", "Analista de elite", "Lenda do futebol"], "badges": ["Primeiro palpite", "Mestre do placar exato", "Clube dos cem", "Três acertos seguidos", "Especialista em futebol", "Lenda", "Veterano", "Campeão da semana", "Campeão do mês"]}, "id": {"labels": ["Pengaturan profil", "Nama pengguna", "Warna avatar", "Bagikan profil publik", "Tampilkan notifikasi", "Tampilkan negara di profil publik", "Simpan profil", "Profil tersimpan", "Riwayat prediksi", "Menunggu", "poin", "Favorit", "ID klub", "ID kompetisi", "Bagikan statistik agregat", "Simpan preferensi", "Preferensi tersimpan", "Unduh kartu pencapaian", "Pertandingan pilihan", "Pusat notifikasi", "Pertandingan", "Level", "selesai", "Belum ada lencana", "Hijau lapangan", "Hijau limau", "Emas", "Biru"], "levels": ["Pemula", "Penggemar Perunggu", "Penggemar Perak", "Penggemar Emas", "Penggemar Platinum", "Analis Elit", "Legenda Sepak Bola"], "badges": ["Prediksi Pertama", "Ahli Skor Tepat", "Klub Seratus", "Trigol", "Pakar Sepak Bola", "Legenda", "Veteran", "Juara Mingguan", "Juara Bulanan"]}, "hi": {"labels": ["प्रोफ़ाइल सेटिंग", "उपयोगकर्ता नाम", "अवतार का रंग", "सार्वजनिक प्रोफ़ाइल साझा करें", "सूचनाएँ दिखाएँ", "सार्वजनिक प्रोफ़ाइल में देश दिखाएँ", "प्रोफ़ाइल सहेजें", "प्रोफ़ाइल सहेजी गई", "पूर्वानुमान इतिहास", "लंबित", "अंक", "पसंदीदा", "क्लब आईडी", "प्रतियोगिता आईडी", "समेकित आँकड़े साझा करें", "प्राथमिकताएँ सहेजें", "प्राथमिकताएँ सहेजी गईं", "उपलब्धि कार्ड डाउनलोड करें", "चुने हुए मैच", "सूचना केंद्र", "मैच", "स्तर", "निपटाए गए", "अभी कोई बैज नहीं", "मैदान जैसा हरा", "नींबू जैसा हरा", "सुनहरा", "नीला"], "levels": ["शुरुआती", "कांस्य प्रशंसक", "रजत प्रशंसक", "स्वर्ण प्रशंसक", "प्लैटिनम प्रशंसक", "विशिष्ट विश्लेषक", "फ़ुटबॉल दिग्गज"], "badges": ["पहला पूर्वानुमान", "सटीक स्कोर विशेषज्ञ", "शतक क्लब", "हैट्रिक", "फ़ुटबॉल विशेषज्ञ", "दिग्गज", "अनुभवी", "साप्ताहिक विजेता", "मासिक विजेता"]}};

const fanExtra={
en:["Your prediction","Prediction saved. It cannot be changed.","Predictions are closed for this match.","Predictions open when the official match time is confirmed.","{n} predictions","Discussion opens 1 hour before kick-off.","Discussion is closed for this match.","Discussion is unavailable until the official match time is confirmed.","Sent. Your message will appear after review.","No messages yet.","Rank","Points","You","No rankings yet. Points are added after matches finish.","Profile","Favorites","History","Notifications","Clubs","Competitions","Search","No predictions yet.","No notifications yet.","No championships yet.","Appeal a championship decision","Decision","Reason","You have no championship decisions to appeal.","Appeal sent for independent review.","Appeal under review","Accuracy","Country","Badges","Loading…","Something went wrong. Please try again.","Public profile","Fan","{n} selected","3–24 characters: a–z, 0–9 and _","Participation opens once the site terms are published.","You already made a prediction for this match."],
ar:["توقعك","تم حفظ التوقع ولا يمكن تغييره.","التوقعات مغلقة لهذه المباراة.","تُفتح التوقعات عند تأكيد موعد المباراة الرسمي.","{n} توقع","يُفتح النقاش قبل ساعة من انطلاق المباراة.","النقاش مغلق لهذه المباراة.","النقاش غير متاح حتى يتأكد موعد المباراة الرسمي.","تم الإرسال. ستظهر رسالتك بعد المراجعة.","لا توجد رسائل بعد.","الترتيب","النقاط","أنت","لا يوجد ترتيب بعد. تُضاف النقاط بعد انتهاء المباريات.","الملف","المفضلة","السجل","الإشعارات","الأندية","البطولات","بحث","لا توجد توقعات بعد.","لا توجد إشعارات بعد.","لا توجد بطولات بعد.","الاعتراض على قرار بطولة","القرار","السبب","لا توجد قرارات بطولة يمكنك الاعتراض عليها.","أُرسل الاعتراض للمراجعة المستقلة.","الاعتراض قيد المراجعة","الدقة","البلد","الشارات","جارٍ التحميل…","حدث خطأ. حاول مرة أخرى.","الملف العام","مشجع","تم اختيار {n}","من 3 إلى 24 حرفًا: a–z و0–9 و_","تُفتح المشاركة بعد نشر شروط الموقع.","لقد قدّمت توقعًا لهذه المباراة بالفعل."],
ku:["پێشبینییەکەت","پێشبینی پاشەکەوت کرا و ناگۆڕدرێت.","پێشبینی بۆ ئەم یارییە داخراوە.","پێشبینی دەکرێتەوە کاتێک کاتی فەرمیی یارییەکە پشتڕاست دەکرێتەوە.","{n} پێشبینی","گفتوگۆ یەک کاتژمێر پێش دەستپێکردنی یاری دەکرێتەوە.","گفتوگۆ بۆ ئەم یارییە داخراوە.","گفتوگۆ بەردەست نییە تا کاتی فەرمیی یارییەکە پشتڕاست دەکرێتەوە.","نێردرا. پەیامەکەت دوای پشکنین دەردەکەوێت.","هێشتا هیچ پەیامێک نییە.","پلە","خاڵ","تۆ","هێشتا پلەبەندی نییە. خاڵەکان دوای تەواوبوونی یارییەکان زیاد دەکرێن.","پرۆفایل","دڵخوازەکان","مێژوو","ئاگادارکردنەوەکان","یانەکان","پاڵەوانێتییەکان","گەڕان","هێشتا هیچ پێشبینییەک نییە.","هێشتا هیچ ئاگادارکردنەوەیەک نییە.","هێشتا هیچ پاڵەوانێتییەک نییە.","سکاڵا لە بڕیاری پاڵەوانێتی","بڕیار","هۆکار","هیچ بڕیارێکی پاڵەوانێتیت نییە بۆ سکاڵا.","سکاڵاکە نێردرا بۆ پشکنینی سەربەخۆ.","سکاڵا لە ژێر پشکنیندایە","وردی","وڵات","نیشانەکان","بارکردن…","هەڵەیەک ڕوویدا. دووبارە هەوڵ بدەرەوە.","پرۆفایلی گشتی","هاندەر","{n} هەڵبژێردرا","٣ تا ٢٤ پیت: a–z و 0–9 و _","بەشداری دوای بڵاوکردنەوەی مەرجەکانی سایت دەکرێتەوە.","پێشتر پێشبینیت بۆ ئەم یارییە کردووە."],
es:["Tu pronóstico","Pronóstico guardado. No se puede cambiar.","Los pronósticos están cerrados para este partido.","Los pronósticos se abren cuando se confirma la hora oficial.","{n} pronósticos","El debate se abre 1 hora antes del inicio.","El debate está cerrado para este partido.","El debate no está disponible hasta confirmar la hora oficial.","Enviado. Tu mensaje aparecerá tras la revisión.","Aún no hay mensajes.","Puesto","Puntos","Tú","Aún no hay clasificación. Los puntos se suman al terminar los partidos.","Perfil","Favoritos","Historial","Notificaciones","Clubes","Competiciones","Buscar","Aún no hay pronósticos.","Aún no hay notificaciones.","Aún no hay campeonatos.","Apelar una decisión de campeonato","Decisión","Motivo","No tienes decisiones de campeonato que apelar.","Apelación enviada a revisión independiente.","Apelación en revisión","Precisión","País","Insignias","Cargando…","Algo salió mal. Inténtalo de nuevo.","Perfil público","Aficionado","{n} seleccionados","3–24 caracteres: a–z, 0–9 y _","La participación se abre cuando se publiquen los términos.","Ya hiciste un pronóstico para este partido."],
pt:["Seu palpite","Palpite salvo. Não pode ser alterado.","Os palpites estão fechados para esta partida.","Os palpites abrem quando o horário oficial for confirmado.","{n} palpites","A discussão abre 1 hora antes do início.","A discussão está encerrada para esta partida.","A discussão fica indisponível até confirmar o horário oficial.","Enviado. Sua mensagem aparecerá após a revisão.","Ainda não há mensagens.","Posição","Pontos","Você","Ainda não há classificação. Os pontos entram após o fim das partidas.","Perfil","Favoritos","Histórico","Notificações","Clubes","Competições","Buscar","Ainda não há palpites.","Ainda não há notificações.","Ainda não há campeonatos.","Recorrer de uma decisão de campeonato","Decisão","Motivo","Você não tem decisões de campeonato para recorrer.","Recurso enviado para revisão independente.","Recurso em análise","Precisão","País","Distintivos","Carregando…","Algo deu errado. Tente novamente.","Perfil público","Torcedor","{n} selecionados","3–24 caracteres: a–z, 0–9 e _","A participação abre quando os termos forem publicados.","Você já fez um palpite para esta partida."],
fr:["Votre pronostic","Pronostic enregistré. Il ne peut pas être modifié.","Les pronostics sont fermés pour ce match.","Les pronostics ouvrent quand l’horaire officiel est confirmé.","{n} pronostics","La discussion ouvre 1 heure avant le coup d’envoi.","La discussion est fermée pour ce match.","La discussion est indisponible tant que l’horaire officiel n’est pas confirmé.","Envoyé. Votre message apparaîtra après vérification.","Aucun message pour l’instant.","Rang","Points","Vous","Pas encore de classement. Les points sont ajoutés après les matchs.","Profil","Favoris","Historique","Notifications","Clubs","Compétitions","Rechercher","Aucun pronostic pour l’instant.","Aucune notification pour l’instant.","Aucun championnat pour l’instant.","Contester une décision de championnat","Décision","Motif","Vous n’avez aucune décision de championnat à contester.","Recours envoyé pour un examen indépendant.","Recours en cours d’examen","Précision","Pays","Badges","Chargement…","Une erreur s’est produite. Réessayez.","Profil public","Supporter","{n} sélectionnés","3 à 24 caractères : a–z, 0–9 et _","La participation ouvre dès la publication des conditions.","Vous avez déjà fait un pronostic pour ce match."],
tr:["Tahminin","Tahmin kaydedildi. Değiştirilemez.","Bu maç için tahminler kapandı.","Resmî maç saati doğrulandığında tahminler açılır.","{n} tahmin","Tartışma maçtan 1 saat önce açılır.","Bu maçın tartışması kapandı.","Resmî maç saati doğrulanana kadar tartışma kullanılamaz.","Gönderildi. Mesajın incelemeden sonra görünecek.","Henüz mesaj yok.","Sıra","Puan","Sen","Henüz sıralama yok. Puanlar maçlar bitince eklenir.","Profil","Favoriler","Geçmiş","Bildirimler","Kulüpler","Turnuvalar","Ara","Henüz tahmin yok.","Henüz bildirim yok.","Henüz şampiyonluk yok.","Şampiyonluk kararına itiraz et","Karar","Gerekçe","İtiraz edebileceğin bir şampiyonluk kararı yok.","İtiraz bağımsız incelemeye gönderildi.","İtiraz inceleniyor","İsabet","Ülke","Rozetler","Yükleniyor…","Bir sorun oluştu. Tekrar dene.","Herkese açık profil","Taraftar","{n} seçildi","3–24 karakter: a–z, 0–9 ve _","Katılım, site şartları yayımlandığında açılır.","Bu maç için zaten tahmin yaptın."],
fa:["پیش‌بینی شما","پیش‌بینی ذخیره شد و قابل تغییر نیست.","پیش‌بینی برای این مسابقه بسته است.","پیش‌بینی پس از تأیید زمان رسمی مسابقه باز می‌شود.","{n} پیش‌بینی","گفت‌وگو یک ساعت پیش از شروع مسابقه باز می‌شود.","گفت‌وگوی این مسابقه بسته است.","تا تأیید زمان رسمی مسابقه، گفت‌وگو در دسترس نیست.","ارسال شد. پیام شما پس از بررسی نمایش داده می‌شود.","هنوز پیامی نیست.","رتبه","امتیاز","شما","هنوز رتبه‌بندی نیست. امتیازها پس از پایان مسابقه‌ها افزوده می‌شوند.","نمایه","علاقه‌مندی‌ها","تاریخچه","اعلان‌ها","باشگاه‌ها","رقابت‌ها","جست‌وجو","هنوز پیش‌بینی‌ای نیست.","هنوز اعلانی نیست.","هنوز قهرمانی‌ای نیست.","اعتراض به تصمیم قهرمانی","تصمیم","دلیل","تصمیم قهرمانی‌ای برای اعتراض ندارید.","اعتراض برای بررسی مستقل ارسال شد.","اعتراض در حال بررسی","دقت","کشور","نشان‌ها","در حال بارگذاری…","مشکلی پیش آمد. دوباره تلاش کنید.","نمایه عمومی","هوادار","{n} انتخاب شد","۳ تا ۲۴ نویسه: a–z، 0–9 و _","مشارکت پس از انتشار شرایط سایت باز می‌شود.","شما قبلاً برای این مسابقه پیش‌بینی کرده‌اید."],
id:["Prediksimu","Prediksi tersimpan. Tidak dapat diubah.","Prediksi untuk pertandingan ini sudah ditutup.","Prediksi dibuka setelah jadwal resmi dikonfirmasi.","{n} prediksi","Diskusi dibuka 1 jam sebelum kick-off.","Diskusi untuk pertandingan ini sudah ditutup.","Diskusi belum tersedia sampai jadwal resmi dikonfirmasi.","Terkirim. Pesanmu akan tampil setelah ditinjau.","Belum ada pesan.","Peringkat","Poin","Kamu","Belum ada peringkat. Poin ditambahkan setelah pertandingan selesai.","Profil","Favorit","Riwayat","Notifikasi","Klub","Kompetisi","Cari","Belum ada prediksi.","Belum ada notifikasi.","Belum ada kejuaraan.","Ajukan banding keputusan kejuaraan","Keputusan","Alasan","Tidak ada keputusan kejuaraan untuk dibanding.","Banding dikirim untuk peninjauan independen.","Banding sedang ditinjau","Akurasi","Negara","Lencana","Memuat…","Terjadi kesalahan. Coba lagi.","Profil publik","Penggemar","{n} dipilih","3–24 karakter: a–z, 0–9 dan _","Partisipasi dibuka setelah ketentuan situs diterbitkan.","Kamu sudah membuat prediksi untuk pertandingan ini."],
hi:["आपका पूर्वानुमान","पूर्वानुमान सहेजा गया। इसे बदला नहीं जा सकता।","इस मैच के पूर्वानुमान बंद हैं।","आधिकारिक मैच समय की पुष्टि होने पर पूर्वानुमान खुलेंगे।","{n} पूर्वानुमान","चर्चा किक-ऑफ़ से 1 घंटा पहले खुलती है।","इस मैच की चर्चा बंद है।","आधिकारिक मैच समय की पुष्टि तक चर्चा उपलब्ध नहीं है।","भेजा गया। समीक्षा के बाद आपका संदेश दिखेगा।","अभी कोई संदेश नहीं।","रैंक","अंक","आप","अभी कोई रैंकिंग नहीं। मैच खत्म होने के बाद अंक जुड़ते हैं।","प्रोफ़ाइल","पसंदीदा","इतिहास","सूचनाएँ","क्लब","प्रतियोगिताएँ","खोजें","अभी कोई पूर्वानुमान नहीं।","अभी कोई सूचना नहीं।","अभी कोई चैंपियनशिप नहीं।","चैंपियनशिप निर्णय पर अपील करें","निर्णय","कारण","अपील के लिए कोई चैंपियनशिप निर्णय नहीं है।","अपील स्वतंत्र समीक्षा के लिए भेजी गई।","अपील की समीक्षा जारी है","सटीकता","देश","बैज","लोड हो रहा है…","कुछ गलत हुआ। फिर से कोशिश करें।","सार्वजनिक प्रोफ़ाइल","प्रशंसक","{n} चुने गए","3–24 अक्षर: a–z, 0–9 और _","साइट की शर्तें प्रकाशित होने पर भागीदारी खुलेगी।","आप इस मैच के लिए पहले ही पूर्वानुमान कर चुके हैं।"]
};

const fanRefCopy={"en": ["Invite friends, earn Premium", "When {n} friends join with your link and predict at least {p} matches, you get {d} days of Premium free.", "Copy link", "Copied ✓", "Joined", "Counted", "Rewards", "{a} of {n} friends toward your next reward", "Friends count once they have predicted {p} matches (after 24 hours)."], "ku": ["هاوڕێ بانگهێشت بکە، Premium وەربگرە", "کاتێک {n} هاوڕێ بە لینکەکەت خۆیان تۆمار دەکەن و لانیکەم پێشبینی {p} یاری دەکەن، {d} ڕۆژ Premium ـی بێبەرامبەر وەردەگریت.", "کۆپی لینک", "کۆپی کرا ✓", "تۆمار بوون", "هەژمار کران", "خەڵاتەکان", "{a} لە {n} هاوڕێ بۆ خەڵاتی داهاتوو", "هاوڕێ کاتێک هەژمار دەکرێت کە پێشبینی {p} یاری کردبێت (دوای ٢٤ کاتژمێر)."], "ar": ["ادعُ أصدقاءك واربح Premium", "عندما ينضم {n} أصدقاء عبر رابطك ويتوقعون {p} مباريات على الأقل، تحصل على {d} أيام Premium مجاناً.", "نسخ الرابط", "تم النسخ ✓", "انضموا", "محتسبون", "المكافآت", "{a} من {n} أصدقاء نحو مكافأتك التالية", "يُحتسب الصديق بعد توقع {p} مباريات (بعد 24 ساعة)."], "es": ["Invita amigos y gana Premium", "Cuando {n} amigos se unan con tu enlace y pronostiquen al menos {p} partidos, recibes {d} días de Premium gratis.", "Copiar enlace", "Copiado ✓", "Unidos", "Válidos", "Premios", "{a} de {n} amigos para tu próximo premio", "Un amigo cuenta tras pronosticar {p} partidos (después de 24 horas)."], "pt": ["Convide amigos e ganhe Premium", "Quando {n} amigos entrarem pelo seu link e palpitarem pelo menos {p} jogos, você ganha {d} dias de Premium grátis.", "Copiar link", "Copiado ✓", "Entraram", "Válidos", "Prêmios", "{a} de {n} amigos para o próximo prêmio", "O amigo conta após palpitar {p} jogos (depois de 24 horas)."], "fr": ["Invitez vos amis, gagnez Premium", "Quand {n} amis s'inscrivent avec votre lien et pronostiquent au moins {p} matchs, vous recevez {d} jours de Premium offerts.", "Copier le lien", "Copié ✓", "Inscrits", "Validés", "Récompenses", "{a} sur {n} amis vers la prochaine récompense", "Un ami compte après {p} pronostics (au bout de 24 heures)."], "tr": ["Arkadaşını davet et, Premium kazan", "{n} arkadaşın bağlantınla katılıp en az {p} maç tahmin ettiğinde {d} gün ücretsiz Premium kazanırsın.", "Bağlantıyı kopyala", "Kopyalandı ✓", "Katılan", "Sayılan", "Ödüller", "Sonraki ödül için {n} arkadaştan {a}", "Arkadaş {p} maç tahmininden sonra sayılır (24 saat sonra)."], "fa": ["دوستانت را دعوت کن، Premium بگیر", "وقتی {n} دوست با لینک تو ثبت‌نام کنند و دست‌کم {p} بازی را پیش‌بینی کنند، {d} روز Premium رایگان می‌گیری.", "کپی لینک", "کپی شد ✓", "پیوستند", "شمرده شد", "جایزه‌ها", "{a} از {n} دوست تا جایزه بعدی", "دوست پس از پیش‌بینی {p} بازی شمرده می‌شود (پس از ۲۴ ساعت)."], "id": ["Ajak teman, dapatkan Premium", "Saat {n} teman bergabung lewat tautanmu dan menebak minimal {p} laga, kamu dapat {d} hari Premium gratis.", "Salin tautan", "Tersalin ✓", "Bergabung", "Terhitung", "Hadiah", "{a} dari {n} teman menuju hadiah berikutnya", "Teman terhitung setelah menebak {p} laga (setelah 24 jam)."], "hi": ["दोस्तों को बुलाएँ, Premium पाएँ", "जब {n} दोस्त आपके लिंक से जुड़कर कम से कम {p} मैचों की भविष्यवाणी करेंगे, आपको {d} दिन Premium मुफ़्त मिलेगा।", "लिंक कॉपी करें", "कॉपी हुआ ✓", "जुड़े", "गिने गए", "इनाम", "अगले इनाम के लिए {n} में से {a} दोस्त", "दोस्त {p} मैचों की भविष्यवाणी के बाद गिना जाता है (24 घंटे बाद)।"]};
const fanProfileCopy={"en": ["Predictions", "Total points", "Accuracy", "Correct results", "Global rank", "Weekly rank", "Exact scores", "YALLA90 Member", "Fan"], "ar": ["التوقعات", "مجموع النقاط", "الدقة", "نتائج صحيحة", "الترتيب العالمي", "ترتيب الأسبوع", "نتائج دقيقة", "عضو YALLA90", "مشجع"], "ku": ["پێشبینییەکان", "کۆی خاڵەکان", "وردی", "ئەنجامی ڕاست", "پلەی گشتی", "پلەی هەفتانە", "ئەنجامی ورد", "ئەندامی YALLA90", "هاندەر"], "es": ["Pronósticos", "Puntos totales", "Precisión", "Resultados acertados", "Ranking global", "Ranking semanal", "Marcadores exactos", "Miembro de YALLA90", "Aficionado"], "pt": ["Palpites", "Pontos totais", "Precisão", "Resultados certos", "Ranking global", "Ranking semanal", "Placares exatos", "Membro YALLA90", "Torcedor"], "fr": ["Pronostics", "Points totaux", "Précision", "Bons résultats", "Classement mondial", "Classement hebdo", "Scores exacts", "Membre YALLA90", "Supporter"], "tr": ["Tahminler", "Toplam puan", "İsabet", "Doğru sonuçlar", "Genel sıra", "Haftalık sıra", "Tam skorlar", "YALLA90 Üyesi", "Taraftar"], "fa": ["پیش‌بینی‌ها", "مجموع امتیاز", "دقت", "نتایج درست", "رتبه کلی", "رتبه هفتگی", "نتایج دقیق", "عضو YALLA90", "هوادار"], "id": ["Prediksi", "Total poin", "Akurasi", "Hasil benar", "Peringkat global", "Peringkat mingguan", "Skor tepat", "Anggota YALLA90", "Penggemar"], "hi": ["पूर्वानुमान", "कुल अंक", "सटीकता", "सही परिणाम", "वैश्विक रैंक", "साप्ताहिक रैंक", "सटीक स्कोर", "YALLA90 सदस्य", "प्रशंसक"]};
const fanChatCopy={"en": ["Live discussion", "online", "Write your message…", "Chat opens 1 hour before kick-off and closes 60 minutes after full time.", "Up to 300 characters · no links · one message every 5 seconds · respect all fans", "Share match discussion", "Copy link", "Link copied", "Weekly champion", "Monthly champion", "LIVE", "FT", "You", "View profile", "Open · write now", "Closed", "GOAL", "Kick-off", "Half-time", "Second half", "Full time"], "ar": ["النقاش المباشر", "متصل", "اكتب رسالتك…", "تُفتح الدردشة قبل ساعة من البداية وتُغلق بعد 60 دقيقة من نهاية المباراة.", "حتى 300 حرف · بدون روابط · رسالة كل 5 ثوانٍ · احترم جميع المشجعين", "شارك نقاش المباراة", "نسخ الرابط", "تم نسخ الرابط", "بطل الأسبوع", "بطل الشهر", "مباشر", "انتهت", "أنت", "عرض الملف", "مفتوحة · اكتب الآن", "مغلقة", "هدف", "انطلاق المباراة", "استراحة", "الشوط الثاني", "نهاية المباراة"], "ku": ["گفتوگۆی ڕاستەوخۆ", "ئۆنلاین", "نامەکەت بنووسە…", "چات یەک کاتژمێر پێش یاری دەکرێتەوە و ٦٠ خولەک دوای تەواوبوونی یاری دادەخرێت.", "تا ٣٠٠ پیت · بێ لینک · هەر ٥ چرکە یەک نامە · ڕێز لە هەموو هاندەران بگرە", "هاوبەشکردنی گفتوگۆی یاری", "کۆپیکردنی لینک", "لینک کۆپی کرا", "پاڵەوانی هەفتە", "پاڵەوانی مانگ", "ڕاستەوخۆ", "کۆتایی", "تۆ", "بینینی پرۆفایل", "کراوەیە · ئێستا بنووسە", "داخراوە", "گۆڵ", "دەستپێکردنی یاری", "پشووی نێوان دوو نیوە", "نیوەی دووەم", "کۆتایی یاری"], "es": ["Debate en directo", "en línea", "Escribe tu mensaje…", "El chat abre 1 hora antes del inicio y cierra 60 minutos después del final.", "Hasta 300 caracteres · sin enlaces · un mensaje cada 5 segundos · respeta a todos", "Compartir el debate", "Copiar enlace", "Enlace copiado", "Campeón semanal", "Campeón mensual", "EN VIVO", "FIN", "Tú", "Ver perfil", "Abierto · escribe ya", "Cerrado", "GOL", "Inicio del partido", "Descanso", "Segunda parte", "Final del partido"], "pt": ["Discussão ao vivo", "online", "Escreva sua mensagem…", "O chat abre 1 hora antes do início e fecha 60 minutos após o fim.", "Até 300 caracteres · sem links · uma mensagem a cada 5 segundos · respeite todos", "Compartilhar a discussão", "Copiar link", "Link copiado", "Campeão da semana", "Campeão do mês", "AO VIVO", "FIM", "Você", "Ver perfil", "Aberto · escreva agora", "Fechado", "GOL", "Início do jogo", "Intervalo", "Segundo tempo", "Fim de jogo"], "fr": ["Discussion en direct", "en ligne", "Écrivez votre message…", "Le chat ouvre 1 heure avant le coup d’envoi et ferme 60 minutes après la fin.", "300 caractères max · pas de liens · un message toutes les 5 secondes · respectez tous les fans", "Partager la discussion", "Copier le lien", "Lien copié", "Champion de la semaine", "Champion du mois", "EN DIRECT", "FIN", "Vous", "Voir le profil", "Ouvert · écrivez", "Fermé", "BUT", "Coup d’envoi", "Mi-temps", "Seconde période", "Fin du match"], "tr": ["Canlı sohbet", "çevrimiçi", "Mesajını yaz…", "Sohbet maçtan 1 saat önce açılır, bitişten 60 dakika sonra kapanır.", "En fazla 300 karakter · bağlantı yok · 5 saniyede bir mesaj · herkese saygı", "Maç sohbetini paylaş", "Bağlantıyı kopyala", "Bağlantı kopyalandı", "Haftanın şampiyonu", "Ayın şampiyonu", "CANLI", "MS", "Sen", "Profili gör", "Açık · şimdi yaz", "Kapalı", "GOL", "Maç başladı", "Devre arası", "İkinci yarı", "Maç sonu"], "fa": ["گفت‌وگوی زنده", "آنلاین", "پیام خود را بنویسید…", "گفت‌وگو ۱ ساعت قبل از شروع باز و ۶۰ دقیقه پس از پایان بسته می‌شود.", "حداکثر ۳۰۰ نویسه · بدون لینک · هر ۵ ثانیه یک پیام · به همه احترام بگذارید", "اشتراک گفت‌وگوی مسابقه", "کپی لینک", "لینک کپی شد", "قهرمان هفته", "قهرمان ماه", "زنده", "پایان", "شما", "دیدن نمایه", "باز · همین حالا بنویسید", "بسته", "گل", "شروع بازی", "بین دو نیمه", "نیمه دوم", "پایان بازی"], "id": ["Diskusi langsung", "online", "Tulis pesanmu…", "Obrolan dibuka 1 jam sebelum kick-off dan ditutup 60 menit setelah laga selesai.", "Maks. 300 karakter · tanpa tautan · satu pesan tiap 5 detik · hormati semua fans", "Bagikan diskusi", "Salin tautan", "Tautan disalin", "Juara mingguan", "Juara bulanan", "LIVE", "FT", "Kamu", "Lihat profil", "Terbuka · tulis sekarang", "Tutup", "GOL", "Kick-off", "Turun minum", "Babak kedua", "Laga selesai"], "hi": ["लाइव चर्चा", "ऑनलाइन", "अपना संदेश लिखें…", "चैट किक-ऑफ से 1 घंटा पहले खुलती है और मैच खत्म होने के 60 मिनट बाद बंद होती है।", "अधिकतम 300 अक्षर · कोई लिंक नहीं · हर 5 सेकंड में एक संदेश · सभी का सम्मान करें", "मैच चर्चा साझा करें", "लिंक कॉपी करें", "लिंक कॉपी हुआ", "साप्ताहिक विजेता", "मासिक विजेता", "लाइव", "समाप्त", "आप", "प्रोफ़ाइल देखें", "खुला · अभी लिखें", "बंद", "गोल", "किक-ऑफ़", "हाफ़-टाइम", "दूसरा हाफ़", "फुल टाइम"]};
const fanPageCopy={"en": ["Every correct prediction earns points. Climb the table and win free Premium.", "How points work", "Exact score", "Right goal difference", "Right result (win, draw or loss)", "Wrong", "Rewards", "Weekly champion: 7 days of Premium · at least 20 predictions", "Monthly champion: 30 days of Premium · at least 70 predictions", "Your position", "Log in to see your rank", "Log out", "Log in to see your profile"], "ar": ["كل توقع صحيح يمنحك نقاطًا. تصدّر الترتيب واربح بريميوم مجانًا.", "كيف تُحتسب النقاط", "نتيجة دقيقة", "فارق أهداف صحيح", "نتيجة صحيحة (فوز أو تعادل أو خسارة)", "خطأ", "الجوائز", "بطل الأسبوع: 7 أيام بريميوم · بحد أدنى 20 توقعًا", "بطل الشهر: 30 يوم بريميوم · بحد أدنى 70 توقعًا", "ترتيبك", "سجّل الدخول لترى ترتيبك", "تسجيل الخروج", "سجّل الدخول لرؤية ملفك"], "ku": ["هەر پێشبینییەکی ڕاست خاڵت پێ دەدات. بڕۆ سەرەوەی ڕیزبەندی و Premium ی بەخۆڕایی ببە.", "خاڵەکان چۆن حیساب دەکرێن", "ئەنجامی ورد", "جیاوازیی گۆڵی ڕاست", "ئەنجامی ڕاست (بردنەوە، یەکسان یان دۆڕان)", "هەڵە", "خەڵاتەکان", "پاڵەوانی هەفتە: ٧ ڕۆژ Premium · لانیکەم ٢٠ پێشبینی", "پاڵەوانی مانگ: ٣٠ ڕۆژ Premium · لانیکەم ٧٠ پێشبینی", "پلەی تۆ", "بچۆ ژوورەوە بۆ بینینی پلەکەت", "چوونەدەرەوە", "بچۆ ژوورەوە بۆ بینینی پرۆفایلەکەت"], "es": ["Cada acierto suma puntos. Sube en la tabla y gana Premium gratis.", "Cómo se suman los puntos", "Marcador exacto", "Diferencia de goles", "Resultado (victoria, empate o derrota)", "Fallo", "Premios", "Campeón semanal: 7 días de Premium · mínimo 20 pronósticos", "Campeón mensual: 30 días de Premium · mínimo 70 pronósticos", "Tu posición", "Inicia sesión para ver tu posición", "Cerrar sesión", "Inicia sesión para ver tu perfil"], "pt": ["Cada acerto vale pontos. Suba na tabela e ganhe Premium grátis.", "Como os pontos funcionam", "Placar exato", "Saldo de gols certo", "Resultado certo (vitória, empate ou derrota)", "Erro", "Prêmios", "Campeão da semana: 7 dias de Premium · mínimo de 20 palpites", "Campeão do mês: 30 dias de Premium · mínimo de 70 palpites", "Sua posição", "Entre para ver sua posição", "Sair", "Entre para ver seu perfil"], "fr": ["Chaque bon pronostic rapporte des points. Grimpez au classement et gagnez Premium.", "Comment marquer des points", "Score exact", "Bon écart de buts", "Bon résultat (victoire, nul ou défaite)", "Faux", "Récompenses", "Champion de la semaine : 7 jours de Premium · au moins 20 pronostics", "Champion du mois : 30 jours de Premium · au moins 70 pronostics", "Votre position", "Connectez-vous pour voir votre rang", "Déconnexion", "Connectez-vous pour voir votre profil"], "tr": ["Her doğru tahmin puan kazandırır. Sıralamada yüksel, ücretsiz Premium kazan.", "Puanlar nasıl hesaplanır", "Tam skor", "Doğru gol farkı", "Doğru sonuç (galibiyet, beraberlik veya mağlubiyet)", "Yanlış", "Ödüller", "Haftanın şampiyonu: 7 gün Premium · en az 20 tahmin", "Ayın şampiyonu: 30 gün Premium · en az 70 tahmin", "Sıran", "Sıranı görmek için giriş yap", "Çıkış yap", "Profilini görmek için giriş yap"], "fa": ["هر پیش‌بینی درست امتیاز دارد. در رده‌بندی بالا بروید و پریمیوم رایگان ببرید.", "امتیازها چگونه حساب می‌شوند", "نتیجه دقیق", "اختلاف گل درست", "نتیجه درست (برد، مساوی یا باخت)", "اشتباه", "جوایز", "قهرمان هفته: ۷ روز پریمیوم · دست‌کم ۲۰ پیش‌بینی", "قهرمان ماه: ۳۰ روز پریمیوم · دست‌کم ۷۰ پیش‌بینی", "رتبه شما", "برای دیدن رتبه وارد شوید", "خروج", "برای دیدن نمایه وارد شوید"], "id": ["Setiap prediksi benar memberi poin. Naik peringkat dan menangkan Premium gratis.", "Cara menghitung poin", "Skor tepat", "Selisih gol benar", "Hasil benar (menang, seri atau kalah)", "Salah", "Hadiah", "Juara mingguan: 7 hari Premium · minimal 20 prediksi", "Juara bulanan: 30 hari Premium · minimal 70 prediksi", "Posisimu", "Masuk untuk melihat peringkatmu", "Keluar", "Masuk untuk melihat profilmu"], "hi": ["हर सही पूर्वानुमान पर अंक मिलते हैं। रैंकिंग में ऊपर जाएँ और मुफ़्त प्रीमियम जीतें।", "अंक कैसे मिलते हैं", "सटीक स्कोर", "सही गोल अंतर", "सही परिणाम (जीत, ड्रॉ या हार)", "गलत", "इनाम", "साप्ताहिक विजेता: 7 दिन प्रीमियम · कम से कम 20 पूर्वानुमान", "मासिक विजेता: 30 दिन प्रीमियम · कम से कम 70 पूर्वानुमान", "आपकी रैंक", "अपनी रैंक देखने के लिए लॉग इन करें", "लॉग आउट", "प्रोफ़ाइल देखने के लिए लॉग इन करें"]};
const fanTopCopy={"en": ["Top fans this week", "See full leaderboard", "Be the first: predict a match and earn points.", "Predict a match"], "ar": ["أفضل المشجعين هذا الأسبوع", "عرض الترتيب الكامل", "كن الأول: توقع مباراة واكسب النقاط.", "توقع مباراة"], "ku": ["باشترین هاندەرانی ئەم هەفتەیە", "بینینی تەواوی ڕیزبەندی", "یەکەم کەس بە: پێشبینیی یارییەک بکە و خاڵ کۆ بکەرەوە.", "پێشبینیی یارییەک بکە"], "es": ["Mejores aficionados de la semana", "Ver clasificación completa", "Sé el primero: pronostica un partido y suma puntos.", "Pronosticar un partido"], "pt": ["Melhores torcedores da semana", "Ver classificação completa", "Seja o primeiro: dê um palpite e ganhe pontos.", "Dar um palpite"], "fr": ["Meilleurs supporters de la semaine", "Voir le classement complet", "Soyez le premier : pronostiquez un match et gagnez des points.", "Pronostiquer un match"], "tr": ["Haftanın en iyi taraftarları", "Tüm sıralamayı gör", "İlk sen ol: bir maç tahmin et, puan kazan.", "Maç tahmin et"], "fa": ["برترین هواداران این هفته", "دیدن رده‌بندی کامل", "اولین نفر باشید: یک بازی را پیش‌بینی کنید و امتیاز بگیرید.", "پیش‌بینی یک بازی"], "id": ["Fans terbaik minggu ini", "Lihat peringkat lengkap", "Jadilah yang pertama: tebak laga dan kumpulkan poin.", "Tebak laga"], "hi": ["इस हफ़्ते के टॉप प्रशंसक", "पूरी लीडरबोर्ड देखें", "पहले बनें: एक मैच का पूर्वानुमान लगाएँ और अंक कमाएँ।", "मैच का पूर्वानुमान लगाएँ"]};
const fanPickCopy={
en:["Result (1 · X · 2)", "Exact score", "{t} to win", "Draw", "Choose one: the match result or an exact score. One prediction per match.", "Exact score: 5 pts · Right goal difference: 3 pts · Right result (win, draw or loss): 2 pts · Wrong: 0. Only the highest counts. Picks lock 5 minutes before kick-off and can't be changed."],
ar:["النتيجة (1 · X · 2)", "النتيجة الدقيقة", "فوز {t}", "تعادل", "اختر واحدًا: نتيجة المباراة أو النتيجة الدقيقة. توقع واحد لكل مباراة.", "نتيجة دقيقة: 5 نقاط · فارق أهداف صحيح: 3 نقاط · نتيجة صحيحة (فوز أو تعادل أو خسارة): 2 نقطة · خطأ: 0. تُحتسب أعلى قيمة فقط. يُغلق التوقع قبل 5 دقائق من البداية ولا يمكن تغييره."],
ku:["ئەنجام (1 · X · 2)", "ئەنجامی ورد (گۆڵ)", "بردنەوەی {t}", "یەکسان", "یەکێک هەڵبژێرە: ئەنجامی یاری یان ئەنجامی وردی گۆڵەکان. بۆ هەر یارییەک تەنها یەک پێشبینی.", "ئەنجامی ورد: ٥ خاڵ · جیاوازیی گۆڵی ڕاست: ٣ خاڵ · ئەنجامی ڕاست (بردنەوە، یەکسان یان دۆڕان): ٢ خاڵ · هەڵە: ٠. تەنها بەرزترین خاڵ حیساب دەکرێت. پێشبینی ٥ خولەک پێش یاری دادەخرێت و ناگۆڕدرێت."],
es:["Resultado (1 · X · 2)", "Marcador exacto", "Gana {t}", "Empate", "Elige uno: el resultado o un marcador exacto. Un pronóstico por partido.", "Marcador exacto: 5 pts · Diferencia de goles: 3 pts · Resultado acertado (victoria, empate o derrota): 2 pts · Fallo: 0. Solo cuenta la más alta. Se cierra 5 minutos antes del inicio y no se puede cambiar."],
pt:["Resultado (1 · X · 2)", "Placar exato", "Vitória do {t}", "Empate", "Escolha um: o resultado ou um placar exato. Um palpite por partida.", "Placar exato: 5 pts · Saldo de gols certo: 3 pts · Resultado certo (vitória, empate ou derrota): 2 pts · Erro: 0. Só conta a maior. Fecha 5 minutos antes do início e não pode ser alterado."],
fr:["Résultat (1 · X · 2)", "Score exact", "Victoire de {t}", "Match nul", "Choisissez une option : le résultat ou un score exact. Un pronostic par match.", "Score exact : 5 pts · Bon écart de buts : 3 pts · Bon résultat (victoire, nul ou défaite) : 2 pts · Faux : 0. Seule la plus haute compte. Fermeture 5 minutes avant le coup d'envoi, sans modification."],
tr:["Sonuç (1 · X · 2)", "Tam skor", "{t} kazanır", "Beraberlik", "Birini seç: maç sonucu ya da tam skor. Her maç için tek tahmin.", "Tam skor: 5 puan · Doğru gol farkı: 3 puan · Doğru sonuç (galibiyet, beraberlik veya mağlubiyet): 2 puan · Yanlış: 0. Yalnızca en yüksek sayılır. Başlamadan 5 dakika önce kapanır, değiştirilemez."],
fa:["نتیجه (1 · X · 2)", "نتیجه دقیق", "برد {t}", "مساوی", "یکی را انتخاب کنید: نتیجه مسابقه یا نتیجه دقیق. برای هر مسابقه یک پیش‌بینی.", "نتیجه دقیق: ۵ امتیاز · اختلاف گل درست: ۳ امتیاز · نتیجه درست (برد، مساوی یا باخت): ۲ امتیاز · اشتباه: ۰. فقط بیشترین امتیاز حساب می‌شود. ۵ دقیقه قبل از شروع بسته می‌شود و قابل تغییر نیست."],
id:["Hasil (1 · X · 2)", "Skor tepat", "{t} menang", "Seri", "Pilih satu: hasil pertandingan atau skor tepat. Satu prediksi per pertandingan.", "Skor tepat: 5 poin · Selisih gol benar: 3 poin · Hasil benar (menang, seri atau kalah): 2 poin · Salah: 0. Hanya nilai tertinggi yang dihitung. Ditutup 5 menit sebelum kick-off dan tidak bisa diubah."],
hi:["परिणाम (1 · X · 2)", "सटीक स्कोर", "{t} की जीत", "ड्रॉ", "एक चुनें: मैच का परिणाम या सटीक स्कोर। हर मैच के लिए एक पूर्वानुमान।", "सटीक स्कोर: 5 अंक · सही गोल अंतर: 3 अंक · सही परिणाम (जीत, ड्रॉ या हार): 2 अंक · गलत: 0. केवल सबसे अधिक अंक गिने जाते हैं। किक-ऑफ से 5 मिनट पहले बंद, बदला नहीं जा सकता।"],
};

(() => {
  const publicProfile=document.querySelector('#fan-public');
  if (!document.body.dataset.fanEnabled && !publicProfile) return;
  const lang = document.documentElement.lang === 'ckb' ? 'ku' : (document.documentElement.lang||'en').slice(0,2)==='ku'?'ku':document.documentElement.lang;
  const copy = profileCopy[lang] || profileCopy.en;
  const t = copy.labels;
  const matchLabels = {
    en:['Fan predictions','Community predictions','Match discussion','Home score','Away score','Confirm score (cannot be changed)','Submit prediction','Refresh','Log in to participate','Message','Send','Reply','Like','Unlike','Report','Mute','Share','Leaderboard','Championships','Daily','Weekly','Monthly','All time'],
    ar:['توقعات المشجعين','توقعات المجتمع','نقاش المباراة','أهداف المضيف','أهداف الضيف','أكّد النتيجة (لا يمكن تغييرها)','إرسال التوقع','تحديث','سجّل الدخول للمشاركة','رسالة','إرسال','رد','إعجاب','إلغاء الإعجاب','إبلاغ','كتم','مشاركة','الترتيب','البطولات','يومي','أسبوعي','شهري','كل الوقت'],
    ku:['پێشبینیی هاندەران','پێشبینیی کۆمەڵگا','گفتوگۆی یاری','گۆڵی میواندار','گۆڵی میوان','دڵنیابوونەوە لە ئەنجام (ناگۆڕدرێت)','ناردنی پێشبینی','نوێکردنەوە','بۆ بەشداری بچۆ ژوورەوە','پەیام','ناردن','وەڵام','بەدڵبوون','لابردنی بەدڵبوون','ڕاپۆرت','بێدەنگکردن','هاوبەشکردن','پلەبەندی','پاڵەوانێتییەکان','ڕۆژانە','هەفتانە','مانگانە','هەموو کات'],
    es:['Pronósticos de aficionados','Pronósticos de la comunidad','Debate del partido','Goles locales','Goles visitantes','Confirmar marcador (irreversible)','Enviar pronóstico','Actualizar','Inicia sesión para participar','Mensaje','Enviar','Responder','Me gusta','Quitar Me gusta','Denunciar','Silenciar','Compartir','Clasificación','Campeonatos','Diaria','Semanal','Mensual','Histórica'],
    pt:['Palpites dos torcedores','Palpites da comunidade','Discussão da partida','Gols do mandante','Gols do visitante','Confirmar placar (irreversível)','Enviar palpite','Atualizar','Entre para participar','Mensagem','Enviar','Responder','Curtir','Descurtir','Denunciar','Silenciar','Compartilhar','Classificação','Campeonatos','Diária','Semanal','Mensal','Histórica'],
    fr:['Pronostics des supporters','Pronostics de la communauté','Discussion du match','Buts à domicile','Buts à l’extérieur','Confirmer le score (définitif)','Envoyer le pronostic','Actualiser','Connectez-vous pour participer','Message','Envoyer','Répondre','Aimer','Retirer la mention','Signaler','Masquer','Partager','Classement','Championnats','Jour','Semaine','Mois','Tous les temps'],
    tr:['Taraftar tahminleri','Topluluk tahminleri','Maç tartışması','Ev sahibi golleri','Deplasman golleri','Skoru onayla (değiştirilemez)','Tahmini gönder','Yenile','Katılmak için giriş yap','Mesaj','Gönder','Yanıtla','Beğen','Beğeniyi kaldır','Bildir','Sessize al','Paylaş','Sıralama','Şampiyonluklar','Günlük','Haftalık','Aylık','Tüm zamanlar'],
    fa:['پیش‌بینی هواداران','پیش‌بینی جامعه','گفت‌وگوی مسابقه','گل میزبان','گل مهمان','تأیید نتیجه (غیرقابل تغییر)','ارسال پیش‌بینی','تازه‌سازی','برای مشارکت وارد شوید','پیام','ارسال','پاسخ','پسندیدن','لغو پسند','گزارش','بی‌صدا کردن','اشتراک','جدول رتبه‌بندی','قهرمانی‌ها','روزانه','هفتگی','ماهانه','همه زمان‌ها'],
    id:['Prediksi penggemar','Prediksi komunitas','Diskusi pertandingan','Gol tuan rumah','Gol tim tamu','Konfirmasi skor (tidak dapat diubah)','Kirim prediksi','Muat ulang','Masuk untuk berpartisipasi','Pesan','Kirim','Balas','Suka','Batal suka','Laporkan','Bisukan','Bagikan','Peringkat','Kejuaraan','Harian','Mingguan','Bulanan','Sepanjang waktu'],
    hi:['प्रशंसक पूर्वानुमान','समुदाय के पूर्वानुमान','मैच चर्चा','घरेलू टीम के गोल','मेहमान टीम के गोल','स्कोर की पुष्टि करें (बदल नहीं सकते)','पूर्वानुमान भेजें','रीफ़्रेश करें','भाग लेने के लिए लॉग इन करें','संदेश','भेजें','जवाब दें','पसंद करें','पसंद हटाएँ','रिपोर्ट करें','म्यूट करें','साझा करें','रैंकिंग','चैंपियनशिप','दैनिक','साप्ताहिक','मासिक','सर्वकालिक'],
  };
  const m = matchLabels[lang] || matchLabels.en;
  const x = fanExtra[lang] || fanExtra.en;
  const pk = fanPickCopy[lang] || fanPickCopy.en;
  const pc = fanProfileCopy[lang] || fanProfileCopy.en;
  const cc = fanChatCopy[lang] || fanChatCopy.en;
  const lp = fanPageCopy[lang] || fanPageCopy.en;
  const appealWord={en:'Appeal',ar:'استئناف',ku:'سکاڵا',es:'Apelación',pt:'Recurso',fr:'Recours',tr:'İtiraz',fa:'اعتراض',id:'Banding',hi:'अपील'}[lang]||'Appeal';
  const num = n => { try { return new Intl.NumberFormat(lang==='ku'?'ckb':lang).format(n); } catch(e) { return String(n); } };
  const token = () => { try { return localStorage.getItem('kp_tok'); } catch(e) { return null; } };

  // ---------- small DOM helpers
  const h = (tag, attrs={}, ...kids) => {
    const el=document.createElement(tag);
    for (const [k,v] of Object.entries(attrs||{})) {
      if (v===undefined||v===null||v===false) continue;
      if (k==='class') el.className=v; else if (k==='text') el.textContent=v;
      else if (k.startsWith('on')) el.addEventListener(k.slice(2),v); else el.setAttribute(k,v===true?'':v);
    }
    for (const kid of kids.flat()) if (kid!==null&&kid!==undefined&&kid!==false) el.append(kid instanceof Node?kid:document.createTextNode(String(kid)));
    return el;
  };

  // ---------- styles (site tokens only)
  if (!document.getElementById('fan-style')) {
    const css=`
.fan-card [hidden],.fan-nav[hidden]{display:none!important}
.fan-nav{display:flex;gap:8px;overflow-x:auto;padding-block:10px;scrollbar-width:none}
.fan-nav::-webkit-scrollbar{display:none}
.fan-nav a{flex:none;display:inline-flex;align-items:center;gap:6px;min-height:36px;padding:0 14px;border-radius:999px;background:var(--sf);border:1px solid var(--line);color:var(--ink);font-weight:700;font-size:14px;text-decoration:none}
.fan-nav a:hover,.fan-nav a:focus-visible{border-color:var(--acc);color:var(--acc);outline:none}
.fan-nav a svg,.site-nav a svg{width:16px;height:16px;color:var(--acc)}
.fan-card{background:var(--sf);border:1px solid var(--line);border-radius:var(--r,16px);padding:16px;margin-block:12px;min-width:0}
.fan-card>h2{margin:0 0 12px;font-size:18px;line-height:1.25;display:flex;align-items:center;justify-content:space-between;gap:8px}
.fan-card h3{margin:16px 0 8px;font-size:15px}
.fan-note{margin:10px 0 0;padding:10px 12px;border-radius:12px;background:var(--sf2);color:var(--mute);font-size:14px;line-height:1.45}
.fan-note.ok{background:var(--accbg);color:var(--acc);font-weight:600}
.fan-note.bad{background:color-mix(in srgb,var(--bad,#d93838) 12%,transparent);color:var(--bad,#d93838);font-weight:600}
.fan-note:empty{display:none}
.fan-btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:46px;padding:0 18px;border-radius:12px;background:var(--acc);color:#fff;font:inherit;font-weight:800;font-size:15px;border:0;cursor:pointer;width:100%}
.fan-btn.ghost{background:var(--sf2);color:var(--ink)}
.fan-btn:disabled{opacity:.45;cursor:not-allowed}
.fan-btn:focus-visible,.fan-icon:focus-visible,.fan-seg button:focus-visible,.fan-tabs button:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.fan-teams{display:grid;gap:10px}
.fan-team{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:12px;padding:10px 12px;background:var(--sf2);border-radius:12px}
.fan-team b{font-size:15px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fan-step{display:inline-flex;align-items:center;gap:6px}
.fan-step button{width:40px;height:40px;border-radius:10px;background:var(--sf);border:1px solid var(--line);color:var(--ink);font-size:20px;font-weight:700;cursor:pointer}
.fan-step input{width:52px;height:44px;text-align:center;font:inherit;font-size:20px;font-weight:800;border:1px solid var(--line);border-radius:10px;background:var(--sf);color:var(--ink);-moz-appearance:textfield}
.fan-step input::-webkit-outer-spin-button,.fan-step input::-webkit-inner-spin-button{-webkit-appearance:none;margin:0}
.fan-check{display:flex;align-items:flex-start;gap:10px;margin:12px 0;font-size:14px;line-height:1.4;cursor:pointer}
.fan-check input{width:20px;height:20px;flex:none;accent-color:var(--acc);margin:0}
.fan-seg.two{grid-template-columns:1fr 1fr}
.fan-opts{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-bottom:4px}
.fan-opt{display:grid;gap:4px;justify-items:center;align-content:center;min-height:72px;padding:8px 6px;border-radius:12px;border:1.5px solid var(--line);background:var(--sf2);color:var(--ink);font:inherit;font-weight:800;font-size:13px;line-height:1.25;cursor:pointer;text-align:center;overflow-wrap:anywhere}
.fan-opt small{font-size:12px;color:var(--mute)}
.fan-opt[aria-pressed="true"]{border-color:var(--acc);background:var(--accbg);color:var(--acc)}
.fan-rules{margin:8px 0;font-size:12px;color:var(--mute);line-height:1.5}
.fan-mine{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:12px;border-radius:12px;background:var(--accbg);color:var(--acc);font-weight:700}
.fan-mine strong{font-size:22px;font-variant-numeric:tabular-nums}
.fan-split{margin-top:14px}
.fan-split .bar{display:flex;height:10px;border-radius:999px;overflow:hidden;background:var(--sf2)}
.fan-split .bar i{display:block;height:100%}
.fan-split .leg{display:flex;justify-content:space-between;gap:8px;margin-top:8px;font-size:13px;color:var(--mute);font-variant-numeric:tabular-nums}
.fan-split .leg b{color:var(--ink)}
.fan-msgs{display:grid;gap:8px;max-height:380px;overflow-y:auto;margin-bottom:12px}
.fan-msg{padding:10px 12px;background:var(--sf2);border-radius:12px;font-size:15px;overflow-wrap:anywhere}
.fan-msg header{display:flex;justify-content:space-between;gap:8px;font-size:12px;color:var(--mute);margin-bottom:4px}
.fan-msg header a{color:var(--acc);font-weight:700;text-decoration:none}
.fan-msg p{margin:0;white-space:pre-wrap}
.fan-acts{display:flex;gap:4px;margin-top:6px;flex-wrap:wrap}
.fan-icon{min-height:32px;padding:0 10px;border-radius:8px;background:transparent;border:1px solid var(--line);color:var(--mute);font:inherit;font-size:12px;font-weight:700;cursor:pointer}
.fan-icon:hover{color:var(--acc);border-color:var(--acc)}
.fan-compose{display:grid;gap:8px}
.fan-compose textarea,.fan-field input,.fan-field select,.fan-field textarea,.fan-search{width:100%;box-sizing:border-box;border:1px solid var(--line);border-radius:12px;background:var(--sf2);color:var(--ink);padding:10px 12px;font:inherit;font-size:16px}
.fan-compose textarea{min-height:64px;resize:vertical}
.fan-compose textarea:disabled{opacity:.55}
.fan-field{display:grid;gap:6px;margin-bottom:12px;font-size:13px;font-weight:700;color:var(--mute)}
.fan-field small{font-weight:500}
.fan-seg{display:grid;grid-template-columns:repeat(4,1fr);gap:4px;padding:4px;background:var(--sf2);border-radius:12px;margin-bottom:12px}
.fan-seg button{min-height:36px;border-radius:9px;border:0;background:transparent;color:var(--mute);font:inherit;font-size:13px;font-weight:700;cursor:pointer}
.fan-seg button[aria-pressed="true"]{background:var(--sf);color:var(--acc);box-shadow:0 1px 3px #0002}
.fan-table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:14px}
.fan-table th{font-size:12px;color:var(--mute);font-weight:700;text-align:start;padding:6px 8px;border-bottom:1px solid var(--line)}
.fan-table td{padding:10px 8px;border-bottom:1px solid var(--line)}
.fan-table tr.me td{background:var(--accbg);font-weight:800;color:var(--acc)}
.fan-table td:last-child,.fan-table th:last-child{text-align:end}
.fan-tabs{display:flex;gap:6px;overflow-x:auto;margin:4px 0 12px;padding-bottom:2px;scrollbar-width:none}
.fan-tabs::-webkit-scrollbar{display:none}
.fan-tabs button{flex:none;min-height:38px;padding:0 14px;border-radius:999px;border:1px solid var(--line);background:var(--sf);color:var(--ink);font:inherit;font-size:13px;font-weight:700;cursor:pointer}
.fan-tabs button[aria-selected="true"]{background:var(--acc);border-color:var(--acc);color:#fff}
.fan-chat{padding:0;overflow:hidden}
.fan-chat>*:not(.fan-live){margin-inline:16px}
.fan-live{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:8px;padding:16px;background:var(--sf2);border-bottom:1px solid var(--line)}
.fan-side{display:flex;flex-direction:column;align-items:center;gap:6px;text-align:center;font-weight:800;font-size:14px;min-width:0}
.fan-side span:last-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:100%}
.fan-crest{width:52px;height:52px;border-radius:14px;background:var(--sf);border:1px solid var(--line);display:grid;place-items:center;font-weight:800;font-size:12px}
.fan-crest img{width:38px;height:38px;object-fit:contain}
.fan-mid{display:flex;flex-direction:column;align-items:center;gap:4px}
.fan-score{font-size:28px;font-weight:900;white-space:nowrap;display:flex;gap:8px}
.fan-min{font-size:13px;font-weight:800;color:var(--acc)}
.fan-badge{font-size:11px;font-weight:800;padding:3px 8px;border-radius:999px;background:var(--sf);color:var(--mute);min-height:1em}
.fan-badge:empty{display:none}
.fan-badge.on{background:#e5484d1a;color:#e5484d}
.fan-chat-h{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:14px}
.fan-chat-h h2{display:flex;align-items:center;gap:8px;margin:0}
.fan-chat-h h2 svg{width:20px;height:20px;color:var(--acc)}
.fan-online{font-size:12px;font-weight:700;color:#1f9d55;white-space:nowrap}
.fan-chat .fan-msgs{display:flex;flex-direction:column;gap:10px;max-height:440px;overflow-y:auto;padding:12px 2px;margin-top:8px}
.fan-msg{display:flex;gap:8px;align-items:flex-start;border:0!important;padding:0!important;background:none!important}
.fan-bubble.fan-vipmsg{background:linear-gradient(135deg,#f2c14e2e,#d4a01714)!important;border-color:#e0b43a!important;box-shadow:0 2px 10px #d4a01726}
.fan-msg .fan-ava{width:36px;height:36px;border-radius:50%;flex:none;display:grid;place-items:center;font-weight:900;font-size:14px;color:var(--ac);background:var(--sf2);box-shadow:inset 0 0 0 2px var(--ac)}
.fan-bubble{flex:1;min-width:0;background:var(--sf2);border:1px solid var(--line);border-radius:14px;padding:8px 12px}
.fan-msg.mine .fan-bubble{background:var(--accbg,var(--sf2));border-color:var(--acc)}
.fan-bubble header{display:flex;justify-content:space-between;gap:8px;align-items:center;font-size:13px}
.fan-who{display:flex;align-items:center;gap:6px;min-width:0;font-weight:800}
.fan-who a,.fan-who b{text-decoration:none;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fan-title{font-size:12px;padding:1px 6px;border-radius:999px;background:var(--sf);border:1px solid var(--line)}
.fan-title.vip{background:linear-gradient(135deg,#f7d774,#d4a017);border-color:#c99a1e;color:#3d2a00;font-weight:800}
.fan-ref h2{margin-top:0}.fan-ref-link{display:flex;gap:8px;margin:12px 0}.fan-ref-link input{flex:1;min-width:0;padding:10px 12px;border:1px solid var(--line);border-radius:12px;font:inherit;background:var(--sf2);color:var(--ink)}
.fan-ref-link .fan-btn{width:auto;white-space:nowrap}.fan-ref-bar{height:10px;border-radius:99px;background:var(--sf2);border:1px solid var(--line);overflow:hidden;margin-top:14px}
.fan-ref-bar i{display:block;height:100%;background:linear-gradient(90deg,var(--acc),#7cb518);border-radius:99px}
.fan-ref-note{color:var(--mute);font-size:13px;margin:6px 0}.fan-ref-stats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:12px 0 4px}
.fan-ref-stats div{background:var(--sf2);border:1px solid var(--line);border-radius:12px;padding:10px;text-align:center;display:grid;gap:2px}
.fan-ref-stats b{font-size:22px;color:var(--acc)}.fan-ref-stats span{font-size:12px;color:var(--mute)}
.fan-bubble time{font-size:11px;color:var(--mute);flex:none}
.fan-bubble p{margin:4px 0 2px;font-size:15px;line-height:1.45;overflow-wrap:anywhere}
.fan-quote{font-size:12px;color:var(--mute);border-inline-start:3px solid var(--acc);padding-inline-start:6px;margin-top:4px}
.fan-acts{display:flex;gap:4px;flex-wrap:wrap;margin-top:2px}
.fan-act{border:0;background:none;color:var(--mute);font:inherit;font-size:12px;font-weight:700;padding:4px 6px;border-radius:8px;cursor:pointer}
.fan-act:hover{background:var(--sf);color:var(--ink)}
.fan-chat .fan-compose{display:block;margin-top:8px}
.fan-inputrow{display:flex;align-items:center;gap:6px;border:1px solid var(--line);background:var(--sf);border-radius:999px;padding:4px 4px 4px 14px}
[dir=rtl] .fan-inputrow{padding:4px 14px 4px 4px}
.fan-inputrow input{flex:1;min-width:0;border:0;background:none;font:inherit;font-size:15px;color:var(--ink);outline:none;min-height:40px}
.fan-send{width:42px;height:42px;border-radius:50%;border:0;background:var(--acc);color:#fff;display:grid;place-items:center;cursor:pointer;flex:none}
.fan-send svg{width:18px;height:18px}
[dir=rtl] .fan-send svg{transform:scaleX(-1)}
.fan-send:disabled{opacity:.5}
.fan-count{display:block;text-align:end;font-size:11px;color:var(--mute);margin-top:4px}
.fan-share{border-top:1px solid var(--line);margin-top:12px!important;padding:12px 0 16px}
.fan-share h3{margin:0 0 10px;font-size:15px}
.fan-sh-row{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px}
.fan-sh{display:flex;flex-direction:column;align-items:center;gap:4px;text-decoration:none;color:var(--ink);font-size:11px;font-weight:700;background:none;border:0;font-family:inherit;cursor:pointer;padding:0}
.fan-sh i{width:44px;height:44px;border-radius:14px;background:var(--b);color:#fff;display:grid;place-items:center;font-size:18px;font-weight:900}
.fan-champs{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px}
.fan-champ{background:linear-gradient(160deg,#f2c14e1f,transparent 70%),var(--sf2);border:1px solid var(--line);border-radius:16px;padding:14px;text-align:center}
.fan-champ i{display:block;font-style:normal;font-size:26px}.fan-champ b{display:block;font-size:28px;color:#b8860b;font-weight:900}
.fan-champ span{font-size:12px;color:var(--mute);font-weight:700}
.fan-chist{margin-top:10px;display:grid;gap:2px}
.fan-chist div{display:flex;align-items:center;gap:10px;padding:10px 4px;border-bottom:1px solid var(--line)}
.fan-chist i{font-style:normal;font-size:18px}.fan-chist span{flex:1;display:flex;flex-direction:column}
.fan-chist small{color:var(--mute)}.fan-chist em{font-style:normal;color:var(--acc);font-weight:800;font-size:13px}
.fan-chat{padding:0!important;overflow:visible}
.fan-chat>*:not(.fan-live){margin-inline:0}
.fan-chatbox{display:flex;flex-direction:column;height:min(78vh,720px);min-height:460px;border-radius:var(--r,16px);overflow:hidden;background:var(--sf);border-bottom:1px solid var(--line)}
.fan-chatbox.full{position:fixed;inset:0;z-index:1000;height:100dvh;min-height:0;border-radius:0;border:0}
html.fan-lock,html.fan-lock body{overflow:hidden}
.fan-chatbox .fan-chat-h h2{font-size:17px}
.fan-chatbox .fan-chat-h{margin:0;padding:12px 14px;background:var(--sf);border-bottom:1px solid var(--line);flex:none}
.fan-chat-tools{display:flex;align-items:center;gap:10px}
.fan-expand{width:36px;height:36px;border-radius:50%;border:1px solid var(--line);background:var(--sf2);color:var(--ink);font-size:16px;cursor:pointer;display:grid;place-items:center}
.fan-chatbox .fan-live{flex:none;padding:10px 14px;gap:6px;grid-template-columns:1fr auto 1fr}
.fan-chatbox .fan-side{flex-direction:row;gap:8px;font-size:13px}
.fan-chatbox .fan-live .fan-side:last-child{flex-direction:row-reverse}
.fan-chatbox .fan-side span:last-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
.fan-chatbox .fan-crest{width:34px;height:34px;border-radius:10px;flex:none}
.fan-chatbox .fan-crest img{width:26px;height:26px}
.fan-chatbox .fan-score{font-size:22px}
.fan-chatbox .fan-min{font-size:11px}
.fan-chat .fan-msgs{flex:1;max-height:none!important;margin:0!important;padding:14px 12px!important;overflow-y:auto;display:flex;flex-direction:column;gap:6px;
 background-color:var(--sf2);background-image:radial-gradient(color-mix(in srgb,var(--acc) 10%,transparent) 1px,transparent 1px);background-size:18px 18px}
.fan-msg{max-width:min(82%,560px)}
.fan-msg.mine{align-self:flex-end;flex-direction:row-reverse}
.fan-msg .fan-bubble{background:var(--sf);border:0;border-radius:4px 16px 16px 16px;box-shadow:0 1px 1px #0000001a;padding:6px 10px 4px}
[dir=rtl] .fan-msg .fan-bubble{border-radius:16px 4px 16px 16px}
.fan-msg.mine .fan-bubble{background:color-mix(in srgb,var(--acc) 16%,var(--sf));border:0;border-radius:16px 4px 16px 16px}
[dir=rtl] .fan-msg.mine .fan-bubble{border-radius:4px 16px 16px 16px}
.fan-msg.mine .fan-who{display:none}
.fan-bubble header{margin-bottom:0}
.fan-bubble p{font-size:15.5px;margin:2px 0}
.fan-bubble time{align-self:flex-end}
.fan-msg .fan-acts{opacity:.75}
.fan-sys{margin:auto;text-align:center}.fan-sys span{display:inline-block;background:var(--sf);color:var(--mute);font-size:13px;font-weight:700;padding:8px 14px;border-radius:12px;box-shadow:0 1px 1px #0000001a}
.fan-chatbox .fan-note:empty{display:none}
.fan-chatbox>.fan-note{margin:0;padding:6px 14px;flex:none}
.fan-chat .fan-compose{flex:none;margin:0!important;padding:8px 10px calc(8px + env(safe-area-inset-bottom));background:var(--sf);border-top:1px solid var(--line)}
.fan-chat .fan-compose .fan-note{margin:0 4px 6px}
.fan-chat .fan-count{display:none}
.fan-chat-foot{padding:4px 16px 0}
.mc-body[hidden],.fan-card[hidden]{display:none!important}
.fan-open{display:inline-block;font-size:11px;font-weight:800;padding:3px 9px;border-radius:999px;background:var(--sf2);color:var(--mute);margin-top:4px}
.fan-open.on{background:#1f9d551a;color:#1f9d55}
.fan-dot{width:8px;height:8px;border-radius:50%;background:var(--line);display:inline-block;margin-inline-end:6px}
.mc-nav a[data-fan-tab]{display:inline-flex!important;align-items:center}
.fan-live-tab .fan-dot{background:#1f9d55;box-shadow:0 0 0 0 #1f9d5580;animation:fanpulse 1.6s infinite}
@keyframes fanpulse{70%{box-shadow:0 0 0 7px #1f9d5500}100%{box-shadow:0 0 0 0 #1f9d5500}}
.fan-sys.goal span{background:#1f9d55;color:#fff;font-size:14px}
.fan-msg.pending .fan-bubble{opacity:.75;border:1px dashed var(--acc)!important}.fan-pending{font-size:11px;color:var(--mute);font-weight:700}
.t3h{display:flex;align-items:center;gap:6px;margin:0 0 12px;font-size:17px}
.t3{list-style:none;margin:0;padding:0;display:grid;gap:8px}
.t3 li{display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:14px;background:var(--sf2);border:1px solid var(--line)}
.t3 li.p1{background:linear-gradient(90deg,#f2c14e29,var(--sf2) 70%);border-color:#f2c14e80}
.t3 li.me{outline:2px solid var(--acc)}
.t3m{font-size:22px;width:28px;text-align:center}
.t3a{width:38px;height:38px;border-radius:50%;display:grid;place-items:center;font-weight:900;color:var(--c);background:var(--sf);box-shadow:inset 0 0 0 3px var(--c);flex:none}
.t3n{flex:1;min-width:0;display:flex;flex-direction:column}.t3n b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.t3n small{color:var(--mute);font-size:12px}
.t3p{text-align:end;display:flex;flex-direction:column}.t3p b{font-size:20px;color:var(--acc);font-weight:900}.t3p small{color:var(--mute);font-size:11px}
.t3b{display:flex;justify-content:center;align-items:center;min-height:42px;margin-top:12px;border-radius:12px;background:var(--accbg,var(--sf2));color:var(--acc);font-weight:800;text-decoration:none}
.t3e{color:var(--mute);margin:0 0 4px;line-height:1.5}
.fan-lead{font-size:16px;color:var(--mute);margin:0 0 14px;line-height:1.6}
.fan-two{display:grid;gap:12px;margin-top:12px}@media(min-width:720px){.fan-two{grid-template-columns:1fr 1fr}}
.fan-rules-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.fan-rule{background:var(--sf2);border-radius:12px;padding:12px}.fan-rule b{display:block;font-size:24px;color:var(--acc);font-weight:900}.fan-rule span{font-size:13px;color:var(--mute);font-weight:600}
.fan-reward{display:flex;align-items:center;gap:12px;padding:12px;background:var(--sf2);border-radius:12px;margin-bottom:8px;font-weight:700}.fan-reward i{font-style:normal;font-size:26px}
#fan-profile-page,#fan-leaderboard-page{max-width:1000px;margin-inline:auto}
.fan-hero{background:var(--sf);color:var(--ink);border:1px solid var(--line);border-radius:20px;padding:20px;margin-bottom:12px;box-shadow:0 6px 24px #0000000d}
.fan-hero-top{display:flex;align-items:center;gap:14px;padding-bottom:16px;margin-bottom:16px;border-bottom:1px solid var(--line)}
.fan-ava{width:64px;height:64px;border-radius:50%;display:grid;place-items:center;flex:none;background:var(--sf2);color:var(--ac,var(--acc));font-weight:900;font-size:26px;box-shadow:inset 0 0 0 3px currentColor}
.fan-hero-id{flex:1;min-width:0}.fan-hero-id b{display:block;font-size:22px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fan-hero-id span{display:block;font-size:13px;color:var(--mute);margin-top:3px}
.fan-trophy{font-size:28px;flex:none}
.fan-tiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.fan-hero.dark{position:relative;overflow:hidden;text-align:center;color:#fff;border:0;border-radius:26px;padding:26px 18px 20px;background:radial-gradient(120% 90% at 50% -20%,#2b4a17 0,#0e1310 62%)}
.fan-hero.dark:before{content:"";position:absolute;inset:auto -30% -60% -30%;height:90%;background:radial-gradient(closest-side,#c6ff3d22,transparent);pointer-events:none}
.fan-hero.dark .fan-hero-top{flex-direction:column;border:0;padding:0;margin:0 0 16px;position:relative}
.fan-hero.dark .fan-ava{width:92px;height:92px;font-size:40px;background:#ffffff10;box-shadow:0 0 0 4px var(--ac),0 0 30px color-mix(in srgb,var(--ac) 45%,transparent);color:var(--ac)}
.fan-hero.dark .fan-hero-id b{font-size:26px;color:#fff;margin-top:6px}.fan-hero.dark .fan-hero-id span{color:#ffffffb3}
.fan-hero.dark .fan-trophy{display:none}.fan-hero.dark .fan-tiles{position:relative}
.fan-hero.dark .fan-tile{background:#ffffff0f;border-color:#ffffff1f;text-align:center}.fan-hero.dark .fan-tile b{color:#c6ff3d}.fan-hero.dark .fan-tile span{color:#ffffffb3}
#fan-profile-page .fan-card{border-radius:22px;padding:18px;box-shadow:0 4px 18px #0000000a}
#fan-profile-page .fan-card>h2,#fan-profile-page .fan-card>h3{display:flex;align-items:center;gap:8px;font-size:17px;font-weight:900;margin:0 0 14px}
#fan-profile-page .fan-btn{display:block;width:100%;padding:13px;border:0;border-radius:16px;background:#c6ff3d;color:#0e1310;font:inherit;font-weight:900;font-size:15px;text-align:center;cursor:pointer;margin-top:12px}
#fan-profile-page .fan-btn.ghost{background:var(--sf);color:var(--ink);border:1px solid var(--line)}
#fan-profile-page .fan-tile{border-radius:16px}
#fan-profile-page .fan-tile.qlv b{white-space:normal;font-size:16px;line-height:1.25}
#fan-profile-page .fan-qz{background:linear-gradient(135deg,#f5ffe0,var(--sf) 60%);border-color:#c6ff3d80}
#fan-profile-page .fan-qz .fan-tile b{color:#1f7a4c}
#fan-profile-page .fan-field input{border-radius:14px;padding:13px 14px;font-size:15px}
#fan-profile-page .fan-swatches{gap:14px;flex-wrap:wrap}
#fan-profile-page .fan-swatches i{display:block;width:38px;height:38px;border-radius:50%;box-shadow:0 0 0 3px var(--sf),0 0 0 4px var(--line);transition:.15s}
#fan-profile-page .fan-swatches input:checked+i{box-shadow:0 0 0 3px var(--sf),0 0 0 6px #16241b;transform:scale(1.05)}
#fan-profile-page .fan-toggle{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:14px 2px;border-bottom:1px solid var(--line);font-size:14.5px;font-weight:600;cursor:pointer}
#fan-profile-page .fan-toggle input{appearance:none;-webkit-appearance:none;position:relative;flex:none;width:48px;height:28px;margin:0;border-radius:999px;background:#c9cfcb;cursor:pointer;transition:.2s}
#fan-profile-page .fan-toggle input:after{content:"";position:absolute;top:3px;inset-inline-start:3px;width:22px;height:22px;border-radius:50%;background:#fff;box-shadow:0 1px 3px #0003;transition:.2s}
#fan-profile-page .fan-toggle input:checked{background:#2faf62}#fan-profile-page .fan-toggle input:checked:after{inset-inline-start:23px}
#fan-profile-page .fan-toggle input:disabled{opacity:.4;cursor:not-allowed}
#fan-profile-page .fan-ref{background:linear-gradient(135deg,#fff6da,var(--sf) 60%);border-color:#f2c14e80}
#fan-profile-page .fan-ref-link input{border-radius:14px;padding:12px 14px}#fan-profile-page .fan-ref-link .fan-btn{margin:0;width:auto;padding:0 18px}
#fan-profile-page .fan-sh-row{display:flex;gap:10px;margin-top:4px}
#fan-profile-page .fan-ref-stats div{border-radius:16px}
.fan-act-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}@media(min-width:720px){.fan-act-grid{grid-template-columns:repeat(4,minmax(0,1fr))}}
.fan-act-grid>*{display:block;border-radius:16px;padding:12px;background:var(--sf2);border:1px solid var(--line)}.fan-act-grid i{font-style:normal;font-size:18px}
.fan-act-grid b{display:block;font-size:22px;font-weight:900;margin-top:4px}.fan-act-grid span{display:block;color:var(--mute);font-size:12px;margin-top:2px}
@media(min-width:720px){.fan-tiles{grid-template-columns:repeat(4,minmax(0,1fr))}}
.fan-tile{background:var(--sf2);border:1px solid var(--line);border-radius:14px;padding:14px;min-width:0}
.fan-tile span{display:block;font-size:12px;color:var(--mute);font-weight:700}
.fan-tile b{display:block;font-size:26px;color:var(--acc);margin-top:4px;font-weight:900;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fan-board{background:var(--sf);color:var(--ink);border:1px solid var(--line);border-radius:20px;padding:18px;box-shadow:0 6px 24px #0000000d}
.fan-board .fan-seg{margin-bottom:14px}
.fan-board{position:relative;overflow:hidden}
.fan-board h2{display:flex;align-items:center;gap:8px;font-size:18px;margin:0 0 12px}
.fan-pod.empty{opacity:.55}.fan-pod.empty .ava{box-shadow:inset 0 0 0 2px var(--line);color:var(--mute)}
.fan-pod.empty .step{background:repeating-linear-gradient(135deg,var(--sf2) 0 10px,var(--line) 10px 20px)!important;color:var(--mute)}
.fan-pod .step{box-shadow:inset 0 -6px 0 #0000001a}
.fan-pod.p1 .ava{width:66px;height:66px;font-size:26px;position:relative}
.fan-pod.p1 .ava:after{content:"👑";position:absolute;top:-18px;inset-inline-start:50%;transform:translateX(-50%);font-size:20px}
.fan-board .fan-rows{list-style:none;margin:6px 0 0;padding:0;display:grid;gap:6px}
.fan-board .fan-rows li{display:grid;grid-template-columns:34px 36px minmax(0,1fr) auto;align-items:center;gap:10px;padding:8px 10px;border-radius:14px;background:var(--sf2)}
.fan-board .fan-rows li.me{background:var(--accbg,#e3f5ec);box-shadow:inset 0 0 0 2px var(--acc)}
.fan-board .fan-rows .n{font-weight:900;color:var(--mute);text-align:center;font-variant-numeric:tabular-nums}
.fan-board .fan-rows .a{width:36px;height:36px;border-radius:50%;display:grid;place-items:center;font-weight:900;background:var(--sf);color:var(--acc);box-shadow:inset 0 0 0 2px var(--line)}
.fan-board .fan-rows .w{font-weight:800;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fan-board .fan-rows .p{font-weight:900;color:var(--acc);background:var(--sf);border-radius:999px;padding:4px 12px;font-variant-numeric:tabular-nums}
.fan-lb-hero{position:relative;overflow:hidden;border-radius:24px;padding:24px 20px;margin-bottom:12px;color:#fff;
background:radial-gradient(120% 140% at 100% 0,#2b4a12 0,#0c100d 55%)}
.fan-lb-hero:after{content:"🏆";position:absolute;inset-inline-end:-8px;bottom:-26px;font-size:130px;opacity:.12;transform:rotate(-12deg)}
.fan-lb-hero .b{display:inline-flex;gap:6px;align-items:center;background:#c6ff3d;color:#0c100d;font-weight:900;font-size:12px;letter-spacing:.08em;border-radius:999px;padding:6px 12px}
.fan-lb-hero h1{font-size:clamp(28px,6vw,40px);margin:12px 0 6px;line-height:1.1}
.fan-lb-hero p{margin:0 0 16px;color:#ffffffc4;line-height:1.6;max-width:560px}
.fan-lb-hero .chips{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:16px}
.fan-lb-hero .chips span{display:inline-flex;align-items:center;gap:6px;padding:8px 12px;border-radius:999px;background:#ffffff14;border:1px solid #ffffff26;font-weight:800;font-size:13px}
.fan-lb-hero a.cta{display:inline-flex;align-items:center;gap:8px;min-height:46px;padding:0 20px;border-radius:999px;background:#c6ff3d;color:#0c100d;font-weight:900;text-decoration:none}
.fan-rules-grid .fan-rule{position:relative;padding:14px 14px 14px 14px;border:1px solid var(--line)}
.fan-rule i{font-style:normal;font-size:22px;display:block;margin-bottom:6px}
.fan-rule.r5{background:linear-gradient(135deg,#e7f9d0,var(--sf2))}.fan-rule.r3{background:linear-gradient(135deg,#dff1ff,var(--sf2))}
.fan-rule.r2{background:linear-gradient(135deg,#fff3d6,var(--sf2))}.fan-rule.r0 b{color:var(--mute)}
.fan-reward{border:1px solid var(--line)}.fan-reward.gold{background:linear-gradient(135deg,#fff1c7,var(--sf2))}.fan-reward.crown{background:linear-gradient(135deg,#efe3ff,var(--sf2))}
.fan-reward i{width:46px;height:46px;border-radius:14px;display:grid;place-items:center;background:var(--sf)}
.fan-podium{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;align-items:end;margin:10px 0 16px;max-width:560px;margin-inline:auto}
.fan-pod{text-align:center;min-width:0}
.fan-pod .ava{width:52px;height:52px;margin:0 auto 6px;border-radius:50%;display:grid;place-items:center;font-weight:900;font-size:20px;background:var(--sf2);box-shadow:inset 0 0 0 3px currentColor}
.fan-pod .who{font-size:14px;font-weight:800;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fan-pod .pts{font-size:15px;font-weight:900;color:var(--acc);margin:2px 0 8px}
.fan-pod .step{border-radius:12px 12px 4px 4px;display:grid;place-items:center;font-size:32px;font-weight:900;color:#fff}
.fan-pod.p1 .step{height:110px;background:linear-gradient(#f2c14e,#c99a1e)}.fan-pod.p2 .step{height:84px;background:linear-gradient(#c9d1d6,#98a3aa)}.fan-pod.p3 .step{height:64px;background:linear-gradient(#e0a370,#b87333)}
.fan-pod.p1 .ava{color:#c99a1e}.fan-pod.p2 .ava{color:#98a3aa}.fan-pod.p3 .ava{color:#b87333}
.fan-board table{width:100%;border-collapse:collapse;font-size:15px}
.fan-board th{color:var(--mute);font-weight:700;font-size:12px;text-align:start;padding:8px 6px;border-bottom:1px solid var(--line)}
.fan-board td{padding:12px 6px;border-bottom:1px solid var(--line)}
.fan-board td.pt{color:var(--acc);font-weight:900;text-align:end}.fan-board th.pt{text-align:end}
.fan-board tr.me td{background:var(--accbg,var(--sf2));font-weight:800}.fan-board td.pos{color:var(--mute);font-variant-numeric:tabular-nums;width:3.2em}
.fan-stats{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-bottom:12px}
.fan-stat{padding:12px;border-radius:12px;background:var(--sf2);min-width:0}
.fan-stat span{display:block;font-size:12px;color:var(--mute);font-weight:700}
.fan-stat b{display:block;font-size:18px;margin-top:2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fan-badges{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}
.fan-badges span{padding:6px 10px;border-radius:999px;background:var(--goldbg,var(--sf2));color:var(--gold,var(--ink));font-size:12px;font-weight:800}
.fan-swatches{display:flex;gap:10px}
.fan-swatches label{cursor:pointer}
.fan-swatches input{position:absolute;opacity:0;pointer-events:none}
.fan-swatches i{display:block;width:34px;height:34px;border-radius:50%;border:3px solid transparent;box-shadow:inset 0 0 0 2px #0002}
.fan-swatches input:checked+i{border-color:var(--ink)}
.fan-swatches input:focus-visible+i{outline:2px solid var(--acc);outline-offset:2px}
.fan-toggle{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 0;border-bottom:1px solid var(--line);font-size:14px;cursor:pointer}
.fan-toggle input{width:20px;height:20px;accent-color:var(--acc);flex:none}
.fan-list{list-style:none;margin:0;padding:0;display:grid;gap:8px}
.fan-list li{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 12px;border-radius:12px;background:var(--sf2);font-size:14px;min-width:0}
.fan-list li a{color:var(--ink);text-decoration:none;font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fan-list li small{color:var(--mute);display:block;font-weight:500}
.fan-list li .pts{flex:none;font-weight:800;color:var(--acc);font-variant-numeric:tabular-nums}
.fan-pick{display:grid;gap:6px;max-height:240px;overflow-y:auto;margin:8px 0 12px}
.fan-pick label{display:flex;align-items:center;gap:10px;padding:8px 10px;border-radius:10px;background:var(--sf2);font-size:14px;cursor:pointer}
.fan-pick label:has(input:checked){background:var(--accbg);color:var(--acc);font-weight:700}
.fan-pick input{width:18px;height:18px;accent-color:var(--acc);flex:none}
.fan-pick img{width:22px;height:22px;object-fit:contain;flex:none}
.fan-empty{color:var(--mute);font-size:14px;text-align:center;padding:16px 8px}
#fan-account .fan-card{margin:0 0 12px;padding:14px}
`;
    document.head.append(h('style',{id:'fan-style',text:css}));
  }

  // ---------- data helpers (public snapshot already on the page)
  let snapshot=typeof D!=='undefined'&&D?D:null;
  async function data(){
    if(snapshot) return snapshot;
    try{ snapshot=await (await fetch('/data.json',{cache:'no-store'})).json(); }catch(e){ snapshot={teams:{},leagues:{},matches:[],past:[]}; }
    return snapshot;
  }
  const teamName=(d,k)=>((d.teams||{})[k]||[String(k)])[0];
  const leagueName=(d,k)=>((d.leagues||{})[k]||{}).name||String(k);
  const fixtureMap=d=>Object.fromEntries([...(d.past||[]),...(d.matches||[])].map(r=>[String(r.id),r]));
  const fmtDate=s=>{ try { return new Date(s).toLocaleString(lang==='ku'?'ckb':lang,{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}); } catch(e) { return s; } };
  const fmtDay=s=>{ try { return new Date(s).toLocaleDateString(lang==='ku'?'ckb':lang,{day:'numeric',month:'short',year:'numeric'}); } catch(e) { return s; } };
  const matchHref=id=>(lang==='en'?'':'/lang/'+lang)+'/match/'+id;

  const errorText=(detail)=>{
    const known={
      'policies_unpublished':x[39],'legal_renewal_required':window.POLICIES?.renew_notice||'⚠️ …',
      'An immutable prediction already exists':x[40],'Predictions are closed':x[2],
      'Fresh official fixture timing is required':x[3],'Verified kickoff is required':x[3],
      'discussion_opens_later':x[5],'discussion_closed':x[6],'discussion_unverified':x[7],
    };
    return known[detail]||(typeof detail==='string'?detail:x[34]);
  };
  async function api(path, method='GET', body) {
    const auth = token();
    const res = await fetch('/api/community'+path, {
      method, cache:'no-store',
      headers:{...(auth?{Authorization:'Bearer '+auth}:{}), ...(body===undefined?{}:{'Content-Type':'application/json'})},
      body:body===undefined?undefined:JSON.stringify(body),
    });
    let payload=null; try { payload=await res.json(); } catch(e) {}
    if (!res.ok) {
      if (payload?.detail==='legal_renewal_required') renewPrompt();
      const err=new Error(errorText(payload?.detail)); err.code=payload?.detail; err.status=res.status; throw err;
    }
    return payload;
  }
  // Updated site terms: let a signed-in member accept them right here, then try again.
  async function renewPrompt(){
    if(document.querySelector('.fan-renew'))return;
    let P=window.POLICIES||null;
    if(!P||!P.version){try{const r=await fetch('/api/legal/policies?lang='+encodeURIComponent(lang),{cache:'no-store'});if(r.ok)P=await r.json()}catch(_){}}
    if(!P||!P.version||document.querySelector('.fan-renew'))return;
    window.POLICIES=window.POLICIES||P;
    document.querySelectorAll('.fan-note').forEach(n=>{if(n.textContent==='⚠️ …')n.textContent=P.renew_notice||''});
    const pre=lang==='en'?'':'/lang/'+lang;
    const esc2=v=>String(v??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
    const link=k=>{const l=(P.links||{})[k]||[pre+'/legal/'+k,k];return `<a href="${esc2(l[0])}" target="_blank" rel="noopener">${esc2(l[1])}</a>`};
    const box=document.createElement('div');box.className='fan-renew';box.setAttribute('role','dialog');
    box.innerHTML=`<style>.fan-renew{position:fixed;inset:auto 12px calc(12px + env(safe-area-inset-bottom)) 12px;z-index:80;background:var(--sf,#fff);color:var(--ink,#111);
      border:1px solid var(--line,#e6e9ed);border-radius:18px;padding:16px;box-shadow:0 18px 50px #0004;max-width:520px;margin:0 auto;font-size:14px;line-height:1.5}
      .fan-renew label{display:flex;gap:10px;align-items:flex-start;margin:10px 0}.fan-renew input{width:20px;height:20px;flex:none;margin-top:2px}
      .fan-renew .go{width:100%;padding:12px;border:0;border-radius:12px;background:var(--acc,#00875a);color:#fff;font-weight:800;font-size:15px}
      .fan-renew .x{float:inline-end;border:0;background:none;font-size:20px;line-height:1;color:var(--mute,#666)}.fan-renew .m{color:#c0392b;min-height:1em;margin:6px 0 0}</style>
      <button class="x" type="button" aria-label="×">×</button><b></b><label><input type="checkbox"><span class="t"></span></label>
      <button class="go" type="button"></button><p class="m"></p>`;
    box.querySelector('b').textContent=P.renew_notice||'';
    box.querySelector('.t').innerHTML=String(P.register||'').replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c])).replace(/\{(terms|privacy|refunds)\}/g,(_,k)=>link(k));
    box.querySelector('.go').textContent=P.renew||'OK';
    box.querySelector('.x').onclick=()=>box.remove();
    box.querySelector('.go').onclick=async e=>{
      const cb=box.querySelector('input');if(!cb.checked){box.querySelector('.m').textContent=P.register_error||'';cb.focus();return}
      e.target.disabled=true;
      try{const r=await fetch('/api/legal/renew',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token()},
            body:JSON.stringify({consent:{accepted:true,version:P.version,language:lang==='ckb'?'ku':lang}})});
        if(!r.ok)throw 0;box.remove();document.querySelectorAll('.fan-note.err,.fan-note.bad').forEach(n=>n.textContent='');}
      catch(_){e.target.disabled=false;box.querySelector('.m').textContent=x[34]||''}
    };
    document.body.appendChild(box);
  }
  const login=()=>{ const b=document.querySelector('#accBtn'); if(b) return b.click(); const a=document.querySelector('.site-nav a'); location.href=(a?a.getAttribute('href'):'/')+'#login'; };
  const note=()=>h('p',{class:'fan-note',role:'status','aria-live':'polite'});
  const say=(el,text,kind='')=>{ el.className='fan-note'+(kind?' '+kind:''); el.textContent=text||''; };
  const busy=async(button,work)=>{ button.disabled=true; try { await work(); } finally { button.disabled=false; } };

  // ---------- public profile page
  if(publicProfile){
    const level=Number(publicProfile.dataset.level);
    const lv=document.querySelector('#pf-level'), bx=document.querySelector('#pf-badges');
    if(lv) lv.textContent='★ '+(copy.levels[level-1]||'');
    if(bx){ const badges=JSON.parse(bx.dataset.badges||'[]');
      if(badges.length){ bx.textContent=''; badges.map(b=>copy.badges[profileCopy.en.badges.indexOf(b)]||b).forEach(b=>bx.append(h('span',{text:'🏅 '+b}))); } }
    return;
  }

  // ---------- section navigation (site chip style instead of plain links)
  const icon=p=>{const s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('viewBox','0 0 24 24');s.setAttribute('fill','none');s.setAttribute('stroke','currentColor');s.setAttribute('stroke-width','2');s.setAttribute('aria-hidden','true');s.innerHTML=p;return s;};
  const ICON={analysis:'<path d="M4 19V5M4 19h16M8 15l4-4 3 3 5-6"/>',rank:'<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0z"/>',pick:'<circle cx="12" cy="12" r="9"/><path d="M9 12l2 2 4-4"/>',chat:'<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/>'};
  const siteNav=document.querySelector('.site-nav');
  const nav=siteNav||h('nav',{class:'w fan-nav','aria-label':m[17]});
  const navItems=[];
  for(const [href,label,ic] of navItems) nav.append(h('a',{href},icon(ICON[ic]),label));
  if(navItems.length && !siteNav) document.querySelector('header.top')?.after(nav);
  document.querySelectorAll('footer .legalLinks').forEach(n=>{ n.innerHTML=n.innerHTML.replace(/^\s*(·\s*)+/,''); });

  // ---------- leaderboard
  function leaderboard(host, compact=false){
    const card=h('section',{class:'fan-card fan-board',id:compact?null:'fan-rankings-card'});
    const seg=h('div',{class:'fan-seg',role:'group','aria-label':m[17]});
    const body=h('div',{},h('p',{class:'fan-empty',text:x[33]}));
    const periods=['day','week','month','all'];
    const buttons=periods.map((period,i)=>h('button',{type:'button','aria-pressed':i===1?'true':'false',text:m[19+i],onclick:()=>load(period)}));
    seg.append(...buttons);
    const title=h('h2',{},'🏆 '+m[17]);
    card.append(title,seg,body);
    host.append(card);
    const who=r=>r.is_me?(r.name?r.name+' ★':x[12]+' ★'):(r.name||pc[8]+' #'+num(r.position));
    async function load(period){
      buttons.forEach((b,i)=>b.setAttribute('aria-pressed',periods[i]===period?'true':'false'));
      body.replaceChildren(h('p',{class:'fan-empty',text:x[33]}));
      try{
        const result=await api('/fan-rank/'+period);
        const list=result.rankings;
        if(!list.length){ body.replaceChildren(h('p',{class:'fan-empty',text:x[13]})); return; }
        const top=list.filter(r=>r.position<=3).slice(0,3);
        const rest=list.filter(r=>!top.includes(r));
        const pod=(r,i)=>r?h('div',{class:'fan-pod p'+(i+1)},h('div',{class:'ava',text:(who(r)[0]||'?').toUpperCase()}),h('div',{class:'who',text:who(r)}),
          h('div',{class:'pts',text:num(r.points)+' '+x[11]}),h('div',{class:'step',text:num(r.position)})):
          h('div',{class:'fan-pod empty p'+(i+1)},h('div',{class:'ava',text:'?'}),h('div',{class:'who',text:'—'}),h('div',{class:'pts',text:'\u00a0'}),h('div',{class:'step',text:num(i+1)}));
        const podium=h('div',{class:'fan-podium'},pod(top[1],1),pod(top[0],0),pod(top[2],2));
        const rows=rest.map(r=>h('li',{class:r.is_me?'me':null},h('span',{class:'n',text:num(r.position)}),h('span',{class:'a',text:(who(r)[0]||'?').toUpperCase()}),
          h('span',{class:'w',text:who(r)}),h('span',{class:'p',text:num(r.points)+' '+x[11]})));
        body.replaceChildren(podium,rows.length?h('ol',{class:'fan-rows'},rows):h('div'));
      }catch(e){ body.replaceChildren(h('p',{class:'fan-note bad',text:e.message})); }
    }
    load('week');
  }
  const publicRankings=document.querySelector('#fan-rankings');
  if(publicRankings) leaderboard(publicRankings);

  // ---------- match centre: prediction + discussion
  const match=document.querySelector('#fan-match');
  if(match){
    const mc=document.querySelector('.intel.mc');
    if(mc) mc.append(match);
    match.classList.remove('w');
    const id=match.dataset.fixture, home=match.dataset.home||'1', away=match.dataset.away||'2';

    // prediction card
    const pickCard=h('section',{class:'fan-card',id:'fan-matches-picks'});
    const pickBody=h('div'), pickNote=note();
    const split=h('div',{class:'fan-split'});
    pickCard.append(h('h2',{},m[0]),pickBody,pickNote,split);
    match.append(pickCard);
    if(location.hash==='#fan-matches-picks') setTimeout(()=>pickCard.scrollIntoView({block:'start'}),300);
    const stepper=(label)=>{
      const input=h('input',{type:'number',inputmode:'numeric',min:'0',max:'30',step:'1',value:'0','aria-label':label});
      const clamp=v=>Math.max(0,Math.min(30,Number.isFinite(v)?v:0));
      const minus=h('button',{type:'button','aria-label':'−','text':'−',onclick:()=>{input.value=clamp(input.valueAsNumber-1);}});
      const plus=h('button',{type:'button','aria-label':'+','text':'+',onclick:()=>{input.value=clamp(input.valueAsNumber+1);}});
      input.addEventListener('change',()=>{input.value=clamp(Math.round(input.valueAsNumber));});
      return {el:h('span',{class:'fan-step'},minus,input,plus),input};
    };
    function renderSplit(result){
      const p=result.percent, total=result.total||0;
      const parts=[['home','1',`var(--acc)`],['draw','X','var(--mute)'],['away','2','var(--gold,#c58b00)']];
      split.replaceChildren(h('h3',{},m[1]),
        h('div',{class:'bar',role:'img','aria-label':parts.map(([k,l])=>l+' '+(p[k]??0)+'%').join(', ')},
          parts.map(([k,,c])=>h('i',{style:`width:${total?p[k]:0}%;background:${c}`}))),
        h('div',{class:'leg'},parts.map(([k,l])=>h('span',{},l+' ',h('b',{text:total?Math.round(p[k])+'%':'—'})))),
        h('p',{class:'fan-empty',style:'padding:8px 0 0;text-align:start',text:x[4].replace('{n}',num(total))}));
    }
    async function loadPick(){
      let result;
      try{ result=await api('/fan/'+id+'/community'); }
      catch(e){ pickBody.replaceChildren(); say(pickNote,e.message,'bad'); return; }
      renderSplit(result);
      if(result.mine){
        const mm=result.mine;
        const label=mm.kind==='outcome'?(mm.home>mm.away?pk[2].replace('{t}',home):mm.home<mm.away?pk[2].replace('{t}',away):pk[3]):`${mm.home} – ${mm.away}`;
        const cc=challengeCopy[lang]||challengeCopy.en;
        const chl=result.window==='open'?h('button',{class:'fan-btn',type:'button',style:'margin-top:10px',onclick:async()=>{
          let url=location.origin+location.pathname;
          try{const r=await fetch('/api/referral',{headers:{Authorization:'Bearer '+token()}});const j=await r.json();if(j&&j.code)url+='?ref='+encodeURIComponent(j.code)}catch(e){}
          const text=cc[1].replace('{p}',label).replace('{m}',home+' – '+away);
          try{if(navigator.share){await navigator.share({title:'YALLA90',text,url});return}}catch(e){if(e&&e.name==='AbortError')return}
          try{await navigator.clipboard.writeText(text+' '+url);say(pickNote,cc[2])}catch(e){say(pickNote,url)}}},cc[0]):null;
        pickBody.replaceChildren(h('div',{class:'fan-mine'},h('span',{},x[0]),h('strong',{dir:mm.kind==='outcome'?'auto':'ltr',text:label})),
          ...(chl?[chl]:[]),h('p',{class:'fan-rules',text:pk[5]}));
        say(pickNote,x[1]); return;
      }
      if(result.window!=='open'){
        pickBody.replaceChildren(); say(pickNote,result.window==='closed'?x[2]:x[3]); return;
      }
      if(!token()){
        pickBody.replaceChildren(h('button',{class:'fan-btn',type:'button',onclick:login},m[8])); say(pickNote,''); return;
      }
      let mode='outcome', choice=null;
      const a=stepper(m[3]+' · '+home), b=stepper(m[4]+' · '+away);
      const confirm=h('input',{type:'checkbox'});
      const submit=h('button',{class:'fan-btn',type:'button',disabled:true},m[6]);
      const ready=()=>{submit.disabled=!confirm.checked||(mode==='outcome'&&!choice);};
      confirm.addEventListener('change',ready);
      const options=[['1',pk[2].replace('{t}',home)],['X',pk[3]],['2',pk[2].replace('{t}',away)]].map(([key,label])=>
        h('button',{type:'button',class:'fan-opt','aria-pressed':'false',onclick:e=>{choice=key;
          options.forEach(o=>o.setAttribute('aria-pressed',o===e.currentTarget?'true':'false'));ready();}},
          h('small',{text:key}),h('span',{text:label})));
      const outcomePanel=h('div',{class:'fan-opts',role:'group','aria-label':pk[0]},options);
      const scorePanel=h('div',{class:'fan-teams',hidden:true},h('div',{class:'fan-team'},h('b',{title:home,text:home}),a.el),h('div',{class:'fan-team'},h('b',{title:away,text:away}),b.el));
      const tabs=[['outcome',pk[0]],['score',pk[1]]].map(([key,label])=>h('button',{type:'button','aria-pressed':key===mode?'true':'false',text:label,
        onclick:()=>{mode=key;tabs.forEach((t2,i)=>t2.setAttribute('aria-pressed',['outcome','score'][i]===key?'true':'false'));
          outcomePanel.hidden=key!=='outcome';scorePanel.hidden=key!=='score';ready();}}));
      submit.addEventListener('click',()=>busy(submit,async()=>{
        say(pickNote,'');
        try{
          const body=mode==='outcome'?{kind:'outcome',outcome:choice,confirmed:confirm.checked}
            :{kind:'score',home:a.input.valueAsNumber||0,away:b.input.valueAsNumber||0,confirmed:confirm.checked};
          await api('/fan/'+id,'POST',body);
          await loadPick(); say(pickNote,x[1],'ok');
        }catch(e){ say(pickNote,e.message,'bad'); if(e.code==='An immutable prediction already exists') loadPick(); }
      }));
      pickBody.replaceChildren(h('p',{class:'fan-rules',text:pk[4]}),h('div',{class:'fan-seg two'},tabs),outcomePanel,scorePanel,
        h('label',{class:'fan-check'},confirm,h('span',{},m[5])),submit,h('p',{class:'fan-rules',text:pk[5]}));
      say(pickNote,'');
    }
    loadPick();

    // discussion card (live header, bubbles, share; site colours)
    const chatCard=h('section',{class:'fan-card fan-chat',id:'fan-matches-discussion'});
    const presence=h('span',{class:'fan-online'});
    const chatNote=note(), list=h('div',{class:'fan-msgs','aria-live':'polite'});
    const text=h('input',{type:'text',maxlength:'300',placeholder:cc[2],'aria-label':cc[2],enterkeyhint:'send'});
    const count=h('span',{class:'fan-count',text:'0/300'});
    const send=h('button',{class:'fan-send',type:'button','aria-label':m[10]},icon('<path d="M22 2 11 13"/><path d="M22 2 15 22l-4-9-9-4z"/>'));
    const replyNote=h('p',{class:'fan-note'});
    const compose=h('div',{class:'fan-compose'},replyNote,h('div',{class:'fan-inputrow'},text,send),count);
    const scoreBox=h('div',{class:'fan-live'});
    const share=h('div',{class:'fan-share'});
    const openPill=h('span',{class:'fan-open'});
    const events=[];
    const expand=h('button',{class:'fan-expand',type:'button','aria-label':'⤢'},'⤢');
    const box=h('div',{class:'fan-chatbox'},
      h('div',{class:'fan-chat-h'},h('div',{},h('h2',{},icon('<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/>'),cc[0]),openPill),h('span',{class:'fan-chat-tools'},presence,expand)),
      scoreBox,list,chatNote,compose);
    expand.addEventListener('click',()=>{ const on=!box.classList.contains('full'); box.classList.toggle('full',on); document.documentElement.classList.toggle('fan-lock',on); expand.textContent=on?'✕':'⤢'; list.scrollTop=list.scrollHeight; });
    addEventListener('keydown',e=>{ if(e.key==='Escape'&&box.classList.contains('full')) expand.click(); });
    chatCard.append(box,h('div',{class:'fan-chat-foot'},h('p',{class:'fan-rules',text:cc[3]}),h('p',{class:'fan-rules',text:cc[4]}),share));
    match.append(chatCard);

    // the two fan sections live in the match tab row
    const mcNav=document.querySelector('.mc-nav'), mcBody=document.querySelector('.mc-body');
    if(mcNav&&mcBody){
      const tabs={picks:[pickCard,h('a',{href:'#fan-matches-picks','data-fan-tab':'picks'},m[0])],
                  chat:[chatCard,h('a',{href:'#fan-matches-discussion','data-fan-tab':'chat'},h('i',{class:'fan-dot','aria-hidden':'true'}),cc[0])]};
      mcNav.append(tabs.picks[1],tabs.chat[1]);
      const serverTab=mcNav.querySelector('a[aria-current]');
      const activate=key=>{
        for(const [k,[card,link]] of Object.entries(tabs)){ card.hidden=k!==key; if(k===key) link.setAttribute('aria-current','page'); else link.removeAttribute('aria-current'); }
        mcBody.hidden=!!key;
        if(serverTab){ if(key) serverTab.removeAttribute('aria-current'); else serverTab.setAttribute('aria-current','page'); }
        if(key==='chat') list.scrollTop=list.scrollHeight;
      };
      for(const [k,[,link]] of Object.entries(tabs)) link.addEventListener('click',e=>{ e.preventDefault(); history.replaceState(null,'',link.getAttribute('href')); activate(k); link.scrollIntoView({block:'nearest',inline:'center'}); });
      activate(location.hash==='#fan-matches-picks'?'picks':location.hash==='#fan-matches-discussion'?'chat':null);
    }
    const room='/discussion/'+id+'/'+lang;
    let reply=null, available=false, lastIds='';
    const setComposer=(on)=>{ available=on; text.disabled=send.disabled=!on||!token(); compose.hidden=!on;
      openPill.textContent=on?'● '+cc[14]:'● '+cc[15]; openPill.className='fan-open'+(on?' on':'');
      document.querySelectorAll('.mc-nav a[data-fan-tab="chat"]').forEach(a=>a.classList.toggle('fan-live-tab',on)); };
    text.addEventListener('input',()=>{count.textContent=num(text.value.length)+'/'+num(300);});
    text.addEventListener('keydown',e=>{ if(e.key==='Enter'&&!e.isComposing){ e.preventDefault(); send.click(); } });

    // header: crests, score and minute from the published snapshot and the live feed
    (async()=>{
      const d=await data(); const r=fixtureMap(d)[id]; if(!r) return;
      const crestEl=k=>{ const t=(d.teams||{})[k]||[]; const logo=t[4]; const box=h('span',{class:'fan-crest'});
        if(logo&&/^https:\/\//.test(logo)) box.append(h('img',{src:logo,alt:'',loading:'lazy',referrerpolicy:'no-referrer'})); else box.textContent=(t[1]||'').slice(0,3); return box; };
      const scoreEl=h('b',{class:'fan-score'}), minute=h('span',{class:'fan-min'}), badge=h('span',{class:'fan-badge'});
      scoreBox.append(h('div',{class:'fan-side'},crestEl(r.hk),h('span',{text:teamName(d,r.hk)})),
        h('div',{class:'fan-mid'},badge,scoreEl,minute),
        h('div',{class:'fan-side'},crestEl(r.ak),h('span',{text:teamName(d,r.ak)})));
      const paint=(st,el,hg,ag)=>{
        const has=hg!=null&&ag!=null;
        if(has) scoreEl.replaceChildren(h('span',{text:num(hg)}),h('span',{text:'–'}),h('span',{text:num(ag)})); else scoreEl.textContent=(()=>{ try{ return new Date(r.kickoff).toLocaleTimeString(lang==='ku'?'ckb':lang,{hour:'2-digit',minute:'2-digit'}); }catch(e){ return ''; } })();
        const live=st&&!['NS','TBD','FT','AET','PEN','PST','CANC','ABD'].includes(st);
        badge.textContent=live?'● '+cc[10]:['FT','AET','PEN'].includes(st)||r.done?cc[11]:'';
        badge.className='fan-badge'+(live?' on':'');
        minute.textContent=live&&el?num(el)+'′':(has?'':fmtDay(r.kickoff));
      };
      paint(r.done?'FT':null,null,r.done?r.hg:null,r.done?r.ag:null);
      let prev=null;
      const note_=(txt,cls)=>{ events.push({at:new Date().toISOString(),txt,cls}); lastIds=''; if(available) refresh(); };
      const track=(st,el,hg,ag)=>{
        if(prev){
          const mn=el?' ('+num(el)+'′)':'';
          if(hg!=null&&prev.hg!=null&&(hg>prev.hg||ag>prev.ag)){
            const who=hg>prev.hg?teamName(d,r.hk):teamName(d,r.ak);
            note_('⚽ '+cc[16]+'! '+who+' · '+num(hg)+' – '+num(ag)+mn,'goal');
          }
          if(st!==prev.st){
            if(prev.st==='NS'&&st==='1H') note_('🟢 '+cc[17]);
            else if(st==='HT') note_('⏸ '+cc[18]+' · '+num(hg)+' – '+num(ag));
            else if(st==='2H'&&prev.st==='HT') note_('▶ '+cc[19]);
            else if(['FT','AET','PEN'].includes(st)) note_('🏁 '+cc[20]+' · '+num(hg)+' – '+num(ag));
          }
        }
        prev={st,hg,ag};
      };
      const poll=async()=>{ let next=0; try{ const j=await (await fetch('/api/live',{cache:'no-store'})).json();
        const v=j.live&&j.live[id]; const f=(j.done||[]).find(x=>String(x.id)===String(id));
        if(v){ paint(v.st,v.el,v.hg,v.ag); track(v.st,v.el,v.hg,v.ag); next=30000; }
        else if(f){ paint('FT',null,f.hg,f.ag); track('FT',null,f.hg,f.ag); }
        else{ const k=Date.parse(r.kickoff)-Date.now(); if(k<3600e3&&k>-3*3600e3){ if(!prev) prev={st:'NS',hg:0,ag:0}; next=60000; } }
      }catch(e){ next=60000; }
      if(next) setTimeout(poll,next); };
      poll();
    })();

    // share links (no tracking parameters)
    const shareUrl=location.origin+location.pathname+'#fan-matches-discussion';
    const shareText=document.title;
    const net=[['X','https://twitter.com/intent/tweet?url='+encodeURIComponent(shareUrl)+'&text='+encodeURIComponent(shareText),'#111'],
      ['Telegram','https://t.me/share/url?url='+encodeURIComponent(shareUrl)+'&text='+encodeURIComponent(shareText),'#229ed9'],
      ['WhatsApp','https://wa.me/?text='+encodeURIComponent(shareText+' '+shareUrl),'#25d366'],
      ['Facebook','https://www.facebook.com/sharer/sharer.php?u='+encodeURIComponent(shareUrl),'#1877f2']];
    const copyBtn=h('button',{type:'button',class:'fan-sh',style:'--b:var(--sf2)'},h('i',{style:'color:var(--ink);border:1px solid var(--line)'},'🔗'),h('span',{text:cc[6]}));
    copyBtn.addEventListener('click',async()=>{ try{ await navigator.clipboard.writeText(shareUrl); copyBtn.lastChild.textContent=cc[7]; }catch(e){} });
    share.append(h('h3',{text:cc[5]}),h('div',{class:'fan-sh-row'},
      ...net.map(([n,u,c])=>h('a',{class:'fan-sh',href:u,target:'_blank',rel:'noopener noreferrer',style:'--b:'+c},h('i',{text:n[0]}),h('span',{text:n}))),copyBtn));

    const AV={pitch:'#00875a',lime:'#7cb518',gold:'#c99a1e',blue:'#317ee7'};
    const timeOf=s=>{ try{ return new Date(s).toLocaleTimeString(lang==='ku'?'ckb':lang,{hour:'2-digit',minute:'2-digit'}); }catch(e){ return ''; } };
    function messageEl(row){
      const name=row.mine?(row.username||cc[12]):(row.username||x[36]);
      const color=AV[row.avatar]||'var(--acc)';
      const titles=[];
      if(row.vip) titles.push(h('span',{class:'fan-title vip',title:'VIP'},'👑 VIP'));
      if(row.monthly_titles) titles.push(h('span',{class:'fan-title gold',title:cc[9]},'👑'+(row.monthly_titles>1?'×'+num(row.monthly_titles):'')));
      if(row.weekly_titles) titles.push(h('span',{class:'fan-title',title:cc[8]},'🏆'+(row.weekly_titles>1?'×'+num(row.weekly_titles):'')));
      const nameColor=row.vip?'#e0a91e':color;
      const who=row.username&&!row.mine?h('a',{href:'/fan-profile/'+encodeURIComponent(row.username)+'?lang='+lang,title:cc[13],style:'color:'+nameColor,text:name}):h('b',{style:'color:'+nameColor,text:name});
      const like=h('button',{class:'fan-act',type:'button','aria-label':m[12]},'♥ '+num(row.likes));
      like.addEventListener('click',async()=>{ if(!token()) return login(); try{await api(room+'/'+row.id+'/like','PUT');}catch(e){try{await api(room+'/'+row.id+'/like','DELETE');}catch(_){}} refresh(); });
      const acts=h('div',{class:'fan-acts'},like);
      if(token()&&!row.mine){
        acts.append(h('button',{class:'fan-act',type:'button',title:m[11],'aria-label':m[11],onclick:()=>{reply=row.id;say(replyNote,'↪ '+m[11]+': '+name);text.focus();}},'↪'),
          h('button',{class:'fan-act',type:'button',onclick:async e=>{try{await api(room+'/'+row.id+'/report','POST',{category:'other'});e.target.disabled=true;e.target.textContent='✓';}catch(err){say(chatNote,err.message,'bad');}},title:m[14],'aria-label':m[14]},'⚑'),
          h('button',{class:'fan-act',type:'button',onclick:async()=>{try{await api(room+'/'+row.id+'/mute','PUT');refresh();}catch(err){say(chatNote,err.message,'bad');}},title:m[15],'aria-label':m[15]},'🔇'));
      }
      const quoted=row.reply?h('div',{class:'fan-quote',text:'↪ #'+row.reply}):null;
      if(row.pending){ acts.replaceChildren(h('span',{class:'fan-pending',text:'🕐 '+x[8]})); }
      return h('article',{class:'fan-msg'+(row.mine?' mine':'')+(row.pending?' pending':'')},
        row.mine?null:h('span',{class:'fan-ava',style:'--ac:'+color,text:(name[0]||'?').toUpperCase()}),
        h('div',{class:'fan-bubble'+(row.vip?' fan-vipmsg':'')},h('header',{},h('span',{class:'fan-who'},who,...titles),h('time',{text:timeOf(row.sent)})),quoted,h('p',{text:row.body}),acts));
    }
    async function refresh(){
      try{
        const rows=await api(room);
        setComposer(true);
        say(chatNote,token()?'':m[8]);
        const ids=rows.map(r=>r.id+':'+r.likes).join(',')+'|'+events.length;
        if(ids!==lastIds){
          const atEnd=list.scrollHeight-list.scrollTop-list.clientHeight<60;
          const items=[...rows.map(r=>({at:r.sent,el:messageEl(r)})),...events.map(e=>({at:e.at,el:h('div',{class:'fan-sys '+(e.cls||'')},h('span',{text:e.txt}))}))]
            .sort((a,b)=>String(a.at).localeCompare(String(b.at)));
          list.replaceChildren(...(items.length?items.map(i=>i.el):[h('p',{class:'fan-empty',text:x[9]})]));
          if(atEnd||!lastIds) list.scrollTop=list.scrollHeight;
          lastIds=ids;
        }
        if(token()){ api(room+'/presence','POST').then(d=>{presence.textContent='● '+num(d.active_accounts)+' '+cc[1];}).catch(()=>{}); }
      }catch(e){
        setComposer(false); say(chatNote,''); list.replaceChildren(h('div',{class:'fan-sys'},h('span',{text:'🕐 '+e.message})));
      }
    }
    setInterval(()=>{ if(!document.hidden&&available) refresh(); },15000);
    send.addEventListener('click',()=>busy(send,async()=>{
      if(!text.value.trim()) return;
      try{
        const r=await api(room,'POST',{body:text.value,reply});
        text.value=''; count.textContent='0/300'; reply=null; say(replyNote,'');
        say(chatNote,r.status==='visible'?'':x[8],'ok'); refresh();
      }catch(e){ say(chatNote,e.message,'bad'); }
    }));
    if(!token()){
      compose.append(h('button',{class:'fan-btn',type:'button',onclick:login},m[8]));
      text.closest('.fan-inputrow').hidden=true; count.hidden=true;
    }else{
      api('/discussion-restriction').then(state=>{
        if(!state.active) return;
        text.disabled=send.disabled=true;
        const statement=h('textarea',{maxlength:'500','aria-label':appealWord});
        const go=h('button',{class:'fan-btn ghost',type:'button',text:appealWord});
        go.addEventListener('click',()=>busy(go,async()=>{
          try{ await api('/moderation/restrictions/'+state.restriction+'/appeal','POST',{statement:statement.value}); statement.value=''; say(chatNote,x[28],'ok'); }
          catch(e){ say(chatNote,e.message,'bad'); }
        }));
        compose.append(h('label',{class:'fan-field'},appealWord,statement),go);
      }).catch(()=>{});
    }
    refresh();
  }

  // ---------- account area inside the existing account modal
  async function account(host){
    host.replaceChildren(h('p',{class:'fan-empty',text:x[33]}));
    let stats,dash,history,countries,champions,decisions,d;
    try{
      [stats,dash,history,countries,champions,decisions,d]=await Promise.all([
        api('/fan-profile'),api('/dashboard'),api('/prediction-history'),
        fetch('/api/account/countries').then(r=>r.json()).catch(()=>({})),api('/championships'),
        api('/championship-decisions').catch(()=>({decisions:[]})),data()]);
    }catch(e){ host.replaceChildren(h('p',{class:'fan-note bad',text:e.message})); return; }
    const fixtures=fixtureMap(d);
    const tabs=[['profile',x[14]],['favorites',x[15]],['history',x[16]],['alerts',x[17]],['champs',m[18]],['rank',m[17]]];
    const bar=h('div',{class:'fan-tabs',role:'tablist'}), panel=h('div',{role:'tabpanel'});
    const buttons=tabs.map(([key,label])=>h('button',{type:'button',role:'tab','aria-selected':'false',text:label,onclick:()=>show(key)}));
    bar.append(...buttons);
    host.replaceChildren(bar,panel);
    const fixtureLabel=fid=>{ const r=fixtures[String(fid)]; return r?teamName(d,r.hk)+' – '+teamName(d,r.ak):'#'+fid; };
    const flag=code=>code?String.fromCodePoint(...[...code].map(c=>127397+c.charCodeAt(0)))+' '+(countries.names?.[lang]?.[code]||code):'—';

    const views={
      profile(){
        const hero=h('section',{class:'fan-card fan-hero dark'}), card=h('section',{class:'fan-card'});
        const colors={pitch:'#2fd08a',lime:'#c8f04a',gold:'#f2c14e',blue:'#5fa2ff'};
        const nick=stats.identity?.username||x[12];
        const tile=(label,value)=>h('div',{class:'fan-tile'},h('span',{text:label}),h('b',{text:value}));
        const rk=v=>v?'#'+num(v):'—';
        hero.append(
          h('div',{class:'fan-hero-top'},
            h('div',{class:'fan-ava',style:'--ac:'+(colors[stats.identity?.avatar]||'#c8f04a'),text:(nick[0]||'?').toUpperCase()}),
            h('div',{class:'fan-hero-id'},h('b',{text:nick}),h('span',{text:pc[7]+' · '+(copy.levels[stats.level-1]||'')+(stats.country?' · '+flag(stats.country):'')})),
            h('div',{class:'fan-trophy','aria-hidden':'true',text:'🏆'})),
          h('div',{class:'fan-tiles'},
            tile(pc[0],num(stats.total)),tile(pc[1],num(stats.points??stats.xp)),
            tile(pc[2],stats.accuracy===null?'—':num(Math.round(stats.accuracy))+'%'),tile(pc[3],num(stats.correct))));
        card.append(h('div',{class:'fan-tiles'},
            tile(pc[4],rk(stats.ranks?.global)),tile(pc[5],rk(stats.ranks?.weekly)),
            tile(pc[6],num(stats.exact)),tile(t[21],num(stats.level))));
        // activity: player votes, leagues, quiz, Higher or Lower (real counts from the server)
        const act=h('section',{class:'fan-card'});act.hidden=true;
        fetch('/api/me/activity?lang='+lang,{headers:{Authorization:'Bearer '+token()},cache:'no-store'}).then(r=>r.ok?r.json():null).then(a=>{
          if(!a||!a.labels) return; const A=a.labels, home=(lang==='en'?'':'/lang/'+lang);
          const it=(i,v,l,href)=>h(href?'a':'div',href?{href,style:'color:inherit;text-decoration:none'}:{},h('i',{text:i}),h('b',{text:num(v)}),h('span',{text:l}));
          act.append(h('h3',{text:'⚡ '+A.activity}),h('div',{class:'fan-act-grid'},
            it('⭐',a.votes,A.votes,home+'/awards'),it('👥',a.leagues,A.leagues,home+'/leagues'),
            it('🎮',a.hl_best,A.hl,home+'/higher-lower'),it('🏆',(stats.championships?.week||0)+(stats.championships?.month||0),A.titles)));
          act.hidden=false;
        }).catch(()=>{});
        // the friends-leagues card (rendered by the page) goes right under Activity
        setTimeout(()=>{ window.__lgp=window.__lgp||document.getElementById('lg-profile'); if(window.__lgp&&act.isConnected) act.after(window.__lgp); },0);
        const hist=(champions&&champions.history)||[];
        const wk=hist.filter(r=>r.period==='week').length, mo=hist.filter(r=>r.period==='month').length;
        card.append(h('div',{class:'fan-champs'},
          h('div',{class:'fan-champ'},h('i',{text:'👑'}),h('b',{text:'×'+num(mo)}),h('span',{text:cc[9]})),
          h('div',{class:'fan-champ'},h('i',{text:'🏆'}),h('b',{text:'×'+num(wk)}),h('span',{text:cc[8]}))));
        if(hist.length) card.append(h('div',{class:'fan-chist'},hist.slice().sort((a,b)=>b.starts.localeCompare(a.starts)).slice(0,6).map(r=>
          h('div',{},h('i',{text:r.period==='month'?'👑':'🏆'}),h('span',{},h('b',{text:r.period==='month'?cc[9]:cc[8]}),h('small',{text:fmtDay(r.starts)})),
            h('em',{text:'+'+num(r.reward_days)+' Premium'})))));
        const badges=stats.badges.map(b=>copy.badges[profileCopy.en.badges.indexOf(b)]).filter(Boolean);
        card.append(h('h3',{text:x[32]}),badges.length?h('div',{class:'fan-badges'},badges.map(b=>h('span',{text:b}))):h('p',{class:'fan-empty',style:'text-align:start;padding:0 0 8px',text:t[23]}));
        const qz=h('section',{class:'fan-card fan-qz'});
        const pm=h('section',{class:'fan-card',style:'border-color:#f2c14e66;background:linear-gradient(135deg,#f2c14e1a,transparent)'});pm.hidden=true;
        fetch('/api/premium/card?lang='+lang,{headers:{Authorization:'Bearer '+token()}}).then(r=>r.ok?r.json():null).then(p=>{
          if(!p||!p.labels) return; const P=p.labels, home=(lang==='en'?'':'/lang/'+lang); pm.hidden=false;
          const badge=h('span',{style:'display:inline-block;background:#f2c14e;color:#1a1406;font-weight:800;font-size:12px;border-radius:999px;padding:3px 10px',text:'★ '+P.badge});
          if(p.premium){pm.append(badge,h('h3',{text:P.prof_manage}),h('p',{class:'fan-empty',style:'text-align:start;padding:0',text:P.prof_active.replace('{d}',fmtDay(p.until))}));return}
          pm.append(badge,h('h3',{text:P.prof_free}),h('p',{class:'fan-empty',style:'text-align:start;padding:0 0 6px',text:P.prof_body}),
            h('ul',{style:'margin:0 0 12px;padding:0;list-style:none;display:grid;gap:4px'},P.items.map(x=>h('li',{text:'✓ '+x}))),
            h('a',{class:'fan-btn',href:home+'/#premium',style:'text-decoration:none;display:block;text-align:center;background:#f2c14e;color:#1a1406',text:'★ '+P.btn}));
        }).catch(()=>{});
        fetch('/api/quiz/me?lang='+lang,{headers:{Authorization:'Bearer '+token()}}).then(r=>r.ok?r.json():null).then(s=>{
          if(!s||!s.labels) return; const Q=s.labels;
          qz.append(h('h3',{text:'🧠 '+Q.title}),h('div',{class:'fan-tiles'},tile('XP',num(s.xp)),(()=>{const t2=tile(Q.level,num(s.level)+' · '+s.level_title);t2.classList.add('qlv');return t2})(),
            tile(Q.streak,num(s.streak)),tile(Q.rank,s.rank?'#'+num(s.rank):'—')),
            h('a',{class:'fan-btn',href:(lang==='en'?'':'/lang/'+lang)+'/quiz',style:'text-decoration:none;margin-top:10px;display:block;text-align:center',text:Q.play}));
        }).catch(()=>{});
        const form=h('section',{class:'fan-card'});
        const username=h('input',{value:stats.identity?.username||'',autocomplete:'nickname',maxlength:'24',pattern:'[a-z0-9_]{3,24}',dir:'ltr',autocapitalize:'none',autocorrect:'off',spellcheck:'false'});
        username.addEventListener('input',()=>{ const v=username.value.toLowerCase().replace(/\s/g,'_'); if(v!==username.value) username.value=v; });
        const swatches=h('div',{class:'fan-swatches',role:'radiogroup','aria-label':t[2]});
        const colorMap={pitch:'#00875a',lime:'#aaff3e',gold:'#f2c14e',blue:'#317ee7'};
        Object.keys(colorMap).forEach((key,i)=>swatches.append(h('label',{title:t[24+i]},h('input',{type:'radio',name:'fan-avatar',value:key,checked:(stats.identity?.avatar||'pitch')===key,'aria-label':t[24+i]}),h('i',{style:'background:'+colorMap[key]}))));
        const toggle=(label,checked)=>{const input=h('input',{type:'checkbox',checked});return {el:h('label',{class:'fan-toggle'},h('span',{text:label}),input),input};};
        const pub=toggle(t[3],Boolean(stats.identity?.public)), shareC=toggle(t[5],Boolean(stats.identity?.share_country)), notify=toggle(t[4],stats.identity?stats.identity.notify!==0:true);
        const sync=()=>{shareC.input.disabled=!pub.input.checked; if(!pub.input.checked) shareC.input.checked=false;};
        pub.input.addEventListener('change',sync); sync();
        const status=note(), save=h('button',{class:'fan-btn',type:'button',text:t[6]});
        save.addEventListener('click',()=>busy(save,async()=>{
          username.value=username.value.trim().toLowerCase().replace(/\s+/g,'_');
          if(!/^[a-z0-9_]{3,24}$/.test(username.value)){ say(status,x[38],'bad'); username.focus(); return; }
          try{
            await api('/profile-identity','PUT',{username:username.value,avatar:swatches.querySelector('input:checked')?.value||'pitch',
              public:pub.input.checked,share_country:shareC.input.checked,notify:notify.input.checked});
            stats=await api('/fan-profile'); say(status,t[7],'ok');
            setTimeout(()=>show('profile'),900);
            link.hidden=!stats.identity?.public; if(stats.identity?.public) link.href='/fan-profile/'+encodeURIComponent(stats.identity.username)+'?lang='+lang;
          }catch(e){ say(status,e.message,'bad'); }
        }));
        const link=h('a',{class:'fan-btn ghost',style:'margin-top:8px;text-decoration:none',hidden:!stats.identity?.public,
          href:stats.identity?.public?'/fan-profile/'+encodeURIComponent(stats.identity.username)+'?lang='+lang:'#',text:x[35]});
        form.append(h('h2',{text:'⚙️ '+t[0]}),
          h('label',{class:'fan-field'},t[1],username,h('small',{text:x[38]})),
          h('div',{class:'fan-field'},t[2],swatches),
          pub.el,shareC.el,notify.el,h('div',{style:'height:12px'}),save,status,link);
        return [hero,card,act,pm,qz,form];
      },
      favorites(){
        const card=h('section',{class:'fan-card'});
        const clubs=new Set(dash.clubs.map(String)), comps=new Set(dash.competitions.map(String));
        const rows=Object.values(fixtures);
        const clubIds=[...new Set(rows.flatMap(r=>[String(r.hk),String(r.ak)]))].sort((a,b)=>teamName(d,a).localeCompare(teamName(d,b)));
        const compIds=[...new Set(rows.map(r=>String(r.league)))].sort((a,b)=>leagueName(d,a).localeCompare(leagueName(d,b)));
        const status=note();
        const picker=(ids,set,label,logo)=>{
          const search=h('input',{class:'fan-search',type:'search',placeholder:x[20],'aria-label':x[20]+' · '+label});
          const count=h('small',{});
          const box=h('div',{class:'fan-pick'});
          const draw=()=>{
            const q=search.value.trim().toLowerCase();
            count.textContent=' · '+x[37].replace('{n}',num(set.size));
            const nameOf=k=>label===x[18]?teamName(d,k):leagueName(d,k);
            box.replaceChildren(...ids.filter(k=>!q||nameOf(k).toLowerCase().includes(q)).slice(0,200).map(k=>{
              const input=h('input',{type:'checkbox',checked:set.has(k)});
              input.addEventListener('change',()=>{ if(input.checked){ if(set.size>=12){input.checked=false;return;} set.add(k);} else set.delete(k); count.textContent=' · '+x[37].replace('{n}',num(set.size)); });
              const src=logo(k);
              return h('label',{},input,src?h('img',{src,alt:'',loading:'lazy',referrerpolicy:'no-referrer'}):null,h('span',{text:label===x[18]?teamName(d,k):leagueName(d,k)}));
            }));
          };
          search.addEventListener('input',draw); draw();
          return [h('h3',{},label,count),search,box];
        };
        const share=h('input',{type:'checkbox',checked:Boolean(dash.share_id)});
        const save=h('button',{class:'fan-btn',type:'button',text:t[15]});
        save.addEventListener('click',()=>busy(save,async()=>{
          try{ await api('/preferences','PUT',{clubs:[...clubs],competitions:[...comps],share:share.checked}); dash=await api('/dashboard'); say(status,t[16],'ok'); }
          catch(e){ say(status,e.message,'bad'); }
        }));
        card.append(h('h2',{text:x[15]}),
          ...picker(clubIds,clubs,x[18],k=>((d.teams||{})[k]||[])[4]),
          ...picker(compIds,comps,x[19],k=>((d.leagues||{})[k]||{}).logo),
          h('label',{class:'fan-toggle'},h('span',{text:t[14]}),share),h('div',{style:'height:12px'}),save,status);
        const out=[card];
        if(dash.fixtures.length){
          out.push(h('section',{class:'fan-card'},h('h2',{text:t[18]}),h('ul',{class:'fan-list'},dash.fixtures.map(r=>
            h('li',{},h('div',{style:'min-width:0'},h('a',{href:matchHref(r.id),text:teamName(d,r.hk)+' – '+teamName(d,r.ak)}),h('small',{text:leagueName(d,r.league)+' · '+fmtDate(r.kickoff)})))))));
        }
        if(dash.share_id){
          out.push(h('section',{class:'fan-card'},h('a',{class:'fan-btn ghost',style:'text-decoration:none',href:'/fan-achievements/'+dash.share_id+'?lang='+lang,text:m[16]}),
            h('a',{class:'fan-btn ghost',style:'text-decoration:none;margin-top:8px',href:'/api/community/shared-profile/'+dash.share_id+'?card=true',download:'yalla90-achievement.png',text:t[17]})));
        }
        return out;
      },
      history(){
        const rows=history.history;
        return [h('section',{class:'fan-card'},h('h2',{text:t[8]}),rows.length?h('ul',{class:'fan-list'},rows.map(r=>h('li',{},
          h('div',{style:'min-width:0'},h('a',{href:matchHref(r.fixture),text:fixtureLabel(r.fixture)}),h('small',{text:x[0]+': '+(r.kind==='outcome'?(r.home>r.away?'1':r.home<r.away?'2':'X'):r.home+' – '+r.away)+' · '+fmtDate(r.submitted)})),
          h('span',{class:'pts',text:r.points===null||r.points===undefined?t[9]:'+'+num(r.points)})))):h('p',{class:'fan-empty',text:x[21]}))];
      },
      alerts(){
        const rows=stats.notifications||[];
        return [h('section',{class:'fan-card'},h('h2',{text:t[19]}),rows.length?h('ul',{class:'fan-list'},rows.map(r=>h('li',{},
          h('div',{style:'min-width:0'},h('a',{href:matchHref(r.fixture),text:fixtureLabel(r.fixture)}),h('small',{text:fmtDate(r.created)})),
          h('span',{class:'pts',text:'+'+num(r.points)})))):h('p',{class:'fan-empty',text:x[22]}))];
      },
      champs(){
        const per={day:m[19],week:m[20],month:m[21]};
        const rows=champions.history;
        const hist=h('section',{class:'fan-card'},h('h2',{text:m[18]}),rows.length?h('ul',{class:'fan-list'},rows.map(r=>h('li',{},
          h('div',{},h('b',{text:'★ '+(per[r.period]||r.period)}),h('small',{text:fmtDay(r.starts)+' – '+fmtDay(r.ends)}))))):h('p',{class:'fan-empty',text:x[23]}));
        const appeal=h('section',{class:'fan-card'},h('h2',{text:x[24]}));
        const open=decisions.decisions.filter(r=>!r.appealed);
        const pending=decisions.decisions.filter(r=>r.appealed&&!r.resolved);
        if(pending.length) appeal.append(h('ul',{class:'fan-list'},pending.map(r=>h('li',{},h('span',{text:(per[r.period]||r.period)+' · '+fmtDay(r.starts)}),h('small',{text:x[29]})))));
        if(!open.length){ appeal.append(h('p',{class:'fan-empty',text:x[27]})); return [hist,appeal]; }
        const choice=h('select',{'aria-label':x[25]},open.map((r,i)=>h('option',{value:String(i),text:(per[r.period]||r.period)+' · '+fmtDay(r.starts)})));
        const reason=h('textarea',{maxlength:'500',rows:'3'});
        const status=note(), go=h('button',{class:'fan-btn',type:'button',text:m[10]});
        go.addEventListener('click',()=>busy(go,async()=>{
          const r=open[Number(choice.value)];
          if(reason.value.trim().length<5){ reason.focus(); return; }
          const ref='user-appeal/'+Array.from(crypto.getRandomValues(new Uint8Array(8)),b=>b.toString(16).padStart(2,'0')).join('');
          try{ await api('/championship-appeal','POST',{period:r.period,starts:r.starts,evidence_ref:ref,statement:reason.value.trim()});
               decisions=await api('/championship-decisions'); say(status,x[28],'ok'); show('champs'); }
          catch(e){ say(status,e.message,'bad'); }
        }));
        appeal.append(h('label',{class:'fan-field'},x[25],choice),h('label',{class:'fan-field'},x[26],reason),go,status);
        return [hist,appeal];
      },
      rank(){ const wrap=h('div'); leaderboard(wrap,true); return [wrap]; },
    };
    function show(key){
      buttons.forEach((b,i)=>b.setAttribute('aria-selected',tabs[i][0]===key?'true':'false'));
      try{ panel.replaceChildren(...views[key]()); }catch(e){ panel.replaceChildren(h('p',{class:'fan-note bad',text:x[34]})); }
    }
    show('profile');
  }

  // ---------- standalone pages: /leaderboard and /profile
  const lbPage=document.querySelector('#fan-leaderboard-page');
  if(lbPage){
    const rule=(n,label,ic)=>h('div',{class:'fan-rule r'+n},h('i',{text:ic}),h('b',{dir:'ltr',style:'text-align:start',text:'+'+num(n)}),h('span',{text:label}));
    const tc=fanTopCopy[lang]||fanTopCopy.en;
    lbPage.append(h('section',{class:'fan-lb-hero'},h('span',{class:'b',text:'🏆 YALLA90 · '+m[17]}),h('h1',{text:m[17]}),h('p',{text:lp[0]}),
      h('div',{class:'chips'},h('span',{text:'🏆 '+lp[7]}),h('span',{text:'👑 '+lp[8]})),
      h('a',{class:'cta',href:(document.querySelector('.site-nav a')?.getAttribute('href')||'/')+'#list'},'⚽ '+tc[3])));
    const board=h('div'); lbPage.append(board); leaderboard(board);
    lbPage.append(h('div',{class:'fan-two'},
      h('section',{class:'fan-card'},h('h2',{text:'📐 '+lp[1]}),h('div',{class:'fan-rules-grid'},rule(5,lp[2],'🎯'),rule(3,lp[3],'⚖️'),rule(2,lp[4],'✅'),rule(0,lp[5],'✖️'))),
      h('section',{class:'fan-card'},h('h2',{text:'🎁 '+lp[6]}),h('div',{class:'fan-reward gold'},h('i',{text:'🏆'}),h('span',{text:lp[7]})),h('div',{class:'fan-reward crown'},h('i',{text:'👑'}),h('span',{text:lp[8]})))));
  }
  const pfPage=document.querySelector('#fan-profile-page');
  if(pfPage){
    if(!token()){
      pfPage.append(h('section',{class:'fan-card',style:'text-align:center;padding:36px 16px'},h('p',{style:'font-size:40px;margin:0',text:'👤'}),
        h('p',{class:'fan-lead',text:lp[12]}),h('button',{class:'fan-btn',type:'button',style:'max-width:280px;margin:auto',onclick:login},m[8])));
    }else{
      const host=h('div'); pfPage.append(host); account(host);
      const refBox=h('section',{class:'fan-card fan-ref'}); pfPage.append(refBox);
      fetch('/api/referral',{headers:{Authorization:'Bearer '+token()},cache:'no-store'}).then(r=>r.ok?r.json():Promise.reject()).then(r=>{
        const rc=fanRefCopy[lang]||fanRefCopy.en, f=(t,v)=>t.replace(/\{(\w)\}/g,(_,k)=>num(v[k]));
        const v={n:r.per_reward,p:r.min_picks,d:r.days,a:r.progress};
        const copy=h('button',{class:'fan-btn',type:'button'},rc[2]);
        copy.addEventListener('click',async()=>{ try{navigator.sendBeacon('/api/m',new Blob([JSON.stringify({k:'referral_copy'})],{type:'application/json'}))}catch(e){} try{await navigator.clipboard.writeText(r.link);copy.textContent=rc[3];}catch(e){} });
        const msg=encodeURIComponent('YALLA90 ⚽ '+r.link);
        refBox.append(h('h2',{text:'🎁 '+rc[0]}),h('p',{class:'fan-lead',text:f(rc[1],v)}),
          h('div',{class:'fan-ref-link'},h('input',{readonly:'',value:r.link,dir:'ltr','aria-label':rc[2],onfocus:e=>e.target.select()}),copy),
          h('div',{class:'fan-sh-row'},
            h('a',{class:'fan-sh',href:'https://wa.me/?text='+msg,target:'_blank',rel:'noopener noreferrer',style:'--b:#25d366'},h('i',{text:'W'}),h('span',{text:'WhatsApp'})),
            h('a',{class:'fan-sh',href:'https://t.me/share/url?url='+encodeURIComponent(r.link),target:'_blank',rel:'noopener noreferrer',style:'--b:#229ed9'},h('i',{text:'T'}),h('span',{text:'Telegram'}))),
          h('div',{class:'fan-ref-bar'},h('i',{style:'width:'+Math.round(100*r.progress/r.per_reward)+'%'})),
          h('p',{class:'fan-ref-note',text:f(rc[7],v)}),
          h('div',{class:'fan-ref-stats'},...[[r.joined,rc[4]],[r.qualified,rc[5]],[r.rewards,rc[6]]].map(([n,l])=>h('div',{},h('b',{text:num(n)}),h('span',{text:l})))),
          h('p',{class:'fan-ref-note',text:f(rc[8],v)}));
      }).catch(()=>refBox.remove());
      const out=h('button',{class:'fan-btn ghost',type:'button',style:'max-width:320px;margin:20px auto 0;display:flex;justify-content:center'},'⎋ '+lp[11]);
      out.addEventListener('click',()=>{ try{localStorage.removeItem('kp_tok')}catch(e){} const a=document.querySelector('.site-nav a'); location.href=a?a.getAttribute('href'):'/'; });
      pfPage.append(out);
    }
  }

  // ---------- home: top three fans of the week
  const top3=document.querySelector('#fan-top3');
  if(top3){
    const tc=fanTopCopy[lang]||fanTopCopy.en;
    const lbHref=(()=>{ const a=document.querySelector('.site-nav a[href$="/leaderboard"]'); return a?a.getAttribute('href'):'/leaderboard'; })();
    // The weekly champion already wins 7 days of Premium; say so where fans see the table first.
    const prize=(fanPageCopy[lang]||fanPageCopy.en)[7];
    top3.append(h('h2',{class:'t3h'},'🏆 ',tc[0]),h('p',{class:'t3e',style:'margin:0 0 8px;font-weight:700;color:var(--gold,#a06600)',text:'🎁 '+prize}),h('p',{class:'fan-empty',text:x[33]}));
    api('/fan-rank/week').then(r=>{
      const rows=(r.rankings||[]).filter(q=>q.position<=3).slice(0,3);
      top3.lastChild.remove();
      if(!rows.length){
        top3.append(h('p',{class:'t3e',text:tc[2]}),h('a',{class:'t3b',href:'#list',onclick:e=>{e.preventDefault();document.querySelector('#list')?.scrollIntoView({behavior:'smooth'});}},tc[3]));
        return;
      }
      const medal=['🥇','🥈','🥉'], col=['#c99a1e','#98a3aa','#b87333'];
      const name=q=>q.name||(q.is_me?x[12]:pc[8]+' #'+num(q.position));
      top3.append(h('ol',{class:'t3'},rows.map((q,i)=>h('li',{class:'p'+(i+1)+(q.is_me?' me':'')},
        h('span',{class:'t3m',text:medal[q.position-1]||'#'+num(q.position)}),
        h('span',{class:'t3a',style:'--c:'+col[Math.min(i,2)],text:(name(q)[0]||'?').toUpperCase()}),
        h('span',{class:'t3n'},h('b',{text:name(q)}),h('small',{text:'🎯 '+num(q.exact||0)+' · '+num(q.accuracy||0)+'%'})),
        h('span',{class:'t3p'},h('b',{text:num(q.points)}),h('small',{text:x[11]}))))));
      top3.append(h('a',{class:'t3b',href:lbHref},tc[1]+' ›'));
    }).catch(()=>{ top3.hidden=true; const acc=document.querySelector('#acc'); if(acc) acc.style.display=''; });
  }
  const modal=document.querySelector('#mdB');
  if(modal)new MutationObserver(()=>{
    const host=modal.querySelector('#fan-account');
    if(!host||host.dataset.loaded)return;
    host.dataset.loaded='1';
    account(host);
  }).observe(modal,{childList:true});
})();
