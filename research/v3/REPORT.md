# V3 Phase 02 offline report

**Decision: retain the frozen baseline.** No challenger meets the promotion
gates. Do not deploy this branch or start live shadow collection without
explicit owner approval. No live forecast was issued in this phase.

## Cohort and implementation

The fixed domestic development replay scored **3,734** fixtures across **21**
leagues from **2019-01-08 to 2023-06-28**. There were **5,501** normalized
forecast rows including training and development. The preceding saved
replay and completion run produced the same input hash and identical
original model and ablation metrics. These are nominal 24-hour simulations
with a two-day result embargo. Source dates cannot certify actual kickoff
or receipt times. Already examined domestic and external fixtures were
excluded from any claim of a new holdout. The untouched in-domain count
remains **0 of 5,000**.

The [frozen protocol](PROTOCOL.md) defines the live 22–26-hour issuance
window and the nominal historical replay. Features use prior completed
fixtures and chronologically updated league-local state. Seven groups are
Elo, opponent-adjusted outcome residual, rolling goals for versus against,
recent points, opponent strength faced, support count, and league home
advantage. The evaluator defaults sparse histories toward a conservative
prior. Three fixtures had zero support for at least one club and 18 had
one to four prior matches. All evaluated feature vectors were numeric
after shrinkage. Low-support and league subgroups are descriptive.
No unverified venue or cross-league rating was added.

The archived research baseline retains its original market shrinkage and
rounding. The raw joint-grid baseline isolates the effect of coherent score
grid scoring from those legacy output adjustments. The challenger uses
fold-local standardization and a bounded, regularized Poisson rate
correction. A separate calibrated variant fits parameters on the earlier
set inside each training fold, then estimates a single grid power on the
last 182 days of eligible earlier predictions. The outer test fold stays
untouched. This variant was added on resumption and is reported alongside
the original trial. All corrected markets derive from their model's same
normalized joint grid. The Elo and logistic references were scored on the
same rows. The logistic reference redistributes grid mass by outcome class.

The live production commit and its [reference file tree entries](production-reference.txt)
remain unchanged. Production's mixed goals/xG/proxy selection can depend
on private, timestamped inputs unavailable in this workspace. An exact
historical reconstruction of the serving configuration was unavailable,
so the numeric table uses the frozen goals-only comparator.

## Aggregate market results

| Model | 1X2 acc. | 1X2 log loss | Brier | O/U acc. | O/U log loss | BTTS acc. | BTTS log loss | Exact score |
|---|---|---|---|---|---|---|---|---|
| baseline | 48.93% | 1.01606 | 0.60907 | 56.64% | 0.68418 | 54.02% | 0.69067 | 12.67% |
| raw_joint_baseline | 48.82% | 1.01609 | 0.60909 | 56.53% | 0.68753 | 53.80% | 0.69586 | 12.67% |
| challenger | 48.96% | 1.01620 | 0.60919 | 55.95% | 0.68811 | 53.64% | 0.69697 | 12.27% |
| calibrated_challenger | 48.90% | 1.01671 | 0.60942 | 56.32% | 0.68801 | 53.56% | 0.69605 | 12.37% |
| elo | 47.21% | 1.04357 | 0.62722 | 53.67% | 0.69370 | 53.35% | 0.69741 | 12.40% |
| logistic | 48.98% | 1.01697 | 0.60903 | 56.05% | 0.68626 | 53.62% | 0.69702 | 12.59% |

| Model | Δ 1X2 log loss vs baseline | Paired 95% interval | Draw precision | Draw recall | Draw ECE | Top-pick ECE |
|---|---|---|---|---|---|---|
| baseline | 0.00000 | 0.00000, 0.00000 | 35.29% | 0.62% | 0.64% | 2.79% |
| raw_joint_baseline | 0.00003 | 0.00000, 0.00005 | 35.29% | 0.62% | 0.70% | 2.64% |
| challenger | 0.00014 | -0.00050, 0.00080 | 34.48% | 1.04% | 0.37% | 2.25% |
| calibrated_challenger | 0.00065 | -0.00102, 0.00254 | 34.62% | 0.94% | 1.08% | 2.24% |
| elo | 0.02751 | 0.02043, 0.03422 | — | 0.00% | 0.45% | 5.15% |
| logistic | 0.00091 | -0.00390, 0.00571 | — | 0.00% | 1.18% | 1.30% |

Small 1X2 accuracy differences did not translate into better log loss.
The uncalibrated challenger worsened Over/Under log loss by about 0.0039
and BTTS by 0.0063 versus the frozen output. The calibrated variant also
missed both binary guardrails. The raw joint comparison shows that legacy
market shrinkage accounts for part of those gaps. Relative to the raw
grid, the uncalibrated correction still worsened both binary losses.
Neither variant achieved the required 0.005 improvement, a favorable
paired interval, improved Brier or top-pick ECE below 2 percentage points.
The calibration-bin counts and probabilities are in the aggregate JSON.

## Feature ablations

| Feature removed | 1X2 log loss | Change from full challenger | 95% interval vs frozen baseline |
|---|---|---|---|
| elo | 1.01607 | -0.00013 | -0.00061, 0.00065 |
| opponent | 1.01640 | 0.00020 | -0.00018, 0.00093 |
| attack_defense | 1.01616 | -0.00004 | -0.00041, 0.00058 |
| form | 1.01620 | -0.00000 | -0.00048, 0.00077 |
| difficulty | 1.01614 | -0.00006 | -0.00054, 0.00074 |
| support | 1.01610 | -0.00011 | -0.00060, 0.00069 |
| home_advantage | 1.01600 | -0.00020 | -0.00065, 0.00053 |

Opponent-adjusted residuals helped slightly in the full model. Removing
league home advantage or Elo lowered the full challenger's loss on this
sample. The effects were too small to select a new model. These intervals
are paired calendar-month block bootstrap intervals versus baseline
and do not establish a causal effect per feature.

The [cohort scores](cohort-scores.csv) cover every trial by league, season,
cold start, and confidence. Confidence bins use max 1X2 probability
at cutoffs 0.50 and 0.65. The [aggregate scores](aggregate-scores.json)
include the calibration bins and exact deltas.

## Provenance, resources and tests

The isolated journal records provider receipt after reading a response,
captures fixture identity and schedule revisions, and verifies regulation
scores and actual kickoff evidence. It distinguishes simulation time from
the observed completion of atomic local publication. Forecast identity
binds the model and canonical input hashes. Replay checks those hashes
and recomputes the payload. The API-Football fixture timestamp can be
scheduled time. The journal refuses to certify actual kickoff without an
explicit actual-kickoff field in captured evidence. Provider availability of
that field and wiring to a live publisher remain unverified. The journal
is isolated from customer traffic and the existing private archive.

- Replay wall time was **37.93 s**, with **67.73 CPU-s** across the parent and workers. Fitting, scoring and metric generation took **1.00 s** wall and **0.98 CPU-s**, including the inference microbenchmark.
- Parent peak RSS was **84,952 KiB** and maximum individual worker peak was **63,652 KiB**. An isolated inference-process check went from **6,400 KiB** to **59,132 KiB** after importing and scoring. The **52,732 KiB** increase exceeds the 50 MB serving target for this scientific Python implementation.
- Mean warm inference for rate correction plus grid and market aggregation was **0.073 ms per fixture** across 3,000 repetitions. This excludes collection, model fitting, and serving. Python allocations peaked at **8,912 bytes** in the warmed loop. This is separate from process RSS.
- The measured isolated journal held 1,000 synthetic forecasts with schedule and result evidence in **2,691,072 bytes**. It does not establish production growth for larger provider responses or long-term retained revisions.
- **23 automated tests passed** across the app/provenance and research suites. **Zero provider requests and $0 additional recurring costs.**

## Reproduction and next action

From the development branch with the existing Python 3.12, NumPy and
SciPy offline environment, run:

```sh
OPENBLAS_NUM_THREADS=1 python research/v3/evaluate.py DOMESTIC_CACHE /tmp/v3-scores.json
python -m unittest discover -s tests -q
OPENBLAS_NUM_THREADS=1 python -m unittest discover -s research/v3 -p 'test_*.py' -q
```

The analyzer verifies the frozen input manifest and engine SHA-256 values.
No private match-level evidence is included.

Keep the baseline. The useful next evidence milestone, subject to owner
approval, is to validate an actual-kickoff source and collect eligible
prospective records without changing live forecasts. Preserve the
**5,000 untouched in-domain fixtures**, **0.005** 1X2 loss improvement,
favorable paired 95% interval, improved Brier, maximum **0.003** binary
loss regressions, **under 2 pp** top-pick ECE and separate draw review.
A candidate would still need **four weeks and 1,000 completed fixtures,
whichever is longer**, plus explicit approval. An inference-only
deployment would also need a lighter serving implementation verified
against the same grid and RAM budget before consideration.
