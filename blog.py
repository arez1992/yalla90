"""YALLA90 articles: written by the owner in the admin (AI may help with a draft), published under the owner's name.

Original, human-edited writing is what AdSense and Google look for ("substantial unique value"). Each article has one
language; it is listed only on that language's /blog page. Markdown-lite: paragraphs, ## / ### headings, - lists,
**bold**, *italic*, [text](https://… or /path). Everything else is escaped.
"""
import json
import re
import sqlite3
import unicodedata
from html import escape

SCHEMA = """CREATE TABLE IF NOT EXISTS blog_posts(
  id INTEGER PRIMARY KEY, slug TEXT NOT NULL UNIQUE, lang TEXT NOT NULL, title TEXT NOT NULL, summary TEXT NOT NULL DEFAULT '',
  body TEXT NOT NULL DEFAULT '', tags TEXT NOT NULL DEFAULT '', author TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'draft',
  ai_help INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL, updated TEXT NOT NULL, published TEXT)"""
MAX_BODY = 60000

T = {
    "en": ("Articles", "Analysis and opinion by the YALLA90 team", "Written by", "Published", "Updated", "No articles yet.", "min read", "More articles"),
    "ar": ("مقالات", "تحليلات وآراء فريق YALLA90", "بقلم", "نُشر", "حُدّث", "لا توجد مقالات بعد.", "دقائق قراءة", "مقالات أخرى"),
    "ku": ("وتارەکان", "شیکردنەوە و بۆچوونی تیمی YALLA90", "نووسینی", "بڵاوکراوەتەوە", "نوێکراوەتەوە", "هێشتا هیچ وتارێک نییە.", "خولەک خوێندنەوە", "وتاری تر"),
    "es": ("Artículos", "Análisis y opinión del equipo de YALLA90", "Por", "Publicado", "Actualizado", "Aún no hay artículos.", "min de lectura", "Más artículos"),
    "pt": ("Artigos", "Análises e opinião da equipa YALLA90", "Por", "Publicado", "Atualizado", "Ainda não há artigos.", "min de leitura", "Mais artigos"),
    "fr": ("Articles", "Analyses et avis de l'équipe YALLA90", "Par", "Publié", "Mis à jour", "Pas encore d'articles.", "min de lecture", "Autres articles"),
    "tr": ("Makaleler", "YALLA90 ekibinden analiz ve görüş", "Yazan", "Yayınlandı", "Güncellendi", "Henüz makale yok.", "dk okuma", "Diğer makaleler"),
    "fa": ("مقالات", "تحلیل و دیدگاه تیم YALLA90", "نوشته", "منتشر شد", "به‌روز شد", "هنوز مقاله‌ای نیست.", "دقیقه مطالعه", "مقالات دیگر"),
    "id": ("Artikel", "Analisis dan opini tim YALLA90", "Oleh", "Terbit", "Diperbarui", "Belum ada artikel.", "menit baca", "Artikel lain"),
    "hi": ("लेख", "YALLA90 टीम का विश्लेषण और राय", "लेखक", "प्रकाशित", "अपडेट", "अभी कोई लेख नहीं।", "मिनट पढ़ें", "और लेख"),
    "de": ("Artikel", "Analysen und Meinungen des YALLA90-Teams", "Von", "Veröffentlicht", "Aktualisiert", "Noch keine Artikel.", "Min. Lesezeit", "Weitere Artikel"),
    "it": ("Articoli", "Analisi e opinioni del team YALLA90", "Di", "Pubblicato", "Aggiornato", "Ancora nessun articolo.", "min di lettura", "Altri articoli"),
    "nl": ("Artikelen", "Analyse en mening van het YALLA90-team", "Door", "Gepubliceerd", "Bijgewerkt", "Nog geen artikelen.", "min lezen", "Meer artikelen"),
    "ja": ("記事", "YALLA90 チームによる分析とオピニオン", "執筆", "公開", "更新", "まだ記事はありません。", "分で読めます", "ほかの記事"),
    "ko": ("칼럼", "YALLA90 팀의 분석과 의견", "글", "게시", "수정", "아직 글이 없습니다.", "분 읽기", "다른 글"),
    "pl": ("Artykuły", "Analizy i opinie zespołu YALLA90", "Autor", "Opublikowano", "Zaktualizowano", "Brak artykułów.", "min czytania", "Więcej artykułów"),
    "sv": ("Artiklar", "Analys och åsikter från YALLA90-teamet", "Av", "Publicerad", "Uppdaterad", "Inga artiklar än.", "min läsning", "Fler artiklar"),
    "vi": ("Bài viết", "Phân tích và nhận định của đội ngũ YALLA90", "Tác giả", "Đăng", "Cập nhật", "Chưa có bài viết.", "phút đọc", "Bài viết khác"),
    "th": ("บทความ", "บทวิเคราะห์และความเห็นจากทีม YALLA90", "โดย", "เผยแพร่", "อัปเดต", "ยังไม่มีบทความ", "นาทีในการอ่าน", "บทความอื่น"),
    "no": ("Artikler", "Analyse og meninger fra YALLA90-teamet", "Av", "Publisert", "Oppdatert", "Ingen artikler ennå.", "min lesing", "Flere artikler"),
}
LANG_NAMES = {"en": "English", "ar": "العربية", "ku": "کوردی", "es": "Español", "pt": "Português", "fr": "Français", "tr": "Türkçe",
              "fa": "فارسی", "id": "Indonesia", "hi": "हिन्दी", "de": "Deutsch", "it": "Italiano", "nl": "Nederlands", "ja": "日本語",
              "ko": "한국어", "pl": "Polski", "sv": "Svenska", "vi": "Tiếng Việt", "th": "ไทย", "no": "Norsk"}


def t(lang, i):
    return (T.get(lang) or T["en"])[i]


def ensure(c):
    c.execute(SCHEMA)


def prefix(lang):
    return "" if lang == "en" else f"/lang/{lang}"


def path(lang, slug=None):
    return prefix(lang) + "/blog" + (f"/{slug}" if slug else "")


def slugify(title, c, ident=None):
    s = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:70] or "article"
    base, n = s, 2
    while c.execute("SELECT 1 FROM blog_posts WHERE slug=? AND id IS NOT ?", (s, ident)).fetchone():
        s, n = f"{base}-{n}", n + 1
    return s


def _inline(text):
    x = escape(text)
    x = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", x)
    x = re.sub(r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])", r"<em>\1</em>", x)

    def link(m):
        label, href = m.group(1), m.group(2)
        if not re.match(r"^(https?://|/)[^\s\"'<>]*$", href):
            return label
        ext = href.startswith("http") and "yalla90.app" not in href
        return f'<a href="{href}"{" rel=\"nofollow noopener\" target=\"_blank\"" if ext else ""}>{label}</a>'
    return re.sub(r"\[([^\]]{1,200})\]\(([^)\s]{1,500})\)", link, x)


def render_body(md):
    """Markdown-lite to safe HTML."""
    out, para, items = [], [], []

    def flush():
        if para:
            out.append("<p>" + "<br>".join(_inline(l) for l in para) + "</p>")
            para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{_inline(i)}</li>" for i in items) + "</ul>")
            items.clear()
    for line in (md or "").replace("\r", "").split("\n"):
        s = line.strip()
        if not s:
            flush()
        elif s.startswith("### "):
            flush(); out.append(f"<h3>{_inline(s[4:])}</h3>")
        elif s.startswith("## ") or s.startswith("# "):
            flush(); out.append(f"<h2>{_inline(s.split(' ', 1)[1])}</h2>")
        elif re.match(r"^[-*•] ", s):
            if para:
                out.append("<p>" + "<br>".join(_inline(l) for l in para) + "</p>"); para.clear()
            items.append(s[2:])
        elif s.startswith("> "):
            flush(); out.append(f"<blockquote>{_inline(s[2:])}</blockquote>")
        else:
            if items:
                flush()
            para.append(s)
    flush()
    return "".join(out)


def words(md):
    return len(re.sub(r"[#*\[\]()>-]", " ", md or "").split())


def read_minutes(md):
    return max(1, round(words(md) / 220))


def row(r):
    return dict(r) if r else None


def save(c, data, now, author):
    """Create or update an article (admin). Returns the row."""
    ensure(c)
    ident = data.get("id")
    title = (data.get("title") or "").strip()[:160]
    lang = data.get("lang") if data.get("lang") in T else "en"
    if len(title) < 5:
        raise ValueError("title")
    body = (data.get("body") or "")[:MAX_BODY]
    summary = (data.get("summary") or "").strip()[:300]
    tags = ",".join(x.strip()[:30] for x in (data.get("tags") or "").split(",") if x.strip())[:200]
    status = "published" if data.get("status") == "published" else "draft"
    if status == "published" and words(body) < 250:
        raise ValueError("too_short")
    ai = 1 if data.get("ai_help") else 0
    if ident:
        old = c.execute("SELECT * FROM blog_posts WHERE id=?", (ident,)).fetchone()
        if not old:
            raise LookupError("not found")
        published = old["published"] or (now if status == "published" else None)
        c.execute("UPDATE blog_posts SET lang=?,title=?,summary=?,body=?,tags=?,status=?,ai_help=MAX(ai_help,?),updated=?,published=? WHERE id=?",
                  (lang, title, summary, body, tags, status, ai, now, published, ident))
    else:
        slug = slugify(title, c)
        cur = c.execute("INSERT INTO blog_posts(slug,lang,title,summary,body,tags,author,status,ai_help,created,updated,published) "
                        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                        (slug, lang, title, summary, body, tags, author, status, ai, now, now, now if status == "published" else None))
        ident = cur.lastrowid
    return row(c.execute("SELECT * FROM blog_posts WHERE id=?", (ident,)).fetchone())


def listing(c, lang=None, published=True, limit=60):
    ensure(c)
    q, a = "SELECT * FROM blog_posts WHERE 1=1", []
    if published:
        q += " AND status='published'"
    if lang:
        q += " AND lang=?"; a.append(lang)
    q += " ORDER BY COALESCE(published,updated) DESC LIMIT ?"
    a.append(limit)
    return [dict(r) for r in c.execute(q, a)]


def get(c, slug):
    ensure(c)
    return row(c.execute("SELECT * FROM blog_posts WHERE slug=? AND status='published'", (slug,)).fetchone())


CSS = """<style>
.bl{display:grid;gap:14px}.bl-hero{background:#111512;color:#fff;border-radius:22px;padding:22px 18px}
.bl-hero small{color:#c6ff3d;font-weight:800;letter-spacing:.06em;font-size:12px}.bl-hero h1{margin:6px 0;color:#fff;font-size:clamp(22px,6vw,30px);line-height:1.25}
.bl-hero p{margin:0;color:#ffffffb3;font-size:14px}
.bl-list{display:grid;gap:10px}.bl-item{display:block;padding:16px;border-radius:18px;background:var(--sf);border:1px solid var(--line);color:inherit;text-decoration:none}
.bl-item:hover{border-color:var(--acc)}.bl-item b{display:block;font-size:17px;line-height:1.35}.bl-item p{margin:6px 0 0;color:var(--mute);font-size:14px;line-height:1.5}
.bl-meta{display:flex;flex-wrap:wrap;gap:6px 14px;color:var(--mute);font-size:13px;margin-top:8px}
.bl-art{background:var(--sf);border:1px solid var(--line);border-radius:18px;padding:clamp(16px,4vw,28px);font-size:16.5px;line-height:1.75;overflow-wrap:anywhere}
.bl-art h2{font-size:21px;margin:1.4em 0 .5em;line-height:1.3}.bl-art h3{font-size:18px;margin:1.2em 0 .4em}.bl-art p{margin:0 0 1em}
.bl-art ul{margin:0 0 1em;padding-inline-start:22px}.bl-art li{margin:.3em 0}.bl-art a{color:var(--acc)}
.bl-art blockquote{margin:0 0 1em;padding:10px 14px;border-inline-start:4px solid var(--acc);background:var(--sf2);border-radius:10px}
.bl-by{display:flex;align-items:center;gap:12px;padding:14px;border-radius:16px;background:var(--sf2);margin-top:6px}
.bl-by i{width:44px;height:44px;border-radius:50%;display:grid;place-items:center;background:#111512;color:#c6ff3d;font-style:normal;font-weight:900;flex:none}
.bl-by b{display:block}.bl-by small{color:var(--mute);font-size:13px;line-height:1.45;display:block}
.bl-tags{display:flex;flex-wrap:wrap;gap:6px}.bl-tags span{border:1px solid var(--line);border-radius:999px;padding:4px 10px;font-size:12.5px;color:var(--mute)}
</style>"""


def _date(iso):
    return (iso or "")[:10]


def _author(lang, name, bio):
    ini = "".join(w[0] for w in (name or "Y").split()[:2]).upper()
    return (f'<div class="bl-by"><i>{escape(ini)}</i><span><b>{escape(t(lang, 2))} {escape(name)}</b>'
            + (f"<small>{escape(bio)}</small>" if bio else "") + "</span></div>")


def index_page(lang, posts, author, bio):
    items = "".join(
        f'<a class="bl-item" href="{escape(path(p["lang"], p["slug"]), quote=True)}"><b>{escape(p["title"])}</b>'
        + (f'<p>{escape(p["summary"])}</p>' if p["summary"] else "")
        + f'<span class="bl-meta"><span>{escape(p["author"] or author)}</span><span>{_date(p["published"])}</span>'
          f'<span>{read_minutes(p["body"])} {escape(t(lang, 6))}</span></span></a>' for p in posts)
    return (CSS + f'<div class="bl"><section class="bl-hero"><small>YALLA90</small><h1>{escape(t(lang, 0))}</h1><p>{escape(t(lang, 1))}</p></section>'
            + (f'<div class="bl-list">{items}</div>' if items else f'<p class="an-empty">{escape(t(lang, 5))}</p>')
            + (_author(lang, author, bio) if author else "") + "</div>")


def article_page(lang, p, author_bio, more, ad=""):
    body = render_body(p["body"])
    if ad:
        cut = [m.end() for m in re.finditer(r"</p>", body)]
        if len(cut) >= 4:
            body = body[:cut[2]] + ad + body[cut[2]:]
    tags = [x for x in (p["tags"] or "").split(",") if x]
    meta = (f'<span class="bl-meta"><span>{escape(t(lang, 3))} {_date(p["published"])}</span>'
            + (f'<span>{escape(t(lang, 4))} {_date(p["updated"])}</span>' if _date(p["updated"]) != _date(p["published"]) else "")
            + f'<span>{read_minutes(p["body"])} {escape(t(lang, 6))}</span></span>')
    others = "".join(f'<a class="bl-item" href="{escape(path(o["lang"], o["slug"]), quote=True)}"><b>{escape(o["title"])}</b></a>'
                     for o in more if o["id"] != p["id"])[:6000]
    return (CSS + f'<div class="bl"><section class="bl-hero"><small><a href="{escape(path(lang), quote=True)}" style="color:inherit;text-decoration:none">'
            f'{escape(t(lang, 0))}</a></small><h1>{escape(p["title"])}</h1>'
            + (f'<p>{escape(p["summary"])}</p>' if p["summary"] else "") + "</section>"
            + _author(lang, p["author"], author_bio) + meta
            + f'<article class="bl-art">{body}</article>'
            + (f'<div class="bl-tags">{"".join(f"<span>{escape(x)}</span>" for x in tags)}</div>' if tags else "")
            + (f'<h2 style="font-size:18px;margin:8px 0 0">{escape(t(lang, 7))}</h2><div class="bl-list">{others}</div>' if others else "")
            + "</div>")


def schema(p, origin, author_bio=""):
    return {"@context": "https://schema.org", "@type": "Article", "headline": p["title"][:110],
            "description": p["summary"] or p["title"], "inLanguage": "ckb" if p["lang"] == "ku" else p["lang"],
            "datePublished": p["published"], "dateModified": p["updated"],
            "author": {"@type": "Person", "name": p["author"], **({"description": author_bio} if author_bio else {})},
            "publisher": {"@type": "Organization", "name": "YALLA90", "logo": {"@type": "ImageObject", "url": origin + "/pwa/favicon-192.png"}},
            "mainEntityOfPage": origin + path(p["lang"], p["slug"])}


def sitemap_urls(c, origin):
    out = []
    for p in listing(c, None, True, 1000):
        out.append(f"<url><loc>{escape(origin + path(p['lang'], p['slug']))}</loc><lastmod>{_date(p['updated'])}</lastmod></url>")
    langs = sorted({p["lang"] for p in listing(c, None, True, 1000)})
    out += [f"<url><loc>{escape(origin + path(l))}</loc><changefreq>daily</changefreq></url>" for l in langs]
    return out


AI_MODES = ("full", "draft", "improve", "summary", "titles")


def ai_prompt(mode, lang, topic, text, author, facts=""):
    """Instructions for the writing assistant. The owner always edits and publishes; numbers come from the owner or the
    site's own data, never invented."""
    name = LANG_NAMES.get(lang, "English")
    rules = (f"Write in {name} only. You help {author or 'the site owner'} write for YALLA90, a football analysis site. "
             "Rules: be accurate and original; never invent statistics, scores, quotes, injuries or transfer fees. "
             "When a fact is needed that is not given below, write [ADD: …] so the author fills it in. "
             "No betting or gambling advice, no odds, no guarantees. Plain Markdown: ## headings, short paragraphs, - lists. ")
    if facts:
        rules += "\nVerified data from the YALLA90 site you may use (JSON): " + facts[:6000]
    if mode == "full":
        return (f"Write in {name} only. You are writing for YALLA90, a football analysis site; the article is published "
                f"under the name {author or 'YALLA90'} after they review it. Rules: accurate and original; use ONLY the "
                "verified YALLA90 data below for any specific number, score, probability or date, and general, widely "
                "known football knowledge otherwise; never invent statistics, quotes, injuries, line-ups or transfer fees; "
                "no placeholders; no betting or gambling advice, no odds, no guarantees. "
                + ("\nVerified YALLA90 data (JSON): " + facts[:7000] if facts else "")
                + ("\nTopic chosen by the author: " + topic[:600] if topic.strip() else
                   "\nChoose yourself the most interesting topic for football fans this week from the data above "
                   "(for example a big upcoming match, a title race or a team in form).")
                + "\nReturn ONLY a JSON object, no other text: {\"title\": headline max 80 characters, \"summary\": one "
                  "sentence max 180 characters, \"tags\": 2-4 short tags separated by commas, \"body\": the article in "
                  "Markdown (## headings, short paragraphs, - lists), 750-1100 words, with an introduction, 3-5 sections "
                  "and a short conclusion}")
    if mode == "draft":
        return rules + f"\nTask: write a complete article draft (700–1100 words) on this topic, with a clear angle, " \
                       f"an introduction, 3–5 sections with headings and a short conclusion.\nTopic: {topic[:600]}"
    if mode == "improve":
        return rules + "\nTask: improve this draft: clearer structure, better flow, fix grammar; keep the author's " \
                       "opinions, facts and voice; do not add new facts. Return the full improved article.\n\n" + text[:20000]
    if mode == "summary":
        return rules + "\nTask: write one sentence (max 180 characters) that summarises this article for search " \
                       "results. Return only the sentence.\n\n" + text[:12000]
    return rules + "\nTask: suggest 5 strong, honest headlines (max 80 characters each) for this article, one per " \
                   "line, no numbering.\n\n" + (text[:8000] or topic[:600])


def parse_full(text):
    """The assistant's JSON article -> dict(title, summary, tags, body), tolerant of code fences."""
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    m = re.search(r"\{.*\}", t, re.S)
    try:
        d = json.loads(m.group(0) if m else t)
    except (ValueError, AttributeError):
        raise ValueError("ai_format")
    out = {k: str(d.get(k) or "").strip() for k in ("title", "summary", "tags", "body")}
    if len(out["title"]) < 5 or words(out["body"]) < 250:
        raise ValueError("ai_format")
    out["title"], out["summary"], out["tags"] = out["title"][:160], out["summary"][:300], out["tags"][:200]
    return out
