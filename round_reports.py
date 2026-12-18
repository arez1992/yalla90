"""Weekly round reports: when every match of a league round is finished, publish one report per round with the
results, the round in numbers, the table after the round (with movers) and a preview of the next round.

Built only from the competition's official fixtures (API-Football, already cached by YALLA90). Nothing is written
by AI and nothing is estimated."""
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from html import escape

import news
import seo

DONE = {"FT", "AET", "PEN"}
TEAM_IMG = "https://media.api-sports.io/football/teams/%s.png"
SKIP = {"PST", "CANC", "ABD", "AWD", "WO", "SUSP"}

L = {
 "en": ("{l} · {r}: results and next round", "Matchday {n}", "Results", "The round in numbers", "Goals", "Goals per match", "Home wins",
        "Draws", "Away wins", "Clean sheets", "Biggest win", "Most goals", "Table after the round", "Biggest climbers", "Next round",
        "Match of the round", "Analysis", "Report", "Round reports", "Every result of {r} in {l}, the table after the round and the next fixtures.",
        "Pts", "places"),
 "ku": ("{l} · {r}: ئەنجامەکان و گەڕی داهاتوو", "گەڕی {n}", "ئەنجامەکان", "گەڕەکە بە ژمارە", "گۆڵ", "گۆڵ بۆ هەر یارییەک", "بردنەوەی ماڵەوە",
        "یەکسان", "بردنەوەی دەرەوە", "تۆڕی پاک", "گەورەترین بردنەوە", "زۆرترین گۆڵ", "خشتە دوای گەڕەکە", "زۆرترین بەرزبوونەوە", "گەڕی داهاتوو",
        "یاریی گەڕەکە", "شیکاری", "ڕاپۆرت", "ڕاپۆرتی گەڕەکان", "هەموو ئەنجامەکانی {r} لە {l}، خشتە دوای گەڕەکە و یارییەکانی داهاتوو.",
        "خاڵ", "پلە"),
 "ar": ("{l} · {r}: النتائج والجولة القادمة", "الجولة {n}", "النتائج", "الجولة بالأرقام", "أهداف", "أهداف لكل مباراة", "فوز صاحب الأرض",
        "تعادلات", "فوز الضيف", "شباك نظيفة", "أكبر فوز", "أكثر المباريات أهدافًا", "الترتيب بعد الجولة", "أكبر المتقدمين", "الجولة القادمة",
        "مباراة الجولة", "تحليل", "تقرير", "تقارير الجولات", "كل نتائج {r} في {l} والترتيب بعد الجولة والمباريات القادمة.",
        "نقاط", "مراكز"),
 "es": ("{l} · {r}: resultados y próxima jornada", "Jornada {n}", "Resultados", "La jornada en números", "Goles", "Goles por partido", "Victorias locales",
        "Empates", "Victorias visitantes", "Porterías a cero", "Mayor goleada", "Más goles", "Clasificación tras la jornada", "Mayores subidas", "Próxima jornada",
        "Partido de la jornada", "Análisis", "Crónica", "Resúmenes de jornada", "Todos los resultados de la {r} en {l}, la clasificación y los próximos partidos.",
        "Pts", "puestos"),
 "pt": ("{l} · {r}: resultados e próxima rodada", "Rodada {n}", "Resultados", "A rodada em números", "Gols", "Gols por jogo", "Vitórias em casa",
        "Empates", "Vitórias fora", "Jogos sem sofrer gol", "Maior vitória", "Mais gols", "Classificação após a rodada", "Maiores subidas", "Próxima rodada",
        "Jogo da rodada", "Análise", "Relato", "Resumos de rodada", "Todos os resultados da {r} em {l}, a classificação e os próximos jogos.",
        "Pts", "posições"),
 "fr": ("{l} · {r} : résultats et prochaine journée", "Journée {n}", "Résultats", "La journée en chiffres", "Buts", "Buts par match", "Victoires à domicile",
        "Nuls", "Victoires à l'extérieur", "Clean sheets", "Plus large victoire", "Plus de buts", "Classement après la journée", "Plus fortes progressions", "Prochaine journée",
        "Affiche de la journée", "Analyse", "Compte rendu", "Bilans de journée", "Tous les résultats de la {r} en {l}, le classement et les prochains matchs.",
        "Pts", "places"),
 "tr": ("{l} · {r}: sonuçlar ve sonraki hafta", "{n}. hafta", "Sonuçlar", "Rakamlarla hafta", "Gol", "Maç başı gol", "İç saha galibiyeti",
        "Beraberlik", "Deplasman galibiyeti", "Gol yemeden", "En farklı galibiyet", "En çok gol", "Hafta sonrası puan durumu", "En çok yükselenler", "Sonraki hafta",
        "Haftanın maçı", "Analiz", "Rapor", "Hafta raporları", "{l} {r} tüm sonuçları, puan durumu ve sonraki maçlar.",
        "P", "sıra"),
 "fa": ("{l} · {r}: نتایج و هفته بعد", "هفته {n}", "نتایج", "هفته در یک نگاه", "گل", "گل در هر بازی", "برد میزبان",
        "تساوی", "برد میهمان", "کلین‌شیت", "بزرگ‌ترین برد", "پرگل‌ترین بازی", "جدول پس از این هفته", "بیشترین صعود", "هفته بعد",
        "بازی هفته", "تحلیل", "گزارش", "گزارش هفته‌ها", "همه نتایج {r} در {l}، جدول پس از هفته و بازی‌های بعدی.",
        "امتیاز", "رتبه"),
 "id": ("{l} · {r}: hasil dan pekan berikutnya", "Pekan {n}", "Hasil", "Pekan dalam angka", "Gol", "Gol per laga", "Menang kandang",
        "Seri", "Menang tandang", "Nirbobol", "Kemenangan terbesar", "Gol terbanyak", "Klasemen setelah pekan ini", "Naik paling jauh", "Pekan berikutnya",
        "Laga pekan ini", "Analisis", "Laporan", "Laporan pekan", "Semua hasil {r} di {l}, klasemen dan laga berikutnya.",
        "Poin", "peringkat"),
 "hi": ("{l} · {r}: नतीजे और अगला राउंड", "मैचडे {n}", "नतीजे", "राउंड आँकड़ों में", "गोल", "प्रति मैच गोल", "घरेलू जीत",
        "ड्रॉ", "बाहरी जीत", "क्लीन शीट", "सबसे बड़ी जीत", "सबसे ज़्यादा गोल", "राउंड के बाद तालिका", "सबसे बड़ी छलांग", "अगला राउंड",
        "राउंड का मैच", "विश्लेषण", "रिपोर्ट", "राउंड रिपोर्ट", "{l} में {r} के सभी नतीजे, तालिका और अगले मैच।",
        "अंक", "स्थान"),
}
K = ("title matchday results numbers goals gpm hw d aw cs biggest most table climbers next motr analysis report hub desc pts places").split()
assert all(len(v) == len(K) for v in L.values())


def t(lang, key, **kw):
    s = dict(zip(K, L.get(lang, L["en"])))[key]
    for k, v in kw.items():
        s = s.replace("{" + k + "}", str(v))
    return s


def round_name(raw, lang):
    m = re.fullmatch(r"Regular Season - (\d+)", raw or "")
    return t(lang, "matchday", n=m.group(1)) if m else (raw or "")


def ensure(c):
    c.execute("""CREATE TABLE IF NOT EXISTS round_reports(key TEXT PRIMARY KEY, league TEXT NOT NULL, season INTEGER NOT NULL,
                 round TEXT NOT NULL, published TEXT NOT NULL, facts TEXT NOT NULL)""")


def path(lang, r):
    pre = "" if lang == "en" else f"/lang/{lang}"
    return f"{pre}/news/round/{r['key']}"


def title(r, lang):
    return t(lang, "title", l=r["facts"]["league_name"], r=round_name(r["round"], lang))


def recent(c, limit=40, league=None):
    ensure(c)
    sql, args = "SELECT key,league,season,round,published,facts FROM round_reports", []
    if league:
        sql += " WHERE league=?"
        args.append(str(league))
    rows = c.execute(sql + " ORDER BY published DESC LIMIT ?", (*args, limit)).fetchall()
    return [{"key": k, "league": l, "season": s, "round": r, "published": p, "facts": json.loads(f)} for k, l, s, r, p, f in rows]


def get(c, key):
    ensure(c)
    row = c.execute("SELECT key,league,season,round,published,facts FROM round_reports WHERE key=?", (key,)).fetchone()
    return {"key": row[0], "league": row[1], "season": row[2], "round": row[3], "published": row[4], "facts": json.loads(row[5])} if row else None


def _table(rows):
    tot = defaultdict(lambda: [0, 0, 0, 0])  # pts, gd, gf, played
    for r in rows:
        for k, gf, ga in ((r["hk"], r["hg"], r["ag"]), (r["ak"], r["ag"], r["hg"])):
            x = tot[k]
            x[0] += 3 if gf > ga else int(gf == ga)
            x[1] += gf - ga
            x[2] += gf
            x[3] += 1
    order = sorted(tot, key=lambda k: (-tot[k][0], -tot[k][1], -tot[k][2], k))
    return {k: (i + 1, *tot[k]) for i, k in enumerate(order)}


def build(lid, meta, records, now):
    """Return [(round, facts)] for completed rounds whose last match ended in the last 7 days."""
    season = None
    rows = defaultdict(list)
    seen = set()
    for f in records:
        fid = ((f or {}).get("fixture") or {}).get("id")
        if fid in seen:
            continue
        seen.add(fid)
        try:
            if f["league"]["id"] != int(lid):
                continue
            season = f["league"]["season"]
            st = f["fixture"]["status"]["short"]
            ft = (f.get("score") or {}).get("fulltime") or {}
            rows[f["league"]["round"]].append({
                "id": str(f["fixture"]["id"]), "kickoff": f["fixture"]["date"], "st": st,
                "hk": str(f["teams"]["home"]["id"]), "ak": str(f["teams"]["away"]["id"]),
                "home": f["teams"]["home"]["name"], "away": f["teams"]["away"]["name"],
                "hlogo": f["teams"]["home"].get("logo"), "alogo": f["teams"]["away"].get("logo"),
                "hg": ft.get("home") if st in DONE else None, "ag": ft.get("away") if st in DONE else None})
        except (KeyError, TypeError, ValueError):
            continue
    order = sorted(rows, key=lambda r: min(x["kickoff"] for x in rows[r]))
    out = []
    for i, rnd in enumerate(order):
        games = [g for g in rows[rnd] if g["st"] not in SKIP]
        if len(games) < 2 or any(g["hg"] is None for g in games):
            continue
        kicks = [datetime.fromisoformat(g["kickoff"].replace("Z", "+00:00")) for g in games]
        start, end = min(kicks), max(kicks) + timedelta(hours=2)
        # a normal round: played within one week and finished in the last 7 days (rescheduled leftovers are skipped)
        if not (now - timedelta(days=7) <= end <= now) or end - start > timedelta(days=6):
            continue
        ids = {g["id"] for g in games}
        finished = [g for r in order for g in rows[r] if g["hg"] is not None and g["id"] not in ids]
        played_before = [g for g in finished if g["kickoff"] < min(x["kickoff"] for x in games)]
        played_by_end = [g for g in finished if g["kickoff"] <= max(x["kickoff"] for x in games)]
        before, after = _table(played_before), _table(played_by_end + games)
        goals = sum(g["hg"] + g["ag"] for g in games)
        biggest = max(games, key=lambda g: (abs(g["hg"] - g["ag"]), g["hg"] + g["ag"]))
        most = max(games, key=lambda g: (g["hg"] + g["ag"], abs(g["hg"] - g["ag"])))
        climbers = sorted(((before[k][0] - after[k][0], k) for k in after if k in before and before[k][0] - after[k][0] > 0), reverse=True)[:3]
        names = {g[s + "k"]: (g["home"] if s == "h" else g["away"]) for g in rows[rnd] for s in "ha"}
        names.update({g[s + "k"]: (g["home"] if s == "h" else g["away"]) for r in order for g in rows[r] for s in "ha"})
        future = lambda g: g["st"] == "NS" and g["kickoff"] > end.isoformat()
        pending = [r for r in order if r != rnd and any(future(g) for g in rows[r])]
        nxt = min(pending, key=lambda r: min(g["kickoff"] for g in rows[r] if future(g))) if pending else None
        upcoming = sorted((g for g in rows.get(nxt, []) if future(g)), key=lambda g: g["kickoff"]) if nxt else []
        motr = min(upcoming, key=lambda g: after.get(g["hk"], (99,))[0] + after.get(g["ak"], (99,))[0]) if upcoming else None
        table = sorted(after.items(), key=lambda kv: kv[1][0])
        out.append((rnd, season, {
            "v": 2, "league_name": meta["name"], "league_logo": meta.get("logo"), "country": meta.get("country"), "end": end.isoformat(),
            "games": sorted(games, key=lambda g: g["kickoff"]),
            "stats": {"goals": goals, "gpm": round(goals / len(games), 2), "hw": sum(g["hg"] > g["ag"] for g in games),
                      "d": sum(g["hg"] == g["ag"] for g in games), "aw": sum(g["hg"] < g["ag"] for g in games),
                      "cs": sum((g["ag"] == 0) + (g["hg"] == 0) for g in games)},
            "biggest": biggest["id"], "most": most["id"],
            "table": [{"id": k, "name": names.get(k, k), "rank": v[0], "pts": v[1], "gd": v[2], "p": v[4],
                       "move": (before[k][0] - v[0]) if k in before else 0} for k, v in table],
            "climbers": [{"id": k, "name": names.get(k, k), "up": up} for up, k in climbers],
            "next_round": nxt, "next": upcoming[:12], "motr": motr["id"] if motr else None}))
    return out


def run(c, data, now=None):
    """Create the reports that are due. Returns the number created."""
    import league_seo
    now = now or datetime.now(timezone.utc)
    ensure(c)
    c.execute("""DELETE FROM round_reports WHERE facts NOT LIKE '%"v": 2%'""")
    made = 0
    for lid, meta in (data.get("leagues") or {}).items():
        uefa = str(lid) in ("2", "3", "848")      # UEFA club competitions: their league phase rounds only
        if (meta.get("kind") != "league" and not uefa) or not str(lid).isdecimal():
            continue
        season, _ = league_seo.season_history(str(lid), meta)
        if not season:
            continue
        for rnd, season, facts in build(lid, meta, league_seo.cache_response("fixtures", league=lid, season=season), now):
            if uefa and not re.search(r"league (stage|phase)", rnd, re.I):
                continue
            key = f"{lid}-{season}-{news.slug(rnd)}"
            if c.execute("SELECT 1 FROM round_reports WHERE key=?", (key,)).fetchone():
                continue
            c.execute("INSERT INTO round_reports VALUES(?,?,?,?,?,?)",
                      (key, str(lid), season, rnd, now.strftime("%Y-%m-%dT%H:%M:%SZ"), json.dumps(facts, ensure_ascii=False)))
            made += 1
    return made


CSS = """.rr{display:grid;gap:14px}.rr a{color:inherit}.rr-hero{background:var(--sf);border:1px solid var(--line);border-radius:24px;padding:20px 18px;position:relative;overflow:hidden}
.rr-hero:before{content:"";position:absolute;inset:0 0 auto;height:110px;background:linear-gradient(135deg,var(--accbg,var(--sf2)),transparent 75%)}
.rr-hero>*{position:relative}.rr-hero .lg{display:flex;text-decoration:none;align-items:center;gap:8px;color:var(--mute);font-weight:700;font-size:13.5px}
.rr-hero .lg img{width:26px;height:26px;object-fit:contain}.rr-hero h1{margin:8px 0 6px;font-size:clamp(22px,5vw,32px);line-height:1.2;font-weight:900}
.rr-hero p{margin:0;color:var(--mute)}.rr-card{background:var(--sf);border:1px solid var(--line);border-radius:20px;padding:16px}
.rr-card h2{margin:0 0 12px;font-size:16px;display:flex;gap:8px;align-items:center}.rr-card h2:before{content:"";width:4px;height:16px;border-radius:4px;background:var(--acc)}
.rr-grid{display:grid;gap:14px}@media(min-width:900px){.rr-grid{grid-template-columns:minmax(0,1.3fr) minmax(0,1fr)}}
.rr-g{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:8px;align-items:center;padding:10px 4px;border-top:1px solid var(--line);text-decoration:none;font-size:14px}
.rr-g:first-of-type{border-top:0}.rr-g .t{display:flex;gap:7px;align-items:center;min-width:0;font-weight:700}.rr-g .t.r{justify-content:flex-end;text-align:end}
.rr-g .t bdi{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.rr-g img{width:22px;height:22px;object-fit:contain;flex:none}
.rr-g .sc{font-weight:900;min-width:56px;text-align:center;background:var(--sf2);border-radius:9px;padding:4px 6px}.rr-g .w{opacity:.55;font-weight:600}
.rr-g.hl .sc{background:var(--acc);color:#fff}.rr-links{display:flex;gap:6px;justify-content:center;margin:-4px 0 6px;flex-wrap:wrap}
.rr-links a{font-size:11.5px;font-weight:800;color:var(--acc);text-decoration:none;background:var(--sf2);padding:3px 9px;border-radius:999px}
.rr-num{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.rr-num div{background:var(--sf2);border-radius:14px;padding:10px 12px}
.rr-num small{display:block;color:var(--mute);font-size:11.5px;font-weight:700}.rr-num b{font-size:22px;font-weight:900}
.rr-bar{display:flex;height:10px;border-radius:999px;overflow:hidden;margin:12px 0 4px}.rr-bar i{display:block}
.rr-leg{display:flex;justify-content:space-between;font-size:12px;color:var(--mute);font-weight:700}
.rr-tbl{width:100%;border-collapse:collapse;font-size:13.5px}.rr-tbl td,.rr-tbl th{padding:7px 4px;text-align:center;border-top:1px solid var(--line)}
.rr-tbl th{border-top:0;color:var(--mute);font-size:11.5px}.rr-tbl td.n{text-align:start}.rr-tbl td.n a{display:flex;gap:6px;align-items:center;text-decoration:none}
.rr-tbl img{width:18px;height:18px;object-fit:contain}.up{color:#1f9d55;font-weight:800}.dn{color:#e5484d;font-weight:800}
.rr-motr{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;text-align:center;gap:10px;background:linear-gradient(135deg,var(--accbg,var(--sf2)),var(--sf2));border-radius:16px;padding:14px;text-decoration:none;margin-bottom:10px}
.rr-motr span{display:grid;justify-items:center;gap:6px;font-weight:800}.rr-motr img{width:46px;height:46px;object-fit:contain}.rr-motr small{color:var(--mute);font-weight:700}
.rr-list{display:grid;gap:10px}.rr-list a{display:flex;gap:12px;align-items:center;background:var(--sf);border:1px solid var(--line);border-radius:16px;padding:12px 14px;text-decoration:none;color:var(--ink,inherit)}
.rr-strip .rr-list{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none;gap:10px;padding-bottom:2px}
.rr-strip .rr-list::-webkit-scrollbar{display:none}
.rr-strip .rr-list a{flex:0 0 min(78%,300px);scroll-snap-align:start;flex-direction:column;align-items:flex-start;gap:10px;padding:14px;
 background:linear-gradient(160deg,var(--accbg,#e3f5ec),var(--sf,#fff) 60%);box-shadow:0 4px 16px #0b2a1f0f}
.rr-strip .rr-list b{font-size:15px;line-height:1.35}.rr-strip .rr-list small{display:inline-block;margin-top:4px;font-size:12px}
.rr-strip .rr-list i{font-style:normal;font-weight:800;font-size:12.5px;color:var(--acc)}
.rr-list img{width:34px;height:34px;object-fit:contain}.rr-list b{display:block}.rr-list small{color:var(--mute);font-weight:600}"""


def _img(url, size):
    import league_seo
    if not url or not str(url).startswith("https://media.api-sports.io/"):
        return f'<span style="width:{size}px;height:{size}px;display:inline-block"></span>'
    return (f'<img src="{escape(league_seo.small(url), quote=True)}" alt="" width="{size}" height="{size}" loading="lazy" '
            f'referrerpolicy="no-referrer" onerror="this.style.visibility=\'hidden\'">')


def page(r, lang, data, published_reports, picked):
    import club_pages
    import league_seo
    f, rn = r["facts"], round_name(r["round"], lang)
    crest = lambda k, logo: _img(logo or f"https://media.api-sports.io/football/teams/{k}.png", 22)
    tl = lambda k, n: escape(club_pages.team_path(lang, k, n), quote=True)
    out = [f"<style>{CSS}</style><div class='rr'><section class='rr-hero'><a class='lg' href='{escape(league_seo.path(lang, r['league']), quote=True)}'>"
           f"{_img(f.get('league_logo'), 26)}<bdi>{escape(f['league_name'])}</bdi></a><h1><bdi>{escape(title(r, lang))}</bdi></h1>"
           f"<p>{escape(t(lang, 'desc', l=f['league_name'], r=rn))}</p></section><div class='rr-grid'><div class='rr'>"]
    known = set(seo.fixtures(data or {}))
    games = []
    for g in f["games"]:
        hl = g["id"] in (f["biggest"], f["most"])
        hw, aw = g["hg"] > g["ag"], g["ag"] > g["hg"]
        links = []
        if g["id"] in published_reports:
            links.append(f'<a href="{escape(news.path(lang, published_reports[g["id"]]), quote=True)}">📰 {escape(t(lang, "report"))}</a>')
        open_, close_ = ((f'<a class="rr-g{" hl" if hl else ""}" href="{escape(seo.path(lang, g["id"]), quote=True)}">', "</a>") if g["id"] in known
                         else (f'<div class="rr-g{" hl" if hl else ""}">', "</div>"))
        games.append(open_ +
                     f'<span class="t r{"" if hw or not aw else " w"}"><bdi>{escape(g["home"])}</bdi>{crest(g["hk"], g["hlogo"])}</span>'
                     f'<span class="sc"><bdi dir="ltr">{g["hg"]} – {g["ag"]}</bdi></span>'
                     f'<span class="t{"" if aw or not hw else " w"}">{crest(g["ak"], g["alogo"])}<bdi>{escape(g["away"])}</bdi></span>' + close_
                     + (f'<div class="rr-links">{"".join(links)}</div>' if links else ""))
    out.append(f'<section class="rr-card"><h2>{escape(t(lang, "results"))} · <bdi>{escape(rn)}</bdi></h2>{"".join(games)}</section>')
    s, n = f["stats"], len(f["games"])
    big = next(g for g in f["games"] if g["id"] == f["biggest"])
    most = next(g for g in f["games"] if g["id"] == f["most"])
    bar = "".join(f'<i style="width:{100 * v / n:.1f}%;background:{c}"></i>' for v, c in ((s["hw"], "var(--acc)"), (s["d"], "#8a94a0"), (s["aw"], "#3b82f6")) if v)
    out.append(f'<section class="rr-card"><h2>{escape(t(lang, "numbers"))}</h2><div class="rr-num">'
               + "".join(f'<div><small>{escape(t(lang, k))}</small><b>{v}</b></div>' for k, v in (("goals", s["goals"]), ("gpm", s["gpm"]), ("cs", s["cs"])))
               + f'</div><div class="rr-bar">{bar}</div><div class="rr-leg"><span>{escape(t(lang, "hw"))} {s["hw"]}</span><span>{escape(t(lang, "d"))} {s["d"]}</span>'
               f'<span>{escape(t(lang, "aw"))} {s["aw"]}</span></div><div class="rr-num" style="grid-template-columns:1fr 1fr;margin-top:12px">'
               f'<div><small>{escape(t(lang, "biggest"))}</small><b style="font-size:15px"><bdi>{escape(big["home"])} {big["hg"]}–{big["ag"]} {escape(big["away"])}</bdi></b></div>'
               f'<div><small>{escape(t(lang, "most"))}</small><b style="font-size:15px"><bdi>{escape(most["home"])} {most["hg"]}–{most["ag"]} {escape(most["away"])}</bdi></b></div></div></section>')
    if f["next"]:
        by_id = {g["id"]: g for g in f["next"]}
        m = by_id.get(f["motr"])
        motr = ""
        if m:
            when = datetime.fromisoformat(m["kickoff"].replace("Z", "+00:00"))
            motr = (f'<a class="rr-motr" href="{escape(seo.path(lang, m["id"]) if m["id"] in known else league_seo.path(lang, r["league"]), quote=True)}"><span>{_img(m["hlogo"], 46)}<bdi>{escape(m["home"])}</bdi></span>'
                    f'<span><small>{escape(t(lang, "motr"))}</small><b dir="ltr">{when:%d.%m · %H:%M}</b></span><span>{_img(m["alogo"], 46)}<bdi>{escape(m["away"])}</bdi></span></a>')
        rows = []
        for g in f["next"]:
            when = datetime.fromisoformat(g["kickoff"].replace("Z", "+00:00"))
            tag = (f'a class="rr-g" href="{escape(seo.path(lang, g["id"]), quote=True)}"', "a") if g["id"] in known else ('div class="rr-g"', "div")
            rows.append(f'<{tag[0]}><span class="t r"><bdi>{escape(g["home"])}</bdi>{crest(g["hk"], g["hlogo"])}</span>'
                        f'<span class="sc"><bdi dir="ltr">{when:%d.%m %H:%M}</bdi></span><span class="t">{crest(g["ak"], g["alogo"])}<bdi>{escape(g["away"])}</bdi></span></{tag[1]}>'
                        + (f'<div class="rr-links"><a href="{"" if lang == "en" else "/lang/" + lang}/analysis/match/{g["id"]}">📊 {escape(t(lang, "analysis"))}</a></div>'
                           if g["id"] in picked else ""))
        out.append(f'<section class="rr-card"><h2>{escape(t(lang, "next"))} · <bdi>{escape(round_name(f["next_round"], lang))}</bdi></h2>{motr}{"".join(rows)}'
                   f'<p style="color:var(--mute);font-size:12px;margin:8px 0 0">UTC</p></section>')
    out.append("</div><div class='rr'>")
    head = "".join(f"<th>{escape(x)}</th>" for x in ("#", "", "", "+/-", t(lang, "pts")))
    body = "".join(
        f'<tr><td>{x["rank"]}</td><td class="n"><a href="{tl(x["id"], x["name"])}">{_img(TEAM_IMG % x["id"], 18)}'
        f'<bdi>{escape(x["name"])}</bdi></a></td><td>{"<span class=up>▲" + str(x["move"]) + "</span>" if x["move"] > 0 else "<span class=dn>▼" + str(-x["move"]) + "</span>" if x["move"] < 0 else "–"}</td>'
        f'<td><bdi dir="ltr">{x["gd"]:+d}</bdi></td><td><b>{x["pts"]}</b></td></tr>' for x in f["table"])
    out.append(f'<section class="rr-card"><h2>{escape(t(lang, "table"))}</h2><table class="rr-tbl"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></section>')
    if f["climbers"]:
        out.append(f'<section class="rr-card"><h2>{escape(t(lang, "climbers"))}</h2><div class="rr-list">' + "".join(
            f'<a href="{tl(c["id"], c["name"])}">{_img(TEAM_IMG % c["id"], 34)}<span><b><bdi>{escape(c["name"])}</bdi></b>'
            f'<small class="up">▲ {c["up"]} {escape(t(lang, "places"))}</small></span></a>' for c in f["climbers"]) + "</div></section>")
    out.append("</div></div></div>")
    return "".join(out)


def strip(reports, lang):
    """Compact list for the News hub."""
    if not reports:
        return ""
    return (f"<style>{CSS}</style><section class='rr-card rr-strip' style='margin-bottom:14px'><h2>{escape(t(lang, 'hub'))}</h2><div class='rr-list'>" + "".join(
        f'<a href="{escape(path(lang, r), quote=True)}">{_img(r["facts"].get("league_logo"), 34)}<span><b><bdi>{escape(title(r, lang))}</bdi></b>'
        f'<small>⚽ {r["facts"]["stats"]["goals"]} · {escape(t(lang, "gpm"))} {r["facts"]["stats"]["gpm"]}</small></span>'
        f'<i>{escape(r["published"][:10])} ›</i></a>' for r in reports[:8]) + "</div></section>")


def json_ld(r, lang, origin):
    return {"@context": "https://schema.org", "@type": "NewsArticle", "headline": title(r, lang)[:110],
            "description": t(lang, "desc", l=r["facts"]["league_name"], r=round_name(r["round"], lang)),
            "inLanguage": seo.language_tag(lang), "mainEntityOfPage": origin + path(lang, r),
            "datePublished": r["published"], "dateModified": r["published"],
            "author": {"@type": "Organization", "name": "YALLA90", "url": origin + "/about"},
            "publisher": {"@type": "Organization", "name": "YALLA90", "logo": {"@type": "ImageObject", "url": origin + "/pwa/icon-512.png", "width": 512, "height": 512}}}
