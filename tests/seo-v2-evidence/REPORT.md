# SEO V2.0 verification

The development branch starts at production commit
`23e13a545107d2e2e227038c30f8572e90f4567e`. The diff is limited to
SEO rendering, routing, tests and this evidence. Homepage markup, styling,
component scripts, prediction generation, provider scheduling, payment,
account, legal and deployment code are unchanged. No production deployment,
configuration change, real payment or production database mutation was performed.

## Pages and coverage

- Existing match URLs retain their identity. They have fixture-specific localized
  metadata, breadcrumb markup, direct competition links, kickoff and result
  details, available results-based team form, home and away splits,
  head-to-head, and related fixture links. Current public and member match
  interactions continue through the existing UI.
- Competition pages are emitted only for a recognized competition with a
  fixture in the public snapshot. They use the existing brand and fonts and
  provide localized competition navigation, fixtures, results and explicitly
  free upcoming predictions. Season, logos, results-derived tables and
  statistics appear when the respective cache or snapshot supplies data.
  Cup pages omit league standings.
- Hreflang is reciprocal for each group, including Kurdish Sorani `ckb` on
  existing `/lang/ku` paths and English `x-default`. Sitemap entries target
  canonical addresses. Breadcrumb JSON-LD is separate from the existing
  match SportsEvent markup.
- The bundled test fixture yielded **5 competitions, 50 localized league
  URLs, 1,090 localized match URLs and 1,150 total sitemap entries** with
  the legal fixture unpublished. All 1,150 responded 200 at the listed
  canonical URL.
- A read-only capture from the production public snapshot dated
  **2026-12-10 02:14:49 UTC** yielded **31 competitions, 310 localized
  league URLs, 4,700 localized match URLs and 5,020 total candidate sitemap
  entries**, with unpublished legal policies. All 310 league pages returned
  200 and carried their expected canonical in the isolated server. The
  observed live V1 sitemap contained 4,710 entries. Counts vary as the
  existing snapshot updates.
- Example paths tested with the captured snapshot include
  `/match/1628073`, `/league/542`, `/lang/ar/match/1628073` and
  `/lang/ar/league/542`. These are candidate paths on the current local
  snapshot. The league routes are awaiting production approval.

## Homepage and regression checks

- **20 of 20 exact full-page pixel comparisons**, covering all ten languages
  at desktop (1440×900) and the Pixel 7 emulation. The two servers used the
  same public fixture, date, local configuration and Chromium renderer.
  Third-party browser requests were blocked for both builds. The comparison
  therefore uses the same locally available fonts in both builds.
- The same browser test completed **20 localized match → league → match
  round trips**, including RTL checks and horizontal overflow checks.
- The SEO V1 browser suite passed all **40 home and match route checks**,
  lock modal, free detail, language preference and payment fragment
  assertions. It also checked crawlable content with JavaScript disabled.
- **11 integration tests passed**, including modeled NOWPayments signatures,
  idempotent activation, authorization and premium access, legal consent and
  publication, cache-only fixture results, sitemap and noindex behavior,
  premium marker containment and all localized league routes in the fixture.
- The mobile admin browser suite verified authentication, draft save,
  explicit publication approval, version history and RTL content using a
  throwaway local database and synthetic legal details. Desktop and mobile
  browser suites each passed all 60 legal routes, ten localized registration
  and purchase-consent interfaces, language persistence and support. Invoice
  and registration browser submissions were mocked.

## Provider requests and loopback performance

Instrumented browser-facing server paths under the same fixture with
scheduled jobs disabled. V1 made **0 API-Football calls in 60 requests** and
V2 made **0 in 70 requests**, including the new league route. Outbound
HTTP attempts from the application were also zero. Existing scheduler,
provider code, subscription, infrastructure and background request budget
are unchanged. Added recurring cost is **$0**. This measures visitor-path
consumption. It does not measure the production account's full daily quota.

60 warmed loopback HTTP runs per path and version. Durations include full
response reads. Sizes were uncompressed. These are isolated samples, not
production latency guarantees.

| Page | Median V1 → V2 | p95 V1 → V2 | Bytes V1 → V2 |
|---|---:|---:|---:|
| Homepage | 10.67 → 9.78 ms | 37.78 → 31.13 ms | 193,314 → 193,315 |
| Match | 8.75 → 9.09 ms | 36.14 → 37.27 ms | 187,423 → 191,406 |
| Sitemap | 8.76 → 8.23 ms | 34.90 → 42.92 ms | 1,254,192 → 1,308,192 |
| League | 3.38 ms | 6.57 ms | 11,077 |

## Limitations and deployment decision

The cached fixture feed does not establish official standings, sanctions,
phase rules, player scorers or assists. Where enough verified cached results
exist, the regular-league results table summarizes only those results. Official
standings, scorers and assists are omitted. Missing season or team statistics,
logos and other provider details are also omitted. Production cache availability
inside the live container was not verified. Competitions without a fixture are
excluded from the sitemap and return 404.

**Deployment NO-GO pending the owner's archive decision.** The current V1
homepage results archive and public data responses already include settled
predictions that were marked Premium before kickoff. The read-only live
snapshot contained **232 such settled records**. New league pages expose
scores and explicitly free upcoming predictions only. The candidate also
strips any nonpublic fields accidentally present on a locked upcoming fixture.
The existing settled archive powers the protected homepage results UI, so
removing it would change that UI and its data. Confirm that settled predictions
may continue to be public, or authorize updating the homepage results behavior
and archive endpoints to enforce permanent confidentiality. Upcoming
Premium access is still restricted. Deploy only after this decision and
explicit owner approval.

## Evidence and reproduction

- [Desktop match screenshot](match-desktop.jpg)
- [Arabic mobile league screenshot](league-mobile-ar.jpg)

Run `python -m unittest discover -s tests -q`. Start the production and
development revisions in separate local processes with temporary database
paths, identical public fixtures, distinct PUBLIC_URL values and
DISABLE_SCHEDULER, DISABLE_GEO and DISABLE_LIVE set to 1. Then run
`python tests/browser_league_seo.py BASELINE_URL CANDIDATE_URL SCREENSHOT_DIR`
and `TEST_BASE=CANDIDATE_URL python tests/browser_seo.py`.
