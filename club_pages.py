"""Team and player pages: one page per club and per player, in the site's 10 languages.

Everything is real API-Football data already collected for YALLA90: the competition's season results, the schedule,
our News reports and Transfer stories, and the player statistics of the matches we track. A section without data is
left out; nothing is estimated."""
import json
import sqlite3
import threading
import time
import zlib
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
from html import escape
from pathlib import Path

import news

L = {
 "en": ("{t} – fixtures, results, form and players", "{p} – stats, goals and assists", "Next match", "Upcoming fixtures", "Latest results",
        "Form (last 10)", "League table", "Key players", "Match reports", "Transfers", "Position", "Points", "Played", "Wins", "Draws",
        "Losses", "Goals", "Conceded", "Home", "Away", "Analysis", "Report", "Apps", "Minutes", "Assists", "Shots", "On target",
        "Key passes", "Avg rating", "Cards", "Top scorers", "Top assists", "Squad stats from the matches YALLA90 tracks this season.",
        "Goalkeeper", "Defender", "Midfielder", "Forward", "Teams", "Players", "Recent matches", "Clubs", "Season form and fixtures of {t}."),
 "ku": ("{t} – یارییەکان، ئەنجامەکان، فۆڕم و یاریزانان", "{p} – ئامار، گۆڵ و ئەسیست", "یاریی داهاتوو", "یارییە داهاتووەکان", "دوایین ئەنجامەکان",
        "فۆڕم (دوایین ١٠)", "خشتەی خول", "یاریزانە کاریگەرەکان", "ڕاپۆرتی یارییەکان", "گواستنەوەکان", "پلە", "خاڵ", "یاری", "بردنەوە", "یەکسان",
        "دۆڕان", "گۆڵ", "گۆڵی لێکراو", "ماڵەوە", "دەرەوە", "شیکاری", "ڕاپۆرت", "بەشداری", "خولەک", "ئەسیست", "شوت", "بۆ ناو گۆڵ",
        "پاسی کلیلی", "تێکڕای نمرە", "کارت", "باشترین گۆڵکاران", "زۆرترین ئەسیست", "ئاماری یاریزانان لەو یاریانەی YALLA90 ئەم وەرزە چاودێری دەکات.",
        "گۆڵپارێز", "بەرگریکار", "هێڵی ناوەڕاست", "هێرشبەر", "تیمەکان", "یاریزانان", "دوایین یارییەکان", "یانەکان", "فۆڕم و یارییەکانی {t} لەم وەرزەدا."),
 "ar": ("{t} – المباريات والنتائج والمستوى واللاعبون", "{p} – الإحصائيات والأهداف والتمريرات الحاسمة", "المباراة القادمة", "المباريات القادمة", "آخر النتائج",
        "المستوى (آخر 10)", "جدول الترتيب", "اللاعبون المؤثرون", "تقارير المباريات", "الانتقالات", "المركز", "النقاط", "لعب", "فوز", "تعادل",
        "خسارة", "أهداف", "استقبل", "على أرضه", "خارج أرضه", "تحليل", "تقرير", "مشاركات", "دقائق", "تمريرات حاسمة", "تسديدات", "على المرمى",
        "تمريرات مفتاحية", "متوسط التقييم", "بطاقات", "الهدافون", "صناع الأهداف", "إحصائيات اللاعبين من المباريات التي يتابعها YALLA90 هذا الموسم.",
        "حارس مرمى", "مدافع", "لاعب وسط", "مهاجم", "الفرق", "اللاعبون", "آخر المباريات", "الأندية", "مستوى ومباريات {t} هذا الموسم."),
 "es": ("{t} – partidos, resultados, forma y jugadores", "{p} – estadísticas, goles y asistencias", "Próximo partido", "Próximos partidos", "Últimos resultados",
        "Forma (últimos 10)", "Clasificación", "Jugadores clave", "Crónicas", "Fichajes", "Posición", "Puntos", "Jugados", "Victorias", "Empates",
        "Derrotas", "Goles", "Recibidos", "Local", "Visitante", "Análisis", "Crónica", "Partidos", "Minutos", "Asistencias", "Tiros", "A puerta",
        "Pases clave", "Nota media", "Tarjetas", "Máximos goleadores", "Máximos asistentes", "Estadísticas de los partidos que YALLA90 sigue esta temporada.",
        "Portero", "Defensa", "Centrocampista", "Delantero", "Equipos", "Jugadores", "Partidos recientes", "Clubes", "Forma y calendario de {t} esta temporada."),
 "pt": ("{t} – jogos, resultados, forma e jogadores", "{p} – estatísticas, gols e assistências", "Próximo jogo", "Próximos jogos", "Últimos resultados",
        "Forma (últimos 10)", "Classificação", "Jogadores-chave", "Relatos", "Transferências", "Posição", "Pontos", "Jogos", "Vitórias", "Empates",
        "Derrotas", "Gols", "Sofridos", "Casa", "Fora", "Análise", "Relato", "Jogos", "Minutos", "Assistências", "Finalizações", "No alvo",
        "Passes decisivos", "Nota média", "Cartões", "Artilheiros", "Garçons", "Estatísticas dos jogos que o YALLA90 acompanha nesta temporada.",
        "Goleiro", "Defensor", "Meio-campista", "Atacante", "Times", "Jogadores", "Jogos recentes", "Clubes", "Forma e jogos do {t} nesta temporada."),
 "fr": ("{t} – matchs, résultats, forme et joueurs", "{p} – stats, buts et passes décisives", "Prochain match", "Prochains matchs", "Derniers résultats",
        "Forme (10 derniers)", "Classement", "Joueurs clés", "Comptes rendus", "Transferts", "Position", "Points", "Joués", "Victoires", "Nuls",
        "Défaites", "Buts", "Encaissés", "Domicile", "Extérieur", "Analyse", "Compte rendu", "Matchs", "Minutes", "Passes déc.", "Tirs", "Cadrés",
        "Passes clés", "Note moyenne", "Cartons", "Meilleurs buteurs", "Meilleurs passeurs", "Statistiques des matchs suivis par YALLA90 cette saison.",
        "Gardien", "Défenseur", "Milieu", "Attaquant", "Équipes", "Joueurs", "Matchs récents", "Clubs", "Forme et calendrier de {t} cette saison."),
 "tr": ("{t} – maçlar, sonuçlar, form ve oyuncular", "{p} – istatistik, gol ve asist", "Sıradaki maç", "Gelecek maçlar", "Son sonuçlar",
        "Form (son 10)", "Puan durumu", "Kilit oyuncular", "Maç raporları", "Transferler", "Sıra", "Puan", "Oynanan", "Galibiyet", "Beraberlik",
        "Mağlubiyet", "Gol", "Yenilen", "İç saha", "Deplasman", "Analiz", "Rapor", "Maç", "Dakika", "Asist", "Şut", "İsabetli",
        "Kilit pas", "Ort. puan", "Kart", "Gol krallığı", "Asist krallığı", "YALLA90'ın bu sezon takip ettiği maçlardan istatistikler.",
        "Kaleci", "Defans", "Orta saha", "Forvet", "Takımlar", "Oyuncular", "Son maçlar", "Kulüpler", "{t} için bu sezon form ve fikstür."),
 "fa": ("{t} – بازی‌ها، نتایج، فرم و بازیکنان", "{p} – آمار، گل و پاس گل", "بازی بعدی", "بازی‌های آینده", "آخرین نتایج",
        "فرم (۱۰ بازی اخیر)", "جدول لیگ", "بازیکنان کلیدی", "گزارش بازی‌ها", "نقل‌وانتقالات", "رتبه", "امتیاز", "بازی", "برد", "تساوی",
        "باخت", "گل", "گل خورده", "خانه", "خارج", "تحلیل", "گزارش", "بازی", "دقیقه", "پاس گل", "شوت", "در چارچوب",
        "پاس کلیدی", "میانگین نمره", "کارت", "بهترین گلزنان", "بیشترین پاس گل", "آمار بازیکنان از بازی‌هایی که YALLA90 این فصل دنبال می‌کند.",
        "دروازه‌بان", "مدافع", "هافبک", "مهاجم", "تیم‌ها", "بازیکنان", "بازی‌های اخیر", "باشگاه‌ها", "فرم و برنامه {t} در این فصل."),
 "id": ("{t} – jadwal, hasil, performa dan pemain", "{p} – statistik, gol dan assist", "Laga berikutnya", "Laga mendatang", "Hasil terbaru",
        "Performa (10 terakhir)", "Klasemen", "Pemain kunci", "Laporan laga", "Transfer", "Posisi", "Poin", "Main", "Menang", "Seri",
        "Kalah", "Gol", "Kebobolan", "Kandang", "Tandang", "Analisis", "Laporan", "Main", "Menit", "Assist", "Tembakan", "Tepat sasaran",
        "Umpan kunci", "Rata-rata rating", "Kartu", "Top skor", "Top assist", "Statistik dari laga yang dipantau YALLA90 musim ini.",
        "Kiper", "Bek", "Gelandang", "Penyerang", "Tim", "Pemain", "Laga terbaru", "Klub", "Performa dan jadwal {t} musim ini."),
 "hi": ("{t} – मैच, नतीजे, फ़ॉर्म और खिलाड़ी", "{p} – आँकड़े, गोल और असिस्ट", "अगला मैच", "आने वाले मैच", "ताज़ा नतीजे",
        "फ़ॉर्म (पिछले 10)", "अंक तालिका", "मुख्य खिलाड़ी", "मैच रिपोर्ट", "ट्रांसफ़र", "स्थान", "अंक", "खेले", "जीत", "ड्रॉ",
        "हार", "गोल", "खाए", "घर", "बाहर", "विश्लेषण", "रिपोर्ट", "मैच", "मिनट", "असिस्ट", "शॉट", "निशाने पर",
        "की पास", "औसत रेटिंग", "कार्ड", "टॉप स्कोरर", "सबसे ज़्यादा असिस्ट", "इस सीज़न YALLA90 द्वारा ट्रैक किए गए मैचों के आँकड़े।",
        "गोलकीपर", "डिफ़ेंडर", "मिडफ़ील्डर", "फ़ॉरवर्ड", "टीमें", "खिलाड़ी", "हाल के मैच", "क्लब", "{t} का इस सीज़न फ़ॉर्म और कार्यक्रम।"),
}
K = ("team_t player_t next upcoming results form table players reports transfers pos pts played w d l gf ga home away analysis report "
     "apps min ast sh on kp rating cards scorers creators stats_note G D M F teams players_h recent clubs team_d").split()
assert all(len(v) == len(K) for v in L.values()), {k: len(v) for k, v in L.items()}


LIVE_ST = {"1H", "HT", "2H", "ET", "BT", "P", "LIVE", "INT"}
DONE_ST = {"FT", "AET", "PEN"}
LIVE_L = {"en": "Live now", "ar": "مباشر الآن", "ku": "ڕاستەوخۆ ئێستا", "es": "En directo", "pt": "Ao vivo", "fr": "En direct",
          "tr": "Canlı", "fa": "زنده", "id": "Langsung", "hi": "लाइव", "de": "Live", "it": "In diretta", "nl": "Live",
          "ja": "ライブ", "ko": "라이브", "pl": "Na żywo", "sv": "Live", "vi": "Trực tiếp", "th": "สด", "no": "Direkte"}


def live_of(live, mid):
    """The live-score entry of a fixture while it is in play, else None (local live cache, no API call)."""
    v = (live or {}).get(str(mid)) or {}
    return v if v.get("st") in LIVE_ST and v.get("hg") is not None else None


def minute(v):
    st = v.get("st")
    return st if st in ("HT", "P", "BT", "INT") else (f"{v['el']}'" if v.get("el") else "")


def _load_live():
    try:
        import archive_policy, sources
        return archive_policy.live_evidence(sources.LIVE_FILE)
    except Exception:
        return {}


def t(lang, key, **kw):
    text = dict(zip(K, L.get(lang, L["en"])))[key]
    for k, v in kw.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def prefix(lang):
    return "" if lang == "en" else f"/lang/{lang}"


PLAYER_IMG = "https://media.api-sports.io/football/players/%s.png"


def team_path(lang, tid, name):
    return f"{prefix(lang)}/team/{tid}-{news.slug(name)}"


def player_path(lang, pid, name):
    return f"{prefix(lang)}/player/{pid}-{news.slug(name)}"


def crest_url(tid, data):
    row = (data.get("teams") or {}).get(str(tid)) or []
    return (row[4] if len(row) > 4 and row[4] else f"https://media.api-sports.io/football/teams/{tid}.png") if str(tid).isdigit() else None


def img(url, size, cls="cp-img"):
    if not url or not str(url).startswith("https://media.api-sports.io/"):
        return f'<span class="{cls}" style="width:{size}px;height:{size}px"></span>'
    from league_seo import small
    src = small(url) if "/teams/" in url or "/leagues/" in url else url
    return (f'<img class="{cls}" src="{escape(src, quote=True)}" alt="" width="{size}" height="{size}" loading="lazy" '
            f'referrerpolicy="no-referrer" onerror="this.style.visibility=\'hidden\'">')


# ------------------------------------------------------------------ player index (cached API-Football responses)
_INDEX = {"at": 0.0, "players": {}, "teams": {}, "lock": threading.Lock()}


def build_index():
    """Aggregate every tracked match's player statistics: {player_id: row}, {team_id: [player_id]}."""
    import match_data
    players, by_team = {}, defaultdict(set)
    try:
        uri = match_data.path().resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=3)) as db:
            rows = db.execute("SELECT key,data FROM responses WHERE key LIKE 'fixtures/players?fixture=%' "
                              "OR key LIKE 'fixtures?id=%'").fetchall()
    except Exception:
        return players, by_team
    seen = set()
    for key, blob in rows:
        fixture = key.rsplit("=", 1)[-1]
        if fixture in seen:
            continue
        try:
            blocks = json.loads(zlib.decompress(blob))
        except (ValueError, zlib.error):
            continue
        if key.startswith("fixtures?id="):
            # complete fixture records carry the same player statistics inline (finished matches only)
            rec = blocks[0] if isinstance(blocks, list) and blocks else {}
            if ((rec.get("fixture") or {}).get("status") or {}).get("short") not in ("FT", "AET", "PEN"):
                continue
            blocks = rec.get("players") or []
        if not blocks:
            continue
        seen.add(fixture)
        for block in blocks if isinstance(blocks, list) else []:
            team = block.get("team") or {}
            tid = team.get("id")
            for item in block.get("players") or []:
                pl, st = item.get("player") or {}, (item.get("statistics") or [{}])[0]
                g = st.get("games") or {}
                if not pl.get("id") or not g.get("minutes") or not tid:
                    continue
                v = lambda grp, k: (st.get(grp) or {}).get(k) or 0
                r = players.setdefault(pl["id"], {"id": pl["id"], "name": pl.get("name") or "", "photo": pl.get("photo"),
                                                  "team": tid, "team_name": team.get("name"), "pos": g.get("position"),
                                                  "no": g.get("number"), "apps": 0, "min": 0, "g": 0, "a": 0, "sh": 0, "on": 0,
                                                  "kp": 0, "yc": 0, "rc": 0, "ratings": [], "fixtures": [], **_extra()})
                r["team"], r["team_name"] = tid, team.get("name") or r["team_name"]
                r["pos"] = g.get("position") or r["pos"]
                r["no"] = g.get("number") or r["no"]
                r["apps"] += 1
                r["min"] += g.get("minutes") or 0
                r["g"] += v("goals", "total"); r["a"] += v("goals", "assists")
                r["sh"] += v("shots", "total"); r["on"] += v("shots", "on"); r["kp"] += v("passes", "key")
                r["yc"] += v("cards", "yellow"); r["rc"] += v("cards", "red")
                _more(r, st, fixture)
                try:
                    if g.get("rating"):
                        r["ratings"].append(float(g["rating"]))
                        r["form"].append((int(fixture) if str(fixture).isdigit() else 0, round(float(g["rating"]), 1)))
                except (TypeError, ValueError):
                    pass
                r["fixtures"].append(fixture)
                by_team[str(tid)].add(pl["id"])
    for r in players.values():
        r["rating"] = round(sum(r["ratings"]) / len(r["ratings"]), 2) if r["ratings"] else None
        del r["ratings"]
        r["form"] = sorted(r["form"])[-10:]
    _add_squad_players(players, by_team)
    return players, by_team


def _extra():
    """Further per-match statistics for the player comparison (passing, dribbles, duels, defending, goalkeeping)."""
    return {"pas": 0, "pacc_n": 0, "drb": 0, "drb_att": 0, "duels": 0, "duelw": 0, "tkl": 0, "int": 0, "saves": 0,
            "conceded": 0, "form": []}


def _num(x):
    try:
        return int(float(x or 0))
    except (TypeError, ValueError):
        return 0


def _more(r, st, fixture):
    g = lambda grp, k: _num((st.get(grp) or {}).get(k))
    pas = g("passes", "total")
    acc = (st.get("passes") or {}).get("accuracy")
    if pas and acc not in (None, ""):
        r["pas"] += pas
        r["pacc_n"] += min(pas, _num(str(acc).rstrip("%")))   # per-match value is the number of completed passes
    r["drb"] += g("dribbles", "success"); r["drb_att"] += g("dribbles", "attempts")
    r["duels"] += g("duels", "total"); r["duelw"] += g("duels", "won")
    r["tkl"] += g("tackles", "total"); r["int"] += g("tackles", "interceptions")
    r["saves"] += g("goals", "saves"); r["conceded"] += g("goals", "conceded")


def _blank(pid, name, team, team_name, pos=None, no=None):
    return {"id": pid, "name": name, "photo": PLAYER_IMG % pid, "team": team, "team_name": team_name, "pos": pos, "no": no,
            "apps": 0, "min": 0, "g": 0, "a": 0, "sh": 0, "on": 0, "kp": 0, "yc": 0, "rc": 0, "rating": None, "fixtures": [], **_extra()}


def _add_squad_players(players, by_team):
    """Players named in line-ups and injury lists get a profile too (team, position, shirt, availability), so every
    name on a match page can open a page. Their statistics stay empty until they play a tracked match."""
    import match_data
    try:
        uri = match_data.path().resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=3)) as db:
            rows = db.execute("SELECT key,data FROM responses WHERE key LIKE 'fixtures/lineups?%' OR key LIKE 'injuries?%' "
                              "OR key LIKE 'fixtures?%id=%'").fetchall()
    except Exception:
        return
    rows.sort(key=lambda r: r[0])
    for key, blob in rows:
        try:
            items = json.loads(zlib.decompress(blob))
        except (ValueError, zlib.error):
            continue
        if not isinstance(items, list):
            continue
        if key.startswith("injuries?"):
            for r in items:
                pl, team = r.get("player") or {}, r.get("team") or {}
                if not (isinstance(pl.get("id"), int) and pl.get("name") and team.get("id")):
                    continue
                row = players.get(pl["id"])
                if row is None:
                    row = players[pl["id"]] = _blank(pl["id"], pl["name"], team["id"], team.get("name"))
                    by_team[str(team["id"])].add(pl["id"])
                if pl.get("type") or pl.get("reason"):
                    row["injury"] = [pl.get("type"), pl.get("reason"), ((r.get("fixture") or {}).get("date") or "")[:10]]
            continue
        blocks = items if key.startswith("fixtures/lineups?") else [b for f in items for b in (f.get("lineups") or [])]
        for block in blocks:
            team = block.get("team") or {}
            for item in [*(block.get("startXI") or []), *(block.get("substitutes") or [])]:
                pl = (item or {}).get("player") or {}
                if not (isinstance(pl.get("id"), int) and pl.get("name") and team.get("id")) or pl["id"] in players:
                    continue
                players[pl["id"]] = _blank(pl["id"], pl["name"], team["id"], team.get("name"), pl.get("pos"), pl.get("number"))
                by_team[str(team["id"])].add(pl["id"])


def has_player(pid):
    """True when /player/{id} exists (only players we track have a page)."""
    try:
        return str(pid).isdigit() and int(pid) in index()[0]
    except Exception:
        return False


def player_link(lang, pid, inner):
    """Wrap a player's name in a link to their profile when we have one."""
    try:
        p = index()[0].get(int(pid))
    except (TypeError, ValueError):
        p = None
    if not p:
        return inner
    return f'<a class="y9-pl" href="{escape(player_path(lang, p["id"], p["name"]), quote=True)}" style="color:inherit;text-decoration:none">{inner}</a>'


def team_link(lang, tid, name, inner):
    if not str(tid).isdecimal() or not name:
        return inner
    return f'<a class="y9-tm" href="{escape(team_path(lang, tid, name), quote=True)}" style="color:inherit;text-decoration:none">{inner}</a>'


def _rebuild():
    try:
        _INDEX["players"], _INDEX["teams"] = build_index()
        _INDEX["at"] = time.time()
    finally:
        _INDEX["lock"].release()


def index():
    """Never blocks a page: the hourly rebuild runs in a background thread; until the first build is ready,
    names are shown without profile links."""
    if time.time() - _INDEX["at"] > 3600 and _INDEX["lock"].acquire(blocking=False):
        _INDEX["at"] = max(_INDEX["at"], time.time() - 3600 + 300)   # retry in 5 minutes if the build fails
        threading.Thread(target=_rebuild, daemon=True).start()
    return _INDEX["players"], _INDEX["teams"]


# ------------------------------------------------------------------ team data
def team_league(data, tid):
    """The team's league (most recent domestic league fixture in our data)."""
    rows = [m for m in [*data.get("matches", []), *data.get("past", [])] if str(tid) in (str(m.get("hk")), str(m.get("ak")))]
    leagues = data.get("leagues") or {}
    rows.sort(key=lambda m: (leagues.get(str(m["league"]), {}).get("kind") == "league", m["kickoff"]), reverse=True)
    return (str(rows[0]["league"]) if rows else None), rows


def known_teams(data):
    seen = {}
    for m in [*data.get("matches", []), *data.get("past", [])]:
        for k in ("hk", "ak"):
            if str(m.get(k, "")).isdigit():
                seen[str(m[k])] = True
    return [k for k in seen if k in (data.get("teams") or {})]


def standings(history):
    tot = defaultdict(lambda: {"pts": 0, "p": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "name": ""})
    for r in history:
        for k, name, gf, ga in ((r["hk"], r["home"], r["hg"], r["ag"]), (r["ak"], r["away"], r["ag"], r["hg"])):
            x = tot[str(k)]
            x["name"] = name
            x["p"] += 1; x["gf"] += gf; x["ga"] += ga
            x["w" if gf > ga else "d" if gf == ga else "l"] += 1
            x["pts"] += 3 if gf > ga else int(gf == ga)
    order = sorted(tot, key=lambda k: (-tot[k]["pts"], tot[k]["ga"] - tot[k]["gf"], -tot[k]["gf"], tot[k]["name"]))
    return [dict(tot[k], id=k, rank=i + 1) for i, k in enumerate(order)]


CSS = """
.cp{display:grid;gap:14px}.cp a{color:inherit}
.cp-hero{position:relative;overflow:hidden;background:var(--sf);border:1px solid var(--line);border-radius:24px;padding:22px 18px}
.cp-hero:before{content:"";position:absolute;inset:0 0 auto 0;height:120px;background:linear-gradient(135deg,var(--accbg,var(--sf2)),transparent 75%)}
.cp-hero-in{position:relative;display:flex;gap:18px;align-items:center;flex-wrap:wrap}
.cp-badge{width:96px;height:96px;border-radius:50%;background:#fff;display:grid;place-items:center;box-shadow:0 0 0 1px var(--line),0 8px 24px #0000001f;flex:none;overflow:hidden}
.cp-badge .cp-img{width:72px;height:72px;object-fit:contain}.cp-badge.ph .cp-img{width:96px;height:96px;object-fit:cover}
.cp-hero h1{margin:0;font-size:clamp(24px,5.4vw,34px);line-height:1.15;font-weight:900}
.cp-sub{margin:4px 0 0;color:var(--mute);font-weight:600;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.cp-sub a{text-decoration:none;display:inline-flex;gap:6px;align-items:center}.cp-sub .cp-img{width:18px;height:18px;object-fit:contain}
.cp-kpis{position:relative;display:grid;grid-template-columns:repeat(auto-fit,minmax(88px,1fr));gap:8px;margin-top:18px}
.cp-kpi{background:var(--sf2);border-radius:14px;padding:10px 12px}.cp-kpi small{display:block;color:var(--mute);font-size:11.5px;font-weight:700}
.cp-kpi b{font-size:20px;font-weight:900}
.cp-grid{display:grid;gap:14px}@media(min-width:900px){.cp-grid{grid-template-columns:minmax(0,1.4fr) minmax(0,1fr)}}
.cp-card{background:var(--sf);border:1px solid var(--line);border-radius:20px;padding:16px}
.cp-card h2{margin:0 0 12px;font-size:16px;display:flex;align-items:center;gap:8px}
.cp-card h2:before{content:"";width:4px;height:16px;border-radius:4px;background:var(--acc)}
.cp-next{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:10px;text-align:center;text-decoration:none;padding:6px 0}
.cp-next .side{display:grid;justify-items:center;gap:6px;font-weight:800}.cp-next .cp-img{width:52px;height:52px;object-fit:contain}
.cp-next .mid{display:grid;gap:4px;color:var(--mute);font-size:13px;font-weight:700}.cp-next .mid b{font-size:22px;color:var(--ink)}
.cp-lv{display:inline-flex;align-items:center;gap:8px;color:#d93636}.cp-lv i{width:9px;height:9px;border-radius:50%;background:#e23b3b;box-shadow:0 0 0 0 #e23b3b88;animation:cplv 1.6s infinite}
@keyframes cplv{70%{box-shadow:0 0 0 8px #e23b3b00}100%{box-shadow:0 0 0 0 #e23b3b00}}.cp-live b{font-size:28px!important}.cp-live .m{color:#d93636;font-weight:800}
.cp-btns{display:flex;gap:8px;flex-wrap:wrap;justify-content:center;margin-top:12px}
.cp-btn{display:inline-flex;align-items:center;gap:6px;padding:8px 14px;border-radius:999px;font-weight:800;font-size:13px;text-decoration:none;
 border:1px solid var(--line);background:var(--sf2)}.cp-btn.main{background:var(--acc);border-color:var(--acc);color:#fff!important}
.cp-form{display:flex;gap:4px;flex-wrap:wrap}.cp-form a{display:grid;justify-items:center;gap:4px;text-decoration:none}
.cp-form i{width:27px;height:27px;border-radius:9px;display:grid;place-items:center;font-style:normal;font-weight:900;color:#fff;font-size:12px}
.cp-form .W i{background:#1f9d55}.cp-form .D i{background:#8a94a0}.cp-form .L i{background:#e5484d}
.cp-form .cp-img{width:18px;height:18px;object-fit:contain}
.cp-rows{display:grid}.cp-row{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr) 34px;gap:6px;align-items:center;padding:10px 4px;
 border-top:1px solid var(--line);text-decoration:none;font-size:14px}.cp-row:first-child{border-top:0}
.cp-row .t{display:flex;gap:6px;align-items:center;min-width:0}.cp-row .t bdi{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.cp-row .t.r{justify-content:flex-end;text-align:end}.cp-row .cp-img{width:20px;height:20px;object-fit:contain;flex:none}
.cp-row .sc{font-weight:900;min-width:52px;text-align:center;background:var(--sf2);border-radius:8px;padding:3px 6px}
.cp-row bdi.me{color:var(--acc);font-weight:900}
.cp-row small{color:var(--mute);font-size:11.5px}
.cp-tbl{width:100%;border-collapse:collapse;font-size:13.5px}.cp-tbl td,.cp-tbl th{padding:8px 4px;text-align:center;border-top:1px solid var(--line)}
.cp-tbl th{color:var(--mute);font-size:11.5px;font-weight:700;border-top:0}.cp-tbl td.n{text-align:start}
.cp-tbl td.n a{display:flex;gap:6px;align-items:center;text-decoration:none}.cp-tbl .cp-img{width:18px;height:18px;object-fit:contain}
.cp-tbl tr.me{background:var(--accbg,var(--sf2));font-weight:900}
.cp-pl{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
.cp-p{display:grid;justify-items:center;gap:6px;text-align:center;background:var(--sf2);border-radius:16px;padding:12px 8px;text-decoration:none}
.cp-p .cp-img{width:58px;height:58px;border-radius:50%;object-fit:cover;background:var(--sf);border:2px solid var(--line)}
.cp-p b{font-size:13.5px;line-height:1.25}.cp-p small{color:var(--mute);font-size:11.5px}
.cp-p em{font-style:normal;font-weight:900;color:var(--acc);font-size:13px}
.cp-links{display:grid;gap:8px}.cp-links a{display:block;padding:10px 12px;border-radius:12px;background:var(--sf2);text-decoration:none;font-weight:700;font-size:14px}
.cp-links small{display:block;color:var(--mute);font-weight:600;font-size:12px;margin-top:2px}
.cp-note{color:var(--mute);font-size:12.5px;margin:10px 0 0}
.cp-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px}
.cp-follow{position:relative;margin-inline-start:auto}
"""


def _row(data, lang, m, me):
    h, a = str(m["hk"]), str(m["ak"])
    name = lambda k: (data.get("teams", {}).get(k) or [k])[0]
    done = m.get("hg") is not None
    score = f'{m["hg"]} – {m["ag"]}' if done else datetime.fromisoformat(m["kickoff"].replace("Z", "+00:00")).strftime("%H:%M")
    when = m["kickoff"][:10]
    import seo
    linked = str(m["id"]) in seo.fixtures(data)
    return (f'<{"a" if linked else "div"} class="cp-row{" me" if me else ""}"' + (f' href="{escape(seo.path(lang, str(m["id"])), quote=True)}"' if linked else "") + '>'
            f'<span class="t r"><bdi class="{"me" if h == me else ""}">{escape(name(h))}</bdi>{img(crest_url(h, data), 20)}</span>'
            f'<span class="sc"><bdi dir="ltr">{escape(score)}</bdi></span>'
            f'<span class="t">{img(crest_url(a, data), 20)}<bdi class="{"me" if a == me else ""}">{escape(name(a))}</bdi></span>'
            f'<small><bdi dir="ltr">{when[8:10]}.{when[5:7]}</bdi></small></{"a" if linked else "div"}>')


# keeps the live score of the club page fresh (reads the site's own /api/live file, once a minute, only while a match is on)
LIVE_JS = """<script>(()=>{const el=document.querySelector('.cp-live');if(!el)return;const id=el.dataset.mid;
const tick=async()=>{try{const r=await fetch('/api/live',{cache:'no-store'});if(!r.ok)return;const v=(await r.json()).live[id];if(!v||v.hg==null)return;
el.querySelector('.s').textContent=v.hg+' – '+v.ag;const m=['HT','P','BT','INT','FT','AET','PEN'].includes(v.st)?v.st:(v.el?v.el+"'":'');el.querySelector('.m').textContent=m;
if(['FT','AET','PEN'].includes(v.st)){clearInterval(t);const d=document.querySelector('.cp-lv i');d&&d.remove()}}catch(e){}};const t=setInterval(tick,60000)})()</script>"""


def team_page(data, lang, tid, conn, follow_html="", live=None, league=None):
    """HTML body for /team/{id}; None when the team is unknown."""
    import league_seo
    import seo
    import transfers
    tid = str(tid)
    row = (data.get("teams") or {}).get(tid)
    if not row:
        return None
    name = row[0]
    lid, rows = team_league(data, tid)
    lid = lid or league            # a team out of the current window keeps its last league (team registry)
    meta = (data.get("leagues") or {}).get(lid or "", {})
    season, history = league_seo.season_history(lid, meta) if lid else (None, [])
    table = standings(history) if history and meta.get("kind") == "league" else []
    mine = next((x for x in table if x["id"] == tid), None)
    played = sorted((r for r in history if tid in (str(r["hk"]), str(r["ak"]))), key=lambda r: r["kickoff"])
    live = _load_live() if live is None else live
    upcoming = sorted((m for m in data.get("matches", []) if tid in (str(m["hk"]), str(m["ak"])) and m.get("hg") is None
                       and ((live.get(str(m["id"])) or {}).get("st") not in DONE_ST)),
                      key=lambda m: m["kickoff"])
    past = sorted((m for m in data.get("past", []) if tid in (str(m["hk"]), str(m["ak"])) and m.get("hg") is not None),
                  key=lambda m: m["kickoff"], reverse=True)
    recent = played[::-1][:10] if played else past[:10]
    known = set(seo.fixtures(data))
    out = [f"<style>{CSS}</style><div class='cp'>"]
    league_link = (f'<a href="{escape(league_seo.path(lang, lid), quote=True)}">{img(meta.get("logo"), 18)}<bdi>{escape(meta.get("name", ""))}</bdi></a>'
                   if lid else "")
    kpis = ""
    if mine:
        kpis = '<div class="cp-kpis">' + "".join(f'<div class="cp-kpi"><small>{escape(t(lang, k))}</small><b>{v}</b></div>' for k, v in (
            ("pos", f'#{mine["rank"]}'), ("pts", mine["pts"]), ("played", mine["p"]), ("w", mine["w"]), ("d", mine["d"]),
            ("l", mine["l"]), ("gf", mine["gf"]), ("ga", mine["ga"]))) + "</div>"
    out.append(f'<section class="cp-hero"><div class="cp-hero-in"><span class="cp-badge">{img(crest_url(tid, data), 72)}</span>'
               f'<div><h1><bdi>{escape(name)}</bdi></h1><p class="cp-sub">{league_link}'
               + (f' · <span>{escape(meta.get("country", ""))}</span>' if meta.get("country") else "")
               + (f' · <span>{season}/{str(season + 1)[2:]}</span>' if season else "") + f'</p></div>{follow_html}</div>{kpis}</section>')
    left, right = [], []
    if upcoming:
        m = upcoming[0]
        h, a = str(m["hk"]), str(m["ak"])
        nm = lambda k: (data.get("teams", {}).get(k) or [k])[0]
        when = datetime.fromisoformat(m["kickoff"].replace("Z", "+00:00"))
        import auto_analysis
        btns = f'<a class="cp-btn main" href="{escape(seo.path(lang, str(m["id"])), quote=True)}">⚽ {escape(nm(h))} – {escape(nm(a))}</a>'
        if str(m["id"]) in auto_analysis.picked_ids(data):
            btns += f'<a class="cp-btn" href="{prefix(lang)}/analysis/match/{m["id"]}">📊 {escape(t(lang, "analysis"))}</a>'
        lv = live_of(live, m["id"])
        head = (f'<span class="cp-lv"><i></i>{escape(LIVE_L.get(lang, LIVE_L["en"]))}</span>' if lv else escape(t(lang, "next")))
        mid = (f'<span class="mid cp-live" data-mid="{escape(str(m["id"]), quote=True)}"><b><bdi dir="ltr" class="s">{lv["hg"]} – {lv["ag"]}</bdi></b>'
               f'<bdi dir="ltr" class="m">{escape(minute(lv))}</bdi></span>' if lv else
               f'<span class="mid"><b><bdi dir="ltr">{when:%H:%M}</bdi></b><bdi dir="ltr">{when:%d.%m.%Y} UTC</bdi></span>')
        left.append(f'<section class="cp-card"><h2>{head}</h2>'
                    f'<a class="cp-next" href="{escape(seo.path(lang, str(m["id"])), quote=True)}">'
                    f'<span class="side">{img(crest_url(h, data), 52)}<bdi>{escape(nm(h))}</bdi></span>'
                    f'{mid}'
                    f'<span class="side">{img(crest_url(a, data), 52)}<bdi>{escape(nm(a))}</bdi></span></a>'
                    f'<div class="cp-btns">{btns}</div></section>' + (LIVE_JS if lv else ""))
    if recent:
        chips = []
        for r in recent[::-1]:
            home = str(r["hk"]) == tid
            gf, ga = (r["hg"], r["ag"]) if home else (r["ag"], r["hg"])
            res = "W" if gf > ga else "D" if gf == ga else "L"
            opp = str(r["ak"] if home else r["hk"])
            chips.append((f'<a class="{res}" href="{escape(seo.path(lang, str(r["id"])), quote=True)}" title="{gf}-{ga}">' if str(r["id"]) in known
                          else f'<a class="{res}" title="{gf}-{ga}">') + f'<i>{res}</i>{img(crest_url(opp, data), 18)}</a>')
        left.append(f'<section class="cp-card"><h2>{escape(t(lang, "form"))}</h2><div class="cp-form">{"".join(chips)}</div></section>')
        left.append(f'<section class="cp-card"><h2>{escape(t(lang, "results"))}</h2><div class="cp-rows">'
                    + "".join(_row(data, lang, r, tid) for r in recent) + "</div></section>")
    if len(upcoming) > 1 or (upcoming and not left):
        left.append(f'<section class="cp-card"><h2>{escape(t(lang, "upcoming"))}</h2><div class="cp-rows">'
                    + "".join(_row(data, lang, m, tid) for m in upcoming[:6]) + "</div></section>")
    players, by_team = index()
    squad = sorted((players[p] for p in by_team.get(tid, ()) if players[p]["apps"]), key=lambda r: (-(r["g"] * 3 + r["a"] * 2 + r["kp"]), -r["min"]))[:8]
    if squad:
        cards = "".join(
            f'<a class="cp-p" href="{escape(player_path(lang, p["id"], p["name"]), quote=True)}">{img(p.get("photo") or "", 58)}'
            f'<b><bdi>{escape(p["name"])}</bdi></b><small>{escape(t(lang, (p.get("pos") or "M")[:1] if (p.get("pos") or "M")[:1] in "GDMF" else "M"))}</small>'
            + (f'<em>⚽ {p["g"]} · 🅰 {p["a"]}</em>' if p["apps"] else "") + '</a>' for p in squad)
        left.append(f'<section class="cp-card"><h2>{escape(t(lang, "players"))}</h2><div class="cp-pl">{cards}</div>'
                    f'<p class="cp-note">{escape(t(lang, "stats_note"))}</p></section>')
    if table and mine:
        i = mine["rank"] - 1
        window = table[max(0, min(i - 3, len(table) - 7)):][:7]
        head = "".join(f"<th>{escape(x)}</th>" for x in ("#", "", t(lang, "played"), t(lang, "gf"), t(lang, "pts")))
        body = "".join(
            f'<tr class="{"me" if x["id"] == tid else ""}"><td>{x["rank"]}</td><td class="n"><a href="{escape(team_path(lang, x["id"], x["name"]), quote=True)}">'
            f'{img(crest_url(x["id"], data), 18)}<bdi>{escape(x["name"])}</bdi></a></td><td>{x["p"]}</td>'
            f'<td><bdi dir="ltr">{x["gf"]}:{x["ga"]}</bdi></td><td><b>{x["pts"]}</b></td></tr>' for x in window)
        right.append(f'<section class="cp-card"><h2>{escape(t(lang, "table"))}</h2><table class="cp-tbl"><thead><tr>{head}</tr></thead>'
                     f'<tbody>{body}</tbody></table><p class="cp-note"><a href="{escape(league_seo.path(lang, lid), quote=True)}">'
                     f'{escape(meta.get("name", ""))} →</a></p></section>')
    if conn is not None:
        reports = []
        news.ensure(conn)
        for r in conn.execute("SELECT facts FROM news_reports WHERE status='published' ORDER BY kickoff DESC LIMIT 400"):
            f = json.loads(r[0])
            if tid in (str(f["home"]["id"]), str(f["away"]["id"])):
                reports.append(f)
            if len(reports) >= 5:
                break
        if reports:
            right.append(f'<section class="cp-card"><h2>{escape(t(lang, "reports"))}</h2><div class="cp-links">' + "".join(
                f'<a href="{escape(news.path(lang, f), quote=True)}"><bdi>{escape(news.headline(f, lang))}</bdi>'
                f'<small>{escape(f["kickoff"][:10])}</small></a>' for f in reports) + "</div></section>")
        try:
            moves = [s for s in transfers.stories(conn, 120) if name.casefold() in
                     ((s.get("from_name") or "").casefold(), (s.get("to_name") or "").casefold())][:5]
        except sqlite3.Error:
            moves = []
        if moves:
            right.append(f'<section class="cp-card"><h2>{escape(t(lang, "transfers"))}</h2><div class="cp-links">' + "".join(
                f'<a href="{escape(transfers.path(lang, s), quote=True)}"><bdi>{escape(transfers.text(s, lang)["headline"])}</bdi>'
                f'<small>{escape((s.get("updated") or "")[:10])}</small></a>' for s in moves) + "</div></section>")
    if len(left) >= 4:
        import ads
        left.insert(2, ads.unit("club_page", lang))
    try:
        import analysis_center
        hub = analysis_center.cluster_club(lang, data, tid, name)
    except Exception:
        hub = ""
    if POWER_CARD:
        try:
            pc = POWER_CARD(lang, tid) or ""
            if pc:
                right.insert(0, pc)
        except Exception:
            pass
    out.append(hub + f'<div class="cp-grid"><div class="cp">{"".join(left)}</div><div class="cp">{"".join(right)}</div></div></div>')
    return "".join(out)


def team_schema(data, lang, tid, origin):
    row = data["teams"][str(tid)]
    lid, _ = team_league(data, tid)
    meta = (data.get("leagues") or {}).get(lid or "", {})
    return {"@context": "https://schema.org", "@type": "SportsTeam", "name": row[0], "sport": "Soccer",
            "url": origin + team_path(lang, tid, row[0]), "logo": crest_url(tid, data),
            **({"memberOf": {"@type": "SportsOrganization", "name": meta["name"]}} if meta.get("name") else {})}


def player_page(data, lang, pid):
    players, by_team = index()
    p = players.get(int(pid)) if str(pid).isdigit() else None
    if not p:
        return None, None
    tid = str(p["team"])
    pos = (p.get("pos") or "")[:1]
    sub = [f'<a href="{escape(team_path(lang, tid, p["team_name"] or ""), quote=True)}">{img(crest_url(tid, data), 18)}<bdi>{escape(p["team_name"] or "")}</bdi></a>']
    if pos in "GDMF" and pos:
        sub.append(f"<span>{escape(t(lang, pos))}</span>")
    if p.get("no"):
        sub.append(f"<span>#{p['no']}</span>")
    kp = (("apps", p["apps"]), ("min", p["min"]), ("gf", p["g"]), ("ast", p["a"]), ("sh", p["sh"]), ("on", p["on"]),
          ("kp", p["kp"]), ("rating", p["rating"] if p["rating"] is not None else "—"), ("cards", f'{p["yc"]} / {p["rc"]}'))
    kpis = ('<div class="cp-kpis">' + "".join(f'<div class="cp-kpi"><small>{escape(t(lang, k))}</small><b>{escape(str(v))}</b></div>' for k, v in kp) + "</div>"
            if p["apps"] else "")
    if p.get("injury"):
        kind, reason, day = p["injury"]
        kpis += (f'<p class="cp-sub" style="margin-top:14px">🚑 <bdi>{escape(" · ".join(x for x in (kind, reason) if x))}</bdi>'
                 + (f' <small dir="ltr">({escape(day)})</small>' if day else "") + "</p>")
    out = [f"<style>{CSS}</style><div class='cp'>",
           f'<section class="cp-hero"><div class="cp-hero-in"><span class="cp-badge ph">{img(p.get("photo") or "", 96)}</span>'
           f'<div><h1><bdi>{escape(p["name"])}</bdi></h1><p class="cp-sub">{" · ".join(sub)}</p></div></div>{kpis}'
           + (f'<p class="cp-note">{escape(t(lang, "stats_note"))}</p>' if p["apps"] else "") + '</section>']
    games = [m for m in [*data.get("past", [])] if str(m.get("id")) in set(p["fixtures"])]
    games.sort(key=lambda m: m["kickoff"], reverse=True)
    mates = sorted((players[x] for x in by_team.get(tid, ()) if x != p["id"]), key=lambda r: (-(r["g"] * 3 + r["a"] * 2 + r["kp"]), -r["min"]))[:6]
    left = []
    if games:
        left.append(f'<section class="cp-card"><h2>{escape(t(lang, "recent"))}</h2><div class="cp-rows">'
                    + "".join(_row(data, lang, m, tid) for m in games[:10]) + "</div></section>")
    if mates:
        left.append(f'<section class="cp-card"><h2>{escape(t(lang, "players"))} · <bdi>{escape(p["team_name"] or "")}</bdi></h2><div class="cp-pl">' + "".join(
            f'<a class="cp-p" href="{escape(player_path(lang, x["id"], x["name"]), quote=True)}">{img(x.get("photo") or "", 58)}'
            f'<b><bdi>{escape(x["name"])}</bdi></b>' + (f'<em>⚽ {x["g"]} · 🅰 {x["a"]}</em>' if x["apps"] else "") + '</a>' for x in mates) + "</div></section>")
    try:
        import analysis_center
        hub = analysis_center.cluster_player(lang, data, p["id"], p["name"], tid, p.get("team_name") or "")
    except Exception:
        hub = ""
    talent = ""
    if TALENT_CARD:
        try:
            talent = TALENT_CARD(lang, p["id"]) or ""
        except Exception:
            talent = ""
    out.append(talent + hub + "".join(left) + "</div>")
    return "".join(out), p


TALENT_CARD = None
POWER_CARD = None    # set by the server: Power Rankings card on the club page   # set by the server: Wonderkids Talent Index card for young players (no duplicate profile pages)


def player_schema(data, lang, p, origin):
    return {"@context": "https://schema.org", "@type": "Person", "name": p["name"], "url": origin + player_path(lang, p["id"], p["name"]),
            **({"image": p["photo"]} if p.get("photo") else {}),
            "memberOf": {"@type": "SportsTeam", "name": p.get("team_name") or "", "url": origin + team_path(lang, p["team"], p.get("team_name") or "")}}


def sitemap(origin, data, kind):
    import seo
    if kind == "teams":
        items = [(team_path("en", k, data["teams"][k][0]), k) for k in known_teams(data)]
    else:
        players, _ = index()
        items = [(player_path("en", p["id"], p["name"]), p["id"]) for p in players.values() if p["min"] >= 90]
    urls = []
    for path, _ in items:
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{seo.language_tag(l)}" href="{escape(origin + prefix(l) + path)}"/>'
                       for l in seo.LANGUAGES)
        urls.append(f"<url><loc>{escape(origin + path)}</loc>{alts}<changefreq>daily</changefreq></url>")
    return ('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml">' + "".join(urls) + "</urlset>")
