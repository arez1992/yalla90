# V3.1 private staging checklist

Use an existing workstation or a previously isolated staging instance. Use a fresh checkout, loopback, synthetic data and a clean shell with no production variables or credentials.

1. Check out the reviewed master-v3-private commit and install requirements.txt in a virtual environment.
2. Run this in one shell from the repository root. The empty fixture snapshot is for branding and account flows. Use an authorized isolated fixture snapshot and matching test-only match state for competition and chat.

       umask 077
       mkdir -p private/public
       export DB_PATH="$PWD/private/site.db" PUBLIC_URL=http://127.0.0.1:8000
       export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
       export ADMIN_EMAIL=owner@example.test
       export SEO_NOINDEX=1 DISABLE_SCHEDULER=1 DISABLE_GEO=1 DISABLE_LIVE=1
       export CORPORATE_SCHEDULER=0 CORPORATE_PAID_AI=0 CORPORATE_PROVIDER_CONNECTIVITY=0 ENABLE_MATCH_DATA=0
       export YALLA90_V3_PRIVATE_TEST=1 YALLA90_V31_COUNTRY=1 YALLA90_V3_TEST_CHAMPIONSHIPS=1
       export YALLA90_V3_TEST_RANKING_POLICY=kickoff-shared-rank-v1
       unset YALLA90_V3_ANALYSIS_RELEASE YALLA90_V3_PUBLIC_PROFILE_RELEASE YALLA90_V3_TEST_CHAT_AUTOPUBLISH
       printf '%s\n' '{"matches":[],"past":[],"teams":{}}' > private/public/data.json
       python server.py create-admin owner@example.test
       python -m uvicorn server:app --host 127.0.0.1 --port 8000

3. Sign in through the homepage account control. Open /private-v3/en, /private-v3/ku and /private-v3/ar. Check branding, country search and flags, private defaults, and explicit country sharing. Successful registration needs published synthetic fixture terms in the isolated database.
4. Create separate synthetic author, reviewer and approver admins with create-admin. Use Editorial to draft, review, and approve a Premium article. Enable YALLA90_V3_ANALYSIS_RELEASE=1 on loopback only and restart. Check /member-analysis/en with entitled and non-entitled synthetic accounts. Confirm the sitemap, initial HTML and unauthenticated responses omit article bodies. Restore the gate to off.
5. Use the private endpoints below with Authorization: Bearer followed by the synthetic account token returned by POST /api/login. Interactive API documentation is disabled. Record opaque evidence references. Exercise two reviewer accounts and a separate appeal reviewer. Confirm disk-backed rewards are blocked. To exercise restrictions only, set YALLA90_V3_TEST_CHAT_PENALTIES=1 and YALLA90_V3_TEST_DISCUSSION=1 with YALLA90_V3_TEST_CHAT_POLICY pointing to a synthetic test policy covering all ten languages. Keep automatic chat publication off. A synthetic policy does not establish qualified review.
6. Run the Python and JavaScript regression suites. For recovery, use SQLite Backup API on both isolated stores. Recover both files and authorized private assets into a second directory. Verify integrity checks, checksums and expected records. Keep additive data on application rollback. Leave production deployment and recovery for separate approval.

### Private API checks

Each path below starts with /api/private-v3. Set the method and JSON body shown. For competition calls, starts is the UTC equivalent of the Baghdad period boundary (for example, Sunday 21:00 UTC for Monday 00:00 Baghdad). User IDs refer only to synthetic accounts.

| Check | Method and path | Body |
|---|---|---|
| Record age and jurisdiction evidence | POST /championship-eligibility | period, starts, user_id, evidence_ref, confirmed=true |
| Preview and independently review winners | POST /championship-review | period, starts, ends in UTC. First omit fingerprint, then each reviewer submits that fingerprint with eligibility_checked=true and fraud_checked=true |
| Confirm suspected fraud | POST /championship-disqualification | period, starts, user_id, evidence_ref, confirmed=true. Two reviewers use the same opaque reference |
| Appeal a disqualification | POST /championship-appeal | period, starts, user_id, evidence_ref |
| Resolve an appeal | PUT /championship-appeal | period, starts, user_id, evidence_ref, confirmed=true to reverse or false to uphold |
| Apply a restriction after review | POST /moderation/{message_id}/restriction | evidence, policy_confirmed=true, permanent=true only for the separate serious-violation review |
| Confirm malicious reporting | PUT /moderation/{message_id}/malicious-report | reporter, evidence_ref |
| Appeal a chat restriction | POST /moderation/restrictions/{restriction_id}/appeal | statement |
| Resolve a chat appeal | PUT /moderation/restrictions/{restriction_id}/appeal | JSON boolean, true to reverse |
| Record or lift an evidence hold | PUT /moderation/restrictions/{restriction_id}/evidence-hold | active, reason_ref |
