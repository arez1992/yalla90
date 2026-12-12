"""Owner-reviewed, hash-pinned photographs for private creative rendering."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

from PIL import Image, ImageChops, ImageEnhance, ImageOps, ImageStat

from . import core

MAX_BYTES = 12 * 1024 * 1024
MAX_AGE = timedelta(days=7)
PHOTO_TEMPLATES = {"Breaking News", "Transfer News", "Full Time", "Starting XI", "Top Scorers",
                   "Match Preview", "League Table"}


def identity(value):
    if type(value) in (int, str) and re.fullmatch(r"[1-9][0-9]{0,9}", str(value)):
        return str(value)
    return None


def public_url(value):
    try:
        if (not isinstance(value,str) or len(value)>1000 or not value.isascii()
                or any(ord(c)<=32 for c in value) or "\\" in value):
            return None
        url=urlsplit(value)
        if (url.scheme=="https" and url.hostname and "." in url.hostname
                and re.search(r"[a-z]$",url.hostname) and url.netloc==url.hostname
                and url.path not in ("","/") and not url.query and not url.fragment):
            return url.hostname
    except ValueError:
        pass
    return None


def preferred_source(url):
    hosts={part.strip() for part in os.getenv("CORPORATE_CREATIVE_PHOTO_HOSTS","").lower().split(",") if part.strip()}
    return public_url(url) in hosts


ACCEPTED_ACTIVITY = {
    "Match Preview":{"match-action","team-training"},
    "Starting XI":{"match-action","team-training"},
    "Full Time":{"match-action","goal-celebration"},
    "Transfer News":{"official-presentation","transfer-story-action"},
    "Top Scorers":{"match-action","goal-celebration"},
    "League Table":{"match-action","team-celebration"},
    "Breaking News":{"story-action","official-presentation"},
}


def photo_context(template, facts):
    return {
        "template":template,
        "story":facts.get("editorial_source_url") if template in ("Breaking News","Transfer News") else None,
    }


def context_review(entry, context):
    if context is None:
        return None
    template=context["template"]
    accepted=ACCEPTED_ACTIVITY.get(template,set())
    if template in ("Breaking News","Transfer News") and not public_url(context.get("story")):
        raise ValueError("Verified editorial story is required")
    activity=entry.get("activity")
    if (activity not in accepted or entry.get("relevance_reviewed") is not True
            or template!=entry.get("template") or entry.get("story")!=context["story"]
            or not preferred_source(entry.get("relevance_evidence"))):
        raise ValueError("The source evidence does not match the creative context")
    return {"template":template,"activity":activity,"story":context["story"],
            "evidence":entry["relevance_evidence"]}


def staged_photo(player, club, fixture, now, fixture_start=None, context=None):
    """Staging is a private editorial attestation, never inferred from a search result."""
    player,club=identity(player),identity(club)
    if not player or not club or fixture is not None and not identity(fixture):
        return None
    root=Path(os.getenv("CORPORATE_CREATIVE_PHOTOS","/app/private/creative-photos")).resolve()
    hosts={part.strip() for part in os.getenv("CORPORATE_CREATIVE_PHOTO_HOSTS","").lower().split(",") if part.strip()}
    stem=f"{player}-{club}"+(f"-{fixture}" if fixture is not None else "")
    try:
        manifest=root/(stem+".json")
        with manifest.open("rb") as stream:
            entry=json.loads(stream.read(8193))
        if (identity(entry["player_id"])!=player or identity(entry["club_id"])!=club
                or (str(entry["fixture_id"]) if entry.get("fixture_id") is not None else None)
                    !=(str(fixture) if fixture is not None else None)
                or entry.get("reviewed") is not True or entry.get("real_photo") is not True
                or entry.get("identity_club_kit_verified") is not True
                or entry.get("sharp_and_watermark_free") is not True
                or entry.get("action_photo_verified") is not True
                or entry.get("clean_mask_verified") is not True
                or set(entry.get("permitted_edits",[]))!={
                    "background-removal","crop","color-grade","composite"}
                or entry.get("date_evidence") not in ("original_capture_metadata","explicit_photo_caption")
                or any(not public_url(entry[field]) or public_url(entry[field]) not in hosts
                       for field in ("source_url","image_url","capture_evidence_url"))
                or entry.get("rights") not in ("private-review","publication-cleared")
                or not core.short(entry["rights_reference"],350)):
            return None
        relevance=context_review(entry,context)
        captured=core.instant(entry["captured_at"])
        rights_until=core.instant(entry["rights_until"])
        if not core.stamp(now-MAX_AGE)<=captured<=core.stamp(now)<rights_until:
            return None
        if fixture is not None:
            kickoff=datetime.fromisoformat(core.instant(fixture_start))
            if not core.stamp(kickoff)<=captured<=core.stamp(kickoff+timedelta(hours=6)):
                return None
        path=(root/entry["file"]).resolve()
        if not path.is_relative_to(root):
            return None
        with path.open("rb") as stream:
            raw=stream.read(MAX_BYTES+1)
        checksum=sha256(raw).hexdigest()
        if len(raw)>MAX_BYTES or checksum!=entry["sha256"]:
            return None
        with Image.open(BytesIO(raw)) as photo:
            if (photo.format not in ("JPEG","PNG","WEBP") or getattr(photo,"is_animated",False)
                    or min(photo.size)<720 or max(photo.size)<1280 or max(photo.size)>5000
                    or photo.width*photo.height>16_000_000):
                return None
            photo.verify()
        with Image.open(BytesIO(raw)) as photo:
            if entry["date_evidence"]=="original_capture_metadata":
                exif=photo.getexif().get_ifd(34665)
                original=datetime.strptime(exif[36867]+exif[36881],"%Y:%m:%d %H:%M:%S%z")
                if core.stamp(original.astimezone(timezone.utc))!=captured:
                    return None
            image=ImageOps.exif_transpose(photo).convert("RGBA")
        original_size=image.size
        mask_path=(root/entry["mask_file"]).resolve()
        if not mask_path.is_relative_to(root):
            return None
        with mask_path.open("rb") as stream:
            mask_bytes=stream.read(MAX_BYTES+1)
        mask_hash=sha256(mask_bytes).hexdigest()
        if len(mask_bytes)>MAX_BYTES or mask_hash!=entry["mask_sha256"]:
            return None
        with Image.open(BytesIO(mask_bytes)) as source:
            if source.format!="PNG" or source.mode!="L" or source.size!=original_size or source.is_animated:
                return None
            mask=ImageChops.multiply(source,image.getchannel("A"))
        histogram=mask.histogram()
        box=mask.getbbox()
        pixels=image.width*image.height
        if (not box or histogram[0]<pixels*.12 or histogram[255]<pixels*.10
                or sum(mask.getpixel((x,y))!=0 for x,y in ((0,0),(0,image.height-1),
                                                         (image.width-1,0),(image.width-1,image.height-1)))>1):
            return None
        if box[2]-box[0]<480 or box[3]-box[1]<600:
            return None
        # Gentle global grading only. The original face, kit and geometry remain intact.
        toned=ImageEnhance.Color(image.convert("RGB")).enhance(.98)
        toned=ImageEnhance.Contrast(toned).enhance(1.04)
        toned.putalpha(mask)
        image=toned.crop(box)
        sample=image.convert("L")
        sample.thumbnail((96,96))
        if ImageStat.Stat(sample).stddev[0]<12:
            return None
        return image, {"status":"available", "kind":"fresh-photo", "player_id":player, "club_id":club,
                       "fixture_id":str(fixture) if fixture is not None else None, "capture_date":captured,
                       "capture_evidence_url":entry["capture_evidence_url"], "date_evidence":entry["date_evidence"],
                       "source":entry["source_url"], "image_url":entry["image_url"], "sha256":checksum,
                       "dimensions":list(original_size), "subject_dimensions":list(image.size),
                       "mask_sha256":mask_hash, "permitted_edits":sorted(entry["permitted_edits"]),
                       "rights":entry["rights"],
                       "rights_reference":entry["rights_reference"], "rights_until":rights_until,
                       "relevance":relevance}
    except (core.Issue, OSError, ValueError, TypeError, KeyError, AttributeError, SyntaxError, Image.DecompressionBombError):
        return None


INSTAGRAM_MAPPING_ACTION="creative-instagram-mapping"


def review_instagram_mapping(payload):
    entries=payload.get("entries")
    if not isinstance(entries,list) or not 1<=len(entries)<=40 or payload.get("owner_verified") is not True:
        raise core.Issue("Provide a small batch of independently verified mappings")
    result={}
    for row in entries:
        if not isinstance(row,dict):
            raise core.Issue("Invalid mapping")
        kind=row.get("kind")
        ident=identity(row.get("id"))
        name=row.get("username")
        evidence=row.get("evidence")
        enabled=row.get("enabled",True)
        if (kind not in ("clubs","players","competitions") or not ident or type(enabled) is not bool
                or not isinstance(name,str) or not re.fullmatch(r"[a-z0-9._]{1,30}",name)
                or row.get("profile")!=f"https://www.instagram.com/{name}/"
                or not preferred_source(evidence) or (kind,ident) in result):
            raise core.Issue("Verify a unique provider ID, exact Instagram profile, and permitted official evidence")
        result[kind,ident]={"kind":kind,"id":ident,"username":name,"evidence":evidence,"verified":enabled}
    return {"entries":list(result.values())}


def instagram_accounts(target, db=None):
    """Read owner-verified mappings from a private file. IDs are API-Football IDs."""
    from urllib.parse import urlsplit

    try:
        with Path(os.environ["CORPORATE_INSTAGRAM_FOOTBALL_MAP"]).open("rb") as source:
            maps = json.loads(source.read(131073))
    except (KeyError, OSError, ValueError):
        maps={}
    names = []
    for kind, field in (("clubs","club_id"),("players","player_id"),("competitions","competition_id")):
        ident = identity(target.get(field))
        category = maps.get(kind,{}) if isinstance(maps,dict) else {}
        entry = category.get(ident) if ident and isinstance(category,dict) else None
        if db is not None and ident:
            reviewed=db.execute("""SELECT subject FROM audit WHERE action=?
                AND json_extract(subject,'$.kind')=? AND json_extract(subject,'$.id')=?
                ORDER BY id DESC LIMIT 1""",(INSTAGRAM_MAPPING_ACTION,kind,ident)).fetchone()
            if reviewed:
                entry=core.decode(reviewed[0])
        if not isinstance(entry,dict) or entry.get("verified") is not True:
            continue
        username = entry.get("username")
        evidence = entry.get("evidence")
        if (isinstance(username,str) and re.fullmatch(r"[a-z0-9._]{1,30}",username)
                and public_url(evidence) and urlsplit(evidence).hostname not in ("instagram.com","www.instagram.com")
                and username not in names):
            names.append(username)
    return names


def instagram_candidates(items, username, now):
    from urllib.parse import parse_qs

    candidates = {}
    for post in items:
        if not isinstance(post,dict):
            continue
        try:
            published = core.instant(post.get("timestamp"))
            permalink = urlsplit(post.get("permalink",""))
        except (core.Issue, ValueError, TypeError):
            continue
        if (not core.stamp(now-MAX_AGE) <= published <= core.stamp(now)
                or permalink.scheme != "https" or permalink.netloc not in ("www.instagram.com","instagram.com")
                or not re.fullmatch(r"/p/[\w-]+/?",permalink.path)):
            continue
        kind = post.get("media_type")
        children=post.get("children")
        media = children.get("data",[]) if kind=="CAROUSEL_ALBUM" and isinstance(children,dict) else [post] if kind=="IMAGE" else []
        if not isinstance(media,list):
            continue
        for row in media[:10]:
            if not isinstance(row,dict) or row.get("media_type")!="IMAGE":
                continue
            ident = identity(row.get("id")) or row.get("id")
            if not isinstance(ident,str) or not re.fullmatch(r"[0-9]{1,30}",ident):
                continue
            href = row.get("media_url","")
            try:
                url = urlsplit(href)
                host = url.hostname or ""
                if (url.scheme!="https" or url.netloc!=host or not host.endswith((".cdninstagram.com",".fbcdn.net"))):
                    continue
                raw_expiry = parse_qs(url.query).get("oe",[None])[0]
                expiry = datetime.fromtimestamp(int(raw_expiry,16),timezone.utc) if raw_expiry else now+timedelta(minutes=15)
                if expiry <= now:
                    continue
            except (ValueError, TypeError, OverflowError, OSError):
                continue
            candidates.setdefault(ident,{
                "id":ident, "account":username, "source":permalink._replace(query="",fragment="").geturl(),
                "caption":str(post.get("caption") or "")[:600], "published":published, "media_url":href,
                "media_expires":core.stamp(expiry), "capture_date_status":"unverified",
                "internal_review_rights":"unverified", "publication_rights":"unverified",
            })
    return list(candidates.values())


def discover_instagram(store, target, actor, *, transport=None, now=None):
    from . import providers, social_provider

    now = now or core.clock()
    if os.environ.get("CORPORATE_INSTAGRAM_DISCOVERY")!="1":
        raise core.Issue("Instagram photo discovery is disabled",409)
    with store.open() as db:
        accounts=instagram_accounts(target,db)
    if not accounts:
        raise core.Issue("No verified official Instagram account is mapped to this brief",409)
    transport = transport or social_provider.instagram_discovery
    candidates = {}
    for username in accounts:
        key = "creative-instagram:"+username
        with store.open() as db, core.atomic(db):
            if core.config(db)["stop"]:
                raise core.Issue("Emergency stop is active",409)
            cached = db.execute("SELECT value FROM cache WHERE key=? AND expires>?", (key,core.stamp(now))).fetchone()
            if cached:
                items = core.decode(cached["value"])
                for item in items:
                    if item["media_expires"]>core.stamp(now):
                        candidates.setdefault(item["id"],item)
                if items and any(item["media_expires"]>core.stamp(now) for item in items):
                    continue
                if not items:
                    continue
            account = db.execute("SELECT account,credential FROM social_accounts WHERE platform='instagram'").fetchone()
            if not account or not account["account"] or not account["credential"]:
                raise core.Issue("Existing Instagram Business Discovery connection is required",409)
            secret = providers.decrypt(account["credential"])
            db.execute("INSERT OR REPLACE INTO cache VALUES(?,?,?)",(key,"[]",core.stamp(now+timedelta(minutes=2))))
        try:
            items = instagram_candidates(transport(account["account"],username,secret),username,now)
        except social_provider.DeliveryError:
            raise core.Issue("Instagram discovery could not be confirmed; review the saved connection",503) from None
        with store.open() as db, core.atomic(db):
            db.execute("INSERT OR REPLACE INTO cache VALUES(?,?,?)",
                       (key,core.encode(items),core.stamp(now+timedelta(minutes=15))))
            core.audit(db,actor,"instagram-discovery",core.encode({"account":username,"candidates":len(items)}),now)
        for item in items:
            candidates.setdefault(item["id"],item)
    return {"state":"discovered" if candidates else "unavailable","candidates":list(candidates.values())[:30]}
