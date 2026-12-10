"""Offline walk-forward evaluation. Requires an explicit track and verified input manifest."""
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "reference"))
import config
import forecast_integrity as integrity
import model

CUTOFF = dt.date(2026, 12, 10)
TEMPORAL = dt.date(2023, 7, 1)
FINAL_START = dt.date(2023, 7, 3)
DOMESTIC = {
    39:"E0",40:"E1",140:"SP1",135:"I1",78:"D1",61:"F1",88:"N1",94:"P1",144:"B1",
    203:"T1",179:"SC0",197:"G1",218:"AUT",207:"SWZ",119:"DNK",71:"BRA",128:"ARG",
    262:"MEX",98:"JPN",253:"USA",188:"au.1",200:"ma.1",233:"eg.1",
}
EXTERNAL = {code: code for code in "CHN FIN IRL NOR POL ROM RUS SWE".split()}
ENGINE_COMMIT = "f3eed45a6cbd07f08f7ed247cae65b4d51f71406"
ROOT = Path(__file__).resolve().parent / "reference"
ENGINE_FILES = {
    "model.py": "e3b23dcd355d38d40171dc71035a2e33817494daecd4ee42ec53787aa38f2907",
    "forecast_integrity.py": "30ea2e4a1f6b3321d21a8751a3184bfcfd47b25f249f1c233324321eacfd4b15",
}


def date(value):
    day,month,year=value.strip().split("/")
    year=int(year)
    if year<100:
        year += 1900 if year>=70 else 2000
    return dt.date(year,int(month),int(day))


def files_for(root, code):
    if "." in code:
        return sorted((root / "openfootball").glob(f"*/{code}.json"))
    return sorted((root / "football-data").glob(f"*/{code}.csv"))


def fixture_rows(path):
    raw = path.read_bytes()
    if path.suffix == ".json":
        year=int(path.parent.name[:4])
        for row in json.loads(raw)["matches"]:
            score=row.get("score")
            score=score.get("ft") if isinstance(score,dict) else score
            yield (year,row.get("date"),row.get("team1"),row.get("team2"),score,None,True)
        return
    text=raw.decode("utf-8-sig",errors="replace").replace("\x00","")
    for row in csv.DictReader(io.StringIO(text)):
        if row.get("Date"):
            extra=path.parent.name=="extra"
            cols=("Home","Away","HG","AG","Res") if extra else (
                "HomeTeam","AwayTeam","FTHG","FTAG","FTR") if "HomeTeam" in row else ("HT","AT","FTHG","FTAG","FTR")
            h,a,hg,ag,res=(row.get(k) for k in cols)
            yield row.get("Season") if extra else path.parent.name,row["Date"],h,a,(hg,ag),res,False


def load(root, code):
    counts=Counter()
    rows, conflicts = {}, set()
    for path in files_for(root,code):
        for year,day,h,a,g,res,is_json in fixture_rows(path):
            counts["source_rows"] += 1
            if is_json and g is None:
                counts["no_score"] += 1
                continue
            try:
                year=int(str(year)[:4])
                day=dt.date.fromisoformat(day) if is_json else date(day)
                h,a=(" ".join(name.casefold().split()) for name in (h,a))
                if not isinstance(g,(list,tuple)) or len(g)!=2:
                    raise ValueError
                if is_json and not integrity.score_pair(g):
                    raise ValueError
                hg,ag=map(int,g)
                label="H" if hg>ag else "D" if hg==ag else "A"
                if not h or not a or h==a or "\ufffd" in h+a or not (0<=hg<=30 and 0<=ag<=30):
                    raise ValueError
                if not is_json and res!=label:
                    raise ValueError
                if not dt.date(year,1,1)<=day<dt.date(year+2,1,1):
                    counts["season_date_mismatch"] += 1
                    continue
            except (ValueError,TypeError,AttributeError,OverflowError):
                counts["invalid"] += 1
                continue
            if day>=CUTOFF:
                counts["outside_cutoff"] += 1
                continue
            key=(day,h,a)
            if key in rows:
                counts["duplicates"] += 1
                if (rows[key]["hg"],rows[key]["ag"])!=(hg,ag):
                    conflicts.add(key)
                continue
            # A nominal calendar coordinate and conservative readiness floor, not observed timestamps.
            k=dt.datetime.combine(day,dt.time(),dt.timezone.utc)
            rows[key]={"date":day.isoformat(), "season":year,"hk":h,"ak":a,"hg":hg,"ag":ag,"status":"FT",
                       "kickoff":integrity.timestamp(k),
                       "result_not_before":integrity.timestamp(k+dt.timedelta(days=1))}
    counts["conflicts"]=len(conflicts)
    return [m for key,m in sorted(rows.items()) if key not in conflicts], counts


def manifest(root, track):
    mapping = DOMESTIC if track=="domestic" else EXTERNAL
    files = {}
    for code in mapping.values():
        paths=files_for(root,code)
        if not paths:
            raise ValueError(f"No source files for {code}")
        files.update({str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
    return {"engine":ENGINE_COMMIT,"track":track,"files":dict(sorted(files.items()))}


def forecast(args):
    root,league,code,track=args
    model.XG_WEIGHT=0
    rows,counts=load(root,code)
    windows, seasons=defaultdict(list),defaultdict(list)
    for m in rows:
        day=dt.date.fromisoformat(m["date"])
        seasons[m["season"]].append(m)
        if track=="final" and day < FINAL_START:
            continue
        windows[(day-dt.timedelta(days=day.weekday()),m["season"])].append(m)
    output=[]
    for (monday,season),targets in sorted(windows.items()):
        origin=dt.datetime.combine(monday,dt.time(),dt.timezone.utc)
        cutoff=origin-dt.timedelta(days=2)
        cutoff_stamp=integrity.timestamp(cutoff)
        origin_stamp=integrity.timestamp(origin)
        train=[m for y in (season-2,season-1,season) for m in seasons[y]
               if m["kickoff"] < cutoff_stamp and integrity.eligible_result(m,cutoff,historical=True)]
        fit=model.fit(train,origin_stamp)
        if not fit:
            counts["warmup"] += len(targets)
            continue
        freq=Counter(team for m in train for team in (m["hk"],m["ak"]))
        scores=defaultdict(float)
        for m in train:
            age=(origin.date()-dt.date.fromisoformat(m["date"])).days
            scores[(m["hg"],m["ag"])] += math.exp(-model.XI*age)
        ref_score=max(scores,key=lambda key:(scores[key],key))
        ref=[fit["rates"][k] for k in ("H","D","A","O25","BTTS")]
        for m in targets:
            try:
                p=model.predict(fit,m["hk"],m["ak"])
            except model.InvalidScoreGrid:
                counts["invalid_grid"]+=1
                continue
            identity=integrity.digest([track,str(league),m["date"],m["hk"],m["ak"],origin_stamp,ENGINE_COMMIT])
            output.append({"forecast_id":identity,"forecast_kind":"historical_simulation","issued_at":None,
                "simulated_at":origin_stamp,"feature_cutoff_at":cutoff_stamp,"league":str(league),"date":m["date"],
                "season":season,"y":[m["hg"],m["ag"]],"p":[p["pH"],p["pD"],p["pA"]],
                "o25":p["o25"],"btts":p["btts"],"score":p["score"],"tip":p["tip"],
                "support":min(freq[m["hk"]],freq[m["ak"]]),"ref":ref,"ref_score":f"{ref_score[0]}-{ref_score[1]}"})
    print(f"{track} {league}: {len(output)} scored",file=sys.stderr,flush=True)
    return str(league), dict(counts),output


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track",choices=("domestic","final"))
    parser.add_argument("source",type=Path)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("output",type=Path,nargs="?")
    parser.add_argument("--freeze",action="store_true")
    parser.add_argument("--workers",type=int,default=3)
    args=parser.parse_args()
    for name,expected in ENGINE_FILES.items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected:
            raise SystemExit(f"Baseline engine file differs from {ENGINE_COMMIT}: {name}")
    current=manifest(args.source,args.track)
    if args.freeze:
        with args.manifest.open("x",encoding="utf-8") as f:
            json.dump(current,f,indent=2,sort_keys=True)
            f.write("\n")
        return
    if not args.output:
        parser.error("Choose an output directory outside source and production directories.")
    if json.loads(args.manifest.read_text())!=current:
        raise SystemExit("Source files differ from the frozen manifest")
    args.output.mkdir(exist_ok=False)
    mapping=DOMESTIC if args.track=="domestic" else EXTERNAL
    jobs=[(args.source,lid,code,args.track) for lid,code in mapping.items()]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        results=dict()
        for league,counts,rows in pool.map(forecast,jobs):
            results[league]=counts
            with (args.output/f"{league}.jsonl").open("x",encoding="utf-8") as f:
                for row in rows:
                    f.write(integrity.canonical(row).decode()+"\n")
    (args.output/"coverage.json").write_text(json.dumps(results,indent=2,sort_keys=True)+"\n")


if __name__=="__main__":
    main()
