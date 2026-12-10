# Phase 04 offline research protocol

Use only the Phase 03 domestic development corpus and manifests. Fit each
fixture with the frozen weekly origin, feature cutoff, season window and
terminal-score eligibility. Score January 2019 through June 2023 across all
23 domestic cohorts. Use 2015–2018 out-of-fold development predictions only
to estimate frozen calibration parameters. Use no results from the Phase 03
temporal reference or external cohort. All scores are retrospective.

Compare the exact Phase 03 baseline with the single interventions below.
Keep the 1X2 decision rule at argmax and score probabilities independently.
Reserve untouched in-domain evaluation for a later phase.

* Independent Poisson: set Dixon–Coles rho to zero.
* Bounded Dixon–Coles: maximize weighted training score likelihood over a
  wider range subject to valid low-score cells for every training fixture
  and matchup. Use a zero-centered Gaussian penalty with scale 0.12.
* Low-score cells: replace the Dixon–Coles adjustment with geographically
  unpooled, league-specific four-cell observed-to-expected factors with a
  60-match equivalent prior toward an independent Poisson.
* Dynamic strength: adjust rates using each team's opponent-adjusted
  residuals over the last 180 days with a 12-match equivalent prior.
* Cold-start shrinkage: pull the fitted team multipliers toward league
  average according to training support with prior strength eight.
* Recency: refit with decay 0.0038 and 0.00095 as separate trials.
* Home/away: apply venue-specific attack and defense residuals with a
  24-match equivalent prior based on all available training.
* Shrunk league rho: pull league-specific baseline rho toward zero with a
  300-match equivalent prior and enforce valid cells.
* Calibration: fit pooled class offsets and temperature on 2015–2018
  baseline probabilities, using multinomial negative log likelihood.
  Reweight the corresponding score-grid regions coherently.
* Combination: after measuring the singles, blend 50% baseline grid with
  50% top-ranked eligible single grid by 1X2 log loss. For this experiment
  the pool may include a single that misses a numerical promotion gate.
  No selection based on external or temporal reference data.

Compare candidate 1X2 log loss to the baseline on identical matches with
1,000 paired calendar-month block resamples. Rank by development log loss.
Apply all Phase 02 promotion and release gates separately from ranking.
Fail rather than skip when a candidate cannot supply a valid joint grid.
