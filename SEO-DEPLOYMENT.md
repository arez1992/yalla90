# Railway and Google Search Console

Deploy only after owner approval. Railway uses the existing Dockerfile and the
`/healthz` readiness endpoint. Use one replica with a persistent volume mounted
at `/app/private` for SQLite, public builds, and private prediction data. Set
`CACHE_DIR=/app/private/cache` so upstream data also survives restarts. Back up
the current volume before a production rollout. Use a separate volume and
synthetic credentials for staging.

Set `PUBLIC_URL=https://yalla90.app` on production and use the staging origin on
staging. Set `SEO_NOINDEX=1` on staging. Configure the existing secret,
administrator, and integration variables from `.env.example` in Railway.
Keep the production service's watched branch and deployment settings unchanged
until the owner approves a release.

For a Search Console Domain property, add Google's TXT record to the DNS for
`yalla90.app`. For a URL-prefix property, set `GOOGLE_SITE_VERIFICATION` to
the token from Google's verification meta tag, then verify after release. Submit
`https://yalla90.app/sitemap.xml` and inspect the English homepage, a localized
homepage, and a current match URL. Check the live canonical host and the
reciprocal language links. Match URLs are listed while their fixtures or
finished results are present in the public snapshot.

## Local verification

Install the runtime requirements and the test-only `httpx2` and `playwright`
packages in an isolated Python 3.12 environment. Run
`python -m unittest discover -s tests -v`. For browser coverage, start a local
instance with a temporary `DB_PATH`, a synthetic `SECRET_KEY`, a matching
`PUBLIC_URL`, and `DISABLE_GEO=1 DISABLE_LIVE=1 DISABLE_SCHEDULER=1`. Run
`TEST_BASE=http://127.0.0.1:8765 python tests/browser_seo.py` against that
instance. The browser script uses local Chromium and accepts a `CHROMIUM`
executable override.

## Production release and rollback

### Before release

1. Confirm owner approval and identify the current successful Railway deployment
   and its exact Git SHA. The readiness review observed deployment
   `b0c9a267-e7a3-416d-99cf-32d9dfd5b7ab` at
   `54c942e317af679c82fb3fa99ab24b57382e5c88`. Recheck immediately before rollout.
   Record the source branch, builder, health-check settings, mount, domain and
   replica count so the service settings can also be rolled back.
2. Confirm that the existing service runs one replica and mounts the same
   volume at `/app/private`. Confirm the existing database resolves to
   `/app/private/site.db` or the existing explicit `DB_PATH` on that volume.
   Preserve the existing `SECRET_KEY`, `ADMIN_EMAIL`, and `PUBLIC_URL`.
   Keep `CACHE_DIR` on the volume and confirm the public snapshot path is
   separate from premium data. Keep NOWPayments settings and IPN secret as-is,
   including settings stored in SQLite. Never copy production secrets to staging.
3. Take a consistent SQLite backup using the existing admin Backup action or
   `server.snapshot_db(destination)` in the running app environment. Keep a
   secured copy off the production volume. Do not copy a live WAL-mode
   `site.db` file by itself. In an isolated location run
   `PRAGMA integrity_check` on the backup and verify the expected schema and
   representative counts for `users`, `payments`, and `settings`. Record the
   backup timestamp and verify it restores on a separate volume. Protect the
   backup as credential-bearing data. Keep a separate backup of the rest of
   the private volume if required by the current recovery plan.
4. Rehearse the release and code-only rollback on an isolated staging volume
   using synthetic accounts and payment settings. Verify the Dockerfile build
   is selected in Railway, the process binds to `PORT`, and `GET /healthz`
   reaches 200 only with a readable SQLite schema and public snapshot. Check
   both the current and rollback health-check settings. Confirm the canonical
   origin, robots settings, and the expected existing payment callback URL.
   Do not cut over with a missing or untested backup.

### Release after approval

Deploy the reviewed commit to the existing service using the approved branch
promotion process. Keep the volume, domain, credentials, and single replica.
Allow for a restart window when Railway remounts the volume. Monitor the new
deployment and verify the actual commit, health endpoint, homepage, localized
homepage, current match page, robots.txt, and sitemap. With an approved test
account, verify sign-in, the expected membership state, and authenticated
premium access. Observe existing payment health and callback errors without
creating a real invoice or posting test webhooks to production.

### Rollback

Roll back if the candidate fails readiness, uses an unexpected database,
breaks authentication or entitlement checks, or produces sustained application
errors. Roll back the application to the recorded successful deployment or
its exact SHA and keep the current volume attached. Restore the prior service
health-check and builder configuration where needed. The recorded production
code does not implement `/healthz`, so a rollback that still requires this
path can fail readiness. Confirm the effective config when initiating rollback.
Check that the previous app can read accounts, memberships and payments written
before and after the release. Keep the same secret so existing sessions remain
valid.

Restore database data only for confirmed data loss or corruption, separately
from a code rollback. Preserve a copy of the current volume first. Reconcile
invoices, callbacks, credited memberships, and account changes since the
backup before replacing any records. Restoring a pre-release backup over a
healthy current database would discard those writes. Resume writes only after
the recovered data and payment reconciliation have been verified.
