"""Count research fixture and field coverage without using provider credentials."""
import argparse
from bisect import bisect_left
from collections import defaultdict
import csv
import io
import math
from pathlib import Path

import baseline


def values(row,names,minimum=0):
    try:
        return all(math.isfinite(float(row[k])) and float(row[k])>=minimum for k in names)
    except (ValueError,TypeError,KeyError):
        return False


def coverage(source):
    for league,code in baseline.DOMESTIC.items():
        rows,_=baseline.load(source,code)
        team=defaultdict(list)
        fixtures={(m["date"],m["hk"],m["ak"]) for m in rows}
        for m in rows:
            for field in ("hk","ak"):
                team[m[field]].append(m["date"])
        fields=defaultdict(set)
        for file in baseline.files_for(source,code):
            if file.suffix!=".csv":
                continue
            raw=file.read_text(encoding="utf-8-sig",errors="replace").replace("\x00","")
            for row in csv.DictReader(io.StringIO(raw)):
                try:
                    h=row.get("HomeTeam") or row.get("Home") or row["HT"]
                    a=row.get("AwayTeam") or row.get("Away") or row["AT"]
                    key=(baseline.date(row["Date"]).isoformat()," ".join(h.casefold().split()),
                         " ".join(a.casefold().split()))
                except (KeyError,ValueError,TypeError,AttributeError):
                    continue
                if key not in fixtures:
                    continue
                if values(row,("HS","AS")): fields["shots"].add(key)
                if values(row,("HST","AST")): fields["shots_on_target"].add(key)
                if any(values(row,[p+x for x in "HDA"],1) for p in ("B365","Avg","PS","WH")):
                    fields["odds_triplet"].add(key)
                if row.get("Time"): fields["raw_clock"].add(key)
        supported=sum(min(bisect_left(team[h],d),bisect_left(team[a],d))>0 for d,h,a in fixtures)
        yield {"league":league,"source":code,"fixtures":len(rows),"first":min(m["date"] for m in rows),
               "last":max(m["date"] for m in rows),"both_prior_dates":supported,
               **{k:len(fields[k]) for k in ("shots","shots_on_target","odds_triplet","raw_clock")}}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args()
    rows=list(coverage(a.source))
    with a.output.open("x",newline="") as out:
        w=csv.DictWriter(out,fieldnames=rows[0],lineterminator="\n")
        w.writeheader();w.writerows(rows)
