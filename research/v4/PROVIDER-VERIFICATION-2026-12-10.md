# V4 API-Football verification on December 10, 2026

**GO for bounded research acquisition. NO-GO for model promotion or live shadow activation.** The Cloud executor authenticated to API-Football from the existing environment credential. The provider reported an active Pro plan, a 7,500-request daily allowance and a 300-request minute limit. The initial status reported 6,833 daily requests remaining. The last response returned a daily balance of 6,742. Provider responses reflected changing quota snapshots. The local ledger kept a conservative remaining estimate of 6,611 because it carried forward the lower observed balance and individually charged each request.

The run sent **226 authenticated HTTP requests**, including seven status requests, diagnostic requests and retries of corrected queries. The private ledger charged 219 acquisition and diagnostic attempts against a 225-request cap. Its reserve was 1,700 requests, comprising the minimum 200 and an additional 1,500 for production operations. All remaining requests were left for existing use. The first catalog query for Iraq returned a country-filter error. The verified country/type query resolved provider league 542. A later stop exposed the object shape of the team-statistics endpoint. Both fixes were verified with the live provider. The acquisition resumed from successful cached responses.

## Verified data and coverage

- The catalog returned **454 competition-season entries across all 31 configured competitions**. The catalog includes seasons labeled 2010 through 2027. A catalog entry alone does not establish that completed data exists for that season.
- For the 2023, 2024 and 2025 season labels, fixture queries returned **28,659 unique fixture IDs across 93 competition-seasons**, including **28,638 terminal fixtures with regulation scores**.
- The team-statistics sample covered **41 completed fixtures**. It returned both teams' statistics for 37, genuine xG for both teams in 32, and shots, shots on target, possession and goalkeeper saves for both teams in 37. A missing xG field remains missing.
- Ten completed fixtures across five competitions were sampled for detailed coverage. The responses contained 377 player rows, including 18 goalkeeper rows with a saves value, 20 starting XIs, 19 formation values and 152 match events. These counts describe the sample, not all seasons or competitions.
- All 17 requested endpoints returned a successful response under the current credential. A historical Premier League probe returned five H2H results, one standings object, one team-statistics object, 20 player rows on the first page of two, and 10 injury rows. The same historical fixture had no odds response rows. An upcoming Premier League fixture returned odds, 15 injury rows and a provider prediction, with no lineup rows at receipt. This confirms present access, not historical pre-match availability.

[Competition and season matrix](results/provider-coverage-2026-12-10.csv) separates provider-described season flags from observed fixture and statistics counts. [Endpoint matrix](results/provider-endpoints-2026-12-10.csv) records live endpoint probes. Raw provider responses and account fields remained private.

## Enriched evaluation and promotion gates

Every new historical payload was received during this run. Genuine provider xG, player, lineup, injury, odds, event and standings data do not establish when the same values were available before a retrospective target fixture. The upcoming probe establishes modern receipt evidence for a single fixture whose result was unavailable for evaluation. The strict enriched cohort therefore has **zero eligible scored fixtures**. No enriched model was fitted, calibrated or ablated. No promotion thresholds were relaxed. The untouched gate still requires 5,000 qualifying in-domain fixtures.

The frozen goals-only development control reproduced its previously reported metrics, fold weights and parameter selections exactly on 7,507 retrospective matches. Existing market results, paired confidence intervals and ablations are in [the frozen V4 report](REPORT.md). These metrics are development evidence and do not measure the benefit of the newly acquired inputs. The minimum evidence to proceed is a cohort with independently timestamped pre-cutoff feature snapshots or availability evidence, plus regulation results. Keep the later lineup horizon separate from the primary 24-hour horizon.

## Storage, cost and verification

The local private SQLite cache contains **214 successful cached responses** and **29,387,921 payload bytes**. The database occupied **29,634,560 bytes**. The Cloud workspace had about 5.0 GB of available space. Acquisition applied a minimum free-space guard. Railway free space was not independently verified. No research payloads were written to Railway and the acquisition incurred zero additional recurring cost. No production configuration, application code, account records, live predictions or payment systems were touched.

**29 automated tests passed.** The changes preserve the original cache and historical replay, handle the provider's team-statistics response shape, and use the more conservative quota estimate when the daily remaining header is present. No deployment, shadow activation, or model promotion occurred.

The resumable cache is in the existing isolated Cloud workspace. The published results include aggregates only. To extend acquisition, use the [bounded acquisition runbook](DATA-INTEGRATION.md) with the existing credential and start with inputs for which historical availability can be independently substantiated.
