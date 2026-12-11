# Corporate V1.1 rollback build

This branch runs the V1.0 Management View and opens the additive V1.1 SQLite schema without a downgrade. It blocks execution, queueing and cancellation of social tasks through legacy task paths. Social tables, recorded handoffs and incomplete publication records are retained for reconciliation when V1.1 returns.

## Before using this build

- Verify recoverability with an isolated production backup restore and record free space on the production filesystem.
- Stop Corporate scheduling and external provider activity. Keep `CORPORATE_SCHEDULER`, `CORPORATE_PAID_AI`, `CORPORATE_PROVIDER_CONNECTIVITY`, `CORPORATE_SOCIAL_CONNECTIVITY` and `CORPORATE_SOCIAL_PUBLISH` unset or set to `0`.
- Revert the application to this compatibility commit using the existing volume. Keep `CORPORATE_ENCRYPTION_KEY` unchanged. A volume restore is a separate recovery operation.
- Check the public site, owner-only Management View, and corporate database integrity. When returning to V1.1, reconcile any uncertain submissions before enabling external publishing.

The isolated rehearsal covered a V1 database, an additive V1.1 upgrade, a SQLite Backup API copy, and a return to this build with the upgraded database and in-flight social records intact.
