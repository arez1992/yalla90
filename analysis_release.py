"""Release-gated public surfaces for reviewed V3 analysis."""
from contextlib import closing
from datetime import date
from html import escape
from urllib.parse import urlsplit
import os
import re

from fastapi import HTTPException
from fastapi.responses import HTMLResponse

import archive_policy
import seo
import site_nav

SCHEMA = """
CREATE TABLE IF NOT EXISTS football_analysis_publication (
 language TEXT NOT NULL, slug TEXT NOT NULL, article_key TEXT NOT NULL,
 approved_by INTEGER NOT NULL, approved_at TEXT NOT NULL, public_at TEXT NOT NULL,
 PRIMARY KEY(language,slug), UNIQUE(article_key,language)
);
CREATE TABLE IF NOT EXISTS football_premium_release (
 language TEXT NOT NULL, slug TEXT NOT NULL, approver INT NOT NULL, released_at TEXT NOT NULL,
 PRIMARY KEY(language,slug)
);
CREATE TABLE IF NOT EXISTS football_analysis_decisions (
 id INTEGER PRIMARY KEY, language TEXT NOT NULL, slug TEXT NOT NULL,
 actor INTEGER NOT NULL, decision TEXT NOT NULL, recorded_at TEXT NOT NULL
);
"""
LABELS=dict(zip(("en","ar","ku","es","pt","fr","tr","fa","id","hi"),
                ("Analysis","التحليل","شیکردنەوە","Análisis","Análises","Analyses",
                 "Analiz","تحلیل","Analisis","विश्लेषण")))


EMPTY = dict(zip(LABELS, (
    "No approved articles yet.", "لا توجد مقالات معتمدة بعد.", "هێشتا هیچ وتارێکی پەسەندکراو نییە.",
    "Aún no hay artículos aprobados.", "Ainda não há artigos aprovados.", "Aucun article approuvé pour le moment.",
    "Henüz onaylanmış makale yok.", "هنوز مقالهٔ تأییدشده‌ای وجود ندارد.", "Belum ada artikel yang disetujui.",
    "अभी कोई स्वीकृत लेख नहीं है।",
)))


AUTO_INDEX=None


def enabled():
    return os.environ.get("YALLA90_V31_COMMUNITY_RELEASE")=="1" or os.environ.get("YALLA90_V3_ANALYSIS_RELEASE")=="1"


def path(language, slug=None):
    return ("" if language=="en" else f"/lang/{language}")+"/analysis"+(f"/{slug}" if slug else "")


def articles(db):
    return db.execute("""SELECT a.*,p.article_key,p.public_at FROM football_analysis_publication p
        JOIN football_analysis a USING(language,slug) JOIN football_analysis_reviews r USING(language,slug)
        WHERE a.access='free' AND r.visible=1 ORDER BY p.public_at DESC LIMIT 2000""").fetchall()


def sitemap_groups(db):
    if not enabled():
        return ()
    groups={}
    for row in articles(db):
        groups.setdefault(row["article_key"],[]).append((row["language"],path(row["language"],row["slug"])))
    return tuple(tuple(links+[("x-default",next((url for lang,url in links if lang=="en"),links[0][1]))])
                 for links in groups.values())


def approve(db, language, slug, article_key, actor, now):
    row=db.execute("""SELECT a.author,a.access,a.fixture,a.phase,r.reviewer,r.visible FROM football_analysis a
                      LEFT JOIN football_analysis_reviews r USING(language,slug)
                      WHERE a.language=? AND a.slug=?""",(language,slug)).fetchone()
    if not row or not row["visible"] or row["author"]==row["reviewer"] or row["author"]==actor:
        raise HTTPException(409,"An independent review and release decision are required")
    if row["access"]!="free":
        raise HTTPException(409,"Premium analysis must stay on entitlement-protected routes")
    existing=db.execute("""SELECT p.language,p.slug,a.fixture,a.phase FROM football_analysis_publication p
        JOIN football_analysis a USING(language,slug) WHERE p.article_key=? OR (p.language=? AND p.slug=?)""",
        (article_key,language,slug)).fetchall()
    for publication in existing:
        if publication["language"]==language and publication["slug"]!=slug:
            raise HTTPException(409,"This translation group already has an article in that language")
        if (publication["fixture"],publication["phase"])!=(row["fixture"],row["phase"]):
            raise HTTPException(409,"Translations must cover the same fixture and editorial phase")
    stamp=now.isoformat()
    inserted=db.execute("""INSERT INTO football_analysis_publication VALUES(?,?,?,?,?,?)
                  ON CONFLICT(language,slug) DO NOTHING""",(language,slug,article_key,actor,stamp,stamp))
    if not inserted.rowcount:
        return
    db.execute("INSERT INTO football_analysis_decisions(language,slug,actor,decision,recorded_at) VALUES(?,?,?,?,?)",
               (language,slug,actor,"approve-release",stamp))


def approve_premium(db, language, slug, actor, now):
    row=db.execute("""SELECT a.author,r.reviewer,r.visible FROM football_analysis a
        JOIN football_analysis_reviews r USING(language,slug)
        WHERE a.language=? AND a.slug=? AND a.access='premium'""",(language,slug)).fetchone()
    if not row or not row["visible"] or len({row["author"],row["reviewer"],actor})<3:
        raise HTTPException(409,"Separate author, reviewer and release approver required")
    if db.execute("SELECT 1 FROM football_premium_release WHERE language=? AND slug=?",(language,slug)).fetchone():
        return
    day=now.date().isoformat()
    if db.execute("SELECT COUNT(*) FROM football_analysis_decisions WHERE decision='approve-premium' AND language=? AND substr(recorded_at,1,10)=?",
                  (language,day)).fetchone()[0]>=5:
        raise HTTPException(409,"Five Premium releases already recorded for this language and UTC day")
    db.execute("INSERT INTO football_premium_release VALUES(?,?,?,?)",(language,slug,actor,now.isoformat()))
    db.execute("INSERT INTO football_analysis_decisions(language,slug,actor,decision,recorded_at) VALUES(?,?,?,?,?)",
               (language,slug,actor,"approve-premium",now.isoformat()))


def daily_queue(db, day, language):
    count=db.execute("""SELECT COUNT(*) FROM football_analysis_publication p
                        JOIN football_analysis a USING(language,slug) JOIN football_analysis_reviews r USING(language,slug)
                        WHERE p.language=? AND substr(p.public_at,1,10)=? AND a.access='free' AND r.visible=1""",
                     (language,day)).fetchone()[0]
    candidates=db.execute("""SELECT a.slug,a.title,a.fixture FROM football_analysis a
                            JOIN football_analysis_reviews r USING(language,slug)
                            LEFT JOIN football_analysis_publication p USING(language,slug)
                            WHERE a.language=? AND a.access='free' AND r.visible=1 AND p.slug IS NULL
                            ORDER BY r.reviewed LIMIT 10""",(language,)).fetchall()
    premium=db.execute("""SELECT COUNT(*) FROM football_analysis a JOIN football_analysis_reviews r USING(language,slug)
                    WHERE a.language=? AND a.access='premium' AND r.visible=1 AND substr(r.reviewed,1,10)=?""",
                    (language,day)).fetchone()[0]
    return {"day":day,"target":2,"approved":count,"remaining":max(0,2-count),
            "premium_target_max":5,"premium_reviewed":premium,
            "reviewed_candidates":[dict(row) for row in candidates]}


def performance(snapshot, now, day):
    rows={}
    for row in (snapshot or {}).get("past",[]):
        if row.get("id") is not None and str(row.get("kickoff",""))[:10]==day:
            rows.setdefault(str(row["id"]),[]).append(row)
    correct=evaluated=excluded=0
    for group in rows.values():
        row=group[0]
        score=row.get("score")
        if isinstance(score,str) and re.fullmatch(r"[0-9]{1,2}-[0-9]{1,2}",score):
            score=[int(part) for part in score.split("-")]
        if (len(group)!=1 or row.get("bf") or not archive_policy.eligible(row,now)
                or not isinstance(score,list) or len(score)!=2 or any(type(value) is not int or value<0 for value in score)):
            excluded+=1
            continue
        evaluated+=1
        correct+=score==[row["hg"],row["ag"]]
    return {"evaluated":evaluated,"correct":correct,"incorrect":evaluated-correct,
            "excluded":excluded,"accuracy":round(correct*100/evaluated,1) if evaluated else None}


PERF = {
    "en": ("Daily Model Performance", "Evaluated", "Correct", "Incorrect", "Accuracy", "Excluded", "Unavailable",
           "Exact-score forecasts that were published before kick-off, compared with verified final results for this UTC date. Backfilled days, duplicates and unverified results are excluded.", "Premium analysis", "Home"),
    "ar": ("أداء النموذج اليومي", "تم تقييمها", "صحيحة", "خاطئة", "الدقة", "مستبعدة", "غير متاح",
           "توقعات النتيجة الدقيقة المنشورة قبل انطلاق المباريات مقارنة بالنتائج النهائية المؤكدة لهذا اليوم (UTC). تُستبعد الأيام المكمّلة لاحقًا والمكررات والنتائج غير المؤكدة.", "تحليلات بريميوم", "الرئيسية"),
    "ku": ("کارایی ڕۆژانەی مۆدێل", "هەڵسەنگێنراو", "ڕاست", "هەڵە", "وردی", "دەرهێنراو", "بەردەست نییە",
           "پێشبینیی ئەنجامی وردی ئەو یاریانەی پێش دەستپێکردن بڵاو کراونەتەوە، بەراورد بە ئەنجامی کۆتایی پشتڕاستکراوەی ئەم ڕۆژە (UTC). ڕۆژە پاشکۆکراوەکان، دووبارەکان و ئەنجامە پشتڕاستنەکراوەکان دەرهێنراون.", "شیکردنەوەی پرێمیەم", "سەرەکی"),
    "es": ("Rendimiento diario del modelo", "Evaluados", "Aciertos", "Fallos", "Precisión", "Excluidos", "No disponible",
           "Pronósticos de marcador exacto publicados antes del inicio, comparados con resultados finales verificados de esta fecha UTC. Se excluyen días completados después, duplicados y resultados no verificados.", "Análisis Premium", "Inicio"),
    "pt": ("Desempenho diário do modelo", "Avaliados", "Acertos", "Erros", "Precisão", "Excluídos", "Indisponível",
           "Previsões de placar exato publicadas antes do início, comparadas com resultados finais verificados desta data UTC. Dias preenchidos depois, duplicados e resultados não verificados ficam de fora.", "Análises Premium", "Início"),
    "fr": ("Performance quotidienne du modèle", "Évalués", "Corrects", "Incorrects", "Précision", "Exclus", "Indisponible",
           "Pronostics de score exact publiés avant le coup d’envoi, comparés aux résultats finaux vérifiés de cette date UTC. Les jours complétés après coup, les doublons et les résultats non vérifiés sont exclus.", "Analyses Premium", "Accueil"),
    "tr": ("Günlük model performansı", "Değerlendirilen", "Doğru", "Yanlış", "İsabet", "Hariç", "Mevcut değil",
           "Maç başlamadan önce yayımlanan tam skor tahminleri, bu UTC tarihinin doğrulanmış sonuçlarıyla karşılaştırılır. Sonradan doldurulan günler, tekrarlar ve doğrulanmamış sonuçlar hariçtir.", "Premium analizler", "Ana sayfa"),
    "fa": ("عملکرد روزانه مدل", "ارزیابی‌شده", "درست", "نادرست", "دقت", "کنارگذاشته", "در دسترس نیست",
           "پیش‌بینی‌های نتیجه دقیق که پیش از شروع منتشر شده‌اند، با نتایج نهایی تأییدشده این تاریخ (UTC) مقایسه می‌شوند. روزهای تکمیل‌شده بعدی، موارد تکراری و نتایج تأییدنشده کنار گذاشته می‌شوند.", "تحلیل‌های پریمیوم", "خانه"),
    "id": ("Performa harian model", "Dievaluasi", "Benar", "Salah", "Akurasi", "Dikecualikan", "Tidak tersedia",
           "Prediksi skor tepat yang diterbitkan sebelum kick-off, dibandingkan dengan hasil akhir terverifikasi pada tanggal UTC ini. Hari yang diisi belakangan, duplikat, dan hasil yang belum terverifikasi dikecualikan.", "Analisis Premium", "Beranda"),
    "hi": ("मॉडल का दैनिक प्रदर्शन", "मूल्यांकित", "सही", "गलत", "सटीकता", "बाहर रखे गए", "उपलब्ध नहीं",
           "किक-ऑफ़ से पहले प्रकाशित सटीक स्कोर पूर्वानुमान, इस UTC तारीख के सत्यापित अंतिम परिणामों से मिलाए गए। बाद में भरे गए दिन, दोहराव और असत्यापित परिणाम बाहर रखे गए हैं।", "प्रीमियम विश्लेषण", "होम"),
}

SHELL_CSS = """
main.an{max-width:820px;margin-inline:auto;padding-block:16px 40px;min-height:calc(100vh - 120px)}
main.an:has(#fan-profile-page),main.an:has(#fan-leaderboard-page){max-width:1000px}
header.top .brand img{background:#081310;border-radius:5px}
.an-crumbs{display:flex;gap:8px;flex-wrap:wrap;margin:6px 0 14px}
.an-crumbs a,.an-chips a{display:inline-flex;align-items:center;min-height:36px;padding:0 14px;border-radius:999px;background:var(--sf);border:1px solid var(--line);color:var(--ink);font-weight:700;font-size:14px;text-decoration:none}
.an-crumbs a[aria-current]{background:var(--accbg);color:var(--acc);border-color:transparent}
.an h1{font-size:clamp(24px,5vw,32px);line-height:1.2;margin:4px 0 14px}
.an-chips{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px}
.an-chips a{color:var(--acc)}
.an-card,.an article{background:var(--sf);border:1px solid var(--line);border-radius:var(--r,16px);padding:clamp(16px,4vw,24px);overflow-wrap:anywhere}
.an article p{white-space:pre-wrap;line-height:1.7;margin:0 0 1em}
.an-list{list-style:none;margin:0;padding:0;display:grid;gap:10px}
.an-list a{display:block;padding:16px;border-radius:var(--r,16px);background:var(--sf);border:1px solid var(--line);color:var(--ink);text-decoration:none;font-weight:800;font-size:16px}
.an-list a:hover,.an-list a:focus-visible,.an-crumbs a:hover,.an-chips a:hover{border-color:var(--acc);outline:none}
.an-list small{display:block;color:var(--mute);font-weight:500;font-size:13px;margin-top:4px}
.an-empty{text-align:center;color:var(--mute);padding:36px 16px}
.an-empty svg{width:40px;height:40px;color:var(--acc);margin-bottom:8px}
.an-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin:0 0 14px;padding:0}
.an-stats div{background:var(--sf2);border-radius:12px;padding:12px}
.an-stats dt{font-size:12px;color:var(--mute);font-weight:700}
.an-stats dd{margin:2px 0 0;font-size:22px;font-weight:800;font-variant-numeric:tabular-nums}
.an-muted{color:var(--mute);font-size:14px}
.an button{font:inherit}
.an-member li button{width:100%;text-align:start;padding:14px 16px;border-radius:12px;background:var(--sf);border:1px solid var(--line);color:var(--ink);font-weight:800;cursor:pointer}
footer.an-foot{color:var(--mute);font-size:13px;padding-block:20px}
footer.an-foot a{color:inherit}
"""


def empty_state(text):
    return ('<div class="an-card an-empty"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            'aria-hidden="true"><path d="M4 19V5M4 19h16M8 15l4-4 3 3 5-6"/></svg>'
            f'<p>{escape(text)}</p></div>')


INDEX_DESC={"en":"Daily football analysis: the 5 strongest fixtures with key players, absences, line-ups, form and model probabilities.",
 "ku":"شیکاری ڕۆژانەی تۆپی پێ: ٥ بەهێزترین یاری بە یاریزانە کاریگەرەکان، غائیبەکان، لاین‌ئەپ، فۆڕم و ئەگەرەکانی مۆدێل.",
 "ar":"تحليل كرة القدم اليومي: أقوى 5 مباريات مع اللاعبين المؤثرين والغيابات والتشكيلات والمستوى واحتمالات النموذج.",
 "es":"Análisis diario de fútbol: los 5 partidos más fuertes con jugadores clave, bajas, alineaciones, forma y probabilidades.",
 "pt":"Análise diária de futebol: os 5 jogos mais fortes com jogadores-chave, desfalques, escalações, forma e probabilidades.",
 "fr":"Analyse football quotidienne : les 5 plus grands matchs avec joueurs clés, absences, compositions, forme et probabilités.",
 "tr":"Günlük futbol analizi: kilit oyuncular, eksikler, kadrolar, form ve olasılıklarla günün en güçlü 5 maçı.",
 "fa":"تحلیل روزانه فوتبال: ۵ بازی مهم با بازیکنان کلیدی، غایبان، ترکیب‌ها، فرم و احتمالات مدل.",
 "id":"Analisis sepak bola harian: 5 laga terkuat dengan pemain kunci, absen, susunan pemain, performa dan probabilitas.",
 "hi":"रोज़ाना फ़ुटबॉल विश्लेषण: मुख्य खिलाड़ी, अनुपस्थिति, लाइन-अप, फ़ॉर्म और संभावनाओं के साथ 5 बड़े मैच।"}


def same_page_alternates(canonical):
    """hreflang links for a page whose address only differs by the /lang/xx prefix."""
    parts=urlsplit(canonical)
    rest=re.sub(r"^/lang/[a-z]{2,3}(?=/|$)","",parts.path) or "/"
    origin=f"{parts.scheme}://{parts.netloc}" if parts.netloc else ""
    links=[(lang,origin+("" if lang=="en" else f"/lang/{lang}")+rest) for lang in seo.LANGUAGES]
    return links+[("x-default",origin+rest)]


ADS_ON = None   # () -> bool, set by the server: ads run once the privacy policy discloses AdSense


# Logged-in visitors never see a login card: the card is hidden from the first paint when a token is stored, and it only
# comes back when the server says the token is no longer valid (401). Any other failure offers a retry, never a login.
GATE_HEAD = ("<style>.y90-in .mk-lock,.y90-in .ac-lock,.y90-in .pc-lock,.y90-in .st-lock,.y90-in .hs-lock,.y90-in .aw-lock,.y90-in .wk-lock,.y90-in .pw-lock{display:none!important}"
             ".y90-retry{text-align:center;padding:22px}.y90-retry button{min-width:56px;min-height:48px;border-radius:14px;border:1px solid var(--line);"
             "background:var(--sf2);color:var(--ink);font-size:22px;font-weight:800;cursor:pointer}</style>"
             "<script>try{if(localStorage.getItem('kp_tok'))document.documentElement.classList.add('y90-in')}catch(e){}"
             "window.y90fail=function(box,lock,s){var l=box.querySelector('.mk-load,.ac-load,.pc-load,.st-load,.hs-load,.aw-load,.wk-load,.pw-load');if(l)l.remove();"
             "if(s===401){try{localStorage.removeItem('kp_tok')}catch(e){}document.documentElement.classList.remove('y90-in');lock&&(lock.hidden=false);return}"
             "if(!box.querySelector('.y90-retry'))box.insertAdjacentHTML('beforeend','<div class=\"y90-retry\"><button type=\"button\" aria-label=\"Retry\" onclick=\"location.reload()\">\u21bb</button></div>')};"
             # registration funnel: a signed-out visitor saw a locked section / pressed its button (aggregate counters only)
             "(function(){var m=location.pathname.match(/^(?:\\/lang\\/([a-z]{2,3}))?\\/([a-z-]*)/)||[],l=m[1]||'en',p={'':'home','power-rankings':'power'}[m[2]]!=null?{'':'home','power-rankings':'power'}[m[2]]:(m[2]||'home');"
             "var fx=function(s){try{navigator.sendBeacon('/api/m',new Blob([JSON.stringify({k:'fx',s:s,l:l,p:p})],{type:'application/json'}))}catch(e){}};"
             "document.addEventListener('DOMContentLoaded',function(){if(document.documentElement.classList.contains('y90-in'))return;"
             "if(document.querySelector('.mk-lock,.ac-lock,.pc-lock,.st-lock,.hs-lock,.aw-lock,.wk-lock,.pw-lock'))fx('prompt');"
             "document.addEventListener('click',function(e){if(e.target.closest&&e.target.closest('[data-login]'))fx('click')},true)})})()</script>")


OPEN=None   # set by server.py: fills the Explore sections' locked boxes with the full content (open to everyone)


def page(language, title, canonical, content, alternates=(), active="analysis", body_attrs="", tail="", show_title=True,
         description="", head="", image="", auto_alternates=False):
    """Render inside the website shell: same fonts, colours, light/dark theme, header logo and legal footer."""
    if OPEN:
        try:
            content=OPEN(content,language)
        except Exception:
            pass
    rtl=language in ("ar","ku","fa")
    if auto_alternates and not alternates:
        alternates=same_page_alternates(canonical)
    meta="".join(f'<link rel="alternate" hreflang="{seo.language_tag(lang)}" href="{escape(url,quote=True)}">'
                 for lang,url in alternates)
    if description:
        image=image or (canonical.split("/",3)[0]+"//"+canonical.split("/",3)[2]+"/og-image.png?v=2" if canonical.startswith("http") else "")
        meta+=(f'<meta name="description" content="{escape(description[:300],quote=True)}">'
               f'<meta property="og:type" content="article"><meta property="og:site_name" content="YALLA90">'
               f'<meta property="og:title" content="{escape(title,quote=True)}"><meta property="og:description" content="{escape(description[:300],quote=True)}">'
               f'<meta property="og:url" content="{escape(canonical,quote=True)}">'
               + (f'<meta property="og:image" content="{escape(image,quote=True)}"><meta name="twitter:card" content="summary_large_image">' if image else ""))
    meta+=head
    robots='<meta name="robots" content="noindex,nofollow">' if os.environ.get("SEO_NOINDEX")=="1" else '<meta name="robots" content="max-image-preview:large">'
    design=seo.TEMPLATE[seo.TEMPLATE.index('<link rel="preconnect"'):seo.TEMPLATE.index("</head>")]
    try:
        import ads
        if ADS_ON and ADS_ON() and ads.allowed(language):
            design=design.replace("window.ADS_LIVE=0","window.ADS_LIVE=1",1)
    except Exception:
        pass
    if 'class="y90-ad"' in content:
        import ads
        content=content+ads.assets()
    home=seo.path(language,None)
    label=LABELS.get(language,"Analysis")
    current=' aria-current="page"' if title==label else ""
    crumbs=(f'<nav class="an-crumbs" aria-label="{escape(label,quote=True)}"><a href="{home}">{escape(PERF[language][9])}</a>'
            f'<a href="{path(language)}"{current}>{escape(label)}</a></nav>')
    return HTMLResponse(f'''<!doctype html><html lang="{seo.language_tag(language)}" dir="{'rtl' if rtl else 'ltr'}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · YALLA90</title><link rel="canonical" href="{escape(canonical,quote=True)}">{meta}{robots}
<link rel="icon" href="/favicon.ico" sizes="any"><link rel="icon" href="/pwa/favicon-48.png" sizes="48x48" type="image/png"><link rel="icon" href="/pwa/favicon-192.png" sizes="192x192" type="image/png">
{design}
<style>{SHELL_CSS}</style>{GATE_HEAD}</head>
<body{body_attrs}><header class="top"><div class="w"><a class="brand" href="{home}"><img src="/brand/yalla90-sm.webp" alt="YALLA90" width="103" height="30" fetchpriority="high"></a></div></header>{site_nav.nav(language,active,label if enabled() else None)}
<main class="w an">{"<h1>"+escape(title)+"</h1>" if show_title else ""}{content}</main>
<footer class="w an-foot"><nav class="legalLinks">{seo.legal_links(language)}</nav></footer>{tail}</body></html>''', headers={"Cache-Control":"no-store"})


def install(app, db, snapshot, clock, origin):
    @app.get("/analysis")
    @app.get("/lang/{language}/analysis")
    def analysis_index(language:str="en"):
        if not enabled() or language not in LABELS:
            raise HTTPException(404)
        with closing(db()) as c:
            rows=[row for row in articles(c) if row["language"]==language]
        member_path=f"/member-analysis/{language}"
        words=PERF[language]
        links="".join(f'<li><a href="{path(language,row["slug"])}">{escape(row["title"])}'
                      f'<small>{escape(str(row["public_at"])[:10])}</small></a></li>' for row in rows)
        auto=AUTO_INDEX(language) if AUTO_INDEX else ""
        return page(language,LABELS[language],origin()+path(language),auto_alternates=True,show_title=not auto,
                    description=INDEX_DESC.get(language,INDEX_DESC["en"]),content=
                    auto+f'<div class="an-chips"><a href="{path(language)}/daily-model-performance">{escape(words[0])}</a>'
                    f'<a href="{member_path}" rel="nofollow">★ {escape(words[8])}</a></div>'
                    + (f'<ul class="an-list">{links}</ul>' if links else ("" if auto else empty_state(EMPTY[language]))))

    @app.get("/analysis/{slug}")
    @app.get("/lang/{language}/analysis/{slug}")
    def analysis_article(slug:str,language:str="en",day:date|None=None):
        if not enabled() or language not in LABELS:
            raise HTTPException(404)
        if slug=="daily-model-performance":
            now=clock()
            picked=(day or now.date()).isoformat()
            stats=performance(snapshot()[0],now,picked)
            w=PERF[language]
            accuracy=f'{stats["accuracy"]}%' if stats["accuracy"] is not None else w[6]
            content=(f'<p class="an-muted">{picked} · UTC</p><dl class="an-stats">'
                     f'<div><dt>{escape(w[1])}</dt><dd>{stats["evaluated"]}</dd></div>'
                     f'<div><dt>{escape(w[2])}</dt><dd>{stats["correct"]}</dd></div>'
                     f'<div><dt>{escape(w[3])}</dt><dd>{stats["incorrect"]}</dd></div>'
                     f'<div><dt>{escape(w[4])}</dt><dd>{escape(accuracy)}</dd></div>'
                     f'<div><dt>{escape(w[5])}</dt><dd>{stats["excluded"]}</dd></div></dl>'
                     f'<div class="an-card an-muted">{escape(w[7])}</div>')
            canonical=origin()+path(language,slug)+(f"?day={picked}" if day else "")
            return page(language,PERF[language][0],canonical,content)
        with closing(db()) as c:
            rows=articles(c)
            article=next((r for r in rows if r["language"]==language and r["slug"]==slug),None)
        if not article:
            raise HTTPException(404)
        alternates=[(r["language"],origin()+path(r["language"],r["slug"])) for r in rows
                    if r["article_key"]==article["article_key"]]
        return page(language,article["title"],origin()+path(language,slug),
                    f'<article><p>{escape(article["body"])}</p></article>',alternates)
