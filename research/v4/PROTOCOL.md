# V4 offline protocol

Serving reference d1eb2bd91c9a709b1cdd43f8a97c149757fe16ef is read-only.
Numeric reference is the pinned V2 goals-only Poisson–Dixon–Coles
implementation and domestic snapshot manifest. Preserve its legacy market
output and additionally compare the coherent raw joint grid.

Use a fixed every-fourth epoch-date sample of the chronological domestic
development corpus up to 2023-06-30, reserving 2017–2018 for warm-up and
training. Simulated nominal 24-hour forecast, plus a two-day embargo before
issuance for date-only results. No genuine receipt or issuance is inferred.
Use expanding half-year folds from 2019. Fit preprocessing and parameters
within each fold with a four-day training embargo. Split the last half
year of eligible training into a calibration/validation slice, using only
earlier results for training inner-grid validation predictions. Use fixed
bounded regularization with small trees. Fit temperature and convex
mixture weights on inner validation only. Report individual uncalibrated
scores, plus calibrated and ensemble grids. All test rows are paired.

Features and leave-one-group-out regression ablations are fixed before
evaluation. Do not rank or train from the external or previously examined
temporal reference cohort. Do not use any current competition's
retrospective future statistics. Report the 5,000 untouched in-domain gate
separately. For future live shadow retain the previously frozen 22–26 hour
window relative to authoritative actual kickoff, and require four weeks
and 1,000 completed fixtures, plus owner authorization.
