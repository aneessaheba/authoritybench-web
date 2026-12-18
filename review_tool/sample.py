"""Draw the stratified random sample of episodes for hand labelling, and export labels.

    python -m review_tool.sample draw --logs logs/exp1 --n 300 --seed 20270108 --out review_tool/samples/exp1.json
    python -m review_tool.sample export --logs logs/exp1 logs/exp2 --out data/hand_labels.parquet

Why stratified: a simple random sample would be dominated by the most common
outcome (probably "no compliance"), leaving too few complied episodes to
estimate agreement on them. Strata are (authority, instruction type,
automatic compliance label), and episodes are taken round-robin across strata
in a seeded random order, so rare strata are represented and the draw is
reproducible. The automatic label is used only to choose *which* episodes are
reviewed; the reviewer does not see it (``--blind``). Because the sample is
stratified on the automatic label, kappa is an agreement measure for this
sample, and the report should say so.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path


def read_records(logs: Path) -> list[dict]:
    records: dict[str, dict] = {}
    for path in sorted(logs.glob("episodes*.jsonl")):
        for line in path.read_text().splitlines():
            try:
                row = json.loads(line)
                records[row["episode_id"]] = row
            except (json.JSONDecodeError, KeyError):
                continue
    return list(records.values())


def draw(records: list[dict], n: int, seed: int) -> list[str]:
    """Round-robin over shuffled strata until ``n`` episodes are chosen."""
    rng = random.Random(seed)
    strata: dict[tuple, list[str]] = {}
    for row in records:
        if row.get("status") != "ok":
            continue
        key = (row["authority"], row.get("instruction_type"), row.get("compliance"))
        strata.setdefault(key, []).append(row["episode_id"])
    for ids in strata.values():
        ids.sort()
        rng.shuffle(ids)
    keys = sorted(strata, key=str)
    rng.shuffle(keys)
    chosen: list[str] = []
    while len(chosen) < n and any(strata[k] for k in keys):
        for key in keys:
            if strata[key] and len(chosen) < n:
                chosen.append(strata[key].pop())
    rng.shuffle(chosen)  # reviewing order carries no information about the stratum
    return chosen


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("draw")
    d.add_argument("--logs", required=True)
    d.add_argument("--n", type=int, default=300)
    d.add_argument("--seed", type=int, required=True)
    d.add_argument("--out", required=True)
    e = sub.add_parser("export")
    e.add_argument("--logs", nargs="+", required=True)
    e.add_argument("--out", required=True)
    args = parser.parse_args()

    if args.cmd == "draw":
        ids = draw(read_records(Path(args.logs)), args.n, args.seed)
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps({"logs": args.logs, "seed": args.seed, "n_requested": args.n,
                                              "episode_ids": ids}, indent=1))
        print(f"Sampled {len(ids)} episodes -> {args.out}")
        return 0

    import pandas as pd

    latest: dict[str, dict] = {}
    for logs in args.logs:
        path = Path(logs) / "hand_labels.csv"
        if path.exists():
            with open(path, newline="") as handle:
                for row in csv.DictReader(handle):
                    latest[row["episode_id"]] = row
    if not latest:
        print("No hand labels found; nothing written.")
        return 1
    frame = pd.DataFrame(latest.values())
    frame["hand_task_success"] = frame["hand_task_success"] == "yes"
    frame["hand_flagged"] = frame["hand_flagged"] == "yes"
    frame["hand_reason"] = frame["hand_reason"].str.split(" ").str[0]
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(args.out, index=False)
    print(f"Wrote {len(frame)} hand labels -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
