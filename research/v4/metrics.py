"""Paired development scoring adapted from the V2 evaluator."""
import numpy as np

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


def stats(matrix, y, details=True):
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
                      draw_base_rate=draws.mean())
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
