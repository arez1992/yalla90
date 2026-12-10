"""Read-only, manifest-verified local chronological fixture replay."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
from time import perf_counter
import resource

import baseline as ref
from replay import build_league

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    for name, digest in ref.ENGINE_FILES.items():
        assert hashlib.sha256((ref.ROOT/name).read_bytes()).hexdigest() == digest
    assert ref.manifest(a.source,"domestic") == json.loads(Path(__file__).with_name("domestic-manifest.json").read_text())
    t=perf_counter()
    with ProcessPoolExecutor(max_workers=2) as pool:
        groups=list(pool.map(build_league,[(a.source,l,c) for l,c in ref.DOMESTIC.items()]))
    rows=sorted(x for group in groups for x in group)
    with a.output.open("x") as f:
        json.dump({"rows":rows,"sha256":ref.integrity.digest(rows),"wall":perf_counter()-t,
                   "worker_cpu":resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime,
                   "worker_rss_kib":resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss},f)
