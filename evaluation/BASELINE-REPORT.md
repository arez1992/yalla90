# Prediction Intelligence V2.0 Phase 03

## Scope and decision

The frozen goals-only Poisson and Dixon–Coles replay evaluated **175,433 matches** in 31 league cohorts. The external final holdout contains **6,700** previously unscored fixtures, **1,700** above the 5,000-match requirement for this transfer test. The 23-league production replay reuses the Phase 01 universe. It contributed zero certifiably untouched in-domain fixtures, so the production-representative shortfall is **5,000**. The baseline is ready for further offline research. Promotion and release remain gated. No genuine live forecasts were scored in this phase.

The [frozen protocol](PROTOCOL.md) was committed locally as `59d24d2` before evaluation and the [domestic](domestic-manifest.json) and [external](final-manifest.json) source digests were committed locally as `4afb327` before opening the external evaluation. Earlier external results supply warm-up history and subsequently completed matches can enter later chronological fits. No parameters, features, thresholds or calibrators were selected using holdout scores. Only the frozen baseline was scored. Keep challenger selection and tuning confined to the domestic development cohort and freeze candidates before any final comparison. The now-reported weaknesses should be independently confirmed on a fresh in-domain cohort for promotion.

| Cohort | First scored | Last scored | N | 1X2 | O/U 2.5 | BTTS | Exact | 1X2 Brier | 1X2 log loss |
|---|---|---|---|---|---|---|---|---|---|
| All domestic | 1993-08-27 | 2026-12-09 | 168,733 | 50.55% | 55.62% | 53.96% | 12.73% | 0.6002 | 1.0037 |
| Domestic development | 1993-08-27 | 2023-06-30 | 145,091 | 50.68% | 55.46% | 53.69% | 12.70% | 0.5994 | 1.0025 |
| Domestic temporal reference | 2023-07-01 | 2026-12-09 | 23,642 | 49.76% | 56.64% | 55.58% | 12.90% | 0.6052 | 1.0112 |
| External holdout | 2023-07-03 | 2026-12-07 | 6,700 | 49.78% | 55.97% | 54.09% | 11.31% | 0.6081 | 1.0162 |

Brier is summed over the three 1X2 classes. Binary Brier uses the named event. Log loss uses natural logs. Decision metrics use argmax for 1X2, 0.5 for binary markets and the grid mode for exact score. Out-of-sample chronological performance is retrospective throughout. The totals are descriptive and use the scored match as the unit.

## Comparisons and uncertainty

| Cohort | Always home accuracy | Frequency 1X2 accuracy | Frequency Brier | Frequency log loss | Paired engine − frequency log loss (95% CI) |
|---|---|---|---|---|---|
| All domestic | 45.83% | 45.79% | 0.6422 | 1.0635 | -0.0598 [-0.0619, -0.0578] |
| Domestic development | 46.16% | 46.12% | 0.6410 | 1.0618 | -0.0593 [-0.0613, -0.0572] |
| Domestic temporal reference | 43.80% | 43.76% | 0.6498 | 1.0741 | -0.0629 [-0.0681, -0.0573] |
| External holdout | 44.57% | 44.57% | 0.6470 | 1.0698 | -0.0536 [-0.0619, -0.0449] |

| Cohort | Market | Accuracy engine / ref | Brier engine / ref | Log loss engine / ref |
|---|---|---|---|---|
| All domestic | Over 2.5 | 55.62% / 54.05% | 0.2452 / 0.2474 | 0.6834 / 0.6880 |
| All domestic | BTTS | 53.96% / 53.29% | 0.2476 / 0.2484 | 0.6884 / 0.6899 |
| Domestic development | Over 2.5 | 55.46% / 53.82% | 0.2457 / 0.2478 | 0.6844 / 0.6888 |
| Domestic development | BTTS | 53.69% / 53.01% | 0.2480 / 0.2487 | 0.6892 / 0.6906 |
| Domestic temporal reference | Over 2.5 | 56.64% / 55.46% | 0.2422 / 0.2449 | 0.6774 / 0.6829 |
| Domestic temporal reference | BTTS | 55.58% / 54.99% | 0.2453 / 0.2462 | 0.6836 / 0.6855 |
| External holdout | Over 2.5 | 55.97% / 55.12% | 0.2438 / 0.2471 | 0.6806 / 0.6874 |
| External holdout | BTTS | 54.09% / 54.18% | 0.2466 / 0.2474 | 0.6862 / 0.6879 |

Weighted league-modal exact-score reference accuracy was 11.77% domestically and 11.19% on the external holdout. All frequency and mode estimates use the same available history and recency weights as the engine. Always-home is a classification-only reference.

| Metric | Domestic 95% CI | External 95% CI |
|---|---|---|
| 1X2 accuracy | 50.28%–50.85% | 48.24%–51.17% |
| O/U 2.5 accuracy | 55.35%–55.88% | 54.47%–57.46% |
| BTTS accuracy | 53.71%–54.19% | 52.54%–55.63% |
| Exact score accuracy | 12.57%–12.91% | 10.57%–11.95% |
| 1X2 Brier | 0.5984–0.6019 | 0.6000–0.6167 |
| 1X2 log loss | 1.0012–1.0062 | 1.0050–1.0284 |

Intervals are 1,000 fixed-seed calendar-month block bootstrap replicates (380 domestic and 42 external monthly blocks). They capture sampling variability across observed months. They do not quantify unknown receipt times or future league drift. Draw and confidence subgroup intervals below use Wilson intervals and are descriptive.

## Calibration and draws

| Cohort | 1X2 top | Home | Draw | Away | Over 2.5 | BTTS | Primary tip |
|---|---|---|---|---|---|---|---|
| All domestic | 0.29% | 1.17% | 0.97% | 1.61% | 0.43% | 0.78% | 0.59% |
| Domestic development | 0.20% | 1.28% | 0.91% | 1.65% | 0.45% | 0.90% | 0.71% |
| Domestic temporal reference | 0.86% | 0.99% | 1.32% | 1.47% | 1.34% | 1.49% | 0.30% |
| External holdout | 1.23% | 1.93% | 0.82% | 2.13% | 1.02% | 1.72% | 0.33% |

Expected calibration error uses ten equal-width probability bins, weighted by bin population. Per-bin forecast means, empirical frequencies and counts for each cohort are in [summary.json](summary.json). Top-pick calibration and draw calibration measure different events.

| Cohort | Actual draws | Draw calls | Correct | Recall (95% CI) | Precision (95% CI) |
|---|---|---|---|---|---|
| All domestic | 43,804 | 1,511 | 471 | 1.08% (0.98%–1.18%) | 31.17% (28.89%–33.55%) |
| Domestic development | 37,612 | 1,259 | 391 | 1.04% (0.94%–1.15%) | 31.06% (28.56%–33.67%) |
| Domestic temporal reference | 6,192 | 252 | 80 | 1.29% (1.04%–1.60%) | 31.75% (26.31%–37.73%) |
| External holdout | 1,709 | 40 | 15 | 0.88% (0.53%–1.44%) | 37.50% (24.22%–52.97%) |

## Confidence and cold start

| Cohort | Primary tip badge | N | Mean assigned | Hit rate (95% CI) |
|---|---|---|---|---|
| All domestic | high | 70,133 | 79.42% | 79.22% (78.92%–79.52%) |
| All domestic | low | 33,208 | 62.41% | 61.08% (60.55%–61.60%) |
| All domestic | medium | 65,392 | 70.22% | 69.57% (69.22%–69.92%) |
| Domestic development | high | 60,798 | 79.45% | 79.20% (78.88%–79.52%) |
| Domestic development | low | 28,464 | 62.41% | 60.96% (60.39%–61.52%) |
| Domestic development | medium | 55,829 | 70.23% | 69.39% (69.01%–69.77%) |
| Domestic temporal reference | high | 9,335 | 79.22% | 79.37% (78.54%–80.18%) |
| Domestic temporal reference | low | 4,744 | 62.40% | 61.80% (60.41%–63.18%) |
| Domestic temporal reference | medium | 9,563 | 70.16% | 70.63% (69.71%–71.53%) |
| External holdout | high | 2,552 | 79.08% | 78.96% (77.33%–80.50%) |
| External holdout | low | 1,343 | 62.56% | 62.92% (60.30%–65.46%) |
| External holdout | medium | 2,805 | 70.01% | 69.34% (67.61%–71.02%) |

Badges use the existing thresholds below 65%, 65% to below 75%, and 75% and above. The primary tip can be double chance, a total or 1X2. Badge hit rate is therefore a separate measure from 1X2 accuracy.

| Cohort | Minimum training matches for either team | N | 1X2 | O/U 2.5 | BTTS | Exact | 1X2 Brier | 1X2 log loss |
|---|---|---|---|---|---|---|---|---|
| All domestic | 0 | 1,749 | 46.77% | 55.23% | 53.40% | 11.61% | 0.6228 | 1.0332 |
| All domestic | 5+ | 163,152 | 50.68% | 55.65% | 54.01% | 12.73% | 0.5995 | 1.0027 |
| All domestic | 1–4 | 3,832 | 46.92% | 54.57% | 51.96% | 13.15% | 0.6202 | 1.0347 |
| Domestic development | 0 | 1,531 | 46.31% | 55.45% | 52.78% | 10.91% | 0.6231 | 1.0340 |
| Domestic development | 5+ | 140,216 | 50.82% | 55.49% | 53.76% | 12.71% | 0.5986 | 1.0014 |
| Domestic development | 1–4 | 3,344 | 46.92% | 54.04% | 51.20% | 13.16% | 0.6201 | 1.0343 |
| Domestic temporal reference | 0 | 218 | 50.00% | 53.67% | 57.80% | 16.51% | 0.6211 | 1.0276 |
| Domestic temporal reference | 5+ | 22,936 | 49.82% | 56.64% | 55.52% | 12.87% | 0.6047 | 1.0105 |
| Domestic temporal reference | 1–4 | 488 | 46.93% | 58.20% | 57.17% | 13.11% | 0.6210 | 1.0374 |
| External holdout | 0 | 79 | 58.23% | 41.77% | 50.63% | 17.72% | 0.5973 | 1.0090 |
| External holdout | 5+ | 6,441 | 49.76% | 56.33% | 54.34% | 11.21% | 0.6075 | 1.0151 |
| External holdout | 1–4 | 180 | 46.67% | 49.44% | 46.67% | 12.22% | 0.6337 | 1.0562 |

Cold-start counts use exact normalized source labels, so a renamed club can appear cold. Very small groups provide descriptive evidence only.

## League, season and temporal coverage

### All domestic

| League | Scored season-label range | N | 1X2 | O/U 2.5 | BTTS | Exact | 1X2 Brier | 1X2 log loss |
|---|---|---|---|---|---|---|---|---|
| Argentine Primera División | 2012–2026 | 6,449 | 43.81% | 60.78% | 54.97% | 14.08% | 0.6416 | 1.0627 |
| Australian A-League Men | 2018–2024 | 239 | 53.56% | 62.76% | 62.34% | 10.88% | 0.6073 | 1.0187 |
| Austrian Bundesliga | 2012–2026 | 2,693 | 49.91% | 55.22% | 54.10% | 11.36% | 0.6087 | 1.0165 |
| Belgian First Division A | 1995–2026 | 8,778 | 51.86% | 54.96% | 53.68% | 11.64% | 0.5929 | 0.9946 |
| Brazilian Série A | 2012–2026 | 5,659 | 49.60% | 56.60% | 52.20% | 13.98% | 0.6122 | 1.0215 |
| Danish Superliga | 2012–2026 | 3,019 | 48.33% | 54.55% | 55.65% | 13.05% | 0.6215 | 1.0357 |
| Dutch Eredivisie | 1993–2026 | 10,114 | 54.51% | 58.35% | 55.83% | 11.49% | 0.5669 | 0.9554 |
| Egyptian Premier League | 2024–2024 | 147 | 44.90% | 59.86% | 59.18% | 11.56% | 0.6158 | 1.0208 |
| English Championship | 1993–2026 | 18,412 | 45.72% | 52.94% | 52.59% | 13.02% | 0.6358 | 1.0546 |
| English Premier League | 1993–2026 | 12,789 | 51.77% | 53.83% | 52.68% | 12.46% | 0.5905 | 0.9901 |
| French Ligue 1 | 1993–2026 | 11,914 | 49.51% | 57.45% | 53.77% | 13.26% | 0.6097 | 1.0160 |
| German Bundesliga | 1993–2026 | 10,152 | 50.01% | 56.70% | 56.09% | 12.00% | 0.6046 | 1.0109 |
| Greek Super League | 1994–2026 | 8,180 | 56.66% | 56.97% | 55.99% | 14.22% | 0.5481 | 0.9284 |
| Italian Serie A | 1993–2026 | 11,821 | 52.25% | 54.48% | 53.09% | 13.49% | 0.5881 | 0.9851 |
| Japanese J1 League | 2012–2026 | 4,655 | 46.55% | 54.67% | 53.25% | 12.18% | 0.6313 | 1.0485 |
| Mexican Liga MX | 2012–2026 | 4,775 | 46.58% | 53.11% | 53.63% | 12.75% | 0.6254 | 1.0404 |
| Moroccan Botola Pro | 2024–2024 | 160 | 52.50% | 55.00% | 53.12% | 13.12% | 0.5923 | 0.9831 |
| Portuguese Primeira Liga | 1993–2026 | 9,720 | 53.87% | 55.38% | 52.29% | 14.21% | 0.5695 | 0.9591 |
| Scottish Premiership | 1994–2026 | 7,025 | 52.46% | 54.62% | 51.89% | 12.56% | 0.5783 | 0.9730 |
| Spanish La Liga | 1993–2026 | 12,816 | 51.47% | 55.99% | 53.32% | 12.79% | 0.5940 | 0.9948 |
| Swiss Super League | 2012–2026 | 2,736 | 47.55% | 58.74% | 59.54% | 11.59% | 0.6219 | 1.0348 |
| Turkish Süper Lig | 1994–2026 | 10,173 | 52.63% | 54.17% | 53.91% | 12.10% | 0.5922 | 0.9938 |
| US Major League Soccer | 2012–2026 | 6,307 | 49.58% | 57.33% | 57.63% | 10.43% | 0.6220 | 1.0361 |

### External holdout

| League | Scored season-label range | N | 1X2 | O/U 2.5 | BTTS | Exact | 1X2 Brier | 1X2 log loss |
|---|---|---|---|---|---|---|---|---|
| China | 2023–2026 | 852 | 54.34% | 57.98% | 58.69% | 10.45% | 0.5789 | 0.9736 |
| Finland | 2023–2026 | 611 | 52.37% | 55.48% | 56.79% | 11.62% | 0.6100 | 1.0206 |
| Ireland | 2023–2026 | 609 | 44.99% | 52.05% | 47.78% | 10.18% | 0.6227 | 1.0344 |
| Norway | 2023–2026 | 860 | 53.72% | 61.16% | 57.09% | 9.88% | 0.5828 | 0.9805 |
| Poland | 2023–2026 | 1,069 | 45.37% | 54.91% | 53.98% | 11.32% | 0.6355 | 1.0559 |
| Romania | 2023–2026 | 1,101 | 46.96% | 55.22% | 51.32% | 13.71% | 0.6235 | 1.0381 |
| Russia | 2023–2026 | 740 | 53.24% | 56.08% | 56.76% | 13.78% | 0.5868 | 0.9859 |
| Sweden | 2023–2026 | 858 | 48.95% | 54.08% | 50.47% | 8.97% | 0.6151 | 1.0266 |

Season labels are start years for split-year competitions and calendar years where the competition uses one. [League-by-season CSV](league-season.csv) contains the actual splits and first and last scoring dates. League or season samples under 300 are descriptive.

| Cohort | Calendar period | N | 1X2 | O/U 2.5 | BTTS | Exact | 1X2 Brier | 1X2 log loss |
|---|---|---|---|---|---|---|---|---|
| Domestic temporal reference | 2023 | 3,398 | 49.21% | 57.47% | 54.44% | 13.83% | 0.6010 | 1.0054 |
| Domestic temporal reference | 2024 | 6,984 | 49.74% | 56.17% | 54.83% | 13.22% | 0.6053 | 1.0108 |
| Domestic temporal reference | 2025 | 7,088 | 50.11% | 56.84% | 55.98% | 12.99% | 0.6036 | 1.0094 |
| Domestic temporal reference | 2026 (through snapshot) | 6,172 | 49.69% | 56.48% | 56.59% | 11.94% | 0.6091 | 1.0168 |
| External holdout | 2023 | 1,047 | 51.48% | 53.30% | 50.53% | 10.41% | 0.5947 | 0.9963 |
| External holdout | 2024 | 1,939 | 47.81% | 55.65% | 51.21% | 11.14% | 0.6214 | 1.0354 |
| External holdout | 2025 | 1,936 | 51.29% | 58.57% | 57.90% | 11.88% | 0.5969 | 0.9998 |
| External holdout | 2026 (through snapshot) | 1,778 | 49.27% | 55.06% | 55.17% | 11.42% | 0.6137 | 1.0247 |

The 2023 rows are partial from the frozen mid-year splits. All scored calendar years, including historical development years, are preserved in the JSON summary. Changes in league and schedule mix contribute to year-to-year differences.

## Input quality and provenance

| Source count | Domestic | External incl. warm-up |
|---|---|---|
| source rows | 169,792 | 27,728 |
| no score | 49 | 0 |
| invalid | 3 | 0 |
| season date mismatch | 1 | 0 |
| outside cutoff | 0 | 0 |
| duplicates | 0 | 0 |
| conflicts | 0 | 0 |
| warmup | 1,005 | 0 |
| invalid grid | 1 | 0 |

The no-cost corpus combines season-level Football-Data CSVs, supplemental Football-Data league files and a pinned OpenFootball revision. The eight external datasets have no overlap with the Phase 01 production league list. Domestic coverage is restricted to reliable league files mapped in the manifest. No defensible matched coverage was established here for the other production competitions, including UEFA cups. Source rows include warm-up and unusable or out-of-period fixtures. Conflict counts refer to distinct fixture keys and may overlap duplicate counts. A file snapshot cannot establish complete round coverage, source write times or first-published score versions.

The feature clock is a simulated weekly origin. Session eligibility uses a two-calendar-day embargo, source date validation and the Phase 02 historical time checks. The nominal result readiness floor is derived from the match date and is not a receipt timestamp. No timestamp for historical receipt, no historical revision history, and no genuine issuance time was inferred. Same-week and future-dated scores cannot enter the fit. Exceptionally late corrections and misdated fixtures cannot be reconstructed from terminal snapshots. This report does not establish strict point-in-time availability for those rows or genuine live performance. Training and forecast markets use goals only.

## Reproduction and verification

Run from the published branch with Python 3.12 and a fresh scratch directory. The evaluator is offline after input acquisition and uses the repository engine file hashes. The pinned raw-input hashes are checked on every run. If a mutable public CSV has changed, use an archived byte-identical copy of that source. The public raw files and match-level outputs are excluded from this branch.

```bash
trial=$(mktemp -d)
python3 evaluation/fetch_inputs.py evaluation/domestic-manifest.json "$trial/domestic-input"
python3 evaluation/fetch_inputs.py evaluation/final-manifest.json "$trial/final-input"
python3 evaluation/baseline.py domestic "$trial/domestic-input" evaluation/domestic-manifest.json "$trial/domestic"
python3 evaluation/baseline.py final "$trial/final-input" evaluation/final-manifest.json "$trial/final"
python3 evaluation/summarize.py "$trial/domestic" "$trial/final" "$trial/report"
python3 -m unittest discover -s evaluation -q
python3 -m unittest discover -s tests -q
```

All 16 existing tests and four evaluation tests passed. The external holdout replayed a second time with one worker and produced byte-identical forecast and coverage files. This branch contains evaluation code and aggregate outputs only relative to the frozen Phase 02 commit.

## Phase 04 priorities and gates

1. Investigate draw calibration first. External draw recall was 0.88% with 40 calls. Check draw reliability and the low-score grid, then evaluate calibration or Dixon–Coles refinements on the domestic development folds. Require a gain in proper scoring and track draw calibration separately. An increased call rate alone is insufficient.
2. Test partial pooling and recency or dynamic team-strength candidates on development data, especially under short history. Validate the cold-start gap prospectively and report promoted teams and alias changes separately where verified.
3. Prioritize preserving 1X2 probability skill while improving totals and BTTS. The external BTTS classification was 54.09%, versus 54.18% for league frequencies. Use paired proper scores and disclose small or unstable effects. Consider more complex approaches only after the low-cost goals-only candidates earn a comparison.
4. Establish a separate untouched in-domain evaluation set of at least 5,000 fixtures with auditable availability and retain genuine pre-kickoff issuance separately. Freeze challenger selection and paired evaluation before any final comparative run. Keep the [Phase 02 gates](../FORECAST-INTEGRITY.md#retained-acceptance-criteria), including a paired 1X2 log-loss improvement of at least 0.005 with favorable 95% interval, improved Brier, no binary log-loss regression above 0.003, top-pick ECE below 2 percentage points, draw review, and shadow validation for at least four weeks and 1,000 completed fixtures. Owner approval and rollback readiness still apply.
