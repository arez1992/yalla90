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
from . import creative_media, creative_photos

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


APPROVED_REFERENCES = {
    ('Breaking News', 'static'): ('01_Breaking_News_Static.png',
        '32743f0fc2bd9c3ccdf8e84b86309270f0fc2574de81887279eccdc9f0e1dc72'),
    ('Breaking News', 'vertical'): ('01_Breaking_News_Vertical.png',
        'f90d888542a6f2210344cf3b340578f171ff9b6eb87a392cc94801445a43e386'),
    ('Match Preview', 'vertical'): ('02_Match_Preview.png',
        'af22d7b81c6c757d700f711a76dcae8acba7ad04dc690b148cf183a748b1140b'),
    ('Starting XI', 'vertical'): ('03_Starting_XI.png',
        'c4f4dbee842ba40f4ad99a4e873b3c511da1dbc99e2b194beb06588638073e04'),
    ('Full Time', 'vertical'): ('04_Full_Time.png',
        '159cb81ac30a3aab24f81044dd7ae2eda069538bb23ae74477be76c9b2d54f26'),
    ('Transfer News', 'vertical'): ('05_Transfer_News.png',
        '8e87310b6a8880f6ef74e8770409da31762988f83ebee6d9611604b6f501ae57'),
    ('League Table', 'vertical'): ('06_League_Table.png',
        'c5456bbd28b0861bdc041f4521bf093482ddcc9635051ba9e98373c5d878b6a2'),
    ('Top Scorers', 'vertical'): ('07_Top_Scorers.png',
        'b7f816f507b2b76e5264889f74aefc68ac38a54a97e719c5890e108d79c9fae5'),
}

VISUAL_CHECKS = {"action_composition", "subject_edges", "face_kit_and_proportions",
                 "natural_lighting_and_grade", "locked_branding_and_readability"}


@lru_cache(maxsize=8)
def master(name):
    with Image.open(MASTER_DIR/name) as source:
        return source.convert("RGB")


# Centers and widths measured independently against the untouched artwork.
LOGO_ZONES = {
    "01_Breaking_News_Static.png": (655,178,392),
    "02_Breaking_News_Vertical.png": (435,150,402),
    "03_Match_Preview.png": (540,254,418),
    "04_Starting_XI.png": (540,226,370),
    "05_Full_Time.png": (540,250,410),
    "06_Transfer_News.png": (435,222,396),
    "07_League_Table.png": (540,218,420),
    "08_Top_Scorers.png": (540,214,384),
}
# Banner bounds exclude diagonal decorative stripes and italic overhangs.
BANNERS = {
    "01_Breaking_News_Static.png": (128,844,780,925,72),
    "02_Breaking_News_Vertical.png": (162,1100,596,1211,59),
    "03_Match_Preview.png": (156,945,843,1033,75),
    "04_Starting_XI.png": (285,813,865,895,76),
    "05_Full_Time.png": (203,877,857,977,84),
    "06_Transfer_News.png": (171,921,869,1003,75),
    "07_League_Table.png": (162,600,880,708,80),
    "08_Top_Scorers.png": (158,659,891,776,80),
}
LEAGUE_ROWS=(824,890,956,1022,1091,1157,1224,1290,1356,1422)
SCORER_ROWS=(926,1040,1154,1268,1382)


def fitted_text(draw, value, bounds, *, size, minimum=26, lines=1, fill=WHITE, abbreviate=False):
    """Center the visible glyph bounds and enforce a readable per-slot minimum."""
    label=" ".join(str(value).split())
    left,top,right,bottom=bounds
    words=label.split()
    options=[[label]]
    if lines==2:
        options.extend([" ".join(words[:i])," ".join(words[i:])] for i in range(1,len(words)))

    def fit(rows, face):
        boxes=[draw.textbbox((0,0),row,font=face,stroke_width=1) for row in rows]
        height=sum(box[3]-box[1] for box in boxes)+5*(len(boxes)-1)
        return (boxes,height) if height<=bottom-top and all(r-l<=right-left for l,_,r,_ in boxes) else None

    def paint(rows, face, measurement):
        boxes,height=measurement
        y=top+(bottom-top-height)//2
        for row,(l,t,r,b) in zip(rows,boxes):
            x=left+(right-left-(r-l))//2-l
            draw.text((x,y-t),row,font=face,fill=fill,stroke_width=1,stroke_fill=fill)
            y+=b-t+5

    for n in range(size,minimum-1,-1):
        face=font(n)
        for rows in options:
            if (measurement:=fit(rows,face)) is not None:
                paint(rows,face,measurement)
                return
    if abbreviate:
        face=font(minimum)
        for limit in range(len(label)-1,0,-1):
            rows=[label[:limit].rstrip()+"…"]
            if (measurement:=fit(rows,face)) is not None:
                paint(rows,face,measurement)
                return
    raise core.Issue("Creative text exceeds its approved panel at readable size",409)


@lru_cache(maxsize=8)
def logo_layer(width):
    with Image.open(LOGO) as source:
        layer=source.convert("RGBA")
    return layer.resize((width,round(width*layer.height/layer.width)),Image.Resampling.LANCZOS)


def authorized_asset(kind, ident, size, *, with_record=False):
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
            if with_record:
                return image, {"source":"private approved asset manifest", "status":"available",
                               "rights":"owner-verified", "rights_reference":entry["rights_reference"],
                               "sha256":entry["sha256"], "dimensions":list(source.size)}
            return image
    except (OSError,ValueError,KeyError,TypeError,AttributeError,Image.DecompressionBombError):
        return None


def preview_assets(**options):
    return creative_media.PreviewAssets(approved_loader=authorized_asset, **options)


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
    positions=[(667,1739,players[0])]
    i=1
    for row,count in enumerate(shape):
        y=1534-round(row*414/(len(shape)-1))
        for column in range(count):
            x=350+(column+.5)*685/count
            positions.append((round(x),y,players[i]))
            i+=1
    return positions


def render(template, facts, layout, *, sample=False, assets=None):
    spec=MASTERS.get((template,layout))
    if not spec:
        raise core.Issue("Approved master unavailable for this template and format",409)
    name,_,_=spec
    canvas=master(name).copy()
    width,height=FORMATS[layout]
    if canvas.size!=(width,height):
        raise core.Issue("Approved master dimensions invalid",503)
    draw=ImageDraw.Draw(canvas)

    def panel(value,x,y,w,h,size,*,minimum=26,lines=1,fill=WHITE,abbreviate=False):
        fitted_text(draw,value,(x-w//2,y-h//2,x+(w+1)//2,y+(h+1)//2),size=size,
                    minimum=minimum,lines=lines,fill=fill,abbreviate=abbreviate)

    def artwork(kind, ident, size, point, *, light_badge=False, club=None, fixture=None, fixture_start=None):
        if kind=="players":
            image=assets.photo(ident,club,fixture,size,fixture_start,creative_photos.photo_context(template,facts)) if assets is not None else None
        elif assets is None:
            image = authorized_asset(kind, ident, size)
        else:
            # Provider assets are private, with owner-vetted artwork as a fallback.
            image = assets.resolve(kind, ident, size)
        if image is None and assets is not None and kind!="players":
            # A neutral mark fits inside the existing slot without supplying a false identity.
            x, y = point
            radius = min(size) // 5
            draw.ellipse((x-radius, y-radius, x+radius, y+radius), outline="#758189", width=2)
            draw.line((x-radius//2, y, x+radius//2, y), fill="#758189", width=2)
        if light_badge and image is not None:
            x,y=point
            radius=max(size)//2+8
            draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill=WHITE)
        place(canvas, image, point)
        return image

    cx,cy,logo_width=LOGO_ZONES[name]
    place(canvas,logo_layer(logo_width),(cx,cy))
    left,top,right,bottom,title_size=BANNERS[name]
    fitted_text(draw,template.upper(),(left,top,right,bottom),size=title_size,minimum=40,fill=DARK)
    league_columns=(66,315,534,614,685,752,827,990)
    if template=="League Table":
        for x,value in zip(league_columns,("RANK","CLUB","P","W","D","L","GD","PTS")):
            panel(value,x+15 if value=="RANK" and assets is not None else x,772,78,36,28,minimum=20)
    elif template=="Top Scorers":
        for x,value in ((107,"#"),(420,"PLAYER"),(793 if assets is not None else 740,"CLUB"),(977,"GOALS")):
            panel(value,x,838,126,52,30,minimum=21)
    if not facts:
        panel("DATA PENDING  /  MASTER PROOF",540,490 if height==1920 else 475,850,58,40)
        return canvas
    if assets is not None and facts.get("competition"):
        if template in ("League Table", "Top Scorers"):
            artwork("leagues", facts["competition"], (60, 60), (207, 1540))
        elif template in ("Match Preview", "Starting XI", "Full Time"):
            artwork("leagues",facts["competition"],(104,104),(540,410),
                    light_badge=bool(facts.get("venue") or facts.get("goals")))
    if assets is not None and template not in ("Breaking News","Transfer News"):
        subjects=facts.get("hero_players",[])
        if not subjects and template=="Starting XI":
            subjects=[{"id":facts["lineups"][side][-1]["id"],"club_id":facts.get(side+"_id")}
                      for side in ("home","away")] if all(facts.get("lineups",{}).get(k) and
                      "id" in facts["lineups"][k][-1] for k in ("home","away")) else []
        elif not subjects and template=="Top Scorers":
            teams={}
            for row in facts["rows"][:5]:
                teams.setdefault(row.get("team_id"),row.get("player_id"))
            subjects=[{"id":player,"club_id":club} for club,player in list(teams.items())[:2]]
        if len(subjects)!=2 or len({v.get("club_id") for v in subjects})!=2:
            subjects=[{},{}]
        cy,h={"Match Preview":(610,560),"Full Time":(590,520),"Starting XI":(425,285),
              "League Table":(432,305),"Top Scorers":(454,355)}[template]
        for x,subject in zip((246,834),subjects):
            artwork("players",subject.get("id"),(416,h),(x,cy),club=subject.get("club_id"),
                    fixture=(facts.get("fixture") or "missing") if template=="Full Time" else None,
                    fixture_start=facts.get("kickoff"))
    if template in ("Breaking News","Transfer News"):
        y={"01_Breaking_News_Static.png":1023,"02_Breaking_News_Vertical.png":1310,
           "06_Transfer_News.png":1120}[name]
        if assets is not None:
            center,size={"01_Breaking_News_Static.png":((473,550),(790,555)),
                         "02_Breaking_News_Vertical.png":((473,705),(830,720)),
                         "06_Transfer_News.png":((510,600),(840,600))}[name]
            artwork("players",facts.get("player_id"),size,center,
                    club=facts.get("to_id") if template=="Transfer News" else facts.get("team_id"))
            if template=="Transfer News":
                artwork("clubs",facts.get("from_id"),(137,137),(310,1450))
                artwork("clubs",facts.get("to_id"),(137,137),(753,1450))
                if facts.get("transfer_date"):
                    for x,label,value in ((230,"FROM",facts["from_name"]),(540,"TO",facts["to_name"]),
                                          (838,"DATE",facts["transfer_date"])):
                        panel(label,x,1687,220,38,32,minimum=24,fill=LIME)
                        panel(value,x,1757,244,52,37,minimum=25,lines=2,abbreviate=True)
            else:
                crest_y=center[1]+120 if layout=="static" else center[1]-85
                artwork("clubs",facts.get("team_id"),(88,88),(810,crest_y),light_badge=True)
                artwork("leagues",facts.get("competition"),(82,82),(270,crest_y),light_badge=True)
        panel(facts["lines"][0],540,y,830,142,91,minimum=38,lines=2)
        if len(facts["lines"])>1:
            panel(facts["lines"][1],540,y+119,790,77,60,minimum=30,lines=2,fill=LIME)
    elif template=="Match Preview":
        for side,x in (("home",257),("away",798)):
            artwork("clubs",facts.get(side+"_id"),(186,186),(x,1203))
            panel(facts[side],x,1402,331,112,62,minimum=30,lines=2,abbreviate=True)
        panel(facts["kickoff"][:10],268,1553,200,44,36,minimum=25)
        panel(facts["kickoff"][11:16]+" UTC",590,1553,182,44,35,minimum=24)
        if facts.get("venue"):
            panel(facts["venue"],938,1553,162,54,32,minimum=24,lines=2,abbreviate=True)
    elif template=="Full Time":
        for side,x in (("home",204),("away",845)):
            size,y=((114,114),1110) if facts.get("goals") else ((56,56),1121)
            artwork("clubs",facts.get(side+"_id"),size,(x,y))
            panel(facts[side],x,1280,275,110,57,minimum=28,lines=2,abbreviate=True)
            for i,goal in enumerate(facts.get("goals",{}).get(side,[])[:3]):
                panel(goal,363 if side=="home" else 819,1445+i*59,310,46,34,
                      minimum=25,abbreviate=True)
        panel("–".join(map(str,facts["score"])),534,1208,225,152,138,minimum=71,fill=DARK)
    elif template=="Starting XI":
        side=facts.get("side","home")
        for key,x in (("home",287),("away",787)):
            panel(facts[key],x,625,322,76,53,minimum=27,lines=2,abbreviate=True)
        formation=facts["formations"][side]
        panel(side.upper(),289,741,174,47,37,minimum=27)
        panel(formation,552,741,142,47,37,minimum=27)
        if facts.get("venue"):
            panel(facts["venue"],874,741,160,49,33,minimum=24,abbreviate=True)
        bench=facts.get("bench",[])
        if bench:
            panel(f"BENCH · 9 OF {len(bench)}" if len(bench)>9 else "BENCH",150,994,238,37,26,minimum=18,fill=DARK)
            for i, name in enumerate(bench[:9]):
                panel(name,150,1047+i*39,210,33,25,minimum=20,abbreviate=True)
        if facts.get("coach"):
            panel("HEAD COACH",137,1481,194,32,26,minimum=20,fill=DARK)
            panel(facts["coach"],132,1562,185,76,32,minimum=23,lines=2,abbreviate=True)
            if assets is not None:
                artwork("clubs",facts.get(side+"_id"),(104,104),(132,1673))
        positions=formation_positions(facts["lineups"][side],formation)
        if assets is not None and formation=="4-3-3":
            centers=(655,385,584,780,963,448,679,904,447,674,904)
            positions=[(center,y,player) for center,(_,y,player) in zip(centers,positions)]
        for x,y,player in positions:
            if assets is None:
                asset=None
            else:
                artwork("players",player.get("id"),(38,38),(x-30,y-15),club=facts.get(side+"_id"))
            if player.get("number") is not None:
                panel(player["number"],x+23 if assets is not None else x,
                      (y-15 if assets is not None else y-22 if not asset else y-55),
                      52 if assets is not None else 78,37,37,minimum=26,fill=LIME)
            if assets is not None:
                panel(player["name"],x,y+23,145,49,32,minimum=23,lines=2,abbreviate=True)
            else:
                panel(player["name"],x,y+27,125,52,34,minimum=25,lines=2,abbreviate=True)
    elif template=="League Table":
        for i,(row,y) in enumerate(zip(facts["rows"][0],LEAGUE_ROWS)):
            values=(row["rank"],row["team"],row["p"],row["w"],row["d"],row["l"],row["gd"],row["points"])
            artwork("clubs",row.get("team_id"),(37,37),(145,y))
            for j,(x,value) in enumerate(zip(league_columns,values)):
                panel(value,x,y,300 if j==1 else 64,49,41 if j==1 else 39,minimum=27,
                      fill=DARK if j==7 or j==0 and i<4 else WHITE,abbreviate=j==1)
    else:
        for i,(row,y) in enumerate(zip(facts["rows"],SCORER_ROWS)):
            artwork("players",row.get("player_id"),(71,71),(205,y),club=row.get("team_id"))
            panel(i+1,107,y,68,66,47,fill=DARK if i==0 else WHITE)
            panel(row["name"],432,y,330,76,48,minimum=29,lines=2,abbreviate=True)
            crest=artwork("clubs",row.get("team_id"),(48,48),(683,y))
            if assets is not None:
                crest=True  # Reserve the crest slot even when displaying the neutral fallback.
            panel(row["team"],793 if assets is not None else 764 if crest else 740,y,
                  154 if assets is not None else 152 if crest else 194,65,38,
                  minimum=25,lines=2,abbreviate=True)
            panel(row["goals"],977,y,78,64,51,fill=DARK if i==0 else WHITE)
    if template in ("League Table","Top Scorers") and facts.get("competition_name"):
        panel(facts["competition_name"],516,1540,300,47,37,minimum=27,abbreviate=True)
        panel(str(facts["season"]),839,1540,149,47,36)
    proof_y=1797 if layout=="vertical" else 1280
    if template=="Starting XI":
        proof_y=1865 if assets is not None else 398
    elif facts.get("competition_name") and template in ("League Table","Top Scorers"):
        proof_y=1865
    elif facts.get("transfer_date") or template in ("Match Preview","Full Time") and (facts.get("venue") or facts.get("goals")):
        proof_y=1864
    elif layout=="static" and assets is not None:
        proof_y=1230
    panel("QA LAYOUT TEST · SAMPLE DATA" if sample=="fixture" else
          "INTERNAL PROOF  /  DO NOT PUBLISH" if sample else "VERIFIED DATA  /  INTERNAL REVIEW",
          540,proof_y,780,49,33)
    return canvas


def preview_variants(template):
    return [(layout,side) for category,layout in MASTERS if category==template
            for side in (("home","away") if template=="Starting XI" else ("home",))]


def _render_plan(plan, layout, side, assets=None):
    facts=plan["source"]["data"]
    if plan["template"]=="Starting XI":
        facts={**facts,"side":side}
    if plan["template"] in ("Breaking News","Transfer News"):
        facts={**facts,"editorial_source_url":plan["source"].get("source_url")}
    return render(plan["template"],facts,layout,assets=assets)


def visual_comparison(template, layout, fingerprint):
    """Require a private human comparison of these pixels with the exact approved reference."""
    name,reference_hash=APPROVED_REFERENCES[(template,layout)]
    root=Path(os.getenv("CORPORATE_CREATIVE_VISUAL_REVIEW","/app/private/creative-visual-review")).resolve()
    if not isinstance(fingerprint,str) or len(fingerprint)!=64 or any(c not in "0123456789abcdef" for c in fingerprint):
        return None
    try:
        with (root/"references"/name).open("rb") as source:
            reference=source.read(32*1024*1024+1)
        if len(reference)>32*1024*1024 or sha256(reference).hexdigest()!=reference_hash:
            return None
        with (root/"decisions"/(fingerprint+".json")).open("rb") as source:
            decision=json.loads(source.read(4097))
        if (decision.get("approved") is not True or decision.get("render_sha256")!=fingerprint
                or decision.get("reference_sha256")!=reference_hash
                or any(decision["checks"].get(check) is not True for check in VISUAL_CHECKS)):
            return None
        return {"reference":name,"reference_sha256":reference_hash,"render_sha256":fingerprint,
                "reviewer":core.short(decision["reviewer"],120)}
    except (OSError, core.Issue, ValueError, TypeError, KeyError, AttributeError):
        return None


def photos_ready(assets):
    photos=[record for record in assets.records.values() if record.get("kind")=="fresh-photo"] if assets else []
    return bool(photos) and all(item["status"]=="available" for item in photos)


def validate_plan(plan, assets=None, *, comparisons=None):
    previews={}
    for layout,side in preview_variants(plan["template"]):
        pixels=_render_plan(plan,layout,side,assets)
        fingerprint=sha256(pixels.tobytes()).hexdigest()
        decision=visual_comparison(plan["template"],layout,fingerprint)
        if decision:
            previews[f"{layout}:{side}"]=fingerprint
            if comparisons is not None:
                comparisons[f"{layout}:{side}"]=decision
    if (len(previews)!=len(preview_variants(plan["template"]))
            or plan["template"] in creative_photos.PHOTO_TEMPLATES and not photos_ready(assets)):
        return {}
    return previews


def private_preview(db, plan_id, layout, side="home", *, candidate=False):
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
    if candidate:
        # Reviewers need the exact still before recording a visual decision.
        # Fresh-photo and editing permissions still apply, with no public or motion path.
        assets=preview_assets()
        image=_render_plan(plan,layout,side,assets)
        if not photos_ready(assets):
            raise core.Issue("NOT APPROVED: eligible fresh action photographs are missing",409)
        output=BytesIO()
        image.save(output,"PNG")
        return output.getvalue(),plan["template"],sha256(image.tobytes()).hexdigest()
    review=(core.decode(qa["result"]) or {}).get("creative",{})
    assets=preview_assets(reviewed=review["asset_review"]) if "asset_review" in review else None
    reviewed=review.get("validated_previews",{})
    if plan["template"] in creative_photos.PHOTO_TEMPLATES and (
        not reviewed or not review.get("visual_comparisons")
        or not any(item.get("kind")=="fresh-photo" for item in review.get("asset_review",{}).values())
    ):
        raise core.Issue("NOT APPROVED: artwork held for fresh photography and reference review",409)
    image=_render_plan(plan,layout,side,assets)
    if assets and any(item["status"]!="available" for item in assets.records.values()
                      if item.get("kind")=="fresh-photo"):
        raise core.Issue("Artwork held because a reviewed photograph is no longer eligible",409)
    fingerprint=sha256(image.tobytes()).hexdigest()
    decision=visual_comparison(plan["template"],layout,fingerprint)
    if (reviewed.get(f"{layout}:{side}")!=fingerprint or not decision
            or review.get("visual_comparisons",{}).get(f"{layout}:{side}")!=decision):
        raise core.Issue("NOT APPROVED: current artwork does not match the reviewed proof",409)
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
