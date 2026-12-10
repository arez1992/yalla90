# Production release blocker remediation

**NO-GO.** The release candidate was tested without production writes. The
production commit remains `23e13a545107d2e2e227038c30f8572e90f4567e`.
Railway deployment `8855ad0f-d1a1-4cd1-8c36-165d7ca19d83` is SUCCESS and
rollback-capable. Live health returned HTTP 200 and the live sitemap had
4,710 URLs. The new league routes remain undeployed.

## Backup gate

The Railway connector lists no backups or schedules and exposes no
production shell operation. The existing authenticated SQLite Online
Backup API download returned HTTP 401 without an admin session. No
production database bytes or credentials were obtained. No durable
off-volume backup location was identified and authorized. No backup,
checksum or restore of actual production data was certified.

Use the existing admin backup download while signed in, save the result
to an existing private durable location outside the volume, and supply
authorized access to that copy and its SHA-256. The verifier reopens it
read-only, verifies its checksum, integrity, foreign keys and required
tables, restores a separate temporary copy using the SQLite Backup API,
and compares all restored records through local digests. It emits no
record contents. The populated synthetic test covered accounts,
membership fields, payments, legal publications, legal renewals and
settings. A bad checksum was rejected.

```sh
python tests/seo-v2-evidence/verify_sqlite_backup.py PRIVATE_BACKUP EXPECTED_SHA256 PRIVATE_SCRATCH
```

Application-only rollback targets the current successful deployment with
the same volume. Restoring the backup to production is a separate
recovery operation that could discard later writes.

## Archive gate

The captured production snapshot from 2026-12-10 02:14:49 UTC had 232
unique formerly Premium fixture IDs. **0 verified, 232 unresolved.** Its
public rows had no terminal-status evidence. The Railway OAuth connector
cannot read the application container's API-Football cache, and the
provider credential was unavailable in the authorized execution context.
No external fixture request was made and no conflicting production
record could be confirmed.

Supply private, read-only copies of the matching archive and existing
API-Football response files, or grant approved production runtime access
for a read-only export. Export fixture evidence only and keep the
subscription key in the runtime. Fill cache misses with the existing
`fixtures?ids=` mechanism in batches of at most 20. If all 232 were
missing, the theoretical request count for one pass would be 12. Check
actual remaining quota before starting and preserve the application's
200-request reserve. Do not assume quota is available or retry across
the reserve.

```sh
python tests/seo-v2-evidence/reconcile.py PRIVATE_ARCHIVE PUBLIC_SNAPSHOT \
  NEW_ISOLATED_ARCHIVE TRUSTED_FOOTBALL_RESPONSE_JSON... \
  --projected-snapshot NEW_ISOLATED_PUBLIC_SNAPSHOT
```

The reconciliation compares numeric fixture identity plus competition,
teams, timezone-aware kickoff, official terminal status and the archived
score. It rejects conflicting versions, nonterminal statuses, malformed
scores, absent observations and differences between public and private
records. Duplicate identical observations are harmless. It preserves
original prediction and score fields and changes settlement evidence on
the new copy only. Outputs are created with owner-only permissions and
refuse to overwrite existing files. Roll back the rehearsal by discarding
those outputs and pointing the isolated server at the original copies.
Neither input nor production receives a write. No issuance timestamp is
inferred.

## Verification

17 automated tests passed. The synthetic reconciliation included a valid
terminal fixture, duplicate observations, abandoned and postponed
statuses, a conflicting score and missing evidence. The real captured
snapshot was replayed fail-closed. It served **27 competitions, 270
localized league pages and 2,630 sitemap entries**. The test checked each
localized league route, a representative match from each competition in
each language, their canonicals, breadcrumb JSON-LD, match-to-league
links, and absence of public fields for locked upcoming fixtures. Server
outbound attempts were zero. This is a fail-closed coverage check, since
authoritative reconciliation inputs were unavailable. Production-snapshot
homepage parity, production archive certification, and full coverage
after reconciliation remain gated.

The changes are offline verification tools, tests and documentation.
The production runtime, homepage, prediction engine, provider schedule,
membership, payment and legal implementation are unchanged. No extra
recurring cost, infrastructure, deployment, real payment, or production
database modification was introduced.
