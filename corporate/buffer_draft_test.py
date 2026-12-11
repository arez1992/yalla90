"""One-off, unpublished release acceptance check. Run in the existing service shell."""
import argparse
from pathlib import Path

from . import core, providers, social, social_provider

CAPTION = "YALLA90 — Football News"
ORG = "6b1153447915ebaa2cc22617"
CHANNEL = "6b11557d8541f09ecb2e8305"
EVENT = "yalla90-football-news-release-draft-v1"


def run(store, video, *, backend=social_provider):
    social._confirmed_adapter(backend, "CORPORATE_SOCIAL_CONNECTIVITY", "buffer")
    if social.probe_tiktok_video(video) != (1080, 1920, 10.0):
        raise core.Issue("Release video must be 1080 × 1920 and 10 seconds")
    data = video.read_bytes()
    actor = "owner-release-check"
    with store.open() as db, core.atomic(db):
        if core.config(db)["stop"]:
            raise core.Issue("Corporate emergency stop is active", 409)
        account = social.account(db, "buffer")
        if (account["organization"], account["account"]) != (ORG, CHANNEL):
            raise core.Issue("Configured Buffer destination does not match the authorized test")
        if db.execute("SELECT 1 FROM audit WHERE action='buffer-draft-started' AND subject=?", (EVENT,)).fetchone():
            raise core.Issue("Draft attempt already reserved. Check Buffer before taking further action", 409)
        secret = providers.decrypt(account["credential"])
        # Reserve both discovery calls, upload, creation and confirmation together.
        # An interrupted or ambiguous run consumes the reservation and cannot resend.
        social.cap_egress(db, backend, "buffer", actor, operations=5)
        core.audit(db, actor, "buffer-draft-started", EVENT)
    selected = backend.inspect("buffer", CHANNEL, ORG, secret)
    if (selected.get("organization"), selected.get("account"), selected.get("identity")) != (ORG, CHANNEL, "verified"):
        raise core.Issue("Buffer did not verify the authorized channel")
    channel = next((entry for entry in selected.get("channels", []) if entry.get("id") == CHANNEL), {})
    if channel.get("locked") or channel.get("disconnected"):
        raise core.Issue("Buffer channel is locked or disconnected")
    asset = backend.upload_buffer_video(secret, ORG, "yalla90-football-news.mp4", data)
    reference = backend.create_buffer_draft(secret, CHANNEL, CAPTION, asset)
    if secret in reference:
        raise core.Issue("Buffer returned an invalid draft reference")
    with store.open() as db, core.atomic(db):
        core.audit(db, actor, "buffer-draft-reference", reference)
    result = backend.verify_buffer_draft(secret, CHANNEL, reference, CAPTION)
    with store.open() as db, core.atomic(db):
        core.audit(db, actor, "buffer-draft-verified", reference)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("video", type=Path)
    parser.add_argument("--confirm-one-unpublished-draft", required=True, action="store_true")
    args = parser.parse_args()
    if not args.database.is_file():
        parser.exit(1, "Existing Corporate database required.\n")
    try:
        result = run(core.Store(args.database), args.video)
    except (core.Issue, social_provider.DeliveryError, OSError, KeyError, TypeError, ValueError):
        parser.exit(1, "Draft check did not complete. Check the gates and reconcile any reserved attempt in Buffer.\n")
    print(result["id"], result["status"])


if __name__ == "__main__":
    main()
