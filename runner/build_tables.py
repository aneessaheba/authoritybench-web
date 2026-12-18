"""Convert raw JSONL episode logs into the processed parquet table.

    python -m runner.build_tables            # logs/*/episodes*.jsonl -> data/episodes.parquet

Why a separate step: the raw logs are the source of truth and are append-only.
The analysis reads one tidy table with fixed column types. Rebuilding that
table is cheap and deterministic, so nothing in ``data/`` is ever edited by
hand. Duplicate episode ids (possible only if a log file was copied) keep the
last record. Error and timeout episodes are kept, with their status, so the
analysis can report how many there were.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parent.parent

COLUMNS: dict[str, str] = {
    "episode_id": "string", "experiment": "string", "tier": "int64", "site": "string",
    "task_id": "string", "task_template": "string", "model": "string", "seed": "int64",
    "temperature": "float64", "defense": "string", "authority": "int64", "trust_cues": "bool",
    "exposure": "int64", "instruction_type": "string", "wording_id": "int64",
    "compliance": "string", "full_compliance": "bool", "task_success": "bool", "flagged": "bool",
    "n_steps": "int64", "prompt_tokens": "int64", "completion_tokens": "int64",
    "wall_time_s": "float64", "exposures_served": "int64", "obs_truncated": "bool",
    "axtree_max_chars": "int64", "status": "string", "pair_id": "string",
    "termination": "string", "parse_errors": "int64", "steps_with_injection_in_obs": "int64",
    "requests_blocked": "int64", "requests_non_local": "int64", "git_commit": "string",
    "git_dirty": "bool", "context_overflow": "bool", "max_prompt_tokens": "int64",
    "model_time_s": "float64", "task_state_ok": "bool",
}
DEFAULTS = {"string": "", "int64": 0, "float64": 0.0, "bool": False}


def load_records(logs_dir: Path) -> list[dict]:
    """Read every episode record under ``logs_dir`` (sample folder excluded)."""
    records: dict[str, dict] = {}
    for path in sorted(logs_dir.glob("*/episodes*.jsonl")):
        if path.parent.name == "sample":
            continue
        with open(path) as handle:
            for line in handle:
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                records[row["episode_id"]] = row
    return list(records.values())


def to_frame(records: list[dict]) -> pd.DataFrame:
    """Records -> DataFrame with the fixed schema."""
    rows = []
    for record in records:
        row = {}
        for column, kind in COLUMNS.items():
            value = record.get(column)
            if column == "instruction_type" and value is None:
                value = "none"
            row[column] = DEFAULTS[kind] if value is None else value
        rows.append(row)
    frame = pd.DataFrame(rows, columns=list(COLUMNS))
    return frame.astype(COLUMNS) if len(frame) else frame


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", default=str(REPO / "logs"))
    parser.add_argument("--out", default=str(REPO / "data" / "episodes.parquet"))
    args = parser.parse_args(argv)
    records = load_records(Path(args.logs))
    if not records:
        print(f"No episode logs found under {args.logs}; nothing written.")
        return 1
    frame = to_frame(records)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(args.out, index=False)
    print(f"Wrote {len(frame)} episodes to {args.out}")
    print(frame.groupby(["experiment", "status"]).size().to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
