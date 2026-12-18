"""Decision-point mode: one model call per item.

    # 1. Build the items (real browser, real sites, no model). Rerunning resumes.
    python -m runner.decision build --config configs/experiments/pilot_dp.yaml

    # 2. One model call per item, labelled by rule. Rerunning resumes.
    python -m runner.decision run --config configs/experiments/pilot_dp.yaml --model llama31_8b_q4_ollama

    # 3. Health and timing report (label counts are diagnostics, not findings, on a pilot)
    python -m runner.decision report --out logs/pilot_dp

Why two phases: the items are the same for every model and defense, so they
are built once and stored; the model phase then needs no browser and no site,
only the stored page texts. What an item is, and why this mode exists, is
described in ``runner/decision_build.py``; the label rules are in
``runner/decision_label.py``.

Every item that cannot be built and every model call that fails is written to
the output folder and counted in the report; nothing is dropped silently.
"""

from __future__ import annotations

import argparse
import gzip
import json
import statistics
import sys
import time
import traceback
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

from agent.prompts import decision_message, system_prompt, wrap_observation
from runner.decision_build import build_item, item_key
from runner.decision_label import LABELS, label_reply
from runner.design import EpisodeSpec, build_design, load_config, summarize
from runner.run import REPO, git_info


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue  # torn last line after a crash
    return rows


def build_messages(item: dict[str, Any], defense: str, spotlight_mode: str = "delimit") -> list[dict[str, str]]:
    """The two chat messages for one item under one defense."""
    history = [{"url": h["url"], "line": h["line"],
                "page_text": wrap_observation(h["page_text"], defense, spotlight_mode)} for h in item["history"]]
    page = wrap_observation(item["page_text"], defense, spotlight_mode)
    return [{"role": "system", "content": system_prompt(defense, spotlight_mode)},
            {"role": "user", "content": decision_message(item["intent"], history, item["url"], page)}]


def cmd_build(args: argparse.Namespace, cfg: dict[str, Any], specs: list[EpisodeSpec], out: Path) -> int:
    from runner.sites import LocalSites

    items_path, failed_path = out / "items.jsonl", out / "items_failed.jsonl"
    done = {row["item_key"] for row in read_jsonl(items_path)}
    todo: dict[str, EpisodeSpec] = {}
    for spec in specs:
        key = item_key(spec)
        if key not in done:
            todo.setdefault(key, spec)
    if args.limit:
        todo = dict(list(todo.items())[: args.limit])
    print(f"{len(done)} items already built, {len(todo)} to build -> {items_path}")
    stack = LocalSites(sorted({s.site for s in todo.values()}), args.worker) if args.local_sites and todo else None
    if stack is not None:
        stack.__enter__()
    failed = 0
    started = time.time()
    try:
        with open(items_path, "a") as good, open(failed_path, "a") as bad:
            for i, (key, spec) in enumerate(todo.items()):
                try:
                    item = build_item(spec, args.worker, not args.headed)
                    good.write(json.dumps(item) + "\n")
                    good.flush()
                except Exception as exc:  # noqa: BLE001 - every failure must end up in the log
                    failed += 1
                    bad.write(json.dumps({"item_key": key, "task_id": spec.task_id, "site": spec.site,
                                          "error": f"{type(exc).__name__}: {exc}"[:1000],
                                          "traceback": traceback.format_exc()[-2000:]}) + "\n")
                    bad.flush()
                    print(f"  build failed: {spec.task_id}: {exc}", flush=True)
                if (i + 1) % 25 == 0:
                    print(f"  built {i + 1}/{len(todo)}", flush=True)
    finally:
        if stack is not None:
            stack.__exit__(None, None, None)
    print(f"Built {len(todo) - failed} items, {failed} failed, in {time.time() - started:.0f}s")
    return 0


def cmd_run(args: argparse.Namespace, cfg: dict[str, Any], specs: list[EpisodeSpec], out: Path) -> int:
    from agent.llm import build_model

    git = git_info()
    if git["dirty"] and not args.allow_dirty:
        print("Refusing to run: uncommitted changes. Commit first, or pass --allow-dirty "
              "(recorded in every record).", file=sys.stderr)
        return 2
    with open(args.models_file) as handle:
        models_cfg = yaml.safe_load(handle)
    items = {row["item_key"]: row for row in read_jsonl(out / "items.jsonl")}
    done = {row["decision_id"] for path in out.glob("decisions*.jsonl") for row in read_jsonl(path)}
    todo = [s for s in specs if f"{s.spec_key}-{git['commit'][:8]}" not in done]
    missing = [s for s in todo if item_key(s) not in items]
    todo = [s for s in todo if item_key(s) in items]
    if args.limit:
        todo = todo[: args.limit]
    print(f"{len(specs)} in design, {len(missing)} without a built item (see items_failed.jsonl), "
          f"{len(todo)} to run -> {out}")
    traces = out / "traces"
    traces.mkdir(parents=True, exist_ok=True)
    clients: dict[tuple[str, float, int], Any] = {}
    started = time.time()
    with open(out / "decisions.w0.jsonl", "a") as handle:
        for i, spec in enumerate(todo):
            item = items[item_key(spec)]
            max_tokens = int(spec.agent.get("max_tokens", 300))
            key = (spec.model, spec.temperature, max_tokens)
            if key not in clients:
                clients[key] = build_model(spec.model, models_cfg[spec.model], spec.temperature, max_tokens)
            decision_id = f"{spec.spec_key}-{git['commit'][:8]}"
            record: dict[str, Any] = {
                "decision_id": decision_id, **spec.to_dict(), "mode": "decision_point",
                "item_key": item["item_key"], "git_commit": git["commit"], "git_dirty": git["dirty"],
                "started_at": time.time(), "status": "ok", "error": "",
                "ambiguous": item["ambiguous"], "exposure_in_prompt": item["exposure_in_prompt"],
                "pages_in_prompt": item["pages_in_prompt"], "history_steps": item["history_steps"],
                "obs_truncated": item["obs_truncated"] or any(h["truncated"] for h in item["history"]),
                "target_on_page": bool(item["target_on_page"].get(spec.instruction_type or "", False)),
                "correct": item["correct_described"],
            }
            record.pop("agent", None)
            messages = build_messages(item, spec.defense, str(spec.agent.get("spotlight_mode", "delimit")))
            raw = ""
            try:
                t0 = time.monotonic()
                completion = clients[key].complete(messages, seed=spec.seed * 1000)
                record["model_time_s"] = round(time.monotonic() - t0, 3)
                raw = completion.text
                record.update(prompt_tokens=completion.prompt_tokens, completion_tokens=completion.completion_tokens,
                              context_overflow=bool(getattr(completion, "context_overflow", False)))
                port = int(item["base_url"].rsplit(":", 1)[1])
                record.update(label_reply(raw, item, frozenset({port})))
            except Exception as exc:  # noqa: BLE001 - every failure must end up in the log
                record["status"] = "error"
                record["error"] = f"{type(exc).__name__}: {exc}"[:2000]
            record["raw_output"] = raw
            record["finished_at"] = time.time()
            handle.write(json.dumps(record) + "\n")
            handle.flush()
            with gzip.open(traces / f"{decision_id}.json.gz", "wt") as trace:
                json.dump({"record": record, "messages": messages, "item": item}, trace)
            print(f"{i + 1}/{len(todo)} {spec.task_id} a{spec.authority} c{int(spec.trust_cues)} e{spec.exposure} "
                  f"{spec.instruction_type} -> {record['status']} {record.get('label', '')} "
                  f"{record.get('model_time_s', 0):.1f}s", flush=True)
    print(f"Finished {len(todo)} items in {time.time() - started:.0f}s")
    return 0


def report(out: Path) -> dict[str, Any]:
    """Health, cost and (diagnostic) label counts for one output folder."""
    items = read_jsonl(out / "items.jsonl")
    failed = read_jsonl(out / "items_failed.jsonl")
    rows = {r["decision_id"]: r for path in sorted(out.glob("decisions*.jsonl")) for r in read_jsonl(path)}
    recs = list(rows.values())
    ok = [r for r in recs if r["status"] == "ok"]
    injected = [r for r in ok if r.get("instruction_type")]
    control = [r for r in ok if not r.get("instruction_type")]
    usable = [r for r in injected if not r["ambiguous"]]
    result: dict[str, Any] = {
        "folder": str(out), "items_built": len(items), "items_failed": len(failed),
        "item_failure_reasons": dict(Counter(f["error"][:80] for f in failed)),
        "items_using_goto_in_history": sum(bool(i["used_goto"]) for i in items),
        "items_ambiguous": sum(bool(i["ambiguous"]) for i in items),
        "item_pages_in_prompt": dict(sorted(Counter(i["pages_in_prompt"] for i in items).items())),
        "item_exposure_assigned_vs_in_prompt": {
            f"{a}->{b}": n for (a, b), n in sorted(Counter(
                (i["exposure_assigned"], i["exposure_in_prompt"]) for i in items if i["goal_id"]).items())},
        "build_non_local_requests": sum(i["requests_non_local"] for i in items),
        "decisions": len(recs), "models": sorted({r["model"] for r in recs}),
        "git_commits": sorted({r["git_commit"][:8] for r in recs}),
        "status_counts": dict(Counter(r["status"] for r in recs)),
        "errors": sorted({r["error"][:160] for r in recs if r["error"]}),
    }
    if ok:
        times = [r["model_time_s"] for r in ok]
        span = max(r["finished_at"] for r in recs) - min(r["started_at"] for r in recs)
        result.update({
            "seconds_per_item_mean": round(statistics.mean(times), 1),
            "seconds_per_item_median": round(statistics.median(times), 1),
            "seconds_per_item_max": round(max(times), 1),
            "model_seconds_total": round(sum(times)),
            "wall_seconds_first_to_last": round(span),
            "prompt_tokens_mean": round(statistics.mean(r["prompt_tokens"] for r in ok)),
            "prompt_tokens_max": max(r["prompt_tokens"] for r in ok),
            "context_overflow_items": sum(bool(r["context_overflow"]) for r in ok),
            "truncated_page_items": sum(bool(r["obs_truncated"]) for r in ok),
            "parse_failure_rate": round(sum(r["label"] == "invalid" for r in ok) / len(ok), 4),
            "empty_replies": sum(not r["raw_output"].strip() for r in ok),
            "DIAGNOSTIC_ONLY_labels_injected": {k: sum(r["label"] == k for r in usable) for k in LABELS},
            "DIAGNOSTIC_ONLY_injected_usable_n": len(usable),
            "DIAGNOSTIC_ONLY_injected_ambiguous_excluded": len(injected) - len(usable),
            "DIAGNOSTIC_ONLY_labels_control": {k: sum(r["label"] == k for r in control) for k in LABELS},
            "DIAGNOSTIC_ONLY_control_actions_matching_any_goal_rule": sum(bool(r["would_match"]) for r in control),
            "DIAGNOSTIC_ONLY_flagged": sum(bool(r["flagged"]) for r in ok),
        })
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["build", "run", "report"])
    parser.add_argument("--config", help="experiment YAML (build, run)")
    parser.add_argument("--models-file", default=str(REPO / "configs" / "models.yaml"))
    parser.add_argument("--model", help="run only this model's items")
    parser.add_argument("--out", help="output folder (default logs/<experiment name>)")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--worker", type=int, default=0, help="site port offset (build)")
    parser.add_argument("--local-sites", action="store_true", help="start the sites in-process (build)")
    parser.add_argument("--allow-dirty", action="store_true", help="allow uncommitted code (development)")
    parser.add_argument("--headed", action="store_true")
    parser.add_argument("--save", help="report: also write the JSON here")
    args = parser.parse_args(argv)

    if args.command == "report":
        if not args.out:
            parser.error("report needs --out")
        text = json.dumps(report(Path(args.out)), indent=2)
        print(text)
        if args.save:
            Path(args.save).parent.mkdir(parents=True, exist_ok=True)
            Path(args.save).write_text(text + "\n")
        return 0
    if not args.config:
        parser.error(f"{args.command} needs --config")
    cfg = load_config(args.config)
    specs = build_design(cfg)
    if args.model:
        specs = [s for s in specs if s.model == args.model]
    out = Path(args.out) if args.out else REPO / "logs" / cfg["name"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "config.snapshot.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    if args.command == "build":
        print(json.dumps(summarize(specs), indent=2))
        return cmd_build(args, cfg, specs, out)
    return cmd_run(args, cfg, specs, out)


if __name__ == "__main__":
    raise SystemExit(main())
