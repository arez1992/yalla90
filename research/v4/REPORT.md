# YALLA90.APP Prediction Intelligence V4.0

**NO-GO for promotion.** The best development result was a validation-weighted mixture of coherent score grids. It improved 1X2 log loss by 0.000413 against a required 0.005. Its paired interval includes zero and BTTS loss increased by 0.004214 against a limit of 0.003. Keep the existing engine in service.

## Reference, dataset and integrity

The implementation is isolated under research and tests. The production serving reference is `d1eb2bd91c9a709b1cdd43f8a97c149757fe16ef`. Historical numerical comparisons use the checksum-pinned V2 goals-only Poisson–Dixon–Coles reference. Exact historical replay of production mixed-mode inputs would require actual input receipts and archived forecasts.

The checksum-pinned domestic corpus contains 169,739 records across 23 mapped competitions. The replay produced 10,901 simulated rows, including 7,507 scored forecasts across 21 competitions from 2019-01-04 to 2023-06-28. Two mapped competitions had data outside the scored cohort. Of the scored rows, seven are cold starts and 36 are thin-history cases. Each available cohort count is in [cohorts.csv](results/cohorts.csv). These are development results. No genuinely untouched in-domain fixtures or live forecasts were verified. The untouched shortfall is 5,000.

The fixed fourth-day schedule and earlier warm-up were frozen before scoring. Training expands chronologically with embargoes and an internal validation slice for calibration, tree rounds and mixture weights. The replay uses nominal 24-hour issuance with a two-day date-only result embargo. This mitigates timing ambiguity but cannot verify historical revisions or receipt times. The independent external evaluation cohort stayed outside this experiment. Private evidence code separates replay, receipts and genuine issuance and checks verified kickoff, regulation-time finals, immutable identity and result revisions. Live kickoff evidence and provider adapters still need validation before use.

## Subscription and data coverage

Production startup logs recorded 40 requests and 7,216 remaining at the observed startup. The subscription tier, current remaining quota, endpoint permissions, per-competition private cache coverage and free space on the Railway volume were unavailable for direct verification. The local work used no API-Football requests, private production data or paid service. Historical data below comes from the cached public domestic archive. Coverage counts indicate field presence, with no inferred availability timestamp.

| Endpoint or input | Verified historical coverage and treatment |
|---|---|
| Fixtures and results | 169,739 supported domestic rows, 169,068 with prior dated fixtures for both teams. Regulation results train the replay from earlier dates only. Provider identity and actual kickoff time require separate evidence. |
| Team goals, form, home and away, head-to-head, table and schedule | Derivable from eligible dated results. Replay uses team strength, venue, opponent difficulty, season, rest and congestion within tracked competitions. Missing cup, international and other fixtures limit fatigue estimates. |
| Fixture statistics and xG | Shots in 76,132 rows (44.85%), shots on target in 75,214 (44.31%). No genuine historical xG in this cohort. Shot fields describe completed matches and were excluded. Possession, passing and defensive-event history were unverified. |
| Odds | 104,269 complete home/draw/away triplets (61.43%). Capture time unverified and excluded. |
| Kickoff | 66,501 raw clock fields (39.18%). A published clock is insufficient evidence of actual kickoff or receipt. |
| Lineups, formations, squads, injuries, suspensions, player and goalkeeper data | Historical point-in-time availability and provider coverage unverified. Player and lineup impact were excluded. |
| Coaches, transfers, provider standings and predictions | Provider coverage, replay-safe timestamps and request budgets unverified. No provider prediction benchmark claimed. |
| Promotion and cross-competition strength | Sparse histories shrink toward the fitted prior. Verified cross-competition strength and promotion identities are unavailable, so no standalone cross-league adjustment is fitted. |

[Competition and field coverage](results/coverage.csv) includes per-competition counts, first and last dates and archive source codes. The cache helper accepts an injected transport, checks quota and caches receipts. It deduplicates concurrent attempts and fails closed on ambiguous interruption. No provider transport, recurring sync schedule, or live collector was activated.

## Models and results

The standalone models were the independent Poisson, raw Dixon–Coles grid, regularized opponent-aware goal-rate regression, separate calibrated ridge, Elo, regularized logistic regression, LightGBM and XGBoost. Classifier outcomes reweight score-grid cells so totals, BTTS and exact-score probabilities remain consistent. The ensemble fits nonnegative weights on inner validation and allows only components selected on that evidence. The 3,394-row warm-up showed Pearson dispersion 1.0107 and paired goal residual correlation 0.0238, insufficient support to add Negative Binomial or bivariate goal models in this run. An xG or player-impact model awaits verified data.

Metrics report paired candidate-minus-baseline loss. Negative deltas favor the candidate. ECE is fixed-bin expected calibration error. Accuracy is full coverage unless a threshold is explicitly shown.

| Model | 1X2 accuracy | 1X2 loss | Brier | O/U acc. / loss | BTTS acc. / loss | Exact | Draw precision / recall / ECE | Top ECE | Paired Δ and 95% CI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ensemble | 49.50% | 1.01187 | 0.60583 | 55.91% / 0.68462 | 54.19% / 0.69219 | 12.52% | 27.27% / 0.16% / 0.92% | 1.19% | -0.00041 [-0.00281, +0.00162] |
| baseline | 49.33% | 1.01229 | 0.60625 | 56.36% / 0.68290 | 54.71% / 0.68798 | 12.52% | 31.03% / 0.47% / 1.04% | 1.91% | +0.00000 [+0.00000, +0.00000] |
| joint_dc | 49.29% | 1.01230 | 0.60626 | 56.07% / 0.68558 | 54.47% / 0.69201 | 12.52% | 31.03% / 0.47% / 1.01% | 1.96% | +0.00001 [-0.00000, +0.00003] |
| independent_poisson | 49.27% | 1.01233 | 0.60632 | 56.07% / 0.68558 | 54.18% / 0.69231 | 12.69% | 16.67% / 0.10% / 1.84% | 1.87% | +0.00004 [-0.00094, +0.00099] |
| ridge_rates | 49.43% | 1.01270 | 0.60656 | 56.17% / 0.68518 | 54.06% / 0.69252 | 12.24% | 34.04% / 0.83% / 1.14% | 2.23% | +0.00041 [-0.00026, +0.00110] |
| logistic | 49.22% | 1.01392 | 0.60707 | 55.76% / 0.68423 | 54.38% / 0.69294 | 12.57% | 20.00% / 0.05% / 0.77% | 1.02% | +0.00163 [-0.00231, +0.00545] |
| calibrated_ridge | 49.50% | 1.01394 | 0.60707 | 56.28% / 0.68653 | 54.31% / 0.69220 | 12.24% | 40.30% / 1.40% / 1.64% | 2.61% | +0.00165 [+0.00041, +0.00299] |
| xgboost | 47.92% | 1.02463 | 0.61426 | 55.64% / 0.68286 | 53.51% / 0.68956 | 12.64% | — / 0.00% / 0.54% | 2.81% | +0.01235 [+0.00832, +0.01617] |
| lightgbm | 47.88% | 1.02488 | 0.61446 | 55.77% / 0.68258 | 53.34% / 0.68964 | 12.52% | — / 0.00% / 0.63% | 2.97% | +0.01259 [+0.00846, +0.01658] |
| elo | 47.96% | 1.04189 | 0.62600 | 53.63% / 0.69402 | 52.95% / 0.69697 | 12.27% | — / 0.00% / 0.54% | 5.18% | +0.02960 [+0.02445, +0.03477] |

## Feature ablations

Each row is a separately refitted ablation. Deltas are relative to the frozen baseline. The full ridge delta was +0.000410, so group exclusions do not support deploying additional features.

| Removed group | 1X2 loss delta | Paired 95% interval |
|---|---:|---:|
| elo | +0.000241 | [-0.000374, +0.000919] |
| opponent | +0.000509 | [-0.000195, +0.001207] |
| attack_defense | +0.000460 | [-0.000165, +0.001113] |
| form | +0.000396 | [-0.000263, +0.001066] |
| difficulty | +0.000351 | [-0.000354, +0.001042] |
| support | +0.000288 | [-0.000369, +0.000939] |
| home_advantage | +0.000275 | [-0.000389, +0.000958] |
| venue | +0.000387 | [-0.000223, +0.001018] |
| trend | +0.000285 | [-0.000308, +0.000897] |
| rest_congestion | +0.000407 | [-0.000219, +0.000991] |
| season_progress | +0.000427 | [-0.000212, +0.001084] |

## Selection, coverage and uncertainty

| Threshold | Baseline coverage / accuracy | Ensemble coverage / accuracy |
|---|---:|---:|
| 0 | 100.00% / 75.18% | 100.00% / 75.17% |
| 0.55 | 100.00% / 75.18% | 100.00% / 75.17% |
| 0.65 | 93.98% / 75.85% | 94.13% / 75.88% |
| 0.75 | 47.26% / 82.07% | 45.58% / 81.85% |
| 0.85 | 14.36% / 89.80% | 12.46% / 89.63% |

The selector compares the available event probabilities. Double chance dominates because it covers two outcomes. Neither model called a draw as its primary selection. Among 1X2 argmax calls, the baseline picked 29 draws and got nine right. The ensemble picked 11 and got three right. Actual draw prevalence was 25.78%, compared with mean probabilities of 25.19% and 25.16%, respectively. The low recall is predominantly a consequence of argmax selection, with some calibration residuals.

Double-chance accuracy at full coverage was 75.16% for the baseline and 75.30% for the ensemble. At 0.75, those figures were 82.07% at 47.26% coverage and 82.16% at 45.02% coverage. Full calibration bins, per-market selection counts, and fold weights are in [aggregate.json](results/aggregate.json). Competition, season, confidence and cold-start metrics are in [cohorts.csv](results/cohorts.csv). Small cohort results are exploratory.

## Resources, tests and deployment gates

| Measurement | Offline result |
|---|---:|
| Historical preparation | 83.83 seconds elapsed, 160.34 worker CPU seconds, 64,060 KiB peak per worker |
| Fit and score all candidates | 7.87 seconds elapsed, 7.85 CPU seconds, 220,972 KiB peak RSS |
| Serialized research rows | 6,225,487 bytes |
| Standard-library score-grid calculation | 0.085 ms/fixture over 10,000 calls, 0.843 CPU seconds, peak RSS stayed at 6,400 KiB in the microbenchmark |
| API-Football requests for V4 | 0 |
| New recurring costs | 0 |
| Automated application and research tests | 24 passed |

The inference microbenchmark covers only the grid, with rates already supplied. Full feature materialization and calibrated ensemble serving under Railway limits are unverified. Production serving overhead is unchanged because no V4 code runs in the service. The monitor can summarize the private journal, data freshness, result revisions, quota and local metrics on demand. Live alert thresholds and scheduling await separately authorized shadow deployment.

The promotion gates failed on untouched sample size, 1X2 improvement, the paired interval and BTTS loss. Brier and top-pick calibration improved, and Over/Under regression was 0.001720. Draw calibration error improved, while draw recall and precision declined. Shadow status is zero elapsed days and zero completed fixtures. Independently validate immutable pre-kickoff receipt and authoritative settlement capture before seeking approval for shadow evidence collection. Require four weeks and 1,000 completed fixtures, as well as a genuinely untouched 5,000-fixture comparison and successful performance gates before promotion.

## Reproduce

Use the checksum-pinned archive listed in `domestic-manifest.json`, with its `football-data` directory under the archive root. The manifest lines identify the data files and exact hashes. Any changed data requires a new research cohort, rather than a silent substitution.

```bash
python research/v4/coverage.py /path/to/archive-root /tmp/v4-coverage.csv
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python research/v4/materialize.py /path/to/archive-root /tmp/v4-rows.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python research/v4/experiment.py /tmp/v4-rows.json /tmp/v4-results.json
python -m unittest discover -s tests -q
```

Training used Python 3.12 with NumPy, SciPy, scikit-learn, LightGBM 4.7.0 and XGBoost 3.4.1. Install research dependencies in an isolated environment. The materialized-row digest was `068bc687873ffdebed494c857ae0641ec0aef1096ee1a322e9e0f3a7f64335e9`. For the complete temporal design see [PROTOCOL.md](PROTOCOL.md).
