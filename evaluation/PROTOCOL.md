# Phase 03 frozen baseline protocol

Engine: f3eed45a6cbd07f08f7ed247cae65b4d51f71406. Use production
Poisson and Dixon–Coles with xG weight zero, no injury, odds, lineup or
rest inputs. Preserve all fitted parameters and probability adjustments.
Do not tune any setting in this phase.

Freeze on Monday 00:00 of each fixture's reported calendar week at a
nominal date-only horizon of zero to six days. Train on the target's
season slot and two preceding slots, using only prior results and a
two-complete-calendar-day embargo. The minimum remains 30 fixtures.
Terminal score data must pass the Phase 02 historical checks. The dates
are source calendar dates represented on a nominal UTC axis. The
representation does not establish actual kickoff, result arrival or
historical revision times. If a receipt is absent, leave it absent.
No live issuance timestamp is assigned to a simulation. Exclude
validation failures rather than silently repairing the grid.

Use the Phase 01 public score corpus for the 23 production domestic
leagues. Before July 2023 is the development cohort. From July 2023
through December 9, 2026 is the previously examined temporal reference.
Neither is pristine after Phase 01.

The separate final holdout is every valid fixture from July 3, 2023
through December 9, 2026 in the Football-Data top divisions of China,
Finland, Ireland, Norway, Poland, Romania, Russia and Sweden, using
their earlier scores as warm-up. None of these leagues was evaluated
in Phase 01. Reserve and hash it before scoring. It is an external
domestic-league transfer cohort. Its outcomes may enter later weekly
fits as chronological history, but never model selection, calibration,
feature choices or threshold tuning. An independently verified untouched
production-league test set remains a separate release requirement.

Score argmax 1X2, probability-threshold 2.5 totals and BTTS, and the
modal score. Report summed multiclass Brier, binary Brier, natural-log
loss, fixed 10-bin ECE, draw recall and precision, the existing primary
tip badge thresholds, by-league/season metrics, and cold start where
either team is unknown to the fitted model. Pair with always-home,
chronological league event frequencies, and the weighted historical
league modal score. Resample whole calendar months for overall 95%
uncertainty. Break out smaller cohorts and disclose exclusions.

Require at least 5,000 final scored matches. If the fixed cohort falls
short, report the shortfall. All Phase 02 integrity, untouched evaluation,
promotion and shadow-release gates remain in force.
