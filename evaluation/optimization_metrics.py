"""Summarize Phase 04 paired, retrospective predictions."""
import argparse
import csv
import json
from pathlib import Path
from time import process_time

import numpy as np

from optimize import CELLS, G, MASKS, NAMES, normalize
from summarize import wilson

EPS = 1e-9
FIELDS = ("acc", "log_loss", "brier", "draw_precision", "draw_recall", "draw_ece",
          "ou_acc", "ou_log_loss", "btts_acc", "btts_log_loss", "exact", "top_ece")


def accuracy_logloss(probs, hit):
    return ((probs >= .5) == hit).mean(), -np.log(np.maximum(EPS, np.where(hit, probs, 1-probs))).mean()


def reliability(probs, outcome):
    groups = np.minimum(9, (probs * 10).astype(int))
    return [{"n": int(np.sum(k)), "lower": i / 10, "p": float(probs[k].mean()),
             "observed": float(outcome[k].mean())}
            for i in range(10) if (k := groups == i).any()]


def ece(bins):
    return sum(b["n"] * abs(b["p"] - b["observed"]) for b in bins) / sum(b["n"] for b in bins)


def labels(y):
    return np.where(y[:, 0] > y[:, 1], 0, np.where(y[:, 0] == y[:, 1], 1, 2))


def stats(matrix, y, details=False):
    z = labels(y)
    p = matrix[:, :3].copy()
    p /= p.sum(axis=1, keepdims=True)
    chosen = p.argmax(axis=1)
    correct = chosen == z
    draws = z == 1
    calls = chosen == 1
    n_correct = int((draws & calls).sum())
    n_calls, n_draws = int(calls.sum()), int(draws.sum())
    top = reliability(p.max(axis=1), correct)
    draw = reliability(p[:, 1], draws)
    ou_a, ou_l = accuracy_logloss(matrix[:, 3], y.sum(axis=1) > 2)
    btts_a, btts_l = accuracy_logloss(matrix[:, 4], (y > 0).all(axis=1))
    loss = -np.log(np.maximum(EPS, p[np.arange(len(y)), z]))
    result = dict(n=len(z), acc=correct.mean(), log_loss=loss.mean(),
                  brier=((p - np.eye(3)[z]) ** 2).sum(axis=1).mean(),
                  draw_calls=n_calls, draws=n_draws, correct_draws=n_correct,
                  draw_precision=n_correct / n_calls if n_calls else None,
                  draw_recall=n_correct / n_draws if n_draws else None,
                  draw_ece=ece(draw), ou_acc=ou_a, ou_log_loss=ou_l, btts_acc=btts_a,
                  btts_log_loss=btts_l, exact=(matrix[:, 5:] == y).all(axis=1).mean(),
                  top_ece=ece(top))
    if details:
        result.update(draw_bins=draw, top_bins=top, mean_draw_probability=p[:, 1].mean(),
                      draw_precision_ci=wilson(n_correct, n_calls),
                      draw_recall_ci=wilson(n_correct, n_draws))
    return result, loss


def summarize_cohort(matrix, actual, mask):
    return stats(matrix[mask], actual[mask])[0] if mask.any() else {"n": 0}


def block_ci(delta, dates):
    month = np.array([d[:7] for d in dates])
    groups = list(np.unique(month))
    sums = np.array([delta[month == m].sum() for m in groups])
    n = np.array([(month == m).sum() for m in groups])
    picks = np.random.default_rng(2601210).integers(0, len(n), size=(1000, len(n)))
    return np.quantile(sums[picks].sum(axis=1) / n[picks].sum(axis=1), [.025, .975]).tolist()


def diagnostics(rows, baseline, actual):
    p = baseline[:, :3].copy()
    p /= p.sum(axis=1, keepdims=True)
    draw = labels(actual) == 1
    min_sep = p[:, 1] - np.maximum(p[:, 0], p[:, 2])
    balance = np.abs(np.array([r["lh"] - r["la"] for r in rows]))
    rho = np.array([r["rho"] for r in rows])
    low = np.array([r["low"] for r in rows])
    modal = np.array([r["modal_draw"] for r in rows])
    leagues = np.array([r["league"] for r in rows])

    def tab(mask):
        return dict(n=int(mask.sum()), predicted=p[mask, 1].mean(), observed=draw[mask].mean(),
                    selected=(min_sep[mask] > 0).mean(), rho_mean=rho[mask].mean())

    return {
        "balance": {label: tab(mask) for label, mask in
                    [("under_.25", balance < .25), (".25_to_.75", (balance >= .25) & (balance < .75)),
                     (".75_or_more", balance >= .75)] if mask.any()},
        "league": {league: tab(leagues == league) for league in np.unique(leagues)},
        "low_cells": {f"{i}-{j}": {"model": low[:, k].mean(),
                                   "actual": ((actual[:, 0] == i) & (actual[:, 1] == j)).mean()}
                      for k, (i, j) in enumerate(CELLS)},
        "rho_quantiles": np.quantile(rho, [0, .25, .5, .75, 1]).tolist(),
        "draw_margin_quantiles": np.quantile(min_sep[draw], [.1, .5, .9]).tolist(),
        "mean_draw_probability": p[:, 1].mean(), "draw_frequency": draw.mean(),
        "modal_draw_n": int(modal.sum()), "modal_draw_recall": (modal & draw).sum() / draw.sum(),
        "modal_draw_precision": (modal & draw).sum() / modal.sum(),
        "argmax_draw_n": int((p.argmax(axis=1) == 1).sum()),
    }


def combination(grid_dir, best):
    output = []
    for file, market_rate in grid_dir:
        with np.load(file) as stored:
            payload = stored["grids"]
        p = normalize((payload[:, 0].astype(float) + payload[:, best]) * .5)
        probs = np.stack([p[:, mask].sum(axis=1) for mask in MASKS], axis=1)
        probs[:, :4] = np.round(probs[:, :4], 3)
        probs[:, 3:] = np.round((probs[:, 3:] + market_rate) * .5, 3)
        flat = p.reshape(len(p), -1)
        modes = flat.shape[1] - 1 - flat[:, ::-1].argmax(axis=1)
        output.append(np.column_stack((probs, modes // len(G), modes % len(G))))
    return np.concatenate(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    from baseline import DOMESTIC
    rows, matrices, grid_dir = [], [], []
    cpu = {name: 0.0 for name in NAMES}
    for league in sorted(DOMESTIC):
        artifact = args.experiment / f"{league}.json"
        data = json.loads(artifact.read_text())
        for name, value in data["cpu"].items():
            cpu[name] += value
        if data["rows"]:
            file = artifact.with_suffix(".npz")
            with np.load(file) as saved:
                matrices.append(saved["metrics"])
            grid_dir.append((file, np.array([r["market_rate"] for r in data["rows"]])))
            rows.extend(data["rows"])
    if len({row["forecast_id"] for row in rows}) != len(rows):
        raise ValueError("Duplicate forecasts")
    all_models = list(np.concatenate(matrices).transpose(1, 0, 2))
    actual = np.array([row["y"] for row in rows])
    dates = [r["date"] for r in rows]
    league = np.array([r["league"] for r in rows])
    season = np.array([r["season"] for r in rows])
    support = np.array([r["support"] for r in rows])
    measurements = [stats(p, actual, details=True) for p in all_models]
    best = min(range(1, len(NAMES)), key=lambda i: measurements[i][0]["log_loss"])
    timer = process_time()
    all_models.append(combination(grid_dir, best))
    cpu["ensemble"] = process_time() - timer
    measurements.append(stats(all_models[-1], actual, details=True))
    results = {}
    args.output.mkdir()
    with (args.output / "optimization-league-season.csv").open("w") as stream:
        fields = ["model", "league", "season", "n", *FIELDS]
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for name, p, (measure, loss) in zip((*NAMES, "ensemble"), all_models, measurements):
            cold = {k: summarize_cohort(p, actual, mask) for k, mask in
                    [("zero", support == 0), ("one_to_four", (support > 0) & (support < 5)),
                     ("five_plus", support >= 5)]}
            league_stats = {key: summarize_cohort(p, actual, league == key) for key in np.unique(league)}
            results[name] = {"overall": measure, "delta_log_loss_ci": block_ci(loss-measurements[0][1], dates),
                             "cold_start": cold, "league": league_stats,
                             "stage_cpu_seconds": cpu[name], "provider_requests": 0}
            for team_league, year in sorted(set(zip(league, season))):
                m = summarize_cohort(p, actual, (league == team_league) & (season == year))
                writer.writerow({"model": name, "league": team_league, "season": year,
                                 **{k: round(m[k], 7) if isinstance(m[k], float) else m[k]
                                    for k in ["n", *FIELDS]}})
    report = {"results": results, "diagnostics": diagnostics(rows, all_models[0], actual),
              "calibration": json.loads((args.experiment / "calibration.json").read_text()),
              "ensemble_single": NAMES[best], "first": min(dates), "last": max(dates),
              "months": len({d[:7] for d in dates})}
    (args.output / "optimization-summary.json").write_text(json.dumps(report, separators=(",", ":"), sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
