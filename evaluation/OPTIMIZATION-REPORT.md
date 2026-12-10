# Phase 04 offline model optimization

Scored **29,378** paired retrospective fixtures across **21 scored domestic leagues**, 2019-01-01 through 2023-06-30. The [frozen protocol](OPTIMIZATION-PROTOCOL.md) requested all 23 source cohorts. Morocco and Egypt had zero scored matches in this window. The external cohort and the Phase 03 temporal reference supplied no training, tuning or evaluation data.

**Best challenger:** Cold-start shrinkage, with a paired 1X2 log-loss change of -0.0010 versus the frozen baseline.

**Development gate:** No challenger met every numerical criterion. Carry the frozen baseline into Phase 05 and retain the highest-ranked challenger as an offline research comparator.

**Promotion and release:** Blocked. The 5,000 genuinely untouched in-domain matches, live shadow records and owner approval are still required. This experiment scored zero genuine live forecasts.

## Ranked comparison

| Model | 1X2 acc. | Log loss | Δ log loss [95% interval] | Brier | Draw precision | Draw recall | Draw ECE | Top ECE |
|---|---|---|---|---|---|---|---|---|
| Cold-start shrinkage | 50.15% | 1.0088 | -0.0010 [-0.0017, -0.0003] | 0.6034 | 37.21% | 0.21% | 0.55% | 0.92% |
| Baseline / best single blend | 50.06% | 1.0090 | -0.0009 [-0.0013, -0.0005] | 0.6035 | 32.31% | 0.28% | 0.44% | 0.71% |
| Calibrated joint grid | 50.12% | 1.0096 | -0.0002 [-0.0007, 0.0004] | 0.6040 | 32.17% | 0.49% | 0.46% | 1.11% |
| Low-score cells | 50.07% | 1.0098 | -0.0001 [-0.0004, 0.0002] | 0.6040 | 29.82% | 0.23% | 1.04% | 0.87% |
| Bounded Dixon–Coles | 50.00% | 1.0098 | -0.0001 [-0.0002, 0.0001] | 0.6041 | 31.88% | 0.29% | 0.68% | 0.82% |
| Shrunk league rho | 50.00% | 1.0098 | -0.0000 [-0.0002, 0.0002] | 0.6041 | 31.03% | 0.24% | 0.94% | 0.89% |
| Frozen baseline | 49.99% | 1.0098 | +0.0000 [0.0000, 0.0000] | 0.6041 | 30.93% | 0.40% | 0.49% | 0.77% |
| Independent Poisson | 49.99% | 1.0101 | +0.0003 [-0.0002, 0.0007] | 0.6042 | 28.57% | 0.13% | 1.40% | 1.05% |
| Faster decay | 49.97% | 1.0108 | +0.0009 [0.0002, 0.0017] | 0.6046 | 33.54% | 0.72% | 0.85% | 0.97% |
| Slower decay | 49.93% | 1.0108 | +0.0010 [0.0005, 0.0014] | 0.6048 | 27.78% | 0.33% | 0.50% | 0.77% |
| Venue residuals | 49.93% | 1.0112 | +0.0014 [0.0006, 0.0022] | 0.6050 | 38.07% | 0.89% | 0.85% | 1.28% |
| Dynamic strength | 49.57% | 1.0200 | +0.0102 [0.0082, 0.0121] | 0.6104 | 34.20% | 1.74% | 1.19% | 2.71% |

| Model | O/U 2.5 acc. | O/U log loss | BTTS acc. | BTTS log loss | Exact score acc. | Stage CPU s | Provider requests |
|---|---|---|---|---|---|---|---|
| Cold-start shrinkage | 56.70% | 0.6813 | 54.63% | 0.6867 | 12.65% | 0.48 | 0 |
| Baseline / best single blend | 56.65% | 0.6811 | 54.63% | 0.6868 | 12.65% | 0.21 | 0 |
| Calibrated joint grid | 56.81% | 0.6811 | 54.60% | 0.6870 | 12.71% | 0.66 | 0 |
| Low-score cells | 56.80% | 0.6812 | 54.58% | 0.6870 | 12.55% | 0.81 | 0 |
| Bounded Dixon–Coles | 56.77% | 0.6811 | 54.57% | 0.6870 | 12.55% | 1.69 | 0 |
| Shrunk league rho | 56.77% | 0.6811 | 54.55% | 0.6870 | 12.61% | 0.41 | 0 |
| Frozen baseline | 56.77% | 0.6811 | 54.57% | 0.6870 | 12.63% | 128.51 | 0 |
| Independent Poisson | 56.77% | 0.6811 | 54.46% | 0.6870 | 12.51% | 0.37 | 0 |
| Faster decay | 56.60% | 0.6815 | 54.44% | 0.6871 | 12.62% | 120.71 | 0 |
| Slower decay | 56.68% | 0.6812 | 54.60% | 0.6870 | 12.51% | 120.66 | 0 |
| Venue residuals | 56.66% | 0.6813 | 54.31% | 0.6874 | 12.51% | 21.17 | 0 |
| Dynamic strength | 56.13% | 0.6831 | 54.38% | 0.6884 | 12.28% | 5.74 | 0 |

The blend selected cold-start shrinkage only after the individual trials were scored. Every candidate was evaluated on the same matches. Paired intervals resample 53 calendar-month blocks 1,000 times. Results are development comparisons with shared fitting history. These exploratory intervals have no multiplicity adjustment.

CPU is aggregate process time for each intervention stage. The baseline stage includes weekly fitting and shared rate preparation. Refitted decay stages include a full additional fit. Other stages reuse the baseline fit. The blend stage includes reading cached grids. These are incremental research costs and exclude shared output verification and batch I/O. The forecast experiments and all calibration used zero provider requests.

## What drives low draw recall

Draws occurred in 25.61% of scored matches. Mean forecast draw probability was 25.18%. The 1X2 argmax selected a draw 97 times. The modal exact score was a draw 18,009 times, with 65.02% draw recall and 27.16% precision if interpreted as an outcome. These answer different questions. The argmax picks the largest sum of score probabilities for one outcome class. The score mode picks a single cell. A reasonable draw probability can be below both win probabilities, especially at higher combined scoring rates.

Among actual draws, the median forecast draw margin versus the stronger win class was -0.197. Fitted baseline rho had quantiles `-0.25, -0.08, -0.05, -0.01, 0.10` (min, quartiles, max). The independent-Poisson ablation and separately bounded or shrunk rho trials show the effect of the low-score correction without changing the base expected goals. Probability quality was scored before considering any decisions. No draw-specific classification threshold was optimized.

| Absolute fitted goals gap | Matches | Mean P(draw) | Observed draws | P(draw) greater than both win classes | Mean rho |
|---|---|---|---|---|---|
| .25_to_.75 | 12056 | 26.61% | 27.45% | 0.00% | -0.0439 |
| .75_or_more | 9062 | 20.66% | 20.16% | 0.00% | -0.0512 |
| under_.25 | 8260 | 28.06% | 28.91% | 1.15% | -0.0415 |

| Score cell | Mean grid probability | Observed share |
|---|---|---|
| 0-0 | 7.79% | 7.27% |
| 0-1 | 7.91% | 7.84% |
| 1-0 | 9.50% | 9.69% |
| 1-1 | 11.60% | 12.13% |

| League ID | N | Mean P(draw) | Observed draws | Mean rho |
|---|---|---|---|---|
| 119 | 933 | 25.68% | 26.47% | -0.0740 |
| 128 | 1924 | 27.93% | 29.68% | -0.0368 |
| 135 | 1710 | 24.57% | 25.26% | -0.0823 |
| 140 | 1731 | 26.49% | 27.04% | -0.0601 |
| 144 | 1222 | 23.75% | 22.50% | -0.0453 |
| 179 | 966 | 23.80% | 23.60% | -0.0047 |
| 188 | 91 | 28.10% | 21.98% | -0.2484 |
| 197 | 1087 | 26.90% | 27.87% | -0.0607 |
| 203 | 1601 | 25.74% | 25.48% | -0.0806 |
| 207 | 819 | 24.47% | 28.08% | -0.0767 |
| 218 | 869 | 23.68% | 25.32% | -0.0826 |
| 253 | 1985 | 24.22% | 25.39% | -0.0423 |
| 262 | 1468 | 25.85% | 26.36% | -0.0315 |
| 39 | 1700 | 23.83% | 22.47% | -0.0384 |
| 40 | 2460 | 25.91% | 26.18% | -0.0006 |
| 61 | 1620 | 24.95% | 25.68% | -0.0317 |
| 71 | 1640 | 27.18% | 27.74% | -0.0225 |
| 78 | 1377 | 24.49% | 24.11% | -0.1503 |
| 88 | 1303 | 22.40% | 22.41% | -0.0798 |
| 94 | 1404 | 23.76% | 23.93% | 0.0264 |
| 98 | 1468 | 25.25% | 25.48% | 0.0139 |

Per-candidate draw reliability bins, count denominators and Wilson intervals are in the machine-readable summary. Calibration bins use ten fixed probability bands. Draw precision is undefined when no draw is called.

## Cold start and coverage

Minimum team support groups contain 252 matches at zero, 509 at one to four and 28617 at five or more training matches. Cold-start shrinkage improved 1X2 log loss from 1.0236 to 1.0108 at zero support and from 1.0350 to 1.0203 at one to four. These small groups are exploratory. Exact normalized team labels can make a renamed team look new. Interpret small subgroups and league seasons below 300 as descriptive.

| Model | Zero support 1X2 log loss | 1–4 support 1X2 log loss | 5+ support 1X2 log loss |
|---|---|---|---|
| Cold-start shrinkage | 1.0108 | 1.0203 | 1.0086 |
| Baseline / best single blend | 1.0127 | 1.0231 | 1.0087 |
| Calibrated joint grid | 1.0244 | 1.0354 | 1.0091 |
| Low-score cells | 1.0210 | 1.0338 | 1.0092 |
| Bounded Dixon–Coles | 1.0229 | 1.0344 | 1.0092 |
| Shrunk league rho | 1.0220 | 1.0343 | 1.0093 |
| Frozen baseline | 1.0236 | 1.0350 | 1.0093 |
| Independent Poisson | 1.0207 | 1.0336 | 1.0096 |
| Faster decay | 1.0184 | 1.0348 | 1.0103 |
| Slower decay | 1.0262 | 1.0367 | 1.0102 |
| Venue residuals | 1.0258 | 1.0446 | 1.0105 |
| Dynamic strength | 1.0259 | 1.0517 | 1.0194 |

See the [league-by-season CSV](optimization-league-season.csv) for every candidate and the [full metrics JSON](optimization-summary.json) for pooled, league, cold-start and calibration details. Numeric league IDs use the mapping in the [Phase 03 runner](baseline.py).

## Reproduce

Use Python 3.12, NumPy 2.3.5 and SciPy 1.17.0 in an isolated research environment. Start with the published branch. The frozen manifest verifies source bytes. The runner verifies that every development reference forecast matches the original engine, fixture identity, feature cutoff, terminal score and simulated issuance. Fit data respects the weekly embargo. Date-only result readiness remains a proxy. Actual historical receipt, kickoff and revisions are unavailable for this corpus. No live issue times were inferred. The final combination caches grids at single precision.

```bash
work=$(mktemp -d)
export OPENBLAS_NUM_THREADS=1
python3 evaluation/fetch_inputs.py evaluation/domestic-manifest.json "$work/domestic-input"
python3 evaluation/baseline.py domestic "$work/domestic-input" evaluation/domestic-manifest.json "$work/baseline"
python3 evaluation/optimize.py "$work/domestic-input" "$work/baseline" "$work/experiments"
python3 evaluation/optimization_metrics.py "$work/experiments" "$work/report"
python3 -m unittest discover -s evaluation -q
python3 -m unittest discover -s tests -q
```

Calibration was fit from 25,885 earlier out-of-fold records. The inverse-temperature and home/draw offsets were 0.9877, 0.0921, 0.0540. The 819-fixture Swiss cohort produced identical forecast arrays and provenance on a second replay. Stage timing varies by machine.

All 16 existing tests and eight evaluation tests passed. The research branch changes evaluation files only.

## Phase 05

Retain the frozen baseline. Cold-start shrinkage merits a targeted research comparison because its largest gains appeared where team history was sparse. Draw calibration remains a diagnostic. The bounded Dixon–Coles and four-cell changes produced little 1X2 loss improvement, and the dynamic residual trial increased log loss by 0.0102. Leave the 1X2 decision rule fixed for probability comparisons.

Keep the [integrity and release gates](../FORECAST-INTEGRITY.md#retained-acceptance-criteria). Freeze any proposed challenger and comparison plan before accessing new in-domain results. Require the precommitted probability-score and binary-market guardrails, separate draw calibration review, genuinely pre-kickoff issuance evidence and at least 5,000 untouched in-domain matches. Shadow any qualifying candidate for at least four weeks and 1,000 completed fixtures, whichever is longer. Promotion remains an owner decision.
