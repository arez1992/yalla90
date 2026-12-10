"""Reconcile an isolated archive copy against authenticated API-Football fixture exports."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import archive_policy


def identity(row):
    return tuple(str(row[field]) for field in ("league", "hk", "ak"))


def observation(entry):
    fixture, teams = entry["fixture"], entry["teams"]
    score = entry["score"]["fulltime"]
    return (str(entry["league"]["id"]), str(teams["home"]["id"]), str(teams["away"]["id"]),
            archive_policy.instant(fixture["date"]), fixture["status"]["short"],
            score["home"], score["away"])


def reconcile(archive, legacy, responses, now):
    premium = [row for row in legacy if row.get("free") is False]
    targets = Counter(str(row["id"]) for row in premium)
    public_rows = {str(row["id"]): row for row in premium}
    evidence = defaultdict(set)
    malformed = set()
    for response in responses:
        if response.get("errors") or not isinstance(response.get("response"), list):
            raise ValueError("Provider export is incomplete or reports an error")
        for record in response["response"]:
            fixture_id = str(record.get("fixture", {}).get("id"))
            if fixture_id not in targets:
                continue
            try:
                evidence[fixture_id].add(observation(record))
            except (KeyError, TypeError):
                malformed.add(fixture_id)
    result, counts = dict(archive), Counter()
    for key, occurrences in targets.items():
        original = archive.get(key)
        candidates = evidence[key]
        if occurrences != 1:
            counts["duplicate_legacy_id"] += 1
            status = False
        elif original is None:
            counts["missing_private_archive_record"] += 1
            continue
        elif (identity(original) != identity(public_rows[key])
              or archive_policy.instant(original["kickoff"]) != archive_policy.instant(public_rows[key]["kickoff"])
              or any(original.get(field) != public_rows[key].get(field) for field in ("hg", "ag"))):
            counts["archive_snapshot_mismatch"] += 1
            status = False
        elif key in malformed or len(candidates) > 1:
            counts["conflicting_or_malformed_provider_records"] += 1
            status = False
        elif not candidates:
            counts["missing_provider_record"] += 1
            status = False
        else:
            league, home, away, kickoff, state, hg, ag = next(iter(candidates))
            status = (
                (league, home, away) == identity(original)
                and archive_policy.final_score(
                    kickoff.isoformat() if kickoff else None, state,
                    (hg, ag), original["kickoff"], now
                ) == (original.get("hg"), original.get("ag"))
            )
            if not status:
                counts["identity_kickoff_status_or_score_mismatch"] += 1
        if original is None:
            continue
        candidate = dict(original)
        if status:
            archive_policy.settle(candidate, kickoff.isoformat(), state, (hg, ag), now)
            counts["verified"] += 1
        else:
            archive_policy.block(candidate)
        result[key] = candidate
    summary = {"targeted": len(targets), "unresolved": len(targets) - counts["verified"],
               **counts, "verified": counts["verified"]}
    return result, summary


def projected_snapshot(snapshot, archive, now):
    past = []
    for original in snapshot["past"]:
        archived = archive.get(str(original["id"]))
        if not archived or not archive_policy.eligible(archived, now):
            continue
        if (identity(original) != identity(archived)
                or archive_policy.instant(original["kickoff"]) != archive_policy.instant(archived["kickoff"])
                or any(original.get(field) != archived.get(field) for field in ("hg", "ag"))):
            continue
        past.append({**original, "settlement": archived["settlement"]})
    return {**snapshot, "past": past}


def write_new(path, data):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as output:
        json.dump(data, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Private archive copy")
    parser.add_argument("snapshot", type=Path, help="Matching public snapshot")
    parser.add_argument("output", type=Path, help="New isolated output file")
    parser.add_argument("responses", nargs="*", type=Path,
                        help="Trusted API-Football JSON response files")
    parser.add_argument("--projected-snapshot", type=Path,
                        help="New isolated public snapshot for regression tests")
    args = parser.parse_args()
    original = json.loads(args.archive.read_bytes())
    snapshot = json.loads(args.snapshot.read_bytes())
    responses = [json.loads(path.read_bytes()) for path in args.responses]
    now = datetime.now(timezone.utc)
    result, counts = reconcile(original, snapshot["past"], responses, now)
    write_new(args.output, result)
    if args.projected_snapshot:
        write_new(args.projected_snapshot, projected_snapshot(snapshot, result, now))
    print(json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    main()
