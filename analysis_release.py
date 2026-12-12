"""Release-gated public surfaces for reviewed V3 analysis."""
from contextlib import closing
from datetime import date
from html import escape
import os
import re

from fastapi import HTTPException
from fastapi.responses import HTMLResponse

import archive_policy
import seo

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


def page(language, title, canonical, content, alternates=()):
    rtl=language in ("ar","ku","fa")
    meta="".join(f'<link rel="alternate" hreflang="{seo.language_tag(lang)}" href="{escape(url,quote=True)}">'
                 for lang,url in alternates)
    robots='<meta name="robots" content="noindex,nofollow">' if os.environ.get("SEO_NOINDEX")=="1" else ""
    return HTMLResponse(f'''<!doctype html><html lang="{seo.language_tag(language)}" dir="{'rtl' if rtl else 'ltr'}">
        <head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
        <title>{escape(title)} · YALLA90</title><link rel="canonical" href="{escape(canonical,quote=True)}">{meta}{robots}
        <style>body{{font:1rem/1.65 system-ui;color:#e8f4eb;background:#081310;margin:2rem auto;padding:0 1rem;max-width:50rem}}
        a{{color:#aaff3e}}article{{overflow-wrap:anywhere}}article p{{white-space:pre-wrap}}</style></head>
        <body><nav><a href="{seo.path(language,None)}">YALLA90</a> · <a href="{path(language)}">{LABELS[language]}</a></nav>
        <main><h1>{escape(title)}</h1>{content}</main></body></html>''', headers={"Cache-Control":"no-store"})


def install(app, db, snapshot, clock, origin):
    @app.get("/analysis")
    @app.get("/lang/{language}/analysis")
    def analysis_index(language:str="en"):
        if not enabled() or language not in LABELS:
            raise HTTPException(404)
        with closing(db()) as c:
            rows=[row for row in articles(c) if row["language"]==language]
        member_path=f"/member-analysis/{language}"
        links="".join(f'<li><a href="{path(language,row["slug"])}">{escape(row["title"])}</a></li>' for row in rows)
        return page(language,LABELS[language],origin()+path(language),
                    f'<p><a href="{path(language)}/daily-model-performance">Daily Model Performance</a> · <a href="{member_path}">Premium</a></p>{f"<ul>{links}</ul>" if links else f"<p>{escape(EMPTY[language])}</p>"}')

    @app.get("/analysis/{slug}")
    @app.get("/lang/{language}/analysis/{slug}")
    def analysis_article(slug:str,language:str="en",day:date|None=None):
        if not enabled() or language not in LABELS:
            raise HTTPException(404)
        if slug=="daily-model-performance":
            now=clock()
            picked=(day or now.date()).isoformat()
            stats=performance(snapshot()[0],now,picked)
            accuracy=f'{stats["accuracy"]}%' if stats["accuracy"] is not None else "Unavailable"
            content=(f'<p>{picked}</p><dl><dt>Evaluated</dt><dd>{stats["evaluated"]}</dd>'
                     f'<dt>Correct</dt><dd>{stats["correct"]}</dd><dt>Incorrect</dt><dd>{stats["incorrect"]}</dd>'
                     f'<dt>Accuracy</dt><dd>{accuracy}</dd><dt>Excluded</dt><dd>{stats["excluded"]}</dd></dl>'
                     '<p>Exact regulation scores from archived forecasts with verified final results, grouped by kickoff UTC date. '
                     'Backfills, duplicate IDs, unavailable score forecasts and unverified results are excluded. Archive coverage is limited.</p>')
            canonical=origin()+path(language,slug)+(f"?day={picked}" if day else "")
            return page(language,"Daily Model Performance",canonical,content)
        with closing(db()) as c:
            rows=articles(c)
            article=next((r for r in rows if r["language"]==language and r["slug"]==slug),None)
        if not article:
            raise HTTPException(404)
        alternates=[(r["language"],origin()+path(r["language"],r["slug"])) for r in rows
                    if r["article_key"]==article["article_key"]]
        return page(language,article["title"],origin()+path(language,slug),
                    f'<article><p>{escape(article["body"])}</p></article>',alternates)
