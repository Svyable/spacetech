"""Research evidence collection from public NOAA GOES data."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from .radiation import digest, hindcast, issue, retrieve, score


def write(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + chr(10))


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--revision", required=True)
    p.add_argument("--prior", type=Path)
    args = p.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    obs, source_hash, retrieved = retrieve()
    if args.prior:
        scores = []
        for path in sorted(args.prior.rglob("forecast.json")):
            payload = json.loads(path.read_text())
            record = payload["forecast"]
            if digest(record) != payload["sha256"]:
                raise ValueError("forecast digest mismatch: " + str(path))
            scores.append(score(record, obs, retrieved))
        write(args.output / "scores.json", {"scores": scores, "source_sha256": source_hash})
    record = issue(obs, source_hash, retrieved, datetime.now(timezone.utc), args.revision)
    write(args.output / "forecast.json", {"forecast": record, "sha256": digest(record)})
    replay = hindcast(obs, retrieved)
    replay["source_sha256"] = source_hash
    replay["retrieved_utc"] = retrieved.isoformat()
    write(args.output / "replay.json", replay)
    print(json.dumps(replay, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
