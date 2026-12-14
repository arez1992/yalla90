"""Transfer News desk.

Sources
  * Official transfer records from API-Football (the same licensed feed as our fixtures): completed moves of the
    clubs that play in our competitions.
  * Headlines from several public RSS feeds of established outlets. Only the headline, the link, the time and a
    short excerpt are kept; the excerpt is never shown, it only gives the editor facts to work with.

Desk (Corporate Centre roles)
  * CDO  — monitors the sources and the official data.
  * EDITOR — groups the reports about one move and writes an original story in 10 languages (AI, in the owner's
    AI budget), always naming the outlets that reported it.
  * QA   — fact check before publishing: no figure that no source gave, "official" only when the data or a source
    says so, otherwise the story is marked as reported (2+ sources) or as a rumour (1 source).
  * CMO  — gets a social task for every new official move of a club in our competitions.
"""
import hashlib
import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import escape, unescape
from urllib.request import Request, urlopen

import seo

LANGS = tuple(seo.LANGUAGES)
SOURCES = (
    ("Sky Sports", "https://www.skysports.com/rss/11095"),
    ("ESPN", "https://www.espn.com/espn/rss/soccer/news"),
    ("BBC Sport", "https://feeds.bbci.co.uk/sport/football/rss.xml"),
    ("The Guardian", "https://www.theguardian.com/football/transfer-window/rss"),
    ("The Independent", "https://www.independent.co.uk/sport/football/transfers/rss"),
    ("Football365", "https://www.football365.com/feed"),
)
DEDICATED = {"The Guardian", "The Independent"}        # feeds that carry transfer stories only
KEYWORDS = re.compile(r"\b(transfers?|sign(s|ed|ing|ings)?|loan(ed)?|bid|fee|deal|joins?|joined|move|contract|talks|target(s|ed)?|"
                      r"agree(s|d|ment)?|medical|swoop|release clause|window|exit|depart(s|ure)?|wants?|interest(ed)?|offer)\b", re.I)
OFFICIAL = re.compile(r"\b(completes?|completed|signs|signed|joins|joined|confirm(s|ed)?|official(ly)?|announce(s|d)?|unveil(s|ed)?)\b", re.I)
SCHEMA = """
CREATE TABLE IF NOT EXISTS transfer_press(id TEXT PRIMARY KEY, source TEXT NOT NULL, title TEXT NOT NULL, link TEXT NOT NULL,
  published TEXT NOT NULL, excerpt TEXT, clubs TEXT, story TEXT, seen TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS transfer_stories(id TEXT PRIMARY KEY, key TEXT UNIQUE NOT NULL, kind TEXT NOT NULL, player TEXT,
  player_id TEXT, from_name TEXT, from_logo TEXT, to_name TEXT, to_logo TEXT, status TEXT NOT NULL, fee TEXT, moved TEXT,
  sources TEXT NOT NULL, text TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS transfer_meta(name TEXT PRIMARY KEY, value TEXT);
"""
AI_EVERY = 2 * 3600
FETCH_EVERY = 30 * 60
PER_RUN = 3

T = {
 "en": dict(hub="Transfer News", sub="Confirmed deals and the latest reports from trusted outlets, checked by the YALLA90 transfer desk.",
            all="All", official="Official", reported="Reported", rumour="Rumour", press="From the press", sources="Sources",
            facts="Transfer facts", player="Player", fr="From", to="To", type="Deal", date="Date", status="Status",
            related="More transfer news", desk="Transfer desk", desk_txt="Edited by the YALLA90 transfer desk: EDITOR writes, QA checks every fact against the sources, CDO monitors the sources and official data.",
            n="{n} sources", one="1 source", joins="{p} joins {to}", loan="{p} joins {to} on loan",
            b1="{to} have completed the signing of {p} from {fr}.", b2="Deal type: {t}.", b3="The move was registered on {d}.",
            b4="Follow {to}'s next matches with our free analysis and live statistics on YALLA90.",
            back="All transfer news", monitored="sources monitored", stories="stories", empty="No transfer stories yet — the desk publishes as soon as moves are confirmed or reported.",
            free="Free transfer", loan_t="Loan", transfer="Transfer", why="Why this badge?",
            why_off="Confirmed by official transfer data or announced by the clubs.", why_rep="Reported by two or more independent outlets, not yet official.",
            why_rum="Reported by one outlet only. Treat with caution."),
 "ku": dict(hub="هەواڵی گواستنەوەکان", sub="گواستنەوە پشتڕاستکراوەکان و دوایین هەواڵەکانی سەرچاوە باوەڕپێکراوەکان، پشکنراو لەلایەن مێزی گواستنەوەی YALLA90.",
            all="هەموو", official="فەرمی", reported="ڕاپۆرتکراو", rumour="دەنگۆ", press="لە ڕۆژنامەکانەوە", sources="سەرچاوەکان",
            facts="زانیاری گواستنەوە", player="یاریزان", fr="لە", to="بۆ", type="جۆری گرێبەست", date="بەروار", status="دۆخ",
            related="هەواڵی گواستنەوەی زیاتر", desk="مێزی گواستنەوە", desk_txt="ئامادەکراوە لەلایەن مێزی گواستنەوەی YALLA90: EDITOR دەینووسێت، QA هەموو زانیارییەک لەگەڵ سەرچاوەکان دەپشکنێت، CDO چاودێری سەرچاوەکان و داتای فەرمی دەکات.",
            n="{n} سەرچاوە", one="١ سەرچاوە", joins="{p} پەیوەندی بە {to} کرد", loan="{p} بە قەرز چووە {to}",
            b1="{to} گرێبەستی {p} ی لە {fr} تەواو کرد.", b2="جۆری گرێبەست: {t}.", b3="گواستنەوەکە لە {d} تۆمار کرا.",
            b4="یارییەکانی داهاتووی {to} بە شیکاری بەخۆڕایی و ئاماری ڕاستەوخۆ لە YALLA90 ببینە.",
            back="هەموو هەواڵەکانی گواستنەوە", monitored="سەرچاوەی چاودێریکراو", stories="هەواڵ", empty="هێشتا هەواڵی گواستنەوە نییە — مێزەکە هەر کە گواستنەوەیەک پشتڕاست یان ڕاپۆرت کرا بڵاوی دەکاتەوە.",
            free="گواستنەوەی بەخۆڕایی", loan_t="قەرز", transfer="گواستنەوە", why="ئەم نیشانەیە چییە؟",
            why_off="بە داتای فەرمی یان ڕاگەیاندنی یانەکان پشتڕاستکراوەتەوە.", why_rep="دوو یان زیاتر سەرچاوەی سەربەخۆ ڕاپۆرتیان کردووە، هێشتا فەرمی نییە.",
            why_rum="تەنها یەک سەرچاوە ڕاپۆرتی کردووە. بە وریاییەوە وەریبگرە."),
 "ar": dict(hub="أخبار الانتقالات", sub="الصفقات المؤكدة وأحدث التقارير من مصادر موثوقة، يراجعها فريق انتقالات YALLA90.",
            all="الكل", official="رسمي", reported="تقارير", rumour="شائعة", press="من الصحافة", sources="المصادر",
            facts="تفاصيل الصفقة", player="اللاعب", fr="من", to="إلى", type="نوع الصفقة", date="التاريخ", status="الحالة",
            related="المزيد من أخبار الانتقالات", desk="فريق الانتقالات", desk_txt="يحرّرها فريق انتقالات YALLA90: المحرر يكتب، ومراقب الجودة يتحقق من كل معلومة مقابل المصادر، ومسؤول البيانات يتابع المصادر والبيانات الرسمية.",
            n="{n} مصادر", one="مصدر واحد", joins="{p} ينضم إلى {to}", loan="{p} ينضم إلى {to} معاراً",
            b1="أتم {to} التعاقد مع {p} قادماً من {fr}.", b2="نوع الصفقة: {t}.", b3="سُجّلت الصفقة بتاريخ {d}.",
            b4="تابع مباريات {to} القادمة مع تحليلاتنا المجانية وإحصائياتنا المباشرة على YALLA90.",
            back="كل أخبار الانتقالات", monitored="مصادر مراقبة", stories="خبر", empty="لا توجد أخبار انتقالات بعد — ينشر الفريق فور تأكيد الصفقات أو الإبلاغ عنها.",
            free="انتقال حر", loan_t="إعارة", transfer="انتقال", why="ماذا تعني هذه الشارة؟",
            why_off="مؤكدة ببيانات انتقال رسمية أو بإعلان الأندية.", why_rep="أوردتها مصادر مستقلة اثنتان أو أكثر، وليست رسمية بعد.",
            why_rum="أوردها مصدر واحد فقط. تعامل معها بحذر."),
 "es": dict(hub="Noticias de fichajes", sub="Fichajes confirmados y las últimas informaciones de medios fiables, verificadas por la mesa de fichajes de YALLA90.",
            all="Todo", official="Oficial", reported="Informado", rumour="Rumor", press="En la prensa", sources="Fuentes",
            facts="Datos del fichaje", player="Jugador", fr="De", to="A", type="Operación", date="Fecha", status="Estado",
            related="Más fichajes", desk="Mesa de fichajes", desk_txt="Editado por la mesa de fichajes de YALLA90: EDITOR redacta, QA verifica cada dato con las fuentes y CDO vigila las fuentes y los datos oficiales.",
            n="{n} fuentes", one="1 fuente", joins="{p} ficha por {to}", loan="{p} llega cedido a {to}",
            b1="{to} ha cerrado el fichaje de {p}, procedente de {fr}.", b2="Tipo de operación: {t}.", b3="El traspaso se registró el {d}.",
            b4="Sigue los próximos partidos de {to} con nuestro análisis gratuito y estadísticas en vivo en YALLA90.",
            back="Todas las noticias de fichajes", monitored="fuentes vigiladas", stories="noticias", empty="Aún no hay noticias de fichajes: la mesa publica en cuanto se confirman o se informan.",
            free="Libre", loan_t="Cesión", transfer="Traspaso", why="¿Qué significa esta etiqueta?",
            why_off="Confirmado por datos oficiales o anunciado por los clubes.", why_rep="Informado por dos o más medios independientes; aún no es oficial.",
            why_rum="Solo lo informa un medio. Tómalo con cautela."),
 "pt": dict(hub="Notícias de transferências", sub="Negócios confirmados e as últimas notícias de veículos confiáveis, verificados pela mesa de transferências do YALLA90.",
            all="Tudo", official="Oficial", reported="Noticiado", rumour="Rumor", press="Na imprensa", sources="Fontes",
            facts="Dados da transferência", player="Jogador", fr="De", to="Para", type="Negócio", date="Data", status="Situação",
            related="Mais transferências", desk="Mesa de transferências", desk_txt="Editado pela mesa de transferências do YALLA90: EDITOR escreve, QA confere cada dado com as fontes e CDO monitora as fontes e os dados oficiais.",
            n="{n} fontes", one="1 fonte", joins="{p} acerta com o {to}", loan="{p} chega ao {to} por empréstimo",
            b1="O {to} concluiu a contratação de {p}, que estava no {fr}.", b2="Tipo de negócio: {t}.", b3="A transferência foi registrada em {d}.",
            b4="Acompanhe os próximos jogos do {to} com nossa análise gratuita e estatísticas ao vivo no YALLA90.",
            back="Todas as transferências", monitored="fontes monitoradas", stories="notícias", empty="Ainda não há notícias de transferências — a mesa publica assim que os negócios são confirmados ou noticiados.",
            free="Livre", loan_t="Empréstimo", transfer="Transferência", why="O que significa este selo?",
            why_off="Confirmado por dados oficiais ou anunciado pelos clubes.", why_rep="Noticiado por dois ou mais veículos independentes; ainda não é oficial.",
            why_rum="Noticiado por apenas um veículo. Leia com cautela."),
 "fr": dict(hub="Mercato", sub="Les transferts officiels et les dernières informations de médias fiables, vérifiés par la cellule mercato de YALLA90.",
            all="Tout", official="Officiel", reported="Annoncé", rumour="Rumeur", press="Dans la presse", sources="Sources",
            facts="Le transfert", player="Joueur", fr="De", to="Vers", type="Opération", date="Date", status="Statut",
            related="Plus d'infos mercato", desk="Cellule mercato", desk_txt="Édité par la cellule mercato de YALLA90 : EDITOR rédige, QA vérifie chaque fait auprès des sources, CDO suit les sources et les données officielles.",
            n="{n} sources", one="1 source", joins="{p} rejoint {to}", loan="{p} prêté à {to}",
            b1="{to} a finalisé l'arrivée de {p}, en provenance de {fr}.", b2="Type d'opération : {t}.", b3="Le transfert a été enregistré le {d}.",
            b4="Suivez les prochains matchs de {to} avec nos analyses gratuites et nos stats en direct sur YALLA90.",
            back="Tout le mercato", monitored="sources suivies", stories="infos", empty="Pas encore d'infos mercato — la cellule publie dès qu'un transfert est confirmé ou annoncé.",
            free="Libre", loan_t="Prêt", transfer="Transfert", why="Que signifie ce badge ?",
            why_off="Confirmé par des données officielles ou annoncé par les clubs.", why_rep="Rapporté par au moins deux médias indépendants ; pas encore officiel.",
            why_rum="Rapporté par un seul média. À prendre avec prudence."),
 "tr": dict(hub="Transfer Haberleri", sub="Kesinleşen transferler ve güvenilir kaynaklardan son haberler, YALLA90 transfer masası tarafından kontrol edilir.",
            all="Tümü", official="Resmî", reported="Haber", rumour="Söylenti", press="Basında", sources="Kaynaklar",
            facts="Transfer bilgileri", player="Oyuncu", fr="Eski kulüp", to="Yeni kulüp", type="Transfer türü", date="Tarih", status="Durum",
            related="Diğer transfer haberleri", desk="Transfer masası", desk_txt="YALLA90 transfer masası hazırlar: EDITOR yazar, QA her bilgiyi kaynaklarla karşılaştırır, CDO kaynakları ve resmî verileri izler.",
            n="{n} kaynak", one="1 kaynak", joins="{p}, {to} ile anlaştı", loan="{p} kiralık olarak {to}'ya katıldı",
            b1="{to}, {p} transferini {fr}'dan tamamladı.", b2="Transfer türü: {t}.", b3="Transfer {d} tarihinde kaydedildi.",
            b4="{to}'nun sonraki maçlarını YALLA90'daki ücretsiz analizler ve canlı istatistiklerle takip edin.",
            back="Tüm transfer haberleri", monitored="izlenen kaynak", stories="haber", empty="Henüz transfer haberi yok — masa, transferler kesinleşince veya haber olunca yayınlar.",
            free="Bonservissiz", loan_t="Kiralık", transfer="Transfer", why="Bu rozet ne anlama geliyor?",
            why_off="Resmî transfer verisiyle doğrulandı ya da kulüpler açıkladı.", why_rep="İki veya daha fazla bağımsız kaynak bildirdi; henüz resmî değil.",
            why_rum="Yalnızca bir kaynak bildirdi. Temkinli yaklaşın."),
 "fa": dict(hub="اخبار نقل و انتقالات", sub="انتقال‌های قطعی و تازه‌ترین گزارش‌های رسانه‌های معتبر، بررسی‌شده توسط میز نقل و انتقالات YALLA90.",
            all="همه", official="رسمی", reported="گزارش‌شده", rumour="شایعه", press="از رسانه‌ها", sources="منابع",
            facts="جزئیات انتقال", player="بازیکن", fr="از", to="به", type="نوع قرارداد", date="تاریخ", status="وضعیت",
            related="اخبار بیشتر نقل و انتقالات", desk="میز نقل و انتقالات", desk_txt="تهیه‌شده توسط میز نقل و انتقالات YALLA90: EDITOR می‌نویسد، QA هر نکته را با منابع تطبیق می‌دهد و CDO منابع و داده‌های رسمی را پایش می‌کند.",
            n="{n} منبع", one="۱ منبع", joins="{p} به {to} پیوست", loan="{p} به‌صورت قرضی به {to} پیوست",
            b1="{to} انتقال {p} از {fr} را نهایی کرد.", b2="نوع قرارداد: {t}.", b3="این انتقال در {d} ثبت شد.",
            b4="بازی‌های آینده {to} را با تحلیل رایگان و آمار زنده در YALLA90 دنبال کنید.",
            back="همه اخبار نقل و انتقالات", monitored="منبع پایش‌شده", stories="خبر", empty="هنوز خبری از نقل و انتقالات نیست — میز به محض قطعی یا گزارش شدن انتقال‌ها منتشر می‌کند.",
            free="انتقال آزاد", loan_t="قرضی", transfer="انتقال", why="این نشان یعنی چه؟",
            why_off="با داده رسمی انتقال یا اعلام باشگاه‌ها تأیید شده است.", why_rep="دو یا چند رسانه مستقل گزارش داده‌اند؛ هنوز رسمی نیست.",
            why_rum="فقط یک رسانه گزارش داده است. با احتیاط بخوانید."),
 "id": dict(hub="Berita Transfer", sub="Transfer resmi dan kabar terbaru dari media tepercaya, diperiksa oleh meja transfer YALLA90.",
            all="Semua", official="Resmi", reported="Dilaporkan", rumour="Rumor", press="Dari media", sources="Sumber",
            facts="Fakta transfer", player="Pemain", fr="Dari", to="Ke", type="Jenis", date="Tanggal", status="Status",
            related="Berita transfer lainnya", desk="Meja transfer", desk_txt="Disunting oleh meja transfer YALLA90: EDITOR menulis, QA memeriksa setiap fakta dengan sumbernya, CDO memantau sumber dan data resmi.",
            n="{n} sumber", one="1 sumber", joins="{p} bergabung dengan {to}", loan="{p} dipinjamkan ke {to}",
            b1="{to} telah merampungkan transfer {p} dari {fr}.", b2="Jenis transfer: {t}.", b3="Transfer tercatat pada {d}.",
            b4="Ikuti laga {to} berikutnya dengan analisis gratis dan statistik langsung di YALLA90.",
            back="Semua berita transfer", monitored="sumber dipantau", stories="berita", empty="Belum ada berita transfer — meja kami menerbitkannya begitu transfer dikonfirmasi atau dilaporkan.",
            free="Gratis", loan_t="Pinjaman", transfer="Transfer", why="Apa arti label ini?",
            why_off="Dikonfirmasi data transfer resmi atau diumumkan klub.", why_rep="Dilaporkan dua media independen atau lebih; belum resmi.",
            why_rum="Hanya dilaporkan satu media. Sikapi dengan hati-hati."),
 "hi": dict(hub="ट्रांसफ़र समाचार", sub="पक्के सौदे और भरोसेमंद मीडिया की ताज़ा ख़बरें, YALLA90 ट्रांसफ़र डेस्क द्वारा जाँची गईं।",
            all="सभी", official="आधिकारिक", reported="रिपोर्ट", rumour="अफ़वाह", press="मीडिया से", sources="स्रोत",
            facts="ट्रांसफ़र विवरण", player="खिलाड़ी", fr="से", to="में", type="सौदा", date="तारीख़", status="स्थिति",
            related="और ट्रांसफ़र समाचार", desk="ट्रांसफ़र डेस्क", desk_txt="YALLA90 ट्रांसफ़र डेस्क द्वारा संपादित: EDITOR लिखते हैं, QA हर तथ्य स्रोतों से मिलाते हैं, CDO स्रोतों और आधिकारिक डेटा पर नज़र रखते हैं।",
            n="{n} स्रोत", one="1 स्रोत", joins="{p} {to} में शामिल", loan="{p} लोन पर {to} में शामिल",
            b1="{to} ने {fr} से {p} का ट्रांसफ़र पूरा किया।", b2="सौदे का प्रकार: {t}।", b3="ट्रांसफ़र {d} को दर्ज हुआ।",
            b4="{to} के अगले मैच YALLA90 पर मुफ़्त विश्लेषण और लाइव आँकड़ों के साथ देखें।",
            back="सभी ट्रांसफ़र समाचार", monitored="स्रोतों पर नज़र", stories="ख़बरें", empty="अभी कोई ट्रांसफ़र समाचार नहीं — सौदे पक्के या रिपोर्ट होते ही डेस्क प्रकाशित करता है।",
            free="फ़्री ट्रांसफ़र", loan_t="लोन", transfer="ट्रांसफ़र", why="इस बैज का मतलब?",
            why_off="आधिकारिक ट्रांसफ़र डेटा या क्लबों की घोषणा से पुष्टि।", why_rep="दो या अधिक स्वतंत्र मीडिया ने रिपोर्ट किया; अभी आधिकारिक नहीं।",
            why_rum="केवल एक मीडिया ने रिपोर्ट किया। सावधानी से पढ़ें।"),
}


# ------------------------------------------------------------------ storage
def ensure(c):
    c.executescript(SCHEMA)
    if "details" not in {r[1] for r in c.execute("PRAGMA table_info(transfer_stories)")}:
        c.execute("ALTER TABLE transfer_stories ADD COLUMN details TEXT")


def _meta(c, name, value=None):
    if value is None:
        row = c.execute("SELECT value FROM transfer_meta WHERE name=?", (name,)).fetchone()
        return row[0] if row else None
    c.execute("INSERT OR REPLACE INTO transfer_meta VALUES(?,?)", (name, str(value)))


def _now():
    return datetime.now(timezone.utc)


def _iso(d):
    return d.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s[:70].strip("-") or "transfer"


def prefix(language):
    return "" if language == "en" else f"/lang/{language}"


def path(language, story=None):
    if story is None:
        return prefix(language) + "/transfers"
    head = (story["text"].get("en") or {}).get("headline") or story.get("player") or "transfer"
    return prefix(language) + f'/transfers/{story["id"]}-{slug(head)}'


# ------------------------------------------------------------------ sources: press
def _clean(text, n=300):
    text = re.sub(r"<[^>]+>", " ", unescape(text or ""))
    return re.sub(r"\s+", " ", text).strip()[:n]


def parse_feed(raw, source):
    """[(title, link, published iso, excerpt)] from an RSS or Atom document (no DTDs, no entities)."""
    if re.search(rb"<!DOCTYPE|<!ENTITY", raw[:4096], re.I):
        return []
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return []
    out = []
    for item in root.iter():
        tag = item.tag.rsplit("}", 1)[-1]
        if tag not in ("item", "entry"):
            continue
        get = lambda name: next((ch for ch in item if ch.tag.rsplit("}", 1)[-1] == name), None)
        title = _clean((get("title").text if get("title") is not None else ""), 220)
        link_el = get("link")
        link = (link_el.get("href") or link_el.text or "").strip() if link_el is not None else ""
        when = None
        for name in ("pubDate", "published", "updated", "date"):
            el = get(name)
            if el is not None and el.text:
                try:
                    when = parsedate_to_datetime(el.text.strip())
                except (TypeError, ValueError):
                    try:
                        when = datetime.fromisoformat(el.text.strip().replace("Z", "+00:00"))
                    except ValueError:
                        when = None
                if when:
                    break
        desc = get("description") if get("description") is not None else get("summary")
        if title and link.startswith("https://"):
            when = (when or _now())
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            out.append((title, link, _iso(when), _clean(desc.text if desc is not None else "")))
    return out


def fetch_feed(url):
    req = Request(url, headers={"User-Agent": "YALLA90-TransferDesk/1.0 (+https://yalla90.app/transfers)",
                                "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"})
    with urlopen(req, timeout=10) as res:
        return res.read(3_000_000)


def club_index(data):
    """Lower-case club name -> (name, logo) for the clubs in our competitions."""
    out = {}
    for fields in (data.get("teams") or {}).values():
        if isinstance(fields, list) and fields and isinstance(fields[0], str) and len(fields[0]) >= 4:
            out[fields[0].lower()] = (fields[0], fields[4] if len(fields) > 4 else None)
    return out


def clubs_in(text, index):
    low = " " + re.sub(r"[^\w]+", " ", text.lower()) + " "
    return [v for k, v in index.items() if f" {k} " in low][:4]


def collect_press(c, data, fetch=fetch_feed, sources=SOURCES, now=None):
    now = now or _now()
    index = club_index(data)
    added, reached = 0, 0
    for name, url in sources:
        try:
            raw = fetch(url)
        except Exception:
            continue
        reached += 1
        for title, link, published, excerpt in parse_feed(raw, name):
            if not (KEYWORDS.search(title) or (name in DEDICATED and KEYWORDS.search(excerpt))):
                continue        # general football feeds: the headline itself must be about a transfer
            if published < _iso(now - timedelta(days=7)):
                continue
            ident = hashlib.sha256(link.encode()).hexdigest()[:16]
            clubs = [n for n, _ in clubs_in(title + " " + excerpt, index)]
            cur = c.execute("INSERT OR IGNORE INTO transfer_press VALUES(?,?,?,?,?,?,?,?,?)",
                            (ident, name, title, link, published, excerpt, json.dumps(clubs), None, _iso(now)))
            added += cur.rowcount
    c.execute("DELETE FROM transfer_press WHERE published<?", (_iso(now - timedelta(days=30)),))
    _meta(c, "sources_reached", reached)
    return added, reached


# ------------------------------------------------------------------ sources: official data
def _deal(kind, language):
    t = T[language]
    k = (kind or "").strip()
    if not k or k.upper() == "N/A" or k.lower() == "transfer":
        return t["transfer"]
    if k.lower() == "free":
        return t["free"]
    if "loan" in k.lower():
        return t["loan_t"]
    return k


def _date(iso, language):
    try:
        d = datetime.fromisoformat(iso[:10])
    except (TypeError, ValueError):
        return iso or ""
    return f"{d.day}.{d.month}.{d.year}"


def official_text(p, fr, to, kind, moved):
    out = {}
    for lang, t in T.items():
        loan = "loan" in (kind or "").lower() and "back" not in (kind or "").lower()
        head = (t["loan"] if loan else t["joins"]).format(p=p, to=to)
        body = [t["b1"].format(p=p, fr=fr, to=to), t["b2"].format(t=_deal(kind, lang)) + " " + t["b3"].format(d=_date(moved, lang)),
                t["b4"].format(to=to)]
        out[lang] = {"headline": head, "body": body}
    return out


def collect_official(c, data, read=None, now=None):
    """Completed moves of our clubs from API-Football /transfers (collected with the match data)."""
    import match_data
    read = read or match_data.read
    now = now or _now()
    ours = {str(k) for k in (data.get("teams") or {})}
    added = []
    for team in ours:
        for row in read("transfers", {"team": team}) or []:
            player = row.get("player") or {}
            for move in row.get("transfers") or []:
                moved = str(move.get("date") or "")
                teams = move.get("teams") or {}
                to, fr = teams.get("in") or {}, teams.get("out") or {}
                if str(to.get("id")) != team or not player.get("name") or not to.get("name"):
                    continue
                if str(fr.get("id")) == str(to.get("id")) or (fr.get("name") or "").casefold() == to["name"].casefold():
                    continue        # QA: a "move" to the same club (loan return, youth promotion) is not transfer news
                if not (_iso(now - timedelta(days=45))[:10] <= moved[:10] <= _iso(now)[:10]):
                    continue
                key = f'official:{player.get("id")}:{to.get("id")}:{moved[:10]}'
                if c.execute("SELECT 1 FROM transfer_stories WHERE key=?", (key,)).fetchone():
                    continue
                sid = hashlib.sha256(key.encode()).hexdigest()[:10]
                text = official_text(player["name"], fr.get("name") or "—", to["name"], move.get("type"), moved)
                c.execute("INSERT INTO transfer_stories(id,key,kind,player,player_id,from_name,from_logo,to_name,to_logo,status,fee,"
                          "moved,sources,text,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (sid, key, "official", player["name"], str(player.get("id") or ""), fr.get("name"), fr.get("logo"),
                           to["name"], to.get("logo"), "official", move.get("type"), moved[:10],
                           json.dumps([{"source": "API-Football", "title": "Official transfer record", "link": ""}]),
                           json.dumps(text, ensure_ascii=False), _iso(now), _iso(now)))
                added.append((player["name"], to["name"]))
    return added


# ------------------------------------------------------------------ editor (AI) + QA
PROMPT = """You are the transfer-news EDITOR of YALLA90 (yalla90.app), a football website in 10 languages.
Below are recent headlines about football transfers from several outlets (id | outlet | time | headline | excerpt).
Group the headlines that are about the SAME player move. Pick at most {n} groups that matter most (big clubs, several outlets,
newest) and that are NOT already covered (covered: {covered}).
For each chosen group write an ORIGINAL short news story. Rules:
- Use ONLY facts in the headlines/excerpts. Never invent a fee, a date, a contract length or a quote.
- Name the outlets that reported it ("according to Sky Sports and ESPN"). Do not copy the headlines' wording.
- status: "official" only if a headline says the deal is completed/signed/announced, "advanced" (agreement/medical),
  "talks" (negotiations/bid) or "rumour" (interest/links).
- details: copy ONLY what a headline/excerpt states, exactly (with currency and units), else "":
  fee (transfer fee), contract (length or "until 2030"), salary (wage, with period: per week/per year), clause (release/buy-back
  clause), option (loan option or obligation to buy, add-ons), age, position, nationality.
- 3 short paragraphs, at most 110 words per language, neutral and professional; mention the fee, contract and wage when known.
- Write it in all these languages: en, ar, ku (Central Kurdish, Arabic script), es, pt, fr, tr, fa, id, hi.
Return ONLY JSON: {{"stories":[{{"items":["id",...],"player":"...","from":"...","to":"...","status":"...","fee":"","details":{{"fee":"","contract":"","salary":"","clause":"","option":"","age":"","position":"","nationality":""}},
"lang":{{"en":{{"headline":"...","body":["...","...","..."]}}, "ar":{{...}}, ...}}}}]}}

HEADLINES:
{lines}
"""
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹०१२३४५६७८९", "0123456789" * 3)


def _key(player, to):
    norm = lambda s: re.sub(r"[^a-z]", "", (s or "").lower())
    return f"press:{norm(player)}:{norm(to)}"


DETAIL_KEYS = ("fee", "contract", "salary", "clause", "option", "age", "position", "nationality")


def verified_details(details, facts):
    """QA for deal details: every figure must appear in the sources, every word-value must be in them too."""
    if not isinstance(details, dict):
        return {}
    plain = facts.translate(DIGITS).casefold()
    numbers = set(re.findall(r"\d+(?:[.,]\d+)?", plain))
    out = {}
    for k in DETAIL_KEYS:
        v = _clean(str(details.get(k) or ""), 80)
        if not v:
            continue
        figures = re.findall(r"\d+(?:[.,]\d+)?", v.translate(DIGITS))
        if figures and not all(f in numbers for f in figures):
            continue
        if not figures and not all(w in plain for w in re.findall(r"[^\W\d_]{4,}", v.casefold())):
            continue
        out[k] = v
    return out


def qa(story, facts):
    """Problems that stop publishing: numbers no source gave, missing languages, empty text."""
    problems = []
    allowed = set(re.findall(r"\d+(?:[.,]\d+)?", facts.translate(DIGITS)))
    for lang in LANGS:
        part = (story.get("lang") or {}).get(lang) or {}
        body = part.get("body") if isinstance(part.get("body"), list) else []
        if not part.get("headline") or not body:
            problems.append(f"{lang}: missing")
            continue
        text = (part["headline"] + " " + " ".join(map(str, body))).translate(DIGITS)
        bad = [n for n in re.findall(r"\d+(?:[.,]\d+)?", text) if n not in allowed and not re.fullmatch(r"20[2-3]\d", n)]
        if bad:
            problems.append(f"{lang}: figure not in sources ({', '.join(bad[:3])})")
    return problems


def _status(items, proposed):
    if proposed == "official" and any(OFFICIAL.search(i["title"]) for i in items):
        return "official"
    return "reported" if len({i["source"] for i in items}) >= 2 else "rumour"


def write_stories(c, data, store, call=None, now=None, n=PER_RUN):
    """One AI request: group fresh headlines and write up to n stories. Returns (published, rejected)."""
    now = now or _now()
    rows = c.execute("SELECT * FROM transfer_press WHERE story IS NULL AND published>=? ORDER BY published DESC LIMIT 60",
                     (_iso(now - timedelta(days=3)),)).fetchall()
    if not rows:
        return [], []
    covered = [r[0] for r in c.execute("SELECT player FROM transfer_stories ORDER BY updated DESC LIMIT 40")]
    lines = "\n".join(f'{r["id"]} | {r["source"]} | {r["published"][:16]} | {r["title"]} | {r["excerpt"][:200]}' for r in rows)
    prompt = PROMPT.format(n=n, covered=", ".join(covered) or "none", lines=lines)
    raw = (call or ai_call)(store, prompt, now)
    try:
        parsed = json.loads(re.search(r"\{.*\}", raw or "", re.S).group(0))
        stories = parsed.get("stories") or []
    except (AttributeError, ValueError):
        return [], ["editor returned no JSON"]
    by_id = {r["id"]: dict(r) for r in rows}
    index = club_index(data)
    published, rejected = [], []
    for s in stories[:n]:
        items = [by_id[i] for i in s.get("items") or [] if i in by_id]
        if not items or not s.get("player"):
            continue
        facts = " ".join(i["title"] + " " + (i["excerpt"] or "") for i in items)
        problems = qa(s, facts)
        name = f'{s.get("player")} → {s.get("to") or "?"}'
        if problems:
            rejected.append((name, problems))
            continue
        key = _key(s["player"], s.get("to"))
        details = verified_details(s.get("details"), facts)
        sources = [{"source": i["source"], "title": i["title"], "link": i["link"], "published": i["published"]} for i in items]
        status = _status(items, s.get("status"))
        old = c.execute("SELECT id,sources FROM transfer_stories WHERE key=?", (key,)).fetchone()
        text = {lang: {"headline": _clean(s["lang"][lang]["headline"], 160),
                       "body": [_clean(p, 900) for p in s["lang"][lang]["body"][:4]]} for lang in LANGS}
        logo = lambda club: next((lg for k, (nm, lg) in index.items() if club and k == club.lower()), None)
        if old:
            merged = {x["link"]: x for x in json.loads(old["sources"]) + sources}
            sid = old["id"]
            before = json.loads(c.execute("SELECT details FROM transfer_stories WHERE id=?", (sid,)).fetchone()[0] or "{}")
            c.execute("UPDATE transfer_stories SET status=?,sources=?,text=?,updated=?,details=? WHERE id=?",
                      (status, json.dumps(list(merged.values())), json.dumps(text, ensure_ascii=False), _iso(now),
                       json.dumps(dict(before, **details), ensure_ascii=False), sid))
        else:
            sid = hashlib.sha256(key.encode()).hexdigest()[:10]
            fee = s.get("fee") if s.get("fee") and qa({"lang": {l: {"headline": s["fee"], "body": ["x"]} for l in LANGS}}, facts) == [] else None
            c.execute("INSERT INTO transfer_stories(id,key,kind,player,player_id,from_name,from_logo,to_name,to_logo,status,fee,"
                      "moved,sources,text,created,updated,details) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (sid, key, "press", _clean(s["player"], 80), None, _clean(s.get("from"), 80) or None, logo(s.get("from")),
                       _clean(s.get("to"), 80) or None, logo(s.get("to")), status, fee, None, json.dumps(sources),
                       json.dumps(text, ensure_ascii=False), _iso(now), _iso(now), json.dumps(details, ensure_ascii=False)))
        c.executemany("UPDATE transfer_press SET story=? WHERE id=?", [(sid, i["id"]) for i in items])
        published.append((name, status, len({i["source"] for i in items})))
    return published, rejected


def ai_call(store, prompt, now):
    """EDITOR's AI request inside the owner's AI budget, recorded in the usage ledger."""
    from uuid import uuid4
    from corporate import core, providers, router, workshop
    with store.open() as db, core.atomic(db):
        settings = core.config(db)
        if not workshop.enabled(settings):
            raise RuntimeError("paid AI is off")
        model, encrypted = workshop._model(db, ("openai:gpt-6-luna", "openai:gpt-6.1-terra"))
        model = dict(model, output_limit=12000, thinking_limit=12000)
        estimate = router.price(model, {"input": len(prompt.encode()) // 2 + 500, "cached": 0, "output": 12000, "thinking": 12000})
        task = core.create_task(db, {"role": "EDITOR", "title": "Transfers · stories written", "objective": "Transfer News desk",
                                     "mode": "assisted"}, "Transfer desk", now=now, occurrence="transfers:ai:" + uuid4().hex)
        blocked = router.budget(db, settings, {"role": "EDITOR", "priority": "normal"}, ({"max_cost": estimate}, prompt, model), now)
        if blocked:
            db.execute("UPDATE tasks SET state='blocked',validation=?,updated=? WHERE id=?", ("AI budget: " + blocked, core.stamp(now), task))
            raise RuntimeError("AI budget: " + blocked)
        ident = uuid4().hex
        db.execute("INSERT INTO usage VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (ident, task, model["provider"], model["registry_id"], "EDITOR", core.stamp(now), now.strftime("%Y-%m"),
                    now.date().isoformat(), estimate, None, "reserved", None, None))
        secret = providers.decrypt(encrypted)
    answer, counts, reason = None, None, None
    try:
        answer, counts = providers.generate(model["provider"], secret, model, prompt)
    except providers.ProviderError as error:
        counts, reason = error.usage, error.category or "provider_error"
    except Exception:
        reason = "execution_error"
    actual = router.price(model, counts) if router.validate_usage(counts) else None
    with store.open() as db, core.atomic(db):
        db.execute("UPDATE usage SET actual=?,status=?,tokens=?,reason=? WHERE id=?",
                   (actual if actual is not None else 0 if counts is None and reason else estimate,
                    "completed" if answer else "failed", core.encode(counts) if counts else None, reason, ident))
        db.execute("UPDATE tasks SET state=?,updated=? WHERE id=?", ("completed" if answer else "failed", core.stamp(now), task))
    if not answer:
        raise RuntimeError("editor AI failed: " + (reason or "error"))
    return answer


def _record(store, role, title, objective, ok=True, note=""):
    if store is None:
        return
    try:
        from uuid import uuid4
        from corporate import core
        with store.open() as db, core.atomic(db):
            task = core.create_task(db, {"role": role, "title": title, "objective": objective[:300]}, "Transfer desk",
                                    occurrence=f"transfers:{role}:{uuid4().hex}")
            db.execute("UPDATE tasks SET state=?,validation=?,updated=? WHERE id=?",
                       ("completed" if ok else "failed", note[:500] or None, core.stamp(), task))
    except Exception:
        pass


def run(c, data, store=None, *, fetch=fetch_feed, call=None, now=None, read=None):
    """The desk's cycle (every 30 minutes): CDO collects, EDITOR writes (AI at most every 4 hours), QA checks, CMO promotes."""
    now = now or _now()
    ensure(c)
    last = float(_meta(c, "fetched") or 0)
    if now.timestamp() - last >= FETCH_EVERY:
        added, reached = collect_press(c, data, fetch, now=now)
        official = collect_official(c, data, read, now)
        _meta(c, "fetched", now.timestamp())
        c.commit()
        if added or official:
            _record(store, "CDO", "Transfers · sources monitored", f"{reached}/{len(SOURCES)} outlets + official data",
                    note=f"{added} new transfer headlines, {len(official)} official moves")
        for player, club in official:
            _record(store, "CMO", "Transfers · official move for social", f"{player} → {club}",
                    note="Official transfer confirmed by data: share the card on social media")
    c.execute("DELETE FROM transfer_stories WHERE kind='official' AND lower(coalesce(from_name,''))=lower(coalesce(to_name,''))")
    out = {"published": [], "rejected": []}
    if store is not None and now.timestamp() - float(_meta(c, "written") or 0) >= AI_EVERY:
        if c.execute("SELECT 1 FROM transfer_press WHERE story IS NULL AND published>=? LIMIT 1",
                     (_iso(now - timedelta(days=3)),)).fetchone():
            _meta(c, "written", now.timestamp())
            c.commit()
            try:
                out["published"], out["rejected"] = write_stories(c, data, store, call, now)
            except RuntimeError as error:
                import sys
                print(f"transfers: editor did not write ({error})", file=sys.stderr)
                _record(store, "EDITOR", "Transfers · stories not written", str(error)[:300], ok=False)
            c.commit()
            if out["published"] or out["rejected"]:
                _record(store, "QA", "Transfers · facts checked",
                        f'{len(out["published"])} passed, {len(out["rejected"])} stopped',
                        ok=not out["rejected"], note="; ".join(f"{n}: {', '.join(p)}" for n, p in out["rejected"])[:500])
    return out


# ------------------------------------------------------------------ reading
def _row(r):
    d = dict(r)
    try:
        d["details"] = json.loads(d.get("details") or "{}")
    except ValueError:
        d["details"] = {}
    d["sources"] = json.loads(d["sources"])
    d["text"] = json.loads(d["text"])
    return d


def stories(c, limit=60, status=None, exclude=None):
    ensure(c)
    sql, args = "SELECT * FROM transfer_stories", []
    if status:
        sql += " WHERE status=?"
        args.append(status)
    sql += " ORDER BY updated DESC LIMIT ?"
    args.append(limit + 1)
    return [_row(r) for r in c.execute(sql, args) if r["id"] != exclude][:limit]


def story(c, ident):
    ensure(c)
    r = c.execute("SELECT * FROM transfer_stories WHERE id=?", (ident,)).fetchone()
    return _row(r) if r else None


def press(c, limit=20):
    ensure(c)
    rows = c.execute("SELECT source,title,link,published FROM transfer_press WHERE story IS NULL ORDER BY published DESC LIMIT ?",
                     (limit * 3,))            # headlines already written up as a story are not listed twice
    return [dict(r) for r in rows if r["source"] in DEDICATED or KEYWORDS.search(r["title"])][:limit]


def text(s, language):
    return s["text"].get(language) or s["text"].get("en") or {"headline": s.get("player") or "", "body": []}


# ------------------------------------------------------------------ pages
CSS = """
.tr-top{margin:6px 0 14px}.tr-top h1{margin:0 0 4px;font-size:clamp(24px,5vw,32px);font-weight:900;letter-spacing:-.01em}
.tr-top p{margin:0;color:var(--mute);line-height:1.6}
.tr-kpis{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.tr-kpis span{display:inline-flex;align-items:center;gap:6px;padding:7px 12px;border-radius:999px;background:var(--sf);border:1px solid var(--line);
 font-size:13px;font-weight:700;color:var(--mute)}.tr-kpis b{color:var(--ink);font-size:15px}
.tr-chips{display:flex;gap:8px;overflow-x:auto;padding:4px 0 14px;scrollbar-width:none}.tr-chips::-webkit-scrollbar{display:none}
.tr-chips a{flex:none;padding:8px 14px;border-radius:999px;border:1px solid var(--line);background:var(--sf);font-weight:700;font-size:13px;
 color:var(--ink);text-decoration:none}
.tr-chips a[aria-current]{background:var(--acc);color:#fff;border-color:var(--acc)}
.tr-layout{display:grid;gap:16px}@media(min-width:960px){.tr-layout{grid-template-columns:minmax(0,1.7fr) minmax(0,1fr)}}
.tr-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:12px;align-content:start}
.tr-card{display:grid;gap:12px;padding:16px;border-radius:18px;background:var(--sf);border:1px solid var(--line);color:var(--ink);text-decoration:none;
 transition:transform .15s,box-shadow .15s,border-color .15s}
.tr-card:hover{transform:translateY(-2px);border-color:var(--acc);box-shadow:0 10px 26px #0000001a}
.tr-move{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:8px;background:var(--sf2);border-radius:14px;padding:12px 8px}
.tr-club{display:grid;justify-items:center;gap:6px;text-align:center;font-size:12px;font-weight:700;color:var(--mute);min-width:0}
.tr-club bdi{max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tr-crest{width:46px;height:46px;border-radius:50%;background:#fff;display:grid;place-items:center;overflow:hidden;
 box-shadow:0 0 0 1px var(--line),0 3px 10px #00000014;font-weight:900;color:#0b2a1f;font-size:13px}
.tr-crest img{width:74%;height:74%;object-fit:contain}
.tr-arrow{display:grid;place-items:center;width:34px;height:34px;border-radius:50%;background:var(--accbg,var(--sf));color:var(--acc);font-weight:900;font-size:16px}
[dir=rtl] .tr-arrow{transform:scaleX(-1)}
.tr-player{font-weight:900;font-size:17px;line-height:1.3}.tr-head{font-size:14px;line-height:1.5;color:var(--mute)}
.tr-foot{display:flex;flex-wrap:wrap;gap:6px;align-items:center;font-size:12px;color:var(--mute)}
.tr-src-names{font-weight:700;color:var(--ink)}.tr-when{flex-basis:100%}
.tr-badge{display:inline-flex;align-items:center;gap:4px;padding:4px 10px;border-radius:999px;font-size:12px;font-weight:800}
.tr-badge.official{background:#1f9d6322;color:#1f9d63}.tr-badge.reported{background:#e0a72e26;color:#b7801a}.tr-badge.rumour{background:#8a94a026;color:var(--mute)}
.tr-card.feature{grid-column:1/-1;padding:20px;border-width:2px;border-color:var(--acc);background:linear-gradient(160deg,var(--accbg,var(--sf2)),var(--sf) 60%)}
.tr-card.feature .tr-player{font-size:22px}.tr-card.feature .tr-head{font-size:16px;color:var(--ink)}
.tr-card.feature .tr-crest{width:64px;height:64px}.tr-card.feature .tr-move{background:var(--sf)}
.tr-eyebrow{font-size:11.5px;font-weight:900;letter-spacing:.08em;text-transform:uppercase;color:var(--acc)}
.tr-side{display:grid;gap:14px;align-content:start}
.tr-box{background:var(--sf);border:1px solid var(--line);border-radius:18px;padding:16px}.tr-box h2{font-size:16px;margin:0 0 12px}
.tr-press{list-style:none;margin:0;padding:0;display:grid;gap:0}
.tr-press li{display:grid;gap:3px;font-size:13.5px;line-height:1.45;padding:10px 0;border-top:1px solid var(--line)}.tr-press li:first-child{border-top:0;padding-top:0}
.tr-press a{color:var(--ink);text-decoration:none;font-weight:700}.tr-press a:hover{color:var(--acc)}.tr-press small{color:var(--mute)}
.tr-legend{display:grid;gap:8px;font-size:13px;line-height:1.5;color:var(--mute)}.tr-legend div{display:grid;grid-template-columns:auto 1fr;gap:8px;align-items:start}
.tr-hero{background:var(--sf);border:1px solid var(--line);border-radius:22px;padding:20px 16px;margin:8px 0 16px}
.tr-big{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:12px}
.tr-big .side{display:grid;justify-items:center;gap:8px;text-align:center;font-weight:800}.tr-big .tr-crest{width:78px;height:78px}
.tr-big .mid{display:grid;justify-items:center;gap:8px}
.tr-meta{text-align:center;margin:14px 0 0;color:var(--mute);font-size:14px}.tr-meta b{color:var(--ink);font-size:18px;display:block}
.tr-art{background:var(--sf);border:1px solid var(--line);border-radius:18px;padding:18px}
.tr-art h1{font-size:clamp(22px,4.6vw,30px);line-height:1.25;margin:4px 0 12px;font-weight:900}
.tr-art .lead{font-size:17px;line-height:1.8;font-weight:500}.tr-art p{line-height:1.8}
.tr-facts{display:grid;grid-template-columns:auto minmax(0,1fr);gap:0;margin:0;font-size:14px}
.tr-facts dt,.tr-facts dd{padding:9px 0;border-top:1px solid var(--line)}.tr-facts dt{color:var(--mute);padding-inline-end:14px}.tr-facts dd{margin:0;font-weight:800}
.tr-src{list-style:none;margin:0;padding:0;display:grid;gap:10px;font-size:14px}.tr-src a{color:var(--acc);font-weight:700}
.tr-next{display:grid;grid-template-columns:auto 1fr auto;gap:10px;align-items:center;padding:10px;border-radius:14px;background:var(--sf2);
 text-decoration:none;color:var(--ink);margin-top:8px}.tr-next small{display:block;color:var(--mute);font-size:12px}
.tr-more{margin-top:24px}.tr-more-h{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:10px}
.tr-more-h h2{font-size:19px;margin:0}.tr-more-h small{font-size:12px;color:var(--mute);background:var(--sf);border:1px solid var(--line);
 border-radius:999px;padding:2px 9px;vertical-align:middle}
.tr-snav{display:flex;gap:6px}.tr-sbtn{width:38px;height:38px;border-radius:50%;border:1px solid var(--line);background:var(--sf);color:var(--ink);
 font-size:22px;line-height:1;cursor:pointer}.tr-sbtn:hover{border-color:var(--acc);color:var(--acc)}
[dir=rtl] .tr-sbtn{transform:scaleX(-1)}
.tr-slides{display:grid;grid-auto-flow:column;grid-auto-columns:min(82%,300px);gap:12px;overflow-x:auto;scroll-snap-type:x mandatory;
 scroll-padding:0 2px;padding:2px 2px 10px;scrollbar-width:none;overscroll-behavior-x:contain}.tr-slides::-webkit-scrollbar{display:none}
.tr-slides>.tr-card{scroll-snap-align:start;align-content:start}
.tr-slides .tr-crest{width:40px;height:40px}.tr-slides .tr-player{font-size:15.5px}
.tr-pslide{background:linear-gradient(160deg,var(--sf2),var(--sf));align-content:space-between!important;min-height:200px}
.tr-pslide .tr-player{font-size:15px;line-height:1.45}
.tr-dots{display:flex;justify-content:center;gap:6px;margin-top:4px}.tr-dots i{width:7px;height:7px;border-radius:99px;background:var(--line);transition:all .2s}
.tr-dots i.on{width:20px;background:var(--acc)}
.tr-fee{display:inline-flex;align-items:center;gap:4px;padding:4px 10px;border-radius:999px;font-size:12px;font-weight:800;
 background:var(--sf2);border:1px solid var(--line);color:var(--ink)}
.tr-keys{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-bottom:10px}
.tr-key{background:var(--sf2);border-radius:14px;padding:10px;display:grid;gap:4px;min-width:0}
.tr-key small{font-size:11.5px;color:var(--mute);font-weight:700}.tr-key b{font-size:15px;line-height:1.3;overflow-wrap:anywhere}
.tr-nr{font-size:12px;font-weight:600;color:var(--mute)}
@media(max-width:380px){.tr-keys{grid-template-columns:1fr}}
.tr-cta{display:inline-flex;padding:10px 16px;border-radius:999px;font-weight:800;text-decoration:none;background:var(--acc);color:#fff;margin:10px 0 0}
"""


EXTRA = {
 "en": ("Official transfer records", "How we verify", "Next match", "Top story", "Analysis"),
 "ku": ("تۆماری فەرمیی گواستنەوەکان", "چۆن پشتڕاستی دەکەینەوە", "یاریی داهاتوو", "هەواڵی سەرەکی", "شیکاری"),
 "ar": ("سجلات الانتقالات الرسمية", "كيف نتحقق", "المباراة القادمة", "الخبر الرئيسي", "التحليل"),
 "es": ("Registros oficiales de fichajes", "Cómo verificamos", "Próximo partido", "Noticia principal", "Análisis"),
 "pt": ("Registros oficiais de transferências", "Como verificamos", "Próximo jogo", "Destaque", "Análise"),
 "fr": ("Registres officiels des transferts", "Notre vérification", "Prochain match", "À la une", "Analyse"),
 "tr": ("Resmî transfer kayıtları", "Nasıl doğruluyoruz", "Sıradaki maç", "Manşet", "Analiz"),
 "fa": ("سوابق رسمی نقل‌وانتقالات", "چگونه تأیید می‌کنیم", "بازی بعدی", "خبر اصلی", "تحلیل"),
 "id": ("Catatan transfer resmi", "Cara kami memverifikasi", "Laga berikutnya", "Berita utama", "Analisis"),
 "hi": ("आधिकारिक ट्रांसफ़र रिकॉर्ड", "हम कैसे जाँचते हैं", "अगला मैच", "मुख्य ख़बर", "विश्लेषण"),
}
DEAL = {   # deal box labels: title, fee, contract, salary, clause, option, age, position, nationality, not reported
 "en": ("Deal details", "Transfer fee", "Contract", "Salary", "Release clause", "Option / add-ons", "Age", "Position", "Nationality", "Not reported yet"),
 "ku": ("وردەکاریی گرێبەست", "نرخی گواستنەوە", "ماوەی گرێبەست", "مووچە", "مەرجی دەرچوون", "بژاردەی کڕین / پاداشت", "تەمەن", "پۆست", "نەتەوە", "هێشتا ڕانەگەیەنراوە"),
 "ar": ("تفاصيل الصفقة", "قيمة الانتقال", "مدة العقد", "الراتب", "الشرط الجزائي", "خيار الشراء / الحوافز", "العمر", "المركز", "الجنسية", "لم يُعلن بعد"),
 "es": ("Detalles del traspaso", "Precio del traspaso", "Contrato", "Salario", "Cláusula de rescisión", "Opción / variables", "Edad", "Posición", "Nacionalidad", "Aún no publicado"),
 "pt": ("Detalhes do negócio", "Valor da transferência", "Contrato", "Salário", "Multa rescisória", "Opção / bônus", "Idade", "Posição", "Nacionalidade", "Ainda não divulgado"),
 "fr": ("Détails du transfert", "Montant du transfert", "Contrat", "Salaire", "Clause libératoire", "Option / bonus", "Âge", "Poste", "Nationalité", "Pas encore communiqué"),
 "tr": ("Transfer detayları", "Bonservis bedeli", "Sözleşme", "Maaş", "Serbest kalma maddesi", "Opsiyon / bonuslar", "Yaş", "Mevki", "Uyruk", "Henüz açıklanmadı"),
 "fa": ("جزئیات قرارداد", "مبلغ انتقال", "مدت قرارداد", "دستمزد", "بند فسخ", "گزینه خرید / پاداش", "سن", "پست", "ملیت", "هنوز اعلام نشده"),
 "id": ("Detail transfer", "Biaya transfer", "Kontrak", "Gaji", "Klausul pelepasan", "Opsi / bonus", "Usia", "Posisi", "Kewarganegaraan", "Belum dilaporkan"),
 "hi": ("डील की जानकारी", "ट्रांसफ़र फ़ीस", "अनुबंध", "वेतन", "रिलीज़ क्लॉज़", "विकल्प / बोनस", "उम्र", "पोज़िशन", "राष्ट्रीयता", "अभी घोषित नहीं"),
}
TRACKING = re.compile(r"(?:utm_[a-z]+|at_[a-z_]+|cmp|CMP|ito|intcmp|ns_[a-z]+|ocid)=[^&]*&?")


def _e(language, i):
    return EXTRA.get(language, EXTRA["en"])[i]


def clean_link(url):
    """Outlet links without tracking parameters."""
    if "?" not in url:
        return url
    base, query = url.split("?", 1)
    query = TRACKING.sub("", query).strip("&")
    return base + ("?" + query if query else "")


def _crest(name, logo):
    if logo:
        from league_seo import small
        return f'<span class="tr-crest"><img src="{escape(small(logo))}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()"></span>'
    initials = "".join(w[0] for w in (name or "?").split()[:2]).upper()
    return f'<span class="tr-crest">{escape(initials)}</span>'


def _badge(s, language):
    t = T[language]
    icon = {"official": "✅", "reported": "📰", "rumour": "💬"}[s["status"]]
    return f'<span class="tr-badge {s["status"]}">{icon} {escape(t[s["status"]])}</span>'


def _count(s, language):
    t = T[language]
    n = len({x["source"] for x in s["sources"]})
    return t["one"] if n == 1 else t["n"].format(n=n)


def _source_names(s, language):
    names = []
    for x in s["sources"]:
        name = _e(language, 0) if x["source"] == "API-Football" else x["source"]
        if name not in names:
            names.append(name)
    return ", ".join(names[:3]) + (f" +{len(names) - 3}" if len(names) > 3 else "")


def _ago(iso):
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return ""
    return f"{d:%d.%m.%Y %H:%M} UTC"


def _move(s):
    return (f'<div class="tr-move"><div class="tr-club">{_crest(s["from_name"], s["from_logo"])}<bdi>{escape(s["from_name"] or "—")}</bdi></div>'
            f'<span class="tr-arrow">→</span>'
            f'<div class="tr-club">{_crest(s["to_name"], s["to_logo"])}<bdi>{escape(s["to_name"] or "—")}</bdi></div></div>')


def fill_logos(items, data):
    """Crests for clubs named only in headlines (API-Football logos, matched by name)."""
    import club_logos
    for s in items:
        for side in ("from", "to"):
            if s.get(side + "_name") and not s.get(side + "_logo"):
                s[side + "_logo"] = club_logos.find(s[side + "_name"], data or {})
    return items


def _fee(s, language):
    det = s.get("details") or {}
    if det.get("fee"):
        return det["fee"]
    if s.get("fee"):
        return _deal(s["fee"], language) if s["kind"] == "official" else s["fee"]
    return None


def _fee_chip(s, language):
    fee = _fee(s, language)
    return f'<span class="tr-fee">💶 <bdi>{escape(fee)}</bdi></span>' if fee else ""


def card(s, language, feature=False):
    tx = text(s, language)
    eyebrow = f'<span class="tr-eyebrow">{escape(_e(language, 3))}</span>' if feature else ""
    return (f'<a class="tr-card{" feature" if feature else ""}" href="{path(language, s)}">{eyebrow}{_move(s)}'
            f'<div><div class="tr-player"><bdi>{escape(s["player"] or "")}</bdi></div><div class="tr-head">{escape(tx["headline"])}</div></div>'
            f'<div class="tr-foot">{_badge(s, language)}{_fee_chip(s, language)}<span class="tr-src-names">{escape(_source_names(s, language))}</span>'
            f'<span class="tr-when">🕒 <bdi dir="ltr">{escape(_ago(s["updated"]))}</bdi></span></div></a>')


def slider(related, press_items, language):
    """"More transfer news": a swipeable row of our stories, then the latest headlines from the outlets."""
    t = T[language]
    slides = [card(r, language) for r in related]
    for p_ in press_items:
        slides.append(f'<a class="tr-card tr-pslide" href="{escape(clean_link(p_["link"]), quote=True)}" target="_blank" rel="nofollow noopener noreferrer">'
                      f'<span class="tr-eyebrow">🗞️ {escape(p_["source"])}</span><div class="tr-player"><bdi>{escape(p_["title"])}</bdi></div>'
                      f'<div class="tr-foot"><span class="tr-badge rumour">↗ {escape(p_["source"])}</span>'
                      f'<span><bdi dir="ltr">{escape(_ago(p_["published"]))}</bdi></span></div></a>')
    if not slides:
        return ""
    nav = ('<div class="tr-snav"><button type="button" class="tr-sbtn" data-d="-1" aria-label="‹">‹</button>'
           '<button type="button" class="tr-sbtn" data-d="1" aria-label="›">›</button></div>') if len(slides) > 1 else ""
    return (f'<section class="tr-more"><div class="tr-more-h"><h2>🔁 {escape(t["related"])} <small>{len(slides)}</small></h2>{nav}</div>'
            f'<div class="tr-slides" tabindex="0">{"".join(slides)}</div><div class="tr-dots"></div></section>'
            "<script>(()=>{const r=document.currentScript.previousElementSibling,s=r.querySelector('.tr-slides'),d=r.querySelector('.tr-dots');"
            "if(!s)return;const n=s.children.length,rtl=getComputedStyle(s).direction==='rtl';"
            "for(let i=0;i<Math.min(n,12);i++){const b=document.createElement('i');d.append(b)}"
            "const step=()=>s.children[0].getBoundingClientRect().width+12;"
            "r.querySelectorAll('.tr-sbtn').forEach(b=>b.onclick=()=>s.scrollBy({left:(+b.dataset.d)*step()*(rtl?-1:1),behavior:'smooth'}));"
            "const dot=()=>{const i=Math.min(d.children.length-1,Math.round(Math.abs(s.scrollLeft)/step()));"
            "[...d.children].forEach((x,k)=>x.classList.toggle('on',k===i))};s.addEventListener('scroll',dot,{passive:true});dot()})()</script>")


def legend(language):
    t = T[language]
    return (f'<section class="tr-box"><h2>🔎 {escape(_e(language, 1))}</h2><div class="tr-legend">'
            f'<div>{_badge({"status": "official"}, language)}<span>{escape(t["why_off"])}</span></div>'
            f'<div>{_badge({"status": "reported"}, language)}<span>{escape(t["why_rep"])}</span></div>'
            f'<div>{_badge({"status": "rumour"}, language)}<span>{escape(t["why_rum"])}</span></div></div></section>')


def hub(items, press_items, language, current=None, reached=None, counts=None):
    t = T[language]
    chips = '<nav class="tr-chips">' + "".join(
        f'<a href="{path(language)}{"" if not k else "?status=" + k}"{" aria-current=page" if current == k else ""}>{escape(label)}</a>'
        for k, label in ((None, t["all"]), ("official", "✅ " + t["official"]), ("reported", "📰 " + t["reported"]), ("rumour", "💬 " + t["rumour"]))) + '</nav>'
    counts = counts or {}
    kpis = (f'<div class="tr-kpis"><span><b>{len(SOURCES) + 1}</b> {escape(t["monitored"])}</span>'
            + "".join(f'<span>{icon} <b>{counts[k]}</b> {escape(t[k])}</span>' for k, icon in (("official", "✅"), ("reported", "📰"), ("rumour", "💬"))
                      if counts.get(k)) + "</div>")
    top = f'<header class="tr-top"><h1>🔁 {escape(t["hub"])}</h1><p>{escape(t["sub"])}</p>{kpis}</header>'
    cards = "".join(card(s, language, feature=(i == 0 and not current)) for i, s in enumerate(items)) or \
        f'<div class="tr-box"><p class="tr-head" style="margin:0">{escape(t["empty"])}</p></div>'
    press_html = ""
    if press_items:
        press_html = (f'<section class="tr-box"><h2>🗞️ {escape(t["press"])}</h2><ul class="tr-press">' + "".join(
            f'<li><a href="{escape(clean_link(p["link"]), quote=True)}" target="_blank" rel="nofollow noopener noreferrer"><bdi>{escape(p["title"])}</bdi></a>'
            f'<small>{escape(p["source"])} · <bdi dir="ltr">{escape(_ago(p["published"]))}</bdi></small></li>' for p in press_items) + '</ul></section>')
    return (f'<style>{CSS}</style>{top}{chips}<div class="tr-layout"><div class="tr-list">{cards}</div>'
            f'<aside class="tr-side">{press_html}</aside></div>')


def next_matches(data, s, language):
    """The clubs' next fixtures on YALLA90 (real schedule), linked to their match pages."""
    import seo as _seo
    teams = data.get("teams") or {}
    out = []
    for club in (s["to_name"], s["from_name"]):
        if not club:
            continue
        ids = {k for k, row in teams.items() if row and str(row[0]).casefold() == club.casefold()}
        if not ids:
            continue
        m = min((m for m in data.get("matches") or [] if str(m["hk"]) in ids or str(m["ak"]) in ids), key=lambda m: m["kickoff"], default=None)
        if not m:
            continue
        name = lambda k: (teams.get(str(k)) or [str(k)])[0]
        logo = lambda k: (lambda r: r[4] if len(r) > 4 else None)(teams.get(str(k)) or [])
        out.append(f'<a class="tr-next" href="{escape(_seo.path(language, str(m["id"])), quote=True)}">{_crest(name(m["hk"]), logo(m["hk"]))}'
                   f'<span><b><bdi>{escape(name(m["hk"]))}</bdi> – <bdi>{escape(name(m["ak"]))}</bdi></b>'
                   f'<small><bdi dir="ltr">{escape(_ago(m["kickoff"]))}</bdi></small></span>{_crest(name(m["ak"]), logo(m["ak"]))}</a>')
    return (f'<section class="tr-box"><h2>📅 {escape(_e(language, 2))}</h2>{"".join(out)}</section>') if out else ""


def article(s, language, related, data=None, press_items=None):
    t = T[language]
    tx = text(s, language)
    body = tx.get("body") or []
    big = (f'<div class="tr-big"><div class="side">{_crest(s["from_name"], s["from_logo"])}<bdi>{escape(s["from_name"] or "—")}</bdi></div>'
           f'<div class="mid"><span class="tr-arrow">→</span>{_badge(s, language)}</div>'
           f'<div class="side">{_crest(s["to_name"], s["to_logo"])}<bdi>{escape(s["to_name"] or "—")}</bdi></div></div>')
    hero = (f'<section class="tr-hero">{big}<p class="tr-meta"><b><bdi>{escape(s["player"] or "")}</bdi></b>'
            f'{escape(_source_names(s, language))} · <bdi dir="ltr">{escape(_ago(s["updated"]))}</bdi></p></section>')
    text_html = (f'<article class="tr-art"><span class="tr-eyebrow">{escape(t["hub"])}</span><h1>{escape(tx["headline"])}</h1>'
                 + (f'<p class="lead">{escape(body[0])}</p>' if body else "") + "".join(f"<p>{escape(p)}</p>" for p in body[1:])
                 + f'<a class="tr-cta" href="{path(language)}">🔁 {escape(t["back"])}</a></article>')
    D = DEAL.get(language, DEAL["en"])
    det = s.get("details") or {}
    nr = f'<span class="tr-nr">{escape(D[9])}</span>'
    key_rows = [(D[1], _fee(s, language)), (D[2], det.get("contract")), (D[3], det.get("salary"))]
    more_rows = [(D[4], det.get("clause")), (D[5], det.get("option")), (D[6], det.get("age")), (D[7], det.get("position")),
                 (D[8], det.get("nationality")), (t["date"], _date(s["moved"], language) if s["moved"] else None),
                 (t["fr"], s["from_name"]), (t["to"], s["to_name"]), (t["status"], t[s["status"]])]
    cell = lambda v: f'<bdi>{escape(str(v))}</bdi>' if v else nr
    keys = "".join(f'<div class="tr-key"><small>{escape(k)}</small><b>{cell(v)}</b></div>' for k, v in key_rows)
    facts_html = (f'<section class="tr-box"><h2>💼 {escape(D[0])}</h2><div class="tr-keys">{keys}</div><dl class="tr-facts">'
                  + "".join(f'<dt>{escape(k)}</dt><dd><bdi>{escape(str(v))}</bdi></dd>' for k, v in more_rows if v) + '</dl></section>')
    src = (f'<section class="tr-box"><h2>🔗 {escape(t["sources"])} · {escape(_count(s, language))}</h2><ul class="tr-src">' + "".join(
        (f'<li><b>{escape(x["source"])}</b> — <a href="{escape(clean_link(x["link"]), quote=True)}" target="_blank" rel="nofollow noopener noreferrer">'
         f'<bdi>{escape(x["title"])}</bdi></a></li>') if x.get("link") else f'<li><b>{escape(_e(language, 0))}</b> · API-Football</li>'
        for x in s["sources"]) + '</ul></section>')
    more = slider(related, press_items or [], language)
    nxt = next_matches(data or {}, s, language)
    return (f'<style>{CSS}</style>{hero}<div class="tr-layout"><div>{text_html}</div>'
            f'<aside class="tr-side">{facts_html}{nxt}{src}</aside></div>{more}')


def json_ld(s, language, origin):
    tx = text(s, language)
    url = origin + path(language, s)
    return {"@context": "https://schema.org", "@type": "NewsArticle", "headline": tx["headline"][:110],
            "description": (tx.get("body") or [""])[0][:300], "inLanguage": seo.language_tag(language), "mainEntityOfPage": url,
            "datePublished": s["created"], "dateModified": s["updated"],
            "author": {"@type": "Organization", "name": "YALLA90 Transfer Desk", "url": origin + "/transfers"},
            "publisher": {"@type": "Organization", "name": "YALLA90", "logo": {"@type": "ImageObject", "url": origin + "/brand/yalla90-sm.webp"}},
            "citation": [x["link"] for x in s["sources"] if x.get("link")][:8]}


def sitemap_groups(c, limit=300):
    out = [[(lang, path(lang)) for lang in LANGS] + [("x-default", path("en"))]]
    for s in stories(c, limit):
        out.append([(lang, path(lang, s)) for lang in LANGS] + [("x-default", path("en", s))])
    return out
