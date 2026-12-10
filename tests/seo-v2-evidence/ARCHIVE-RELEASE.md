# SEO V2 archive release checks

**Deployment decision: NO-GO.** Railway has no listed backups or backup
schedule for production's mounted `site-data` volume. The application has a
SQLite Online Backup API download and an on-volume daily backup mechanism.
A production backup and isolated restore could not be verified with the
available access. The previous waiver was not used.

Railway reported deployment `8855ad0f-d1a1-4cd1-8c36-165d7ca19d83`
at production commit `23e13a545107d2e2e227038c30f8572e90f4567e` as
SUCCESS and rollback-capable. The live `/healthz` returned 200 with
`{"status":"ok"}`. No release, branch promotion, configuration change,
production volume mutation, real payment, or live policy publication occurred.
An application rollback would select that deployment while keeping the same
mounted volume. Restoring the data backup during ordinary application rollback
would overwrite writes made after deployment and is outside this procedure.

## Settlement and regressions

The archive gate admits a terminal FT, AET or PEN result only for the same
fixture and kickoff in the past, with a complete nonnegative integer score.
Missing evidence, explicit nonterminal status, a changed kickoff, and score
conflicts with the retained record suppress publication. Original stored picks
and historical scores are preserved. Future builds and live updates attach
verified evidence using the same existing source requests. Public snapshot
readers filter the archive before HTML, data, sitemap or localized content is
generated. The live endpoint applies the same rule. Prediction-bearing
responses use no-store. The prediction model and template are unchanged.

The captured public production snapshot held 235 historical results, including
232 formerly Premium picks. None provided sufficient terminal evidence in
the public snapshot alone. The isolated fail-closed run exposed 27
competitions, 270 localized league pages and 2,630 sitemap URLs. A separate
test with explicit synthetic terminal evidence on all 235 historical rows
served all 31 competitions, 310 localized league pages and 5,020 sitemap
URLs. This confirms behavior with eligible data and does not certify the
production rows or full production parity. Four competitions in the captured
snapshot depended entirely on those historical fixtures.

Fifteen integration and settlement tests passed. They covered status
exclusions, conflicting evidence and cache replacement, localized pages,
protected HTML and APIs, sitemap, unchanged payment processing with mocked
invoices, and legal and admin behavior. The SEO V1 Chromium suite passed
40 desktop/mobile home and match route checks, plus the no-JavaScript
check. The homepage visual and match-to-league checks used explicitly
verified test fixtures. An isolated SQLite Online Backup API copy reopened
successfully and reported `integrity_check = ok`. This was a synthetic
database. Existing provider request schedules and costs remain unchanged.

Before release, provide access to a secure production backup for an isolated
integrity/restore check. Reconcile legacy rows against the authoritative
terminal fixture status, kickoff, and final score in the existing source
cache, preserving their original values. Then repeat production-shaped
parity and all 31 competition checks before promoting the candidate.
