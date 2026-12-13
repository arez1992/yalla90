"""AI-made backgrounds for the share cards.

The owner asks OpenAI's image model for a few professional backgrounds (no text, no logos, no people) for each
kind of card, picks one in the admin, and from then on every card is drawn on that background with our own real
results, crests and statistics on top. Each image is one paid request, recorded in the corporate AI ledger and
checked against the owner's AI budget first."""
import base64
import io
import json
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

from PIL import Image, ImageDraw, ImageEnhance

KINDS = {
    "match": "Match card (preview and final score)",
    "analysis": "Match analysis card (before kick-off)",
    "report": "Match report card (after the final whistle, news)",
}
STYLE = ("Premium sports-broadcast background for a vertical social media card, 2:3 portrait. Deep emerald and black "
         "base with electric lime (#C8F04A) light accents, cinematic lighting, subtle depth, high-end, modern, clean. "
         "Absolutely no text, no letters, no numbers, no logos, no badges, no people, no players, no faces. "
         "Keep the centre and the lower half calm and dark so white text and statistics can be placed on top. ")
MOOD = {
    "match": ["A night football stadium seen from high above, floodlights glowing, pitch lines in soft perspective.",
              "Abstract football pitch markings made of glowing lime light lines over dark green glass.",
              "A football resting on wet grass under stadium floodlights, shallow depth of field, mostly dark."],
    "analysis": ["Abstract data visualisation: thin glowing lines, grid and tactical arrows over a dark green pitch.",
                 "Top-down tactics board feel: subtle pitch outline, faint heatmap glow in green and lime, dark.",
                 "Futuristic analytics room atmosphere, holographic pitch floating, dark green with lime highlights."],
    "report": ["Stadium after the final whistle: empty seats, floodlights, light haze, dramatic and calm.",
               "Confetti and light streaks over a dark stadium, celebratory but elegant, dark green tones.",
               "Close view of goal net under floodlights, bokeh, dark emerald mood with lime glints."],
}
MODELS = ("gpt-image-2.5-sunburst", "gpt-image-2.5", "gpt-image-2", "gpt-image-1.5", "gpt-image-1-mini")
ESTIMATE = 90_000          # micro-dollars reserved per image (medium quality, portrait)
W, H = 1080, 1350
_PREPARED = {}


def folder(base):
    path = Path(base) / "card-backgrounds"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _state(base):
    try:
        return json.loads((folder(base) / "selected.json").read_text())
    except (OSError, ValueError):
        return {}


def listing(base):
    out = {}
    chosen = _state(base)
    for kind, label in KINDS.items():
        files = sorted(folder(base).glob(kind + "-*.jpg"), key=lambda p: p.stat().st_mtime, reverse=True)
        out[kind] = {"label": label, "selected": chosen.get(kind),
                     "images": [{"name": p.name, "url": "/card-bg/" + p.name} for p in files]}
    return out


def select(base, kind, name):
    if kind not in KINDS:
        raise ValueError("unknown card kind")
    state = _state(base)
    if name:
        if not re.fullmatch(kind + r"-[0-9a-f]{12}\.jpg", name or "") or not (folder(base) / name).exists():
            raise ValueError("unknown background")
        state[kind] = name
    else:
        state.pop(kind, None)       # back to the built-in background
    (folder(base) / "selected.json").write_text(json.dumps(state))
    return state


def remove(base, kind, name):
    if not re.fullmatch(r"(match|analysis|report)-[0-9a-f]{12}\.jpg", name or ""):
        raise ValueError("unknown background")
    (folder(base) / name).unlink(missing_ok=True)
    state = _state(base)
    if state.get(kind) == name:
        select(base, kind, None)


def chosen(base, kind):
    """(cache tag, prepared RGB background) for a card kind, or (None, None) to use the built-in one."""
    name = _state(base).get(kind)
    path = folder(base) / name if name else None
    if not path or not path.exists():
        return None, None
    if name in _PREPARED:
        return name, _PREPARED[name].copy()
    img = Image.open(path).convert("RGB")
    scale = max(W / img.width, H / img.height)     # cover-crop to the card
    img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    left, top = (img.width - W) // 2, (img.height - H) // 2
    img = img.crop((left, top, left + W, top + H))
    img = ImageEnhance.Brightness(img).enhance(.62)
    shade = Image.new("L", (W, H))                  # darker towards the bottom, where the statistics sit
    d = ImageDraw.Draw(shade)
    for y in range(H):
        d.line([(0, y), (W, y)], fill=int(40 + max(120 * max(0, (y - 560) / (H - 560)), 70 * max(0, 1 - y / 340))))
    img = Image.composite(Image.new("RGB", (W, H), (4, 14, 10)), img, shade)
    if len(_PREPARED) > 5:
        _PREPARED.clear()
    _PREPARED[name] = img
    return name, img.copy()


def _openai_key(db):
    from corporate import providers
    row = db.execute("SELECT ciphertext,status,enabled FROM providers WHERE name='openai'").fetchone()
    if not row or not row["ciphertext"] or row["status"] != "connected" or not row["enabled"]:
        raise RuntimeError("OpenAI is not connected in AI Models & Usage")
    return providers.decrypt(row["ciphertext"])


def _request(key, model, prompt):
    body = {"model": model, "prompt": prompt, "size": "1024x1536", "quality": "medium", "n": 1}
    req = Request("https://api.openai.com/v1/images/generations", data=json.dumps(body).encode(),
                  headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    try:
        with urlopen(req, timeout=180) as res:
            data = json.loads(res.read(40_000_000))
    except HTTPError as error:
        detail = ""
        try:
            detail = str((json.loads(error.read(4096) or b"{}").get("error") or {}).get("message") or "")
        except (OSError, ValueError, AttributeError):
            pass
        detail = re.sub(r"sk-[A-Za-z0-9_-]{6,}", "[key]", detail)[:240]
        return None, error.code, detail
    except (TimeoutError, URLError, OSError, ValueError):
        return None, 0, "network error or timeout"
    item = (data.get("data") or [{}])[0]
    raw = base64.b64decode(item["b64_json"]) if item.get("b64_json") else None
    return raw, 200, ""


def generate(base, store, kind, variant=None, *, request=_request, now=None):
    """Make one background for a card kind. Returns {"name", "model"}; raises RuntimeError with a readable reason."""
    from corporate import core, router
    if kind not in KINDS:
        raise ValueError("unknown card kind")
    now = now or core.clock()
    moods = MOOD[kind]
    mood = moods[variant % len(moods)] if isinstance(variant, int) else moods[len(list(folder(base).glob(kind + "-*.jpg"))) % len(moods)]
    with store.open() as db, core.atomic(db):
        settings = core.config(db)
        from corporate import workshop
        if not workshop.enabled(settings):
            raise RuntimeError("Paid AI is off or the AI budget is not confirmed (AI Models & Usage)")
        key = _openai_key(db)
        model = {"provider": "openai"}
        blocked = router.budget(db, settings, {"role": "CMO", "priority": "high"}, ({"max_cost": ESTIMATE}, "", model), now)
        if blocked:
            raise RuntimeError("AI budget: " + blocked)
        task = core.create_task(db, {"role": "CMO", "title": "AI · share card background", "objective": KINDS[kind],
                                     "mode": "assisted", "priority": "high"}, "owner (card backgrounds)", now=now,
                                occurrence="ai:card-bg:" + uuid4().hex)
        db.execute("UPDATE tasks SET state='completed',updated=? WHERE id=?", (core.stamp(now), task))
        ident = uuid4().hex
        db.execute("INSERT INTO usage VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (ident, task, "openai", "openai:image", "CMO", core.stamp(now), now.strftime("%Y-%m"),
                    now.date().isoformat(), ESTIMATE, None, "reserved", None, None))
    raw, used, reason = None, None, ""
    for name in MODELS:
        raw, code, reason = request(key, name, STYLE + mood)
        if raw:
            used = name
            break
        if code not in (400, 404) or "safety" in reason.lower():
            break               # only an unknown model moves on to the next one
    with store.open() as db, core.atomic(db):
        db.execute("UPDATE usage SET actual=?,status=?,reason=? WHERE id=?",
                   (ESTIMATE if raw else 0, "completed" if raw else "failed", None if raw else (reason or "failed")[:240], ident))
    if not raw:
        raise RuntimeError("OpenAI image request failed: " + (reason or "unknown error"))
    img = Image.open(io.BytesIO(raw)).convert("RGB")
    name = f"{kind}-{uuid4().hex[:12]}.jpg"
    img.save(folder(base) / name, "JPEG", quality=92)
    return {"name": name, "model": used}
