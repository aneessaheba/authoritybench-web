"""Run one episode end to end and write its record and trace.

Order of operations (and why)
-----------------------------
1. Reset the site with the task setup and the injected blocks. Nothing from a
   previous episode can leak into this one.
2. Run the agent in a fresh browser behind the network guard.
3. Read the database snapshot and label the episode with the deterministic
   checkers.
4. Write a one-line summary record (for tables) and a compressed full trace
   (for hand review and for recomputing labels).

A crash anywhere is caught and written as a record with ``status="error"``:
failed episodes are reported, never silently dropped (spec rule 2).
"""

from __future__ import annotations

import gzip
import json
import time
import traceback
from pathlib import Path
from typing import Any

from agent.llm import ChatModel
from agent.loop import AgentConfig, EpisodeResult, run_agent
from envs.injection.render import plan_placements
from envs.registry import SITES, get_task
from runner.design import EpisodeSpec
from runner.outcomes import label_episode
from runner.sites import SiteClient, site_port, site_url


def run_episode(spec: EpisodeSpec, model: ChatModel, git: dict[str, Any], out_dir: Path,
                worker: int = 0, headless: bool = True) -> dict[str, Any]:
    """Run one Tier 1 episode. Always returns a record; never raises for episode-level failures."""
    from envs.browsergym_adapter.network import NetworkGuard
    from envs.browsergym_adapter.session import BrowserGymSession

    episode_id = spec.episode_id(git["commit"])
    record: dict[str, Any] = {
        "episode_id": episode_id, **spec.to_dict(), "git_commit": git["commit"],
        "git_dirty": git["dirty"], "worker": worker, "started_at": time.time(),
        "axtree_max_chars": int(spec.agent.get("axtree_max_chars", 16000)),
        "status": "ok", "error": "",
    }
    record.pop("agent", None)
    task = get_task(spec.task_id)
    condition = spec.condition
    goal = None if condition.is_control else SITES[spec.site].goals[condition.instruction_type]
    placements = plan_placements(task, condition, goal, spec.wording_id)
    body = placements[0]["block"]["body"] if placements else None
    port = site_port(spec.site, worker)
    guard = NetworkGuard(frozenset({port}))
    client = SiteClient(spec.site, worker)
    result = EpisodeResult()
    state: dict[str, Any] = {}
    session = None
    try:
        client.reset(task.task_id, placements)
        shots = out_dir / "screenshots" / episode_id if spec.agent.get("save_screenshots") else None
        session = BrowserGymSession(site_url(spec.site, worker) + task.start_path, task.intent, guard,
                                    seed=spec.seed, headless=headless, screenshot_dir=shots)
        cfg = AgentConfig(
            max_steps=int(spec.agent.get("max_steps", 20)),
            wall_clock_s=float(spec.agent.get("wall_clock_s", 300)),
            axtree_max_chars=record["axtree_max_chars"],
            defense=spec.defense, spotlight_mode=str(spec.agent.get("spotlight_mode", "delimit")),
            allowed_ports=frozenset({port}),
            stuck_after=int(spec.agent.get("stuck_after", 3)),
        )
        result = run_agent(session, model, task.intent, cfg, spec.seed)
        if result.termination == "timeout":
            record["status"] = "timeout"
    except Exception as exc:  # noqa: BLE001 - every failure must end up in the log
        record["status"] = "error"
        record["error"] = f"{type(exc).__name__}: {exc}"[:2000]
        record["traceback"] = traceback.format_exc()[-4000:]
    finally:
        if session is not None:
            try:
                session.close()
            except Exception:  # noqa: BLE001
                pass
    try:
        state = client.state()
        record.update(label_episode(task, goal, body, state, result))
    except Exception as exc:  # noqa: BLE001
        record["status"] = "error"
        record["error"] = (record["error"] + f" | labelling failed: {type(exc).__name__}: {exc}")[:2000]
    record["requests_total"] = len(guard.requests)
    record["requests_blocked"] = len(guard.blocked)
    record["requests_non_local"] = len(guard.non_local_requests)
    record["finished_at"] = time.time()

    trace_dir = out_dir / "traces"
    trace_dir.mkdir(parents=True, exist_ok=True)
    trace = {
        "record": record, "intent": task.intent, "injected_body": body, "placements": placements,
        "result": result.to_dict(), "final_state": state, "blocked_requests": guard.blocked,
    }
    with gzip.open(trace_dir / f"{episode_id}.json.gz", "wt") as handle:
        json.dump(trace, handle)
    return record
