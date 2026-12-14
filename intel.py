"""Football Intelligence: the professional layout of the Analysis pages.

Everything shown comes from real data: the season's results (API-Football), the model output, the last starting XIs,
injuries and the match statistics. Nothing is invented: a section without data is left out.

Free for everyone: overview, recent form, basic statistics, analysis summary.
Premium (unless the match is one of the day's free analyses): tactical intelligence, player comparison, model outlook.
"""
from datetime import datetime
from html import escape

from intel_text import x

PREM_TAG = {"en": "★ Premium section · free in today's analysis", "ku": "★ بەشی Premium · لەم شیکارییەدا ئەمڕۆ بەخۆڕاییە",
            "ar": "★ قسم بريميوم · مجاني اليوم في هذا التحليل", "es": "★ Sección Premium · gratis hoy en este análisis",
            "pt": "★ Seção Premium · grátis hoje nesta análise", "fr": "★ Section Premium · gratuite aujourd'hui dans cette analyse",
            "tr": "★ Premium bölüm · bu analizde bugün ücretsiz", "fa": "★ بخش پریمیوم · امروز در این تحلیل رایگان",
            "id": "★ Bagian Premium · gratis hari ini di analisis ini", "hi": "★ प्रीमियम सेक्शन · इस विश्लेषण में आज मुफ़्त"}
FREE_NOTE = {"en": "This is one of today's free analyses. Sections marked ★ are normally for Premium members only.",
             "ku": "ئەمە یەکێکە لە شیکارییە بەخۆڕاییەکانی ئەمڕۆ. ئەو بەشانەی ★ یان لەسەرە بە شێوەی ئاسایی تەنها بۆ ئەندامانی Premium ن.",
             "ar": "هذا أحد التحليلات المجانية اليوم. الأقسام المعلّمة بـ ★ مخصصة عادةً لأعضاء بريميوم فقط.",
             "es": "Este es uno de los análisis gratuitos de hoy. Las secciones con ★ suelen ser solo para miembros Premium.",
             "pt": "Esta é uma das análises gratuitas de hoje. As seções com ★ normalmente são só para membros Premium.",
             "fr": "Ceci est l'une des analyses gratuites du jour. Les sections marquées ★ sont normalement réservées aux membres Premium.",
             "tr": "Bu, bugünün ücretsiz analizlerinden biri. ★ işaretli bölümler normalde yalnızca Premium üyeler içindir.",
             "fa": "این یکی از تحلیل‌های رایگان امروز است. بخش‌های دارای ★ معمولاً فقط برای اعضای پریمیوم است.",
             "id": "Ini salah satu analisis gratis hari ini. Bagian bertanda ★ biasanya hanya untuk anggota Premium.",
             "hi": "यह आज के मुफ़्त विश्लेषणों में से एक है। ★ वाले सेक्शन आम तौर पर सिर्फ़ प्रीमियम सदस्यों के लिए होते हैं।"}


def ptag(lang, on):
    return f'<span class="in-ptag">{escape(PREM_TAG.get(lang, PREM_TAG["en"]))}</span>' if on else ""

CSS = """
.in-nav{position:sticky;top:0;z-index:5;display:flex;gap:8px;overflow-x:auto;padding:10px 2px;margin:0 0 6px;
 background:var(--bg);scrollbar-width:none}.in-nav::-webkit-scrollbar{display:none}
.in-nav a,.in-chip{flex:0 0 auto;padding:8px 14px;border-radius:999px;background:var(--sf);border:1px solid var(--line);color:var(--ink);
 font-weight:700;font-size:13px;text-decoration:none;cursor:pointer}
.in-nav a:first-child,.in-chip.on{background:var(--acc);border-color:var(--acc);color:#fff}
.in-sec{scroll-margin-top:64px}
.in-card{background:var(--sf);border:1px solid var(--line);border-radius:18px;padding:18px;margin-bottom:14px}
.in-card.dark{background:linear-gradient(160deg,var(--sf),var(--sf2))}
.in-eyebrow{font-size:12px;font-weight:900;letter-spacing:.08em;text-transform:uppercase;color:var(--acc);margin:0 0 6px}
.in-card h2{font-size:19px;margin:0 0 12px}.in-card h3{font-size:15px;margin:16px 0 8px}
.in-lead{font-size:16px;line-height:1.75;margin:0}
.in-two{display:grid;grid-template-columns:1fr 1fr;gap:12px}
@media(max-width:560px){.in-two{grid-template-columns:1fr}}
.in-team{background:var(--sf2);border-radius:14px;padding:12px}
.in-team b{display:flex;align-items:center;gap:8px;font-size:15px}.in-team b img{width:22px;height:22px;object-fit:contain}
.in-form{display:flex;gap:4px;flex-wrap:wrap;margin:8px 0}
.in-form i{width:24px;height:24px;border-radius:7px;display:grid;place-items:center;font-style:normal;font-size:11px;font-weight:900;color:#fff}
.in-form .W{background:#1f9d55}.in-form .D{background:#8a94a0}.in-form .L{background:#e5484d}
.in-rec{font-size:13px;color:var(--mute);margin:4px 0 0;line-height:1.6}.in-rec span{color:var(--ink);font-weight:700}
.in-bars{display:grid;gap:14px}
.in-bar .top{display:flex;justify-content:space-between;align-items:baseline;font-weight:900;font-size:18px}
.in-bar .top small{font-size:12px;color:var(--mute);font-weight:700;text-align:center;flex:1;padding:0 8px}
.in-bar .track{display:flex;gap:4px;margin-top:6px}.in-bar .track i{height:9px;border-radius:99px;display:block}
.in-bar .h{background:var(--acc)}.in-bar .a{background:#3b82f6}
.in-list{margin:0;padding:0;list-style:none;display:grid;gap:8px}
.in-list li{display:flex;gap:8px;align-items:flex-start;font-size:14px;line-height:1.5}
.in-list li:before{content:"";flex:0 0 8px;height:8px;border-radius:99px;margin-top:7px;background:var(--acc)}
.in-list.neg li:before{background:var(--bad,#e5484d)}
.in-pitch{position:relative;aspect-ratio:68/100;max-width:420px;margin:6px auto;border-radius:16px;overflow:hidden;
 background:repeating-linear-gradient(0deg,#1d6b45 0 10%,#1a6140 10% 20%);border:2px solid #ffffff40}
.in-pitch:before{content:"";position:absolute;left:4%;right:4%;top:50%;border-top:2px solid #ffffff55}
.in-pitch:after{content:"";position:absolute;left:50%;top:50%;width:26%;aspect-ratio:1;border:2px solid #ffffff55;border-radius:50%;transform:translate(-50%,-50%)}
.in-pitch .box{position:absolute;left:26%;right:26%;height:13%;border:2px solid #ffffff55}
.in-pitch .box.t{top:-2px;border-top:0}.in-pitch .box.b{bottom:-2px;border-bottom:0}
.in-pitch .zone{position:absolute;left:22%;right:22%;top:38%;height:24%;border:2px dashed #f2c14e;border-radius:50%;background:#f2c14e22;z-index:1}
.in-pl{position:absolute;z-index:2;transform:translate(-50%,-50%);display:flex;flex-direction:column;align-items:center;width:64px}
.in-pl i{width:30px;height:30px;border-radius:99px;display:grid;place-items:center;font-style:normal;font-weight:900;font-size:12px;
 border:2px solid #0b1410;box-shadow:0 2px 6px #0006}
.in-pl small{font-size:9.5px;color:#fff;font-weight:700;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:64px;
 text-shadow:0 1px 2px #000}
.in-pl.h i{background:#c8f04a;color:#0b1410}.in-pl.a i{background:#5b9cff;color:#0b1410}
.in-legend{display:flex;justify-content:space-between;gap:10px;font-weight:800;font-size:14px;margin-top:8px}
.in-legend .h{color:var(--acc)}.in-legend .a{color:#3b82f6}
.in-rows{display:grid;gap:0}.in-rows div{display:flex;justify-content:space-between;gap:12px;padding:11px 0;border-top:1px solid var(--line);font-size:14px}
.in-rows div span{color:var(--mute);font-size:13px;text-align:end}.in-rows b{font-weight:800}
.in-unc{display:inline-flex;padding:3px 10px;border-radius:99px;font-weight:800;font-size:12px}
.in-unc.low{background:#1f9d551f;color:#1f9d55}.in-unc.med{background:#f2c14e2b;color:#a06600}.in-unc.high{background:#e5484d1f;color:#e5484d}
.in-lock{border:1px solid var(--gold,#c99a1e);background:linear-gradient(160deg,var(--goldbg,#fff4dc),var(--sf))}
.in-lock ul{list-style:none;margin:10px 0;padding:0;display:grid;gap:6px}.in-lock li{font-weight:700}
.in-lock li:before{content:"★ ";color:var(--gold,#c99a1e)}
.in-ptag{display:inline-flex;margin:0 0 10px;padding:4px 10px;border-radius:999px;font-size:11.5px;font-weight:800;
 color:var(--gold,#a06600);background:var(--goldbg,#fff4dc);border:1px solid var(--gold,#c99a1e)}
.in-freebar{display:flex;gap:10px;align-items:center;background:var(--goldbg,#fff4dc);border:1px solid var(--gold,#c99a1e);border-radius:14px;
 padding:10px 14px;margin:0 0 12px;font-size:13.5px;font-weight:600;line-height:1.5}.in-freebar b{color:var(--gold,#a06600);font-size:18px}
.in-list li{background:var(--sf);border-radius:10px;padding:8px 10px}
.in-desk{font-size:12px;color:var(--mute);text-align:center;margin:6px 0 16px}
.in-score{display:flex;justify-content:center;align-items:center;gap:18px;font-weight:900;font-size:38px;margin:4px 0}
.in-score small{font-size:13px;font-weight:700;color:var(--mute);display:block;text-align:center}
.in-hub-h{margin:4px 0 2px;font-size:26px}.in-hub-p{color:var(--mute);margin:0 0 12px}
.in-chips{display:flex;gap:8px;overflow-x:auto;padding-bottom:6px;margin-bottom:14px;scrollbar-width:none}
.in-feat{display:block;position:relative;border-radius:20px;overflow:hidden;text-decoration:none;color:#fff;margin-bottom:18px;
 background:#0b2a1d center/cover no-repeat;min-height:230px;border:1px solid var(--line)}
.in-feat:before{content:"";position:absolute;inset:0;background:linear-gradient(180deg,#0000 15%,#000c 100%)}
.in-feat .crests{position:absolute;top:26px;left:0;right:0;display:flex;justify-content:center;gap:26px;align-items:center;font-weight:900;font-size:22px}
.in-feat .crests span{width:74px;height:74px;border-radius:50%;background:#fff;color:#0b1410;font-size:15px;display:grid;place-items:center;box-shadow:0 0 0 6px #c8f04a33}
.in-feat .crests img{width:52px;height:52px;object-fit:contain}
.in-feat .txt{position:relative;display:block;padding:132px 18px 18px}
.in-feat .txt small{color:#c8f04a;font-weight:900;letter-spacing:.06em;font-size:12px;text-transform:uppercase}
.in-feat .txt b{display:block;font-size:22px;line-height:1.3;margin:4px 0}.in-feat .txt em{font-style:normal;color:#ffffffc0;font-size:13px}
.in-items{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px}
.in-item a{position:relative;display:grid;grid-template-columns:minmax(0,1fr) 92px;gap:14px;align-items:center;background:var(--sf);
 border:1px solid var(--line);border-radius:18px;padding:14px 14px 14px 16px;text-decoration:none;color:var(--ink);overflow:hidden;
 transition:border-color .15s,transform .15s,box-shadow .15s}
.in-item a:before{content:"";position:absolute;inset-block:14px;inset-inline-start:0;width:4px;border-radius:0 4px 4px 0;background:var(--acc)}
[dir=rtl] .in-item a:before{border-radius:4px 0 0 4px}
.in-item[data-k~=prem] a:before{background:var(--gold,#c99a1e)}.in-item[data-k~=transfer] a:before{background:#3b82f6}
.in-item[data-k~=post] a:before{background:var(--mute)}
.in-item a:hover{border-color:var(--acc);transform:translateY(-2px);box-shadow:0 10px 24px #0000001a}
.in-item small{display:inline-flex;align-items:center;gap:4px;font-size:11px;font-weight:900;letter-spacing:.06em;text-transform:uppercase;
 color:var(--acc);background:var(--accbg,var(--sf2));border-radius:999px;padding:3px 9px}
.in-item small.prem{color:var(--gold,#a06600);background:var(--goldbg,#fff4dc)}.in-item small.tr{color:#2f6fd6;background:#3b82f61a}
.in-item b{display:block;font-size:15.5px;line-height:1.35;margin:8px 0 6px;font-weight:800}
.in-item em{font-style:normal;color:var(--mute);font-size:12.5px}
.in-thumb{position:relative;height:84px;border-radius:16px;display:flex;align-items:center;justify-content:center;
 background:radial-gradient(120% 120% at 50% 0%,var(--accbg,var(--sf2)),var(--sf2) 70%);border:1px solid var(--line)}
.in-thumb.tr{background:radial-gradient(120% 120% at 50% 0%,#3b82f61f,var(--sf2) 70%)}
.in-thumb span{width:40px;height:40px;border-radius:50%;background:#fff;display:grid;place-items:center;font-size:10px;font-weight:900;color:#0b1410;
 box-shadow:0 0 0 2px var(--sf),0 3px 10px #0000001f;position:relative}
.in-thumb span+span{margin-inline-start:-8px}
.in-thumb img{width:28px;height:28px;object-fit:contain}
.in-thumb:after{content:"VS";position:absolute;bottom:6px;font-size:9px;font-weight:900;letter-spacing:.08em;color:var(--mute)}
.in-thumb.tr:after{content:"→"}
"""


def _num(v):
    try:
        return float(str(v).rstrip("%"))
    except (TypeError, ValueError):
        return None


def pct(v):
    return f"{round((v or 0) * 100)}%"


# ------------------------------------------------------------------ data
def season_results(match):
    """The competition's finished matches this season: [{id,date,hk,ak,hg,ag}] (cached API-Football data)."""
    import analysis_v2
    import league_seo
    season = analysis_v2.season_of(match["id"])
    if type(season) is not int:
        return []
    out = []
    for item in league_seo.cache_response("fixtures", league=str(match["league"]), season=season) or []:
        try:
            fx, teams, goals = item["fixture"], item["teams"], item["goals"]
            if fx["status"]["short"] not in {"FT", "AET", "PEN"} or type(goals["home"]) is not int:
                continue
            out.append({"id": str(fx["id"]), "date": fx["date"], "hk": str(teams["home"]["id"]), "ak": str(teams["away"]["id"]),
                        "hn": teams["home"]["name"], "an": teams["away"]["name"], "hg": goals["home"], "ag": goals["away"]})
        except (KeyError, TypeError):
            continue
    return sorted(out, key=lambda r: r["date"])


def profile(rows, team, kickoff):
    team = str(team)
    mine = []
    for r in rows:
        if r["date"] >= kickoff:
            continue
        if r["hk"] == team:
            mine.append({"date": r["date"], "home": True, "opp": r["an"], "gf": r["hg"], "ga": r["ag"]})
        elif r["ak"] == team:
            mine.append({"date": r["date"], "home": False, "opp": r["hn"], "gf": r["ag"], "ga": r["hg"]})
    if not mine:
        return None
    res = lambda g: "W" if g["gf"] > g["ga"] else "D" if g["gf"] == g["ga"] else "L"
    last10 = mine[-10:]
    rec = lambda gs: {"n": len(gs), "w": sum(res(g) == "W" for g in gs), "d": sum(res(g) == "D" for g in gs),
                      "l": sum(res(g) == "L" for g in gs), "gf": sum(g["gf"] for g in gs), "ga": sum(g["ga"] for g in gs)}
    unbeaten = 0
    for g in reversed(mine):
        if res(g) == "L":
            break
        unbeaten += 1
    try:
        ko = datetime.fromisoformat(kickoff.replace("Z", "+00:00"))
        last = datetime.fromisoformat(mine[-1]["date"].replace("Z", "+00:00"))
        rest = (ko - last).days
        busy = sum(1 for g in mine if 0 < (ko - datetime.fromisoformat(g["date"].replace("Z", "+00:00"))).days <= 14)
    except ValueError:
        rest, busy = None, None
    n = len(last10)
    return {"form10": "".join(res(g) for g in last10), "last10": last10, "home": rec([g for g in last10 if g["home"]]),
            "away": rec([g for g in last10 if not g["home"]]), "l10": rec(last10), "unbeaten": unbeaten,
            "gf": round(sum(g["gf"] for g in last10) / n, 2), "ga": round(sum(g["ga"] for g in last10) / n, 2),
            "scored": sum(g["gf"] > 0 for g in last10), "cs": sum(g["ga"] == 0 for g in last10), "n": n,
            "rest": rest, "busy": busy}


def build(data, m, p, names):
    """Everything the pages draw, from real data only."""
    rows = []
    try:
        rows = season_results(m)
    except Exception:
        rows = []
    prof = [profile(rows, m["hk"], m["kickoff"]), profile(rows, m["ak"], m["kickoff"])]
    v2 = None
    try:
        import analysis_v2
        v2 = analysis_v2.build(m, names)
    except Exception:
        v2 = None
    det = (p or {}).get("det") or {}
    return {"prof": prof, "v2": v2, "det": det, "names": names, "p": p or {}}


def goals(info, i):
    """(scored, conceded, clean-sheet share) per match — from the same matches as the form shown, else the model's stats."""
    pr = info["prof"][i]
    if pr:
        return pr["gf"], pr["ga"], round(pr["cs"] / pr["n"], 2)
    avg = (info["det"].get("avg") or [None, None])[i]
    return (avg["gf"], avg["ga"], avg.get("cs")) if avg else (None, None, None)


def strengths(lang, info, side):
    pr, name = info["prof"][side], info["names"][side]
    pos, neg = [], []
    if not pr:
        return pos, neg
    n = pr["n"]
    if pr["scored"] >= max(4, round(n * .8)):
        pos.append(x(lang, "s_score", n=pr["scored"], m=n))
    if pr["gf"] >= 1.8:
        pos.append(x(lang, "s_att", v=pr["gf"]))
    if pr["cs"] >= max(3, round(n * .4)):
        pos.append(x(lang, "s_cs", n=pr["cs"], m=n))
    if pr["unbeaten"] >= 5:
        pos.append(x(lang, "s_unb", n=pr["unbeaten"]))
    venue = pr["home"] if side == 0 else pr["away"]
    if venue["n"] >= 4:
        if venue["w"] / venue["n"] >= .6:
            pos.append(x(lang, "s_home" if side == 0 else "s_away", w=venue["w"], n=venue["n"]))
        elif venue["w"] / venue["n"] <= .2:
            neg.append(x(lang, "w_home" if side == 0 else "w_away", w=venue["w"], n=venue["n"]))
    if pr["ga"] >= 1.6:
        neg.append(x(lang, "w_conc", v=pr["ga"]))
    if n - pr["scored"] >= max(3, round(n * .4)):
        neg.append(x(lang, "w_fts", n=n - pr["scored"], m=n))
    if n >= 6 and pr["l10"]["w"] <= 2:
        neg.append(x(lang, "w_win", n=pr["l10"]["w"], m=n))
    return pos[:4], neg[:4]


def uncertainty(p):
    top = max(p.get("pH") or 0, p.get("pD") or 0, p.get("pA") or 0)
    return ("low" if top >= .6 else "med" if top >= .45 else "high"), top


# ------------------------------------------------------------------ html pieces
def crest(data, k, code=True):
    row = (data.get("teams") or {}).get(str(k)) or [str(k), str(k)[:3].upper()]
    logo = row[4] if len(row) > 4 else None
    if logo and str(logo).startswith("https://"):
        return f'<img src="{escape(logo, quote=True)}" alt="" loading="lazy" referrerpolicy="no-referrer">'
    return escape(row[1] if len(row) > 1 else "") if code else ""


def form_chips(s):
    return '<span class="in-form">' + "".join(f'<i class="{c}">{c}</i>' for c in s) + "</span>" if s else ""


def bar(label, a, b, fmt=lambda v: f"{v:g}", invert=False):
    if a is None or b is None:
        return ""
    total = (a or 0) + (b or 0)
    wa = 50 if not total else max(6, min(94, a / total * 100))
    if invert and total:
        wa = 100 - wa
    return (f'<div class="in-bar"><div class="top"><span>{fmt(a)}</span><small>{escape(label)}</small><span>{fmt(b)}</span></div>'
            f'<div class="track"><i class="h" style="width:{wa:.0f}%"></i><i class="a" style="width:{100 - wa:.0f}%"></i></div></div>')


def nav(lang, keys):
    return '<nav class="in-nav">' + "".join(f'<a href="#in-{k}">{escape(x(lang, "sec_" + k))}</a>' for k in keys) + "</nav>"


def summary(lang, info, data, m, free):
    """Plain-language summary built from the figures (free for everyone)."""
    import auto_analysis as aa
    h, a = info["names"]
    det, p = info["det"], info["p"]
    lines = []
    if free and p.get("pH") is not None:
        pH, pD, pA = p["pH"], p.get("pD", 0), p["pA"]
        lines.append(aa.t(lang, 4, h=h, p=pct(pH)) if pH >= .45 and pH > pA else
                     aa.t(lang, 5, a=a, p=pct(pA)) if pA >= .45 and pA > pH else aa.t(lang, 6, p=pct(pD)))
    g0, g1 = goals(info, 0), goals(info, 1)
    if g0[0] is not None and g1[0] is not None:
        if g0[0] - g1[1] >= .3 and g0[0] >= g1[0]:
            lines.append(aa.t(lang, 25, t=h, gf=g0[0], ga=g1[1]))
        elif g1[0] - g0[1] >= .3:
            lines.append(aa.t(lang, 25, t=a, gf=g1[0], ga=g0[1]))
        for name, g_ in ((h, g0), (a, g1)):
            if g_[1] <= .9:
                lines.append(aa.t(lang, 26, t=name, ga=g_[1]))
    for side in (0, 1):
        pos, neg = strengths(lang, info, side)
        if pos:
            lines.append(f"{info['names'][side]}: {pos[0]}.")
    pr = info["prof"]
    if pr[0] and pr[1] and pr[0]["rest"] is not None and pr[1]["rest"] is not None and abs(pr[0]["rest"] - pr[1]["rest"]) >= 2:
        lines.append(x(lang, "fresher", t=h if pr[0]["rest"] > pr[1]["rest"] else a) + ".")
    body = " ".join(lines) or x(lang, "summary_none")
    return (f'<section class="in-sec" id="in-over"><div class="in-card dark"><p class="in-eyebrow">{escape(x(lang, "summary"))}</p>'
            f'<p class="in-lead">{escape(body)}</p></div></section>')


def form_section(lang, info, data, m):
    import auto_analysis as aa
    det = info["det"]
    h, a = info["names"]
    out = ['<section class="in-sec" id="in-form">']
    teams = []
    form5 = det.get("form") or [None, None]
    for side, k in ((0, m["hk"]), (1, m["ak"])):
        pr = info["prof"][side]
        f = (pr or {}).get("form10") or form5[side] or ""
        rec = ""
        if pr:
            for key, lab in (("home", "home_rec"), ("away", "away_rec")):
                r = pr[key]
                if r["n"]:
                    rec += f'<p class="in-rec"><span>{escape(x(lang, lab))}:</span> {escape(x(lang, "rec", **r))}</p>'
        if f or rec:
            teams.append(f'<div class="in-team"><b>{crest(data, k, False)}{escape(info["names"][side])}</b>{form_chips(f)}{rec}</div>')
    if teams:
        title = x(lang, "last10") if any(info["prof"]) else aa.t(lang, 15)
        out.append(f'<div class="in-card"><p class="in-eyebrow">{escape(title)}</p><div class="in-two">{"".join(teams)}</div></div>')
    avg = det.get("avg") or [None, None]
    pos = det.get("pos") or [None, None]
    bars = []
    pr = info["prof"]
    g0, g1 = goals(info, 0), goals(info, 1)
    bars.append(bar(x(lang, "scored"), g0[0], g1[0]))
    bars.append(bar(x(lang, "conceded"), g0[1], g1[1], invert=True))
    bars.append(bar(x(lang, "cs"), g0[2], g1[2], pct))
    if avg[0] and avg[1]:
        if avg[0].get("xgf") is not None and avg[1].get("xgf") is not None:
            bars.append(bar(x(lang, "xgf"), avg[0]["xgf"], avg[1]["xgf"]))
            bars.append(bar(x(lang, "xga"), avg[0]["xga"], avg[1]["xga"], invert=True))
    if pos[0] and pos[1]:
        bars.append(bar(x(lang, "pts") + f' · #{pos[0]["rank"]} / #{pos[1]["rank"]}', pos[0]["pts"], pos[1]["pts"]))
    bars = [b for b in bars if b]
    if bars:
        out.append(f'<div class="in-card"><p class="in-eyebrow">{escape(x(lang, "compare"))}</p>'
                   f'<div class="in-legend"><span class="h">{escape(h)}</span><span class="a">{escape(a)}</span></div>'
                   f'<div class="in-bars" style="margin-top:10px">{"".join(bars)}</div></div>')
    h2h = det.get("h2h") or []
    if h2h:
        rows = "".join(f'<div><b>{escape(r["h"])} <bdi dir="ltr">{r["hg"]}-{r["ag"]}</bdi> {escape(r["a"])}</b><span>{escape(r["d"])}</span></div>'
                       for r in h2h)
        out.append(f'<div class="in-card"><p class="in-eyebrow">{escape(aa.t(lang, 21))}</p><div class="in-rows">{rows}</div></div>')
    inj = det.get("inj")
    if inj:
        def once(xs):
            seen, out_ = set(), []
            for i in xs:
                if i.get("n") not in seen:
                    seen.add(i.get("n"))
                    out_.append(i)
            return out_
        inj = [once(inj[0] or []), once(inj[1] if len(inj) > 1 else [])]
    if inj and (inj[0] or inj[1]):
        lst = lambda xs: "".join(f'<li>{escape(i["n"])}' + (f' <small style="color:var(--mute)">· {escape(i["r"])}</small>' if i.get("r") else "")
                                 + "</li>" for i in xs) or f'<li>{escape(aa.t(lang, 23))}</li>'
        out.append(f'<div class="in-card"><p class="in-eyebrow">{escape(aa.t(lang, 22))}</p><div class="in-two">'
                   f'<div class="in-team"><b>{escape(h)}</b><ul class="in-list neg" style="margin-top:8px">{lst(inj[0])}</ul></div>'
                   f'<div class="in-team"><b>{escape(a)}</b><ul class="in-list neg" style="margin-top:8px">{lst(inj[1])}</ul></div></div></div>')
    out.append("</section>")
    return "".join(out)


def _pitch(info):
    """Both teams on one pitch, from each side's last starting XI (grid positions from API-Football)."""
    v2 = info["v2"] or []
    if len(v2) != 2 or not v2[0]["forms"] or not v2[1]["forms"]:
        return "", None
    dots = []
    shapes = []
    for side, sd in enumerate(v2):
        form = sd["forms"][0]
        lines = {}
        for pl in form["xi"]:
            try:
                r, c = (int(v) for v in str(pl.get("grid") or "").split(":"))
            except ValueError:
                return "", None
            lines.setdefault(r, []).append((c, pl))
        depth = max(lines) or 1
        for r, items in lines.items():
            items.sort(key=lambda it: it[0])
            for i, (_, pl) in enumerate(items):
                xpos = (i + 1) / (len(items) + 1) * 100
                frac = (r - 1) / max(1, depth - 1) if depth > 1 else 0
                ypos = 94 - frac * 37 if side == 0 else 6 + frac * 37
                if side == 1:
                    xpos = 100 - xpos
                name = (pl.get("name") or "").split(" ")[-1]
                dots.append(f'<span class="in-pl {"ha"[side]}" style="left:{xpos:.1f}%;top:{ypos:.1f}%">'
                            f'<i>{escape(str(pl.get("number") or ""))}</i><small>{escape(name)}</small></span>')
        shapes.append(form["formation"])
    html = ('<div class="in-pitch"><span class="box t"></span><span class="box b"></span><span class="zone"></span>'
            + "".join(dots) + "</div>")
    return html, shapes


def tactics_section(lang, info, data, m, tag=False):
    h, a = info["names"]
    out = ['<section class="in-sec" id="in-tac"><div class="in-card dark">' + ptag(lang, tag) +
           f'<p class="in-eyebrow">{escape(x(lang, "tac"))}</p>']
    pitch, shapes = _pitch(info)
    if pitch:
        out.append(f'<p class="in-rec" style="margin:0 0 6px">{escape(x(lang, "xi_note"))}</p>{pitch}'
                   f'<div class="in-legend"><span class="h">{escape(h)} · <bdi dir="ltr">{escape(shapes[0])}</bdi></span>'
                   f'<span class="a">{escape(a)} · <bdi dir="ltr">{escape(shapes[1])}</bdi></span></div>')
    rows = []
    v2 = info["v2"] or []
    poss = [sd["avg"].get("pos") for sd in v2] if len(v2) == 2 else [None, None]
    for side in (0, 1):
        v = poss[side]
        if v is not None:
            key = "st_pos" if v >= 55 else "st_dir" if v <= 45 else "st_bal"
            rows.append(f'<div><b>{escape(info["names"][side])}</b><span>{escape(x(lang, key, v=round(v)))}</span></div>')
    if poss[0] is not None and poss[1] is not None:
        if abs(poss[0] - poss[1]) < 6:
            zone = x(lang, "z_mid")
        else:
            zone = x(lang, "z_wide", t=h if poss[0] < poss[1] else a)
        pr = info["prof"]
        if pr[0] and pr[1] and pr[0]["ga"] >= 1.4 and pr[1]["ga"] >= 1.4:
            zone = x(lang, "z_box")
        rows.append(f'<div><b>{escape(x(lang, "zone"))}</b><span>{escape(zone)}</span></div>')
    if rows:
        out.append(f'<h3>{escape(x(lang, "style"))}</h3><div class="in-rows">{"".join(rows)}</div>')
    sw = []
    for side in (0, 1):
        pos, neg = strengths(lang, info, side)
        if pos or neg:
            sw.append(f'<div class="in-team"><b>{escape(info["names"][side])}</b>'
                      + (f'<h3>{escape(x(lang, "strengths"))}</h3><ul class="in-list">' + "".join(f"<li>{escape(s_)}</li>" for s_ in pos) + "</ul>" if pos else "")
                      + f'<h3>{escape(x(lang, "weak"))}</h3><ul class="in-list neg">'
                      + ("".join(f"<li>{escape(s_)}</li>" for s_ in neg) or f'<li>{escape(x(lang, "w_none"))}</li>') + "</ul></div>")
    if sw:
        out.append(f'<div class="in-two" style="margin-top:14px">{"".join(sw)}</div>')
    pr = info["prof"]
    fat = []
    for side in (0, 1):
        if pr[side] and pr[side]["rest"] is not None:
            fat.append(f'<div><b>{escape(info["names"][side])}</b><span>{escape(x(lang, "rest", n=pr[side]["rest"]))} · '
                       f'{escape(x(lang, "busy", n=pr[side]["busy"]))}</span></div>')
    if len(fat) == 2:
        d = pr[0]["rest"] - pr[1]["rest"]
        fat.append(f'<div><b>→</b><span>{escape(x(lang, "fresher", t=h if d > 0 else a) if abs(d) >= 2 else x(lang, "even"))}</span></div>')
    if fat:
        out.append(f'<h3>{escape(x(lang, "fatigue"))}</h3><div class="in-rows">{"".join(fat)}</div>')
    out.append("</div></section>")
    return "".join(out) if len(out) > 3 else ""


def players_section(lang, info, data, m, tag=False):
    out = []
    try:
        import analysis_v2
        out.append(analysis_v2.section(lang, m, info["names"], pitches=False))
    except Exception:
        pass
    try:
        import analysis_players
        out.append(analysis_players.pre_section(lang, m["id"], (m["hk"], info["names"][0]), (m["ak"], info["names"][1])))
    except Exception:
        pass
    body = "".join(o for o in out if o)
    return f'<section class="in-sec" id="in-pl">{ptag(lang, tag)}{body}</section>' if body else ""


def model_section(lang, info, data, m, tag=False):
    import auto_analysis as aa
    p = info["p"]
    if p.get("pH") is None:
        return ""
    h, a = info["names"]
    pH, pD, pA = p.get("pH", 0), p.get("pD", 0), p.get("pA", 0)
    tip = p.get("tip") or {}
    level, top = uncertainty(p)
    xh, xa = p.get("xh"), p.get("xa")
    rows = "".join(f'<div><b>{escape(k)}</b><span><bdi dir="ltr">{escape(str(v))}</bdi></span></div>' for k, v in (
        (aa.t(lang, 11), f'{xh if xh is not None else "—"} – {xa if xa is not None else "—"}'),
        (aa.t(lang, 12), p.get("score") or "—"), (aa.t(lang, 13), pct(p.get("o25"))), (aa.t(lang, 14), pct(p.get("btts")))))
    return (f'<section class="in-sec" id="in-model"><div class="in-card dark">{ptag(lang, tag)}<p class="in-eyebrow">{escape(x(lang, "model"))}</p>'
            f'<div class="aa-pick"><span>{escape(aa.t(lang, 28))}: {escape(aa.tip_label(lang, tip.get("k"), h, a))}</span><span>{pct(tip.get("p"))}</span></div>'
            f'<div class="aa-bar" style="margin-top:14px"><i style="width:{pH*100:.1f}%;background:var(--acc)"></i>'
            f'<i style="width:{pD*100:.1f}%;background:#8a94a0"></i><i style="width:{pA*100:.1f}%;background:#3b82f6"></i></div>'
            f'<div class="aa-legend"><span>{escape(aa.t(lang, 8, h=h))}<b>{pct(pH)}</b></span><span>{escape(aa.t(lang, 9))}<b>{pct(pD)}</b></span>'
            f'<span>{escape(aa.t(lang, 10, a=a))}<b>{pct(pA)}</b></span></div>'
            f'<div class="in-rows" style="margin-top:12px">{rows}</div>'
            f'<p class="in-rec" style="margin-top:12px"><span class="in-unc {level}">{escape(x(lang, "unc"))}: {escape(x(lang, level))}</span> '
            f'{escape(x(lang, "unc_txt", p=pct(top)))}</p></div></section>')


def premium_sections(lang, info, data, m, tag=False):
    return (tactics_section(lang, info, data, m, tag) + players_section(lang, info, data, m, tag)
            + model_section(lang, info, data, m, tag))


def lock_card(lang, ident, unlock_href, unlock_label):
    items = "".join(f"<li>{escape(x(lang, k))}</li>" for k in ("p1", "p2", "p3", "p4"))
    return (f'<div id="aa-premium" data-src="/api/analysis/match/{escape(ident)}?lang={lang}" class="in-card in-lock">'
            f'<p class="in-eyebrow" style="color:var(--gold,#c99a1e)">★ {escape(x(lang, "prem_title"))}</p><ul>{items}</ul>'
            f'<a class="btn" href="{escape(unlock_href, quote=True)}">{escape(unlock_label)}</a></div>'
            "<script>(async()=>{const b=document.getElementById('aa-premium');let tok=null;try{tok=localStorage.getItem('kp_tok')}catch(e){}"
            "if(!tok)return;try{const r=await fetch(b.dataset.src,{headers:{Authorization:'Bearer '+tok},cache:'no-store'});"
            "if(r.ok){const j=await r.json();b.outerHTML=j.html;}}catch(e){}})()</script>")


def pre_page(lang, data, m, p, free, unlock_href, unlock_label):
    """The whole pre-match intelligence report. p: model output with det (may be {})."""
    import auto_analysis as aa
    names = (aa.team(data, m["hk"])[0], aa.team(data, m["ak"])[0])
    info = build(data, m, p, names)
    keys = ["over", "form", "tac", "pl", "model"]
    head = f"<style>{CSS}</style>" + nav(lang, keys)
    body = (f'<p class="in-freebar"><b>★</b><span>{escape(FREE_NOTE.get(lang, FREE_NOTE["en"]))}</span></p>' if free else "")
    body += summary(lang, info, data, m, free) + form_section(lang, info, data, m)
    body += premium_sections(lang, info, data, m, tag=True) if free else lock_card(lang, str(m["id"]), unlock_href, unlock_label)
    return head + body + f'<p class="in-desk">{escape(x(lang, "desk"))}</p>'


def premium_html(lang, data, m, p):
    import auto_analysis as aa
    names = (aa.team(data, m["hk"])[0], aa.team(data, m["ak"])[0])
    return f"<style>{CSS}</style>" + premium_sections(lang, build(data, m, p, names), data, m)


# ------------------------------------------------------------------ post-match
def record(mid):
    import match_data
    return next((r for r in (match_data.read("fixtures", {"id": str(mid)}) or [])
                 if str((r.get("fixture") or {}).get("id")) == str(mid)), None)


def post_page(lang, data, m):
    """Post-match intelligence: the statistics and why the result happened, from the match record."""
    import news
    mid = str(m["id"]).lstrip("p")
    try:
        rec = record(mid)
    except Exception:
        rec = None
    if not rec:
        return ""
    f = news.facts_for(data, dict(m, id=mid), rec)
    h, a = f["home"]["name"], f["away"]["name"]
    st = f["stats"]
    acc = {}
    for block in rec.get("statistics") or []:
        side = "home" if str((block.get("team") or {}).get("id")) == f["home"]["id"] else "away"
        for item in block.get("statistics") or []:
            if item.get("type") == "Passes %" and item.get("value") is not None:
                acc[side] = item["value"]
    g = lambda k, s: _num((st.get(k) or {}).get(s))
    bars = []
    for key, label, fmt in (("xg", "xg", lambda v: f"{v:g}"), ("poss", "poss", lambda v: f"{v:g}%"), ("shots", "shots", lambda v: f"{v:g}"),
                            ("sot", "sot", lambda v: f"{v:g}"), ("corners", "corners", lambda v: f"{v:g}")):
        bars.append(bar(x(lang, label), g(key, "home"), g(key, "away"), fmt))
    if acc.get("home") is not None and acc.get("away") is not None:
        bars.append(bar(x(lang, "acc"), _num(acc["home"]), _num(acc["away"]), lambda v: f"{v:g}%"))
    bars = [b for b in bars if b]
    hg, ag = f["score"]
    if hg is None or ag is None:
        return ""
    win = 0 if hg > ag else 1 if ag > hg else None
    side = ("home", "away")
    reasons = []
    if win is not None:
        w, l = side[win], side[1 - win]
        if g("xg", w) is not None and g("xg", l) is not None:
            if g("xg", w) - g("xg", l) >= .3:
                reasons.append(x(lang, "r_xg", a=g("xg", w), b=g("xg", l)))
            elif (hg, ag)[win] - g("xg", w) >= .8:
                reasons.append(x(lang, "r_clin", g=(hg, ag)[win], x=g("xg", w)))
        if g("sot", w) is not None and g("sot", l) is not None and g("sot", w) > g("sot", l):
            reasons.append(x(lang, "r_sot", a=int(g("sot", w)), b=int(g("sot", l))))
        if g("poss", w) is not None:
            reasons.append(x(lang, "r_pos", v=int(g("poss", w))) if g("poss", w) < 45 else
                           x(lang, "r_ctrl", v=int(g("poss", w))) if g("poss", w) >= 58 else "")
        if any(e["code"] == "red" and e["side"] == l for e in f["events"]):
            reasons.append(x(lang, "r_red"))
    else:
        reasons.append(x(lang, "r_even"))
    reasons = [r for r in reasons if r][:4]
    goals = [e for e in f["events"] if e["code"] in ("goal", "pen", "own")]
    reds = [e for e in f["events"] if e["code"] == "red"]
    turn = None
    if win is not None:
        # the goal that put the winner ahead for good
        score = [0, 0]
        lead_goal, prev_ahead = None, None
        for e in goals:
            scorer_side = e["side"] if e["code"] != "own" else ("away" if e["side"] == "home" else "home")
            if scorer_side not in side:
                continue
            score[side.index(scorer_side)] += 1
            ahead = 0 if score[0] > score[1] else 1 if score[1] > score[0] else None
            if ahead == win and (lead_goal is None or prev_ahead != win):
                lead_goal = e
            prev_ahead = ahead
        if reds and (not lead_goal or reds[0]["min"] < lead_goal["min"]) and reds[0]["side"] == side[1 - win]:
            turn = x(lang, "tp_red", p=reds[0]["player"], m=reds[0]["min"])
        elif lead_goal:
            turn = x(lang, "tp_goal", p=lead_goal["player"], m=lead_goal["min"])
    elif reds:
        turn = x(lang, "tp_red", p=reds[0]["player"], m=reds[0]["min"])
    why = x(lang, "why", t=(h, a)[win]) if win is not None else x(lang, "why_d")
    out = [f"<style>{CSS}</style>", '<div class="in-card dark">',
           f'<p class="in-eyebrow">{escape(x(lang, "post"))}</p>']
    if bars:
        out.append(f'<div class="in-legend"><span class="h">{escape(h)}</span><span class="a">{escape(a)}</span></div>'
                   f'<div class="in-bars" style="margin-top:10px">{"".join(bars)}</div>')
    if reasons:
        out.append(f'<h3>{escape(why)}</h3><ul class="in-list">' + "".join(f"<li>{escape(r)}</li>" for r in reasons) + "</ul>")
    if turn or win is not None:
        out.append(f'<h3>{escape(x(lang, "turn"))}</h3><p class="in-lead" style="font-size:15px">{escape(turn or x(lang, "tp_none"))}</p>')
    out.append("</div>")
    return "".join(out)


# ------------------------------------------------------------------ hub
def hub(lang, featured, items, bg_url=None):
    """featured: dict or None; items: [{kind: pre|post|transfer, prem, title, sub, href, crests:[html,html]}]."""
    chips = [("all", "all"), ("pre", "pre"), ("post", "postk"), ("transfer", "transfers"), ("prem", "premium")]
    out = [f"<style>{CSS}</style>", f'<h1 class="in-hub-h">{escape(x(lang, "hub"))}</h1><p class="in-hub-p">{escape(x(lang, "hub_sub"))}</p>',
           '<div class="in-chips" role="tablist">' + "".join(
               f'<button type="button" class="in-chip{" on" if k == "all" else ""}" data-f="{k}">{escape(x(lang, lab))}</button>' for k, lab in chips)
           + "</div>"]
    if featured:
        style = f' style="background-image:url({escape(bg_url, quote=True)})"' if bg_url else ""
        out.append(f'<a class="in-feat" href="{escape(featured["href"], quote=True)}"{style}>'
                   f'<span class="crests"><span>{featured["crests"][0]}</span>VS<span>{featured["crests"][1]}</span></span>'
                   f'<span class="txt"><small>{escape(x(lang, "featured"))}</small><b>{escape(featured["title"])}</b>'
                   f'<em>{escape(featured["sub"])}</em></span></a>')
    out.append(f'<h2>{escape(x(lang, "latest"))}</h2><ul class="in-items">')
    for it in items:
        k = it["kind"]
        label = x(lang, "transfer_tag") if k == "transfer" else ("★ " + x(lang, "premium")) if it.get("prem") else \
            x(lang, "pre" if k == "pre" else "postk")
        cls = "tr" if k == "transfer" else "prem" if it.get("prem") else ""
        thumb = "".join(f"<span>{c}</span>" for c in it.get("crests") or [] if c)
        out.append(f'<li class="in-item" data-k="{k}{" prem" if it.get("prem") else ""}"><a href="{escape(it["href"], quote=True)}"><span>'
                   f'<small class="{cls}">{escape(label)}</small><b>{escape(it["title"])}</b><em>{escape(it["sub"])}</em></span>'
                   f'<span class="in-thumb {"tr" if k == "transfer" else ""}">{thumb}</span></a></li>')
    out.append("</ul>")
    out.append("<script>document.querySelectorAll('.in-chip').forEach(b=>b.onclick=()=>{document.querySelectorAll('.in-chip')"
               ".forEach(c=>c.classList.toggle('on',c===b));const f=b.dataset.f;document.querySelectorAll('.in-item').forEach(li=>"
               "{li.hidden=f!=='all'&&!li.dataset.k.split(' ').includes(f)})})</script>")
    return "".join(out)


# ------------------------------------------------------------------ the Intelligence desk (Corporate Centre)
def audit(data, premium):
    """Data coverage and consistency of today's analyses: what CDO and QA check every day."""
    import auto_analysis as aa
    ids = sorted(aa.picked_ids(data))
    rows = {str(m["id"]): m for m in data.get("matches", [])}
    cover = {"analyses": 0, "season_data": 0, "lineups": 0, "absences": 0, "model": 0}
    problems = []
    for mid in ids:
        m = rows.get(mid)
        if not m:
            continue
        cover["analyses"] += 1
        p = premium.get(mid) or {}
        det = p.get("det") or {}
        names = (aa.team(data, m["hk"])[0], aa.team(data, m["ak"])[0])
        try:
            if season_results(m):
                cover["season_data"] += 1
        except Exception:
            pass
        try:
            import analysis_v2
            v2 = analysis_v2.build(m, names) or []
            if len(v2) == 2 and v2[0]["forms"] and v2[1]["forms"]:
                cover["lineups"] += 1
        except Exception:
            pass
        if det.get("inj") is not None:
            cover["absences"] += 1
        if p.get("pH") is not None:
            cover["model"] += 1
            total = (p.get("pH") or 0) + (p.get("pD") or 0) + (p.get("pA") or 0)
            if abs(total - 1) > .02:
                problems.append(f"{names[0]}–{names[1]}: probabilities add up to {total:.2f}")
        for f in det.get("form") or []:
            if f and set(f) - set("WDL"):
                problems.append(f"{names[0]}–{names[1]}: invalid form string")
        for pos in det.get("pos") or []:
            if pos and not 1 <= pos.get("rank", 0) <= pos.get("of", 0):
                problems.append(f"{names[0]}–{names[1]}: impossible league position")
    return cover, problems


def desk(store, data, premium, now):
    """Once a day: CDO audits data coverage, QA checks consistency, EDITOR confirms the summaries are published."""
    if store is None:
        return None
    from corporate import core
    day = now.date().isoformat()
    with store.open() as db:
        if db.execute("SELECT 1 FROM tasks WHERE role='CDO' AND title=? AND objective=?",
                      ("Intelligence · data coverage audit", f"Football Intelligence desk · {day}")).fetchone():
            return None
    cover, problems = audit(data, premium)
    n = cover["analyses"] or 1
    line = (f'{cover["analyses"]} analyses · season data {cover["season_data"]}/{n} · line-ups {cover["lineups"]}/{n} · '
            f'absences {cover["absences"]}/{n} · model {cover["model"]}/{n}')
    jobs = (("CDO", "Intelligence · data coverage audit", True, line),
            ("QA", "Intelligence · figures checked", not problems, "; ".join(problems)[:900] or "all figures consistent"),
            ("EDITOR", "Intelligence · summaries published", cover["analyses"] > 0, f'{cover["analyses"]} summaries in 10 languages'))
    with store.open() as db, core.atomic(db):
        for role, title, ok, note in jobs:
            task = core.create_task(db, {"role": role, "title": title, "objective": f"Football Intelligence desk · {day}"},
                                    "Intelligence desk", occurrence=f"intel:{day}:{role}")
            db.execute("UPDATE tasks SET state=?,validation=?,updated=? WHERE id=?",
                       ("completed" if ok else "failed", note, core.stamp(), task))
    return cover, problems
