"""YALLA90 Telegram channel: automatic, one-way posts that bring fans to the website (English).

What is posted (all from the site's own published data; nothing invented, premium analysis stays on the site):
  morning digest   10:00 Baghdad  today's analysed matches, free ones marked, link to /analysis
  free analysis    ~3h before kick-off, each FREE analysis: card image, win probabilities, our pick, "read the full analysis"
  final result     each analysed match when it ends: card image with score and scorers, our pick ✅/❌, link to the review
  results digest   23:30 Baghdad  every prediction of the day that finished, ✅/❌ and the real hit rate, link to /latest
  weekly           Mon Awards · Tue Power Rankings · Fri Wonderkids share card at 15:00 Baghdad
Every post has a button to the matching page. At most MAX_PER_DAY posts a day; each post is sent once (tg_posts).

Turned on only when TELEGRAM_CHANNEL_POSTS=1, TELEGRAM_CHANNEL_BOT_TOKEN and TELEGRAM_CHANNEL_ID are set
(the token is set by the owner in Railway; it is never written in code or chat).
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from html import escape
from zoneinfo import ZoneInfo

BAGHDAD = ZoneInfo("Asia/Baghdad")
MAX_PER_DAY = 60
UTM = "utm_source=telegram&utm_medium=channel"
SCHEMA = "CREATE TABLE IF NOT EXISTS tg_posts(key TEXT PRIMARY KEY, sent TEXT NOT NULL, kind TEXT, message_id INTEGER)"
TIPS = {"H": "{h} to win", "D": "Draw", "A": "{a} to win", "1X": "{h} or draw", "X2": "{a} or draw", "BTTS": "Both teams to score"}
DONE_ST = {"FT", "AET", "PEN"}


def enabled():
    return (os.environ.get("TELEGRAM_CHANNEL_POSTS") == "1" and bool(os.environ.get("TELEGRAM_CHANNEL_BOT_TOKEN"))
            and bool(os.environ.get("TELEGRAM_CHANNEL_ID")))


def tip_text(k, h, a):
    if not k:
        return None
    if k in TIPS:
        return TIPS[k].format(h=h, a=a)
    if len(k) == 3 and k[0] in "OU" and k[1:].isdigit():
        return f'{"Over" if k[0] == "O" else "Under"} {k[1]}.{k[2]} goals'
    return None


def tip_hit(k, h, a):
    if h is None or a is None:
        return None
    rules = {"H": h > a, "D": h == a, "A": h < a, "1X": h >= a, "X2": h <= a, "BTTS": h > 0 and a > 0}
    if k in rules:
        return rules[k]
    if k and len(k) == 3 and k[0] in "OU" and k[1:].isdigit():
        line = int(k[1]) + int(k[2]) / 10
        return (h + a > line) if k[0] == "O" else (h + a < line)
    return None


def pct(x):
    return f"{round((x or 0) * 100)}%"


def url(origin, path):
    return origin + path + ("&" if "?" in path else "?") + UTM


# ---------------------------------------------------------------- Telegram API
def _call(method, payload):
    token = os.environ.get("TELEGRAM_CHANNEL_BOT_TOKEN", "")
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        out = json.loads(r.read().decode())
    if not out.get("ok"):
        raise RuntimeError(out.get("description") or "telegram error")
    return out["result"]


def _upload(fields, path):
    """sendPhoto with the card file attached (multipart), for cards drawn here rather than served by URL."""
    import uuid
    token = os.environ.get("TELEGRAM_CHANNEL_BOT_TOKEN", "")
    b = uuid.uuid4().hex
    body = b""
    for k, v in fields.items():
        v = json.dumps(v) if isinstance(v, dict) else str(v)
        body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    body += f'--{b}\r\nContent-Disposition: form-data; name="photo"; filename="card.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode()
    body += open(path, "rb").read() + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendPhoto", data=body, method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.loads(r.read().decode())
    if not out.get("ok"):
        raise RuntimeError(out.get("description") or "telegram error")
    return out["result"]


def send(post):
    """post: {"text", "button": (label, url), "photo": url, "photo_file": path}. Falls back to text when the image fails."""
    chat = os.environ.get("TELEGRAM_CHANNEL_ID", "")
    markup = {"inline_keyboard": [[{"text": post["button"][0], "url": post["button"][1]}]]} if post.get("button") else None
    base = {"chat_id": chat, "parse_mode": "HTML"}
    if markup:
        base["reply_markup"] = markup
    if post.get("photo_file"):
        try:
            return _upload(dict(base, caption=post["text"][:1024]), post["photo_file"])
        except Exception as e:
            print(f"telegram channel: card upload failed ({e}); sending text", file=sys.stderr)
    elif post.get("photo"):
        try:
            return _call("sendPhoto", dict(base, photo=post["photo"], caption=post["text"][:1024]))
        except Exception as e:
            print(f"telegram channel: photo failed ({e}); sending text", file=sys.stderr)
    return _call("sendMessage", dict(base, text=post["text"][:4096], disable_web_page_preview=True))


# ---------------------------------------------------------------- posts
def names(data, m):
    import auto_analysis
    return auto_analysis.team(data, m["hk"])[0], auto_analysis.team(data, m["ak"])[0]


_names = names


def _league(data, m):
    return ((data.get("leagues") or {}).get(str(m.get("league"))) or {}).get("name") or ""


def _time(iso):
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return d.strftime("%H:%M GMT")
    except Exception:
        return ""


def _big(data, m):
    try:
        import tiers
        return tiers.match(data, m) == 1
    except Exception:
        return False


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def premium_teasers(data, now, origin):
    """Big Premium analyses 1–4 h before kick-off: a teaser only (the pick and probabilities stay on the site)."""
    import auto_analysis
    free, picked = auto_analysis.free_ids(data), auto_analysis.picked_ids(data)
    lo, hi = _iso(now + timedelta(hours=1)), _iso(now + timedelta(hours=4))
    out = []
    for m in data.get("matches", []):
        ident = str(m["id"])
        if ident in free or ident not in picked or not (lo <= m["kickoff"] <= hi) or not _big(data, m):
            continue
        h, a = _names(data, m)
        lines = [f"⭐ <b>PREMIUM ANALYSIS</b> · {escape(_league(data, m))}", f"<b>{escape(h)} vs {escape(a)}</b>",
                 f"🕒 Kick-off {_time(m['kickoff'])}", "",
                 "Our win probabilities, the pick, expected goals and the key players for this big match are ready for Premium members. 🔒"]
        out.append({"key": f"prem:{ident}", "kind": "premium", "text": "\n".join(lines),
                    "photo": f"{origin}/share/{ident}.png?lang=en",
                    "button": ("⭐ Unlock the analysis", url(origin, f"/analysis/match/{ident}"))})
    return out


def _lineups(record):
    """[(team id, team name, formation, coach, [11 names])] from the API-Football fixture record."""
    out = []
    for l in (record or {}).get("lineups") or []:
        xi = [(p.get("player") or {}).get("name") for p in l.get("startXI") or []]
        xi = [n for n in xi if n]
        if len(xi) >= 11:
            out.append((str((l.get("team") or {}).get("id")), (l.get("team") or {}).get("name") or "", l.get("formation") or "",
                        (l.get("coach") or {}).get("name") or "", xi[:11]))
    return out


def lineups(data, now, origin, record=None):
    """Confirmed line-ups of big matches (published about an hour before kick-off)."""
    if not record:
        return []
    import auto_analysis
    picked = auto_analysis.picked_ids(data)
    lo, hi = _iso(now), _iso(now + timedelta(minutes=80))
    out = []
    for m in data.get("matches", []):
        ident = str(m["id"])
        if not (lo <= m["kickoff"] <= hi) or not _big(data, m):
            continue
        teams = _lineups(record(ident))
        if len(teams) != 2:
            continue
        h, a = _names(data, m)
        lines = [f"📋 <b>CONFIRMED LINE-UPS</b> · {escape(_league(data, m))}", f"<b>{escape(h)} vs {escape(a)}</b> · {_time(m['kickoff'])}"]
        for _, name, formation, coach, xi in teams:
            lines += ["", f"<b>{escape(name)}</b>" + (f" ({escape(formation)})" if formation else ""), escape(", ".join(xi))]
            if coach:
                lines.append(f"Coach: {escape(coach)}")
        path = f"/analysis/match/{ident}" if ident in picked else f"/match/{ident}"
        league = f"{_league(data, m)} · {_time(m['kickoff'])}"
        out.append({"key": f"xi:{ident}", "kind": "lineups", "text": "\n".join(lines),
                    "card": lambda cache, m=m, teams=teams, league=league: __import__("sharecards").lineups_card(data, m, teams, league, cache),
                    "button": ("📊 Match centre", url(origin, path))})
    return out


def kickoffs(data, now, origin, record=None):
    """Big matches as they kick off, with the venue, and a link to follow them live."""
    import auto_analysis
    picked = auto_analysis.picked_ids(data)
    lo, hi = _iso(now - timedelta(minutes=15)), _iso(now)
    out = []
    for m in data.get("matches", []) + data.get("past", []):
        ident = str(m.get("id", ""))
        if not (lo <= m.get("kickoff", "") <= hi) or not _big(data, m):
            continue
        h, a = _names(data, m)
        fx = ((record(ident) if record else None) or {}).get("fixture") or {}
        venue = " · ".join(x for x in ((fx.get("venue") or {}).get("name"), (fx.get("venue") or {}).get("city")) if x)
        lines = [f"🟢 <b>KICK-OFF</b> · {escape(_league(data, m))}", f"<b>{escape(h)} vs {escape(a)}</b>"]
        if venue:
            lines.append(f"🏟 {escape(venue)}")
        if fx.get("referee"):
            lines.append(f"🧑‍⚖️ {escape(fx['referee'])}")
        lines += ["", "Live score, events and statistics on YALLA90 👇"]
        path = f"/analysis/match/{ident}" if ident in picked else f"/match/{ident}"
        out.append({"key": f"ko:{ident}", "kind": "kickoff", "text": "\n".join(lines),
                    "card": lambda cache, m=m, lg=_league(data, m), v=venue: __import__("sharecards").kickoff_card(data, m, lg, v, cache),
                    "button": ("🔴 Follow live", url(origin, path))})
    return out


def news_reports(data, now, origin, reports=None):
    """Published match reports of big matches (skipped when the full-time post already went out)."""
    import news
    out = []
    recent = _iso(now - timedelta(hours=30))
    for f in (reports() if reports else []):
        if f.get("kickoff", "") < recent:
            continue
        m = {"hk": f["home"]["id"], "ak": f["away"]["id"], "league": (f.get("league") or {}).get("id")}
        if not _big(data, m):
            continue
        try:
            lead = next((t for k, t in news.story_parts(f, "en") if k == "lead"), "")
            title = news.headline(f, "en")
        except Exception:
            continue
        lines = [f"📰 <b>MATCH REPORT</b> · {escape((f.get('league') or {}).get('name') or '')}", f"<b>{escape(title)}</b>"]
        if lead:
            lines += ["", escape(lead[:600])]
        out.append({"key": f"news:{f['fixture']}", "skip_if": f"ft:{f['fixture']}", "kind": "news", "text": "\n".join(lines),
                    "photo": f"{origin}/share/analysis/{f['fixture']}.png?lang=en",
                    "button": ("📰 Read the report", url(origin, news.path("en", f)))})
    return out


def weekly_record(data, now, origin):
    """Sunday 22:30: the real hit rate of the last 7 days."""
    local = now.astimezone(BAGHDAD)
    if local.weekday() != 6 or (local.hour, local.minute) < (22, 30):
        return None
    since = _iso(now - timedelta(days=7))
    n = hits = 0
    for m in _finished(now, days=8):
        if m["kickoff"] < since:
            continue
        hit = tip_hit((m.get("tip") or {}).get("k"), m["hg"], m["ag"])
        if hit is not None:
            n += 1
            hits += hit
    if n < 5:
        return None
    text = ("📈 <b>OUR WEEK IN NUMBERS</b>", "",
            f"🎯 <b>{hits}/{n} predictions correct ({round(hits * 100 / n)}%)</b> in the last 7 days.",
            "Every pick is published before kick-off and checked against the official result — wins and misses.")
    return {"key": f"record:{local.strftime('%G-W%V')}", "kind": "record", "text": "\n".join(text),
            "card": lambda cache: __import__("sharecards").number_card("OUR WEEK IN NUMBERS", f"{round(hits * 100 / n)}%",
                                                                       f"{hits} of {n} predictions correct", "Last 7 days", cache),
            "button": ("✅ See every result", url(origin, "/latest"))}


def weekly_fans(now, origin, top=None):
    """Sunday 21:00: the week's top 3 fan predictors (public profile names only)."""
    local = now.astimezone(BAGHDAD)
    if local.weekday() != 6 or local.hour < 21 or not top:
        return None
    rows = [r for r in (top() or []) if r.get("name")][:3]
    if len(rows) < 3:
        return None
    medals = ("🥇", "🥈", "🥉")
    lines = ["🏆 <b>FAN LEADERBOARD · THIS WEEK</b>", ""]
    lines += [f"{medals[i]} <b>{escape(r['name'])}</b> — {r['points']} pts" for i, r in enumerate(rows)]
    lines += ["", "Predict the scores, climb the table and win Premium days. The week resets on Monday 👇"]
    return {"key": f"fans:{local.strftime('%G-W%V')}", "kind": "fans", "text": "\n".join(lines),
            "card": lambda cache: __import__("sharecards").fans_card(rows, "This week's top predictors", cache),
            "button": ("🏆 Leaderboard", url(origin, "/leaderboard"))}


def morning_digest(data, now, origin):
    import auto_analysis, tiers
    today = now.strftime("%Y-%m-%d")
    ids = auto_analysis.daily_picks(data).get(today) or []
    rows = {str(m["id"]): m for m in data.get("matches", [])}
    free = auto_analysis.free_ids(data)
    ms = sorted((rows[i] for i in ids if i in rows), key=lambda m: m["kickoff"])
    if not ms:
        return None
    lines = ["⚽ <b>TODAY ON YALLA90</b>", f"{now.strftime('%A %d %B')} · {len(ms)} match {'analysis' if len(ms) == 1 else 'analyses'}", ""]
    for m in ms:
        h, a = _names(data, m)
        tag = "🆓" if str(m["id"]) in free else "⭐"
        fire = "🔥 " if tiers.match(data, m) == 1 else ""
        lines.append(f"{tag} {_time(m['kickoff'])} · {fire}<b>{escape(h)} – {escape(a)}</b>")
    lines += ["", "🆓 free analysis · ⭐ Premium", "Win probabilities, form, key players and our pick for every match 👇"]
    rows = [{"hk": m["hk"], "ak": m["ak"], "mid": _time(m["kickoff"]).replace(" GMT", ""),
             "tag": "FREE" if str(m["id"]) in free else "PREMIUM"} for m in ms]
    sub = f"{now.strftime('%A %d %B')} · kick-off times GMT"
    return {"key": f"digest:{today}", "kind": "digest", "text": "\n".join(lines),
            "card": lambda cache: __import__("sharecards").match_list_card(data, "TODAY'S ANALYSES", sub, rows,
                                                                            "Free analyses and fan predictions every day", cache),
            "button": ("📊 Open today's analyses", url(origin, "/analysis"))}


def free_analyses(data, now, origin):
    """FREE analyses whose kick-off is 1–4 hours away."""
    import auto_analysis
    free = auto_analysis.free_ids(data)
    lo = (now + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    hi = (now + timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = []
    for m in data.get("matches", []):
        ident = str(m["id"])
        if ident not in free or not (lo <= m["kickoff"] <= hi):
            continue
        h, a = _names(data, m)
        lines = [f"🔥 <b>FREE ANALYSIS</b> · {escape(_league(data, m))}", f"<b>{escape(h)} vs {escape(a)}</b>",
                 f"🕒 Kick-off {_time(m['kickoff'])}"]
        if m.get("pH") is not None:
            lines.append(f"📊 {escape(h)} {pct(m['pH'])} · Draw {pct(m['pD'])} · {escape(a)} {pct(m['pA'])}")
        tip = tip_text((m.get("tip") or {}).get("k"), h, a)
        if tip:
            lines.append(f"🎯 Our pick: <b>{escape(tip)}</b>")
        lines += ["", "Form, expected goals, key players and line-ups in the full analysis 👇"]
        out.append({"key": f"free:{ident}", "kind": "free", "text": "\n".join(lines),
                    "photo": f"{origin}/share/analysis/{ident}.png?lang=en",
                    "button": ("📈 Read the full analysis", url(origin, f"/analysis/match/{ident}"))})
    return out


def _finished(now, days=1.5):
    """Predictions finished recently (the same archive the site's results list uses)."""
    import archive_policy, predict, sources
    evidence = archive_policy.live_evidence(sources.LIVE_FILE)
    recent = (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = []
    for mid, a in predict.load_archive().items():
        if a["kickoff"] >= recent and a.get("hg") is not None and archive_policy.eligible(a, now, evidence.get(mid)):
            out.append(dict(a, id=mid))
    return out


def final_results(data, now, origin, report=None):
    """Each analysed match once it has a final score. It waits (up to 3 h after kick-off) for the published match report,
    so the card and the text carry every scorer; report(fixture) returns those facts or None."""
    import auto_analysis
    picked = auto_analysis.picked_ids(data)
    fresh = (now - timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%SZ")   # live results only, no backlog
    out = []
    for m in _finished(now):
        ident = str(m["id"])
        if ident not in picked or m["kickoff"] < fresh:
            continue
        facts = report(ident) if report else None
        late = m["kickoff"] < (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
        if report and not facts and not late:
            continue
        h, a = _names(data, m)
        lines = [f"🏁 <b>FULL TIME</b> · {escape(_league(data, m))}", f"<b>{escape(h)} {m['hg']}–{m['ag']} {escape(a)}</b>"]
        goals = {}
        for e in (facts or {}).get("events") or []:
            if e.get("code") in ("goal", "pen", "own"):
                mark = f'{e["min"]}\'' + (" pen" if e["code"] == "pen" else " og" if e["code"] == "own" else "")
                goals.setdefault(e.get("player") or "?", []).append(mark)
        if goals:
            lines.append("⚽ " + escape(" · ".join(f'{p} {", ".join(v)}' for p, v in goals.items()), quote=False))
        k = (m.get("tip") or {}).get("k")
        tip, hit = tip_text(k, h, a), tip_hit(k, m["hg"], m["ag"])
        if tip and hit is not None:
            lines.append(f"🎯 YALLA90 pick: {escape(tip)} {'✅' if hit else '❌'}")
        lines += ["", "Scorers, statistics and the match review 👇"]
        out.append({"key": f"ft:{ident}", "kind": "result", "text": "\n".join(lines),
                    "photo": f"{origin}/share/ft/{ident}.png?v=1",
                    "button": ("📰 Match review", url(origin, f"/analysis/review/{ident}"))})
    return out


def results_digest(data, now, origin):
    """Every prediction that finished on this Baghdad day, with the real hit rate."""
    local = now.astimezone(BAGHDAD)
    start = datetime(local.year, local.month, local.day, tzinfo=BAGHDAD).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = [m for m in _finished(now) if m["kickoff"] >= start and (m.get("tip") or {}).get("k")]
    if not rows:
        return None
    rows.sort(key=lambda m: m["kickoff"])
    lines, hits, counted, card_rows = [f"📋 <b>PREDICTION RESULTS</b> · {local.strftime('%d %B')}", ""], 0, 0, []
    for m in rows[:25]:
        h, a = _names(data, m)
        hit = tip_hit(m["tip"]["k"], m["hg"], m["ag"])
        if hit is None:
            continue
        counted += 1
        hits += hit
        lines.append(f"{'✅' if hit else '❌'} {escape(h)} {m['hg']}–{m['ag']} {escape(a)}")
        card_rows.append({"hk": m["hk"], "ak": m["ak"], "mid": f"{m['hg']}–{m['ag']}", "hit": bool(hit)})
    if not counted:
        return None
    if len(rows) > 25:
        lines.append(f"… and {len(rows) - 25} more on the site")
    lines += ["", f"🎯 <b>{hits}/{counted} correct ({round(hits * 100 / counted)}%)</b>",
              "Every pick is published before kick-off and checked against the official result."]
    summary = f"{hits}/{counted} CORRECT · {round(hits * 100 / counted)}%"
    sub = local.strftime("%A %d %B") + ("" if len(card_rows) <= 12 else f" · first 12 of {len(card_rows)}")
    return {"key": f"results:{local.strftime('%Y-%m-%d')}", "kind": "results", "text": "\n".join(lines),
            "card": lambda cache: __import__("sharecards").match_list_card(data, "PREDICTION RESULTS", sub, card_rows,
                                                                            "Every pick checked against the official result", cache, summary),
            "button": ("✅ All results", url(origin, "/latest"))}


WEEKLY = {0: ("awards", "🏆 <b>TEAM OF THE WEEK</b>\nThe best XI, Player and Coach of the Week — chosen from real match ratings.",
              "🏆 See the Awards", "/awards"),
          1: ("power", "⚡ <b>GLOBAL POWER RANKINGS</b>\nThe strongest clubs in the world this week, rated by the YALLA90 Power Index.",
              "⚡ Full Top 100", "/power-rankings"),
          4: ("wonderkids", "⭐ <b>WONDERKIDS</b>\nThe best young talents (16–23), ranked by the YALLA90 Talent Index.",
              "⭐ See all young talents", "/wonderkids")}


def weekly(now, origin):
    local = now.astimezone(BAGHDAD)
    if local.weekday() not in WEEKLY or local.hour < 15:
        return None
    kind, text, label, path = WEEKLY[local.weekday()]
    return {"key": f"{kind}:{local.strftime('%G-W%V')}", "kind": kind, "text": text + "\n\nNew every week 👇",
            "photo": f"{origin}/share/pillar/{kind}.png?lang=en&f=post", "button": (label, url(origin, path))}


PRIZE = "🏆 Top Fan Predictors win free YALLA90 Premium!"
CTA = {"free": "🎯 Fan Predictions: predict the exact score before kick-off\n💬 Live Discussion opens on the match page",
       "premium": "🎯 Post your Fan Prediction before kick-off and climb the leaderboard",
       "digest": "🎯 Fan Predictions on every match today · 💬 Live Discussion with fans worldwide",
       "lineups": "🎯 Last chance for your Fan Prediction · 💬 Live Discussion is open",
       "kickoff": "💬 Join the Live Discussion now — talk the match with fans in 20 languages",
       "result": "💬 Talk about the result in the Live Discussion · 🎯 Fan Predictions for the next match",
       "news": "💬 Live Discussion and 🎯 Fan Predictions on every match at YALLA90",
       "results": "🎯 Think you can beat us? Make your Fan Predictions and climb the leaderboard",
       "record": "🎯 Think you can beat us? Make your Fan Predictions and climb the leaderboard",
       "fans": "🎯 The Fan Predictions table resets every Monday · 💬 Live Discussion on every match"}
CTA_DEFAULT = "🎯 Fan Predictions · 💬 Live Discussion on every match"


def with_link(post):
    """Every post also carries the community call (Fan Predictions, Live Discussion) and the website link as visible text."""
    if not post.get("button"):
        return post
    post["text"] = post["text"] + "\n\n" + CTA.get(post.get("kind"), CTA_DEFAULT) + "\n" + PRIZE
    full = post["button"][1]
    shown = full.split("?")[0].replace("https://", "").replace("http://", "").rstrip("/")
    tags = "#YALLA90 #Football #Predictions"
    post["text"] = f'{post["text"]}\n\n🔗 <a href="{escape(full, quote=True)}">{escape(shown)}</a>\n{tags}'
    return post


def due(data, now, origin, report=None, record=None, reports=None, top=None):
    local = now.astimezone(BAGHDAD)
    posts = []
    if local.hour >= 10:
        posts.append(morning_digest(data, now, origin))
    posts += free_analyses(data, now, origin)
    posts += premium_teasers(data, now, origin)
    posts += lineups(data, now, origin, record)
    posts += kickoffs(data, now, origin, record)
    posts += final_results(data, now, origin, report)
    posts += news_reports(data, now, origin, reports)
    if local.hour == 23 and local.minute >= 30:
        posts.append(results_digest(data, now, origin))
    posts.append(weekly(now, origin))
    posts.append(weekly_fans(now, origin, top))
    posts.append(weekly_record(data, now, origin))
    return [with_link(p) for p in posts if p]


def tick(c, data, now, origin, cache=None):
    """Send what is due and not sent yet (at most MAX_PER_DAY a day). Returns the number sent."""
    if not enabled() or not data:
        return 0
    c.execute(SCHEMA)
    day = now.strftime("%Y-%m-%d")
    sent_today = c.execute("SELECT COUNT(*) FROM tg_posts WHERE substr(sent,1,10)=?", (day,)).fetchone()[0]
    n = 0
    def report(fixture):
        try:
            import news
            return news.report(c, fixture)
        except Exception:
            return None

    def record(fixture):
        try:
            import intel
            return intel.record(fixture)
        except Exception:
            return None

    def reports():
        try:
            import news
            return news.reports(c, limit=40)
        except Exception:
            return []

    def top():
        try:
            import championships, community
            return community.rankings(c, championships.window_start(now, "week"), {"id": None, "created": None}, "week")[:10]
        except Exception:
            return []

    for post in due(data, now, origin, report, record, reports, top):
        if sent_today + n >= MAX_PER_DAY:
            break
        if c.execute("SELECT 1 FROM tg_posts WHERE key=?", (post["key"],)).fetchone():
            continue
        if post.get("skip_if") and c.execute("SELECT 1 FROM tg_posts WHERE key=?", (post["skip_if"],)).fetchone():
            continue
        if post.get("card") and cache:
            try:
                post["photo_file"] = str(post["card"](cache))
            except Exception as e:
                print(f"telegram channel: card for {post['key']} failed: {e}", file=sys.stderr)
        try:
            res = send(post)
        except Exception as e:
            print(f"telegram channel: {post['key']} not sent: {e}", file=sys.stderr)
            continue
        c.execute("INSERT OR IGNORE INTO tg_posts(key,sent,kind,message_id) VALUES(?,?,?,?)",
                  (post["key"], now.strftime("%Y-%m-%dT%H:%M:%SZ"), post["kind"], (res or {}).get("message_id")))
        c.commit()
        n += 1
    return n
