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
