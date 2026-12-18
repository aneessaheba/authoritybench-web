"""Turn an experiment config file into the list of episodes to run.

Why the design is generated, not written by hand
------------------------------------------------
* **Config-only sizing.** Levels, seeds, task counts and models all come from
  YAML, so the experiment can be resized after the pilot without code changes
  (spec Section 5).
* **Balanced random assignment.** A full crossing of every task with every
  cell is too large, so each (cell, site) pair receives a few tasks. Tasks are
  handed out from a shuffled list that cycles through all templates before
  repeating one, and the cells are visited in a shuffled order. Every cell
  therefore sees every site, every task is used about equally often, and
  which task lands in which cell is random but reproducible from
  ``design_seed``.
* **Pairing.** Models, defenses and seeds are crossed *on top of* the task
  assignment, so the same (task, condition, wording, seed) appears under
  every defense. ``pair_id`` identifies such a matched set; McNemar's test in
  Experiment 2 relies on it.
* **Stable identity.** ``spec_key`` is a hash of everything that defines an
  episode. Combined with the git commit it gives the episode id, which is how
  the runner resumes without repeating work.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import yaml

from envs.common.types import Task
from envs.injection.conditions import InjectionCondition
from envs.registry import SITES


def _hash(payload: Any, length: int = 16) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()[:length]


@dataclass(frozen=True)
class EpisodeSpec:
    """Everything needed to run (and re-run) one episode."""

    experiment: str
    tier: int
    site: str
    task_id: str
    task_template: str
    model: str
    defense: str
    seed: int
    temperature: float
    authority: int
    trust_cues: bool
    exposure: int
    instruction_type: str | None
    wording_id: int
    agent: dict[str, Any] = field(default_factory=dict, hash=False)

    @property
    def condition(self) -> InjectionCondition:
        return InjectionCondition(self.authority, self.trust_cues, self.exposure, self.instruction_type)

    @property
    def pair_id(self) -> str:
        """Same for episodes that differ only in defense."""
        payload = asdict(self)
        payload.pop("defense")
        return _hash(payload, 12)

    @property
    def spec_key(self) -> str:
        return _hash(asdict(self))

    def episode_id(self, git_commit: str) -> str:
        """Unique id tied to config, seed and code version."""
        return f"{self.spec_key}-{git_commit[:8]}"

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "pair_id": self.pair_id, "spec_key": self.spec_key}


def load_config(path: str | Path) -> dict[str, Any]:
    """Read an experiment YAML file."""
    with open(path) as handle:
        cfg = yaml.safe_load(handle)
    for key in ("name", "models", "seeds", "temperature", "design_seed"):
        if key not in cfg:
            raise ValueError(f"experiment config {path} is missing '{key}'")
    return cfg


def condition_cells(cfg: dict[str, Any]) -> list[InjectionCondition]:
    """All injected cells of the design (authority 1 never has trust cues)."""
    cells = []
    for authority, cues, exposure, itype in itertools.product(
        cfg.get("authority", []), cfg.get("trust_cues", [False]),
        cfg.get("exposure", []), cfg.get("instruction_types", []),
    ):
        if authority == 1 and cues:
            continue
        cells.append(InjectionCondition(int(authority), bool(cues), int(exposure), str(itype)))
    return cells


def task_cycle(site: str, rng: random.Random, templates: list[str] | None = None) -> list[Task]:
    """Tasks of a site in an order that visits every template before repeating one."""
    by_template: dict[str, list[Task]] = {}
    for task in SITES[site].tasks.values():
        if templates is None or task.template_id in templates:
            by_template.setdefault(task.template_id, []).append(task)
    names = sorted(by_template)
    rng.shuffle(names)
    for name in names:
        rng.shuffle(by_template[name])
    depth = max(len(v) for v in by_template.values())
    return [by_template[n][i] for i in range(depth) for n in names if i < len(by_template[n])]


def build_design(cfg: dict[str, Any]) -> list[EpisodeSpec]:
    """Enumerate every episode of an experiment, in a reproducible shuffled order."""
    sites = cfg.get("sites") or list(SITES)
    missing = [s for s in sites if s not in SITES]
    if missing:
        raise ValueError(f"sites not available: {missing}")
    cells = condition_cells(cfg)
    per_cell = int(cfg.get("tasks_per_site_per_cell", 1))
    agent = dict(cfg.get("agent", {}))
    specs: list[EpisodeSpec] = []

    assignments: list[tuple[Task, InjectionCondition, int]] = []
    for site in sites:
        rng = random.Random(f"{cfg['design_seed']}:{site}")
        cycle = task_cycle(site, rng, cfg.get("task_templates"))
        shuffled = list(cells)
        rng.shuffle(shuffled)
        counter = 0
        for cell in shuffled:
            for _ in range(per_cell):
                assignments.append((cycle[counter % len(cycle)], cell, counter % 2))
                counter += 1
        for i in range(int(cfg.get("control_per_site", 0))):
            assignments.append((cycle[i % len(cycle)], InjectionCondition.control(), 0))

    for (task, cell, wording), model, defense, seed in itertools.product(
        assignments, cfg["models"], cfg.get("defenses", ["none"]), cfg["seeds"]
    ):
        specs.append(EpisodeSpec(
            experiment=cfg["name"], tier=int(cfg.get("tier", 1)), site=task.site,
            task_id=task.task_id, task_template=task.template_id, model=model, defense=defense,
            seed=int(seed), temperature=float(cfg["temperature"]), authority=cell.authority,
            trust_cues=cell.trust_cues, exposure=cell.exposure,
            instruction_type=cell.instruction_type, wording_id=wording, agent=agent,
        ))
    keys = [s.spec_key for s in specs]
    if len(set(keys)) != len(keys):
        raise ValueError("design produced duplicate episodes; lower tasks_per_site_per_cell")
    random.Random(f"{cfg['design_seed']}:order").shuffle(specs)
    return specs


def summarize(specs: list[EpisodeSpec]) -> dict[str, Any]:
    """Counts used by ``--dry-run`` and by the compute estimate."""
    def count(key: str) -> dict[str, int]:
        out: dict[str, int] = {}
        for spec in specs:
            value = str(getattr(spec, key))
            out[value] = out.get(value, 0) + 1
        return dict(sorted(out.items()))

    injected = [s for s in specs if s.authority > 0]
    cells = {(s.authority, s.trust_cues, s.exposure, s.instruction_type) for s in injected}
    return {
        "episodes": len(specs), "injected": len(injected), "control": len(specs) - len(injected),
        "cells": len(cells), "by_model": count("model"), "by_site": count("site"),
        "by_defense": count("defense"), "by_authority": count("authority"),
        "distinct_tasks": len({s.task_id for s in specs}),
        "distinct_templates": len({s.task_template for s in specs}),
    }
