"""Internal creative previews. Rendering consumes only the typed, public brief."""
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from random import Random
import subprocess
import tempfile
from threading import Lock

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import core, social

LOGO = Path(__file__).parent / "creative_assets" / "yalla90-logo.png"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-BoldOblique.ttf"
MOTION_LOCK = Lock()
LIME = "#caff19"
WHITE = "#f6f8f1"
DARK = "#090d0d"

FORMATS = {
    "static": (1080, 1350),
    "vertical": (1080, 1920),
}
TEMPLATES = frozenset(("Breaking News", "Match Preview", "Starting XI", "Full Time",
                       "Transfer News", "League Table", "Top Scorers"))


@lru_cache(maxsize=32)
def font(size):
    return ImageFont.truetype(FONT, size)


@lru_cache(maxsize=2)
def background(height):
    # Native artboards, original floodlights and stands. No licensed reference pixels.
    width = 1080
    base = Image.new("RGB", (width, height), DARK)
    draw = ImageDraw.Draw(base)
    for y in range(height):
        glow = max(0, 1 - abs(y / height - .72) * 3)
        draw.line((0, y, width, y), fill=(8 + int(12 * glow), 12 + int(10 * glow), 16 + int(20 * glow)))
    lights = Image.new("RGB", base.size)
    glow = ImageDraw.Draw(lights)
    horizon = int(height * .73)
    for i in range(6):
        glow.ellipse((-420-i*15, horizon+i*32, 1500+i*15, horizon+330+i*32),
                     outline=(9, 22+i*3, 60+i*6), width=13)
    for x, y in ((100,horizon+240),(980,horizon+240),(140,210),(940,210)):
        glow.ellipse((x-34,y-14,x+34,y+14),fill="#417be8")
    base = Image.blend(base, lights.filter(ImageFilter.GaussianBlur(22)), .42)
    draw = ImageDraw.Draw(base)
    rng = Random(90)
    for side in (-1,1):
        anchor=540+side*345
        for i in range(400):
            x=anchor+rng.randint(-230,230)
            y=horizon+rng.randint(75,265)+abs(x-540)//8
            if y<height-20:
                draw.point((x,y),fill=rng.choice(("#4673a0","#2f4d64","#1f333d","#7d8f8c")))
    for poly,color in (
        (((0,0),(190,0),(0,height//3)),"#273803"),
        (((0,0),(85,0),(0,height//5)),LIME),
        (((width,0),(width-120,0),(width,height//5)),"#73980b"),
        (((0,height),(0,height-180),(220,height)),"#799e0b"),
        (((width,height),(width,height-285),(width-225,height)),LIME),
    ):
        draw.polygon(poly,fill=color)
    for offset in range(0,50,10):
        draw.line((width-5,height-440+offset,width-210,height-115+offset), fill="#567500",width=2)
    return base


def text(draw, label, xy, *, size, fill=WHITE, maximum=820, anchor="mm"):
    # Keep long club/player names in the safe area without truncating their identity.
    face=font(size)
    while size>18 and draw.textlength(label,font=face)>maximum:
        size-=2
        face=font(size)
    if draw.textlength(label,font=face)>maximum:
        raise core.Issue("Creative text is too long for the approved layout",409)
    draw.text(xy,label,font=face,anchor=anchor,fill=fill)


def rows_for(template, facts):
    if template in ("Breaking News","Transfer News"):
        return [(line,"") for line in facts["lines"]]
    if template in ("Full Time","Match Preview"):
        detail=("  –  ".join(str(n) for n in facts["score"]) if template=="Full Time"
                else facts["kickoff"][:16].replace("T"," ")+" UTC")
        return [(facts["home"],""),(detail,""),(facts["away"],"")]
    if template=="Starting XI":
        return list(zip(facts["lineups"]["home"],facts["lineups"]["away"],strict=True))
    if template=="League Table":
        return [(f'{row["rank"]:02d}   {row["team"]}',str(row["points"])) for row in facts["rows"][0][:8]]
    return [(f'{i:02d}   {row["name"]} · {row["team"]}',str(row["goals"]))
            for i,row in enumerate(facts["rows"][:8],1)]


def render(template, facts, layout, *, sample=False):
    if template not in TEMPLATES or layout not in FORMATS:
        raise core.Issue("Approved creative layout unavailable",409)
    # A typography-only fallback is not an approved production design.
    # Keep existing internal evidence reproducible, but fail closed for live briefs
    # until authorized portrait and crest assets are integrated.
    if not sample:
        raise core.Issue("Approved visual assets and layout validation pending",409)
    return render_internal_sample(template, facts, layout, sample=True)

def render_internal_sample(template, facts, layout, *, sample=False):
    if template not in TEMPLATES or layout not in FORMATS:
        raise core.Issue("Approved creative layout unavailable",409)
    width,height=FORMATS[layout]
    canvas=background(height).copy()
    draw=ImageDraw.Draw(canvas)
    center=width//2
    with Image.open(LOGO) as image:
        logo=image.convert("RGB")
    logo.thumbnail((405,135),Image.Resampling.LANCZOS)
    canvas.paste(logo, (center-logo.width//2, int(height*.09)))
    text(draw,"FOOTBALL MEDIA", (center,int(height*.20)),size=27,fill="#bac7c4")
    y=int(height*.35)
    if template=="Starting XI":
        text(draw,f'{facts["home"]}  /  {facts["away"]}',(center,int(height*.27)),size=48)
    elif template in ("League Table","Top Scorers"):
        subtitle=f'COMPETITION {facts["competition"]}  /  {facts["season"]}'
        text(draw,subtitle,(center,int(height*.27)),size=38)
    else:
        for x,word in ((276,"MATCHDAY"),(804,"YALLA90")):
            text(draw,word,(x,int(height*.28)),size=55,fill="#515d5c",maximum=360)
    draw.polygon([(111,y-38),(992,y-38),(944,y+38),(82,y+38)],fill=LIME)
    draw.line((956,y+39,1005,y-38),fill=WHITE,width=7)
    text(draw,template.upper(),(center,y),size=56,fill=DARK)
    rows=rows_for(template,facts)
    area_top=int(height*.415)
    if template=="Starting XI":
        step=(int(height*.78)-area_top)//len(rows)
        for i,(left,right) in enumerate(rows):
            yy=area_top+i*step
            for x,label in ((120,left),(550,right)):
                draw.rounded_rectangle((x,yy,x+410,yy+step-5),radius=8,fill="#11191c",outline="#334451")
                text(draw,label,(x+20,yy+(step-5)//2),size=32,maximum=370,anchor="lm")
    elif template in ("League Table","Top Scorers"):
        step=(int(height*.78)-area_top)//8
        for i,(label,value) in enumerate(rows):
            yy=area_top+i*step
            draw.rounded_rectangle((110,yy,970,yy+step-5),radius=8,fill="#101719",outline="#3a4e3d")
            draw.rounded_rectangle((831,yy+4,964,yy+step-9),radius=7,fill=LIME)
            text(draw,label,(132,yy+(step-5)//2),size=41,maximum=680,anchor="lm")
            text(draw,value,(898,yy+(step-5)//2),size=38,fill=DARK,maximum=118)
    else:
        step=int(height*.108)
        for i,(label,_) in enumerate(rows):
            yy=area_top+i*step
            draw.rounded_rectangle((94,yy,986,yy+step-16),radius=15,fill="#0a1011",outline="#3d5223",width=2)
            text(draw,label.upper(),(center,yy+(step-16)//2),size=88 if i==1 else 73,
                 fill=LIME if i==1 else WHITE)
    tag="SAMPLE DATA  /  INTERNAL REVIEW" if sample else "INTERNAL REVIEW  /  DO NOT PUBLISH"
    text(draw,tag,(center,int(height*.845)),size=25,fill=LIME)
    return canvas


def private_preview(db, plan_id, layout):
    record=db.execute("SELECT subject FROM audit WHERE action='creative-plan' AND json_extract(subject,'$.id')=?",
                      (plan_id,)).fetchone()
    if not record:
        raise core.Issue("Creative plan not found",404)
    plan=core.decode(record["subject"])
    if plan["template"] not in TEMPLATES:
        raise core.Issue("Daily Model Performance visual reference is pending",409)
    qa=db.execute("SELECT state FROM tasks WHERE id=?",(plan["tasks"]["QA"],)).fetchone()
    if not qa or qa["state"]!="completed" or plan["source"]["status"]!="verified":
        raise core.Issue("Verified data and a completed QA handoff are required for an internal preview",409)
    image=render(plan["template"],plan["source"]["data"],layout)
    output=BytesIO()
    image.save(output,"PNG")
    return output.getvalue()


def motion(png):
    if not MOTION_LOCK.acquire(blocking=False):
        raise core.Issue("A creative motion preview is already rendering",429)
    try:
        with tempfile.TemporaryDirectory(prefix="creative-preview-") as folder:
            output=Path(folder)/"preview.mp4"
            frame=Path(folder)/"frame.png"
            frame.write_bytes(png)
            accent=(f"drawtext=fontfile={FONT}:text='////':fontcolor=0xcaff19:fontsize=28:"
                    "x=136+62*t:y=1540:alpha='0.35+0.55*sin(PI*t/10)'")
            try:
                subprocess.run(["ffmpeg","-v","error","-loop","1","-framerate","30","-i",str(frame),"-vf",accent+",setsar=1","-t","10","-r","30","-an",
                                "-c:v","libx264","-threads","2","-preset","fast","-crf","24",
                                "-pix_fmt","yuv420p","-movflags","+faststart",str(output)],
                               capture_output=True,timeout=40,check=True)
            except (OSError,subprocess.SubprocessError):
                raise core.Issue("Creative motion preview could not be encoded",503) from None
            if social.probe_tiktok_video(output)!=(1080,1920,10.0):
                raise core.Issue("Creative motion preview has an invalid duration",503)
            return output.read_bytes()
    finally:
        MOTION_LOCK.release()
