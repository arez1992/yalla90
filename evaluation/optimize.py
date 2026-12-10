"""Run the frozen Phase 04 experiments against verified domestic inputs."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import datetime as dt
import hashlib
import json
from pathlib import Path
from time import process_time

import numpy as np
from scipy.optimize import minimize
from scipy.special import gammaln, softmax

import baseline

engine = baseline.model
integrity = baseline.integrity
START, END = "2019-01-01", "2023-07-01"
NAMES = ("baseline", "independent", "bounded_dc", "low_cells", "dynamic", "cold",
         "fast_decay", "slow_decay", "venue", "league_rho", "calibrated")
G = np.arange(engine.MAX_GOALS + 1)
I, J = np.meshgrid(G, G, indexing="ij")
CLASS = np.where(I > J, 0, np.where(I == J, 1, 2))
MASKS = [CLASS == i for i in range(3)] + [I + J > 2, (I > 0) & (J > 0)]
CELLS = ((0, 0), (0, 1), (1, 0), (1, 1))


def rates(fit, targets):
    weak_attack, weak_defense = fit["weak"]
    return np.array([[fit["H"] * fit["att"].get(h, weak_attack) *
                      fit["def"].get(a, weak_defense) * fit["base"],
                      fit["att"].get(a, weak_attack) *
                      fit["def"].get(h, weak_defense) * fit["base"]]
                     for h, a in targets])


def rho_limits(lam, rho):
    h, a = lam.T
    lower = -0.999 / max(h.max(), a.max())
    upper = 0.999 / max(1.0, (h * a).max())
    return np.clip(rho, lower, upper)


def grid(lam, rho=0, bias=None):
    h, a = lam.T
    marg = np.exp(G * np.log(lam[:, :, None]) - lam[:, :, None] - gammaln(G + 1))
    p = marg[:, 0, :, None] * marg[:, 1, None, :]
    if bias is None:
        p[:, 0, 0] *= 1 - h * a * rho
        p[:, 0, 1] *= 1 + h * rho
        p[:, 1, 0] *= 1 + a * rho
        p[:, 1, 1] *= 1 - rho
    else:
        for (i, j), factor in zip(CELLS, bias):
            p[:, i, j] *= factor
    return normalize(p)


def normalize(p):
    mass = p.sum(axis=(1, 2), keepdims=True)
    if not np.isfinite(p).all() or (p < 0).any() or (mass <= 0).any():
        raise ValueError("Invalid joint score grid")
    result = p / mass
    if not np.allclose(result.sum(axis=(1, 2)), 1, rtol=0, atol=1e-6):
        raise ValueError("Non-unit joint score grid")
    return result


def calibration(cache):
    probs, y = [], []
    for league in baseline.DOMESTIC:
        with (cache / f"{league}.jsonl").open() as source:
            for line in source:
                r = json.loads(line)
                if not "2015-01-01" <= r["date"] < START:
                    continue
                if r["issued_at"] is not None or r["forecast_kind"] != "historical_simulation":
                    raise ValueError("Invalid offline calibration input")
                h, a = r["y"]
                y.append(0 if h > a else 2 if h < a else 1)
                probs.append(r["p"])
    logp = np.log(np.maximum(1e-9, probs))
    y = np.array(y)

    def loss(theta):
        out = softmax(theta[0] * logp + [theta[1], theta[2], 0], axis=1)
        return -np.log(out[np.arange(len(y)), y]).mean()

    result = minimize(loss, [1, 0, 0], bounds=[(.5, 2), (-1, 1), (-1, 1)])
    if not result.success:
        raise ValueError(result.message)
    return result.x.tolist(), len(y)


def apply_calibration(p, theta):
    marginal = np.stack([p[:, mask].sum(axis=1) for mask in MASKS[:3]], axis=1)
    adjusted = softmax(theta[0] * np.log(marginal) + [theta[1], theta[2], 0], axis=1)
    return normalize(p * (adjusted / marginal)[:, CLASS])


def residual_adjustment(train, pair, expected, actual, weight, lam, prior, venue):
    pools = defaultdict(lambda: np.zeros(2))
    for (h, a), ep, rp, w in zip(train, expected, actual, weight):
        if w == 0:
            continue
        for key, obs, pred in (
            ((h, 0, 0), rp[0], ep[0]), ((a, int(venue), 0), rp[1], ep[1]),
            ((h, 0, 1), rp[1], ep[1]), ((a, int(venue), 1), rp[0], ep[0])
        ):
            pools[key] += [w * obs, w * pred]

    def factor(team, away, defense):
        obs, pred = pools[(team, away if venue else 0, defense)]
        return (obs + prior) / (pred + prior)

    return lam * np.array([[factor(h, 0, 0) * factor(a, 1, 1),
                            factor(a, 1, 0) * factor(h, 0, 1)] for h, a in pair])


def pooled_low_cells(lam, y, w):
    ph, pa = np.exp(-lam).T
    return np.array([
        (60 + np.sum(w * ((y[:, 0] == i) & (y[:, 1] == j)))) /
        (60 + np.sum(w * ph * pa * lam[:, 0] ** i * lam[:, 1] ** j))
        for i, j in CELLS
    ])


def bounded_rho(lam, target, actual, weights):
    h, a = lam.T
    low = (actual <= 1).all(axis=1)
    gh, ga = actual.T
    slope = np.where(gh == 0, np.where(ga == 0, -h * a, h), np.where(ga == 0, a, -1))
    pool = np.concatenate((lam, target))
    candidates = np.unique(rho_limits(pool, np.arange(-50, 31) / 100))
    score = np.log1p(candidates[:, None] * slope[low]) @ weights[low] - .5 * (candidates / .12) ** 2
    return candidates[score.argmax()]


def cold_rates(fit, pair, support):
    def shrink(team, side, weak):
        n = support[team]
        return 1 + n / (n + 8) * (fit[side].get(team, weak) - 1)

    wa, wd = fit["weak"]
    return np.array([[fit["H"] * shrink(h, "att", wa) * shrink(a, "def", wd) * fit["base"],
                      shrink(a, "att", wa) * shrink(h, "def", wd) * fit["base"]] for h, a in pair])


def exact_fit(train, stamp, xi):
    original = engine.XI
    try:
        engine.XI = xi
        return engine.fit(train, stamp)
    finally:
        engine.XI = original


def score_grid(p, fit, *, reference):
    probs = np.stack([p[:, mask].sum(axis=1) for mask in MASKS], axis=1)
    scores = (p.reshape(len(p), -1).shape[1] - 1 -
              p.reshape(len(p), -1)[:, ::-1].argmax(axis=1))
    # Match production's public rounding and goal-market shrinkage.
    probs[:, :3] = np.round(probs[:, :3], 3)
    probs[:, 3] = np.round(probs[:, 3], 3)
    rates_for_market = reference["rates"] if fit is None else fit["rates"]
    mean = np.array([rates_for_market["O25"], rates_for_market["BTTS"]])
    probs[:, 3:] = np.round(mean + engine.GOAL_SHRINK * (probs[:, 3:] - mean), 3)
    width = len(G)
    return np.column_stack((probs, scores // width, scores % width))


def replay(job):
    source, cache, output, league, code, theta = job
    rows, _ = baseline.load(source, code)
    seasons, windows = defaultdict(list), defaultdict(list)
    for row in rows:
        if row["date"] >= END:
            break
        seasons[row["season"]].append(row)
        if row["date"] >= START:
            day = dt.date.fromisoformat(row["date"])
            windows[(day - dt.timedelta(days=day.weekday()), row["season"])].append(row)
    by_id = {}
    with (cache / f"{league}.jsonl").open() as stream:
        for line in stream:
            r = json.loads(line)
            if START <= r["date"] < END:
                by_id[r["forecast_id"]] = r
    evidence, summaries, all_grids = [], [], []
    timings = Counter()
    for (monday, season), targets in sorted(windows.items()):
        origin = dt.datetime.combine(monday, dt.time(), dt.timezone.utc)
        cutoff = origin - dt.timedelta(days=2)
        stamp, stop = map(integrity.timestamp, (origin, cutoff))
        train = [row for year in (season - 2, season - 1, season) for row in seasons[year]
                 if row["kickoff"] < stop and integrity.eligible_result(row, cutoff, historical=True)]
        started = process_time()
        fit = engine.fit(train, stamp)
        if fit is None:
            continue
        pairs = [(r["hk"], r["ak"]) for r in targets]
        past = [(r["hk"], r["ak"]) for r in train]
        support = Counter(t for h, a in past for t in (h, a))
        age = np.array([engine._days(stamp, r["kickoff"]) for r in train])
        weight = np.exp(-engine.XI * age)
        actual = np.array([[r["hg"], r["ag"]] for r in train])
        lam, expected = rates(fit, pairs), rates(fit, past)
        rho = fit["rho"]
        base = grid(lam, rho)
        timings["baseline"] += process_time() - started
        trials = [base]
        fast, slow = None, None
        for name in NAMES[1:]:
            started = process_time()
            if name == "independent":
                p = grid(lam)
            elif name == "bounded_dc":
                p = grid(lam, bounded_rho(expected, lam, actual, weight))
            elif name == "low_cells":
                p = grid(lam, bias=pooled_low_cells(expected, actual, weight))
            elif name in ("dynamic", "venue"):
                is_venue = name == "venue"
                used = weight if is_venue else (age <= 180).astype(float)
                adjusted = residual_adjustment(past, pairs, expected, actual, used,
                                               lam, 24 if is_venue else 12, is_venue)
                p = grid(adjusted, rho_limits(adjusted, rho))
            elif name == "cold":
                adjusted = cold_rates(fit, pairs, support)
                p = grid(adjusted, rho_limits(adjusted, rho))
            elif name in ("fast_decay", "slow_decay"):
                modified = exact_fit(train, stamp, .0038 if name == "fast_decay" else .00095)
                adjusted = rates(modified, pairs)
                p = grid(adjusted, rho_limits(adjusted, modified["rho"]))
                if name == "fast_decay":
                    fast = modified
                else:
                    slow = modified
            elif name == "league_rho":
                p = grid(lam, rho_limits(lam, rho * weight.sum() / (weight.sum() + 300)))
            elif name == "calibrated":
                p = apply_calibration(base, theta)
            else:
                raise ValueError(name)
            trials.append(p)
            timings[name] += process_time() - started
        forecasts = np.stack([score_grid(p, selected, reference=fit)
                              for p, selected in zip(trials, [None] * 6 + [fast, slow] + [None] * 3)], axis=1)
        for k, row in enumerate(targets):
            h, a = pairs[k]
            key = integrity.digest(["domestic", str(league), row["date"], h, a, stamp, baseline.ENGINE_COMMIT])
            cached = by_id.pop(key)
            if cached["issued_at"] is not None or cached["forecast_kind"] != "historical_simulation":
                raise ValueError("Invalid retrospective forecast provenance")
            if (cached["feature_cutoff_at"], cached["simulated_at"], cached["y"]) != (
                    stop, stamp, [row["hg"], row["ag"]]):
                raise ValueError("Replay metadata differs")
            real = engine.predict(fit, h, a)
            values = [real["pH"], real["pD"], real["pA"], real["o25"], real["btts"],
                      *map(int, real["score"].split("-"))]
            if values != [*cached["p"], cached["o25"], cached["btts"], *map(int, cached["score"].split("-"))]:
                raise ValueError("Frozen production baseline differs from Phase 03")
            forecasts[k, 0] = values
            evidence.append({**cached, "lh": float(lam[k, 0]), "la": float(lam[k, 1]),
                             "rho": rho, "low": [float(base[k, i, j]) for i, j in CELLS],
                             "modal_draw": bool(forecasts[k, 0, 5] == forecasts[k, 0, 6]),
                             "market_rate": [fit["rates"]["O25"], fit["rates"]["BTTS"]]})
        summaries.append(forecasts)
        all_grids.append(np.stack(trials, axis=1).astype(np.float32))
    if by_id:
        raise ValueError(f"Missing {len(by_id)} frozen baseline fixtures for {league}")
    if evidence:
        np.savez(output / f"{league}.npz", metrics=np.concatenate(summaries),
                 grids=np.concatenate(all_grids))
    (output / f"{league}.json").write_text(json.dumps({"rows": evidence, "cpu": timings}))
    print(f"{league}: {len(evidence)} matched fixtures", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("phase03", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--workers", type=int, default=2)
    args = p.parse_args()
    if baseline.manifest(args.source, "domestic") != json.loads(
            (Path(__file__).parent / "domestic-manifest.json").read_text()):
        raise ValueError("Domestic snapshot hash mismatch")
    for name, expected in baseline.ENGINE_FILES.items():
        if hashlib.sha256((baseline.ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Frozen engine changed: {name}")
    args.output.mkdir()
    theta, count = calibration(args.phase03)
    (args.output / "calibration.json").write_text(json.dumps({"theta": theta, "n": count}))
    jobs = [(args.source, args.phase03, args.output, league, code, theta)
            for league, code in baseline.DOMESTIC.items()]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(replay, jobs))


if __name__ == "__main__":
    main()
