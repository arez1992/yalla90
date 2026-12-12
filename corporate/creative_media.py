"""Resolve football artwork by trusted brief IDs for private creative proofs."""
from hashlib import sha256
from http.client import HTTPException
from io import BytesIO
import os
from pathlib import Path
import re
import shutil
import tempfile
from time import monotonic
from urllib.request import HTTPRedirectHandler, build_opener

from PIL import Image

from . import core, creative_photos

LIMIT = 512 * 1024
CDN = "https://media.api-sports.io/football"
KINDS = {"clubs": "teams", "players": "players", "leagues": "leagues"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def provider_image(raw):
    if len(raw) > LIMIT:
        raise ValueError("Asset exceeds byte limit")
    with Image.open(BytesIO(raw)) as image:
        if (image.format != "PNG" or getattr(image, "is_animated", False)
                or not 32 <= min(image.size) <= max(image.size) <= 2048):
            raise ValueError("Invalid provider image")
        image.verify()
    with Image.open(BytesIO(raw)) as image:
        rgba = image.convert("RGBA")
        if not rgba.getbbox():
            raise ValueError("Empty provider image")
        return rgba


def download(url, deadline):
    with build_opener(NoRedirect()).open(url, timeout=min(2, max(.1, deadline-monotonic()))) as response:
        if response.status != 200 or response.headers.get_content_type() != "image/png":
            raise ValueError("Unexpected provider response")
        raw = bytearray()
        while len(raw) <= LIMIT and monotonic() < deadline:
            chunk = response.read1(min(65536, LIMIT + 1 - len(raw)))
            if not chunk:
                return bytes(raw)
            raw.extend(chunk)
    raise ValueError("Provider asset exceeded time or byte limit")


class PreviewAssets:
    """Only QA can fetch. Readback pins each used asset or its missing state."""

    def __init__(self, *, fetch=False, reviewed=None, approved_loader=None):
        self.root = Path(os.getenv("CORPORATE_CREATIVE_CACHE", "/app/private/creative-cache"))
        self.fetch = fetch
        self.reviewed = reviewed
        self.approved_loader = approved_loader
        self.records = {}
        self.images = {}
        self.deadline = monotonic() + 12

    def photo(self, player, club, fixture, size, fixture_start=None, context=None):
        key=f"photos/{player}/{club}/{fixture or '-'}"
        if key not in self.images:
            result=creative_photos.staged_photo(player,club,fixture,core.clock(),fixture_start,context)
            image,record=result or (None,{"status":"unavailable","kind":"fresh-photo"})
            if self.reviewed is not None and self.reviewed.get(key)!=record:
                image,record=None,{"status":"unavailable","kind":"fresh-photo"}
            self.records[key]=record
            self.images[key]=image
        image=self.images[key]
        if image is not None:
            image=image.copy()
            image.thumbnail(size,Image.Resampling.LANCZOS)
        return image

    def resolve(self, kind, ident, size):
        if kind=="players":
            return None
        if type(ident) not in (int, str) or not re.fullmatch(r"[1-9][0-9]{0,9}", str(ident)):
            return None
        namespace = KINDS[kind]
        key = f"{namespace}/{ident}"
        if key not in self.images:
            expected = None if self.reviewed is None else self.reviewed.get(key)
            approved_review = expected and expected.get("rights") == "owner-verified"
            image = None if approved_review else self._load(key)
            if image is None and self.approved_loader and (self.reviewed is None or approved_review):
                approved = self.approved_loader(kind, ident, (4096, 4096), with_record=True)
                if approved is not None:
                    approved_image, record = approved
                    if expected is None or expected == record:
                        self.records[key] = record
                        image = approved_image
            self.images[key] = image
        image = self.images[key]
        if image is not None:
            image = image.copy()
            image.thumbnail(size, Image.Resampling.LANCZOS)
        return image

    def _load(self, key):
        url = f"{CDN}/{key}.png"
        missing = {"source": url, "rights": "unverified", "status": "unavailable"}
        self.records[key] = missing
        expected = None if self.reviewed is None else self.reviewed.get(key, missing)
        if expected is not None and expected.get("status") != "available":
            return None
        path = self.root / (key.replace("/", "-") + ".png")
        try:
            if path.exists():
                with path.open("rb") as cached:
                    raw = cached.read(LIMIT + 1)
                image = provider_image(raw)
            else:
                if not self.fetch or monotonic() >= self.deadline:
                    return None
                self.root.mkdir(parents=True, exist_ok=True)
                # Keep the disposable cache bounded and leave headroom for the private database.
                if (sum(1 for _ in self.root.glob("*.png")) >= 500
                        or shutil.disk_usage(self.root).free < 128 * 1024 * 1024):
                    return None
                raw = download(url, self.deadline)
                image = provider_image(raw)
                with tempfile.NamedTemporaryFile(dir=self.root) as pending:
                    pending.write(raw)
                    pending.flush()
                    try:
                        os.link(pending.name, path)
                    except FileExistsError:
                        with path.open("rb") as cached:
                            raw = cached.read(LIMIT + 1)
                        image = provider_image(raw)
            record = {"source": url, "rights": "unverified", "status": "available",
                      "sha256": sha256(raw).hexdigest(), "dimensions": list(image.size)}
            if expected is not None and expected != record:
                return None
            self.records[key] = record
            return image
        except (HTTPException, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
            return None
