# V4.0 API-Football data integration

## Outcome

**NO-GO for enriched-model promotion or live shadow activation.** The isolated
executor had no securely configured `API_FOOTBALL_KEY`. The actual command
exited before initializing a request. The production application also supports
reading the credential through its admin-managed settings, which are not
available in this isolated runtime. The minimum owner action is to inject the
existing credential into this development executor as the secret
`API_FOOTBALL_KEY`. Do not paste it in chat or commit it to the repository.

Zero provider requests were sent. There is no verified live subscription tier,
daily allowance, remaining quota, minute limit, endpoint permission, season
listing, enriched sample, or Railway free-space measurement for this run. No
production deployment, config change, database write, or additional recurring
cost occurred. Production reference `d1eb2bd91c9a709b1cdd43f8a97c149757fe16ef`
was verified against GitHub.

## Coverage and data rule

`config.LEAGUES` defines 31 catalog entries, including one unresolved provider
ID for Iraq. Before provider access, live coverage for every competition and
season is unverified. The catalog command emits one row per provider-reported
competition and season, with the provider's feature flags kept distinct from
evidence returned by actual probes. It refuses to choose among ambiguous
competition identities. Existing domestic goals-only coverage remains in
[coverage.csv](results/coverage.csv).

| Endpoint | Capability to check with the authorized credential | Current evidence |
|---|---|---|
| /status | Active plan, daily use, quota and minute limits | Local synthetic response only |
| /leagues | Supported competition identity, season listing and feature flags | Local configured roster only |
| /fixtures | League/season acquisition, fixture identity, schedule and terminal score | No provider records acquired |
| /fixtures/statistics | xG, shots, shots on goal, possession and goalkeeper saves | Parser and cutoff tested with synthetic data |
| /fixtures/players, /players | Fixture player contributions and seasonal history | Unverified |
| /fixtures/lineups, /players/squads | Lineups, formations and squad depth | Unverified |
| /fixtures/events, /fixtures/headtohead | Event evidence and historical results | Unverified |
| /teams/statistics, /standings | Team and league aggregates | Unverified. A current season aggregate cannot stand in for an earlier snapshot |
| /injuries, /coachs, /transfers | Availability, managerial changes and roster moves | Unverified |
| /predictions, /odds | Provider forecasts and market benchmark | Unverified. Historical capture time is required for strict evaluation |

The feature join requires uniquely identified teams, regulation scores, a terminal
fixture, and separately observed result and statistics receipts at or before the
cutoff. Target-fixture statistics are ineligible. Missing values are omitted
and an explicit observed zero is retained. Genuine xG and opponent xGA come
only from an explicit expected-goals field, with no shots-based substitution.
A historical payload downloaded today cannot retroactively supply a historical
receipt. An alternate historical policy based on corroborated publication timing
would need a separately identified cohort. Lineup forecasts require a distinct
later cohort and independently verified pre-kickoff availability. No player impact
weights, historic lineup claims, or new model families were added.

## Runbook for acquisition

Use an owner-only development directory on storage verified for available space.
Pass a positive additional allowance derived from measured production demand.
The numbers in the example are placeholders for the operator to replace. The
client reserves the 200-request floor plus that allowance, uses the smaller of
the provider balance and persisted balance, and caps research requests per UTC
day. Use one operator and one cache per credential. The unchanged production
process makes its own calls, so the shared provider balance and conservative
reserve are the coordination mechanism. Status checks are separate requests.

```bash
python -m research.v4.provider /private/v4/cache.sqlite \
  --production-buffer BUFFER --cap CAP --catalog
python -m research.v4.provider /private/v4/cache.sqlite \
  --production-buffer BUFFER --cap CAP --probe LEAGUE SEASON FIXTURE HOME AWAY
python -m research.v4.provider /private/v4/cache.sqlite \
  --production-buffer BUFFER --cap CAP --fixtures LEAGUE SEASON --statistics-limit SAMPLE
```

Run the catalog first, then targeted endpoint probes, then prioritized finished
fixtures. Each completed response is cached with its receipt. Repeat interrupted
selection against the same cache to reuse successful responses. A failed request
or ambiguous interruption blocks further acquisition that UTC day. The client
does not automatically retry a 429. The pagination primitive checkpoints per
page. The endpoint probe intentionally samples the first page for players and
odds. Initial season acquisition caches the returned fixture list as a snapshot.
No scheduler or shared production volume write is installed.

## Backtesting, resources and testing

No enriched fixture had verified historical feature availability. Therefore no
enriched retraining, ablations, market metrics, temporal confidence intervals,
production-mode comparisons, or late-lineup cohort results are claimed. The
previous V4 results, including all markets, ablations and intervals, are preserved
in [the offline report](REPORT.md). No genuinely untouched fixtures were established
here. The promotion sample shortfall remains 5,000, and neither these results nor
the prior development cohort justify promotion.

All 28 automated tests passed. The four new cases cover quota and status
handling, cache resume and reserves, point-in-time joins, and paired forecast
capture with atomic rollback and verified settlement. A 5,000-iteration local
synthetic microbenchmark joining 100 historical observations, constructing and
validating one score grid, and evaluating its markets measured 0.352 ms per
iteration, 1.685 CPU seconds total and 12,032 KiB peak RSS. This excludes API I/O,
model training, durable publication and real production serving. Daily data
growth, Railway disk space, actual end-to-end latency and RAM, and enriched
training time remain unmeasured. Nothing was added to the live serving path.

## Shadow preparation and activation requirements

The private pair runner reuses the immutable V4 evidence journal, requires a common
cutoff and distinct model identities, rolls back the database pair if either
forecast fails, validates both normalized grids, and evaluates them only
against the latest eligible terminal result observation. Actual kickoff is
still required by the strict settlement journal. A scheduled date or elapsed
match minute is insufficient to certify it. The separate confirmed-lineup
horizon has no verified provider evidence or enabled pipeline.

Before separate owner authorization for live shadow processing:

1. Inject the existing provider key into an isolated executor and verify actual
   account and rate limits. Measure the production buffer and available disk.
2. Validate genuine schedule receipts and independently verifiable actual
   kickoff and regulation-time settlement, including postponed and revised
   fixtures. Produce a timestamped development dataset before retraining.
3. Pin distinct audited baseline and challenger artifacts and evidence adapters.
   Benchmark end-to-end inference and storage growth against the existing
   limits. Configure a private journal directory and run the paired harness on
   isolated data first.
4. After explicit approval, schedule private captures for the frozen 22–26
   hour window, independently ingest final evidence, and score only matched
   eligible pairs. Monitor quota, freshness, integrity, disk and forecast gaps.
   Stop capture on unknown quota, storage pressure, or missing evidence.
5. Meet both four weeks and 1,000 completed fixtures in shadow and pass every
   existing model promotion gate, including the separate untouched evaluation.

The live shadow record contains zero eligible fixtures and zero elapsed days.
