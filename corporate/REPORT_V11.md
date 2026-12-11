# YALLA90 Corporate V1.1

The private branch `ai-corporate-system-v1.1` starts from Corporate V1.0 commit `25969993dc1d00b3ded9dddb0e679dafd6c51f64`. It extends the authenticated dashboard and migrates only the private corporate SQLite database. The existing Management View and provider settings remain accessible.

## Headquarters and social workflow

Virtual Headquarters is the default Corporate Center view. The SVG scene has 12 selectable executive offices, a shared-memory display, camera controls, fullscreen and list views, and reduced-motion support. It reads persisted task states, budget data, pending approvals and social handoffs. It refreshes over authenticated conditional GET requests. Rendering and refreshes issue no AI or provider requests.

The Social Media Center includes platform status, calendar, draft and publication states, review and approval, recovery, campaign metrics and connection settings. The implemented content category is authoritative settled match results from the public fixture snapshot. Marketing and Editorial produce a deterministic evidence-bound draft. QA and Compliance review it, and an owner approval or an active category-scoped policy permits scheduling. COO dispatch checks the approved account, fingerprint, schedule and current policy. Provider verification checks the account, publication identity and caption before recording success. CDO can refresh supported metrics, and social aggregates can feed an authorized CEO report. The private CCO inbox can prepare response drafts. Comment sending, DMs, ads and paid campaigns have no dispatch path.

Draft deduplication combines a unique event/platform key, caption fingerprint and near-duplicate check. Instagram stores its container ID before trying publication. Known submissions can be checked from the Social Center and have bounded scheduled read-back when both runtime gates are explicitly enabled. Uncertain sends require read-back reconciliation and remain out of the retry queue. Definitive rate-limit rejections may be retried under a bounded policy. Scheduler and provider egress are each explicitly gated. Credentials use V1.0 authenticated encryption, connection metadata is sanitized, and provider operations require owner authentication and CSRF. Social data is handled deterministically and is never passed through an AI prompt.

## Provider requirements and coverage

| Provider | Account and access | Verified in isolation | Live gaps |
| --- | --- | --- | --- |
| Facebook | Page access token and Page ID with `pages_manage_posts` and `pages_read_engagement`; additional access such as `read_insights` and `pages_read_user_content` for applicable metrics and comment access | Mock authentication and permission reads, text/photo workflow, read-back, metrics and error paths | Confirm app review, Page role, returned permissions, expiry where available, current Graph API version support and photo post read-back |
| Instagram | Facebook Login flow for a linked professional account and Page; `instagram_basic`, `instagram_content_publish`, `pages_read_engagement`; applicable `instagram_manage_insights` and `instagram_manage_comments` for optional access | Mock single-JPEG container and publication with durable container ID | Confirm host accessibility, account and granted scopes; verify live insights, token expiry where available, and official media limits. Reels, carousels and an Instagram Login token flow are outside the implemented adapter |
| Buffer / TikTok | Buffer bearer API key with access to the organization, TikTok channel and write entitlement. OAuth apps use operation-specific scopes; Post metrics access requires suitable personal-key insights access under the current API docs | Mock channel discovery, custom-schedule submission, read-back and analytics | A readable channel does not prove publishing entitlement. Real Buffer writes remain blocked pending verification. Confirm plan limits and that API credits cannot incur charges. TikTok requires an existing authorized Buffer video asset, and local validation requires `ffprobe` |

Provider reads and production sends are controlled independently. The Buffer cost gate additionally requires explicit verification of the account’s credit configuration. Missing or unsupported metrics remain unavailable. Cached metrics retain timestamps and can be stale. Campaign totals cover only observed metrics. Platform budgets cap actual operation attempts in addition to provider throttling. A connection test performs read-only discovery, and saving credentials does not enable publishing.

Official documentation reviewed:

- [Meta Page posts](https://developers.facebook.com/docs/pages-api/posts/)
- [Instagram with Facebook Login, content publishing](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-facebook-login/content-publishing/)
- [Buffer API documentation](https://developers.buffer.com/)
- [Buffer authentication and limits](https://developers.buffer.com/guides/authentication.html)
- [Buffer Post metrics](https://developers.buffer.com/guides/post-metrics.html)

## Verification and operating costs

- **46 automated tests**, including 38 V1.0 regressions and 8 V1.1 tests. These exercise mocked provider writes, local database state, recovery, approvals, unavailable analytics and existing AI budget protections.
- **40/40 pixel-identical homepage comparisons** across all 10 languages at 320, 375, 390 and 1440 px, against the same fixture snapshot. The 40 reference repeat captures also matched.
- Isolated deterministic prediction comparison matched the production-reference digest `8e01b92d7077a18d81986522d6cebcd0436ddd8ab33d0ac130d7bff96acd67e2` across four test fixtures.
- Authenticated assets for Headquarters and Social Center total 24,099 bytes uncompressed. The isolated private corporate database occupied 176,128 bytes for the test sample. This sample does not project production growth. One local server sample showed approximately 66 MiB RSS for the entire service, including the existing website. It does not measure incremental production RAM or CPU.
- No AI, API-Football or social-provider requests were sent during the isolated tests. No additional services or recurring costs were incurred. Live Buffer usage and billing entitlements still require account verification.

## Browser evidence

| Isolated browser | Verified interactions | Initial Corporate Center open | Recorded response bytes |
| --- | --- | ---: | ---: |
| Desktop Chromium | 12 executive clicks, department navigation, camera controls, list fallback, RTL checks in Kurdish Sorani and Arabic, real QA transfer, reduced motion, settings and offline handling | 1,217 ms | 42,479 |
| iPhone 13-profile WebKit | 12 executive taps and the same office, RTL, transport and settings checks | 2,059 ms | 43,333 |

Byte totals sum responses that reported a nonempty Content-Length in the browser test and are not full network transfer accounting. Both browsers forced WebGL unavailable and exercised the SVG and list paths. Mobile testing used an iPhone profile in WebKit with no physical device involved. No controlled production-browser CPU trace was collected.

- Desktop captures for [Headquarters](evidence/v11-desktop-headquarters.jpg), [Social Media Center](evidence/v11-desktop-social.jpg) and [Settings & API](evidence/v11-desktop-settings.jpg).
- iPhone-profile captures for [Headquarters](evidence/v11-iphone-headquarters.jpg), [Social Media Center](evidence/v11-iphone-social.jpg) and [Settings & API](evidence/v11-iphone-settings.jpg).

V1.0 Management View regression also passed on desktop Chromium, Android-profile Chromium and iPhone-profile WebKit. It exercised nine management views, 12 departments, English/Kurdish/Arabic and a locally completed CEO command.

An isolated V1 schema migration preserved pre-existing settings and seeded three disabled social providers. A SQLite Backup API copy passed integrity and foreign key checks after opening it independently.

## Production readiness and rollback

**NO-GO for production.** Railway reports existing deployment `077af515-446a-47f8-b441-8fec976f2d1a` as SUCCESS, with the 5,000 MB `site-data` volume mounted at `/app/private`. The listed 495 MB snapshot `68389dea-97b9-47da-81da-8b0c727d8f40` expires on 2026-12-31. Railway service telemetry reported 0.995 GB disk usage and 0.129 GB RAM at the most recent sample, with one-hour average CPU usage of 0.00356 CPU cores. This service telemetry cannot establish mounted filesystem free space or measure V1.1 overhead. Snapshot size cannot establish mounted free space or database recoverability.

Before release, obtain read-only filesystem figures from the mounted path and run an isolated restore to authorized private storage. Validate SQLite integrity and preservation of accounts, payments, membership, legal and corporate records. Keep publishing disabled through a deployment smoke test. For application rollback, disable social egress and scheduling, then roll back the application on the same volume. Retain the additive corporate tables and audit trail. The V1.0 worktree rejects schema version 2, so it needs a compatibility build before it can serve the migrated Corporate Center. The currently running public release predates Corporate V1.0 and can run independently of the corporate database. Reconcile any uncertain provider submissions before reopening the publishing queue. A volume restore is a separate disaster-recovery decision.

## Reproduction

Run `python -m unittest discover -s tests -q`. For browser checks, start the app with isolated public fixture and private SQLite files, a test-only owner, and the scheduler and external egress disabled. Run `python tests/browser_corporate_v11.py <origin> <screens>`, repeat with `--webkit`, then use `tests/browser_corporate.py` with the same arguments to exercise the Management View. Use a fresh corporate database or an unused fixture offset when replaying the social draft test.
