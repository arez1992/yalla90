"""YALLA90 prediction track record: every prediction frozen before kick-off, settled with a verified final score,
kept for good (the prediction archive itself only keeps 60 days). Nothing in here is ever edited after it is written."""
import json
import os
from datetime import datetime, timedelta, timezone
from html import escape

import archive_policy
import model

_HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(_HERE, "langpacks", "track.json"), encoding="utf-8") as _f:
    STR = json.load(_f)

COLS = ("mid", "league", "kickoff", "hk", "ak", "home", "away", "free", "pH", "pD", "pA", "score", "o25", "btts",
        "tip_k", "tip_p", "hg", "ag", "added")
BUCKETS = ((.55, .60), (.60, .65), (.65, .70), (.70, .75), (.75, .80), (.80, .90), (.90, 1.01))


def strings(lang):
    return STR.get(lang) or STR["en"]


def ensure(c):
    c.execute("""CREATE TABLE IF NOT EXISTS track_record(mid TEXT PRIMARY KEY, league TEXT, kickoff TEXT, hk TEXT, ak TEXT,
                 home TEXT, away TEXT, free INTEGER, pH REAL, pD REAL, pA REAL, score TEXT, o25 REAL, btts REAL,
                 tip_k TEXT, tip_p REAL, hg INTEGER NOT NULL, ag INTEGER NOT NULL, added TEXT)""")
    c.execute("CREATE INDEX IF NOT EXISTS track_record_kickoff ON track_record(kickoff)")


def _score(v):
    if isinstance(v, (list, tuple)) and len(v) == 2:
        return f"{int(v[0])}-{int(v[1])}"
    if isinstance(v, str) and "-" in v:
        return v
    return None


def sync(c, archive, now):
    """Copy newly settled, pre-kick-off predictions from the archive. Backfilled ones (made after the fact) never count."""
    ensure(c)
    n = 0
    for mid, a in (archive or {}).items():
        if a.get("bf") or not archive_policy.eligible(a, now):
            continue
        if not all(isinstance(a.get(k), (int, float)) for k in ("pH", "pD", "pA")):
            continue
        tip = a.get("tip") or {}
        row = (str(mid), str(a.get("league")), a["kickoff"], str(a.get("hk")), str(a.get("ak")), a.get("home"), a.get("away"),
               1 if a.get("free") else 0, a["pH"], a["pD"], a["pA"], _score(a.get("score")), a.get("o25"), a.get("btts"),
               tip.get("k") if tip.get("k") in model.TIPS else None, tip.get("p"), int(a["hg"]), int(a["ag"]), now.isoformat())
        n += c.execute(f"INSERT OR IGNORE INTO track_record({','.join(COLS)}) VALUES({','.join('?' * len(COLS))})", row).rowcount
    if n:
        c.commit()
    return n


def _rate(h, n):
    return {"hits": h, "n": n, "pct": round(h * 100 / n) if n else None}


def evaluate(r):
    """What each market said and whether it came true. Markets the prediction did not carry are left out (never 0)."""
    hg, ag = r["hg"], r["ag"]
    out = {}
    pick = max(("H", r["pH"]), ("D", r["pD"]), ("A", r["pA"]), key=lambda x: x[1])[0]
    out["result"] = model.hit(pick, hg, ag)
    if r["tip_k"]:
        out["main"] = model.hit(r["tip_k"], hg, ag)
    if r["score"]:
        out["exact"] = r["score"] == f"{hg}-{ag}"
    if isinstance(r["o25"], (int, float)) and r["o25"] != .5:
        out["over25"] = (r["o25"] > .5) == (hg + ag > 2)
    if isinstance(r["btts"], (int, float)) and r["btts"] != .5:
        out["btts"] = (r["btts"] > .5) == (hg > 0 and ag > 0)
    return out


def stats(c, now, days=None):
    ensure(c)
    c_rows = c.execute(f"SELECT {','.join(COLS)} FROM track_record ORDER BY kickoff").fetchall()
    rows = [dict(zip(COLS, x)) for x in c_rows]
    if days:
        since = (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows = [r for r in rows if r["kickoff"] >= since]
    markets, leagues, tips, daily = {}, {}, {}, {}
    cal = [[0, 0, 0.0] for _ in BUCKETS]
    for r in rows:
        ev = evaluate(r)
        for k, v in ev.items():
            m = markets.setdefault(k, [0, 0]); m[0] += v; m[1] += 1
        if "main" in ev:
            lg = leagues.setdefault(r["league"], [0, 0]); lg[0] += ev["main"]; lg[1] += 1
            tp = tips.setdefault(r["tip_k"], [0, 0]); tp[0] += ev["main"]; tp[1] += 1
            d = daily.setdefault(r["kickoff"][:10], [0, 0]); d[0] += ev["main"]; d[1] += 1
            p = r["tip_p"]
            if isinstance(p, (int, float)):
                for i, (lo, hi) in enumerate(BUCKETS):
                    if lo <= p < hi:
                        cal[i][0] += ev["main"]; cal[i][1] += 1; cal[i][2] += p
    last = []
    for d in range(29, -1, -1):
        day = (now - timedelta(days=d)).strftime("%Y-%m-%d")
        h, n = daily.get(day, (0, 0))
        last.append({"day": day, **_rate(h, n)})
    return {
        "n": len(rows), "since": rows[0]["kickoff"][:10] if rows else None,
        "markets": {k: _rate(*v) for k, v in markets.items()},
        "leagues": sorted(({"league": k, **_rate(*v)} for k, v in leagues.items()), key=lambda x: -x["n"]),
        "tips": sorted(({"tip": k, **_rate(*v)} for k, v in tips.items()), key=lambda x: -x["n"]),
        "daily": last,
        "calibration": [{"lo": lo, "hi": min(hi, 1), "n": n, "said": round(s * 100 / n) if n else None,
                         "happened": round(h * 100 / n) if n else None} for (lo, hi), (h, n, s) in zip(BUCKETS, cal) if n],
        "recent": [dict(r, ev=evaluate(r)) for r in rows[-12:][::-1]],
    }


def tip_label(k, t, home="", away=""):
    if k == "H":
        return t["home_win"]
    if k == "A":
        return t["away_win"]
    return {"D": t["draw"], "1X": t["dc1x"], "X2": t["dcx2"]}.get(k) or \
        (t["over"] if k[0] == "O" else t["under"]).replace("{n}", f"{int(k[1:]) / 10:g}")


CSS = """
.tr{--tr-ok:#16a34a;--tr-no:#dc2626}
.tr .tr-sub{color:var(--mute);margin:-4px 0 14px;font-size:14.5px;line-height:1.6}
.tr .tr-seg{display:inline-flex;gap:4px;padding:4px;border-radius:999px;background:var(--sf2);border:1px solid var(--line);margin:0 0 14px}
.tr .tr-seg a{padding:7px 16px;border-radius:999px;font-weight:800;font-size:13.5px;color:var(--mute);text-decoration:none}
.tr .tr-seg a[aria-current=page]{background:var(--acc);color:light-dark(#fff,#0b120c)}
.tr .tr-hero{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:0 0 14px}
.tr .tr-k{background:var(--sf);border:1px solid var(--line);border-radius:18px;padding:14px 16px}
.tr .tr-k small{display:block;color:var(--mute);font-size:12.5px;font-weight:700}
.tr .tr-k b{display:block;font-size:30px;font-weight:900;letter-spacing:-.02em;margin-top:2px;font-variant-numeric:tabular-nums}
.tr .tr-k span{display:block;color:var(--mute);font-size:12px;margin-top:2px;font-variant-numeric:tabular-nums}
.tr .tr-k.main{background:linear-gradient(135deg,#0f2a1b,#16341f);border-color:#16341f;color:#fff}
.tr .tr-k.main small,.tr .tr-k.main span{color:#b9c9be}.tr .tr-k.main b{color:#c6ff3d}
.tr .tr-card{background:var(--sf);border:1px solid var(--line);border-radius:20px;padding:16px;margin:0 0 14px}
.tr .tr-card h2{margin:0 0 4px;font-size:17px}.tr .tr-card p{margin:0 0 12px;color:var(--mute);font-size:13.5px}
.tr .tr-row{display:grid;grid-template-columns:minmax(0,1fr) 110px 52px;align-items:center;gap:10px;padding:9px 0;border-bottom:1px solid var(--line)}
.tr .tr-row:last-child{border:0}.tr .tr-row b{display:block;font-weight:800;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tr bdi{unicode-bidi:isolate;direction:ltr;white-space:nowrap}
.tr .tr-row .l{min-width:0}.tr .tr-row small{display:block;color:var(--mute);font-weight:600;font-size:12px}
.tr .tr-bar{height:8px;border-radius:99px;background:var(--sf2);overflow:hidden}.tr .tr-bar i{display:block;height:100%;border-radius:99px;background:var(--acc)}
.tr .tr-row em{font-style:normal;font-weight:900;text-align:end;font-variant-numeric:tabular-nums}
.tr .tr-days{display:flex;align-items:flex-end;gap:3px;height:120px;direction:ltr;padding-top:8px}
.tr .tr-days div{flex:1;display:flex;flex-direction:column;justify-content:flex-end;height:100%;position:relative}
.tr .tr-days i{display:block;border-radius:4px 4px 0 0;background:var(--acc);min-height:2px}
.tr .tr-days i.e{background:var(--line);height:2px}
.tr .tr-ax{display:flex;justify-content:space-between;direction:ltr;color:var(--mute);font-size:11px;margin-top:6px;font-variant-numeric:tabular-nums}
.tr .tr-cal{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
.tr .tr-cal th,.tr .tr-cal td{padding:9px 6px;text-align:start;border-bottom:1px solid var(--line);font-size:14px}
.tr .tr-cal th{color:var(--mute);font-size:12px;font-weight:700}.tr .tr-cal td b{font-weight:900}
.tr .tr-m{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 10px;align-items:center;padding:11px 0;border-bottom:1px solid var(--line);color:inherit;text-decoration:none}
.tr .tr-m:last-child{border:0}.tr .tr-m .t{font-weight:800;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tr .tr-m .s{font-weight:900;font-variant-numeric:tabular-nums;direction:ltr}
.tr .tr-m small{color:var(--mute);font-size:12.5px}
.tr .tr-ok,.tr .tr-no{display:inline-grid;place-items:center;width:22px;height:22px;border-radius:50%;color:#fff;font-size:12px;font-weight:900}
.tr .tr-ok{background:var(--tr-ok)}.tr .tr-no{background:var(--tr-no)}
.tr .tr-note{font-size:12.5px;color:var(--mute);line-height:1.6;margin:4px 0 20px}
.tr .tr-empty{padding:28px 16px;text-align:center;color:var(--mute);background:var(--sf);border:1px dashed var(--line);border-radius:20px}
"""


def _pct(r):
    return "—" if not r or r.get("pct") is None else f'{r["pct"]}%'


def render(lang, st, data, base, period, team_name, league_name, match_path):
    """The page body. st is stats(); data is the public snapshot (names); base is this page's path."""
    t = strings(lang)
    seg = (f'<nav class="tr-seg"><a href="{base}"{" aria-current=page" if period == "all" else ""}>{escape(t["all_time"])}</a>'
           f'<a href="{base}?days=30"{" aria-current=page" if period == "30" else ""}>{escape(t["days30"])}</a></nav>')
    head = f'<p class="tr-sub">{escape(t["desc"])}</p>{seg}'
    if not st["n"]:
        return f'<div class="tr">{head}<div class="tr-empty">{escape(t["empty"])}</div><p class="tr-note">{escape(t["method"])}</p></div>'
    m = st["markets"]

    def kpi(key, cls=""):
        r = m.get(key)
        if not r:
            return ""
        return (f'<div class="tr-k {cls}"><small>{escape(t[key])}</small><b>{_pct(r)}</b>'
                f'<span>{r["hits"]}/{r["n"]}</span></div>')
    hero = ('<div class="tr-hero">' + kpi("main", "main") + kpi("result") + kpi("over25") + kpi("btts") + kpi("exact")
            + f'<div class="tr-k"><small>{escape(t["evaluated"])}</small><b>{st["n"]}</b>'
            + (f'<span>{escape(t["since"])} <bdi>{st["since"]}</bdi></span>' if st["since"] else "") + '</div></div>')

    def bars(items, label):
        out = ""
        for x in items:
            w = x["pct"] or 0
            out += (f'<div class="tr-row"><div class="l"><b>{escape(label(x))}</b><small>{x["n"]} {escape(t["matches"])}</small></div>'
                    f'<div class="tr-bar"><i style="width:{w}%"></i></div><em>{_pct(x)}</em></div>')
        return out
    leagues = bars(st["leagues"], lambda x: league_name(x["league"]))
    tips = bars(st["tips"], lambda x: tip_label(x["tip"], t))
    cols = "".join(
        f'<div title="{x["day"]}: {_pct(x)} ({x["hits"]}/{x["n"]})">'
        + (f'<i style="height:{max(4, x["pct"])}%"></i>' if x["n"] else '<i class="e"></i>') + '</div>' for x in st["daily"])
    days = (f'<div class="tr-card"><h2>{escape(t["last30"])}</h2><p>{escape(t["main"])} · %</p><div class="tr-days">{cols}</div>'
            f'<div class="tr-ax"><span>{st["daily"][0]["day"][5:]}</span><span>{st["daily"][-1]["day"][5:]}</span></div></div>')
    cal = ""
    if st["calibration"]:
        body = "".join(f'<tr><td><bdi>{round(x["lo"] * 100)}–{round(x["hi"] * 100)}%</bdi></td><td>{x["said"]}%</td>'
                       f'<td><b>{x["happened"]}%</b></td><td>{x["n"]}</td></tr>' for x in st["calibration"])
        cal = (f'<div class="tr-card"><h2>{escape(t["calib"])}</h2><p>{escape(t["calib_note"])}</p>'
               f'<table class="tr-cal"><thead><tr><th></th><th>{escape(t["said"])}</th><th>{escape(t["happened"])}</th>'
               f'<th>{escape(t["matches"])}</th></tr></thead><tbody>{body}</tbody></table></div>')
    rec = ""
    for r in st["recent"]:
        ok = r["ev"].get("main")
        icon = "" if ok is None else (f'<span class="tr-ok" title="{escape(t["hit"])}">✓</span>' if ok
                                      else f'<span class="tr-no" title="{escape(t["miss"])}">✕</span>')
        label = tip_label(r["tip_k"], t) if r["tip_k"] else "—"
        rec += (f'<a class="tr-m" href="{match_path(r["mid"])}"><span class="t">{escape(team_name(r["hk"], r["home"]))} – '
                f'{escape(team_name(r["ak"], r["away"]))}</span><span class="s">{r["hg"]}–{r["ag"]} {icon}</span>'
                f'<small>{escape(league_name(r["league"]))} · <bdi>{r["kickoff"][:10]}</bdi></small>'
                f'<small>{escape(t["pred"])}: {escape(label)}</small></a>')
    return (f'<div class="tr">{head}{hero}{days}'
            + (f'<div class="tr-card"><h2>{escape(t["by_market"])}</h2>{tips}</div>' if tips else "")
            + (f'<div class="tr-card"><h2>{escape(t["by_league"])}</h2>{leagues}</div>' if leagues else "")
            + cal + f'<div class="tr-card"><h2>{escape(t["recent"])}</h2>{rec}</div>'
            + f'<p class="tr-note">{escape(t["method"])}</p></div>')
