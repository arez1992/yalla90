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


def staged_photo(player, club, fixture, now, fixture_start=None):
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
                       "rights_reference":entry["rights_reference"], "rights_until":rights_until}
    except (core.Issue, OSError, ValueError, TypeError, KeyError, AttributeError, SyntaxError, Image.DecompressionBombError):
        return None
