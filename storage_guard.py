"""Keeps the data volume from filling up: reports the largest files, removes regenerable image caches and
truncates oversized SQLite write-ahead logs (a WAL that is never checkpointed grows until the disk is full)."""
import glob
import os
import sqlite3
import time
from contextlib import closing

WAL_LIMIT = 64 * 1024 * 1024
CARD_TTL = 3600


def _files(roots):
    seen = set()
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        for d, _, names in os.walk(root):
            for n in names:
                p = os.path.join(d, n)
                if p in seen or os.path.islink(p):
                    continue
                seen.add(p)
                try:
                    yield p, os.path.getsize(p), os.path.getmtime(p)
                except OSError:
                    pass


def report(roots, top=25):
    files = sorted(_files(roots), key=lambda x: -x[1])
    total = sum(s for _, s, _ in files)
    print(f"[storage] {len(files)} files, {total / 1e9:.2f} GB under {', '.join(r for r in roots if r)}", flush=True)
    for p, s, _ in files[:top]:
        print(f"[storage] {s / 1e6:10.1f} MB  {p}", flush=True)
    return total


def trim_cards(card_dir, max_age=CARD_TTL):
    """Generated share-card PNGs are rebuilt on demand; crests are kept."""
    n = 0
    now = time.time()
    for p in glob.glob(os.path.join(card_dir, "*.png")):
        name = os.path.basename(p)
        if name.startswith("crest-"):
            continue
        try:
            if now - os.path.getmtime(p) > max_age:
                os.remove(p)
                n += 1
        except OSError:
            pass
    return n


def checkpoint(roots, limit=WAL_LIMIT):
    out = []
    for p, s, _ in list(_files(roots)):
        if not p.endswith("-wal") or s < limit:
            continue
        dbf = p[:-4]
        try:
            with closing(sqlite3.connect(dbf, timeout=20)) as c:
                r = c.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            out.append((dbf, s, tuple(r)))
            print(f"[storage] checkpoint {dbf}: wal {s / 1e6:.1f} MB -> {tuple(r)}", flush=True)
        except Exception as e:
            print(f"[storage] checkpoint {dbf} failed: {e}", flush=True)
    return out
