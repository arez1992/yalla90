# YALLA90 AI Corporate System V1.0

The implementation branch is `ai-corporate-system-v1`, based on production
`5ae04aee94e79da243ce664ed3db9dcc7b266355`. The specification was read from
`corporate-system-specification` at
`1e6e09afd8aebafa92c118b39cb237990a6881e8` through END OF SPECIFICATION.
The development branch remains private to the Cloud workspace because the
GitHub repository is public and the specification excludes public publishing.
No Railway deployments, provider generation requests or production writes
were performed.

## Architecture and requirement coverage

| Specification | Implementation and verification |
|---|---|
| 1–2 | Separate FastAPI corporate router and private SQLite. The public template, forecast engine and payment implementation are unchanged. The current production branch was verified directly. |
| 3 | The role catalog contains CEO, COO, CFO, CTO, CMO, CDO, CCO, CPO, CRO, Editor-in-Chief, QA Director and BD Director. Each can execute a private deterministic report with role-specific source selection, queue context, limitations and recommendations. Roles share one service. |
| 4–5 | OpenAI Responses and Gemini GenerateContent documented HTTP adapters, authenticated non-generation model lookup, editable disabled-by-default registry, owner-confirmed model assignment, token bounds, routing and validated private recommendations. The first request uses the assigned approved route and a later attempt can only use an explicitly assigned, separately approved fallback. |
| 6 | Durable task IDs and deduplication, sources, dependencies, deadlines, all specified states, queue controls, immutable completion and conservative interrupted-request handling. |
| 7 | Versioned objectives, policy, strategy, decisions, directives, KPI entries, expenses, proposals and incidents. Task reports and usage have their own tables. Roles receive a concise local memory index. Provider prompts never receive free-text owner directives or memory bodies. |
| 8 | Read-only SQL aggregates for memberships, payments, legal publication and traffic, local filesystem observation, and filtered published football aggregates. No raw account, contact or unsettled prediction data is transmitted. |
| 9 | Opt-in deterministic scheduler, Asia/Baghdad by default, four daily windows, weekly and monthly windows, process lock and durable occurrence dedupe. Paid requests are not scheduled. |
| 10 | Global, provider and department daily/monthly limits, per-request limits, atomic micro-USD reservations, in-flight accounting, token reconciliation, 70% warning, 85% low-priority defer, 95% nonessential defer and 100% block. A request with unknown billing holds its reservation and blocks further use of that provider until reconciliation. |
| 11 | Corporate Center and nine functional views. All 12 department views expose tasks, reports, objectives, assignments and usage. Owner commands select a constrained role workflow and can be entered in Kurdish. Approved costs and exact request parameters are presented before a paid action. |
| 12–13 | Two Settings & API cards, masked key presence, authenticated connection/model checks, confirmed key replacement/removal, Fernet encryption with a separate master key, owner authentication, bearer-bound CSRF and same-origin checks. No plaintext credential is returned or logged. |
| 14 | Protected operations are owner-only proposals with exact parameters, cost, justification, benefits, risks, evidence and expiry. Approval records do not execute refunds, deployments, outreach, pricing, ads, publishing, legal changes or commercial commitments. Model output is validated and retained as a private recommendation without tools. |
| 15–16 | New versioned database with private permissions, max 48 MiB and 256 MiB free-space guard, bounded local queries, expiry cleanup, dispatch timeouts, circuit protection, leadership lock, explicit flags and public-service isolation. No external infrastructure added. |
| 17 | Thirty-eight automated tests passed. Desktop Chromium, Android-profile Chromium and iPhone-profile WebKit passed corporate workflows. Forty controlled homepage pixel pairs passed. Existing regression tests and deterministic prediction replay passed. |
| 18–19 | Deployment and paid use remain blocked. Source review, reproduction and owner release gates are recorded below. |

### Actual departmental outputs

- CEO summarizes available business evidence, KPIs and owner priorities.
- COO reports task state, dependencies, overdue work, incidents and schedule context.
- CFO reconciles credited receipts and recorded actual and estimated expenses.
  It computes partial margin and a labeled constant-receipts scenario rather
  than treating missing provider bills as zero known cost.
- CTO reports local storage and build observation, with technical proposals
  routed to owner decisions.
- CMO records private campaign proposals with missing search/social evidence.
- CDO reports verified settlement counts by competition and marks missing calibration and quota evidence.
- CCO reports membership expirations and private support/retention recommendations.
- CPO records roadmap and growth proposals while marking absent conversion cohorts.
- CRO highlights missing legal, cost and technical evidence for owner review.
- Editor-in-Chief builds private sourced editorial outlines and never invents match facts.
- QA reports data and schema gaps and validates structured provider output.
- BD tracks private proposals and recommendations without automated outreach.

These are internal workflows with conservative evidence limits. They do not
claim verified market intelligence, support satisfaction, cancellation reasons,
SEO conversion measures, Railway invoices, audited profit, complete historical
prediction calibration or approved public content. Those integrations were
not supplied or authorized. The dashboards mark missing or unverified sources.
Current localizations cover corporate navigation and RTL in Kurdish and Arabic
and an English view. Configuration fields and technical records retain English
terminology in RTL views.

## Models and cost

The registry starts without an enabled model. Account access could not be
verified because no corporate provider key was supplied or connection
activated. The public [OpenAI model documentation](https://platform.openai.com/docs/models/gpt-5-mini)
listed `gpt-5-mini` at USD 0.25 input, USD 0.025 cached input and USD 2.00 output
per million tokens. The public [Gemini pricing documentation](https://ai.google.dev/gemini-api/docs/pricing)
listed `gemini-2.5-flash-lite` at USD 0.10 text input, USD 0.01 cached input and
USD 0.40 output including thinking per million, plus separately priced cache
storage. `gemini-2.5-flash` is also documented. `gemini-3.1-flash-lite` is listed
but the application restricts Gemini generation to the 2.5 Flash variants
until bounded-thinking behavior for other IDs is verified. The suggested
executive ID `gpt-5.6-sol` remains unverified. There is no automatic substitute.
Use the exact model verification action and owner-reviewed current official
rates before enabling any route.

The proposed limits are USD 15/month globally, USD 9 OpenAI and USD 6 Gemini.
The global cap defaults to USD 1/day, USD 0.10/request and 25 attempts per UTC
day. They do not activate an account. At the public sample rates, 750 monthly
requests of 1,000 text input and 400 output tokens would cost roughly USD 0.79
with GPT-5 mini or USD 0.20 with Gemini 2.5 Flash-Lite, before variance and
other provider charges. This is an illustrative scenario, not measured paid
usage or an account billing forecast. Tests used mocks. Actual paid usage and
additional recurring cost were USD 0.

## Verification and reproduction

- `python -m unittest discover -s tests -q` passed 38 tests. Coverage includes
  owner authorization, CSRF, credential encryption and replacement, mocked
  provider verification/failure, each role, dependency and duplicate
  handling, cost concurrency, fail-closed usage, approvals, memory versions,
  scheduling, emergency stop, financial arithmetic and recommendation safety.
  Existing legal, authentication, Premium and simulated NOWPayments cases
  passed.
- `python tests/browser_corporate.py ORIGIN SCREEN_DIR` runs Chromium desktop
  and Android profiles. Add `--webkit` for an iPhone-profile WebKit run.
  Use an isolated server and the test-only account documented in the script.
  Each browser completed all nine views, rendered all twelve directory
  entries, exercised three languages, and created and executed a local task.
- `python tests/browser_home_parity.py BEFORE AFTER fixed-scroll` passed
  40/40 controlled full-page comparisons. Ten homepage locales, Match Center,
  League Page, data, sitemap and robots responses matched after normalizing
  local origins. A fixed replay of the identical engine input yielded the
  same public, Premium and archive digest and four upcoming predictions in
  both worktrees.
- The isolated database was 131,072 bytes after browser workflows. At one
  local sample, the warmed baseline and corporate processes used about
  54 MiB and 74 MiB RSS respectively. These non-controlled process samples are
  not Railway headroom or measured per-request overhead.
- [Isolated browser evidence](evidence/browser-matrix.jpg) contains overview,
  department and provider settings examples. The complete original captures
  were retained in the QA workspace. No production accounts were used.

## Release and rollback

Use the existing Railway service only after explicit owner approval and
verified backup recovery, mounted storage capacity and free space, compatible
schema, encryption key availability, and the exact release revision. Configure
`CORPORATE_ENCRYPTION_KEY` through the existing secret store. Separately
authorize `CORPORATE_PROVIDER_CONNECTIVITY`, `CORPORATE_SCHEDULER` and
`CORPORATE_PAID_AI` before enabling their respective operations. New provider
keys must be entered through the authenticated admin Settings & API form.
The separate SQLite file never migrates the existing site database.

Rollback to the prior production application revision and leave the corporate
database private and intact. Stop corporate activity through its emergency
stop and environment controls before rolling back. Production credentials,
backup recovery, volume headroom, paid calls, provider data processing terms
and account availability remain unverified. This package is a tested private
development candidate and is not approved for production deployment.
