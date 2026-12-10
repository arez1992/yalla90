# Legal and compliance release v1.0

The versioned policy copy is in `legal-copy.json`. Before release, the owner and
qualified counsel should confirm the publisher and data controller's legal name
and status, business or service address, direct support and privacy contact,
applicable consumer disclosures and markets, specific retention periods and
rights-request procedures, and whether any age or market restrictions apply.
Confirm the actual third-party provider and transfer practices, including optional
Telegram notifications, external assets, and the payment processor. Review
digital-content withdrawal or cancellation notices and whether any market needs a
separate acknowledgment, delivery timing, or additional consent. Confirm any
required registration, licensing, dispute or regulator disclosures before adding
them. Have native legal reviewers validate all ten languages. Approve the
effective date and preserve the exact versioned policy bundle with the release.
The live support chat is the only published contact channel in this draft.

Consent evidence is stored on the related user or order as UTC acceptance time,
policy version, and language tag. The server accepts only an explicit boolean
confirmation for the current version. Existing rows keep null evidence because
past consent cannot be inferred. Publish new policy text with a new version
when acceptance terms change. The purchase gate applies to new invoices,
including purchases by existing accounts. Webhooks for earlier invoices retain
their existing behavior.

The migration adds three nullable columns each to the users and payments
tables. Back up and verify SQLite before any future production release. A
code-only rollback reuses the same volume and keeps the additive columns and
all writes. Do not restore an older database for a code rollback. Verify that
the previously deployed release is serving its own frontend and clear any stale
client cache before testing the rolled-back checkout. Keep the current
production build, payment settings, and volume until release approval.
