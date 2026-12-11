"""One-off, unpublished release acceptance check. Run in the existing service shell."""
import argparse
from contextlib import contextmanager
from pathlib import Path

from . import core, providers, social, social_provider

CAPTION = "YALLA90 — Football News"
ORG = "6b1153447915ebaa2cc22617"
CHANNEL = "6b11557d8541f09ecb2e8305"
EVENT = "yalla90-football-news-release-draft-v1"
ACTOR = "owner-release-check"
DIAGNOSTICS = frozenset({
    "authentication","permission","rate_limited","http_error","timeout","network",
    "invalid_response","graphql_validation","graphql_error","upload_headers_rejected",
    "size_limit","unsupported_media","unreadable_media","unexpected_status","asset_not_ready",
    "invalid_draft","target_not_found","provider_error","draft_state_mismatch",
    "search_incomplete","multiple_matches","channel_unavailable","unresolved",
})


@contextmanager
def stage(store, name):
    try:
        yield
    except (social_provider.DeliveryError,core.Issue,OSError,KeyError,TypeError,ValueError,AttributeError) as error:
        code=getattr(error,"code",None)
        if code not in DIAGNOSTICS:
            code="invalid_response"
        with store.open() as db, core.atomic(db):
            core.audit(db,ACTOR,"buffer-draft-"+name+"-failed",code)
        raise social_provider.DeliveryError(f"{name}: {code}",code=code) from None


def _credential(db):
    account=social.account(db,"buffer")
    if (account["organization"],account["account"])!=(ORG,CHANNEL):
        raise core.Issue("Configured Buffer destination does not match the authorized test")
    return providers.decrypt(account["credential"])


def _audit(store, action, subject):
    with store.open() as db, core.atomic(db):
        core.audit(db,ACTOR,"buffer-draft-"+action,subject)


def run(store, video, *, backend=social_provider):
    social._confirmed_adapter(backend,"CORPORATE_SOCIAL_CONNECTIVITY","buffer")
    if social.probe_tiktok_video(video)!=(1080,1920,10.0):
        raise core.Issue("Release video must be 1080 × 1920 and 10 seconds")
    data=video.read_bytes()
    with store.open() as db, core.atomic(db):
        if core.config(db)["stop"]:
            raise core.Issue("Corporate emergency stop is active",409)
        if db.execute("SELECT 1 FROM audit WHERE action='buffer-draft-started' AND subject=?",(EVENT,)).fetchone():
            raise core.Issue("Draft attempt already reserved. Use read-only reconciliation",409)
        secret=_credential(db)
        social.cap_egress(db,backend,"buffer",ACTOR,operations=5)
        core.audit(db,ACTOR,"buffer-draft-started",EVENT)
    with stage(store,"discovery"):
        selected=backend.inspect("buffer",CHANNEL,ORG,secret)
        channel=next((entry for entry in selected.get("channels",[]) if entry.get("id")==CHANNEL),{})
        if ((selected.get("organization"),selected.get("account"),selected.get("identity"))
                !=(ORG,CHANNEL,"verified") or channel.get("locked") or channel.get("disconnected")):
            raise social_provider.DeliveryError("Buffer channel unavailable",code="channel_unavailable")
    _audit(store,"discovery-complete",EVENT)
    with stage(store,"upload"):
        asset=backend.upload_buffer_video(secret,ORG,"yalla90-football-news.mp4",data)
    _audit(store,"upload-complete",EVENT)
    _audit(store,"create-dispatched",EVENT)
    with stage(store,"create"):
        reference=social_provider.safe_id(backend.create_buffer_draft(secret,CHANNEL,CAPTION,asset))
        if secret in reference:
            raise social_provider.DeliveryError("Invalid draft reference",code="invalid_response")
    _audit(store,"reference",reference)
    with stage(store,"readback"):
        result=backend.verify_buffer_draft(secret,CHANNEL,reference,CAPTION)
    _audit(store,"verified",reference)
    return result


def reconcile(store, *, backend=social_provider):
    """Read-only in Buffer. Keep a legacy reservation even after an empty search."""
    social._confirmed_adapter(backend,"CORPORATE_SOCIAL_CONNECTIVITY","buffer")
    with store.open() as db, core.atomic(db):
        attempt=db.execute("SELECT id,created FROM audit WHERE action='buffer-draft-started' AND subject=? "
                           "ORDER BY id DESC LIMIT 1",(EVENT,)).fetchone()
        if not attempt:
            raise core.Issue("No recorded acceptance attempt",409)
        prior=db.execute("SELECT subject FROM audit WHERE action='buffer-draft-reference' AND id>? "
                         "ORDER BY id DESC LIMIT 1",(attempt["id"],)).fetchone()
        secret=_credential(db)
        social.cap_egress(db,backend,"buffer",ACTOR)
        core.audit(db,ACTOR,"buffer-draft-reconcile-started",EVENT)
    with stage(store,"reconcile"):
        result=(backend.verify_buffer_draft(secret,CHANNEL,prior["subject"],CAPTION) if prior
                else backend.find_buffer_draft(secret,ORG,CHANNEL,attempt["created"],CAPTION))
        if result.get("status")=="unresolved":
            _audit(store,"reconcile-unresolved",EVENT)
            return result
        reference=social_provider.safe_id(result["id"])
        if result.get("status")!="draft" or secret in reference:
            raise social_provider.DeliveryError("Invalid reconciliation result",code="invalid_response")
    if not prior:
        _audit(store,"reference",reference)
    _audit(store,"verified",reference)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database",type=Path)
    parser.add_argument("video",type=Path,nargs="?")
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--confirm-one-unpublished-draft",action="store_true")
    mode.add_argument("--reconcile",action="store_true")
    args=parser.parse_args()
    if not args.database.is_file():
        parser.exit(1,"Existing Corporate database required.\n")
    if args.confirm_one_unpublished_draft and args.video is None:
        parser.error("Provide the acceptance video when creating a draft.")
    try:
        store=core.Store(args.database)
        result=reconcile(store) if args.reconcile else run(store,args.video)
    except (core.Issue,social_provider.DeliveryError) as error:
        parser.exit(1,f"Draft check did not complete: {error}\n")
    except OSError:
        parser.exit(1,"Draft check could not read local input or write the local audit.\n")
    if result["status"]=="unresolved":
        parser.exit(2,"No matching post was confirmed. The original reservation remains in place.\n")
    print(result["id"],result["status"])


if __name__=="__main__":
    main()
