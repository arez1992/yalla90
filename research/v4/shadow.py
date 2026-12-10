"""Private 24-hour paired forecast evaluation. No scheduler or public integration."""
from math import isfinite, log
from pathlib import Path
import json
import shutil
import tempfile
import zlib

from . import provenance

MIN_FREE = 128 * 1024 * 1024


def validate_grid(payload):
    grid = payload["grid"]
    if (len(grid) != 11 or any(len(row) != 11 for row in grid)
            or any(type(p) not in (int, float) or not isfinite(p) or p < 0
                   for row in grid for p in row)
            or abs(sum(map(sum, grid)) - 1) > 1e-9):
        raise ValueError("Forecast must contain a finite, normalized 11-by-11 grid")
    return grid


def capture(path, fixture, target, cutoff, inputs, baseline, challenger):
    """Capture a pair using two (model hash, scorer) tuples and one common cutoff."""
    path = Path(path).resolve()
    if baseline[0] == challenger[0]:
        raise ValueError("Distinct baseline and challenger model identities are required")
    if not path.parent.is_dir() or path.parent.stat().st_mode & 0o077:
        raise ValueError("Shadow storage requires an owner-only directory")
    if shutil.disk_usage(path.parent).free < MIN_FREE:
        raise ValueError("Insufficient private storage for shadow capture")
    with provenance.journal(path) as db, tempfile.TemporaryDirectory(dir=path.parent) as work:
        db.execute("BEGIN IMMEDIATE")
        pair = []
        for model, score in (baseline, challenger):
            def checked(data):
                payload = score(data)
                validate_grid(payload)
                return payload

            pair.append(provenance.forecast(db, fixture, cutoff, inputs, model, checked,
                                            target=target, output=Path(work) / str(len(pair))))
        return tuple(pair)


def score_grid(grid, final):
    home, away = final
    observed = 0 if home > away else 1 if home == away else 2
    one_x_two = [0.0] * 3
    over = btts = 0.0
    mode = max(((i, j) for i in range(11) for j in range(11)), key=lambda key: grid[key[0]][key[1]])
    for i, row in enumerate(grid):
        for j, probability in enumerate(row):
            one_x_two[0 if i > j else 1 if i == j else 2] += probability
            if i + j >= 3:
                over += probability
            if i and j:
                btts += probability
    double = max(((0, 1), (0, 2), (1, 2)), key=lambda pair: sum(one_x_two[j] for j in pair))
    return {
        "1x2_correct": max(range(3), key=one_x_two.__getitem__) == observed,
        "1x2_log_loss": -log(max(one_x_two[observed], 1e-15)),
        "1x2_brier": sum((p - (i == observed)) ** 2 for i, p in enumerate(one_x_two)),
        "double_chance_correct": observed in double,
        "over_correct": (over >= .5) == (home + away >= 3),
        "over_log_loss": -log(max(over if home + away >= 3 else 1 - over, 1e-15)),
        "btts_correct": (btts >= .5) == (min(home, away) > 0),
        "btts_log_loss": -log(max(btts if min(home, away) else 1 - btts, 1e-15)),
        "exact_correct": mode == tuple(final),
    }


def evaluate(db, pair, observation):
    """Score the pair only against the latest eligible revision of the same fixture."""
    if len(pair) != 2 or pair[0] == pair[1]:
        raise ValueError("Provide two distinct forecasts")
    evidence = [db.execute("SELECT fixture,cutoff,model_hash,output_hash,output FROM v3_forecasts "
                           "WHERE id=?", (key,)).fetchone() for key in pair]
    if (None in evidence or evidence[0][:2] != evidence[1][:2]
            or evidence[0][2] == evidence[1][2]):
        return None
    final = [provenance.settle(db, key, observation) for key in pair]
    if final[0] is None or final[0] != final[1]:
        return None
    results = []
    for _, _, _, output_hash, blob in evidence:
        payload = json.loads(zlib.decompress(blob))
        if provenance.digest(payload) != output_hash:
            raise ValueError("Stored forecast integrity check failed")
        results.append(score_grid(validate_grid(payload), final[0]))
    return {"observation": observation, "baseline": results[0], "challenger": results[1]}
