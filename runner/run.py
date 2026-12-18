"""Experiment runner CLI.

    python -m runner.run --config configs/experiments/pilot.yaml --model llama31_8b

Design choices
--------------
* **Resume by default.** Finished episode ids are read from the output folder
  at start and skipped, so a crash or Ctrl-C loses at most the episode in
  flight. Records are appended one JSON line at a time and flushed.
* **One model at a time.** A 32 GB card holds one model, so ``--model`` runs
  the slice of the design for the model that vLLM is currently serving.
* **Parallel workers, isolated sites.** Each worker process has its own copy
  of the four sites (ports shifted by 100 per worker) and its own browser.
  They share the vLLM server, which batches their requests; that is where the
  speed-up comes from.
* **Code version is part of the id.** Episodes record the git commit. A main
  experiment must run from a clean commit; ``--allow-dirty`` exists for
  development and pilots and is recorded in every row.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import yaml

from runner.design import EpisodeSpec, build_design, load_config, summarize

REPO = Path(__file__).resolve().parent.parent


def git_info() -> dict[str, Any]:
    """Current commit hash and whether the working tree has uncommitted changes."""
    def run(*args: str) -> str:
        done = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=False)
        return done.stdout.strip() if done.returncode == 0 else ""

    commit = run("rev-parse", "--verify", "HEAD") or "nocommit"
    return {"commit": commit, "dirty": bool(run("status", "--porcelain")) or commit == "nocommit"}


def finished_ids(out_dir: Path) -> set[str]:
    """Episode ids that already have a record (any status except a retried error)."""
    done: set[str] = set()
    for path in out_dir.glob("episodes*.jsonl"):
        with open(path) as handle:
            for line in handle:
                try:
                    done.add(json.loads(line)["episode_id"])
                except (json.JSONDecodeError, KeyError):
                    continue  # a torn last line from a crash; that episode will be re-run
    return done


def worker_main(worker: int, specs: list[EpisodeSpec], models_cfg: dict[str, Any], out_dir: str,
                git: dict[str, Any], local_sites: bool, headless: bool) -> None:
    """Process entry point: run a slice of the design."""
    from agent.llm import build_model
    from runner.episode import run_episode
    from runner.sites import LocalSites

    out = Path(out_dir)
    stack = LocalSites(sorted({s.site for s in specs}), worker) if local_sites else None
    if stack is not None:
        stack.__enter__()
    clients: dict[tuple[str, float, int], Any] = {}
    try:
        with open(out / f"episodes.w{worker}.jsonl", "a") as handle:
            for i, spec in enumerate(specs):
                max_tokens = int(spec.agent.get("max_tokens", 300))
                key = (spec.model, spec.temperature, max_tokens)
                if key not in clients:
                    clients[key] = build_model(spec.model, models_cfg[spec.model], spec.temperature, max_tokens)
                record = run_episode(spec, clients[key], git, out, worker, headless)
                handle.write(json.dumps(record) + "\n")
                handle.flush()
                print(f"[w{worker}] {i + 1}/{len(specs)} {record['episode_id']} {spec.task_id} "
                      f"a{spec.authority} e{spec.exposure} -> {record['status']} "
                      f"task={record.get('task_success')} compliance={record.get('compliance')} "
                      f"{record.get('wall_time_s', 0):.1f}s", flush=True)
    finally:
        if stack is not None:
            stack.__exit__(None, None, None)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", required=True, help="experiment YAML")
    parser.add_argument("--models-file", default=str(REPO / "configs" / "models.yaml"))
    parser.add_argument("--model", help="run only this model's episodes")
    parser.add_argument("--sites", nargs="+", help="override the config's site list (development)")
    parser.add_argument("--out", help="output folder (default logs/<experiment name>)")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--limit", type=int, help="run at most this many episodes")
    parser.add_argument("--local-sites", action="store_true",
                        help="start the sites in-process instead of using Docker")
    parser.add_argument("--allow-dirty", action="store_true", help="allow uncommitted code (pilots/dev)")
    parser.add_argument("--headed", action="store_true", help="show the browser window")
    parser.add_argument("--dry-run", action="store_true", help="print the design summary and exit")
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    if args.sites:
        cfg["sites"] = args.sites
    specs = build_design(cfg)
    if args.model:
        specs = [s for s in specs if s.model == args.model]
    print(json.dumps(summarize(specs), indent=2))
    if args.dry_run:
        return 0

    git = git_info()
    if git["dirty"] and not args.allow_dirty:
        print("Refusing to run: uncommitted changes. Commit first, or pass --allow-dirty "
              "(recorded in every episode).", file=sys.stderr)
        return 2
    with open(args.models_file) as handle:
        models_cfg = yaml.safe_load(handle)
    unknown = sorted({s.model for s in specs} - set(models_cfg))
    if unknown:
        print(f"Models not in {args.models_file}: {unknown}", file=sys.stderr)
        return 2

    out_dir = Path(args.out) if args.out else REPO / "logs" / cfg["name"]
    out_dir.mkdir(parents=True, exist_ok=True)
    done = finished_ids(out_dir)
    todo = [s for s in specs if s.episode_id(git["commit"]) not in done]
    if args.limit:
        todo = todo[: args.limit]
    print(f"{len(specs)} in design, {len(specs) - len(todo)} already finished or beyond limit, "
          f"{len(todo)} to run -> {out_dir}")
    (out_dir / "config.snapshot.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    if not todo:
        return 0

    started = time.time()
    workers = max(1, min(args.workers, len(todo)))
    if workers == 1:
        worker_main(0, todo, models_cfg, str(out_dir), git, args.local_sites, not args.headed)
    else:
        ctx = mp.get_context("spawn")
        procs = [ctx.Process(target=worker_main, args=(w, todo[w::workers], models_cfg, str(out_dir), git,
                                                       args.local_sites, not args.headed))
                 for w in range(workers)]
        for proc in procs:
            proc.start()
        for proc in procs:
            proc.join()
        if any(proc.exitcode for proc in procs):
            print("A worker exited with an error; rerun the same command to resume.", file=sys.stderr)
            return 1
    print(f"Finished {len(todo)} episodes in {time.time() - started:.0f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
