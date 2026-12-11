"""Render actual public match facts where present and blank proofs otherwise."""
import argparse
from datetime import datetime, timezone
from io import BytesIO
import json
from pathlib import Path

from PIL import Image

import archive_policy
from corporate import core, creative

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("snapshot",type=Path)
args=parser.parse_args()
snapshot=json.loads(args.snapshot.read_text())
current=datetime.now(timezone.utc)


def match_facts(row):
    return {"home":snapshot["teams"][row["hk"]][0],"away":snapshot["teams"][row["ak"]][0],
            "home_id":row["hk"],"away_id":row["ak"],"kickoff":core.instant(row["kickoff"])}


upcoming=next((row for row in snapshot["matches"] if core.instant(row["kickoff"])>core.stamp(current)),None)
settled=next((row for row in reversed(snapshot["past"]) if archive_policy.eligible(row,current)),None)
facts_by_category={
    "Match Preview":match_facts(upcoming) if upcoming else None,
    "Full Time":{**match_facts(settled),"score":[settled["hg"],settled["ag"]]} if settled else None,
}
folder=Path(__file__).parent/"locked-proofs"
folder.mkdir(exist_ok=True)
frames=[]
for (category,layout),(filename,_,_) in creative.MASTERS.items():
    stem=Path(filename).stem.lower().replace("_","-")
    facts=facts_by_category.get(category)
    frame=creative.render(category,facts,layout,sample=True)
    target=folder/(stem+".jpg")
    frame.save(target,"JPEG",quality=90,optimize=True)
    with Image.open(target) as reopened:
        assert reopened.size==creative.FORMATS[layout]
        reopened.verify()
    if category in ("Match Preview","Full Time") and facts:
        png=BytesIO()
        frame.save(png,"PNG")
        (folder/(stem+".mp4")).write_bytes(creative.motion(png.getvalue(),category))
    frame.thumbnail((226,410),Image.Resampling.LANCZOS)
    frames.append(frame)
    print(stem,creative.FORMATS[layout],"verified public facts" if facts else "blank master proof",flush=True)
sheet=Image.new("RGB",(960,850),"#171717")
for i,frame in enumerate(frames):
    sheet.paste(frame,((i%4)*240+(240-frame.width)//2,(i//4)*425+7))
sheet.save(folder/"contact-sheet.jpg",quality=90,optimize=True)
