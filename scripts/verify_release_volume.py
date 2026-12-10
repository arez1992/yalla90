"""Print mount-level capacity evidence without reading any production records."""
import argparse
import json
import os
from pathlib import Path


def verify(mount):
    mount = Path(mount).resolve(strict=True)
    table = Path("/proc/self/mountinfo").read_text().splitlines()
    # Linux mountinfo encodes spaces and backslashes in field five.
    mounts = {line.split()[4].replace("\\040", " ").replace("\\134", "\\") for line in table}
    if str(mount) not in mounts:
        raise ValueError(f"{mount} is not a separately visible filesystem mount")
    info = os.statvfs(mount)
    out = {"mount": str(mount), "capacity_bytes": info.f_blocks*info.f_frsize,
           "used_bytes": (info.f_blocks-info.f_bfree)*info.f_frsize,
           "available_to_service_bytes": info.f_bavail*info.f_frsize}
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mount", default="/app/private", nargs="?")
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.mount)))
    except (OSError, ValueError) as error:
        parser.exit(2, str(error) + "\n")
