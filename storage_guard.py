"""Keeps the data volume from filling up: reports the largest files, removes regenerable image caches and
truncates oversized SQLite write-ahead logs (a WAL that is never checkpointed grows until the disk is full)."""
import glob
import os
import sqlite3
import time
from contextlib import closing

WAL_LIMIT = 64 * 1024 * 1024
CARD_TTL = 3600
CARD_CAP = 300 * 1024 * 1024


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


def trim_cards(card_dir, max_age=CARD_TTL, max_bytes=CARD_CAP):
    """Generated share-card PNGs are rebuilt on demand: remove those older than max_age, then the oldest until the
    folder is under max_bytes. Cached crests are kept."""
    n = 0
    now = time.time()
    keep = []
    for p in glob.glob(os.path.join(card_dir, "*.png")) + glob.glob(os.path.join(card_dir, "*.jpg")):
        if os.path.basename(p).startswith("crest-"):
            continue
        try:
            st = os.stat(p)
            if now - st.st_mtime > max_age:
                os.remove(p)
                n += 1
            else:
                keep.append((st.st_mtime, st.st_size, p))
        except OSError:
            pass
    total = sum(s for _, s, _ in keep)
    for _, size, p in sorted(keep):
        if total <= max_bytes:
            break
        try:
            os.remove(p)
            total -= size
            n += 1
        except OSError:
            pass
    return n


_LAST = [0.0]


def trim_cards_soon(card_dir, every=120):
    """Cheap to call on every card request: trims at most once per `every` seconds."""
    if time.time() - _LAST[0] < every:
        return 0
    _LAST[0] = time.time()
    return trim_cards(card_dir)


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
