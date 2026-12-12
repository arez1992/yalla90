"""Player-level analysis from cached API-Football data (season player statistics, injuries, line-ups,
post-match statistics). Licensed API-Football photos only."""
from html import escape

import match_data

# 0 key players 1 absence impact 2 {p} is out ({r}). {g} goals and {a} assists this season: {s}% of {t}'s goal involvements, {m}% of the minutes.
# 3 high impact 4 medium impact 5 low impact 6 {p} is not in the starting XI. 7 match statistics 8 top performers
# 9 shots 10 on target 11 possession 12 corners 13 expected goals (xG) 14 tier 1 15 tier 2 16 tier 3
# 17 goals 18 assists 19 rating 20 apps 21 {t} loses its main scoring threat. 22 {t} loses a regular starter.
# 23 player statistics appear about a day before kick-off 24 yellow cards
P = {
"en": ["Key players","Absence impact","{p} is out ({r}). {g} goals and {a} assists this season: {s}% of {t}'s goal involvements and {m}% of the minutes.",
 "High impact","Medium impact","Low impact","{p} is not in the starting XI.","Match statistics","Top performers","Shots","On target","Possession",
 "Corners","Expected goals (xG)","Elite clubs","Major leagues","Other leagues","Goals","Assists","Rating","Apps",
 "{t} loses its main scoring threat, so expect fewer clear chances.","{t} loses a regular starter, so the line-up and rhythm change.",
 "Player statistics appear about a day before kick-off.","Yellow cards"],
"ar": ["اللاعبون المؤثرون","تأثير الغيابات","{p} غائب ({r}). {g} أهداف و{a} تمريرات حاسمة هذا الموسم: {s}% من مساهمات {t} التهديفية و{m}% من الدقائق.",
 "تأثير كبير","تأثير متوسط","تأثير محدود","{p} ليس في التشكيلة الأساسية.","إحصاءات المباراة","الأفضل في المباراة","التسديدات","على المرمى","الاستحواذ",
 "الركنيات","الأهداف المتوقعة (xG)","أندية النخبة","الدوريات الكبرى","دوريات أخرى","أهداف","تمريرات حاسمة","تقييم","مباريات",
 "{t} يفقد مصدر خطورته الأول، فتوقّع فرصًا أقل.","{t} يفقد لاعبًا أساسيًا، فيتغير التشكيل والإيقاع.",
 "تظهر إحصاءات اللاعبين قبل المباراة بيوم تقريبًا.","بطاقات صفراء"],
"ku": ["یاریزانە کاریگەرەکان","کاریگەریی غیاب","{p} نییە ({r}). ئەم وەرزە {g} گۆڵ و {a} ئەسیستی هەیە: {s}%ی بەشداریی گۆڵەکانی {t} و {m}%ی خولەکەکان.",
 "کاریگەریی زۆر","کاریگەریی مامناوەند","کاریگەریی کەم","{p} لە پێکهاتەی سەرەکیدا نییە.","ئاماری یاری","باشترین یاریزانان","شوت","لە ئامانج","دەستگرتن بەسەر تۆپ",
 "کۆڕنەر","گۆڵی چاوەڕوانکراو (xG)","یانە گەورەکان","لیگە گەورەکان","لیگەکانی تر","گۆڵ","ئەسیست","نمرە","یاری",
 "{t} سەرچاوەی سەرەکیی هێرشەکەی لەدەست دەدات، بۆیە دەرفەتی ڕوونی کەمتر دەبێت.","{t} یاریزانێکی سەرەکیی لەدەست دەدات، بۆیە پێکهاتە و ڕیتمی یاری دەگۆڕێت.",
 "ئاماری یاریزانان نزیکەی ڕۆژێک پێش یاری دەردەکەوێت.","کارتی زەرد"],
"es": ["Jugadores clave","Impacto de las bajas","{p} es baja ({r}). {g} goles y {a} asistencias esta temporada: {s}% de las acciones de gol de {t} y {m}% de los minutos.",
 "Impacto alto","Impacto medio","Impacto bajo","{p} no está en el once inicial.","Estadísticas del partido","Mejores jugadores","Tiros","A puerta","Posesión",
 "Córners","Goles esperados (xG)","Clubes de élite","Grandes ligas","Otras ligas","Goles","Asistencias","Nota","Partidos",
 "{t} pierde su principal amenaza ofensiva: menos ocasiones claras.","{t} pierde a un titular habitual: cambian el once y el ritmo.",
 "Las estadísticas de jugadores aparecen un día antes del partido.","Amarillas"],
"pt": ["Jogadores-chave","Impacto dos desfalques","{p} está fora ({r}). {g} gols e {a} assistências na temporada: {s}% das participações em gols do {t} e {m}% dos minutos.",
 "Impacto alto","Impacto médio","Impacto baixo","{p} não está entre os titulares.","Estatísticas do jogo","Destaques","Finalizações","No alvo","Posse",
 "Escanteios","Gols esperados (xG)","Clubes de elite","Grandes ligas","Outras ligas","Gols","Assistências","Nota","Jogos",
 "{t} perde sua principal ameaça ofensiva: menos chances claras.","{t} perde um titular: mudam a escalação e o ritmo.",
 "As estatísticas dos jogadores aparecem um dia antes do jogo.","Amarelos"],
"fr": ["Joueurs clés","Impact des absences","{p} est absent ({r}). {g} buts et {a} passes décisives cette saison : {s} % des actions décisives de {t} et {m} % des minutes.",
 "Impact fort","Impact moyen","Impact faible","{p} n’est pas titulaire.","Statistiques du match","Meilleurs joueurs","Tirs","Cadrés","Possession",
 "Corners","Buts attendus (xG)","Clubs d’élite","Grands championnats","Autres championnats","Buts","Passes déc.","Note","Matchs",
 "{t} perd sa principale menace offensive : moins d’occasions franches.","{t} perd un titulaire habituel : composition et rythme changent.",
 "Les statistiques des joueurs apparaissent la veille du match.","Cartons jaunes"],
"tr": ["Kilit oyuncular","Eksiklerin etkisi","{p} yok ({r}). Bu sezon {g} gol, {a} asist: {t} gol katkılarının %{s}'i ve dakikaların %{m}'i.",
 "Yüksek etki","Orta etki","Düşük etki","{p} ilk 11'de yok.","Maç istatistikleri","Öne çıkanlar","Şut","İsabetli","Topla oynama",
 "Korner","Beklenen gol (xG)","Elit kulüpler","Büyük ligler","Diğer ligler","Gol","Asist","Puan","Maç",
 "{t} en büyük gol tehdidini kaybediyor: daha az net fırsat beklenir.","{t} düzenli bir as oyuncusunu kaybediyor: kadro ve ritim değişir.",
 "Oyuncu istatistikleri maçtan yaklaşık bir gün önce görünür.","Sarı kart"],
"fa": ["بازیکنان کلیدی","تأثیر غیبت‌ها","{p} غایب است ({r}). این فصل {g} گل و {a} پاس گل: {s}% از مشارکت‌های گلی {t} و {m}% از دقیقه‌ها.",
 "تأثیر زیاد","تأثیر متوسط","تأثیر کم","{p} در ترکیب اصلی نیست.","آمار بازی","بهترین بازیکنان","شوت","در چارچوب","مالکیت توپ",
 "کرنر","گل مورد انتظار (xG)","باشگاه‌های بزرگ","لیگ‌های بزرگ","لیگ‌های دیگر","گل","پاس گل","نمره","بازی",
 "{t} مهم‌ترین تهدید گلزنی‌اش را از دست می‌دهد؛ موقعیت‌های کمتری انتظار می‌رود.","{t} یک بازیکن ثابت را از دست می‌دهد؛ ترکیب و ریتم تغییر می‌کند.",
 "آمار بازیکنان حدود یک روز پیش از بازی نمایش داده می‌شود.","کارت زرد"],
"id": ["Pemain kunci","Dampak absen","{p} absen ({r}). {g} gol dan {a} assist musim ini: {s}% kontribusi gol {t} dan {m}% menit bermain.",
 "Dampak tinggi","Dampak sedang","Dampak rendah","{p} tidak masuk starting XI.","Statistik laga","Pemain terbaik","Tembakan","Tepat sasaran","Penguasaan bola",
 "Sepak pojok","Gol harapan (xG)","Klub elite","Liga besar","Liga lain","Gol","Assist","Rating","Laga",
 "{t} kehilangan ancaman gol utamanya: peluang bersih akan berkurang.","{t} kehilangan pemain inti: susunan dan ritme berubah.",
 "Statistik pemain muncul sekitar sehari sebelum laga.","Kartu kuning"],
"hi": ["मुख्य खिलाड़ी","अनुपस्थिति का असर","{p} बाहर है ({r})। इस सीज़न {g} गोल और {a} असिस्ट: {t} के गोल योगदान का {s}% और {m}% मिनट।",
 "बड़ा असर","मध्यम असर","कम असर","{p} शुरुआती एकादश में नहीं है।","मैच आँकड़े","सर्वश्रेष्ठ खिलाड़ी","शॉट","निशाने पर","कब्ज़ा",
 "कॉर्नर","अपेक्षित गोल (xG)","शीर्ष क्लब","बड़ी लीग","अन्य लीग","गोल","असिस्ट","रेटिंग","मैच",
 "{t} अपना मुख्य गोल खतरा खो रहा है: साफ़ मौके कम होंगे।","{t} एक नियमित खिलाड़ी खो रहा है: टीम और लय बदलेगी।",
 "खिलाड़ियों के आँकड़े मैच से लगभग एक दिन पहले दिखते हैं।","पीले कार्ड"],
}


def p(lang, i, **kw):
    s = P.get(lang, P["en"])[i]
    for k, v in kw.items():
        s = s.replace("{" + k + "}", str(v))
    return s


def season_of(mid):
    rows = match_data.read("fixtures", {"id": str(mid)}) or []
    for f in rows:
        if str((f.get("fixture") or {}).get("id")) == str(mid):
            return (f.get("league") or {}).get("season")
    return None


def squad(team, season):
    """Season statistics for one club, summed over its competitions."""
    out = {}
    for page in (1, 2):
        for item in match_data.read("players", {"team": str(team), "season": season, "page": page}) or []:
            pl = item.get("player") or {}
            if not pl.get("id"):
                continue
            row = out.setdefault(pl["id"], {"id": pl["id"], "name": pl.get("name") or "", "photo": pl.get("photo"),
                                            "apps": 0, "min": 0, "g": 0, "a": 0, "r": [], "pos": None})
            for st in item.get("statistics") or []:
                if str((st.get("team") or {}).get("id")) != str(team):
                    continue
                games, goals = st.get("games") or {}, st.get("goals") or {}
                row["apps"] += games.get("appearences") or 0
                row["min"] += games.get("minutes") or 0
                row["g"] += goals.get("total") or 0
                row["a"] += goals.get("assists") or 0
                row["pos"] = row["pos"] or games.get("position")
                try:
                    if games.get("rating"):
                        row["r"].append((float(games["rating"]), games.get("appearences") or 1))
                except ValueError:
                    pass
    for row in out.values():
        w = sum(n for _, n in row["r"])
        row["rating"] = round(sum(r * n for r, n in row["r"]) / w, 2) if w else None
    return [r for r in out.values() if r["apps"] or r["min"]]


def photo(url, size=40):
    ok = url and str(url).startswith("https://media.api-sports.io/")
    return (f'<img src="{escape(url, quote=True)}" alt="" width="{size}" height="{size}" loading="lazy" referrerpolicy="no-referrer" '
            f'style="border-radius:50%;background:var(--sf2);object-fit:cover;flex:none">') if ok else ""


def impact(player, team_rows):
    goals = sum(r["g"] + r["a"] for r in team_rows) or 1
    top_min = max((r["min"] for r in team_rows), default=0) or 1
    share = round((player["g"] + player["a"]) * 100 / goals)
    mins = round(player["min"] * 100 / top_min)
    level = 3 if share >= 25 or (mins >= 80 and (player["rating"] or 0) >= 7.2) else 4 if share >= 10 or mins >= 60 else 5
    return share, mins, level


def pre_section(lang, mid, home, away):
    """Key players and absence impact for an upcoming match, or '' when no data yet."""
    season = season_of(mid)
    if season is None:
        return ""
    teams = [(home, squad(home[0], season)), (away, squad(away[0], season))]
    if not any(rows for _, rows in teams):
        return f'<div class="aa-card"><h2>{escape(p(lang, 0))}</h2><p class="aa-note">{escape(p(lang, 23))}</p></div>'
    injuries = match_data.read("injuries", {"fixture": str(mid)}) or []
    lineups = match_data.read("fixtures/lineups", {"fixture": str(mid)}) or []
    starters = {str((x.get("team") or {}).get("id")): {(s.get("player") or {}).get("id") for s in x.get("startXI") or []}
                for x in lineups}
    out = []
    cards = []
    for (tid, tname), rows in teams:
        key = sorted(rows, key=lambda r: (r["g"] + r["a"], r["rating"] or 0, r["min"]), reverse=True)[:3]
        items = "".join(
            f'<li style="display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid var(--line)">{photo(r["photo"])}'
            f'<span style="flex:1;min-width:0"><b>{escape(r["name"])}</b><br><small style="color:var(--mute)">'
            f'{r["g"]} {escape(p(lang, 17))} · {r["a"]} {escape(p(lang, 18))} · {r["apps"]} {escape(p(lang, 20))}'
            f'{" · ★ " + str(r["rating"]) if r["rating"] else ""}</small></span></li>' for r in key)
        cards.append(f'<div class="aa-kv"><span>{escape(tname)}</span><ul style="list-style:none;margin:0;padding:0">{items}</ul></div>')
        by_id = {r["id"]: r for r in rows}
        out_ids = set()
        for inj in injuries:
            if str((inj.get("team") or {}).get("id")) != str(tid):
                continue
            pl = inj.get("player") or {}
            r = by_id.get(pl.get("id"))
            if not r:
                continue
            out_ids.add(r["id"])
            share, mins, level = impact(r, rows)
            note = p(lang, 21, t=tname) if share >= 25 else p(lang, 22, t=tname) if mins >= 60 else ""
            out.append((level, f'<div class="aa-kv" style="margin-bottom:8px;display:flex;gap:10px;align-items:flex-start">{photo(r["photo"],44)}<div>'
                       f'<span>{escape(p(lang, level))}</span><p class="aa-lead" style="font-size:15px">{escape(p(lang, 2, p=r["name"], r=pl.get("reason") or pl.get("type") or "—", g=r["g"], a=r["a"], s=share, t=tname, m=mins))}'
                       f'{" " + escape(note) if note else ""}</p></div></div>'))
        xi = starters.get(str(tid))
        if xi:
            for r in key:
                if r["id"] not in xi and r["id"] not in out_ids and impact(r, rows)[1] >= 60:
                    share, mins, level = impact(r, rows)
                    out.append((level, f'<div class="aa-kv" style="margin-bottom:8px;display:flex;gap:10px">{photo(r["photo"],44)}<div>'
                               f'<span>{escape(p(lang, level))}</span><p class="aa-lead" style="font-size:15px">{escape(p(lang, 6, p=r["name"]))} '
                               f'{escape(p(lang, 21, t=tname) if share >= 25 else p(lang, 22, t=tname))}</p></div></div>'))
    html = f'<div class="aa-card"><h2>{escape(p(lang, 0))}</h2><div class="aa-grid">{"".join(cards)}</div></div>'
    if out:
        html += f'<div class="aa-card"><h2>{escape(p(lang, 1))}</h2>' + "".join(h for _, h in sorted(out, key=lambda x: x[0])) + "</div>"
    return html


def post_section(lang, mid, home, away):
    stats = match_data.read("fixtures/statistics", {"fixture": str(mid)}) or []
    players = match_data.read("fixtures/players", {"fixture": str(mid)}) or []
    html = ""
    if stats:
        val = {str((s.get("team") or {}).get("id")): {x.get("type"): x.get("value") for x in s.get("statistics") or []} for s in stats}
        h, a = val.get(str(home[0]), {}), val.get(str(away[0]), {})
        rows = [(p(lang, 13), "expected_goals"), (p(lang, 9), "Total Shots"), (p(lang, 10), "Shots on Goal"),
                (p(lang, 11), "Ball Possession"), (p(lang, 12), "Corner Kicks"), (p(lang, 24), "Yellow Cards")]
        trs = "".join(f'<tr><td>{escape(str(h.get(k) if h.get(k) is not None else "—"))}</td><td style="text-align:center;color:var(--mute)">{escape(label)}</td>'
                      f'<td style="text-align:end">{escape(str(a.get(k) if a.get(k) is not None else "—"))}</td></tr>'
                      for label, k in rows if h.get(k) is not None or a.get(k) is not None)
        if trs:
            html += (f'<div class="aa-card"><h2>{escape(p(lang, 7))}</h2><table class="aa-table"><tr><td><b>{escape(home[1])}</b></td><td></td>'
                     f'<td style="text-align:end"><b>{escape(away[1])}</b></td></tr>{trs}</table></div>')
    best = []
    for team in players:
        tname = home[1] if str((team.get("team") or {}).get("id")) == str(home[0]) else away[1]
        for item in team.get("players") or []:
            st = (item.get("statistics") or [{}])[0]
            try:
                rating = float((st.get("games") or {}).get("rating") or 0)
            except ValueError:
                rating = 0
            if rating:
                pl = item.get("player") or {}
                best.append((rating, pl, tname, (st.get("goals") or {}).get("total") or 0, (st.get("goals") or {}).get("assists") or 0))
    if best:
        best.sort(key=lambda x: -x[0])
        items = "".join(f'<li style="display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid var(--line)">{photo(pl.get("photo"))}'
                        f'<span style="flex:1"><b>{escape(pl.get("name") or "")}</b><br><small style="color:var(--mute)">{escape(t)} · {g} {escape(p(lang, 17))} · {a} {escape(p(lang, 18))}</small></span>'
                        f'<b style="color:var(--acc);font-size:18px">{r:.1f}</b></li>' for r, pl, t, g, a in best[:5])
        html += f'<div class="aa-card"><h2>{escape(p(lang, 8))}</h2><ul style="list-style:none;margin:0;padding:0">{items}</ul></div>'
    return html
