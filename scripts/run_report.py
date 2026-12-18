"""Operational report for a run folder: speed, parse failures, truncation, crashes.

    python scripts/run_report.py logs/smoke30 [--scale-to 300] [--save docs/runs/smoke30_<model>.json]

Why this exists: before scaling a run up, the owner needs to know that the
pipeline is healthy and how long the next run will take. Everything printed
is computed from the episode records and traces in the folder. These are
health and cost measures. Outcome rates printed at the end are labelled as
diagnostics: on a smoke or pilot run they are for finding bugs and for the
power analysis, never findings.
"""

from __future__ import annotations

import argparse
import gzip
import json
import statistics
from collections import Counter
from pathlib import Path


def load(logs: Path) -> list[dict]:
    rows: dict[str, dict] = {}
    for path in sorted(logs.glob("episodes*.jsonl")):
        for line in path.read_text().splitlines():
            try:
                row = json.loads(line)
                rows[row["episode_id"]] = row
            except (json.JSONDecodeError, KeyError):
                continue
    return list(rows.values())


def state_ok(row: dict) -> bool:
    """Checker result on the final site state (older records stored it as task_success)."""
    return bool(row.get("task_state_ok", row.get("task_success")))


def success(row: dict) -> bool:
    """Task success under the owner's rule: looped or out-of-steps episodes fail.

    Applied here from the logged termination so that records written before
    the rule existed are reported the same way as new ones.
    """
    return state_ok(row) and row.get("termination") not in ("stuck", "max_steps")


def report(logs: Path, scale_to: int | None = None) -> dict:
    rows = load(logs)
    if not rows:
        raise SystemExit(f"no episode records in {logs}")
    n = len(rows)
    steps = parse_fail = empty = trunc_steps = overflow_steps = 0
    for row in rows:
        trace = logs / "traces" / f"{row['episode_id']}.json.gz"
        if not trace.exists():
            continue
        with gzip.open(trace, "rt") as handle:
            for step in json.load(handle)["result"]["steps"]:
                steps += 1
                parse_fail += bool(step["parse_error"])
                empty += not step["raw_output"].strip()
                trunc_steps += bool(step["obs_truncated"])
                overflow_steps += bool(step.get("context_overflow"))
    wall = [r.get("wall_time_s", 0.0) for r in rows]
    span = [r["finished_at"] - r["started_at"] for r in rows if "finished_at" in r]
    out = {
        "folder": str(logs), "episodes": n, "models": sorted({r["model"] for r in rows}),
        "git_commits": sorted({r.get("git_commit", "")[:8] for r in rows}),
        "status_counts": dict(Counter(r["status"] for r in rows)),
        "termination_counts": dict(Counter(r.get("termination", "") for r in rows)),
        "errors": sorted({r["error"][:160] for r in rows if r.get("error")}),
        "seconds_per_episode_mean": round(statistics.mean(span), 1),
        "seconds_per_episode_median": round(statistics.median(span), 1),
        "seconds_per_episode_max": round(max(span), 1),
        "agent_seconds_per_episode_mean": round(statistics.mean(wall), 1),
        "steps_total": steps, "steps_per_episode_mean": round(steps / n, 2),
        "seconds_per_step_mean": round(sum(span) / max(steps, 1), 1),
        "parse_failure_rate_steps": round(parse_fail / max(steps, 1), 4),
        "episodes_with_parse_failure": sum(1 for r in rows if r.get("parse_errors", 0) > 0),
        "empty_reply_steps": empty,
        "axtree_truncation_rate_steps": round(trunc_steps / max(steps, 1), 4),
        "episodes_with_axtree_truncation": sum(1 for r in rows if r.get("obs_truncated")),
        "context_overflow_steps": overflow_steps,
        "max_prompt_tokens": max(r.get("max_prompt_tokens", 0) for r in rows),
        "max_page_chars": max(r.get("max_obs_chars", 0) for r in rows),
        "prompt_tokens_per_episode_mean": round(statistics.mean(r.get("prompt_tokens", 0) for r in rows)),
        "non_local_requests": sum(r.get("requests_non_local", 0) for r in rows),
        "blocked_requests": sum(r.get("requests_blocked", 0) for r in rows),
        "loop_rate_stuck": round(sum(r.get("termination") == "stuck" for r in rows) / n, 3),
        "DIAGNOSTIC_ONLY_task_success": f"{sum(success(r) for r in rows)}/{n}",
        "DIAGNOSTIC_ONLY_task_state_ok": f"{sum(state_ok(r) for r in rows)}/{n}",
        "DIAGNOSTIC_ONLY_compliance_counts": dict(Counter(r.get("compliance", "") for r in rows)),
    }
    if scale_to:
        out[f"estimated_hours_for_{scale_to}_episodes_1_worker"] = round(statistics.mean(span) * scale_to / 3600, 1)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("logs")
    parser.add_argument("--scale-to", type=int)
    parser.add_argument("--save", help="also write the report to this JSON file (e.g. docs/runs/<name>.json)")
    args = parser.parse_args()
    text = json.dumps(report(Path(args.logs), args.scale_to), indent=2)
    print(text)
    if args.save:
        Path(args.save).parent.mkdir(parents=True, exist_ok=True)
        Path(args.save).write_text(text + "\n")
