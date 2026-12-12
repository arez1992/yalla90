"""Original YALLA90 graphics for verified-result posts: a 1080x1350 JPEG (Instagram/Facebook) and a
1080x1920 30 fps H.264 MP4 (TikTok via Buffer). Text and brand only: no club crests or third-party photos."""
from pathlib import Path
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_LIGHT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
GREEN, DARK, LIME, WHITE, MUTE = (0, 135, 90), (8, 19, 16), (200, 240, 74), (244, 247, 242), (154, 168, 158)


def font(size, bold=True):
    try:
        return ImageFont.truetype(FONT if bold else FONT_LIGHT, size)
    except OSError:
        return ImageFont.load_default(size)


def fit(draw, text, size, width, bold=True):
    while size > 24:
        f = font(size, bold)
        if draw.textlength(text, font=f) <= width:
            return f
        size -= 4
    return font(size, bold)


def card(evidence, out, size=(1080, 1350)):
    w, h = size
    img = Image.new("RGB", size, DARK)
    d = ImageDraw.Draw(img)
    for y in range(h):                                   # vertical green glow
        k = max(0, 1 - abs(y - h * 0.45) / (h * 0.6))
        d.line([(0, y), (w, y)], fill=tuple(int(DARK[i] + (GREEN[i] - DARK[i]) * 0.35 * k) for i in range(3)))
    d.rectangle([60, 60, w - 60, h - 60], outline=(40, 70, 55), width=4)
    center = lambda y, text, f, fill: d.text((w / 2, y), text, font=f, fill=fill, anchor="mm")
    center(h * 0.14, "FULL TIME", font(64), LIME)
    center(h * 0.20, "VERIFIED RESULT", font(32, False), MUTE)
    home, away = str(evidence["home"]), str(evidence["away"])
    hg, ag = evidence["score"]
    center(h * 0.36, home, fit(d, home, 84, w - 200), WHITE)
    center(h * 0.50, f"{hg}  –  {ag}", font(200), WHITE)
    center(h * 0.64, away, fit(d, away, 84, w - 200), WHITE)
    d.rounded_rectangle([w / 2 - 260, h * 0.80 - 50, w / 2 + 260, h * 0.80 + 50], 50, fill=GREEN)
    center(h * 0.80, "yalla90.app", font(52), WHITE)
    center(h * 0.88, "Predictions · Analysis · Live", font(30, False), MUTE)
    img.save(out, "JPEG", quality=90)
    return out


def video(evidence, out, seconds=8):
    """Vertical clip from the card. Needs ffmpeg (installed in the Docker image)."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise OSError("ffmpeg unavailable")
    still = Path(out).with_suffix(".still.jpg")
    card(evidence, still, (1080, 1920))
    subprocess.run([ffmpeg, "-y", "-v", "error", "-loop", "1", "-i", str(still), "-f", "lavfi", "-i",
                    "anullsrc=channel_layout=stereo:sample_rate=44100", "-t", str(seconds),
                    "-vf", "zoompan=z='min(zoom+0.0006,1.06)':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,setsar=1",
                    "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                    "-movflags", "+faststart", "-brand", "mp42", str(out)], check=True, timeout=120, capture_output=True)
    still.unlink(missing_ok=True)
    return out
