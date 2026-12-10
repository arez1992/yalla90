"""Internal metrics without exposing fixture records or activating shadow jobs."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3


def summarize(results, journal=None, cache=None):
    output={key:results.get(key) for key in ("n","leagues","first","last","training_cpu","peak_rss_kib")}
    output["quality"]={k:{field:v["overall"][field] for field in ("log_loss","brier","top_ece","draw_ece")}
                       for k,v in results["results"].items()}
    output["local_shadow"]={"live":0,"simulation":0,"latest_receipt_age_seconds":None,
                            "result_revisions":0,"source_receipts":0}
    output["quota"]={"attempts":0,"balance":None,"interrupted":None}
    if journal:
        with sqlite3.connect(Path(journal).resolve().as_uri()+"?mode=ro",uri=True) as db:
            stats=output["local_shadow"]
            for kind,n in db.execute("SELECT kind,COUNT(*) FROM v3_forecasts GROUP BY kind"):
                stats[kind]=n
            for key,kind in (("result_revisions","result"),("source_receipts","response")):
                stats[key]=db.execute("SELECT COUNT(*) FROM v3_events WHERE kind=?",(kind,)).fetchone()[0]
            t=db.execute("SELECT MAX(received_at) FROM v3_events").fetchone()[0]
            if t:
                stats["latest_receipt_age_seconds"]=(datetime.now(timezone.utc)-datetime.fromisoformat(t)).total_seconds()
    if cache:
        with sqlite3.connect(Path(cache).resolve().as_uri()+"?mode=ro",uri=True) as db:
            row=db.execute("SELECT attempts,balance,blocked FROM budget ORDER BY day DESC LIMIT 1").fetchone()
            if row:
                output["quota"]=dict(zip(output["quota"],row))
    return output


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("summary",type=Path);p.add_argument("--journal",type=Path);p.add_argument("--cache",type=Path)
    a=p.parse_args()
    print(json.dumps(summarize(json.loads(a.summary.read_text()),a.journal,a.cache),indent=2))
