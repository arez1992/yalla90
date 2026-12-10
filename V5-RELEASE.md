# V5 Match Center integration checkpoint

The integration branch starts at exact production revision
`d1eb2bd91c9a709b1cdd43f8a97c149757fe16ef`. The live prediction engine,
prediction artifacts, account database, payment implementation, homepage
template and Railway configuration are preserved. The independent V4
research branch remains separate.

## Implemented

- Server-rendered, match-scoped tabs in all ten languages, with query deep
  links and the existing canonical URL. Only the selected tab is rendered,
  and language switching retains it. Existing score polling updates the
  selected fixture header without adding a provider request per visitor.
- Prematch uses existing recent, home and away form, plus cached stadium,
  referee and injuries. Summary uses verified score data and cached
  timeline and team statistics. Missing data has a localized empty state.
- The Predictions tab uses the existing access checks and cards. New Power
  calculations require an active Premium membership on the server. They
  are descriptive neutral-site Elo (initial 1500, K=20) from prior finals in
  the available competition sample, plus goals scored and conceded per
  match over up to ten results. They do not influence public forecasts.
- Success Rate reports denominators for the last up to ten eligible
  competition results per team. Line-Ups uses official positions when all
  11 grid positions are verified, falling back to a list otherwise.
  H2H shows the local competition sample and related published fixture
  links. Table reads verified match-season standings and group and
  home/away splits. It leaves unavailable splits and values blank.
- The opt-in collector has a single local lock, batch and daily limits,
  paced refresh, a 1,700-request reserve, no visitor-triggered requests,
  documented fallback to existing shared cache, and backoff after
  ambiguous errors. Isolated tests use an injected transport. Requests are
  journaled before I/O, and response receipts are appended with actual
  UTC capture time and digest. Expiry prunes only disposable cache
  entries. A 32 MiB SQLite limit and 256 MiB disk floor protect storage.
- No forecast issuance or shadow evaluation was activated. The receipt
  journal is a prerequisite for that work. A verified kickoff source,
  forecast issuance and result revision integration, season-specific
  acquisition controls, real workload soak, and evidence-retention
  operating capacity still need verification. There is no enriched model
  promotion candidate. Existing performance gates remain in force.

## Production preflight

Railway service `web` in `production` is running deployment
`2ad35fc8-2236-4f0f-a73e-d42819bbbc6e` at the expected Git commit, with
rollback available. The mounted service volume is `/app/private`.
Railway reported 0.800 GB disk usage, 0.293 GB RAM and 0.016 CPU units
in the current preflight samples. The connector result did not expose
live filesystem free space. The backup list contained snapshot
`68389dea-97b9-47da-81da-8b0c727d8f40`, labeled “Online resize to 5000MB,”
with size 495 MB. The label is not a filesystem capacity or restore
verification. No production backup was downloaded, restored or modified.
No authorized isolated snapshot restore or authenticated app database
export was available in this session.

The production `/healthz` endpoint returned HTTP 200. The provider
authenticated as Pro with 7,500 daily and 300 per minute, reporting **6,605**
daily remaining at the preflight. The preflight used one provider status
request. Existing verified provider coverage is documented on the V4
research branch. Local UI tests used explicit synthetic response fixtures
and did not call the provider. No new recurring cost was incurred.

**Deployment remains NO-GO** until a production backup can be exported and
verified with an isolated restoration or the existing volume snapshot can
be restored to an authorized isolated location and validated. Verify the
actual free disk space and test the collector on representative real traffic
before enabling it. Do not restore over the live volume. The prior one-time
waivers do not apply. Preserve the preceding deployment as the application
rollback target.

## Reproduction and continuation

From the integration branch, run
`python -m unittest discover -s tests -q`. Use the same frozen public
snapshot for both before and after local servers, with `PUBLIC_DIR` pointing
at that snapshot, different SQLite `DB_PATH` values and `PUBLIC_URL` set to
each local origin. Set `DISABLE_LIVE=1 DISABLE_GEO=1 DISABLE_SCHEDULER=1` and
leave `ENABLE_MATCH_DATA` unset. The Playwright test entry point is
`python tests/browser_match_center.py BEFORE_ORIGIN AFTER_ORIGIN`.
It expects the Villarreal–Sabah FA fixture in the snapshot and its
synthetic match-statistics, event, lineup and standings responses in an
isolated Match Center cache. Use `tests/seed_match_center.py` to create
that test-only cache.

Default production behavior is read-only Match Center rendering. Optional
collection requires setting `ENABLE_MATCH_DATA=1` only after release
verification and can be stopped by turning the flag off. Keep the private
SQLite cache on the existing private mount. Do not copy the V4 research
cache to Railway. Verify free disk with `df -Pk /app/private` through
authorized service access and monitor ledger state and collector capacity
before increasing activity. A full receipt cache intentionally fails closed.

## Verification on the published candidate

- All **24 automated tests** passed, including the existing simulated
  NOWPayments tests, registration, legal, SEO and archive tests, plus new
  quota, storage, outage, immutable receipt, lineup, missing-data and paid
  Power access checks.
- Chromium passed **320 tab checks** across the ten locales and 320, 375,
  390 and 1440 px widths. The checks included active tabs, fixture
  isolation, canonical and alternate URLs, RTL, lineup positions, Summary,
  Table, tab-preserving language switches, refresh and Back/Forward.
- With the same input snapshot, the ten homepage HTML responses were
  byte-identical after normalizing the two local origins. The data JSON,
  sitemap and robots responses were also identical after this
  normalization. The anonymous Premium and Power endpoints returned 401.
- The controlled full-page screenshot check returned **19/40 exact matches**.
  By viewport, the scores were 4/10 at 320 px, 2/10 at 375 px, 4/10 at 390
  px and 9/10 at 1440 px. This does not establish pixel-identical release
  parity. There was no homepage code or template change. The earlier
  pre-checkpoint viewport-only run returned 20/40 exact matches.
- The isolated collector smoke test sent six live provider requests for
  one existing fixture. It received and cached five fixture response
  types, recorded five immutable receipts, and ended with a conservative
  remaining quota of **6,592**. Including the separate preflight, the
  upgrade used **seven requests**. The smoke cache occupied **61,440 bytes**.
  Both cache and receipts remain in the Cloud workspace.
- The local seeded Summary endpoint measured about **45 ms p50 / 105 ms
  p95** across 40 requests during the test run. The local server process
  showed about **46.5 MiB RSS** and **2.7% CPU** at the sample. These are
  local app measurements under test workload. The Railway readings above
  are the existing production service baseline.
- Model promotion remains **NO-GO**. No genuine scored enriched cohort or
  prospective shadow run was created. The owner-authorized prerequisites
  are still required, including verified forecast chronology, a distinct
  later lineup horizon, independently verified settlement, the untouched
  5,000-fixture gate, and four weeks and 1,000 completed shadow fixtures.

Release remains **NO-GO**. Backup recoverability, actual Railway free
space, and exact homepage pixel parity are release blockers. The current
production commit and deployment were preserved.

## Release-gates follow-up

The production build can record forecasts in a separate private SQLite ledger
after publication. `ENABLE_FORECAST_EVIDENCE=1` is required and remains off.
The evidence captures the actual post-publication UTC observation, a digest
of the loaded feature snapshot, a model-code identifier, and the original
probabilities. It skips synthetic builds and fixtures at or beyond kickoff.
The primary 22–26 hour cohort, 30–90 minute baseline cohort, and other
issuances are distinct. The later cohort is not labeled lineup-aware.

Authoritative fixture observations from the Match Center collector feed
append-only settlement revisions. The journal uses regulation-time scores,
requires the same fixture, teams and competition, and requires provider
first-period start, original schedule consistency and terminal status
before accepting 24-hour settlement. A later cancellation or revision is
appended and can revoke eligibility. Settlement eligibility is independent
of feature-history qualification for model evaluation. Inputs retain their
actual observation boundary. The feature snapshot digest does not
backdate the original availability of provider features.

The collector checks actual available disk before each fetch in addition to
its existing caps. The cache and forecast ledger are capped at 32 and 16 MiB.
The previous real smoke test logged 7,757 compressed bytes across five
receipts. At 120 daily acquisitions that sample average implies about
186 KB/day of immutable receipt payloads, or roughly 372 KB/day including
the initial cached copies, before SQLite metadata. The estimate is
sample-dependent. Both stores suspend writes near capacity, pruning only
disposable cache entries. Existing account and prediction files are outside
these stores.

Production snapshot ID `68389dea-97b9-47da-81da-8b0c727d8f40` still
exists. Railway lists no isolated environment fork. Its available restore
operation stages a volume swap in the target service, so it was not used
against production. The minimum owner action is to grant read-only access
to an existing Railway shell to run
`python scripts/verify_release_volume.py /app/private` (or provide that
mount-level output), and securely provide a production SQLite backup from
the existing authenticated admin Backup function for integrity and isolated
restore verification. Keep the payload out of chat, logs, and GitHub.
The restore verification already in the repository can be run on that
private export. Do not restore into the live volume.

This follow-up used one API status request. The account returned an
active Pro plan and 6,591 requests remaining. Production and rollback
remain on the previously verified deployment and no paid resources were
added.

### Final parity and deployment decision

The independent same-origin run served byte-identical homepage documents
for all 40 language/viewport combinations. Before controlling date-strip
scroll, it produced 33/40 exact baseline/candidate captures and 32/40
exact baseline/baseline captures, establishing that a difference could
occur with unchanged application code. Geometry probes measured the
existing date carousel at different scroll offsets, including 0 versus
343 px in English and 0 versus -350 px in Arabic. The affected region
matched the date controls. Repeated modal captures alone did not eliminate
this startup scroll race.

The release harness now holds both date and league strips at the same
verified scroll position during capture, intercepting automatic centering
only in the test browser. It keeps the full page and application CSS in
the screenshot, uses the same local assets and fixed timestamp, and fails
if any comparison differs. Run
`python tests/browser_home_parity.py BEFORE_ORIGIN AFTER_ORIGIN fixed-scroll`.
It passed **40/40 exact full-page pairs** and **40/40 baseline-repeat
controls** across all ten languages and four widths. The final runtime
also produced identical homepage HTML in all ten languages. No production
homepage code or CSS was modified.

All **26 automated tests** passed. A fixed prediction input with 70
settled and four scheduled fixtures produced identical serialized public
output, Premium probabilities and archive data on both the production
reference and the follow-up. SHA-256 for each was
`8e01b92d7077a18d81986522d6cebcd0436ddd8ab33d0ac130d7bff96acd67e2`.
The eight-tab browser and Premium checks from the Match Center checkpoint
remain applicable because the follow-up does not change those templates.

A cached live provider response for the smoke fixture lacked a first
period start and final regulation score while it was in the second half.
Real settlement availability and genuine evaluation coverage therefore
remain unverified. Collection and model shadow evaluation remain off.

**Deployment remains NO-GO on the verified backup and actual mounted
free-space gates.** Homepage visual parity is cleared by the controlled
comparison. Existing production returned HTTP 200 for homepage, health,
match, sitemap and live score endpoints, and HTTP 401 for anonymous
Premium access. There is no new deployment ID because the production
branch and Railway service were preserved.
