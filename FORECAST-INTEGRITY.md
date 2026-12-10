# Phase 02 forecast integrity

The experimental model remains the original Maher Poisson and Dixon–Coles
engine from production revision `23e13a5`. Invalid grids are rejected, with no
replacement forecast or change to model formulas. Scores must have two
nonnegative integer values and terminal status. A final result is eligible
only after its aware kickoff, a conservative 90-minute completion floor, and
its local receipt time. Date-only OpenFootball results also wait for local
midnight, and estimated kickoff times are ineligible for live issuance.
Features received after the cutoff are excluded. A date or receipt that
cannot be validated does not establish eligibility.

## Evidence on the existing volume

The private directory beside `archive.json` holds
`forecast-provenance.sqlite3`. The account and payment database has no migration.
The journal contains compressed run inputs, a digest of the deterministic
output, a digest of the code used for the run, append-only forecast issuance,
and observed result revisions. Result changes retain prior rows. An identical
refresh preserves the first validated receipt time for that revision. Stale
observations cannot replace newer recorded scores. Fixture keys include
provider namespace, provider fixture ID, league, and ordered team IDs. A
forecast ID additionally identifies the run and forecast kind.

The feature cutoff is closed after acquisition and before fitting. Live
`issued_at` is local UTC after the publication files have been replaced.
A forecast that crosses kickoff before issuance has no live journal record.
A later provider correction to kickoff can invalidate pre-kickoff eligibility.
Offline audits should recheck it against the applicable result revision.
CDN propagation and the exact time a visitor received the page are outside
this timestamp.

Historical backfills use simulated timestamps and carry no `issued_at`.
Previously stored forecasts retain their data and are classified as
`legacy_unknown` or `legacy_backfill` when first reconciled. No issuance or
feature timestamp is inferred for them. The journal keeps the captured
original legacy row, while the existing archive remains a display projection.
Future-dated legacy results are hidden and the original files are retained.
Builds and live reconciliation share an exclusive archive lock.

Journal snapshots and generated files are on the same volume but cannot be
committed in one transaction. A crash can leave a prepared run without
issuance evidence. That run must never be treated as a live forecast.
The journal and archive have no automatic retention policy in this phase.
Include them in private volume backups and measure growth during shadow testing.

## Replay and historical evaluations

The scheduler reports `forecast_run_id` on successful publication. On the
same code revision run `python predict.py --verify-replay RUN_ID` against a
copy of the private journal. Verification opens the journal read-only and
rebuilds from the saved inputs and settings. It compares the pre-publication
forecast, display and archive outputs against the recorded digest without
network calls or writes. Runtime issuance is separate from this digest.
Exact reproduction is supported on the recorded engine revision and tested
runtime. It does not prove historical feature receipt or public delivery.

Use `python predict.py --source openfootball --backtest --now TIMESTAMP` for
an explicitly retrospective goals-only benchmark using an ISO timestamp with
timezone. This is an outcome-history reconstruction. Public files do not
provide original receipt times or prior corrections. The live widget and
automatic backfills use captured receipts instead, so their coverage can
shrink at first. The current implementation excludes a corrected result from
older folds when the newer revision was received too late. It does not yet
reconstruct every historical fold from older journal revisions.

## Retained acceptance criteria

1. **Integrity.** No future-dated completed fixture in training or reported
   metrics. Score only forecasts issued before verified actual kickoff with
   feature cutoff at or before issuance. Require unique identity, traceable
   revisions, reproducible replay, and nonnegative score mass totaling one
   within `1e-6`. Keep backfill and live-archive counts distinct.
2. **Evaluation.** Freeze the goals-only baseline, cutoff, cohorts, and splits
   before tuning. Use at least 5,000 untouched fixtures and paired temporal
   block intervals. Report league, season, availability, and cold start. Treat
   league cohorts under 300 as descriptive.
3. **Promotion.** Improve paired 1X2 log loss by at least 0.005 with a
   favorable 95% interval, improve 1X2 Brier, and keep Over 2.5 and BTTS
   log-loss regressions at or below 0.003. Keep top-pick calibration error
   below two percentage points and review draw calibration separately.
4. **Release.** Shadow the candidate for at least four weeks and 1,000
   completed fixtures, whichever is longer. Check issuance, gaps, build
   timing, storage growth and request budget. Obtain owner approval and keep
   a reversible path to the current release.
