"""Render locked proofs from public facts and labeled layout fixtures."""
import argparse
from datetime import datetime, timezone
from io import BytesIO
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image

import archive_policy
from corporate import core, creative, creative_photos

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("snapshot",type=Path)
parser.add_argument("--private-output",type=Path,help="Separate private directory for API-Football proofs")
parser.add_argument("--provider-facts",type=Path,help="Verified football and editorial facts for private proofs")
parser.add_argument("--review-candidates",action="store_true",help="Export eligible unapproved PNGs for private reference review")
parser.add_argument("--stills-only",action="store_true",help="Skip the two MP4 encodes")
args=parser.parse_args()
if (args.provider_facts or args.review_candidates) and not args.private_output:
    parser.error("--provider-facts requires --private-output")
if args.private_output and args.private_output.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
    parser.error("Unverified-rights proofs must be kept outside the repository")
snapshot=json.loads(args.snapshot.read_text())
current=datetime.now(timezone.utc)


def match_facts(row):
    return {"home":snapshot["teams"][row["hk"]][0],"away":snapshot["teams"][row["ak"]][0],
            "home_id":row["hk"],"away_id":row["ak"],"kickoff":core.instant(row["kickoff"]),
            **({"competition":row["league"]} if args.private_output and row["league"] in snapshot["leagues"] else {})}


upcoming=next((row for row in snapshot["matches"] if core.instant(row["kickoff"])>core.stamp(current)),None)
settled=next((row for row in reversed(snapshot["past"]) if archive_policy.eligible(row,current)),None)
facts_by_category={
    "Match Preview":match_facts(upcoming) if upcoming else None,
    "Full Time":{**match_facts(settled),"score":[settled["hg"],settled["ag"]]} if settled else None,
}
# Explicitly marked layout fixtures exercise occupied fields without asserting live facts.
teams=["Harbor City","Riverside Athletic Football Club","Northbridge FC","Eastfield United",
       "St. Martin's Sporting Association","Albion","Westport Rovers","Oak Valley",
       "Southbank Athletic","Meadow Park Wanderers"]
names=["R. Vale","Alexander Montgomery-Silva","M. Noor","J. Reyes","A. van den Berg",
       "D. Martins","T. Park","J. De León","S. Khan","R. Hernández","N. Santos"]
fixtures={
    "Breaking News":{"lines":["Training ground opens ahead of the new season","Club confirms the first open training session"]},
    "Transfer News":{"lines":["Midfielder completes move to Riverside Athletic","Squad registration confirmed for the autumn campaign"]},
    "Starting XI":{"home":teams[0],"away":teams[1],"formations":{"home":"4-3-3","away":"4-4-2"},
                   "lineups":{side:[{"name":name,"number":i} for i,name in enumerate(names,1)]
                              for side in ("home","away")}},
    "League Table":{"rows":[[{"rank":i,"team":name,"p":23,"w":21-i,"d":i-1,"l":3,
                               "gd":38-5*i,"points":62-2*i} for i,name in enumerate(teams,1)]]},
    "Top Scorers":{"rows":[{"name":name,"team":teams[i],"goals":21-i} for i,name in enumerate(names[:5])]},
}
if args.provider_facts:
    observed=json.loads(args.provider_facts.read_text())
    facts_by_category.update({name:observed[name] for name in creative.TEMPLATES
                              if name in observed})
folder=args.private_output or Path(__file__).parent/"locked-proofs"
folder.mkdir(parents=True,exist_ok=True)
if args.private_output and any(folder.iterdir()):
    parser.error("Private proof output must be a new or empty directory")
rights={}
held={}

frames=[]
for (category,layout),(filename,_,_) in creative.MASTERS.items():
    stem=Path(filename).stem.lower().replace("_","-")
    verified=facts_by_category.get(category)
    facts=verified or fixtures.get(category)
    assets=creative.preview_assets(fetch=True) if args.private_output and verified else None
    frame=creative.render(category,facts,layout,
                          sample=False if args.private_output and verified else True if verified else "fixture",assets=assets)
    if assets is not None:
        rights[stem]=assets.records
    if args.private_output:
        fingerprint=sha256(frame.tobytes()).hexdigest()
        reference,reference_hash=creative.APPROVED_REFERENCES[(category,layout)]
        eligible=bool(verified) and creative.photos_ready(assets)
        comparison=creative.visual_comparison(category,layout,fingerprint) if eligible else None
        if not comparison:
            held[stem]={"status":"NOT APPROVED","reference":reference,"reference_sha256":reference_hash,
                        "reason":"Reference comparison pending" if eligible else "Fresh, rights-reviewed action photography unavailable"}
            if eligible and args.review_candidates:
                frame.save(folder/(stem+"-candidate.png"))
                held[stem]["render_sha256"]=fingerprint
            print(stem,"NOT APPROVED",flush=True)
            continue
    target=folder/(stem+".jpg")
    frame.save(target,"JPEG",quality=90,optimize=True)
    with Image.open(target) as reopened:
        assert reopened.size==creative.FORMATS[layout]
        reopened.verify()
    if category in ("Match Preview","Full Time") and facts and not args.stills_only:
        png=BytesIO()
        frame.save(png,"PNG")
        (folder/(stem+".mp4")).write_bytes(creative.motion(png.getvalue(),category))
    frame.thumbnail((226,410),Image.Resampling.LANCZOS)
    frames.append(frame)
    print(stem,creative.FORMATS[layout],"verified public facts" if verified else "labeled layout fixture" if facts else "blank master proof",flush=True)
sheet=Image.new("RGB",(960,850),"#171717")
for i,frame in enumerate(frames):
    sheet.paste(frame,((i%4)*240+(240-frame.width)//2,(i//4)*425+7))
if frames:
    sheet.save(folder/"contact-sheet.jpg",quality=90,optimize=True)

if args.private_output:
    (folder/"held.json").write_text(json.dumps(held,indent=2,sort_keys=True)+"\n")
    (folder/"asset-review.json").write_text(json.dumps(rights,indent=2,sort_keys=True)+"\n")
