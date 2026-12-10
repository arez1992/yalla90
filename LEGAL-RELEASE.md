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

## Legal Settings publication

An existing administrator opens **Legal Settings**, enters the real operator
and controller information, and saves the draft. A company must provide a
registration number. Licensing and jurisdiction disclosures are filled where
applicable. The effective date cannot be in the future because publication is
immediate. Review the multilingual text and the saved fields, decide with
counsel whether existing users need to renew consent, and explicitly approve
publication. Only approved snapshots appear as finalized. Before the first
publication legal links show a noindex draft and new registrations and
invoices are unavailable. Existing sign-in and paid access continue.

Each publication keeps an immutable snapshot of the fields and all policy
translations. The first approved release is 1.1. The original 1.0 draft
remains in Git and any existing 1.0 consent records remain untouched. Each
purchase and registration must use the current approved version. When
renewal is marked required, earlier users can accept from their account or
checkout before making a new purchase. Renewal is appended separately and
does not overwrite registration or payment evidence. A later non-material
publication does not silently clear an outstanding renewal requirement.

Existing administrator roles continue to work. If no administrator exists,
use `python server.py create-admin <authorized-admin-email>` in the trusted
app shell. To promote an existing account after verifying its owner, use
`python server.py make-admin <email>`. Public signup does not establish
administrator privileges.
