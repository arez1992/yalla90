"""Deterministic metrics for separated retrospective baseline tracks."""
import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import random

EPS = 1e-9
KEYS = ("acc", "brier", "log_loss", "ou_acc", "ou_brier", "ou_log_loss",
        "btts_acc", "btts_brier", "btts_log_loss", "exact", "tip_acc",
        "home_acc", "ref_acc", "ref_brier", "ref_log_loss", "ref_ou_acc",
        "ref_ou_brier", "ref_ou_log_loss", "ref_btts_acc", "ref_btts_brier",
        "ref_btts_log_loss", "ref_exact", "paired_log_loss")


def label(y):
    h,a=y
    return 0 if h>a else 2 if h<a else 1


def selected_tip(p,y):
    h,a=y
    return {"H":h>a,"D":h==a,"A":h<a,"1X":h>=a,"X2":h<=a,
            "O15":h+a>1,"U15":h+a<=1,"O25":h+a>2,"U25":h+a<=2,
            "O35":h+a>3,"U35":h+a<=3}[p]


def classify(p,k):
    return int(max(range(3),key=p.__getitem__)==k),sum((x-int(i==k))**2 for i,x in enumerate(p)),-math.log(max(EPS,p[k]))


def bin_score(p,y):
    return int((p>=.5)==y),(p-y)**2,-math.log(max(EPS,p if y else 1-p))


def vector(r):
    y=r["y"]
    k=label(y)
    score=f"{y[0]}-{y[1]}"
    p=[x/sum(r["p"]) for x in r["p"]]
    q=r["ref"]
    goals=sum(y)>2
    both=min(y)>0
    primary=classify(p,k)
    reference=classify(q[:3],k)
    return [*primary,*bin_score(r["o25"],goals),*bin_score(r["btts"],both),int(r["score"]==score),
            int(selected_tip(r["tip"]["k"],y)),int(k==0),*reference,*bin_score(q[3],goals),
            *bin_score(q[4],both),int(r["ref_score"]==score),primary[2]-reference[2]]


def metrics(rows):
    n=len(rows)
    if not n:
        return {"n":0}
    sums=[0]*len(KEYS)
    for row in rows:
        for i,value in enumerate(row["_v"]):
            sums[i]+=value
    return {"n":n,"from":min(rows,key=lambda r:r["date"])["date"],
            "to":max(rows,key=lambda r:r["date"])["date"],
            **{key:value/n for key,value in zip(KEYS,sums)}}


def calibration(rows):
    names=("top_1x2","home","draw","away","over25","btts","tip")
    bins={name:[[0,0.0,0] for _ in range(10)] for name in names}
    for r in rows:
        y=r["y"]
        k=label(y)
        p=[x/sum(r["p"]) for x in r["p"]]
        pairs=((max(p),r["_v"][0]),*( (x,k==i) for i,x in enumerate(p) ),
               (r["o25"],sum(y)>2),(r["btts"],min(y)>0),
               (r["tip"]["p"],selected_tip(r["tip"]["k"],y)))
        for name,(probability,hit) in zip(names,pairs):
            cell=bins[name][min(9,int(probability*10))]
            cell[0]+=1
            cell[1]+=probability
            cell[2]+=int(hit)
    return {k:{"ece":sum(abs(s-h) for _,s,h in grouped)/len(rows),
               "bins":[{"lower":i/10,"n":n,"mean":s/n,"observed":h/n}
                       for i,(n,s,h) in enumerate(grouped) if n]} for k,grouped in bins.items()}


def uncertainty(rows):
    groups=defaultdict(lambda:[0]*(len(KEYS)+1))
    for r in rows:
        cell=groups[r["date"][:7]]
        cell[0]+=1
        for i,v in enumerate(r["_v"],1):
            cell[i]+=v
    blocks=list(groups.values())
    rng=random.Random(2601210)
    samples=[[] for _ in KEYS]
    for _ in range(1000):
        totals=[0]*(len(KEYS)+1)
        for block in rng.choices(blocks,k=len(blocks)):
            for i,v in enumerate(block):
                totals[i]+=v
        for i,s in enumerate(totals[1:]):
            samples[i].append(s/totals[0])
    return {"months":len(blocks),"intervals":{
        k:[sorted(v)[24],sorted(v)[974]] for k,v in zip(KEYS,samples)
    }}


def wilson(hits,n):
    if not n:
        return None
    p=hits/n
    z=1.959964
    mid=p+z*z/(2*n)
    radius=z*math.sqrt((p*(1-p)+z*z/(4*n))/n)
    return [(mid-radius)/(1+z*z/n),(mid+radius)/(1+z*z/n)]


def split(rows,key):
    groups=defaultdict(list)
    for row in rows:
        groups[key(row)].append(row)
    return groups


def detail(rows):
    counts=[[0,0,0] for _ in range(3)]
    for row in rows:
        counts[label(row["y"])][max(range(3),key=row["p"].__getitem__)]+=1
    true=sum(counts[1])
    predicted=sum(row[1] for row in counts)
    tp=counts[1][1]
    cohorts={}
    for key,lo,hi in (("low",0,.65),("medium",.65,.75),("high",.75,1.01)):
        group=[r for r in rows if lo<=r["tip"]["p"]<hi]
        if group:
            cohorts[key]={"n":len(group),"mean_confidence":sum(r["tip"]["p"] for r in group)/len(group),
                          "hit_rate":sum(r["_v"][10] for r in group)/len(group),
                          "wilson":wilson(sum(r["_v"][10] for r in group),len(group))}
    cold={name:metrics([r for r in rows if lo<=r["support"]<hi])
          for name,lo,hi in (("cold",0,1),("thin",1,5),("established",5,10000))}
    return {"overall":metrics(rows),"uncertainty":uncertainty(rows),"calibration":calibration(rows),
            "draw":{"actual":true,"predicted":predicted,"correct":tp,"recall":tp/true if true else None,
                    "precision":tp/predicted if predicted else None,"recall_wilson":wilson(tp,true),
                    "precision_wilson":wilson(tp,predicted),"confusion_HDA":counts},
            "confidence":cohorts,"cold_start":cold,
            "league":{k:metrics(g) for k,g in sorted(split(rows,lambda r:r["league"]).items())},
            "year":{k:metrics(g) for k,g in sorted(split(rows,lambda r:r["date"][:4]).items())}}


def read(directory):
    rows=[]
    seen=set()
    for file in sorted(directory.glob("*.jsonl")):
        with file.open(encoding="utf-8") as stream:
            for line in stream:
                raw=json.loads(line)
                identity=raw["forecast_id"]
                if identity in seen or raw["issued_at"] is not None or raw["forecast_kind"]!="historical_simulation":
                    raise ValueError("Invalid or duplicate retrospective evidence")
                if not raw["feature_cutoff_at"] < raw["simulated_at"] or raw["date"]<raw["simulated_at"][:10]:
                    raise ValueError("Invalid simulation chronology")
                seen.add(identity)
                raw["_v"]=vector(raw)
                rows.append(raw)
    if not rows:
        raise ValueError("No predictions in output directory")
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("domestic",type=Path)
    parser.add_argument("final",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    domestic,final=read(args.domestic),read(args.final)
    if any(r["date"]<"2023-07-03" for r in final) or {r["league"] for r in domestic}&{r["league"] for r in final}:
        raise ValueError("Holdout membership changed")
    args.output.mkdir(exist_ok=True)
    summary={
        "domestic":detail(domestic),
        "development":detail([r for r in domestic if r["date"]<"2023-07-01"]),
        "temporal_reference":detail([r for r in domestic if r["date"]>="2023-07-01"]),
        "final":detail(final),
        "final_shortfall":max(0,5000-len(final)),
        "exclusions":{"domestic":json.loads((args.domestic/"coverage.json").read_text()),
                      "final":json.loads((args.final/"coverage.json").read_text())},
    }
    (args.output/"summary.json").write_text(json.dumps(summary,sort_keys=True,indent=2)+"\n")
    with (args.output/"league-season.csv").open("w",newline="",encoding="utf-8") as stream:
        cols=("track","league","season","n","from","to",*KEYS[:11])
        writer=csv.DictWriter(stream,cols,extrasaction="ignore",lineterminator="\n")
        writer.writeheader()
        for track, rows in (("domestic",domestic),("final",final)):
            for (league,season),group in sorted(split(rows,lambda r:(r["league"],r["season"])).items()):
                entry=metrics(group)
                writer.writerow({"track":track,"league":league,"season":season,
                                 **{k:round(v,6) if type(v) is float else v for k,v in entry.items()}})
    if summary["final_shortfall"]:
        print(f"Final scored fixture shortfall: {summary['final_shortfall']}")
        raise SystemExit(2)


if __name__=="__main__":
    main()
