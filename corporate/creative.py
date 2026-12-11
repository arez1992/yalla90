"""Internal creative previews. Rendering consumes only the typed, public brief."""
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from hashlib import sha256
import json
import os
import subprocess
import tempfile
from threading import Lock

from PIL import Image, ImageDraw, ImageFont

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


MASTER_DIR = LOGO.parent / "masters"
MASTERS = {
    ("Breaking News","static"):("01_Breaking_News_Static.png",.655,.51),
    ("Breaking News","vertical"):("02_Breaking_News_Vertical.png",.603,.33),
    ("Match Preview","vertical"):("03_Match_Preview.png",.515,.46),
    ("Starting XI","vertical"):("04_Starting_XI.png",.446,.53),
    ("Full Time","vertical"):("05_Full_Time.png",.483,.49),
    ("Transfer News","vertical"):("06_Transfer_News.png",.501,.48),
    ("League Table","vertical"):("07_League_Table.png",.336,.50),
    ("Top Scorers","vertical"):("08_Top_Scorers.png",.371,.49),
}


@lru_cache(maxsize=8)
def master(name):
    with Image.open(MASTER_DIR/name) as source:
        return source.convert("RGB")


def text(draw, label, xy, *, size, fill=WHITE, maximum=820, anchor="mm"):
    label=str(label)
    face=font(size)
    while size>16 and draw.textlength(label,font=face)>maximum:
        size-=2
        face=font(size)
    if draw.textlength(label,font=face)>maximum:
        raise core.Issue("Creative text is too long for the approved layout",409)
    draw.text(xy,label,font=face,anchor=anchor,fill=fill,stroke_width=1,stroke_fill=fill)


def authorized_asset(kind, ident, size):
    """Read vetted, hash-pinned files only. Never fetch provider artwork."""
    if ident is None:
        return None
    root=Path(os.environ.get("CORPORATE_CREATIVE_ASSETS","/app/private/creative-assets")).resolve()
    try:
        manifest=root/"manifest.json"
        if manifest.stat().st_size>256*1024:
            return None
        entry=json.loads(manifest.read_bytes())[kind][str(ident)]
        path=(root/entry["file"]).resolve()
        if (not path.is_relative_to(root) or not 0<path.stat().st_size<=5*1024*1024
                or entry.get("approved") is not True or not entry.get("rights_reference")):
            return None
        raw=path.read_bytes()
        if sha256(raw).hexdigest()!=entry["sha256"]:
            return None
        with Image.open(BytesIO(raw)) as source:
            if source.format not in ("PNG","JPEG","WEBP") or not 64<=min(source.size)<=max(source.size)<=4096:
                return None
            image=source.convert("RGBA")
            image.thumbnail(size,Image.Resampling.LANCZOS)
            return image
    except (OSError,ValueError,KeyError,TypeError,AttributeError,Image.DecompressionBombError):
        return None


def place(canvas, asset, point):
    if asset:
        canvas.paste(asset,(round(point[0]-asset.width/2),round(point[1]-asset.height/2)),asset)


def formation_positions(players, formation):
    try:
        shape=tuple(map(int,formation.split("-")))
    except (ValueError,AttributeError):
        raise core.Issue("Official Starting XI formation unavailable",409) from None
    if len(players)!=11 or not 3<=len(shape)<=5 or sum(shape)!=10 or any(not 1<=n<=5 for n in shape):
        raise core.Issue("Invalid Starting XI formation",409)
    positions=[(684,1700,players[0])]
    i=1
    for row,count in enumerate(shape):
        y=1517-row*126
        for column in range(count):
            x=410+(column+.5)*555/count
            positions.append((round(x),y,players[i]))
            i+=1
    return positions


def render(template, facts, layout, *, sample=False):
    spec=MASTERS.get((template,layout))
    if not spec:
        raise core.Issue("Approved master unavailable for this template and format",409)
    name,title_y,title_x=spec
    canvas=master(name).copy()
    width,height=FORMATS[layout]
    if canvas.size!=(width,height):
        raise core.Issue("Approved master dimensions invalid",503)
    draw=ImageDraw.Draw(canvas)
    def label(value,x,y,size=46,max_width=800,fill=WHITE):
        text(draw,value,(round(x*width),round(y*height)),size=size,maximum=max_width,fill=fill)
    with Image.open(LOGO) as source:
        logo=source.convert("RGBA")
    logo.thumbnail((285,96),Image.Resampling.LANCZOS)
    place(canvas,logo,(width*(.23 if template in ("Breaking News","Transfer News") else .5),height*.073))
    label(template.upper(),title_x,title_y,46 if template=="Breaking News" else 56,
          470 if template=="Breaking News" and layout=="vertical" else 720,DARK)
    cols=(.071,.29,.507,.58,.648,.715,.786,.905)
    if template=="League Table":
        for x,value in zip(cols,("RANK","CLUB","P","W","D","L","GD","PTS")):
            label(value,x,.397,23,160)
    elif template=="Top Scorers":
        for x,value in ((.105,"#"),(.46,"PLAYER"),(.72,"CLUB"),(.854,"GOALS")):
            label(value,x,.435,24,135)
    if not facts:
        label("DATA PENDING  /  MASTER PROOF",.5,.28,38)
        return canvas
    if template in ("Breaking News","Transfer News"):
        for index,line in enumerate(facts["lines"][:3]):
            label(line,.5,title_y+.105+.058*index,56,840,LIME if index==1 else WHITE)
    elif template=="Match Preview":
        for side,x in (("home",.23),("away",.75)):
            place(canvas,authorized_asset("clubs",facts.get(side+"_id"),(165,165)),(width*x,height*.625))
            label(facts[side],x,.728,41,345)
        label(facts["kickoff"][:10],.247,.806,28,190)
        label(facts["kickoff"][11:16]+" UTC",.55,.806,28,150)
    elif template=="Full Time":
        for side,x in (("home",.21),("away",.79)):
            place(canvas,authorized_asset("clubs",facts.get(side+"_id"),(82,82)),(width*x,height*.614))
            label(facts[side],x,.659,36,285)
        label(" - ".join(map(str,facts["score"])),.49,.629,74,220,DARK)
    elif template=="Starting XI":
        side=facts.get("side","home")
        for key,x in (("home",.25),("away",.72)):
            label(facts[key],x,.322,35,320)
        formation=facts["formations"][side]
        label(f'{facts[side]} · {formation}',.55,.38,34,670)
        for x,y,player in formation_positions(facts["lineups"][side],formation):
            asset=authorized_asset("players",player.get("id"),(50,50))
            place(canvas,asset,(x,y-28))
            text(draw,player["name"],(x,y+8),size=24,maximum=112)
    elif template=="League Table":
        for i,row in enumerate(facts["rows"][0][:10]):
            y=.427+i*.032
            values=(row["rank"],row["team"],row["p"],row["w"],row["d"],row["l"],row["gd"],row["points"])
            place(canvas,authorized_asset("clubs",row.get("team_id"),(33,33)),(width*.132,height*y))
            for j,(x,value) in enumerate(zip(cols,values)):
                label(value,x,y,28,260 if j==1 else 65,DARK if j==7 or j==0 and i<4 else WHITE)
    else:
        for i,row in enumerate(facts["rows"][:5]):
            y=.482+i*.062
            place(canvas,authorized_asset("players",row.get("player_id"),(70,70)),(width*.21,height*y))
            label(i+1,.105,y,36,66)
            label(row["name"],.46,y-.008,30,330)
            label(row["team"],.46,y+.014,24,330)
            place(canvas,authorized_asset("clubs",row.get("team_id"),(54,54)),(width*.72,height*y))
            label(row["goals"],.854,y,37,95)
    label("VERIFIED DATA  /  INTERNAL REVIEW" if not sample else "INTERNAL PROOF  /  DO NOT PUBLISH",
          .5,.925 if layout=="vertical" else .933,23,670)
    return canvas


def preview_variants(template):
    return [(layout,side) for category,layout in MASTERS if category==template
            for side in (("home","away") if template=="Starting XI" else ("home",))]


def _render_plan(plan, layout, side):
    facts=plan["source"]["data"]
    if plan["template"]=="Starting XI":
        facts={**facts,"side":side}
    return render(plan["template"],facts,layout)


def validate_plan(plan):
    return {f"{layout}:{side}":sha256(_render_plan(plan,layout,side).tobytes()).hexdigest()
            for layout,side in preview_variants(plan["template"])}


def private_preview(db, plan_id, layout, side="home"):
    record=db.execute("SELECT subject FROM audit WHERE action='creative-plan' AND json_extract(subject,'$.id')=?",
                      (plan_id,)).fetchone()
    if not record:
        raise core.Issue("Creative plan not found",404)
    plan=core.decode(record["subject"])
    if plan["template"] not in TEMPLATES:
        raise core.Issue("Daily Model Performance visual reference is pending",409)
    qa=db.execute("SELECT state,result FROM tasks WHERE id=?",(plan["tasks"]["QA"],)).fetchone()
    if not qa or qa["state"]!="completed" or plan["source"]["status"]!="verified":
        raise core.Issue("Verified data and a completed QA handoff are required for an internal preview",409)
    if (layout,side) not in preview_variants(plan["template"]):
        raise core.Issue("Approved master unavailable for this template and format",409)
    image=_render_plan(plan,layout,side)
    reviewed=(core.decode(qa["result"]) or {}).get("creative",{}).get("validated_previews",{})
    if reviewed.get(f"{layout}:{side}")!=sha256(image.tobytes()).hexdigest():
        raise core.Issue("Current artwork does not match the validated QA proof",409)
    output=BytesIO()
    image.save(output,"PNG")
    return output.getvalue(),plan["template"]


def motion(png, template):
    if not MOTION_LOCK.acquire(blocking=False):
        raise core.Issue("A creative motion preview is already rendering",429)
    try:
        with tempfile.TemporaryDirectory(prefix="creative-preview-") as folder:
            output=Path(folder)/"preview.mp4"
            frame=Path(folder)/"frame.png"
            frame.write_bytes(png)
            base=MASTER_DIR/MASTERS[(template,"vertical")][0]
            # The approved background remains fixed as the composited content
            # fades in and out. No stretching, crop zoom or added graphics.
            layers=("[1:v]format=rgba,fade=t=in:st=0:d=0.65:alpha=1,"
                    "fade=t=out:st=9.2:d=0.8:alpha=1[copy];[0:v][copy]overlay,setsar=1")
            try:
                subprocess.run(["ffmpeg","-v","error","-filter_complex_threads","1",
                                "-loop","1","-framerate","30","-i",str(base),
                                "-loop","1","-framerate","30","-i",str(frame),"-filter_complex",layers,
                                "-t","10","-r","30","-an","-c:v","libx264","-threads","2","-preset","fast","-crf","24",
                                "-pix_fmt","yuv420p","-movflags","+faststart",str(output)],
                               capture_output=True,timeout=40,check=True)
            except (OSError,subprocess.SubprocessError):
                raise core.Issue("Creative motion preview could not be encoded",503) from None
            if social.probe_tiktok_video(output)!=(1080,1920,10.0):
                raise core.Issue("Creative motion preview has an invalid duration",503)
            return output.read_bytes()
    finally:
        MOTION_LOCK.release()
