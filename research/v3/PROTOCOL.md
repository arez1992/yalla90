# Frozen Phase 02 development protocol

The exact serving reference is dc11a3578c8e2967b3502eadd8a18342291f6d67.
Keep its goals versus mixed xG/proxy selection and all serving files
unchanged. The numeric experimental comparator is the Phase 03 goals-only
engine at f3eed45a6cbd07f08f7ed247cae65b4d51f71406. Historical production
mixed-mode output cannot be reconstructed without timestamped xG,
injury and configuration inputs.

Primary live target: 24 hours prior to verified actual UTC kickoff.
Allow issuance 22–26 hours before that kickoff, with feature cutoff
no later than publication. Record the scheduled kickoff as known at
issuance and adjudicate the window again after the actual kickoff is
verified. No timestamp may be inferred historically. Only regulation
scores can enter settlement.

Offline development uses the frozen domestic input manifest, dated
2017-01-01 through 2023-06-30, on every eighth epoch day (rotating
weekday) to bound refitting cost. Treat source dates as nominal
midnight, simulate issuance one day earlier and enforce an additional
two whole days of embargo before issuance. The dates cannot verify
the actual live 22–26 hour window. Fit the unchanged goals-only model
using the fixture's season and two prior season slots. Learn challenger
parameters and preprocessing from prior development forecasts only,
using January and July expanding folds beginning January 2019.
Assign same weights to all fixtures. Test the full challenger and
fixed leave-one-feature-group-out ablations, plus an Elo-based
league-average Poisson grid and regularized multinomial logistic
benchmark with joint-grid reweighting. Use no external cohort.

Use fixed classifications and paired calendar-month bootstrap.
Retain all V2 thresholds and the untouched 5,000-match in-domain,
four weeks and 1,000 fixtures shadow, and owner approval gates.
