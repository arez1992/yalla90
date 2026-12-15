"""Home-page search: players, clubs and leagues -> straight to their YALLA90 page (which carries the internal links).

Only pages that exist are returned (player pages from the tracked index, club pages from the site data, league pages
for leagues we cover). The index is rebuilt at most every 10 minutes and lives in memory (no extra database or API call).
What people search for is counted (normalised text, no user data) so the managers can see demand and content gaps."""
import re
import time
import unicodedata

_IDX = {"at": 0.0, "key": None, "rows": []}
MAX_PER_TYPE = 5


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).casefold()
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s)).strip()


def _build(data):
    import club_pages
    rows = []
    leagues = data.get("leagues") or {}
    for lid, m in leagues.items():
        if m.get("name"):
            rows.append(("league", str(lid), m["name"], m.get("country") or "", m.get("logo")))
    for tid, row in (data.get("teams") or {}).items():
        if not str(tid).isdigit() or not row or not row[0]:
            continue
        lid = None
        try:
            lid = club_pages.team_league(data, str(tid))[0]
        except Exception:
            pass
        rows.append(("team", str(tid), row[0], (leagues.get(str(lid)) or {}).get("name") or "", row[4] if len(row) > 4 else None))
    players, _ = club_pages.index()
    for p in players.values():
        if p.get("name") and p.get("apps"):
            rows.append(("player", str(p["id"]), p["name"], p.get("team_name") or "", str(p.get("team") or "")))
    return [(k, i, n, sub, extra, norm(n), norm(n + " " + sub)) for k, i, n, sub, extra in rows]


def index(data):
    key = (data.get("generated"), len(data.get("teams") or {}))
    if _IDX["key"] != key or time.time() - _IDX["at"] > 600:
        _IDX.update(rows=_build(data), key=key, at=time.time())
    return _IDX["rows"]


def search(data, q, lang, live=None):
    import club_pages, league_seo
    qn = norm(q)
    if len(qn) < 2:
        return {"players": [], "teams": [], "leagues": []}
    words = qn.split()
    scored = []
    for kind, ident, name, sub, extra, nn, full in index(data):
        if not all(w in full for w in words):
            continue
        score = 0 if nn == qn else 1 if nn.startswith(qn) else 2 if any(t.startswith(words[0]) for t in nn.split()) else 3
        scored.append((score, len(name), kind, ident, name, sub, extra))
    scored.sort()
    out = {"players": [], "teams": [], "leagues": []}
    playing = _playing(data, lang, live) if any(k == "team" for _, _, k, *_ in scored[:60]) else {}
    crest = "https://media.api-sports.io/football/teams/%s.png"
    for _, _, kind, ident, name, sub, extra in scored:
        bucket = out[kind + "s"]
        if len(bucket) >= MAX_PER_TYPE:
            continue
        if kind == "player":
            bucket.append({"name": name, "sub": sub, "href": club_pages.player_path(lang, ident, name),
                           "img": crest % extra if extra.isdigit() else None})
        elif kind == "team":
            row = {"name": name, "sub": sub, "href": club_pages.team_path(lang, ident, name), "img": extra or crest % ident}
            if ident in playing:
                row["live"] = playing[ident]
            bucket.append(row)
        else:
            try:
                href = league_seo.path(lang, ident)
            except Exception:
                continue
            bucket.append({"name": name, "sub": sub, "href": href, "img": extra})
    return out



def _playing(data, lang, live=None):
    """Club id -> its match in play right now (score + minute + link), from the local live cache."""
    import club_pages, seo
    live = club_pages._load_live() if live is None else live
    names = data.get("teams") or {}
    nm = lambda k: (names.get(str(k)) or [str(k)])[0]
    out = {}
    for m in data.get("matches") or []:
        v = club_pages.live_of(live, m.get("id"))
        if not v:
            continue
        row = {"h": nm(m["hk"]), "a": nm(m["ak"]), "hg": v["hg"], "ag": v["ag"], "min": club_pages.minute(v),
               "href": seo.path(lang, str(m["id"]))}
        out[str(m["hk"])] = out[str(m["ak"])] = row
    return out


def log(c, q, n, pick=None):
    import metrics
    qn = norm(q)[:40]
    if len(qn) < 2:
        return
    metrics.bump(c, "search_q", qn)
    if not n:
        metrics.bump(c, "search_none", qn)
    if pick in ("player", "team", "league", "live"):
        metrics.bump(c, "search_pick", pick)


def stats(c, since):
    def top(kind, n=15):
        try:
            return [(r[0], r[1]) for r in c.execute("SELECT key, SUM(n) FROM metric_counts WHERE kind=? AND day>=? GROUP BY key ORDER BY 2 DESC LIMIT ?",
                                                    (kind, since, n)).fetchall()]
        except Exception:
            return []
    picks = dict(top("search_pick", 5))
    total = sum(n for _, n in top("search_q", 100000))
    return {"top": top("search_q"), "none": top("search_none", 10), "picks": picks, "total": total}


L = {  # placeholder, players, clubs, leagues, no results
    "en": ("Search players, clubs or leagues", "Players", "Clubs", "Leagues", "No results"),
    "ku": ("گەڕان بۆ یاریزان، یانە یان خول", "یاریزانان", "یانەکان", "خولەکان", "هیچ ئەنجامێک نییە"),
    "ar": ("ابحث عن لاعب أو نادٍ أو دوري", "اللاعبون", "الأندية", "الدوريات", "لا توجد نتائج"),
    "es": ("Busca jugadores, clubes o ligas", "Jugadores", "Clubes", "Ligas", "Sin resultados"),
    "pt": ("Pesquise jogadores, clubes ou ligas", "Jogadores", "Clubes", "Ligas", "Sem resultados"),
    "fr": ("Rechercher joueurs, clubs ou championnats", "Joueurs", "Clubs", "Championnats", "Aucun résultat"),
    "tr": ("Oyuncu, kulüp veya lig ara", "Oyuncular", "Kulüpler", "Ligler", "Sonuç yok"),
    "fa": ("جستجوی بازیکن، باشگاه یا لیگ", "بازیکنان", "باشگاه‌ها", "لیگ‌ها", "نتیجه‌ای نیست"),
    "id": ("Cari pemain, klub, atau liga", "Pemain", "Klub", "Liga", "Tidak ada hasil"),
    "hi": ("खिलाड़ी, क्लब या लीग खोजें", "खिलाड़ी", "क्लब", "लीग", "कोई परिणाम नहीं"),
    "de": ("Spieler, Vereine oder Ligen suchen", "Spieler", "Vereine", "Ligen", "Keine Ergebnisse"),
    "it": ("Cerca giocatori, club o campionati", "Giocatori", "Club", "Campionati", "Nessun risultato"),
    "nl": ("Zoek spelers, clubs of competities", "Spelers", "Clubs", "Competities", "Geen resultaten"),
    "ja": ("選手・クラブ・リーグを検索", "選手", "クラブ", "リーグ", "結果がありません"),
    "ko": ("선수, 클럽, 리그 검색", "선수", "클럽", "리그", "결과 없음"),
    "pl": ("Szukaj piłkarzy, klubów lub lig", "Piłkarze", "Kluby", "Ligi", "Brak wyników"),
    "sv": ("Sök spelare, klubbar eller ligor", "Spelare", "Klubbar", "Ligor", "Inga resultat"),
    "no": ("Søk etter spillere, klubber eller ligaer", "Spillere", "Klubber", "Ligaer", "Ingen resultater"),
    "vi": ("Tìm cầu thủ, câu lạc bộ hoặc giải đấu", "Cầu thủ", "Câu lạc bộ", "Giải đấu", "Không có kết quả"),
    "th": ("ค้นหานักเตะ สโมสร หรือลีก", "นักเตะ", "สโมสร", "ลีก", "ไม่พบผลลัพธ์"),
}
