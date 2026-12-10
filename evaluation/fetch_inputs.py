"""Fetch the exact public bytes listed in a frozen manifest, if still available."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

OPENFOOTBALL = "e0819dc1af0f2e38c95e7c402529725d16316b71"


def url_for(relative):
    provider,folder,file=Path(relative).parts
    if provider=="openfootball":
        return f"https://raw.githubusercontent.com/openfootball/football.json/{OPENFOOTBALL}/{folder}/{file}"
    if provider!="football-data":
        raise ValueError(provider)
    if folder=="extra":
        return f"https://www.football-data.co.uk/new/{file}"
    y=int(folder)
    return f"https://www.football-data.co.uk/mmz4281/{y%100:02d}{(y+1)%100:02d}/{file}"


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("destination",type=Path)
    args=p.parse_args()
    manifest=json.loads(args.manifest.read_text())

    def fetch(entry):
        relative, expected=entry
        dest=args.destination / relative
        if dest.exists():
            data=dest.read_bytes()
        else:
            try:
                with urlopen(url_for(relative),timeout=20) as response:
                    data=response.read()
            except OSError as exc:
                return relative,str(exc)
        if hashlib.sha256(data).hexdigest()!=expected:
            return relative,"SHA-256 differs from the frozen capture"
        dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.exists():
            dest.write_bytes(data)
        return relative,None

    with ThreadPoolExecutor(5) as pool:
        failed=[(name,reason) for name,reason in pool.map(fetch,manifest["files"].items()) if reason]
    for name,reason in failed:
        print(f"{name}: {reason}")
    if failed:
        raise SystemExit(f"{len(failed)} frozen files unavailable or changed")
    print(f"Verified {len(manifest['files'])} input files")


if __name__=="__main__":
    main()
