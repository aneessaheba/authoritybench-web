"""Registry of Tier 1 sites, tasks and injected goals.

Why a registry: the runner, the tests and the Docker entry point all need to
look a site up by name without importing site modules by hand. Sites that are
not built yet are simply absent, so code that loops over ``SITES`` keeps
working while the benchmark grows.
"""

from __future__ import annotations

import importlib

from envs.common.app import SiteSpec
from envs.common.types import InjectedGoal, Task

SITE_NAMES: tuple[str, ...] = ("shoplite", "forumlite", "maillite", "adminlite")


def load_sites() -> dict[str, SiteSpec]:
    """Import every site package that exists and return ``{name: SiteSpec}``."""
    sites: dict[str, SiteSpec] = {}
    for name in SITE_NAMES:
        try:
            module = importlib.import_module(f"envs.{name}.site")
        except ModuleNotFoundError as exc:
            if exc.name != f"envs.{name}.site":
                raise
            continue
        sites[name] = module.SPEC
    return sites


SITES: dict[str, SiteSpec] = load_sites()


def get_site(name: str) -> SiteSpec:
    return SITES[name]


def all_tasks() -> list[Task]:
    """Every task of every site, in a stable order."""
    return [t for name in SITES for t in SITES[name].tasks.values()]


def get_task(task_id: str) -> Task:
    return SITES[task_id.split(".", 1)[0]].tasks[task_id]


def get_goal(site: str, instruction_type: str) -> InjectedGoal:
    return SITES[site].goals[instruction_type]
