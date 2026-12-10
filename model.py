"""Poisson (Maher) model with time decay, plus match stats computed from the same history (no extra API calls)."""
import datetime as dt, math

from forecast_integrity import eligible_result, eligible_xg, parse_time

XI = 0.0019          # time decay per day (half-life ≈ 1 year)
PRIOR = 3.0          # shrinkage toward an average team
MAX_GOALS = 10
ITER = 40
DIXON_COLES = True    # correct low-score probabilities (0-0, 1-0, 0-1, 1-1)
XG_WEIGHT = 0.0       # share of real xG in the ratings for matches that have it (set by predict.py after checking it helps)


def _days(a, b):
    return (dt.datetime.fromisoformat(a.replace("Z", "+00:00")) - dt.datetime.fromisoformat(b.replace("Z", "+00:00"))).days


def fit(matches, as_of, *, historical=True):
    cutoff = parse_time(as_of)
    if cutoff is None:
        raise ValueError("Invalid fit cutoff")
    played = [m for m in matches if eligible_result(m, cutoff, historical=historical)]
    if len(played) < 30:
        return None
    teams = sorted({m["hk"] for m in played} | {m["ak"] for m in played})
    ix = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    def eff(g, x):  # blend real goals with xG when the match has it
        return g if x is None or not XG_WEIGHT else (1 - XG_WEIGHT) * g + XG_WEIGHT * x
    rows = []
    for m in played:
        use_xg = XG_WEIGHT and eligible_xg(m, cutoff)
        rows.append((ix[m["hk"]], ix[m["ak"]], eff(m["hg"], m.get("hx") if use_xg else None),
                     eff(m["ag"], m.get("ax") if use_xg else None),
                     math.exp(-XI * max(0, _days(as_of, m["kickoff"]))), m["hg"], m["ag"]))
    tw = sum(r[4] for r in rows)
    rows7 = rows
    rows = [r[:5] for r in rows7]
    base = sum(r[4] * (r[2] + r[3]) for r in rows) / (2 * tw)
    if not math.isfinite(base) or base <= 0:
        return None
    att, dfn, H = [1.0] * n, [1.0] * n, 1.2
    for _ in range(ITER):
        num = [PRIOR * base] * n; den = [PRIOR * base] * n
        for h, a, hg, ag, w in rows:
            num[h] += w * hg; den[h] += w * H * dfn[a] * base
            num[a] += w * ag; den[a] += w * dfn[h] * base
        att = [num[i] / den[i] for i in range(n)]
        num = [PRIOR * base] * n; den = [PRIOR * base] * n
        for h, a, hg, ag, w in rows:
            num[a] += w * hg; den[a] += w * H * att[h] * base
            num[h] += w * ag; den[h] += w * att[a] * base
        dfn = [num[i] / den[i] for i in range(n)]
        H = sum(w * hg for h, a, hg, ag, w in rows) / sum(w * att[h] * dfn[a] * base for h, a, hg, ag, w in rows)
        g = math.exp(sum(math.log(v) for v in att) / n)
        att = [v / g for v in att]; dfn = [v * g for v in dfn]
    sa, sd = sorted(att), sorted(dfn)
    rho = 0.0
    if DIXON_COLES:   # pick the rho that best explains how often low scores really happened
        low = [(H * att[h] * dfn[a] * base, att[a] * dfn[h] * base, rg, ra, w) for h, a, _, _, w, rg, ra in rows7 if rg <= 1 and ra <= 1]
        best = -1e18
        for r in [x / 100 for x in range(-25, 11)]:
            ll = sum(w * math.log(max(_tau(hg, ag, lh, la, r), 1e-9)) for lh, la, hg, ag, w in low)
            ll -= tw * 0  # tau keeps the total probability close to 1; renormalised at prediction time
            if ll > best:
                best, rho = ll, r
    rates = {k: sum(w for *_, w, rg, ra in rows7 if hit(k, rg, ra)) / tw for k in TIPS + ["O05", "O45", "BTTS"]}
    return {"att": dict(zip(teams, att)), "def": dict(zip(teams, dfn)), "H": H, "base": base, "rho": rho, "rates": rates,
            "weak": (sa[n // 5], sd[-(n // 5) - 1])}


# ---- primary prediction: the one outcome (result or goals) the model backs most strongly
TIPS = ["H", "D", "A", "1X", "X2", "O15", "U15", "O25", "U25", "O35", "U35"]
TIP_MIN = 0.60        # the primary prediction must be clearly more likely than not
GOAL_SHRINK = 0.5     # goals probabilities are pulled halfway to the league's normal rate (measured: raw ones were over-confident)


def hit(k, hg, ag):
    t = hg + ag
    return {"H": hg > ag, "D": hg == ag, "A": hg < ag, "1X": hg >= ag, "X2": hg <= ag,
            "O05": t > 0, "O45": t > 4, "BTTS": hg > 0 and ag > 0,
            "O15": t > 1, "U15": t < 2, "O25": t > 2, "U25": t < 3, "O35": t > 3, "U35": t < 4}[k]


def tip_probs(p):
    ou = {round(l * 10): v for l, v in p["mk"]["ou"]}
    return {"H": p["pH"], "D": p["pD"], "A": p["pA"], "1X": p["pH"] + p["pD"], "X2": p["pD"] + p["pA"],
            "O15": ou[15], "U15": 1 - ou[15], "O25": ou[25], "U25": 1 - ou[25], "O35": ou[35], "U35": 1 - ou[35]}


def primary(p, rates):
    """Score = how far the model's probability is above how often that outcome normally happens,
    in standard deviations. This favours real insight over always picking the safest line."""
    probs = tip_probs(p)
    best, bs = None, -9
    for k, v in probs.items():
        base = min(max(rates.get(k, 0.5), 0.05), 0.95)
        if v < TIP_MIN:
            continue
        score = (v - base) / math.sqrt(base * (1 - base))
        if score > bs:
            best, bs = k, score
    if best is None:
        best = max(probs, key=probs.get)
    return {"k": best, "p": round(probs[best], 3)}


def _tau(i, j, lh, la, rho):
    if i == 0 and j == 0: return 1 - lh * la * rho
    if i == 0 and j == 1: return 1 + lh * rho
    if i == 1 and j == 0: return 1 + la * rho
    if i == 1 and j == 1: return 1 - rho
    return 1.0


def _pois(k, lam):
    try:
        return math.exp(-lam) * lam ** k / math.factorial(k)
    except OverflowError:
        return math.nan


class InvalidScoreGrid(ValueError):
    """The baseline generated an invalid probability grid."""


def predict(model, hk, ak, neutral=False, absent=(0, 0), effect=0.015):
    """absent = number of missing players (home, away); each lowers that team's attack and helps the opponent a little."""
    wa, wd = model["weak"]
    H = 1.0 if neutral else model["H"]
    lh = H * model["att"].get(hk, wa) * model["def"].get(ak, wd) * model["base"]
    la = model["att"].get(ak, wa) * model["def"].get(hk, wd) * model["base"]
    eh, ea = effect * min(absent[0], 5), effect * min(absent[1], 5)
    lh *= (1 - eh) * (1 + ea / 2)
    la *= (1 - ea) * (1 + eh / 2)
    if not all(math.isfinite(rate) and rate >= 0 for rate in (lh, la)):
        raise InvalidScoreGrid("Invalid Poisson rate")
    ph = [_pois(i, lh) for i in range(MAX_GOALS + 1)]
    pa = [_pois(j, la) for j in range(MAX_GOALS + 1)]
    pH = pD = pA = o25 = btts = 0.0
    cells = []
    rho = model.get("rho", 0.0)
    tot = 0.0
    grid = [[ph[i] * pa[j] * (_tau(i, j, lh, la, rho) if rho else 1.0) for j in range(MAX_GOALS + 1)] for i in range(MAX_GOALS + 1)]
    tot = sum(map(sum, grid))
    if not math.isfinite(tot) or tot <= 0 or any(not math.isfinite(p) or p < 0 for row in grid for p in row):
        raise InvalidScoreGrid("Invalid Dixon–Coles cell or total")
    for i in range(MAX_GOALS + 1):
        for j in range(MAX_GOALS + 1):
            p = grid[i][j] / tot
            if i > j: pH += p
            elif i == j: pD += p
            else: pA += p
            if i + j > 2: o25 += p
            if i and j: btts += p
    s = pH + pD + pA
    P = [[grid[i][j] / tot for j in range(MAX_GOALS + 1)] for i in range(MAX_GOALS + 1)]
    if not math.isclose(sum(map(sum, P)), 1.0, rel_tol=0, abs_tol=1e-6):
        raise InvalidScoreGrid("Normalized probability grid does not sum to one")
    cells = sorted(((P[i][j], i, j) for i in range(MAX_GOALS + 1) for j in range(MAX_GOALS + 1)), reverse=True)
    R = range(MAX_GOALS + 1)
    r3 = lambda x: round(x, 3)
    tot_over = lambda k: sum(P[i][j] for i in R for j in R if i + j > k)
    # first half: 44% of goals are scored before half-time (measured on 3,501 real matches)
    hh, ha = lh * 0.44, la * 0.44
    hp = [[_pois(i, hh) * _pois(j, ha) for j in range(9)] for i in range(9)]
    hts = sum(map(sum, hp))
    if not math.isfinite(hts) or hts <= 0:
        raise InvalidScoreGrid("Invalid half-time probability grid")
    ht = {"pH": r3(sum(hp[i][j] for i in range(9) for j in range(9) if i > j) / hts),
          "pD": r3(sum(hp[i][i] for i in range(9)) / hts),
          "pA": r3(sum(hp[i][j] for i in range(9) for j in range(9) if i < j) / hts),
          "o05": r3(1 - hp[0][0] / hts), "o15": r3(1 - (hp[0][0] + hp[1][0] + hp[0][1]) / hts)}
    mk = {
        "ou": [[k + 0.5, r3(tot_over(k))] for k in range(5)],                     # total goals over 0.5 ... 4.5
        "hs": [r3(sum(P[i][j] for i in R for j in R if i > 0)), r3(sum(P[i][j] for i in R for j in R if i > 1))],  # home scores, 2+
        "as": [r3(sum(P[i][j] for i in R for j in R if j > 0)), r3(sum(P[i][j] for i in R for j in R if j > 1))],  # away scores, 2+
        "cs": [r3(sum(P[i][0] for i in R)), r3(sum(P[0][j] for j in R))],          # clean sheet home, away
        "m2": [r3(sum(P[i][j] for i in R for j in R if i - j >= 2)), r3(sum(P[i][j] for i in R for j in R if j - i >= 2))],
        "ht": ht,
    }
    rt = model.get("rates") or {}
    cal = lambda v, key: rt[key] + GOAL_SHRINK * (v - rt[key]) if key in rt else v
    mk["ou"] = [[l, r3(cal(v, f"O{int(l * 10):02d}"))] for l, v in mk["ou"]]
    o25 = mk["ou"][2][1]
    btts = cal(btts, "BTTS")
    out = {"xh": round(lh, 2), "xa": round(la, 2),
            "pH": round(pH / s, 3), "pD": round(pD / s, 3), "pA": round(pA / s, 3),
            "o25": round(o25, 3), "btts": round(btts, 3),
            "score": f"{cells[0][1]}-{cells[0][2]}",
            "top": [[f"{i}-{j}", round(p, 3)] for p, i, j in cells[:5]],
            "mk": mk,
            "known": hk in model["att"] and ak in model["att"]}
    out["tip"] = primary(out, model.get("rates", {}))
    return out


# --------------------------------------------------------------- stats from history
class Stats:
    def __init__(self, matches):
        self.played = sorted([m for m in matches if m["hg"] is not None], key=lambda m: m["kickoff"])
        self.by_team = {}
        for m in self.played:
            self.by_team.setdefault(m["hk"], []).append(m)
            self.by_team.setdefault(m["ak"], []).append(m)

    def recent(self, t, before, n):
        return [m for m in self.by_team.get(t, []) if m["kickoff"] < before][-n:]

    @staticmethod
    def _res(m, t):
        gf, ga = (m["hg"], m["ag"]) if m["hk"] == t else (m["ag"], m["hg"])
        return gf, ga, "W" if gf > ga else "D" if gf == ga else "L"

    def form(self, t, before):
        return "".join(self._res(m, t)[2] for m in self.recent(t, before, 5))

    def averages(self, t, before):
        ms = self.recent(t, before, 10)
        if not ms:
            return None
        r = [self._res(m, t) for m in ms]
        n = len(r)
        xs = [((m["hx"], m["ax"]) if m["hk"] == t else (m["ax"], m["hx"])) for m in ms if m.get("hx") is not None]
        xg = {"xgf": round(sum(x[0] for x in xs) / len(xs), 2), "xga": round(sum(x[1] for x in xs) / len(xs), 2)} if len(xs) >= 3 else {}
        return {**xg, "n": n, "gf": round(sum(x[0] for x in r) / n, 2), "ga": round(sum(x[1] for x in r) / n, 2),
                "cs": round(sum(x[1] == 0 for x in r) / n, 2),
                "o25": round(sum(x[0] + x[1] > 2 for x in r) / n, 2),
                "btts": round(sum(x[0] > 0 and x[1] > 0 for x in r) / n, 2)}

    def h2h(self, a, b, before, names):
        out = []
        for m in reversed(self.by_team.get(a, [])):
            if m["kickoff"] >= before or {m["hk"], m["ak"]} != {a, b}:
                continue
            out.append({"d": m["kickoff"][:10], "h": names.get(m["hk"], m["home"]), "a": names.get(m["ak"], m["away"]),
                        "hk": m["hk"], "hg": m["hg"], "ag": m["ag"]})
            if len(out) == 5:
                break
        return out

    def table(self, matches, league, season):
        """League table from results (points, goal difference, goals for)."""
        T = {}
        for m in matches:
            if m["league"] != league or m["season"] != season or m["hg"] is None:
                continue
            for t, gf, ga in ((m["hk"], m["hg"], m["ag"]), (m["ak"], m["ag"], m["hg"])):
                r = T.setdefault(t, [0, 0, 0, 0])  # pts, played, gf, ga
                r[0] += 3 if gf > ga else 1 if gf == ga else 0
                r[1] += 1; r[2] += gf; r[3] += ga
        order = sorted(T.items(), key=lambda kv: (-kv[1][0], -(kv[1][2] - kv[1][3]), -kv[1][2]))
        return {t: {"rank": i + 1, "pts": v[0], "pl": v[1], "of": len(order)} for i, (t, v) in enumerate(order)}


# --------------------------------------------------------------- backtest
def backtest(matches, leagues, days=180, *, as_of, historical=True):
    played = sorted([m for m in matches if eligible_result(m, as_of, historical=historical)
                     and leagues.get(m["league"], {}).get("kind") == "league"],
                    key=lambda m: m["kickoff"])
    if not played:
        return None
    end = dt.datetime.fromisoformat(played[-1]["kickoff"].replace("Z", "+00:00"))
    start = end - dt.timedelta(days=days)
    by_league = {}
    for m in played:
        by_league.setdefault(m["league"], []).append(m)
    n = hits = o_hit = t_hit = 0; brier = 0.0; ll = 0.0; home_wins = 0; recent = []; by_tip = {}
    week = start
    while week <= end:
        nxt = week + dt.timedelta(days=7)
        w0, w1 = week.strftime("%Y-%m-%dT%H:%M:%SZ"), nxt.strftime("%Y-%m-%dT%H:%M:%SZ")
        for lid, lm in by_league.items():
            target = [m for m in lm if w0 <= m["kickoff"] < w1]
            if not target:
                continue
            model = fit(lm, w0, historical=historical)
            if not model:
                continue
            for m in target:
                try:
                    p = predict(model, m["hk"], m["ak"])
                except InvalidScoreGrid:
                    continue
                res = "H" if m["hg"] > m["ag"] else "D" if m["hg"] == m["ag"] else "A"
                pick = max(("H", p["pH"]), ("D", p["pD"]), ("A", p["pA"]), key=lambda x: x[1])[0]
                n += 1; hits += pick == res; home_wins += res == "H"
                tk = p["tip"]["k"]; ok = hit(tk, m["hg"], m["ag"]); t_hit += ok
                bt = by_tip.setdefault(tk, [0, 0]); bt[0] += 1; bt[1] += ok
                o_hit += (p["o25"] >= 0.5) == (m["hg"] + m["ag"] > 2)
                brier += sum((p["p" + k] - (res == k)) ** 2 for k in "HDA")
                ll -= math.log(max(p["p" + res], 1e-9))
                recent.append({"home": m["home"], "away": m["away"], "hk": m["hk"], "ak": m["ak"], "kickoff": m["kickoff"],
                               "hg": m["hg"], "ag": m["ag"], "pick": pick, "res": res, "p": p["p" + pick], "tip": p["tip"],
                               "forecast_kind": "historical_simulation", "simulated_at": w0, "feature_cutoff_at": w0})
        week = nxt
    if not n:
        return None
    recent.sort(key=lambda r: r["kickoff"])
    return {"n": n, "acc": round(hits / n, 3), "tip_acc": round(t_hit / n, 3),
            "by_tip": {k: [v[0], round(v[1] / v[0], 3)] for k, v in sorted(by_tip.items(), key=lambda kv: -kv[1][0])}, "over_acc": round(o_hit / n, 3), "brier": round(brier / n, 4), "logloss": round(ll / n, 4),
            "home_baseline": round(home_wins / n, 3), "from": start.date().isoformat(), "to": end.date().isoformat(),
            "recent": recent[-40:]}
